import os
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QTextEdit, QLineEdit, QGroupBox, QMessageBox
)
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

# --- データ読み込み・座標算出ユーティリティ ---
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

def calc_joint_centers(df, marker_dict):
    PCS = (get_xyz(df, marker_dict['VH_R'])[0] + get_xyz(df, marker_dict['DH_R'])[0]) / 2  # shoulder
    PCE = (get_xyz(df, marker_dict['LH_R'])[0] + get_xyz(df, marker_dict['MH_R'])[0]) / 2  # elbow
    PCW = (get_xyz(df, marker_dict['RL_R'])[0] + get_xyz(df, marker_dict['UL_R'])[0]) / 2  # wrist
    PCH = (get_xyz(df, marker_dict['M2_R'])[0] + get_xyz(df, marker_dict['M5_R'])[0]) / 2  # hand
    return PCS, PCE, PCW, PCH

# --- 3D順運動学（肩座標系、上腕・前腕長, θ1, θ2） ---
def forward_kinematics_3d(shoulder, upper_len, fore_len, theta1_list, theta2_list, normal):
    """
    θ1: elevation (上腕の仰角, [0, pi])
    θ2: 肘屈曲角 [0, pi]
    normal: 水平面法線ベクトル（[0,0,1]を推奨）
    """
    N = len(theta1_list)
    hand_traj = np.zeros((N, 3))
    elbow_traj = np.zeros((N, 3))
    # 肩からz軸方向を法線（上方向）とみなし、x軸は適当な基準
    z_axis = norm(normal)
    # y軸は水平方向（x, y, zで右手系）
    x_axis = np.array([1,0,0]) if abs(z_axis[0]) < 0.99 else np.array([0,1,0])
    y_axis = np.cross(z_axis, x_axis)
    y_axis = norm(y_axis)
    x_axis = np.cross(y_axis, z_axis)
    x_axis = norm(x_axis)
    R_base = np.stack([x_axis, y_axis, z_axis], axis=1)
    for i in range(N):
        theta1 = theta1_list[i]
        theta2 = theta2_list[i]
        # 上腕方向
        # - θ1=0ならz軸方向, θ1増加で平面から下がる
        dir_upper = (
            np.sin(theta1)*x_axis +
            np.cos(theta1)*z_axis
        )
        elbow = shoulder + upper_len * dir_upper
        elbow_traj[i] = elbow
        # 前腕はelbowからさらにz軸まわりにtheta2回転（平面内で屈曲）
        # 基準面をx-z平面と仮定
        # 肘角度theta2=0で直線（上腕と一直線）, theta2増加で屈曲
        dir_fore = (
            np.sin(theta1 + theta2)*x_axis +
            np.cos(theta1 + theta2)*z_axis
        )
        hand = elbow + fore_len * dir_fore
        hand_traj[i] = hand
    return hand_traj, elbow_traj

# --- 逆運動学：始点/終点のθ1, θ2計算 ---
def inverse_kinematics_3d(shoulder, upper_len, fore_len, hand):
    # 肩→手のベクトル
    vec = hand - shoulder
    d = np.linalg.norm(vec)
    d = np.clip(d, 1e-8, upper_len + fore_len - 1e-5)
    # θ1: elevation
    theta1 = np.arccos(vec[2] / d)
    # law of cosines
    cos_elbow = (upper_len**2 + fore_len**2 - d**2) / (2 * upper_len * fore_len)
    cos_elbow = np.clip(cos_elbow, -1.0, 1.0)
    theta2 = np.pi - np.arccos(cos_elbow)  # 肘角
    return theta1, theta2

