import os
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QTextEdit, QLineEdit, QGroupBox, QCheckBox, QMessageBox
)
from scipy.signal import butter, filtfilt
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter, FFMpegWriter
from scipy.spatial.transform import Rotation as R

LABEL_JP_MAP = {
    'Shoulder Flexion': '肩屈曲',
    'Shoulder Abduction': '肩外転',
    'Shoulder Rotation': '肩回旋',
    'Shoulder Horizontal': '肩水平',
    'Elbow Flexion': '肘屈曲',
    'Elbow Abduction': '肘外転',
    'Elbow Rotation': '肘回旋',
    'Forearm Rotation': '前腕回旋',
    'Wrist Flexion': '手関節屈曲',
    'Wrist Abduction': '手関節橈屈',
    'Wrist Rotation': '手関節回旋',
}

# ===================== データ処理ユーティリティ =====================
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

def lowpass(data, fs, fc, order=4):
    nyq = 0.5 * fs
    Wn = fc / nyq
    b, a = butter(order, Wn, btype='low')
    if data.ndim == 1:
        return filtfilt(b, a, data)
    else:
        return np.vstack([filtfilt(b, a, data[:, i]) for i in range(data.shape[1])]).T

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
def get_humerus_frame(VH, DH, LH, MH):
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

# --- 4. 手座標系 ---
def get_hand_frame(RL, UL, M2, M5):
    X = norm(RL - UL)
    Z = norm(((RL + UL)/2) - ((M2 + M5)/2))
    Y = norm(np.cross(Z, X))
    Zp = norm(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=1)

def relative_rot(R1, R2):
    return np.matmul(R1.T, R2)

def calc_angle_between(v1, v2):
    dot = np.sum(v1 * v2, axis=1)
    norm1 = np.linalg.norm(v1, axis=1)
    norm2 = np.linalg.norm(v2, axis=1)
    cos_theta = np.clip(dot / (norm1 * norm2), -1.0, 1.0)
    theta = np.arccos(cos_theta)
    return np.rad2deg(theta)

