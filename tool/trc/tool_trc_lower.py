import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter, FFMpegWriter
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QLineEdit, QGroupBox, QTextEdit, QCheckBox, QMessageBox
)
from scipy.spatial.transform import Rotation as R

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
            raise ValueError(f"カラム {c} が存在しません！（マーカ名入力間違いの可能性）")
    return df[cols].to_numpy()

def norm(v):
    n = np.linalg.norm(v)
    if n < 1e-8:
        return np.zeros_like(v)
    return v / n

def get_pelvis_frame(R_IC, L_IC, R_GT, L_GT):
    """
    R_IC, L_IC, R_GT, L_GT : np.array shape=(3,)
    Returns: 3x3 pelvis rotation matrix
    """

    # ベクトルの重み付き和
    X_num = 0.5*(R_IC + R_GT) - 0.5*(L_IC + L_GT)
    X_den = np.linalg.norm(0.5*(R_IC + R_GT) - 0.5*(L_IC + L_GT))
    X = X_num / X_den

    Z_num = 0.5*(R_IC + L_IC) - 0.5*(R_GT + L_GT)
    Z_den = np.linalg.norm(0.5*(R_IC + L_IC) - 0.5*(R_GT + L_GT))
    Z = Z_num / Z_den

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    R_pelvis = np.column_stack((X, Y, Zp))
    return R_pelvis

# 右足
def get_R_thigh_frame(R_GT, R_LT, R_MT):
    """
    R_GT, R_LT, R_MT : np.array shape=(3,)
    Returns: 3x3 femur rotation matrix
    """

    # X軸
    X = R_LT - R_MT
    X = X / np.linalg.norm(X)

    # Z軸
    Z = R_GT - R_LT
    Z = Z / np.linalg.norm(Z)

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    R_femur = np.column_stack((X, Y, Zp))
    return R_femur

def get_R_shank_frame(R_LT, R_MT, R_LM, R_MM):
    """
    R_LT, R_MT, R_LM, R_MM : np.array shape=(3,)
    Returns: 3x3 tibia rotation matrix
    """

    # X軸
    X_num = 0.5*(R_LT + R_LM) - 0.5*(R_MT + R_MM)
    X_den = np.linalg.norm(0.5*(R_LT + R_LM) - 0.5*(R_MT + R_MM))
    X = X_num / X_den

    # Z軸
    Z_num = 0.5*(R_LT + R_MT) - 0.5*(R_LM + R_MM)
    Z_den = np.linalg.norm(0.5*(R_LT + R_MT) - 0.5*(R_LM + R_MM))
    Z = Z_num / Z_den

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    R_tibia = np.column_stack((X, Y, Zp))
    return R_tibia

def get_R_foot_frame(R_MM, R_LM, R_MT1, R_MT5):
    """
    R_LM, R_MM, R_MT1, R_MT5 : np.array shape=(3,)
    Returns: 3x3 tibia rotation matrix
    """

    # X軸
    X = R_LM - R_MM
    X = X / np.linalg.norm(X)

    # Z軸
    Z_num = 0.5*(R_LM + R_MM) - 0.5*(R_MT1 + R_MT5)
    Z_den = np.linalg.norm(0.5*(R_LM + R_MM) - 0.5*(R_MT1 + R_MT5))
    Z = Z_num / Z_den

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    R_foot = np.column_stack((X, Y, Zp))
    return R_foot

# 左足
def get_L_thigh_frame(L_GT, L_LT, L_MT):
    """
    L_GT, L_LT, L_MT : np.array shape=(3,)
    Returns: 3x3 femur rotation matrix
    """

    # X軸
    X = L_LT - L_MT
    X = X / np.linalg.norm(X)

    # Z軸
    Z = L_GT - L_LT
    Z = Z / np.linalg.norm(Z)

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    L_femur = np.column_stack((X, Y, Zp))
    return L_femur