# --- 最小トルク変化3D二関節最適化 ---
def minimum_torque_change_2dof(
    theta1_0, theta1_f, theta2_0, theta2_f,
    N=200, T=1.2, I1=0.25, I2=0.15, b1=0.2, b2=0.15
):
    dt = T / (N - 1)
    # 変数：中間点のθ1, θ2（始点・終点は拘束）
    # 変数数: 2*(N-2)
    def cost(x):
        # x = [theta1_1, ..., theta1_{N-2}, theta2_1, ..., theta2_{N-2}]
        theta1 = np.zeros(N)
        theta2 = np.zeros(N)
        theta1[0], theta1[-1] = theta1_0, theta1_f
        theta2[0], theta2[-1] = theta2_0, theta2_f
        theta1[1:-1] = x[:N-2]
        theta2[1:-1] = x[N-2:]
        theta1_dot = np.gradient(theta1, dt)
        theta1_ddot = np.gradient(theta1_dot, dt)
        theta2_dot = np.gradient(theta2, dt)
        theta2_ddot = np.gradient(theta2_dot, dt)
        tau1 = I1 * theta1_ddot + b1 * theta1_dot
        tau2 = I2 * theta2_ddot + b2 * theta2_dot
        tau1_dot = np.gradient(tau1, dt)
        tau2_dot = np.gradient(tau2, dt)
        J = np.sum(tau1_dot**2 + tau2_dot**2) * dt
        return J

    # 拘束：初期・終端の速度・加速度 = 0
    def constraint_eq(x):
        theta1 = np.zeros(N)
        theta2 = np.zeros(N)
        theta1[0], theta1[-1] = theta1_0, theta1_f
        theta2[0], theta2[-1] = theta2_0, theta2_f
        theta1[1:-1] = x[:N-2]
        theta2[1:-1] = x[N-2:]
        dt = T / (N - 1)
        theta1_dot = np.gradient(theta1, dt)
        theta1_ddot = np.gradient(theta1_dot, dt)
        theta2_dot = np.gradient(theta2, dt)
        theta2_ddot = np.gradient(theta2_dot, dt)
        # 始点・終点の速度/加速度=0
        cons = [
            theta1_dot[0], theta1_dot[-1], theta1_ddot[0], theta1_ddot[-1],
            theta2_dot[0], theta2_dot[-1], theta2_ddot[0], theta2_ddot[-1]
        ]
        return np.array(cons)

    # 初期値：線形補間
    x0 = np.concatenate([
        np.linspace(theta1_0, theta1_f, N)[1:-1],
        np.linspace(theta2_0, theta2_f, N)[1:-1]
    ])
    from scipy.optimize import minimize
    constraints = {'type': 'eq', 'fun': constraint_eq}
    res = minimize(
        cost, x0, method='SLSQP', constraints=constraints, options={'ftol':1e-7, 'disp': False, 'maxiter': 500}
    )
    # 結果
    theta1 = np.zeros(N)
    theta2 = np.zeros(N)
    theta1[0], theta1[-1] = theta1_0, theta1_f
    theta2[0], theta2[-1] = theta2_0, theta2_f
    theta1[1:-1] = res.x[:N-2]
    theta2[1:-1] = res.x[N-2:]
    tvec = np.linspace(0, T, N)
    return tvec, theta1, theta2

