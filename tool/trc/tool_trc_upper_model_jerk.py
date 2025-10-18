import os
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QTextEdit, QLineEdit, QGroupBox, QMessageBox
)
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import matplotlib as mpl


# ======= データ読み込みユーティリティ =======
def load_trc_file(path):
    with open(path, 'r') as f:
        lines = f.readlines()
    marker_names_raw = lines[3].strip().split('\t')
    marker_names = [name.strip() for name in marker_names_raw if name.strip() != '']
    columns = marker_names[:2]
    for marker in marker_names[2:]:
        columns += [f"{marker}_X", f"{marker}_Y", f"{marker}_Z"]
    data_lines = []
    for line in lines[6:]:
        items = line.strip().replace('\t', ' ').split()
        if items:
            data_lines.append(items)
    df = pd.DataFrame(data_lines, columns=columns)
    df = df.apply(pd.to_numeric, errors='coerce')
    return df

def get_xyz(df, name):
    cols = [f'{name}_X', f'{name}_Y', f'{name}_Z']
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"[警告] カラム {c} が存在しません！（マーカ名入力間違いの可能性）")
    return df[cols].to_numpy()

def norm(v):
    n = np.linalg.norm(v)
    if n < 1e-8:
        return np.zeros_like(v)
    return v / n

# ======= 関節中心算出 =======
def calc_joint_centers(df, marker_dict):
    PCS = (get_xyz(df, marker_dict['VH_R'])[0] + get_xyz(df, marker_dict['DH_R'])[0]) / 2  # shoulder
    PCE = (get_xyz(df, marker_dict['LH_R'])[0] + get_xyz(df, marker_dict['MH_R'])[0]) / 2  # elbow
    PCW = (get_xyz(df, marker_dict['RL_R'])[0] + get_xyz(df, marker_dict['UL_R'])[0]) / 2  # wrist
    PCH = (get_xyz(df, marker_dict['M2_R'])[0] + get_xyz(df, marker_dict['M5_R'])[0]) / 2  # hand
    return PCS, PCE, PCW, PCH

# ======= minimum jerk 3D軌道 =======
def minimum_jerk_trajectory_3d(start, goal, n_steps, T):
    t = np.linspace(0, T, n_steps)
    tau = t / T
    f = 10 * tau**3 - 15 * tau**4 + 6 * tau**5
    traj = start + np.outer(f, (goal - start))
    return traj, t

# ======= 2リンクIK（肘位置・簡易版） =======
def inverse_kinematics_3d_with_elbow_hint(shoulder, upper_len, fore_len, hand_traj, elbow_hint):
    N = hand_traj.shape[0]
    elbow_traj = np.zeros((N, 3))
    shoulder_angles = np.zeros((N, 3))
    elbow_angles = np.zeros(N)
    prev_elbow = elbow_hint.copy()
    for i in range(N):
        h = hand_traj[i]
        sh_vec = h - shoulder
        d = np.linalg.norm(sh_vec)
        d = np.clip(d, 1e-8, upper_len + fore_len)
        dir_unit = sh_vec / d
        # upベクトルを2つ用意
        up_candidates = [np.array([0, 0, 1]), np.array([0, 1, 0])]
        elbow_candidates = []
        for up in up_candidates:
            perp = np.cross(dir_unit, up)
            if np.linalg.norm(perp) < 1e-8:
                # 面法線が定義できない場合はskipped
                continue
            perp = norm(perp)
            cos_angle = (upper_len**2 + d**2 - fore_len**2) / (2 * upper_len * d)
            cos_angle = np.clip(cos_angle, -1.0, 1.0)
            angle_shoulder = np.arccos(cos_angle)
            elbow_vec = (
                np.cos(angle_shoulder) * upper_len * dir_unit +
                np.sin(angle_shoulder) * upper_len * perp
            )
            elbow_pos = shoulder + elbow_vec
            elbow_candidates.append(elbow_pos)
        # 最初のフレームはhintに近い方、2フレーム目以降は前のelbow位置に近い方
        if i == 0:
            ref = elbow_hint
        else:
            ref = prev_elbow
        dists = [np.linalg.norm(e - ref) for e in elbow_candidates]
        if len(dists) == 0:
            # 面法線方向が定義できなければ一方のみ
            elbow_traj[i] = shoulder + upper_len * dir_unit
        else:
            minidx = np.argmin(dists)
            elbow_traj[i] = elbow_candidates[minidx]
        prev_elbow = elbow_traj[i]
        # 角度計算もそのまま
        x, y, z = dir_unit
        r = np.linalg.norm([x, y, z])
        theta = np.arccos(z / r)
        phi = np.arctan2(y, x)
        shoulder_angles[i, :] = [theta, phi, 0]
        cos_elbow = (upper_len**2 + fore_len**2 - d**2) / (2 * upper_len * fore_len)
        cos_elbow = np.clip(cos_elbow, -1.0, 1.0)
        elbow_angles[i] = np.pi - np.arccos(cos_elbow)
    return elbow_traj, shoulder_angles, elbow_angles