def get_L_shank_frame(L_LT, L_MT, L_LM, L_MM):
    """
    L_LT, L_MT, L_LM, L_MM : np.array shape=(3,)
    Returns: 3x3 tibia rotation matrix
    """

    # X軸
    X_num = 0.5*(L_LT + L_LM) - 0.5*(L_MT + L_MM)
    X_den = np.linalg.norm(0.5*(L_LT + L_LM) - 0.5*(L_MT + L_MM))
    X = X_num / X_den

    # Z軸
    Z_num = 0.5*(L_LT + L_MT) - 0.5*(L_LM + L_MM)
    Z_den = np.linalg.norm(0.5*(L_LT + L_MT) - 0.5*(L_LM + L_MM))
    Z = Z_num / Z_den

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    L_tibia = np.column_stack((X, Y, Zp))
    return L_tibia

def get_L_foot_frame(L_MM, L_LM, L_MT1, L_MT5):
    """
    L_LM, L_MM, L_MT1, L_MT5 : np.array shape=(3,)
    Returns: 3x3 tibia rotation matrix
    """

    # X軸
    X = L_LM - L_MM
    X = X / np.linalg.norm(X)

    # Z軸
    Z_num = 0.5*(L_LM + L_MM) - 0.5*(L_MT1 + L_MT5)
    Z_den = np.linalg.norm(0.5*(L_LM + L_MM) - 0.5*(L_MT1 + L_MT5))
    Z = Z_num / Z_den

    # Y軸 = Z × X
    Y = np.cross(Z, X)
    Y = Y / np.linalg.norm(Y)

    # Z'軸 = X × Y
    Zp = np.cross(X, Y)
    Zp = Zp / np.linalg.norm(Zp)

    # 回転行列
    L_foot = np.column_stack((X, Y, Zp))
    return L_foot

def save_angle_results(out_dir, side, joint, time, euler, angle_labels, prefix):
    # side: "left" or "right", joint: "hip"/"knee"/"ankle"
    # 保存フォルダ作成
    joint_dir = os.path.join(out_dir, side, joint)
    os.makedirs(joint_dir, exist_ok=True)
    df_angle = pd.DataFrame({"Time / s": time})
    for i, lbl in enumerate(angle_labels):
        df_angle[f"{prefix}_{lbl} / deg"] = euler[:,i]
    df_angle.to_csv(os.path.join(joint_dir, f"{prefix}_angles.csv"), index=False)
    # 各軸グラフ
    for i, lbl in enumerate(angle_labels):
        plt.figure()
        plt.plot(time, euler[:,i])
        plt.xlabel('Time / s')
        plt.ylabel(f"{prefix}_{lbl} / deg")
        plt.tight_layout()
        plt.savefig(os.path.join(joint_dir, f"{prefix}_{lbl}.png"))
        plt.close()

