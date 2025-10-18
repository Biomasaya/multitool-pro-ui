import os
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QTextEdit, QLineEdit, QGroupBox, QMessageBox
)
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.animation import FFMpegWriter
from scipy.spatial.transform import Rotation as R

def euler_xyz_from_rotmat(Rmat):
    r = R.from_matrix(Rmat)
    angles = r.as_euler('xyz', degrees=True)
    return tuple(angles)

# ========== ユーティリティ ==========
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

# --- 1. 体幹座標系 ---
def get_thorax_frame(Senkotsu, chokotsuryo_R, chokotsuryo_L, kennpo_R, kennpo_L):
    # 骨盤中点
    pelvis_mid = (chokotsuryo_R + chokotsuryo_L) / 2
    # 剣結合中点
    kennpo_mid = (kennpo_R + kennpo_L) / 2

    # Y軸：Senkotsu→骨盤中点（前方）
    Y = norm(pelvis_mid - Senkotsu)
    # Z軸：骨盤中点→剣結合中点（上方）
    Z = norm(kennpo_mid - pelvis_mid)
    # X軸：chokotsuryo_L→R（右側方向）
    X = norm(chokotsuryo_R - chokotsuryo_L)

    # 必ず直交系を維持
    Y = norm(np.cross(Z, X))  # X, Zから直交Yを作る
    Z = norm(np.cross(X, Y))  # X, Yから直交Zを作る

    return np.stack([X, Y, Z], axis=1)

# --- 2. 上腕座標系 ---
def get_upperarm_frame(VH, DH, LH, MH):
    center_shoulder = (VH + DH) / 2
    center_elbow = (LH + MH) / 2
    Z = norm(center_shoulder - center_elbow)
    A = LH - MH
    Y = norm(np.cross(Z, A))
    X = norm(np.cross(Y, Z))
    Zp = norm(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=1)

# --- 3. 前腕座標系 ---
def get_forearm_frame(LH, MH, RL, UL):
    X = norm(LH - MH)
    Z = norm(((LH + MH)/2) - ((UL + RL)/2))
    Y = norm(np.cross(Z, X))
    Zp = norm(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=1)

def get_hand_frame(RL, UL, M2, M5):
    # X = RL - UL
    X = norm(RL - UL)
    # Z = ((RL+UL)/2) - ((M2+M5)/2)
    Z = norm(((RL + UL)/2) - ((M2 + M5)/2))
    Y = norm(np.cross(Z, X))
    Zp = norm(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=1)

def calc_joint_centers(df, marker_dict):
    PCS = (get_xyz(df, marker_dict['VH_R'])[0] + get_xyz(df, marker_dict['DH_R'])[0]) / 2  # shoulder
    PCE = (get_xyz(df, marker_dict['LH_R'])[0] + get_xyz(df, marker_dict['MH_R'])[0]) / 2  # elbow
    PCW = (get_xyz(df, marker_dict['RL_R'])[0] + get_xyz(df, marker_dict['UL_R'])[0]) / 2  # wrist
    PCH = (get_xyz(df, marker_dict['M2_R'])[0] + get_xyz(df, marker_dict['M5_R'])[0]) / 2  # hand
    return PCS, PCE, PCW, PCH

def minimum_jerk_trajectory_3d(start, goal, n_steps, T):
    t = np.linspace(0, T, n_steps)
    tau = t / T
    f = 10 * tau**3 - 15 * tau**4 + 6 * tau**5
    traj = start + np.outer(f, (goal - start))
    return traj, t