# --- メイン処理 ---
def main_process(trc_path, output_dir, marker_dict):
    df = load_trc_file(trc_path)
    PCS, PCE, PCW, PCH = calc_joint_centers(df, marker_dict)
    upper_len = np.linalg.norm(PCE - PCS)
    fore_len  = np.linalg.norm(PCW - PCE)
    shoulder = PCS
    hand0 = PCH
    handN = (get_xyz(df, marker_dict['M2_R'])[-1] + get_xyz(df, marker_dict['M5_R'])[-1]) / 2

    # 逆運動学で始点/終点のθ1,θ2
    theta1_0, theta2_0 = inverse_kinematics_3d(shoulder, upper_len, fore_len, hand0)
    theta1_f, theta2_f = inverse_kinematics_3d(shoulder, upper_len, fore_len, handN)
    N = 200
    T = 1.2
    tvec, theta1_traj, theta2_traj = minimum_torque_change_2dof(
        theta1_0, theta1_f, theta2_0, theta2_f, N=N, T=T,
        I1=0.25, I2=0.15, b1=0.2, b2=0.15
    )
    # 順運動学で肘/手軌道復元
    normal = np.array([0,0,1])
    hand_traj, elbow_traj = forward_kinematics_3d(shoulder, upper_len, fore_len, theta1_traj, theta2_traj, normal)

    # --- 出力 ---
    df_out = pd.DataFrame({
        "Time / s": tvec,
        "Hand_X / mm": hand_traj[:,0], "Hand_Y / mm": hand_traj[:,1], "Hand_Z / mm": hand_traj[:,2],
        "Elbow_X / mm": elbow_traj[:,0], "Elbow_Y / mm": elbow_traj[:,1], "Elbow_Z / mm": elbow_traj[:,2],
        "Shoulder_Flexion / deg": np.degrees(theta1_traj),
        "Elbow_Flexion / deg": np.degrees(theta2_traj),
    })
    outcsv = os.path.join(output_dir, "minimum_torque_change_3d_trajectory.csv")
    df_out.to_csv(outcsv, index=False)

    # ==== 手先の速度・加速度・トルク・トルク変化算出 ====
    dt = np.gradient(tvec)
    pos = hand_traj
    vel = np.gradient(pos, axis=0) / dt[:, None]
    acc = np.gradient(vel, axis=0) / dt[:, None]
    vel_norm = np.linalg.norm(vel, axis=1)
    acc_norm = np.linalg.norm(acc, axis=1)

    # 各関節トルク・トルク変化
    I1, I2, b1, b2 = 0.25, 0.15, 0.2, 0.15
    theta1_dot = np.gradient(theta1_traj, tvec)
    theta2_dot = np.gradient(theta2_traj, tvec)
    theta1_ddot = np.gradient(theta1_dot, tvec)
    theta2_ddot = np.gradient(theta2_dot, tvec)
    tau1 = I1 * theta1_ddot + b1 * theta1_dot
    tau2 = I2 * theta2_ddot + b2 * theta2_dot
    tau1_dot = np.gradient(tau1, tvec)
    tau2_dot = np.gradient(tau2, tvec)
    tau1_abs = np.abs(tau1)
    tau2_abs = np.abs(tau2)
    tau1dot_abs = np.abs(tau1_dot)
    tau2dot_abs = np.abs(tau2_dot)

    # ピーク値・ピーク時刻
    vel_peak_idx = np.argmax(vel_norm)
    acc_peak_idx = np.argmax(acc_norm)

    # CSV保存（位置・速度・トルク系列）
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
        "Shoulder_Angle / deg": np.degrees(theta1_traj),
        "Elbow_Angle / deg": np.degrees(theta2_traj),
        "Tau1 / Nm": tau1,
        "Tau2 / Nm": tau2,
        "Tau1_dot / Nm/s": tau1_dot,
        "Tau2_dot / Nm/s": tau2_dot,
        "Tau1_abs / Nm": tau1_abs,
        "Tau2_abs / Nm": tau2_abs,
        "Tau1dot_abs / Nm/s": tau1dot_abs,
        "Tau2dot_abs / Nm/s": tau2dot_abs,
    })
    outcsv_motion = os.path.join(output_dir, "hand_kinematics.csv")
    df_motion.to_csv(outcsv_motion, index=False)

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

    # 各関節角度
    plt.figure(figsize=(8,5))
    plt.plot(tvec, np.degrees(theta1_traj), label='Shoulder Flexion')
    plt.plot(tvec, np.degrees(theta2_traj), label='Elbow Flexion')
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

    # トルク変化
    plt.figure(figsize=(8,5))
    plt.plot(tvec, tau1_dot, label='Shoulder Torque Change')
    plt.plot(tvec, tau2_dot, label='Elbow Torque Change')
    plt.xlabel('Time / s')
    plt.ylabel('Torque Change / Nm/s')
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "torque_change.png"))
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

    # 2リンクアニメ
    all_x = np.concatenate([[shoulder[0]], elbow_traj[:,0], hand_traj[:,0]])
    all_y = np.concatenate([[shoulder[1]], elbow_traj[:,1], hand_traj[:,1]])
    all_z = np.concatenate([[shoulder[2]], elbow_traj[:,2], hand_traj[:,2]])
    margin = 20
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
    ball_shoulder = ax2.scatter([], [], [], s=400, color='r', label='Shoulder')
    ball_elbow = ax2.scatter([], [], [], s=400, color='g', label='Elbow')
    ball_hand = ax2.scatter([], [], [], s=600, color='b', label='Hand')
    upper_line, = ax2.plot([], [], [], 'k-', linewidth=4)
    forearm_line, = ax2.plot([], [], [], 'k-', linewidth=4)
    def update_spheres(i):
        sh = shoulder
        el = elbow_traj[i]
        ha = hand_traj[i]
        ball_shoulder._offsets3d = ([sh[0]], [sh[1]], [sh[2]])
        ball_elbow._offsets3d = ([el[0]], [el[1]], [el[2]])
        ball_hand._offsets3d = ([ha[0]], [ha[1]], [ha[2]])
        upper_line.set_data([sh[0], el[0]], [sh[1], el[1]])
        upper_line.set_3d_properties([sh[2], el[2]])
        forearm_line.set_data([el[0], ha[0]], [el[1], ha[1]])
        forearm_line.set_3d_properties([el[2], ha[2]])
        return ball_shoulder, ball_elbow, ball_hand, upper_line, forearm_line
    ani2 = FuncAnimation(
        fig2, update_spheres, frames=N, interval=1000*T/N, blit=True
    )
    plt.show()
    try:
        from matplotlib.animation import FFMpegWriter
        ani2.save(os.path.join(output_dir, "minimum_torque_change_3d_arm.mp4"), writer=FFMpegWriter(fps=30))
    except Exception as e:
        print("mp4出力でエラー:", e)
    ani2.save(os.path.join(output_dir, "minimum_torque_change_3d_arm.gif"), writer=PillowWriter(fps=30))
    plt.close(fig2)

    msg = (
        f"--- モデル情報 ---\n"
        f"上腕長 / mm: {upper_len:.2f}\n"
        f"前腕長 / mm: {fore_len:.2f}\n"
        f"肩位置 (mm): {shoulder}\n"
        f"初期手位置 (mm): {hand0}\n"
        f"ゴール位置 (mm): {handN}\n"
        f"出力: {outcsv} およびPNG/GIF/MP4"
    )
    return msg

# --- GUIクラス ---
class MinimumTorqueChange3DGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("手最小トルク変化(3D 2-link)モデル生成ツール")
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

    # 必須項目が未選択なら赤背景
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

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = MinimumTorqueChange3DGUI()
    w.show()
    sys.exit(app.exec_())