def analyze_and_animate(trc_path, marker_dict, out_dir, 
                        save_gif=True, save_mp4=True, show_window=False):
    df = load_trc_file(trc_path)
    time = df['Time'].to_numpy()
    get = lambda k: get_xyz(df, marker_dict[k])

    # 両下肢＋骨盤のマーカ
    R_IC, L_IC = get('R_IC'), get('L_IC')
    R_GT, L_GT = get('R_GT'), get('L_GT')
    R_LE, R_ME = get('R_LE'), get('R_ME')
    R_LM, R_MM = get('R_LM'), get('R_MM')
    R_MT1, R_MT5 = get('R_MT1'), get('R_MT5')
    L_LE, L_ME = get('L_LE'), get('L_ME')
    L_LM, L_MM = get('L_LM'), get('L_MM')
    L_MT1, L_MT5 = get('L_MT1'), get('L_MT5')
    R_LT, L_LT = get('R_LT'), get('L_LT')
    R_MT, L_MT = get('R_MT'), get('L_MT')

    # 欠損行除去
    arrs = [R_IC, L_IC, R_GT, L_GT, R_LE, R_ME, R_LM, R_MM, R_MT1, R_MT5,
            L_LE, L_ME, L_LM, L_MM, L_MT1, L_MT5]
    valid_mask = np.ones(R_IC.shape[0], dtype=bool)
    for arr in arrs:
        valid_mask &= ~np.isnan(arr).any(axis=1)
    arrs = [arr[valid_mask] for arr in arrs]
    (R_IC, L_IC, R_GT, L_GT, R_LE, R_ME, R_LM, R_MM, R_MT1, R_MT5,
     L_LE, L_ME, L_LM, L_MM, L_MT1, L_MT5) = arrs
    time = time[valid_mask]
    n_points = len(time)

    # 座標系
    pelvis_frames = np.stack([get_pelvis_frame(R_IC[i], L_IC[i], R_GT[i], L_GT[i]) for i in range(n_points)])
    R_thigh_frames = np.stack([get_R_thigh_frame(R_GT[i], R_LT[i], R_MT[i]) for i in range(n_points)])
    R_shank_frames = np.stack([get_R_shank_frame(R_LT[i], R_MT[i], R_LM[i], R_MM[i]) for i in range(n_points)])
    R_foot_frames  = np.stack([get_R_foot_frame(R_MM[i], R_LM[i], R_MT1[i], R_MT5[i]) for i in range(n_points)])
    L_thigh_frames = np.stack([get_L_thigh_frame(L_GT[i], L_LT[i], L_MT[i]) for i in range(n_points)])
    L_shank_frames = np.stack([get_L_shank_frame(L_LT[i], L_MT[i], L_LM[i], L_MM[i]) for i in range(n_points)])
    L_foot_frames  = np.stack([get_L_foot_frame(L_MM[i], L_LM[i], L_MT1[i], L_MT5[i]) for i in range(n_points)])

    # オイラー角
    angle_labels = ["Flexion", "Abduction", "Rotation"]
    R_hip_euler   = R.from_matrix(np.matmul(np.transpose(pelvis_frames, (0,2,1)), R_thigh_frames)).as_euler('xyz', degrees=True)
    R_knee_euler  = R.from_matrix(np.matmul(np.transpose(R_thigh_frames, (0,2,1)), R_shank_frames)).as_euler('xyz', degrees=True)
    R_ankle_euler = R.from_matrix(np.matmul(np.transpose(R_shank_frames, (0,2,1)), R_foot_frames)).as_euler('xyz', degrees=True)
    L_hip_euler   = R.from_matrix(np.matmul(np.transpose(pelvis_frames, (0,2,1)), L_thigh_frames)).as_euler('xyz', degrees=True)
    L_knee_euler  = R.from_matrix(np.matmul(np.transpose(L_thigh_frames, (0,2,1)), L_shank_frames)).as_euler('xyz', degrees=True)
    L_ankle_euler = R.from_matrix(np.matmul(np.transpose(L_shank_frames, (0,2,1)), L_foot_frames)).as_euler('xyz', degrees=True)

    # ====== ここから符号反転 ======
    L_hip_euler[:,0] *= -1   # 左股関節 Flexion
    L_hip_euler[:,1] *= -1   # 左股関節 Abduction
    L_ankle_euler[:,1] *= -1 # 左足関節 Abduction
    L_ankle_euler[:,2] *= -1 # 左足関節 Rotation
    R_hip_euler[:,1] *= -1   # 右股関節 Abduction
    R_hip_euler[:,2] *= -1   # 右股関節 Rotation
    R_knee_euler[:,0] *= -1  # 右膝関節 Flexion
    R_knee_euler[:,2] *= -1  # 右膝関節 Rotation
    # ====== ここまで追加 ======

    # ==== 保存: 左右・関節ごと ====
    save_angle_results(out_dir, "right", "hip",   time, R_hip_euler,   angle_labels, "R_hip")
    save_angle_results(out_dir, "right", "knee",  time, R_knee_euler,  angle_labels, "R_knee")
    save_angle_results(out_dir, "right", "ankle", time, R_ankle_euler, angle_labels, "R_ankle")
    save_angle_results(out_dir, "left",  "hip",   time, L_hip_euler,   angle_labels, "L_hip")
    save_angle_results(out_dir, "left",  "knee",  time, L_knee_euler,  angle_labels, "L_knee")
    save_angle_results(out_dir, "left",  "ankle", time, L_ankle_euler, angle_labels, "L_ankle")

    # --- アニメーション ---
    marker_xyz = {
        "R_IC": R_IC, "L_IC": L_IC, "R_GT": R_GT, "L_GT": L_GT,
        "R_LE": R_LE, "R_ME": R_ME, "R_LM": R_LM, "R_MM": R_MM,
        "R_MT1": R_MT1, "R_MT5": R_MT5, "R_LT": R_LT, "R_MT": R_MT,
        "L_LE": L_LE, "L_ME": L_ME, "L_LM": L_LM, "L_MM": L_MM,
        "L_MT1": L_MT1, "L_MT5": L_MT5, "L_LT": L_LT, "L_MT": L_MT,
    }
    # --- 踵マーカもあれば追加（無い場合はコメントアウトでOK）---
    if 'R_CAL' in marker_dict:
        marker_xyz['R_CAL'] = get('R_CAL')
    if 'L_CAL' in marker_dict:
        marker_xyz['L_CAL'] = get('L_CAL')

    # --- 下記リストを完全コピーで使う ---
    pairs_and_colors = [
        # 体幹
        ('R_IC', 'L_IC', 'k'),
        ('R_IC', 'R_GT', 'k'),
        ('R_GT', 'L_GT', 'k'),
        ('L_IC', 'L_GT', 'k'),

        # 右大腿
        ('R_GT', 'R_LE', 'r'),
        ('R_GT', 'R_ME', 'r'),
        ('R_LE', 'R_ME', 'r'),

        # 右下腿
        ('R_LT', 'R_MT', 'darkorange'),
        ('R_LT', 'R_LM', 'darkorange'),
        ('R_MT', 'R_MM', 'darkorange'),
        ('R_LM', 'R_MM', 'darkorange'),

        # 右足部（踵がなければこの部分を省略/削除でOK）
        ('R_LM', 'R_MM', 'orange'),
        ('R_CAL', 'R_LM', 'orange'),
        ('R_CAL', 'R_MM', 'orange'),
        ('R_CAL', 'R_MT1', 'orange'),
        ('R_CAL', 'R_MT5', 'orange'),
        ('R_MM', 'R_MT1', 'orange'),
        ('R_LM', 'R_MT5', 'orange'),
        ('R_MT1', 'R_MT5', 'orange'),

        # 左大腿
        ('L_GT', 'L_LE', 'navy'),
        ('L_GT', 'L_ME', 'navy'),
        ('L_LE', 'L_ME', 'navy'),

        # 左下腿
        ('L_LT', 'L_MT', 'b'),
        ('L_LT', 'L_LM', 'b'),
        ('L_MT', 'L_MM', 'b'),
        ('L_LM', 'L_MM', 'b'),

        # 左足部（踵がなければこの部分を省略/削除でOK）
        ('L_LM', 'L_MM', 'deepskyblue'),
        ('L_CAL', 'L_LM', 'deepskyblue'),
        ('L_CAL', 'L_MM', 'deepskyblue'),
        ('L_CAL', 'L_MT1', 'deepskyblue'),
        ('L_CAL', 'L_MT5', 'deepskyblue'),
        ('L_MM', 'L_MT1', 'deepskyblue'),
        ('L_LM', 'L_MT5', 'deepskyblue'),
        ('L_MT1', 'L_MT5', 'deepskyblue'),
    ]
    # 不要な線（踵なし等）はここで削除も可
    pairs_and_colors = [p for p in pairs_and_colors if p[0] in marker_xyz and p[1] in marker_xyz]

    names = list(marker_xyz.keys())
    xyz = marker_xyz

    coord_frames = {
        "Pelvis": lambda i: ( (R_GT[i]+L_GT[i])/2, pelvis_frames[i] ),
        "R_Thigh": lambda i: ( (R_LE[i]+R_ME[i])/2, R_thigh_frames[i] ),
        "R_Shank": lambda i: (
            ((R_LT[i]+R_MT[i])/2 + (R_LM[i]+R_MM[i])/2) / 2,   # ←ココだけ変更
            R_shank_frames[i]
        ),
        "R_Foot": lambda i: ( (R_MT1[i]+R_MT5[i])/2, R_foot_frames[i] ),
        "L_Thigh": lambda i: ( (L_LE[i]+L_ME[i])/2, L_thigh_frames[i] ),
         "L_Shank": lambda i: (
            ((L_LT[i]+L_MT[i])/2 + (L_LM[i]+L_MM[i])/2) / 2,
            L_shank_frames[i]
        ),
        "L_Foot": lambda i: ( (L_MT1[i]+L_MT5[i])/2, L_foot_frames[i] ),
    }
    
    axis_colors = ['r', 'g', 'b']  # x, y, z

    def make_fig():
        fig = plt.figure(figsize=(8,8))
        ax = fig.add_subplot(111, projection='3d')
        ax.set_xlabel('X / mm')
        ax.set_ylabel('Y / mm')
        ax.set_zlabel('Z / mm')
        coords0 = np.array([xyz[mk][0] for mk in names])
        scat = ax.scatter(coords0[:,0], coords0[:,1], coords0[:,2], c='m', s=40)
        lines = [ax.plot([], [], [], color=c, lw=2)[0] for (_,_,c) in pairs_and_colors]
        # 座標系：7部位×3軸
        axes_quiver = []
        for _ in range(len(coord_frames)):
            axes_quiver.append([ax.quiver(0,0,0,0,0,0,color=axis_colors[j],length=100) for j in range(3)])
        lims = np.array([coords0.min(), coords0.max()])
        ax.set_xlim(lims[0], lims[1])
        ax.set_ylim(lims[0], lims[1])
        ax.set_zlim(lims[0], lims[1])
        return fig, ax, scat, lines, axes_quiver

    def update(i, scat, lines, axes_quiver):
        coords = np.array([xyz[mk][i] for mk in names])
        scat._offsets3d = (coords[:,0], coords[:,1], coords[:,2])
        for k, (a, b, c) in enumerate(pairs_and_colors):
            pa = xyz[a][i]
            pb = xyz[b][i]
            lines[k].set_data([pa[0], pb[0]], [pa[1], pb[1]])
            lines[k].set_3d_properties([pa[2], pb[2]])
        # 座標系描画
        for k, (seg_name, fn) in enumerate(coord_frames.items()):
            origin, frame = fn(i)
            for j in range(3):
                v = frame[:,j]
                axes_quiver[k][j].remove()
                axes_quiver[k][j] = lines[0].axes.quiver(
                    origin[0], origin[1], origin[2],
                    v[0], v[1], v[2], 
                    color=axis_colors[j], length=100, linewidth=2
                )
        return [scat] + lines + [ax for pair in axes_quiver for ax in pair]

    # GIF/MP4/画面出力
    out_files = {}
    ani_show = None
    if show_window:
        fig2, ax2, scat2, lines2, axes_quiver2 = make_fig()
        ani_show = FuncAnimation(fig2, lambda i: update(i, scat2, lines2, axes_quiver2),
                                frames=n_points, interval=10, blit=False)
        plt.show()
    if save_gif or save_mp4:
        fig, ax, scat, lines, axes_quiver = make_fig()
        ani = FuncAnimation(fig, lambda i: update(i, scat, lines, axes_quiver),
                            frames=n_points, interval=10, blit=False)
        if save_gif:
            gif_path = os.path.join(out_dir, "lower_limb_anim.gif")
            ani.save(gif_path, writer=PillowWriter(fps=30))
            out_files["gif"] = gif_path
        if save_mp4:
            mp4_path = os.path.join(out_dir, "lower_limb_anim.mp4")
            ani.save(mp4_path, writer=FFMpegWriter(fps=30))
            out_files["mp4"] = mp4_path
        plt.close(fig)
    return out_files, ani_show