# ======= 肩の全関節角度を算出 =======
def calc_shoulder_angles(shoulder, elbow, wrist, up_vector=np.array([0,0,1])):
    humerus = elbow - shoulder
    forearm = wrist - elbow
    humerus_unit = norm(humerus)
    forearm_unit = norm(forearm)
    # 屈曲（sagittal）：Y-Z平面投影
    flexion = np.arctan2(humerus_unit[1], humerus_unit[2])
    # 外転（frontal）：X-Z平面投影
    abduction = np.arctan2(humerus_unit[0], humerus_unit[2])
    # 軸回旋：上腕長軸まわりの回旋
    upper_axis = humerus_unit
    forearm_proj = forearm_unit - np.dot(forearm_unit, upper_axis) * upper_axis
    ref_vec = np.cross(up_vector, upper_axis)
    ref_vec = norm(ref_vec)
    rotation = np.arctan2(np.dot(np.cross(ref_vec, forearm_proj), upper_axis), np.dot(ref_vec, forearm_proj))
    # 水平屈曲/伸展：肩から肘ベクトルのXY投影
    hum_proj = humerus_unit.copy()
    hum_proj[2] = 0
    horiz_angle = np.arctan2(hum_proj[1], hum_proj[0])
    return flexion, abduction, rotation, horiz_angle