def shoulder_angles_bio(shoulder, elbow, hand, thorax_frame=None):
    """
    肩関節の屈曲・外転・軸回旋（ISB/臨床的定義）
    shoulder, elbow, hand: 各位置ベクトル（ndarray, shape=(3,)）
    thorax_frame: (3,3) ndarray, 体幹のX,Y,Z軸（get_thorax_frame出力をそのまま入れる）
    """
    humerus = elbow - shoulder
    forearm = hand - elbow

    if thorax_frame is None:
        # デフォルトはグローバル軸
        Zt = np.array([0, 0, 1])
        Yt = np.array([0, 1, 0])
        Xt = np.array([1, 0, 0])
    else:
        Xt, Yt, Zt = thorax_frame.T

    # 屈曲：体幹Y-Z平面内での上腕仰角（= Ytとhumerus, Ztとhumerusのarctan2）
    flex = np.degrees(np.arctan2(np.dot(humerus, Yt), np.dot(humerus, Zt)))
    # 外転：体幹X-Z平面内での上腕仰角
    abd = np.degrees(np.arctan2(np.dot(humerus, Xt), np.dot(humerus, Zt)))
    # 軸回旋：上腕軸中心での前腕捻じれ
    axis = humerus / (np.linalg.norm(humerus)+1e-8)
    fore_proj = forearm - np.dot(forearm, axis)*axis
    ref = Xt - np.dot(Xt, axis)*axis
    ref /= np.linalg.norm(ref) + 1e-8
    rot = np.degrees(np.arctan2(
        np.dot(np.cross(ref, fore_proj), axis),
        np.dot(ref, fore_proj)
    ))
    return flex, abd, rot


def ik_with_rom_and_best_elbow(shoulder, upper_len, fore_len, hand_traj, elbow_hint, rom):
    N = hand_traj.shape[0]
    elbow_traj = np.zeros((N, 3))
    all_valid_elbow = []
    for i in range(N):
        h = hand_traj[i]
        sh_vec = h - shoulder
        d = np.linalg.norm(sh_vec)
        d = np.clip(d, 1e-8, upper_len + fore_len - 1e-6)
        dir_unit = sh_vec / d
        ex = dir_unit
        a = (upper_len**2 - fore_len**2 + d**2) / (2*d)
        circle_center = shoulder + a * ex
        r = np.sqrt(max(upper_len**2 - a**2, 0))
        if abs(ex[0]) < 1e-8 and abs(ex[1]) < 1e-8:
            v1 = np.array([1,0,0])
        else:
            v1 = np.cross(ex, np.array([0,0,1]))
            v1 = v1 / np.linalg.norm(v1)
        v2 = np.cross(ex, v1)
        theta_all = np.linspace(0, 2*np.pi, 100)
        elbows = np.array([circle_center + r*(np.cos(th)*v1 + np.sin(th)*v2) for th in theta_all])
        valid = []
        for e in elbows:
            flex, abd, rot = shoulder_angles_bio(shoulder, e, h)
            in_flex = rom['flexion_min'] <= flex <= rom['flexion_max']
            in_abd = rom['abduction_min'] <= abd <= rom['abduction_max']
            in_rot = rom['rotation_min'] <= rot <= rom['rotation_max']
            if in_flex and in_abd and in_rot:
                valid.append(e)
        if len(valid) == 0:
            elbow_traj[i] = shoulder + upper_len*dir_unit
            all_valid_elbow.append(np.empty((0, 3)))
        else:
            valid = np.array(valid)
            ref = elbow_hint if i==0 else elbow_traj[i-1]
            dists = np.linalg.norm(valid - ref, axis=1)
            elbow_traj[i] = valid[np.argmin(dists)]
            all_valid_elbow.append(valid)
    return elbow_traj, all_valid_elbow