# ========= GUIクラス =========
class LowerGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("下肢アニメーション＋関節角度解析（左右・関節分類/座標系可視化）")
        layout = QVBoxLayout()
        # ファイル選択
        file_layout = QHBoxLayout()
        self.file_label = QLabel("trcファイル未選択")
        file_btn = QPushButton("trcファイル選択")
        file_btn.clicked.connect(self.open_file_dialog)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        layout.addLayout(file_layout)
        # 出力先
        out_layout = QHBoxLayout()
        self.out_label = QLabel("出力先未選択")
        out_btn = QPushButton("出力先選択")
        out_btn.clicked.connect(self.open_output_dialog)
        out_layout.addWidget(self.out_label)
        out_layout.addWidget(out_btn)
        layout.addLayout(out_layout)
        # マーカ名
        marker_names = [
            ('右腸骨稜', 'R_IC'), ('左腸骨稜', 'L_IC'),
            ('右大転子', 'R_GT'), ('左大転子', 'L_GT'),
            ('右大腿骨外側顆', 'R_LE'), ('左大腿骨外側顆', 'L_LE'),
            ('右大腿骨内側顆', 'R_ME'), ('左大腿骨内側顆', 'L_ME'),
            ('右脛骨外側顆', 'R_LT'), ('左脛骨外側顆', 'L_LT'),
            ('右脛骨内側顆', 'R_MT'), ('左脛骨内側顆', 'L_MT'),
            ('右外果', 'R_LM'), ('左外果', 'L_LM'),
            ('右内果', 'R_MM'), ('左内果', 'L_MM'),
            ('右第1中足骨頭', 'R_MT1'), ('左第1中足骨頭', 'L_MT1'),
            ('右第5中足骨頭', 'R_MT5'), ('左第5中足骨頭', 'L_MT5')
        ]

        self.marker_inputs = {}
        marker_group = QGroupBox("マーカ名指定（trcファイル列名に合わせて下さい）")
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
        # オプション
        options_layout = QHBoxLayout()
        self.chk_gif = QCheckBox("GIF出力")
        self.chk_gif.setChecked(True)
        self.chk_mp4 = QCheckBox("MP4出力")
        self.chk_mp4.setChecked(True)
        self.chk_show = QCheckBox("アニメ画面表示")
        self.chk_show.setChecked(False)
        options_layout.addWidget(self.chk_gif)
        options_layout.addWidget(self.chk_mp4)
        options_layout.addWidget(self.chk_show)
        layout.addLayout(options_layout)
        # 実行
        run_btn = QPushButton("アニメ＋関節角度出力")
        run_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50; color: white; border-radius: 12px;
                padding: 10px 24px; font-size: 16px; font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:pressed { background-color: #357a38; }
        """)
        run_btn.clicked.connect(self.run_analysis)
        layout.addWidget(run_btn)
        # ログ
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.setLayout(layout)
        self.trc_path = None
        self.output_dir = None
        self.ani_show = None

        self.update_required_highlight()

    # --- 未選択時は赤背景 ---
    def update_required_highlight(self):
        if not self.trc_path:
            self.file_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_label.setStyleSheet("")
        if not self.output_dir:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイルを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.trc_path = path
            self.file_label.setText(f"選択: {os.path.basename(path)}")
        self.update_required_highlight()

    def open_output_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダ選択", "")
        if path:
            self.output_dir = path
            self.out_label.setText(f"出力先: {path}")
        self.update_required_highlight()

    def run_analysis(self):
        if not self.trc_path or not self.output_dir:
            self.update_required_highlight()
            QMessageBox.warning(self, "警告", "trcファイルと出力先を選択してください")
            return
        marker_dict = {k: self.marker_inputs[k].text() for k in self.marker_inputs}
        try:
            out_files, ani_show = analyze_and_animate(
                trc_path=self.trc_path,
                marker_dict=marker_dict,
                out_dir=self.output_dir,
                save_gif=self.chk_gif.isChecked(),
                save_mp4=self.chk_mp4.isChecked(),
                show_window=self.chk_show.isChecked()
            )
            self.ani_show = ani_show  # アニメ表示の寿命を保持
            msg = "出力完了:\n" + "\n".join([f"{k}: {v}" for k,v in out_files.items()])
            self.preview.setText(msg)
            QMessageBox.information(self, "完了", "処理が完了しました！")
        except Exception as e:
            import traceback
            self.preview.setText(f"エラー: {e}\n{traceback.format_exc()}")

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = LowerGUI()
    w.show()
    sys.exit(app.exec_())