# ======= GUI =======
class MinimumJerk3DGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("手躍度最小化(3D 2-link)モデル生成ツール")
        layout = QVBoxLayout()
        file_layout = QHBoxLayout()
        self.file_label = QLabel("trcファイル未選択")
        file_btn = QPushButton("trcファイル選択")
        file_btn.clicked.connect(self.open_file)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        layout.addLayout(file_layout)
        out_layout = QHBoxLayout()
        self.out_label = QLabel("出力先未選択")
        out_btn = QPushButton("出力先選択")
        out_btn.clicked.connect(self.open_output)
        out_layout.addWidget(self.out_label)
        out_layout.addWidget(out_btn)
        layout.addLayout(out_layout)
        marker_names = [
            ('上腕骨背側', 'DH_R'),
            ('上腕骨腹側', 'VH_R'),
            ('上腕骨外側上顆', 'LH_R'),
            ('上腕骨内側上顆', 'MH_R'),
            ('橈骨茎状突起', 'RL_R'),
            ('尺骨茎状突起', 'UL_R'),
            ('第2中手関節', 'M2_R'),
            ('第5中手関節', 'M5_R'),
        ]
        self.marker_inputs = {}
        marker_group = QGroupBox("マーカ名（trc列名に合わせて下さい）")
        marker_layout = QVBoxLayout()
        for jp, en in marker_names:
            hbox = QHBoxLayout()
            label = QLabel(jp)
            edit = QLineEdit(en)
            hbox.addWidget(label)
            hbox.addWidget(edit)
            marker_layout.addLayout(hbox)
            self.marker_inputs[en] = edit
        marker_group.setLayout(marker_layout)
        layout.addWidget(marker_group)
        self.run_btn = QPushButton("実行")
        self.run_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
                transition: background 0.2s;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:pressed {
                background-color: #357a38;
            }
        """)
        self.run_btn.clicked.connect(self.run)
        layout.addWidget(self.run_btn)
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.setLayout(layout)
        self.trc_path = None
        self.output_dir = None

        self.update_required_highlight()

    def update_required_highlight(self):
        if not self.trc_path:
            self.file_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_label.setStyleSheet("")
        if not self.output_dir:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイル選択", "", "TRC Files (*.trc)")
        if path:
            self.trc_path = path
            self.file_label.setText(os.path.basename(path))
        self.update_required_highlight()

    def open_output(self):
        path = QFileDialog.getExistingDirectory(self, "出力先選択", "")
        if path:
            self.output_dir = path
            self.out_label.setText(path)
        self.update_required_highlight()

    def run(self):
        self.update_required_highlight()
        if self.trc_path is None or self.output_dir is None:
            QMessageBox.warning(self, "警告", "trcファイルと出力先を選択してください")
            return
        marker_dict = {k: self.marker_inputs[k].text().strip() for k in self.marker_inputs}
        try:
            msg = main_process(self.trc_path, self.output_dir, marker_dict)
            self.preview.setText(msg)
            QMessageBox.information(self, "完了", "完了しました")
        except Exception as e:
            import traceback
            self.preview.setText(f"エラー: {e}\n{traceback.format_exc()}")

# ======= メイン処理 =======
def main_process(trc_path, output_dir, marker_dict):
    df = load_trc_file(trc_path)
    PCS, PCE, PCW, PCH = calc_joint_centers(df, marker_dict)
    upper_len = np.linalg.norm(PCE - PCS)
    fore_len  = np.linalg.norm(PCW - PCE)
    shoulder = PCS
    hand0 = PCH
    handN = (get_xyz(df, marker_dict['M2_R'])[-1] + get_xyz(df, marker_dict['M5_R'])[-1]) / 2
    direction = handN - shoulder
    direction = norm(direction)
    goal = shoulder + direction * (upper_len + fore_len)
    n_steps = 200
    T = 1.2
    traj, tvec = minimum_jerk_trajectory_3d(hand0, goal, n_steps, T)
    elbow_traj, _, elbow_angles = inverse_kinematics_3d_with_elbow_hint(shoulder, upper_len, fore_len, traj, PCE)
    # --- ここで全関節角度算出 ---
    sh_flex, sh_abd, sh_rot, sh_horiz = [], [], [], []
    for i in range(n_steps):
        flex, abd, rot, horiz = calc_shoulder_angles(shoulder, elbow_traj[i], traj[i])
        sh_flex.append(np.degrees(flex))
        sh_abd.append(np.degrees(abd))
        sh_rot.append(np.degrees(rot))
        sh_horiz.append(np.degrees(horiz))
    df_out = pd.DataFrame({
        "Time / s": tvec,
        "Hand_X / mm": traj[:,0], "Hand_Y / mm": traj[:,1], "Hand_Z / mm": traj[:,2],
        "Elbow_X / mm": elbow_traj[:,0], "Elbow_Y / mm": elbow_traj[:,1], "Elbow_Z / mm": elbow_traj[:,2],
        "Shoulder_Flexion / deg": sh_flex,
        "Shoulder_Abduction / deg": sh_abd,
        "Shoulder_Rotation / deg": sh_rot,
        "Shoulder_Horiz / deg": sh_horiz,
        "Elbow_Flexion / deg": np.degrees(elbow_angles)
    })
    outcsv = os.path.join(output_dir, "minimum_jerk_3d_trajectory.csv")
    df_out.to_csv(outcsv, index=False)

        # ==== 手先の速度・加速度・ジャーク算出 ====
    dt = np.gradient(tvec)  # 時間刻み
    pos = traj  # (n_steps, 3)

    vel = np.gradient(pos, axis=0) / dt[:, None]        # 速度
    acc = np.gradient(vel, axis=0) / dt[:, None]        # 加速度
    jerk = np.gradient(acc, axis=0) / dt[:, None]       # ジャーク

    # ノルム（大きさ）
    vel_norm = np.linalg.norm(vel, axis=1)
    acc_norm = np.linalg.norm(acc, axis=1)
    jerk_norm = np.linalg.norm(jerk, axis=1)

    # ピーク値・ピーク時刻
    vel_peak_idx = np.argmax(vel_norm)
    acc_peak_idx = np.argmax(acc_norm)
    jerk_peak_idx = np.argmax(jerk_norm)

    # CSV保存（位置・速度・加速度・ジャーク：全次元＆ノルム）
    df_motion = pd.DataFrame({
        "Time / s": tvec,
        "Hand_X / mm": pos[:,0],
        "Hand_Y / mm": pos[:,1],
        "Hand_Z / mm": pos[:,2],
        "Vel_X / mm/s": vel[:,0],
        "Vel_Y / mm/s": vel[:,1],
        "Vel_Z / mm/s": vel[:,2],
        "Vel_norm / mm/s": vel_norm,
        "Acc_X / mm/s2": acc[:,0],
        "Acc_Y / mm/s2": acc[:,1],
        "Acc_Z / mm/s2": acc[:,2],
        "Acc_norm / mm/s2": acc_norm,
        "Jerk_X / mm/s3": jerk[:,0],
        "Jerk_Y / mm/s3": jerk[:,1],
        "Jerk_Z / mm/s3": jerk[:,2],
        "Jerk_norm / mm/s3": jerk_norm,
    })
    outcsv_motion = os.path.join(output_dir, "hand_kinematics.csv")
    df_motion.to_csv(outcsv_motion, index=False)

    # ピーク値summaryも保存
    df_peaks = pd.DataFrame({
        "Type": ["Velocity", "Acceleration", "Jerk"],
        "Peak value": [vel_norm[vel_peak_idx], acc_norm[acc_peak_idx], jerk_norm[jerk_peak_idx]],
        "Peak time / s": [tvec[vel_peak_idx], tvec[acc_peak_idx], tvec[jerk_peak_idx]],
        "Peak frame": [vel_peak_idx, acc_peak_idx, jerk_peak_idx]
    })
    outcsv_peak = os.path.join(output_dir, "hand_kinematics_peaks.csv")
    df_peaks.to_csv(outcsv_peak, index=False)

    # ==== グラフ出力 ====
    # 位置xyz+軌道
    plt.figure(figsize=(8,5))
    plt.plot(tvec, pos[:,0], label="X")
    plt.plot(tvec, pos[:,1], label="Y")
    plt.plot(tvec, pos[:,2], label="Z")
    plt.xlabel('Time / s')
    plt.ylabel('Hand position / mm')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "hand_position.png"))
    plt.close()

    # 速度norm
    plt.figure(figsize=(8,5))
    plt.plot(tvec, vel_norm, label="Velocity norm")
    plt.scatter(tvec[vel_peak_idx], vel_norm[vel_peak_idx], color='r', label="Peak")
    plt.xlabel('Time / s')
    plt.ylabel('Velocity / mm/s')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "hand_velocity_norm.png"))
    plt.close()

    # 加速度norm
    plt.figure(figsize=(8,5))
    plt.plot(tvec, acc_norm, label="Acceleration norm")
    plt.scatter(tvec[acc_peak_idx], acc_norm[acc_peak_idx], color='r', label="Peak")
    plt.xlabel('Time / s')
    plt.ylabel('Acceleration / mm/s2')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "hand_acceleration_norm.png"))
    plt.close()

    # ジャークnorm
    plt.figure(figsize=(8,5))
    plt.plot(tvec, jerk_norm, label="Jerk norm")
    plt.scatter(tvec[jerk_peak_idx], jerk_norm[jerk_peak_idx], color='r', label="Peak")
    plt.xlabel('Time / s')
    plt.ylabel('Jerk / mm/s3')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "hand_jerk_norm.png"))
    plt.close()

    # 3D軌道図
    fig_xyz = plt.figure(figsize=(6,6))
    ax_xyz = fig_xyz.add_subplot(111, projection='3d')
    ax_xyz.plot(pos[:,0], pos[:,1], pos[:,2], label='Hand trajectory')
    ax_xyz.set_xlabel('X / mm')
    ax_xyz.set_ylabel('Y / mm')
    ax_xyz.set_zlabel('Z / mm')
    ax_xyz.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "hand_trajectory_3d.png"))
    plt.close()

        # ==== 各関節角度のグラフ出力 ====
    # 1枚に全ての角度
    plt.figure(figsize=(8,5))
    plt.plot(tvec, sh_flex, label='Shoulder Flexion')
    plt.plot(tvec, sh_abd, label='Shoulder Abduction')
    plt.plot(tvec, sh_rot, label='Shoulder Rotation')
    plt.plot(tvec, sh_horiz, label='Shoulder Horizontal Flex/Ext')
    plt.plot(tvec, np.degrees(elbow_angles), label='Elbow Flexion')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "joint_angles_all.png"))
    plt.close()

    # 個別グラフ
    # 肩屈曲
    plt.figure()
    plt.plot(tvec, sh_flex, label='Shoulder Flexion')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_flexion.png"))
    plt.close()

    # 肩外転
    plt.figure()
    plt.plot(tvec, sh_abd, label='Shoulder Abduction')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_abduction.png"))
    plt.close()

    # 肩軸回旋
    plt.figure()
    plt.plot(tvec, sh_rot, label='Shoulder Rotation')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_rotation.png"))
    plt.close()

    # 肩水平屈曲/伸展
    plt.figure()
    plt.plot(tvec, sh_horiz, label='Shoulder Horizontal Flex/Ext')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_horizontal_flexion.png"))
    plt.close()

    # 肘屈曲
    plt.figure()
    plt.plot(tvec, np.degrees(elbow_angles), label='Elbow Flexion')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "elbow_flexion.png"))
    plt.close()

    # ---- 3D軌道可視化 ----
    plt.figure()
    ax = plt.axes(projection='3d')
    ax.plot3D(traj[:,0], traj[:,1], traj[:,2], label='Hand')
    ax.plot3D(elbow_traj[:,0], elbow_traj[:,1], elbow_traj[:,2], label='Elbow')
    ax.scatter(shoulder[0], shoulder[1], shoulder[2], color='r', label='Shoulder')
    ax.set_xlabel('X / mm'); ax.set_ylabel('Y / mm'); ax.set_zlabel('Z / mm')
    ax.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "minimum_jerk_3d_trajectory.png"))
    plt.close()

    # ---- 2リンクアニメ ----
    all_x = np.concatenate([[shoulder[0]], elbow_traj[:,0], traj[:,0]])
    all_y = np.concatenate([[shoulder[1]], elbow_traj[:,1], traj[:,1]])
    all_z = np.concatenate([[shoulder[2]], elbow_traj[:,2], traj[:,2]])

    margin = 20  # [mm] 好きなだけ余白
    x_min, x_max = np.min(all_x)-margin, np.max(all_x)+margin
    y_min, y_max = np.min(all_y)-margin, np.max(all_y)+margin
    z_min, z_max = np.min(all_z)-margin, np.max(all_z)+margin

    fig2 = plt.figure(figsize=(6, 6))
    ax2 = fig2.add_subplot(111, projection='3d')
    ax2.set_xlabel('X / mm')
    ax2.set_ylabel('Y / mm')
    ax2.set_zlabel('Z / mm')
    ax2.set_xlim(x_min, x_max)
    ax2.set_ylim(y_min, y_max)
    ax2.set_zlim(z_min, z_max)

    # 球のscatter（アップデート用）
    ball_shoulder = ax2.scatter([], [], [], s=400, color='r', label='Shoulder')
    ball_elbow = ax2.scatter([], [], [], s=400, color='g', label='Elbow')
    ball_hand = ax2.scatter([], [], [], s=600, color='b', label='Hand')
    upper_line, = ax2.plot([], [], [], 'k-', linewidth=4)
    forearm_line, = ax2.plot([], [], [], 'k-', linewidth=4)

    def update_spheres(i):
        sh = shoulder
        el = elbow_traj[i]
        ha = traj[i]
        ball_shoulder._offsets3d = ([sh[0]], [sh[1]], [sh[2]])
        ball_elbow._offsets3d = ([el[0]], [el[1]], [el[2]])
        ball_hand._offsets3d = ([ha[0]], [ha[1]], [ha[2]])
        upper_line.set_data([sh[0], el[0]], [sh[1], el[1]])
        upper_line.set_3d_properties([sh[2], el[2]])
        forearm_line.set_data([el[0], ha[0]], [el[1], ha[1]])
        forearm_line.set_3d_properties([el[2], ha[2]])
        return ball_shoulder, ball_elbow, ball_hand, upper_line, forearm_line

    ani2 = FuncAnimation(
        fig2, update_spheres, frames=n_steps, interval=1000*T/n_steps, blit=True
    )

    plt.show()

    # mp4出力
    try:
        from matplotlib.animation import FFMpegWriter
        ani2.save(os.path.join(output_dir, "minimum_jerk_3d_arm.mp4"), writer=FFMpegWriter(fps=30))
    except Exception as e:
        print("mp4出力でエラー:", e)

    # gif出力
    ani2.save(os.path.join(output_dir, "minimum_jerk_3d_arm.gif"), writer=PillowWriter(fps=30))
    plt.close(fig2)

    # --- メッセージを返す（これより後に描画は書かない）---
    msg = (
        f"--- モデル情報 ---\n"
        f"上腕長 / mm: {upper_len:.2f}\n"
        f"前腕長 / mm: {fore_len:.2f}\n"
        f"肩位置 (mm): {shoulder}\n"
        f"初期手位置 (mm): {hand0}\n"
        f"ゴール位置 (mm): {goal}\n"
        f"出力: {outcsv} およびPNG/GIF/MP4"
    )
    return msg

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = MinimumJerk3DGUI()
    w.show()
    sys.exit(app.exec_())