# ========== GUI ==========
class MinimumJerkSuper3DGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Minimum Jerk 3D 体幹基準モデル生成ツール")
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
            ('第7頸椎棘突起', 'C7'),
            ('胸骨頸切痕', 'SN'),
            ('胸骨剣結合', 'SS'),
            ('仙骨', 'Senkotsu'),
            ('右肩峰', 'kennpo_R'),
            ('左肩峰', 'kennpo_L'),
            ('右上前腸骨棘', 'chokotsuryo_R'),
            ('左上前腸骨棘', 'chokotsuryo_L'),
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
        self.rom_inputs = {}
        rom_defaults = {
            'flexion_min': -180, 'flexion_max': 180,
            'abduction_min': -180, 'abduction_max': 180,
            'rotation_min': -180, 'rotation_max': 180,
        }
        #     rom_defaults = {
        #     'flexion_min': -50, 'flexion_max': 180,
        #     'abduction_min': 0, 'abduction_max': 180,
        #     'rotation_min': -80, 'rotation_max': 60,
        # }
        rom_group = QGroupBox("肩可動域設定 (°deg)")
        rom_layout = QVBoxLayout()
        for label, key in [
            ('屈曲最小', 'flexion_min'), ('屈曲最大', 'flexion_max'),
            ('外転最小', 'abduction_min'), ('外転最大', 'abduction_max'),
            ('回旋最小', 'rotation_min'), ('回旋最大', 'rotation_max'),
        ]:
            hbox = QHBoxLayout()
            l = QLabel(label)
            e = QLineEdit(str(rom_defaults[key]))
            hbox.addWidget(l)
            hbox.addWidget(e)
            rom_layout.addLayout(hbox)
            self.rom_inputs[key] = e
        rom_group.setLayout(rom_layout)
        layout.addWidget(rom_group)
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
        if self.trc_path is None or self.output_dir is None:
            self.update_required_highlight()
            QMessageBox.warning(self, "警告", "trcファイルと出力先を選択してください")
            return
        marker_dict = {k: self.marker_inputs[k].text().strip() for k in self.marker_inputs}
        rom = {k: float(self.rom_inputs[k].text()) for k in self.rom_inputs}
        try:
            msg = main_process(self.trc_path, self.output_dir, marker_dict, rom)
            self.preview.setText(msg)
            QMessageBox.information(self, "完了", "完了しました")
        except Exception as e:
            import traceback
            self.preview.setText(f"エラー: {e}\n{traceback.format_exc()}")