# ===================== GUIクラス =====================
class UpperGUI(QWidget):
    def __init__(self, name="上肢動作関節角度解析"):
        super().__init__()
        self.setWindowTitle(name)
        layout = QVBoxLayout()

        # ファイル選択
        file_layout = QHBoxLayout()
        self.file_label = QLabel("trcファイル未選択")
        file_btn = QPushButton("trcファイル選択")
        file_btn.clicked.connect(self.open_file_dialog)
        file_clear_btn = QPushButton("解除")
        file_clear_btn.clicked.connect(self.clear_file_selection)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        file_layout.addWidget(file_clear_btn)
        layout.addLayout(file_layout)

        # フォルダ選択
        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("trcフォルダ未選択")
        folder_btn = QPushButton("trcフォルダ選択")
        folder_btn.clicked.connect(self.open_folder_dialog)
        folder_clear_btn = QPushButton("解除")
        folder_clear_btn.clicked.connect(self.clear_folder_selection_folder)
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(folder_btn)
        folder_layout.addWidget(folder_clear_btn)
        layout.addLayout(folder_layout)

        # マーカ名入力
        marker_names = [
            ('第7頸椎棘突起', 'C7'),
            ('胸骨頸切痕', 'SN'),
            ('胸骨剣結合', 'SS'),
            ('仙骨', 'Senkotsu'),
            ('右腸骨稜', 'chokotsuryo_R'),
            ('左腸骨稜', 'chokotsuryo_L'),
            ('右肩峰', 'kennpo_R'),
            ('左肩峰', 'kennpo_L'),
            ('上腕骨背側', 'DH_R'),
            ('上腕骨腹側', 'VH_R'),
            ('上腕骨外側上顆', 'LH_R'),
            ('上腕骨内側上顆', 'MH_R'),
            ('橈骨線状突起', 'RL_R'),
            ('尺骨線状突起', 'UL_R'),
            ('第2中手関節', 'M2_R'),
            ('第5中手関節', 'M5_R'),
            ('示指末節', 'yubi_R')
        ]
        self.marker_inputs = {}
        marker_group = QGroupBox("解剖学的特徴点マーカ名")
        marker_layout = QVBoxLayout()
        for jp_name, en_name in marker_names:
            hbox = QHBoxLayout()
            label = QLabel(jp_name)
            lineedit = QLineEdit(en_name)
            hbox.addWidget(label)
            hbox.addWidget(lineedit)
            marker_layout.addLayout(hbox)
            self.marker_inputs[en_name] = lineedit
        marker_group.setLayout(marker_layout)
        layout.addWidget(marker_group)

        # 出力先
        out_layout = QHBoxLayout()
        self.out_label = QLabel("出力先未選択")
        out_btn = QPushButton("出力先選択")
        out_btn.clicked.connect(self.open_output_dialog)
        out_layout.addWidget(self.out_label)
        out_layout.addWidget(out_btn)
        layout.addLayout(out_layout)

        # 出力オプション
        self.output_options = {}
        options = [
            ("肩・肘・手首・ジャーク CSV保存", "csv"),
            ("ローパス後CSV保存", "csv_lp"),
            ("ジャークCSV保存", "jerk_csv"),
            ("XY, XZ, YZ軌道PNG保存", "traj_png"),
            ("3D軌道アニメGIF/MP4保存", "traj_anim"),
            ("速度・ジャークピークPNG保存", "peak_png"),
            ("肘・手首角度グラフPNG保存", "angle_png"),
        ]
        output_group = QGroupBox("出力内容（全て初期値ON）")
        opt_layout = QVBoxLayout()
        for label, key in options:
            chk = QCheckBox(label)
            chk.setChecked(True)
            opt_layout.addWidget(chk)
            self.output_options[key] = chk
        output_group.setLayout(opt_layout)
        layout.addWidget(output_group)

        # 実行ボタン
        self.run_btn = QPushButton("解析実行")
        self.run_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50; color: white; border-radius: 12px;
                padding: 10px 24px; font-size: 16px; font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:pressed { background-color: #357a38; }
        """)
        self.run_btn.clicked.connect(self.run_analysis)
        layout.addWidget(self.run_btn)

        # プレビュー
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.setLayout(layout)

        # パス管理
        self.trc_path = None
        self.trc_folder_path = None
        self.output_dir = None

        self.update_required_highlight()

    # === 未選択項目は赤背景 ===
    def update_required_highlight(self):
        # ファイル
        if not self.trc_path:
            self.file_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_label.setStyleSheet("")
        # フォルダ
        if not self.trc_folder_path:
            self.folder_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.folder_label.setStyleSheet("")
        # 出力先
        if not self.output_dir:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイルを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.trc_path = path
            self.file_label.setText(f"選択: {os.path.basename(path)}")
            self.trc_folder_path = None
            self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "trcフォルダ選択", "")
        if folder:
            self.trc_folder_path = folder
            self.folder_label.setText(f"選択: {folder}")
            self.trc_path = None
            self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()

    def clear_file_selection(self):
        self.trc_path = None
        self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()
    
    def clear_folder_selection_folder(self):
        self.trc_folder_path = None
        self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def open_output_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダ選択", "")
        if path:
            self.output_dir = path
            self.out_label.setText(f"出力先: {path}")
        self.update_required_highlight()

    def run_analysis(self):
        # 1. 入力ファイル・出力先のバリデーション
        if (not self.trc_path and not self.trc_folder_path):
            QMessageBox.warning(self, "警告", "trcファイルまたはtrcフォルダを選択してください。")
            return
        if self.output_dir is None:
            QMessageBox.warning(self, "警告", "出力先を選択してください。")
            return

        # 2. パラメータ取得
        marker_dict = {k: self.marker_inputs[k].text() for k in self.marker_inputs}
        selected_outputs = {k: self.output_options[k].isChecked() for k in self.output_options}
        messages = []
        # 3. フォルダ or ファイル分岐
        if self.trc_folder_path:
            trc_files = [f for f in os.listdir(self.trc_folder_path) if f.endswith('.trc')]
            if not trc_files:
                QMessageBox.warning(self, "警告", "trcフォルダにtrcファイルがありません。")
                return
            for fname in trc_files:
                path = os.path.join(self.trc_folder_path, fname)
                try:
                    msg = analyze_upper_limb_motion(
                        trc_path=path,
                        output_base=self.output_dir,
                        marker_dict=marker_dict,
                        output_flags=selected_outputs
                    )
                    messages.append(f"{fname}: {msg}")
                except Exception as e:
                    import traceback
                    messages.append(f"{fname}: エラー {e}\n{traceback.format_exc()}")
        else:
            try:
                msg = analyze_upper_limb_motion(
                    trc_path=self.trc_path,
                    output_base=self.output_dir,
                    marker_dict=marker_dict,
                    output_flags=selected_outputs
                )
                messages.append(msg)
            except Exception as e:
                import traceback
                messages.append(f"エラー: {e}\n{traceback.format_exc()}")
        # 4. 表示＆完了通知
        self.preview.setText("\n".join(messages))
        QMessageBox.information(self, "完了", "解析処理が完了しました！")

# ===================== 解析メイン処理（省略なし） =====================
def analyze_upper_limb_motion(trc_path, output_base, marker_dict, output_flags):
    output_dirs = {
        'hand': os.path.join(output_base, '04_output_hand'),
        'wrist': os.path.join(output_base, '03_output_wrist'),
        'elbow': os.path.join(output_base, '02_output_elbow'),
        'shoulder': os.path.join(output_base, '01_output_shoulder'),
    }
    for d in output_dirs.values():
        os.makedirs(d, exist_ok=True)
    df = load_trc_file(trc_path)
    time = df['Time'].to_numpy()

    get = lambda k: get_xyz(df, marker_dict[k])
    PC7 = get('C7')
    PSN = get('SN')
    PSS = get('SS')
    Senkotsu = get('Senkotsu')
    chokotsuryo_R = get('chokotsuryo_R')
    chokotsuryo_L = get('chokotsuryo_L')
    kennpo_R = get('kennpo_R')
    kennpo_L = get('kennpo_L')
    DH_R = get('DH_R')
    VH_R = get('VH_R')
    LH_R = get('LH_R')
    MH_R = get('MH_R')
    RL_R = get('RL_R')
    UL_R = get('UL_R')
    M2_R = get('M2_R')
    M5_R = get('M5_R')
    yubi_R = get('yubi_R')

    marker_arrays = [PC7, PSN, PSS, Senkotsu, chokotsuryo_R, chokotsuryo_L, kennpo_R, kennpo_L,
                    DH_R, VH_R, LH_R, MH_R, RL_R, UL_R, M2_R, M5_R, yubi_R]
    n_points = len(time)
    valid_mask = np.ones(n_points, dtype=bool)
    for arr in marker_arrays:
        valid_mask &= ~np.isnan(arr).any(axis=1)
    for k, arr in zip(['PC7','PSN','PSS','Senkotsu','chokotsuryo_R','chokotsuryo_L','kennpo_R','kennpo_L','DH_R','VH_R','LH_R','MH_R','RL_R','UL_R','M2_R','M5_R','yubi_R'], marker_arrays):
        exec(f"{k} = arr[valid_mask]")

    time = time[valid_mask]
    n_points = len(time)
    dt = np.gradient(time)

    PCS = (VH_R + DH_R) / 2
    PCE = (LH_R + MH_R) / 2
    PCW = (RL_R + UL_R) / 2
    PCH = (M2_R + M5_R) / 2

    pos = PCH
    vel = np.gradient(pos, axis=0) / dt[:,None]
    acc = np.gradient(vel, axis=0) / dt[:,None]
    jerk = np.gradient(acc, axis=0) / dt[:,None]
    speed = np.linalg.norm(vel, axis=1)
    acc_mag = np.linalg.norm(acc, axis=1)
    jerk_mag = np.linalg.norm(jerk, axis=1)

    thorax_frames = np.stack([
        get_thorax_frame(Senkotsu[i], chokotsuryo_R[i], chokotsuryo_L[i], kennpo_R[i], kennpo_L[i])
        for i in range(n_points)
    ])
    humerus_frames = np.stack([get_humerus_frame(VH_R[i], DH_R[i], LH_R[i], MH_R[i]) for i in range(n_points)])
    forearm_frames = np.stack([get_forearm_frame(LH_R[i], MH_R[i], RL_R[i], UL_R[i]) for i in range(n_points)])
    hand_frames = np.stack([get_hand_frame(RL_R[i], UL_R[i], M2_R[i], M5_R[i]) for i in range(n_points)])

    shoulder_rot = np.zeros((n_points, 3, 3))
    elbow_rot = np.zeros((n_points, 3, 3))
    wrist_rot = np.zeros((n_points, 3, 3))
    for i in range(n_points):
        shoulder_rot[i] = relative_rot(thorax_frames[i], humerus_frames[i])
        elbow_rot[i]    = relative_rot(humerus_frames[i], forearm_frames[i])
        wrist_rot[i]    = relative_rot(forearm_frames[i], hand_frames[i])

    shoulder_euler = R.from_matrix(shoulder_rot).as_euler('xyz', degrees=True)
    elbow_euler    = R.from_matrix(elbow_rot).as_euler('xyz', degrees=True)
    wrist_euler    = R.from_matrix(wrist_rot).as_euler('xyz', degrees=True)

    # ---- [ここから追加] ----
    # 肩関節 水平屈曲/水平伸展の算出（肩甲上腕関節X軸 vs 上腕骨X軸）
    thorax_X = thorax_frames[:, :, 0]
    humerus_X = humerus_frames[:, :, 0]
    sh_horizontal_angle = calc_angle_between(thorax_X, humerus_X)  # deg

    # 前腕回旋（手のX軸 vs 前腕のX軸）
    forearm_X = forearm_frames[:, :, 0]
    hand_X = hand_frames[:, :, 0]
    forearm_rotation = calc_angle_between(forearm_X, hand_X)  # deg

    shoulder_vel = np.gradient(shoulder_euler, axis=0) / dt[:,None]
    elbow_vel    = np.gradient(elbow_euler, axis=0) / dt[:,None]
    wrist_vel    = np.gradient(wrist_euler, axis=0) / dt[:,None]
    shoulder_acc = np.gradient(shoulder_vel, axis=0) / dt[:,None]
    elbow_acc    = np.gradient(elbow_vel, axis=0) / dt[:,None]
    wrist_acc    = np.gradient(wrist_vel, axis=0) / dt[:,None]

    fs = 1 / np.median(np.diff(time))
    fc = 7.0
    pos_lp   = lowpass(pos, fs, fc)
    speed_lp = lowpass(speed, fs, fc)
    acc_lp   = lowpass(acc_mag, fs, fc)
    jerk_lp  = lowpass(jerk_mag, fs, fc)
    shoulder_euler_lp = lowpass(shoulder_euler, fs, fc)
    elbow_euler_lp    = lowpass(elbow_euler, fs, fc)
    wrist_euler_lp    = lowpass(wrist_euler, fs, fc)
    shoulder_vel_lp   = lowpass(shoulder_vel, fs, fc)
    elbow_vel_lp      = lowpass(elbow_vel, fs, fc)
    wrist_vel_lp      = lowpass(wrist_vel, fs, fc)
    shoulder_acc_lp   = lowpass(shoulder_acc, fs, fc)
    elbow_acc_lp      = lowpass(elbow_acc, fs, fc)
    wrist_acc_lp      = lowpass(wrist_acc, fs, fc)

    # --- CSV保存（追加列あり） ---
    if output_flags.get("csv", True):
        df_out = pd.DataFrame({
            'Time / s': time,
            'Hand_X / mm': pos[:,0],
            'Hand_Y / mm': pos[:,1],
            'Hand_Z / mm': pos[:,2],
            'Hand_Speed / mm/s': speed,
            'Hand_Accel / mm/s2': acc_mag,
            'Hand_Jerk / mm/s3': jerk_mag,
            # 肩
            'Shoulder_Flexion / deg':  shoulder_euler[:,0],
            'Shoulder_Abduction / deg':shoulder_euler[:,1],
            'Shoulder_Rotation / deg': shoulder_euler[:,2],
            'Shoulder_Horizontal / deg': sh_horizontal_angle,
            'Shoulder_Flexion_vel / deg/s':  shoulder_vel[:,0],
            'Shoulder_Abduction_vel / deg/s':shoulder_vel[:,1],
            'Shoulder_Rotation_vel / deg/s': shoulder_vel[:,2],
            'Shoulder_Flexion_acc / deg/s2':  shoulder_acc[:,0],
            'Shoulder_Abduction_acc / deg/s2':shoulder_acc[:,1],
            'Shoulder_Rotation_acc / deg/s2': shoulder_acc[:,2],
        })
        df_out.to_csv(os.path.join(output_dirs['shoulder'], 'joint_and_hand_all.csv'), index=False)

        df_elbow = pd.DataFrame({
            'Time / s': time,
            'Elbow_Flexion / deg':  elbow_euler[:,0],
            'Elbow_Abduction / deg':elbow_euler[:,1],
            'Elbow_Rotation / deg': elbow_euler[:,2],
            'Forearm_Rotation / deg': forearm_rotation,
            'Elbow_Flexion_vel / deg/s':  elbow_vel[:,0],
            'Elbow_Abduction_vel / deg/s':elbow_vel[:,1],
            'Elbow_Rotation_vel / deg/s': elbow_vel[:,2],
            'Elbow_Flexion_acc / deg/s2':  elbow_acc[:,0],
            'Elbow_Abduction_acc / deg/s2':elbow_acc[:,1],
            'Elbow_Rotation_acc / deg/s2': elbow_acc[:,2],
        })
        df_elbow.to_csv(os.path.join(output_dirs['elbow'], 'elbow_all.csv'), index=False)

        df_wrist = pd.DataFrame({
            'Time / s': time,
            'Wrist_Flexion / deg':  wrist_euler[:,0],    # 屈曲/伸展
            'Wrist_Abduction / deg':wrist_euler[:,1],    # 橈屈/尺屈
            'Wrist_Rotation / deg': wrist_euler[:,2],    # rotation(回外/回内とは別指標)
            'Wrist_Flexion_vel / deg/s':  wrist_vel[:,0],
            'Wrist_Abduction_vel / deg/s':wrist_vel[:,1],
            'Wrist_Rotation_vel / deg/s': wrist_vel[:,2],
            'Wrist_Flexion_acc / deg/s2':  wrist_acc[:,0],
            'Wrist_Abduction_acc / deg/s2':wrist_acc[:,1],
            'Wrist_Rotation_acc / deg/s2': wrist_acc[:,2],
        })
        df_wrist.to_csv(os.path.join(output_dirs['wrist'], 'wrist_all.csv'), index=False)


    # ローパス後もCSV保存
    if output_flags.get("csv_lp", True):
        df_shoulder_lp = pd.DataFrame({
            'Time / s': time,
            'Shoulder_Flexion_lp / deg':  shoulder_euler_lp[:,0],
            'Shoulder_Abduction_lp / deg':shoulder_euler_lp[:,1],
            'Shoulder_Rotation_lp / deg': shoulder_euler_lp[:,2],
            'Shoulder_Flexion_vel_lp / deg/s':  shoulder_vel_lp[:,0],
            'Shoulder_Abduction_vel_lp / deg/s':shoulder_vel_lp[:,1],
            'Shoulder_Rotation_vel_lp / deg/s': shoulder_vel_lp[:,2],
            'Shoulder_Flexion_acc_lp / deg/s2':  shoulder_acc_lp[:,0],
            'Shoulder_Abduction_acc_lp / deg/s2':shoulder_acc_lp[:,1],
            'Shoulder_Rotation_acc_lp / deg/s2': shoulder_acc_lp[:,2],
        })
        df_shoulder_lp.to_csv(os.path.join(output_dirs['shoulder'], 'shoulder_all_lp.csv'), index=False)
        df_elbow_lp = pd.DataFrame({
            'Time / s': time,
            'Elbow_Flexion_lp / deg':  elbow_euler_lp[:,0],
            'Elbow_Abduction_lp / deg':elbow_euler_lp[:,1],
            'Elbow_Rotation_lp / deg': elbow_euler_lp[:,2],
            'Elbow_Flexion_vel_lp / deg/s':  elbow_vel_lp[:,0],
            'Elbow_Abduction_vel_lp / deg/s':elbow_vel_lp[:,1],
            'Elbow_Rotation_vel_lp / deg/s': elbow_vel_lp[:,2],
            'Elbow_Flexion_acc_lp / deg/s2':  elbow_acc_lp[:,0],
            'Elbow_Abduction_acc_lp / deg/s2':elbow_acc_lp[:,1],
            'Elbow_Rotation_acc_lp / deg/s2': elbow_acc_lp[:,2],
        })
        df_elbow_lp.to_csv(os.path.join(output_dirs['elbow'], 'elbow_all_lp.csv'), index=False)
        df_wrist_lp = pd.DataFrame({
            'Time / s': time,
            'Wrist_Flexion_lp / deg':  wrist_euler_lp[:,0],
            'Wrist_Abduction_lp / deg':wrist_euler_lp[:,1],
            'Wrist_Rotation_lp / deg': wrist_euler_lp[:,2],
            'Wrist_Flexion_vel_lp / deg/s':  wrist_vel_lp[:,0],
            'Wrist_Abduction_vel_lp / deg/s':wrist_vel_lp[:,1],
            'Wrist_Rotation_vel_lp / deg/s': wrist_vel_lp[:,2],
            'Wrist_Flexion_acc_lp / deg/s2':  wrist_acc_lp[:,0],
            'Wrist_Abduction_acc_lp / deg/s2':wrist_acc_lp[:,1],
            'Wrist_Rotation_acc_lp / deg/s2': wrist_acc_lp[:,2],
        })
        df_wrist_lp.to_csv(os.path.join(output_dirs['wrist'], 'wrist_all_lp.csv'), index=False)

    # ジャークCSV
    if output_flags.get("jerk_csv", True):
        df_jerk = pd.DataFrame({
            'Time / s': time,
            'Hand_Jerk / mm/s3': jerk_mag,
            'Hand_Jerk_lp / mm/s3': jerk_lp,
        })
        df_jerk.to_csv(os.path.join(output_dirs['hand'], 'hand_jerk_all.csv'), index=False)

    # XY, XZ, YZ軌道グラフPNG
    if output_flags.get("traj_png", True):
        plt.figure()
        plt.plot(pos[:,0], pos[:,1])
        plt.xlabel('X / mm')
        plt.ylabel('Y / mm')
        plt.axis('equal')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_xy_水平面_trajectory.png'))
        plt.close()
        plt.figure()
        plt.plot(pos[:,0], pos[:,2])
        plt.xlabel('X / mm')
        plt.ylabel('Z / mm')
        plt.axis('equal')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_xz_矢状面_trajectory.png'))
        plt.close()
        plt.figure()
        plt.plot(pos[:,1], pos[:,2])
        plt.xlabel('Y / mm')
        plt.ylabel('Z / mm')
        plt.axis('equal')
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_yz_前額面_trajectory.png'))
        plt.close()

    # 3D軌道アニメ
    if output_flags.get("traj_anim", True):
        fig = plt.figure(figsize=(6,6))
        ax = fig.add_subplot(111, projection='3d')
        ax.set_xlabel('X / mm')
        ax.set_ylabel('Y / mm')
        ax.set_zlabel('Z / mm')
        ax.set_xlim(np.min(pos[:,0]), np.max(pos[:,0]))
        ax.set_ylim(np.min(pos[:,1]), np.max(pos[:,1]))
        ax.set_zlim(np.min(pos[:,2]), np.max(pos[:,2]))
        line, = ax.plot([], [], [], 'o-', lw=2)
        def update(i):
            line.set_data(pos[:i+1,0], pos[:i+1,1])
            line.set_3d_properties(pos[:i+1,2])
            return line,
        ani = FuncAnimation(fig, update, frames=n_points, interval=10, blit=True)
        ani.save(os.path.join(output_dirs['hand'], 'hand_3d_trajectory.mp4'), writer=FFMpegWriter(fps=30))
        ani.save(os.path.join(output_dirs['hand'], 'hand_3d_trajectory.gif'), writer=PillowWriter(fps=30))
        plt.close()

    # --- Handの速度・加速度・躍度 x, y, z成分グラフ出力 ---
    labels = ['X', 'Y', 'Z']
    for i in range(3):
        # 速度
        plt.figure()
        plt.plot(time, vel[:,i], label=f"Hand velocity {labels[i]}")
        plt.xlabel('Time / s')
        plt.ylabel(f"Velocity {labels[i]} / mm/s")
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.legend(frameon=False)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_velocity_{labels[i]}.png"))
        plt.close()

        # 加速度
        plt.figure()
        plt.plot(time, acc[:,i], label=f"Hand acceleration {labels[i]}")
        plt.xlabel('Time / s')
        plt.ylabel(f"Acceleration {labels[i]} / mm/s²")
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.legend(frameon=False)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_acceleration_{labels[i]}.png"))
        plt.close()

        # 躍度
        plt.figure()
        plt.plot(time, jerk[:,i], label=f"Hand jerk {labels[i]}")
        plt.xlabel('Time / s')
        plt.ylabel(f"Jerk {labels[i]} / mm/s³")
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.legend(frameon=False)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_jerk_{labels[i]}.png"))
        plt.close()

    # --- Handの速度・加速度・躍度 x, y, z成分：ローパス前後・重ね合わせ ---
    vel_lp = lowpass(vel, fs, fc)
    acc_lp = lowpass(acc, fs, fc)
    jerk_lp = lowpass(jerk, fs, fc)

    labels = ['X', 'Y', 'Z']
    units = [
        ("Velocity", "mm/s", "速度"),
        ("Acceleration", "mm/s²", "加速度"),
        ("Jerk", "mm/s³", "躍度"),
    ]
    # 速度
    for i in range(3):
        # ローパス前後の単独
        plt.figure()
        plt.plot(time, vel[:,i], label=f"Hand velocity {labels[i]} raw")
        plt.plot(time, vel_lp[:,i], label=f"Hand velocity {labels[i]} lp", linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel(f"Velocity {labels[i]} / mm/s")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_velocity_{labels[i]}_overlay.png"))
        plt.close()

    # 加速度
    for i in range(3):
        plt.figure()
        plt.plot(time, acc[:,i], label=f"Hand acceleration {labels[i]} raw")
        plt.plot(time, acc_lp[:,i], label=f"Hand acceleration {labels[i]} lp", linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel(f"Acceleration {labels[i]} / mm/s²")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_acceleration_{labels[i]}_overlay.png"))
        plt.close()

    # 躍度
    for i in range(3):
        plt.figure()
        plt.plot(time, jerk[:,i], label=f"Hand jerk {labels[i]} raw")
        plt.plot(time, jerk_lp[:,i], label=f"Hand jerk {labels[i]} lp", linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel(f"Jerk {labels[i]} / mm/s³")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_jerk_{labels[i]}_overlay.png"))
        plt.close()

    # ローパス後のみも単独で保存するなら↓（好みに応じて追加）
    for i in range(3):
        # 速度
        plt.figure()
        plt.plot(time, vel_lp[:,i], label=f"Hand velocity {labels[i]} lp")
        plt.xlabel('Time / s')
        plt.ylabel(f"Velocity {labels[i]} / mm/s")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_velocity_{labels[i]}_lp.png"))
        plt.close()
        # 加速度
        plt.figure()
        plt.plot(time, acc_lp[:,i], label=f"Hand acceleration {labels[i]} lp")
        plt.xlabel('Time / s')
        plt.ylabel(f"Acceleration {labels[i]} / mm/s²")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_acceleration_{labels[i]}_lp.png"))
        plt.close()
        # 躍度
        plt.figure()
        plt.plot(time, jerk_lp[:,i], label=f"Hand jerk {labels[i]} lp")
        plt.xlabel('Time / s')
        plt.ylabel(f"Jerk {labels[i]} / mm/s³")
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], f"hand_jerk_{labels[i]}_lp.png"))
        plt.close()


    # ピークPNG
    if output_flags.get("peak_png", True):
        idx_max_speed = np.argmax(speed)
        plt.figure()
        plt.plot(time, speed)
        plt.xlabel('Time / s')
        plt.ylabel('Hand Speed / mm/s')
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.axvline(time[idx_max_speed], color='red', linestyle='--', linewidth=2)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_speed_with_peak.png'))
        plt.close()

                # --- 追加：ローパスフィルタ単独 ---
        idx_max_speed_lp = np.argmax(speed_lp)
        plt.figure()
        plt.plot(time, speed_lp)
        plt.xlabel('Time / s')
        plt.ylabel('Hand Speed / mm/s')
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.axvline(time[idx_max_speed_lp], color='red', linestyle='--', linewidth=2)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_speed_with_peak_lp.png'))
        plt.close()

        # --- 追加：生信号＋ローパス信号重ね合わせ ---
        plt.figure()
        plt.plot(time, speed, label='raw')
        plt.plot(time, speed_lp, label='lp', linestyle='--')
        plt.axvline(time[idx_max_speed], color='red', linestyle='--', linewidth=2, label='peak (raw)')
        plt.axvline(time[idx_max_speed_lp], color='blue', linestyle='--', linewidth=2, label='peak (lp)')
        plt.xlabel('Time / s')
        plt.ylabel('Hand Speed / mm/s')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_speed_with_peak_overlay.png'))
        plt.close()

        idx_max_jerk = np.argmax(jerk_mag)
        plt.figure()
        plt.plot(time, jerk_mag)
        plt.xlabel('Time / s')
        plt.ylabel('Hand Jerk / mm/s3')
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.axvline(time[idx_max_jerk], color='red', linestyle='--', linewidth=2)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_jerk_with_peak.png'))
        plt.close()

                # --- 追加：ローパスフィルタ単独 ---
        idx_max_jerk_lp = np.argmax(jerk_lp)
        plt.figure()
        plt.plot(time, jerk_lp)
        plt.xlabel('Time / s')
        plt.ylabel('Hand Jerk / mm/s3')
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.axvline(time[idx_max_jerk_lp], color='red', linestyle='--', linewidth=2)
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_jerk_with_peak_lp.png'))
        plt.close()

        # --- 追加：生信号＋ローパス信号重ね合わせ ---
        plt.figure()
        plt.plot(time, jerk_mag, label='raw')
        plt.plot(time, jerk_lp, label='lp', linestyle='--')
        plt.axvline(time[idx_max_jerk], color='red', linestyle='--', linewidth=2, label='peak (raw)')
        plt.axvline(time[idx_max_jerk_lp], color='blue', linestyle='--', linewidth=2, label='peak (lp)')
        plt.xlabel('Time / s')
        plt.ylabel('Hand Jerk / mm/s3')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['hand'], 'hand_jerk_with_peak_overlay.png'))
        plt.close()

    # 肘・手首角度グラフ
    if output_flags.get("angle_png", True):
        plt.figure()
        plt.plot(time, elbow_euler[:,0], label='Elbow Flexion')
        plt.plot(time, elbow_euler[:,1], label='Elbow Abduction')
        plt.plot(time, elbow_euler[:,2], label='Elbow Rotation')
        plt.xlabel('Time / s')
        plt.ylabel('Elbow Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['elbow'], 'elbow_angles.png'))
        plt.close()

                # --- 肘個別 ---
        labels = ['Elbow Flexion', 'Elbow Abduction', 'Elbow Rotation']
        for i, label in enumerate(labels):
            plt.figure()
            plt.plot(time, elbow_euler[:,i])
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            jp = LABEL_JP_MAP[label]
            fname = f"{label.lower().replace(' ', '_')}_{jp}.png" 
            plt.savefig(os.path.join(output_dirs['elbow'], fname))
            plt.close()

        plt.figure()
        plt.plot(time, wrist_euler[:,0], label='Wrist Flexion')
        plt.plot(time, wrist_euler[:,1], label='Wrist Abduction')
        plt.plot(time, wrist_euler[:,2], label='Wrist Rotation')
        plt.xlabel('Time / s')
        plt.ylabel('Wrist Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['wrist'], 'wrist_angles.png'))
        plt.close()

                # --- 手首個別 ---
        labels = ['Wrist Flexion', 'Wrist Abduction', 'Wrist Rotation']
        for i, label in enumerate(labels):
            plt.figure()
            plt.plot(time, wrist_euler[:,i])
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            jp = LABEL_JP_MAP[label]
            fname = f"{label.lower().replace(' ', '_')}_{jp}.png" 
            plt.savefig(os.path.join(output_dirs['wrist'], fname))
            plt.close()

        # --- 肩まとめPNG ---
        plt.figure()
        plt.plot(time, shoulder_euler[:,0], label='Shoulder Flexion')
        plt.plot(time, shoulder_euler[:,1], label='Shoulder Abduction')
        plt.plot(time, shoulder_euler[:,2], label='Shoulder Rotation')
        plt.plot(time, sh_horizontal_angle, label='Shoulder Horizontal')
        plt.xlabel('Time / s')
        plt.ylabel('Shoulder Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['shoulder'], 'shoulder_angles.png'))
        plt.close()
        # --- 肩個別 ---
        labels = [
            ('Shoulder Flexion', shoulder_euler[:,0]),
            ('Shoulder Abduction', shoulder_euler[:,1]),
            ('Shoulder Rotation', shoulder_euler[:,2]),
            ('Shoulder Horizontal', sh_horizontal_angle)
        ]
        for label, arr in labels:
            plt.figure()
            plt.plot(time, arr)
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            jp = LABEL_JP_MAP[label]
            fname = f"{label.lower().replace(' ', '_')}_{jp}.png" 
            plt.savefig(os.path.join(output_dirs['shoulder'], fname))
            plt.close()

            # === ローパス有無の重ね合わせグラフの追加 ===

        # --- 肩まとめ ---
        plt.figure()
        plt.plot(time, shoulder_euler[:,0], label='Shoulder Flexion (raw)')
        plt.plot(time, shoulder_euler_lp[:,0], label='Shoulder Flexion (lp)', linestyle='--')
        plt.plot(time, shoulder_euler[:,1], label='Shoulder Abduction (raw)')
        plt.plot(time, shoulder_euler_lp[:,1], label='Shoulder Abduction (lp)', linestyle='--')
        plt.plot(time, shoulder_euler[:,2], label='Shoulder Rotation (raw)')
        plt.plot(time, shoulder_euler_lp[:,2], label='Shoulder Rotation (lp)', linestyle='--')
        plt.plot(time, sh_horizontal_angle, label='Shoulder Horizontal (raw)')
        sh_horizontal_angle_lp = lowpass(sh_horizontal_angle, fs, fc)
        plt.plot(time, sh_horizontal_angle_lp, label='Shoulder Horizontal (lp)', linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel('Shoulder Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['shoulder'], 'shoulder_angles_overlay.png'))
        plt.close()

        # --- 肩個別 ---
        labels = [
            ('Shoulder Flexion', shoulder_euler[:,0], shoulder_euler_lp[:,0]),
            ('Shoulder Abduction', shoulder_euler[:,1], shoulder_euler_lp[:,1]),
            ('Shoulder Rotation', shoulder_euler[:,2], shoulder_euler_lp[:,2]),
            ('Shoulder Horizontal', sh_horizontal_angle, sh_horizontal_angle_lp)
        ]
        for label, arr_raw, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_raw, label='raw')
            plt.plot(time, arr_lp, label='lp', linestyle='--')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_overlay.png'
            plt.savefig(os.path.join(output_dirs['shoulder'], fname))
            plt.close()

        # --- 肘まとめ ---
        plt.figure()
        plt.plot(time, elbow_euler[:,0], label='Elbow Flexion (raw)')
        plt.plot(time, elbow_euler_lp[:,0], label='Elbow Flexion (lp)', linestyle='--')
        plt.plot(time, elbow_euler[:,1], label='Elbow Abduction (raw)')
        plt.plot(time, elbow_euler_lp[:,1], label='Elbow Abduction (lp)', linestyle='--')
        plt.plot(time, elbow_euler[:,2], label='Elbow Rotation (raw)')
        plt.plot(time, elbow_euler_lp[:,2], label='Elbow Rotation (lp)', linestyle='--')
        forearm_rotation_lp = lowpass(forearm_rotation, fs, fc)
        plt.plot(time, forearm_rotation, label='Forearm Rotation (raw)')
        plt.plot(time, forearm_rotation_lp, label='Forearm Rotation (lp)', linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel('Elbow Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['elbow'], 'elbow_angles_overlay.png'))
        plt.close()

        # --- 肘個別 ---
        labels = [
            ('Elbow Flexion', elbow_euler[:,0], elbow_euler_lp[:,0]),
            ('Elbow Abduction', elbow_euler[:,1], elbow_euler_lp[:,1]),
            ('Elbow Rotation', elbow_euler[:,2], elbow_euler_lp[:,2]),
            ('Forearm Rotation', forearm_rotation, forearm_rotation_lp)
        ]
        for label, arr_raw, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_raw, label='raw')
            plt.plot(time, arr_lp, label='lp', linestyle='--')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_overlay.png'
            plt.savefig(os.path.join(output_dirs['elbow'], fname))
            plt.close()

        # --- 手首まとめ ---
        plt.figure()
        plt.plot(time, wrist_euler[:,0], label='Wrist Flexion (raw)')
        plt.plot(time, wrist_euler_lp[:,0], label='Wrist Flexion (lp)', linestyle='--')
        plt.plot(time, wrist_euler[:,1], label='Wrist Abduction (raw)')
        plt.plot(time, wrist_euler_lp[:,1], label='Wrist Abduction (lp)', linestyle='--')
        plt.plot(time, wrist_euler[:,2], label='Wrist Rotation (raw)')
        plt.plot(time, wrist_euler_lp[:,2], label='Wrist Rotation (lp)', linestyle='--')
        plt.xlabel('Time / s')
        plt.ylabel('Wrist Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['wrist'], 'wrist_angles_overlay.png'))
        plt.close()

        # --- 手首個別 ---
        labels = [
            ('Wrist Flexion', wrist_euler[:,0], wrist_euler_lp[:,0]),
            ('Wrist Abduction', wrist_euler[:,1], wrist_euler_lp[:,1]),
            ('Wrist Rotation', wrist_euler[:,2], wrist_euler_lp[:,2])
        ]
        for label, arr_raw, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_raw, label='raw')
            plt.plot(time, arr_lp, label='lp', linestyle='--')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_overlay.png'
            plt.savefig(os.path.join(output_dirs['wrist'], fname))
            plt.close()

        # --- ローパスのみ：肩まとめ ---
        plt.figure()
        plt.plot(time, shoulder_euler_lp[:,0], label='Shoulder Flexion (lp)')
        plt.plot(time, shoulder_euler_lp[:,1], label='Shoulder Abduction (lp)')
        plt.plot(time, shoulder_euler_lp[:,2], label='Shoulder Rotation (lp)')
        plt.plot(time, sh_horizontal_angle_lp, label='Shoulder Horizontal (lp)')
        plt.xlabel('Time / s')
        plt.ylabel('Shoulder Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['shoulder'], 'shoulder_angles_lp.png'))
        plt.close()

        # --- ローパスのみ：肩個別 ---
        labels = [
            ('Shoulder Flexion', shoulder_euler_lp[:,0]),
            ('Shoulder Abduction', shoulder_euler_lp[:,1]),
            ('Shoulder Rotation', shoulder_euler_lp[:,2]),
            ('Shoulder Horizontal', sh_horizontal_angle_lp)
        ]
        for label, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_lp, label='lp')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_lp.png'
            plt.savefig(os.path.join(output_dirs['shoulder'], fname))
            plt.close()

        # --- ローパスのみ：肘まとめ ---
        plt.figure()
        plt.plot(time, elbow_euler_lp[:,0], label='Elbow Flexion (lp)')
        plt.plot(time, elbow_euler_lp[:,1], label='Elbow Abduction (lp)')
        plt.plot(time, elbow_euler_lp[:,2], label='Elbow Rotation (lp)')
        plt.plot(time, forearm_rotation_lp, label='Forearm Rotation (lp)')
        plt.xlabel('Time / s')
        plt.ylabel('Elbow Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['elbow'], 'elbow_angles_lp.png'))
        plt.close()

        # --- ローパスのみ：肘個別 ---
        labels = [
            ('Elbow Flexion', elbow_euler_lp[:,0]),
            ('Elbow Abduction', elbow_euler_lp[:,1]),
            ('Elbow Rotation', elbow_euler_lp[:,2]),
            ('Forearm Rotation', forearm_rotation_lp)
        ]
        for label, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_lp, label='lp')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_lp.png'
            plt.savefig(os.path.join(output_dirs['elbow'], fname))
            plt.close()

        # --- ローパスのみ：手首まとめ ---
        plt.figure()
        plt.plot(time, wrist_euler_lp[:,0], label='Wrist Flexion (lp)')
        plt.plot(time, wrist_euler_lp[:,1], label='Wrist Abduction (lp)')
        plt.plot(time, wrist_euler_lp[:,2], label='Wrist Rotation (lp)')
        plt.xlabel('Time / s')
        plt.ylabel('Wrist Angle / deg')
        plt.legend(frameon=False)
        plt.xlim(np.nanmin(time), np.nanmax(time))
        plt.tight_layout()
        plt.savefig(os.path.join(output_dirs['wrist'], 'wrist_angles_lp.png'))
        plt.close()

        # --- ローパスのみ：手首個別 ---
        labels = [
            ('Wrist Flexion', wrist_euler_lp[:,0]),
            ('Wrist Abduction', wrist_euler_lp[:,1]),
            ('Wrist Rotation', wrist_euler_lp[:,2])
        ]
        for label, arr_lp in labels:
            plt.figure()
            plt.plot(time, arr_lp, label='lp')
            plt.xlabel('Time / s')
            plt.ylabel(f'{label} / deg')
            plt.legend(frameon=False)
            plt.xlim(np.nanmin(time), np.nanmax(time))
            plt.tight_layout()
            fname = label.lower().replace(' ', '_') + '_lp.png'
            plt.savefig(os.path.join(output_dirs['wrist'], fname))
            plt.close()



    return "完了しました（選択された内容のみ出力）"

# ===================== 起動 =====================
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = UpperGUI()
    w.show()
    sys.exit(app.exec_())