# ========== main処理 ==========
def main_process(trc_path, output_dir, marker_dict, rom):
    df = load_trc_file(trc_path)
    n_steps = 200
    T = 1.2

    # --- 各初期点 ---
    PCS_0 = (get_xyz(df, marker_dict['VH_R'])[0] + get_xyz(df, marker_dict['DH_R'])[0]) / 2
    PCE_0 = (get_xyz(df, marker_dict['LH_R'])[0] + get_xyz(df, marker_dict['MH_R'])[0]) / 2
    PCW_0 = (get_xyz(df, marker_dict['RL_R'])[0] + get_xyz(df, marker_dict['UL_R'])[0]) / 2
    PCH_0 = (get_xyz(df, marker_dict['M2_R'])[0] + get_xyz(df, marker_dict['M5_R'])[0]) / 2

        # 体幹座標系（初期姿勢）
    Senkotsu_0 = get_xyz(df, marker_dict['Senkotsu'])[0]
    chokotsuryo_R_0 = get_xyz(df, marker_dict['chokotsuryo_R'])[0]
    chokotsuryo_L_0 = get_xyz(df, marker_dict['chokotsuryo_L'])[0]
    kennpo_R_0 = get_xyz(df, marker_dict['kennpo_R'])[0]
    kennpo_L_0 = get_xyz(df, marker_dict['kennpo_L'])[0]
    R_thorax_0 = get_thorax_frame(Senkotsu_0, chokotsuryo_R_0, chokotsuryo_L_0, kennpo_R_0, kennpo_L_0)

    # 肩関節角度（初期姿勢, 体幹基準）
    flex0, abd0, rot0 = shoulder_angles_bio(PCS_0, PCE_0, PCH_0, R_thorax_0)


    upper_len = np.linalg.norm(PCE_0 - PCS_0)
    fore_len  = np.linalg.norm(PCW_0 - PCE_0)
    shoulder = PCS_0
    hand0 = PCH_0
    handN = (get_xyz(df, marker_dict['M2_R'])[-1] + get_xyz(df, marker_dict['M5_R'])[-1]) / 2
    direction = norm(handN - shoulder)
    goal = shoulder + direction * (upper_len + fore_len)

    # --- 最小躍度軌道生成 ---
    traj, tvec = minimum_jerk_trajectory_3d(hand0, goal, n_steps, T)
    traj[0] = hand0

    # --- 肘軌道逆運動学 ---
    elbow_traj, _ = ik_with_rom_and_best_elbow(shoulder, upper_len, fore_len, traj, PCE_0, rom)

    # --- 関節角度計算 ---
    sh_flex, sh_abd, sh_rot = [], [], []
    el_flex, el_abd, el_rot = [], [], []

    shoulder_frames = []
    elbow_frames = []

    # 体幹中心（アニメ用）
    chokotsuryo_R_0 = get_xyz(df, marker_dict['chokotsuryo_R'])[0]
    chokotsuryo_L_0 = get_xyz(df, marker_dict['chokotsuryo_L'])[0]

    for i in range(n_steps):
        Senkotsu = get_xyz(df, marker_dict['Senkotsu'])[0]
        chokotsuryo_R = get_xyz(df, marker_dict['chokotsuryo_R'])[0]
        chokotsuryo_L = get_xyz(df, marker_dict['chokotsuryo_L'])[0]
        kennpo_R = get_xyz(df, marker_dict['kennpo_R'])[0]
        kennpo_L = get_xyz(df, marker_dict['kennpo_L'])[0]
        VH = shoulder + (get_xyz(df, marker_dict['VH_R'])[0] - PCS_0)
        DH = shoulder + (get_xyz(df, marker_dict['DH_R'])[0] - PCS_0)
        el = elbow_traj[i]
        ha = traj[i]
        LH = el + (get_xyz(df, marker_dict['LH_R'])[0] - PCE_0)
        MH = el + (get_xyz(df, marker_dict['MH_R'])[0] - PCE_0)
        RL = ha + (get_xyz(df, marker_dict['RL_R'])[0] - PCW_0)
        UL = ha + (get_xyz(df, marker_dict['UL_R'])[0] - PCW_0)

        # --- 各座標系 ---
        R_thorax = get_thorax_frame(Senkotsu, chokotsuryo_R, chokotsuryo_L, kennpo_R, kennpo_L)
        R_upper  = get_upperarm_frame(VH, DH, LH, MH)
        R_fore   = get_forearm_frame(LH, MH, RL, UL)

        # --- オイラー角（ISB: X→Y→Z＝屈曲→外転→軸回旋） ---
        R_shoulder = np.linalg.inv(R_thorax) @ R_upper
        sf, sa, sr = euler_xyz_from_rotmat(R_shoulder)
        sh_flex.append(sf)
        sh_abd.append(sa)
        sh_rot.append(sr)

        # --- 肘屈曲（上腕-前腕ベクトルで計算） ---
        hum = el - shoulder
        fore = ha - el
        dot_ef = np.clip(np.dot(hum, fore) / (np.linalg.norm(hum)*np.linalg.norm(fore)), -1.0, 1.0)
        ef_anat = np.degrees(np.arccos(dot_ef))
        el_flex.append(ef_anat)
        el_abd.append(0)
        el_rot.append(0)

        shoulder_frames.append(R_upper.copy())
        elbow_frames.append(R_fore.copy())

    # --- 出力 ---
    df_out = pd.DataFrame({
        "Time / s": tvec,
        "Hand_X / mm": traj[:,0], "Hand_Y / mm": traj[:,1], "Hand_Z / mm": traj[:,2],
        "Elbow_X / mm": elbow_traj[:,0], "Elbow_Y / mm": elbow_traj[:,1], "Elbow_Z / mm": elbow_traj[:,2],
        "Shoulder_Flexion / deg": sh_flex,
        "Shoulder_Abduction / deg": sh_abd,
        "Shoulder_Rotation / deg": sh_rot,
        "Elbow_Flexion / deg": el_flex,
        "Elbow_Abduction / deg": el_abd,
        "Elbow_Rotation / deg": el_rot,
    })
    outcsv = os.path.join(output_dir, "minimum_jerk_3d_trajectory.csv")
    df_out.to_csv(outcsv, index=False)

    # --- グラフ出力 ---
    plt.figure(figsize=(8,5))
    plt.plot(tvec, sh_flex, label='Shoulder Flexion')
    plt.plot(tvec, sh_abd, label='Shoulder Abduction')
    plt.plot(tvec, sh_rot, label='Shoulder Rotation')
    plt.plot(tvec, el_flex, label='Elbow Flexion')
    plt.plot(tvec, el_abd, label='Elbow Abduction')
    plt.plot(tvec, el_rot, label='Elbow Rotation')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "joint_angles_all.png"))
    plt.close()

    plt.figure()
    plt.plot(tvec, sh_flex, label='Shoulder Flexion')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.legend(frameon=False)
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_flexion_屈曲.png"))
    plt.close()

    plt.figure()
    plt.plot(tvec, sh_abd, label='Shoulder Abduction')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_abduction_外転.png"))
    plt.close()

    plt.figure()
    plt.plot(tvec, sh_rot, label='Shoulder Rotation')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "shoulder_rotation_軸回旋.png"))
    plt.close()

    plt.figure()
    plt.plot(tvec, el_flex, label='Elbow Flexion')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    plt.legend(frameon=False)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "elbow_flexion_屈曲伸展.png"))
    plt.close()

        # --- 追加：手先の軌道 ---
    # 軌道
    hand_xyz = traj  # (n_steps, 3)
    # 水平面（XY）、前額面（XZ）、矢状面（YZ）
    fig, ax = plt.subplots()
    ax.plot(hand_xyz[:, 0], hand_xyz[:, 1], label="Hand trajectory")
    ax.set_xlabel("X / mm")
    ax.set_ylabel("Y / mm")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_trajectory_XY.png"))
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.plot(hand_xyz[:, 0], hand_xyz[:, 2], label="Hand trajectory")
    ax.set_xlabel("X / mm")
    ax.set_ylabel("Z / mm")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_trajectory_XZ.png"))
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.plot(hand_xyz[:, 1], hand_xyz[:, 2], label="Hand trajectory")
    ax.set_xlabel("Y / mm")
    ax.set_ylabel("Z / mm")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_trajectory_YZ.png"))
    plt.close(fig)

    # --- 速度・加速度・躍度 ---
    # 速度
    dt = tvec[1] - tvec[0]
    vel = np.gradient(hand_xyz, axis=0) / dt      # (n_steps, 3)
    speed = np.linalg.norm(vel, axis=1)
    # 加速度
    acc = np.gradient(vel, axis=0) / dt
    acc_norm = np.linalg.norm(acc, axis=1)
    # 躍度
    jerk = np.gradient(acc, axis=0) / dt
    jerk_norm = np.linalg.norm(jerk, axis=1)

    # --- グラフ出力 ---
    fig, ax = plt.subplots()
    ax.plot(tvec, speed, label="Hand speed")
    ax.set_xlabel("Time / s")
    ax.set_ylabel("Speed / mm/s")
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_speed.png"))
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.plot(tvec, acc_norm, label="Hand acceleration")
    ax.set_xlabel("Time / s")
    ax.set_ylabel("Acceleration / mm/s²")
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_acceleration.png"))
    plt.close(fig)

    fig, ax = plt.subplots()
    ax.plot(tvec, jerk_norm, label="Hand jerk")
    ax.set_xlabel("Time / s")
    ax.set_ylabel("Jerk / mm/s³")
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_jerk.png"))
    plt.close(fig)

        # --- 躍度normの2乗のグラフ ---
    jerk_squared = jerk_norm ** 2
    fig, ax = plt.subplots()
    ax.plot(tvec, jerk_squared, label="Hand jerk squared")
    ax.set_xlabel("Time / s")
    ax.set_ylabel("Jerk squared / (mm/s³)²")
    plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "hand_jerk_squared.png"))
    plt.close(fig)

    # --- 躍度の2乗積分値（コスト関数）も計算 ---
    jerk2_cost = np.trapz(jerk_squared, tvec)
    print(f"[最小躍度コスト関数] 躍度norm^2の積分値: {jerk2_cost:.4f}")

    # --- x, y, z成分ごとの速度 ---
    labels = ['X', 'Y', 'Z']
    for i in range(3):
        fig, ax = plt.subplots()
        ax.plot(tvec, vel[:,i], label=f"Hand velocity {labels[i]}")
        ax.set_xlabel("Time / s")
        ax.set_ylabel(f"Velocity {labels[i]} / mm/s")
        ax.legend(frameon=False)
        plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
        fig.tight_layout()
        fig.savefig(os.path.join(output_dir, f"hand_velocity_{labels[i]}.png"))
        plt.close(fig)

    # --- x, y, z成分ごとの加速度 ---
    for i in range(3):
        fig, ax = plt.subplots()
        ax.plot(tvec, acc[:,i], label=f"Hand acceleration {labels[i]}")
        ax.set_xlabel("Time / s")
        ax.set_ylabel(f"Acceleration {labels[i]} / mm/s²")
        ax.legend(frameon=False)
        plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
        fig.tight_layout()
        fig.savefig(os.path.join(output_dir, f"hand_acceleration_{labels[i]}.png"))
        plt.close(fig)

    # --- x, y, z成分ごとの躍度 ---
    for i in range(3):
        fig, ax = plt.subplots()
        ax.plot(tvec, jerk[:,i], label=f"Hand jerk {labels[i]}")
        ax.set_xlabel("Time / s")
        ax.set_ylabel(f"Jerk {labels[i]} / mm/s³")
        ax.legend(frameon=False)
        plt.xlim(np.nanmin(tvec), np.nanmax(tvec))
        fig.tight_layout()
        fig.savefig(os.path.join(output_dir, f"hand_jerk_{labels[i]}.png"))
        plt.close(fig)

    # --- 3Dアニメーション（肩-肘-手のみ） ---
    thorax_origin = (chokotsuryo_R_0 + chokotsuryo_L_0) / 2
    all_x = np.concatenate([[shoulder[0]], elbow_traj[:,0], traj[:,0], [thorax_origin[0]]])
    all_y = np.concatenate([[shoulder[1]], elbow_traj[:,1], traj[:,1], [thorax_origin[1]]])
    all_z = np.concatenate([[shoulder[2]], elbow_traj[:,2], traj[:,2], [thorax_origin[2]]])
    margin = 20
    x_min, x_max = np.min(all_x)-margin, np.max(all_x)+margin
    y_min, y_max = np.min(all_y)-margin, np.max(all_y)+margin
    z_min, z_max = np.min(all_z)-margin, np.max(all_z)+margin

    # 体幹座標系を**ちゃんと6つの引数で**作る
    Senkotsu = get_xyz(df, marker_dict['Senkotsu'])[0]
    chokotsuryo_R = get_xyz(df, marker_dict['chokotsuryo_R'])[0]
    chokotsuryo_L = get_xyz(df, marker_dict['chokotsuryo_L'])[0]
    kennpo_R = get_xyz(df, marker_dict['kennpo_R'])[0]
    kennpo_L = get_xyz(df, marker_dict['kennpo_L'])[0]
    thorax_frame = get_thorax_frame(Senkotsu, chokotsuryo_R, chokotsuryo_L, kennpo_R, kennpo_L)

    X_axis = thorax_frame[:, 0]
    Y_axis = thorax_frame[:, 1]
    Z_axis = thorax_frame[:, 2]

    fig2 = plt.figure(figsize=(6, 6))
    ax2 = fig2.add_subplot(111, projection='3d')
    ax2.set_xlabel('X / mm')
    ax2.set_ylabel('Y / mm')
    ax2.set_zlabel('Z / mm')
    ax2.set_xlim(x_min, x_max)
    ax2.set_ylim(y_min, y_max)
    ax2.set_zlim(z_min, z_max)


    # 可視化マーカー
    # ax2.scatter(kennpo_R[0], kennpo_R[1], kennpo_R[2], c='red', s=70, label='kennpo_R')
    # ax2.scatter(kennpo_L[0], kennpo_L[1], kennpo_L[2], c='purple', s=70, label='kennpo_L')
    # ax2.scatter(Senkotsu[0], Senkotsu[1], Senkotsu[2], c='yellow', s=70, label='Senkotsu')
    # ax2.scatter(chokotsuryo_R_0[0], chokotsuryo_R_0[1], chokotsuryo_R_0[2], c='lime', s=70, label='chokotsuryo_R')
    # ax2.scatter(chokotsuryo_L_0[0], chokotsuryo_L_0[1], chokotsuryo_L_0[2], c='blue', s=70, label='chokotsuryo_L')


    axlen = 100
    ax2.quiver(
        thorax_origin[0], thorax_origin[1], thorax_origin[2],
        X_axis[0], X_axis[1], X_axis[2],
        length=axlen, color='r', arrow_length_ratio=0.2
    )
    ax2.quiver(
        thorax_origin[0], thorax_origin[1], thorax_origin[2],
        Y_axis[0], Y_axis[1], Y_axis[2],
        length=axlen, color='g', arrow_length_ratio=0.2
    )
    ax2.quiver(
        thorax_origin[0], thorax_origin[1], thorax_origin[2],
        Z_axis[0], Z_axis[1], Z_axis[2],
        length=axlen, color='b', arrow_length_ratio=0.2
    )
    ax2.text(*(thorax_origin + X_axis*axlen), "X", color='r', fontsize=12)
    ax2.text(*(thorax_origin + Y_axis*axlen), "Y", color='g', fontsize=12)
    ax2.text(*(thorax_origin + Z_axis*axlen), "Z", color='b', fontsize=12)

    # 関節位置アニメ
    ball_shoulder = ax2.scatter([], [], [], s=400, color='r', label='Shoulder')
    ball_elbow = ax2.scatter([], [], [], s=400, color='g', label='Elbow')
    ball_hand = ax2.scatter([], [], [], s=600, color='b', label='Hand')
    upper_line, = ax2.plot([], [], [], 'k-', linewidth=4)
    forearm_line, = ax2.plot([], [], [], 'k-', linewidth=4)

    sh_quivers = [ax2.quiver(0,0,0,0,0,0, length=30, color=c) for c in ['r','g','b']]
    el_quivers = [ax2.quiver(0,0,0,0,0,0, length=30, color=c) for c in ['r','g','b']]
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

        # --- 肩座標系 ---
        Ru = shoulder_frames[i]
        for j in range(3):
            sh_quivers[j].remove()  # 前のフレーム消す
            sh_quivers[j] = ax2.quiver(
                sh[0], sh[1], sh[2],
                Ru[0,j], Ru[1,j], Ru[2,j], length=30,
                color=['r','g','b'][j], arrow_length_ratio=0.2
            )
        # --- 肘座標系 ---
        Re = elbow_frames[i]
        for j in range(3):
            el_quivers[j].remove()
            el_quivers[j] = ax2.quiver(
                el[0], el[1], el[2],
                Re[0,j], Re[1,j], Re[2,j], length=30,
                color=['r','g','b'][j], arrow_length_ratio=0.2
            )
        return (ball_shoulder, ball_elbow, ball_hand, upper_line, forearm_line,
                *sh_quivers, *el_quivers)

    ani2 = FuncAnimation(
        fig2, update_spheres, frames=n_steps, interval=1000*T/n_steps, blit=False
    )
    plt.show()
    try:
        ani2.save(os.path.join(output_dir, "minimum_jerk_3d_arm.mp4"), writer=FFMpegWriter(fps=30))
    except Exception as e:
        print("mp4出力でエラー:", e)
    ani2.save(os.path.join(output_dir, "minimum_jerk_3d_arm.gif"), writer=PillowWriter(fps=30))
    plt.close(fig2)

    msg = (
        f"--- モデル情報 ---\n"
        f"上腕長 / mm: {upper_len:.2f}\n"
        f"前腕長 / mm: {fore_len:.2f}\n"
        f"肩位置 (mm): {shoulder}\n"
        f"初期手位置 (mm): {hand0}\n"
        f"ゴール位置 (mm): {goal}\n"
        f"\n"
        f"[初期姿勢 肩関節角度 / deg]\n"
        f"屈曲: {flex0:.2f}°\n"
        f"外転: {abd0:.2f}°\n"
        f"軸回旋: {rot0:.2f}°\n"
        f"\n"
        f"出力: {outcsv} およびPNG/mp4/gif"
    )
    return msg

# ========== 起動 ==========
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = MinimumJerkSuper3DGUI()
    w.show()
    sys.exit(app.exec_())