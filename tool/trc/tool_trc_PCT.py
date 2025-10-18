# -*- coding: utf-8 -*-
import os
import itertools
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import *
from scipy.spatial.transform import Rotation as R
from scipy.optimize import least_squares
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter, FFMpegWriter

# ========== 小物 ==========
def ensure_dir(p):
    os.makedirs(p, exist_ok=True)
    return p

def write_readme(folder, text):
    ensure_dir(folder)
    path = os.path.join(folder, "README.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path

# ========== TRCファイル読み込み ==========
def load_trc(path):
    """
    CortexやVisual3D系TRCに対応：
    - 4行目: マーカ名（空白/重複除去）
    - 7行目以降: データ（空白区切り）
    - カラム名: marker_X, marker_Y, marker_Z
    """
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

def get_marker_xyz(df, markers):
    arrs = []
    for m in markers:
        cols = [f"{m}_X", f"{m}_Y", f"{m}_Z"]
        for c in cols:
            if c not in df.columns:
                raise ValueError(f"カラム {c} がtrcに存在しません！（マーカ名入力ミスの可能性）")
        arrs.append(df[cols].values)
    return np.stack(arrs, axis=1)  # [Nframe, Nmarker, 3]

def get_single_marker_xyz(df, m):
    cols = [f"{m}_X", f"{m}_Y", f"{m}_Z"]
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"カラム {c} がtrcに存在しません！（マーカ名入力ミスの可能性）")
    return df[cols].values  # [Nframe, 3]

# ========== 骨盤座標系 ==========
def pelvis_rotation_matrix(R_IC, L_IC, R_GT, L_GT):
    x_num = 0.5*(R_IC + R_GT) - 0.5*(L_IC + L_GT)
    x = x_num / np.linalg.norm(x_num, axis=1)[:,None]
    z_num = 0.5*(R_IC + L_IC) - 0.5*(R_GT + L_GT)
    z = z_num / np.linalg.norm(z_num, axis=1)[:,None]
    y = np.cross(z, x)
    y = y / np.linalg.norm(y, axis=1)[:,None]
    zp = np.cross(x, y)
    zp = zp / np.linalg.norm(zp, axis=1)[:,None]
    Rmat = np.stack([x, y, zp], axis=-1)
    return Rmat  # [Nframe, 3, 3]

# ========== グラフ出力（関節・側ごと） ==========
def save_joint_angle_plots_by_joint(df, output_dir, frame_rate=None):
    """
    関節・側ごとにサブフォルダを自動生成し保存（角度のみPNG化。角速度はCSVのみ）
    出力ルートは output_dir を想定（この関数の呼び出し側で result/ を渡す）
    """
    joints = {
        'Hip':    ['Hip_Flexion_R / deg', 'Hip_Adduction_R / deg', 'Hip_Rotation_R / deg',
                   'Hip_Flexion_L / deg', 'Hip_Adduction_L / deg', 'Hip_Rotation_L / deg'],
        'Knee':   ['Knee_Flexion_R / deg', 'Knee_Adduction_R / deg', 'Knee_Rotation_R / deg',
                   'Knee_Flexion_L / deg', 'Knee_Adduction_L / deg', 'Knee_Rotation_L / deg'],
        'Ankle':  ['Ankle_DorsiPlantar_R / deg', 'Ankle_InvEver_R / deg', 'Ankle_Rotation_R / deg',
                   'Ankle_DorsiPlantar_L / deg', 'Ankle_InvEver_L / deg', 'Ankle_Rotation_L / deg'],
    }
    sides = {'Right': '_R / deg', 'Left': '_L / deg'}

    # README（Right/Left）
    for side in ['Right','Left']:
        side_dir = ensure_dir(os.path.join(output_dir, side))
        write_readme(side_dir,
f"""# {side} 角度プロット
このフォルダには {side} 側の関節角度PNGと、関節ごとの角度CSVが保存されます。
- Hip/Knee/Ankle 各フォルダ：各軸（Flex/Adduct/Rotation など）のPNG
- 各フォルダ内の `*_angles.csv`：その関節の角度時系列（列＝軸）
""")

    if frame_rate is not None:
        x = np.arange(len(df)) / frame_rate
        x_label = "Time / s"
    else:
        x = np.arange(len(df))
        x_label = "Frame"

    for side, suffix in sides.items():
        for joint, cols in joints.items():
            joint_cols = [c for c in cols if suffix in c and c in df.columns]
            if not joint_cols:
                continue
            save_dir = ensure_dir(os.path.join(output_dir, side, joint))
            write_readme(save_dir,
f"""# {side}/{joint}
このフォルダには {side} 側 {joint} の角度PNGと角度CSVが保存されます。
- PNG：各軸の折れ線グラフ
- `*_angles.csv`：各軸の角度時系列（単位 deg）
""")
            for col in joint_cols:
                plt.figure(figsize=(6,3))
                plt.plot(x, df[col], label=col.replace(" / deg",""))
                plt.xlabel(x_label)
                plt.ylabel("Angle / deg")
                plt.legend(frameon=False)
                plt.tight_layout()
                fname = col.replace(" / deg", "") + ".png"
                plt.savefig(os.path.join(save_dir, fname))
                plt.close()
            # 角度CSV（各joint/sideごと）
            csv_name = f"{joint}_angles.csv"
            df[joint_cols].to_csv(os.path.join(save_dir, csv_name), index=False)

# ========== クラスタ点 重みプロット（平均値の棒グラフ） ==========
def save_cluster_weights_plot(weights, label, output_dir):
    """
    label 例: '右大腿', '左下腿' など。
    出力は output_dir/Right(Left)/weights/ に保存。
    """
    if '右' in label:
        subdir = os.path.join(output_dir, "Right", "weights")
    elif '左' in label:
        subdir = os.path.join(output_dir, "Left", "weights")
    else:
        subdir = output_dir
    ensure_dir(subdir)

    # README
    write_readme(subdir,
"""# weights（平均重み）
このフォルダにはクラスタポイントの**平均重み**の可視化・CSVが保存されます。
- `*_cluster_weights.png`：平均重みの棒グラフ
- `*_weights.csv`：平均重み（各クラスタ点の寄与）
""")

    plt.figure(figsize=(6,3))
    x = np.arange(1, len(weights)+1)
    plt.bar(x, weights)
    plt.xticks(x, [f"{i}" for i in x])
    plt.xlabel("Cluster Point #")
    plt.ylabel("Weight / 1")
    plt.tight_layout()
    fn = label.replace("右", "right_").replace("左", "left_").replace("大腿", "thigh").replace("下腿", "shank")
    plt.savefig(os.path.join(subdir, f"{fn}_cluster_weights.png"))
    plt.close()
    np.savetxt(os.path.join(subdir, f"{fn}_weights.csv"), weights, delimiter=',')

# ========== PCT主軸（重み付き慣性テンソル） ==========
def weighted_inertia_axes(cluster_xyz, w=None, debug=False):
    N = cluster_xyz.shape[0]
    if w is None:
        w = np.ones(N) / N
    w = w / w.sum()
    center = np.average(cluster_xyz, axis=0, weights=w)
    shifted = cluster_xyz - center
    I = np.zeros((3,3))
    for i in range(N):
        p = shifted[i]
        wi = w[i]
        I[0,0] += wi*(p[1]**2 + p[2]**2)
        I[1,1] += wi*(p[0]**2 + p[2]**2)
        I[2,2] += wi*(p[0]**2 + p[1]**2)
        I[0,1] -= wi*p[0]*p[1]
        I[0,2] -= wi*p[0]*p[2]
        I[1,2] -= wi*p[1]*p[2]
    I[1,0]=I[0,1]; I[2,0]=I[0,2]; I[2,1]=I[1,2]
    eigvals, eigvecs = np.linalg.eigh(I)           # eigvals: 昇順
    idx = np.argsort(eigvals)[::-1]                # 降順に並べ替え（列=主軸）
    Rmat = eigvecs[:, idx]
    if np.linalg.det(Rmat) < 0:
        Rmat[:,[1,2]] = Rmat[:,[2,1]]
    if debug:
        print("\n=== weighted_inertia_axes ===")
        print("重心:", center)
        print("重み:", np.round(w, 4))
        print("慣性テンソル:\n", np.round(I, 3))
        print("固有値（降順）:", np.round(eigvals[idx], 3))
        print("主軸行列（各列=x,y,z軸）:\n", np.round(Rmat, 4))
        print("直交性チェック (A^T A):\n", np.round(Rmat.T @ Rmat, 4))
        print("determinant:", np.linalg.det(Rmat))
    return Rmat

# ---------- 参照（静止）から固有値を作る ----------
def _eigs_from_cluster(cluster_xyz, w):
    """クラスタ点群( N,3 )と重み( N, )→固有値(昇順), 固有ベクトル, 慣性テンソル"""
    N = cluster_xyz.shape[0]
    w = np.asarray(w, float)
    w = np.clip(w, 1e-9, None)
    w /= w.sum()
    center = np.average(cluster_xyz, axis=0, weights=w)
    P = cluster_xyz - center
    I = np.zeros((3,3))
    for i in range(N):
        px, py, pz = P[i]
        wi = w[i]
        I[0,0] += wi*(py*py + pz*pz)
        I[1,1] += wi*(px*px + pz*pz)
        I[2,2] += wi*(px*px + py*py)
        I[0,1] -= wi*px*py
        I[0,2] -= wi*px*pz
        I[1,2] -= wi*py*pz
    I[1,0]=I[0,1]; I[2,0]=I[0,2]; I[2,1]=I[1,2]
    vals, vecs = np.linalg.eigh(I)  # 昇順
    return vals, vecs, I

def build_reference_from_static(static_df, cluster_marker_names, use_mean_frames=5):
    """
    静止TRCから参照固有値（λ_ref）と初期重み w_ref を作る。
    """
    clu = get_marker_xyz(static_df, cluster_marker_names)  # [Nframe, N, 3]
    Nf, N, _ = clu.shape
    nwin = min(use_mean_frames, Nf)
    static_cloud = np.mean(clu[:nwin], axis=0)            # (N,3) 平均
    w0 = np.ones(N) / N
    vals_ref, _, _ = _eigs_from_cluster(static_cloud, w0)
    return static_cloud, vals_ref, w0

# ---------- 毎フレーム重み最適化（静止固有値に合致）＋ログ ----------
def optimize_weights_per_frame(cluster_xyz_traj, vals_ref, w_init=None, lam_smooth=0.0,
                               w_bounds=(1e-3, 1.0), max_nfev=200, return_logs=False):
    """
    各フレーム t で w_t を最適化し、参照の固有値（vals_ref）に近い慣性分布を保つ。
    lam_smooth>0 で時間連続性（w_t ~ w_{t-1}）の弱拘束。

    return_logs=True のとき logs(dict) を返す:
      - 'eigvals':        (T,3)   最終固有値（昇順）
      - 'resid_eig':      (T,3)   λ(w) - λ_ref の各成分
      - 'resid_smooth':   (T,N)   √lam*(w_t - w_{t-1})（lam>0のとき）
      - 'cost':           (T,)    0.5 * ||residual||^2（LeastSquaresのcost）
      - 'nfev':           (T,)    反復回数
      - 'status':         (T,)    終了ステータス
      - 'active_bounds':  (T,N)   下/上限に張り付いた(=True)かどうか
      - 'w_all':          (T,N)   求まった重み
    """
    T, N, _ = cluster_xyz_traj.shape
    if w_init is None:
        w_prev = np.ones(N)/N
    else:
        w_prev = np.asarray(w_init, float).copy()
        w_prev = np.clip(w_prev, w_bounds[0], w_bounds[1]); w_prev /= w_prev.sum()

    w_all = np.zeros((T, N))
    R_list = []

    # ログ用バッファ
    eigvals_all      = np.zeros((T,3))
    resid_eig_all    = np.zeros((T,3))
    resid_smooth_all = np.zeros((T,N))
    cost_all         = np.zeros(T)
    nfev_all         = np.zeros(T, dtype=int)
    status_all       = np.zeros(T, dtype=int)
    active_bounds    = np.zeros((T,N), dtype=bool)

    def resid_fn(w_raw, pts, vals_ref, w_prev, lam):
        w = np.clip(w_raw, w_bounds[0], w_bounds[1])
        w = w / np.sum(w)
        vals, _, _ = _eigs_from_cluster(pts, w)      # vals: 昇順
        r = vals - vals_ref                          # 3要素
        if lam > 0:
            r = np.concatenate([r, np.sqrt(lam)*(w - w_prev)])  # 3+N
        return r

    for t in range(T):
        pts = cluster_xyz_traj[t]
        x0 = w_prev.copy()

        res = least_squares(
            resid_fn, x0,
            args=(pts, vals_ref, w_prev, lam_smooth),
            method='trf',
            max_nfev=max_nfev
        )

        w_t = np.clip(res.x, w_bounds[0], w_bounds[1]); w_t /= w_t.sum()
        w_all[t] = w_t
        R_t = weighted_inertia_axes(pts, w_t, debug=False)
        R_list.append(R_t)

        # --- ログ採取 ---
        rr = res.fun
        resid_eig = rr[:3] if rr.size >= 3 else np.full(3, np.nan)
        resid_smooth = rr[3:] if rr.size > 3 else np.zeros(N)

        vals_t, _, _ = _eigs_from_cluster(pts, w_t)
        eigvals_all[t]      = vals_t
        resid_eig_all[t]    = resid_eig
        if resid_smooth.size == N:
            resid_smooth_all[t] = resid_smooth
        cost_all[t]    = res.cost
        nfev_all[t]    = res.nfev
        status_all[t]  = res.status
        active_bounds[t] = (np.isclose(w_t, w_bounds[0]) | np.isclose(w_t, w_bounds[1]))

        w_prev = w_t

    R_all = np.stack(R_list, axis=0)

    if return_logs:
        logs = {
            'eigvals': eigvals_all,
            'resid_eig': resid_eig_all,
            'resid_smooth': resid_smooth_all,
            'cost': cost_all,
            'nfev': nfev_all,
            'status': status_all,
            'active_bounds': active_bounds,
            'w_all': w_all,
        }
        return w_all, R_all, logs

    return w_all, R_all

# ========== 足部 解剖座標系 ==========
def anatomical_rotation_matrices(markers_xyz):
    origin = markers_xyz[:,0]
    x_axis = markers_xyz[:,1] - origin
    y_axis = markers_xyz[:,2] - origin
    x_axis = x_axis / np.linalg.norm(x_axis, axis=1)[:,None]
    z_axis = np.cross(x_axis, y_axis)
    z_axis = z_axis / np.linalg.norm(z_axis, axis=1)[:,None]
    y_axis = np.cross(z_axis, x_axis)
    return np.stack([x_axis, y_axis, z_axis], axis=-1)

# ========== 相対回転→オイラー角 ==========
def compute_relative_euler(R_parent, R_child):
    """
    回転行列系列（親・子）→相対回転→オイラー角xyz(deg) [N,3]
    """
    N = R_parent.shape[0]
    eulers = np.zeros((N,3))
    for i in range(N):
        R_rel = R_parent[i].T @ R_child[i]
        eulers[i] = R.from_matrix(R_rel).as_euler('xyz', degrees=True)
    return eulers

# ========== 角速度列の自動追加 ==========
def add_angular_velocity_columns(df: pd.DataFrame, frame_rate: float, col_suffix="_velocity / deg/s"):
    if frame_rate is None or frame_rate <= 0:
        raise ValueError("frame_rate が無効です（正の数が必要）")
    dt = 1.0 / float(frame_rate)
    angle_cols = [c for c in df.columns if c.endswith(" / deg")]
    if not angle_cols:
        return df
    A = df[angle_cols].to_numpy(dtype=float)
    dA_dt = np.gradient(A, dt, axis=0)
    new_cols = [c.replace(" / deg", "") + col_suffix for c in angle_cols]
    vel_df = pd.DataFrame(dA_dt, columns=new_cols, index=df.index)
    out = pd.concat([df, vel_df], axis=1)
    return out

# ========== 主軸連続性（符号反転の抑制） ==========
def enforce_axis_continuity(R_all):
    """
    R_all: (T,3,3) 列ベクトルが各軸。前フレームとの内積が負のとき符号反転して連続性を確保
    """
    R_fix = R_all.copy()
    for t in range(1, R_fix.shape[0]):
        for ax in range(3):
            if np.dot(R_fix[t-1][:,ax], R_fix[t][:,ax]) < 0:
                R_fix[t][:,ax] *= -1.0
    return R_fix

# ========== （追加）解剖学的フレーム ==========
def _safe_norm_rows(v, eps=1e-12):
    n = np.linalg.norm(v, axis=1, keepdims=True)
    n = np.maximum(n, eps)
    return v / n

def build_thigh_anatomical_frames(dynamic_df, marker_dict, side="R"):
    """
    side: "R" or "L"
    定義：X=LT-MT, Z=GT-LT, Y=Z×X, Z'=X×Y
    """
    GT = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_GT'])
    LT = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_LT'])
    MT = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_MT'])
    X = _safe_norm_rows(LT - MT)
    Z = _safe_norm_rows(GT - LT)
    Y = _safe_norm_rows(np.cross(Z, X))
    Zp = _safe_norm_rows(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=-1)  # [T,3,3]

def build_shank_anatomical_frames(dynamic_df, marker_dict, side="R"):
    """
    side: "R" or "L"
    定義：X=0.5(LT+LM)-0.5(MT+MM), Z=0.5(LT+MT)-0.5(LM+MM), Y=Z×X, Z'=X×Y
    """
    LT = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_LT'])
    MT = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_MT'])
    LM = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_LM'])
    MM = get_single_marker_xyz(dynamic_df, marker_dict[f'{side}_MM'])
    X = _safe_norm_rows(0.5*(LT+LM) - 0.5*(MT+MM))
    Z = _safe_norm_rows(0.5*(LT+MT) - 0.5*(LM+MM))
    Y = _safe_norm_rows(np.cross(Z, X))
    Zp = _safe_norm_rows(np.cross(X, Y))
    return np.stack([X, Y, Zp], axis=-1)  # [T,3,3]

# ========== 参照×直前のハイブリッド割当て（ヒステリシス付き） ==========
def align_pct_axes_hybrid(R_pct_all, R_ref_all, w_ref=0.7, w_prev=0.3, hysteresis=0.05):
    """
    各フレームでPCT主軸(列)を「解剖学参照フレーム」と「直前フレーム」の両方に近くなるように
    割当て（Permutation）と符号（±）を決める。前回と異なるPermutationには罰（hysteresis）を与え、
    軸入れ替わりを抑制。右手系(det>0)を強制し、最後に時系列符号連続も適用。
    """
    T = R_pct_all.shape[0]
    out = np.zeros_like(R_pct_all)
    perms = list(itertools.permutations([0,1,2]))

    # t=0 は参照のみで初期整列
    def _align_once(R_pct, R_ref):
        best_score = -1.0; best_perm = (0,1,2); best_sign = np.ones(3)
        for p in perms:
            M = R_ref.T @ R_pct[:, p]
            diag = np.diag(M)
            score = np.sum(np.abs(diag))
            if score > best_score:
                best_score = score; best_perm = p
                s = np.sign(diag); s[s==0] = 1.0
                best_sign = s
        R_aligned = R_pct[:, best_perm] * best_sign
        if np.linalg.det(R_aligned) < 0:
            M2 = R_ref.T @ R_aligned
            weak = np.argmin(np.abs(np.diag(M2)))
            R_aligned[:, weak] *= -1.0
        return R_aligned, best_perm

    R0, prev_perm = _align_once(R_pct_all[0], R_ref_all[0])
    out[0] = R0
    R_prev = out[0]

    for t in range(1, T):
        R_pct = R_pct_all[t]
        R_ref = R_ref_all[t]
        # 参照と直前の「合成ターゲット」
        Ttarget = w_ref*R_ref + w_prev*R_prev

        best_score = -1e9; best_perm=(0,1,2); best_sign = np.ones(3)
        for p in perms:
            # 参照整合
            diag_ref = np.diag(R_ref.T @ R_pct[:, p])
            s_ref = np.abs(diag_ref).sum()
            # 直前整合
            diag_prev = np.diag(R_prev.T @ R_pct[:, p])
            s_prev = np.abs(diag_prev).sum()
            score = w_ref*s_ref + w_prev*s_prev
            if p != prev_perm:
                score -= hysteresis  # スワップに罰

            if score > best_score:
                best_score = score; best_perm = p
                # 符号は合成ターゲットTtargetとの内積で決定
                sign_vec = []
                for j in range(3):
                    v = R_pct[:, p[j]]
                    tgt = Ttarget[:, j]
                    s = 1.0 if np.dot(tgt, v) >= 0 else -1.0
                    sign_vec.append(s)
                best_sign = np.array(sign_vec)

        R_aligned = R_pct[:, best_perm] * best_sign
        if np.linalg.det(R_aligned) < 0:
            # 合成ターゲットと最も相関が弱い軸の符号を反転して右手系に
            M2 = Ttarget.T @ R_aligned
            weak = np.argmin(np.abs(np.diag(M2)))
            R_aligned[:, weak] *= -1.0

        out[t] = R_aligned
        R_prev = out[t]
        prev_perm = best_perm

    out = enforce_axis_continuity(out)
    return out

# ========== セグメント原点（表示用）の定義 ==========
def compute_segment_origins(dynamic_df, marker_dict):
    """
    表示用の原点を各フレームで返す（/ mm）
    - 骨盤：4点（R_IC,L_IC,R_GT,L_GT）の重心
    - 大腿origin：大転子（GT）
    - 下腿origin：内・外果の中点（MM, LM）
    - 足部origin：踵（CAL）
    """
    R_IC = get_single_marker_xyz(dynamic_df, marker_dict['R_IC'])
    L_IC = get_single_marker_xyz(dynamic_df, marker_dict['L_IC'])
    R_GT = get_single_marker_xyz(dynamic_df, marker_dict['R_GT'])
    L_GT = get_single_marker_xyz(dynamic_df, marker_dict['L_GT'])
    pelvis_o = (R_IC + L_IC + R_GT + L_GT) / 4.0
    def mid(a, b): return 0.5*(a + b)
    origins = {
        'pelvis': pelvis_o,
        'thigh_R': R_GT,
        'thigh_L': L_GT,
        'shank_R': mid(get_single_marker_xyz(dynamic_df, marker_dict['R_MM']),
                       get_single_marker_xyz(dynamic_df, marker_dict['R_LM'])),
        'shank_L': mid(get_single_marker_xyz(dynamic_df, marker_dict['L_MM']),
                       get_single_marker_xyz(dynamic_df, marker_dict['L_LM'])),
        'foot_R':  get_single_marker_xyz(dynamic_df, marker_dict['R_CAL']),
        'foot_L':  get_single_marker_xyz(dynamic_df, marker_dict['L_CAL']),
    }
    return origins

# ========== 最適化ログ保存（CSV & 可視化：ライン/積み上げ面/ヒートマップ 他） ==========
def save_optimization_logs(logs, out_dir, label, frame_rate=None, vals_ref=None, marker_names=None):
    """
    logs: optimize_weights_per_frame(return_logs=True) の戻り値 dict
    out_dir/label/ 配下に CSV と PNG を保存
    追加: weights の「積み上げ面グラフ」「ヒートマップ」も保存
    """
    save_dir = ensure_dir(os.path.join(out_dir, label))

    # README
    write_readme(save_dir,
f"""# optimization_logs/{label}
このフォルダには最適化ログ（CSV）と可視化（PNG）が保存されます。
- `weights.csv`：最適化で得た各フレーム×クラスタ点の重み
- `weights_line.png`：重みの折れ線（各点）
- `weights_stacked.png`：重みの**積み上げ面グラフ**
- `weights_heatmap.png`：重みの**ヒートマップ**（縦=点, 横=フレーム）
- `eigvals*.{ '{csv,png}'.replace('{','').replace('}','') }`：固有値と参照値の比較
- `eig_rmse.png`：固有値残差のRMSE
- `cost*.{ '{csv,png}'.replace('{','').replace('}','') }`：最小二乗コスト
- `bounds.png`：重みが境界に張り付いた比率（時系列）
""")

    # --- CSV ---
    np.savetxt(os.path.join(save_dir, "weights.csv"), logs['w_all'], delimiter=',')
    np.savetxt(os.path.join(save_dir, "eigvals.csv"), logs['eigvals'], delimiter=',')
    np.savetxt(os.path.join(save_dir, "resid_eig.csv"), logs['resid_eig'], delimiter=',')
    np.savetxt(os.path.join(save_dir, "resid_smooth.csv"), logs['resid_smooth'], delimiter=',')
    np.savetxt(os.path.join(save_dir, "cost.csv"), logs['cost'], delimiter=',')
    np.savetxt(os.path.join(save_dir, "nfev.csv"), logs['nfev'], delimiter=',')

    # --- 軸（時間） ---
    T = logs['w_all'].shape[0]
    x = np.arange(T) if frame_rate is None else np.arange(T)/frame_rate
    xlabel = "Frame" if frame_rate is None else "Time / s"

    # --- 重み：ラインプロット ---
    plt.figure(figsize=(9,4))
    for i in range(logs['w_all'].shape[1]):
        lbl = marker_names[i] if marker_names and i < len(marker_names) else f"pt{i+1}"
        plt.plot(x, logs['w_all'][:, i], label=lbl)
    plt.xlabel(xlabel); plt.ylabel("Weight")
    plt.title(f"Weights over time - {label}")
    if marker_names is not None and len(marker_names) <= 15:
        plt.legend(frameon=False, ncol=3)
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "weights_line.png")); plt.close()

    # --- 重み：積み上げ面グラフ ---
    plt.figure(figsize=(9,4))
    plt.stackplot(x, logs['w_all'].T)
    plt.xlabel(xlabel); plt.ylabel("Weight (stacked)")
    plt.title(f"Weights (stacked area) - {label}")
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "weights_stacked.png")); plt.close()

    # --- 重み：ヒートマップ ---
    plt.figure(figsize=(9,5))
    plt.imshow(logs['w_all'].T, aspect='auto', origin='lower', interpolation='nearest')
    plt.colorbar(label='Weight')
    plt.xlabel(xlabel); plt.ylabel("Marker index")
    plt.title(f"Weights heatmap - {label}")
    if marker_names is not None and len(marker_names) <= 30:
        plt.yticks(np.arange(len(marker_names)), marker_names)
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "weights_heatmap.png")); plt.close()

    # --- 固有値（参照があれば重ねる）---
    plt.figure(figsize=(9,4))
    for k in range(3):
        plt.plot(x, logs['eigvals'][:,k], label=f"λ{k+1}")
    if vals_ref is not None:
        for k in range(3):
            plt.hlines(vals_ref[k], x[0], x[-1] if len(x)>1 else 1, linestyles='dashed', label=f"λ_ref{k+1}" if k==0 else None)
        plt.legend(frameon=False)
    plt.xlabel(xlabel); plt.ylabel("Eigenvalue")
    plt.title(f"Eigenvalues vs ref - {label}")
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "eigvals.png")); plt.close()

    # --- 固有値残差のRMSE ---
    rmse = np.sqrt(np.mean(logs['resid_eig']**2, axis=1))
    plt.figure(figsize=(9,3))
    plt.plot(x, rmse)
    plt.xlabel(xlabel); plt.ylabel("RMSE(λ-λ_ref)")
    plt.title(f"Eig residual RMSE - {label}")
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "eig_rmse.png")); plt.close()

    # --- 総コスト ---
    plt.figure(figsize=(9,3))
    plt.plot(x, logs['cost'])
    plt.xlabel(xlabel); plt.ylabel("Cost (0.5||r||^2)")
    plt.title(f"Least-squares cost - {label}")
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "cost.png")); plt.close()

    # --- バウンド張り付き比率 ---
    ratio = logs['active_bounds'].mean(axis=1)
    plt.figure(figsize=(9,3))
    plt.plot(x, ratio)
    plt.xlabel(xlabel); plt.ylabel("Bound-hit ratio")
    plt.title(f"Bound activity - {label}")
    plt.tight_layout(); plt.savefig(os.path.join(save_dir, "bounds.png")); plt.close()

# ========== 座標系アニメ保存（markers + triads） ==========
def save_coordinate_frames_animation(
    dynamic_df, marker_dict, R_pelvis, R_thigh_R, R_thigh_L, R_shank_R, R_shank_L, R_foot_R, R_foot_L,
    output_dir, fname_base="coord_frames", fps=30, save_gif=True, save_mp4=True, show_window=False
):
    """
    各フレームで：
      - マーカ点群＆骨結線を表示
      - セグメント座標軸（三色：x=red,y=green,z=blue）をトライアドで描画
    """
    # 主軸の連続性を強化
    R_pelvis = enforce_axis_continuity(R_pelvis)
    R_thigh_R = enforce_axis_continuity(R_thigh_R)
    R_thigh_L = enforce_axis_continuity(R_thigh_L)
    R_shank_R = enforce_axis_continuity(R_shank_R)
    R_shank_L = enforce_axis_continuity(R_shank_L)
    R_foot_R  = enforce_axis_continuity(R_foot_R)
    R_foot_L  = enforce_axis_continuity(R_foot_L)

    # 原点（各フレーム）
    origins = compute_segment_origins(dynamic_df, marker_dict)

    # マーカ可視化のため、必要な解剖点を抽出
    disp_markers = [
        'R_IC','L_IC','R_GT','L_GT','R_LE','L_LE','R_ME','L_ME',
        'R_LT','L_LT','R_MT','L_MT','R_LM','L_LM','R_MM','L_MM',
        'R_MT1','L_MT1','R_MT5','L_MT5','R_CAL','L_CAL'
    ]
    xyz = {}
    for mk in disp_markers:
        name = marker_dict.get(mk, None)
        if name is None:
            continue
        cols = [f"{name}_X", f"{name}_Y", f"{name}_Z"]
        if not all(c in dynamic_df.columns for c in cols):
            continue
        arr = dynamic_df[cols].to_numpy()
        if np.isnan(arr).all():
            continue
        xyz[mk] = arr

    # 結線
    pairs_and_colors = [
        ('R_IC','L_IC','k'), ('R_IC','R_GT','k'), ('R_GT','L_GT','k'), ('L_IC','L_GT','k'),
        ('R_GT','R_LE','r'), ('R_GT','R_ME','r'), ('R_LE','R_ME','r'),
        ('R_LT','R_MT','darkorange'), ('R_LT','R_LM','darkorange'), ('R_MT','R_MM','darkorange'), ('R_LM','R_MM','darkorange'),
        ('R_LM','R_MM','orange'), ('R_CAL','R_LM','orange'), ('R_CAL','R_MM','orange'),
        ('R_CAL','R_MT1','orange'), ('R_CAL','R_MT5','orange'), ('R_MM','R_MT1','orange'), ('R_LM','R_MT5','orange'), ('R_MT1','R_MT5','orange'),
        ('L_GT','L_LE','navy'), ('L_GT','L_ME','navy'), ('L_LE','L_ME','navy'),
        ('L_LT','L_MT','b'), ('L_LT','L_LM','b'), ('L_MT','L_MM','b'), ('L_LM','L_MM','b'),
        ('L_LM','L_MM','deepskyblue'), ('L_CAL','L_LM','deepskyblue'), ('L_CAL','L_MM','deepskyblue'),
        ('L_CAL','L_MT1','deepskyblue'), ('L_CAL','L_MT5','deepskyblue'), ('L_MM','L_MT1','deepskyblue'),
        ('L_LM','L_MT5','deepskyblue'), ('L_MT1','L_MT5','deepskyblue'),
    ]
    pairs_and_colors = [p for p in pairs_and_colors if p[0] in xyz and p[1] in xyz]

    # フレーム数
    T = next(iter(xyz.values())).shape[0] if xyz else R_pelvis.shape[0]

    # 軸長スケール
    all_pts = np.concatenate([arr for arr in xyz.values()], axis=0) if xyz else np.zeros((0,3))
    if all_pts.size == 0:
        all_pts = np.zeros((1,3))
    mins = np.nanmin(all_pts, axis=0); maxs = np.nanmax(all_pts, axis=0)
    diag = np.linalg.norm(maxs - mins) if np.isfinite(maxs).all() else 1000.0
    axis_len = max(50.0, 0.05 * diag)

    triads = [
        ('pelvis',  R_pelvis),
        ('thigh_R', R_thigh_R),
        ('thigh_L', R_thigh_L),
        ('shank_R', R_shank_R),
        ('shank_L', R_shank_L),
        ('foot_R',  R_foot_R),
        ('foot_L',  R_foot_L),
    ]

    def make_fig():
        fig = plt.figure(figsize=(7,7))
        ax = fig.add_subplot(111, projection='3d')
        ax.set_xlabel('X / mm'); ax.set_ylabel('Y / mm'); ax.set_zlabel('Z / mm')
        if xyz:
            coords0 = np.array([xyz[k][0] for k in xyz.keys()])
            scat = ax.scatter(coords0[:,0], coords0[:,1], coords0[:,2], c='m', s=20)
        else:
            scat = ax.scatter([], [], [], c='m', s=20)
        lines = [ax.plot([], [], [], color=c, lw=1.5)[0] for (_,_,c) in pairs_and_colors]
        triad_lines = []
        for _ in triads:
            triad_lines += [ax.plot([], [], [], color='r', lw=2)[0]]
            triad_lines += [ax.plot([], [], [], color='g', lw=2)[0]]
            triad_lines += [ax.plot([], [], [], color='b', lw=2)[0]]
        pad = 0.1 * diag
        xlim = (mins[0]-pad, maxs[0]+pad); ylim=(mins[1]-pad, maxs[1]+pad); zlim=(mins[2]-pad, maxs[2]+pad)
        ax.set_xlim(*xlim); ax.set_ylim(*ylim); ax.set_zlim(*zlim)
        return fig, ax, scat, lines, triad_lines

    def update(i, scat, lines, triad_lines):
        if xyz:
            coords = np.array([xyz[k][i] for k in xyz.keys()])
            scat._offsets3d = (coords[:,0], coords[:,1], coords[:,2])
        for k, (a, b, c) in enumerate(pairs_and_colors):
            pa = xyz[a][i]; pb = xyz[b][i]
            lines[k].set_data([pa[0], pb[0]], [pa[1], pb[1]])
            lines[k].set_3d_properties([pa[2], pb[2]])
        idx = 0
        for seg_name, Rseg in triads:
            O = origins[seg_name][i]
            x_axis = O + axis_len * Rseg[i][:,0]
            y_axis = O + axis_len * Rseg[i][:,1]
            z_axis = O + axis_len * Rseg[i][:,2]
            triad_lines[idx].set_data([O[0], x_axis[0]], [O[1], x_axis[1]])
            triad_lines[idx].set_3d_properties([O[2], x_axis[2]])
            idx += 1
            triad_lines[idx].set_data([O[0], y_axis[0]], [O[1], y_axis[1]])
            triad_lines[idx].set_3d_properties([O[2], y_axis[2]])
            idx += 1
            triad_lines[idx].set_data([O[0], z_axis[0]], [O[1], z_axis[1]])
            triad_lines[idx].set_3d_properties([O[2], z_axis[2]])
            idx += 1
        return [scat] + lines + triad_lines

    out_files = {}
    ani_show = None

    # 出力先（result/gif, result/mp4）
    gif_dir = ensure_dir(os.path.join(output_dir, "gif"))
    mp4_dir = ensure_dir(os.path.join(output_dir, "mp4"))
    write_readme(gif_dir,
"""# gif
座標系アニメーション（GIF）が保存されます。
ファイル名：`<動作TRC名>_coord_frames.gif`
""")
    write_readme(mp4_dir,
"""# mp4
座標系アニメーション（MP4）が保存されます。
ファイル名：`<動作TRC名>_coord_frames.mp4`
""")

    if show_window:
        fig2, ax2, scat2, lines2, triads2 = make_fig()
        def update_show(i): return update(i, scat2, lines2, triads2)
        ani_show = FuncAnimation(fig2, update_show, frames=T, interval=1000.0/fps, blit=False)
        plt.show()

    if save_gif or save_mp4:
        fig, ax, scat, lines, triads_lines = make_fig()
        def update_save(i): return update(i, scat, lines, triads_lines)
        ani = FuncAnimation(fig, update_save, frames=T, interval=1000.0/fps, blit=True)
        if save_gif:
            gif_path = os.path.join(gif_dir, f"{fname_base}.gif")
            ani.save(gif_path, writer=PillowWriter(fps=fps))
            out_files['gif'] = gif_path
        if save_mp4:
            mp4_path = os.path.join(mp4_dir, f"{fname_base}.mp4")
            ani.save(mp4_path, writer=FFMpegWriter(fps=fps))
            out_files['mp4'] = mp4_path
        plt.close(fig)

    return out_files, ani_show

# ========== メイン解析処理 ==========
def analyze_lower_limb(static_trc, dynamic_trc, marker_dict, frame_rate, output_dir, output_flags,
                       align_params=None):
    # ルート出力は常に result/ 配下にまとめる
    result_dir = ensure_dir(os.path.join(output_dir, "result"))
    write_readme(result_dir,
"""# result
このフォルダは解析結果のルートです。主な構成：
- `Right/`, `Left/`：側・関節別の角度PNGとCSV
- `gif/`, `mp4/`：座標系アニメーション
- `optimization_logs/`：重み最適化のログと可視化
- `joint_angles_and_velocity_output.csv`：全関節の角度と角速度（時系列）
""")

    static_df = load_trc(static_trc)
    dynamic_df = load_trc(dynamic_trc)

    # --- クラスタ点名（左右ともに） ---
    thigh_clu_names_R = [marker_dict[f'R_D_C{i+1}'] for i in range(10)]
    thigh_clu_names_L = [marker_dict[f'L_D_C{i+1}'] for i in range(10)]
    shank_clu_names_R = [marker_dict[f'R_K_C{i+1}'] for i in range(10)]
    shank_clu_names_L = [marker_dict[f'L_K_C{i+1}'] for i in range(10)]

    # --- 静止参照（固有値） ---
    _, thigh_vals_ref_R, thigh_w_ref_R = build_reference_from_static(static_df, thigh_clu_names_R, use_mean_frames=5)
    _, thigh_vals_ref_L, thigh_w_ref_L = build_reference_from_static(static_df, thigh_clu_names_L, use_mean_frames=5)
    _, shank_vals_ref_R, shank_w_ref_R = build_reference_from_static(static_df, shank_clu_names_R, use_mean_frames=5)
    _, shank_vals_ref_L, shank_w_ref_L = build_reference_from_static(static_df, shank_clu_names_L, use_mean_frames=5)

    # --- 動作クラスタ時系列 ---
    thigh_clu_xyz_R = get_marker_xyz(dynamic_df, thigh_clu_names_R)   # [T, N, 3]
    thigh_clu_xyz_L = get_marker_xyz(dynamic_df, thigh_clu_names_L)
    shank_clu_xyz_R = get_marker_xyz(dynamic_df, shank_clu_names_R)
    shank_clu_xyz_L = get_marker_xyz(dynamic_df, shank_clu_names_L)

    # --- 毎フレーム最適化（ログ有り） ---
    lam = 1e-2
    thigh_w_all_R, R_thigh_R, thigh_logs_R = optimize_weights_per_frame(
        thigh_clu_xyz_R, vals_ref=thigh_vals_ref_R, w_init=thigh_w_ref_R, lam_smooth=lam, return_logs=True)
    thigh_w_all_L, R_thigh_L, thigh_logs_L = optimize_weights_per_frame(
        thigh_clu_xyz_L, vals_ref=thigh_vals_ref_L, w_init=thigh_w_ref_L, lam_smooth=lam, return_logs=True)
    shank_w_all_R, R_shank_R, shank_logs_R = optimize_weights_per_frame(
        shank_clu_xyz_R, vals_ref=shank_vals_ref_R, w_init=shank_w_ref_R, lam_smooth=lam, return_logs=True)
    shank_w_all_L, R_shank_L, shank_logs_L = optimize_weights_per_frame(
        shank_clu_xyz_L, vals_ref=shank_vals_ref_L, w_init=shank_w_ref_L, lam_smooth=lam, return_logs=True)

    # --- 解剖学参照フレーム ---
    R_thigh_ref_R = build_thigh_anatomical_frames(dynamic_df, marker_dict, side="R")
    R_thigh_ref_L = build_thigh_anatomical_frames(dynamic_df, marker_dict, side="L")
    R_shank_ref_R = build_shank_anatomical_frames(dynamic_df, marker_dict, side="R")
    R_shank_ref_L = build_shank_anatomical_frames(dynamic_df, marker_dict, side="L")

    # --- ハイブリッド割当て（ヒステリシス付き）で入れ替わり抑制 ---
    if align_params is None:
        w_ref = 0.7; w_prev = 0.3; hysteresis = 0.05
    else:
        w_ref = float(align_params.get("w_ref", 0.7))
        w_prev = float(align_params.get("w_prev", 0.3))
        hysteresis = float(align_params.get("hysteresis", 0.05))
    s = w_ref + w_prev
    if s <= 0:
        w_ref, w_prev = 0.7, 0.3
    else:
        w_ref, w_prev = w_ref/s, w_prev/s  # 正規化

    R_thigh_R = align_pct_axes_hybrid(R_thigh_R, R_thigh_ref_R, w_ref=w_ref, w_prev=w_prev, hysteresis=hysteresis)
    R_thigh_L = align_pct_axes_hybrid(R_thigh_L, R_thigh_ref_L, w_ref=w_ref, w_prev=w_prev, hysteresis=hysteresis)
    R_shank_R = align_pct_axes_hybrid(R_shank_R, R_shank_ref_R, w_ref=w_ref, w_prev=w_prev, hysteresis=hysteresis)
    R_shank_L = align_pct_axes_hybrid(R_shank_L, R_shank_ref_L, w_ref=w_ref, w_prev=w_prev, hysteresis=hysteresis)

    # --- 骨盤4点、足部3点 ---
    R_IC = get_single_marker_xyz(dynamic_df, marker_dict['R_IC'])
    L_IC = get_single_marker_xyz(dynamic_df, marker_dict['L_IC'])
    R_GT = get_single_marker_xyz(dynamic_df, marker_dict['R_GT'])
    L_GT = get_single_marker_xyz(dynamic_df, marker_dict['L_GT'])
    R_pelvis = pelvis_rotation_matrix(R_IC, L_IC, R_GT, L_GT)

    foot_names_R = [marker_dict['R_MT1'], marker_dict['R_MT5'], marker_dict['R_CAL']]
    foot_names_L = [marker_dict['L_MT1'], marker_dict['L_MT5'], marker_dict['L_CAL']]
    foot_xyz_R = get_marker_xyz(dynamic_df, foot_names_R)
    foot_xyz_L = get_marker_xyz(dynamic_df, foot_names_L)
    R_foot_R = anatomical_rotation_matrices(foot_xyz_R)
    R_foot_L = anatomical_rotation_matrices(foot_xyz_L)

    # --- 関節角度計算 ---
    knee_euler_R  = compute_relative_euler(R_thigh_R, R_shank_R)
    hip_euler_R   = compute_relative_euler(R_pelvis, R_thigh_R)
    ankle_euler_R = compute_relative_euler(R_shank_R, R_foot_R)
    knee_euler_L  = compute_relative_euler(R_thigh_L, R_shank_L)
    hip_euler_L   = compute_relative_euler(R_pelvis, R_thigh_L)
    ankle_euler_L = compute_relative_euler(R_shank_L, R_foot_L)

    # --- 角度DF ---
    angle_dict = {
        'Knee_Flexion_R / deg':        knee_euler_R[:,0],
        'Knee_Adduction_R / deg':      knee_euler_R[:,1],
        'Knee_Rotation_R / deg':       knee_euler_R[:,2],
        'Hip_Flexion_R / deg':         hip_euler_R[:,0],
        'Hip_Adduction_R / deg':       hip_euler_R[:,1],
        'Hip_Rotation_R / deg':        hip_euler_R[:,2],
        'Ankle_DorsiPlantar_R / deg':  ankle_euler_R[:,0],
        'Ankle_InvEver_R / deg':       ankle_euler_R[:,1],
        'Ankle_Rotation_R / deg':      ankle_euler_R[:,2],
        'Knee_Flexion_L / deg':        knee_euler_L[:,0],
        'Knee_Adduction_L / deg':      knee_euler_L[:,1],
        'Knee_Rotation_L / deg':       knee_euler_L[:,2],
        'Hip_Flexion_L / deg':         hip_euler_L[:,0],
        'Hip_Adduction_L / deg':       hip_euler_L[:,1],
        'Hip_Rotation_L / deg':        hip_euler_L[:,2],
        'Ankle_DorsiPlantar_L / deg':  ankle_euler_L[:,0],
        'Ankle_InvEver_L / deg':       ankle_euler_L[:,1],
        'Ankle_Rotation_L / deg':      ankle_euler_L[:,2],
    }
    df = pd.DataFrame(angle_dict)

    # --- 角速度列の追加（/ deg/s） ---
    df = add_angular_velocity_columns(df, frame_rate)

    # --- CSV保存（result直下） ---
    if output_flags.get("csv", True):
        df_csv_path = os.path.join(result_dir, "joint_angles_and_velocity_output.csv")
        df.to_csv(df_csv_path, index=False)

    # --- グラフPNG保存（角度のみ） -> result/Right, result/Left 配下 ---
    save_joint_angle_plots_by_joint(df, result_dir, frame_rate=frame_rate)

    # --- 最適化ログの保存（result/optimization_logs 配下） ---
    opt_root = ensure_dir(os.path.join(result_dir, "optimization_logs"))
    write_readme(opt_root,
"""# optimization_logs
重み最適化の各種ログと可視化（weightsの折れ線/積み上げ/ヒートマップ、固有値、コスト etc.）が保存されます。
- `thigh_R`, `thigh_L`, `shank_R`, `shank_L`：各部位・側の詳細ログ
- `Right/weights`, `Left/weights`：平均重みの棒グラフとCSV
""")

    # ラベルごとに可視化
    save_optimization_logs(thigh_logs_R, opt_root, "thigh_R", frame_rate, thigh_vals_ref_R, thigh_clu_names_R)
    save_optimization_logs(thigh_logs_L, opt_root, "thigh_L", frame_rate, thigh_vals_ref_L, thigh_clu_names_L)
    save_optimization_logs(shank_logs_R, opt_root, "shank_R", frame_rate, shank_vals_ref_R, shank_clu_names_R)
    save_optimization_logs(shank_logs_L, opt_root, "shank_L", frame_rate, shank_vals_ref_L, shank_clu_names_L)

    # 平均重み（Right/Left/weights）: result/optimization_logs/Right/weights, Left/weights
    mean_w_thigh_R = thigh_w_all_R.mean(axis=0); mean_w_shank_R = shank_w_all_R.mean(axis=0)
    mean_w_thigh_L = thigh_w_all_L.mean(axis=0); mean_w_shank_L = shank_w_all_L.mean(axis=0)
    save_cluster_weights_plot(mean_w_thigh_R, "右大腿", opt_root)
    save_cluster_weights_plot(mean_w_shank_R, "右下腿", opt_root)
    save_cluster_weights_plot(mean_w_thigh_L, "左大腿", opt_root)
    save_cluster_weights_plot(mean_w_shank_L, "左下腿", opt_root)

    # --- 座標系アニメ出力（任意） -> result/gif, result/mp4 ---
    if output_flags.get("movie", False):
        out_files, _ = save_coordinate_frames_animation(
            dynamic_df, marker_dict,
            R_pelvis=R_pelvis, R_thigh_R=R_thigh_R, R_thigh_L=R_thigh_L,
            R_shank_R=R_shank_R, R_shank_L=R_shank_L, R_foot_R=R_foot_R, R_foot_L=R_foot_L,
            output_dir=result_dir,
            fname_base=os.path.splitext(os.path.basename(dynamic_trc))[0] + "_coord_frames",
            fps=int(frame_rate if frame_rate and frame_rate>0 else 30),
            save_gif=True, save_mp4=True, show_window=False
        )

    return "完了しました（すべて result/ 配下に保存：角度PNG/CSV、最適化ログ、平均重み、GIF/MP4、各README.md 付き）"

# ========== GUI本体 ==========
class PCTGUI(QWidget):
    def __init__(self, name="下肢PCT法による関節角度解析"):
        super().__init__()
        container = QWidget()
        layout = QVBoxLayout(container)

        # ファイル選択
        static_layout = QHBoxLayout()
        self.static_label = QLabel("静止trc未選択")
        static_btn = QPushButton("静止trc選択")
        static_btn.clicked.connect(self.open_static_dialog)
        static_clear_btn = QPushButton("解除")
        static_clear_btn.clicked.connect(self.clear_static_selection)
        static_layout.addWidget(self.static_label)
        static_layout.addWidget(static_btn)
        static_layout.addWidget(static_clear_btn)
        layout.addLayout(static_layout)

        dynamic_layout = QHBoxLayout()
        self.dynamic_label = QLabel("動作trc未選択")
        dynamic_file_btn = QPushButton("動作trc選択")
        dynamic_file_btn.clicked.connect(self.open_dynamic_file_dialog)
        dynamic_folder_btn = QPushButton("動作trcフォルダ選択")
        dynamic_folder_btn.clicked.connect(self.open_dynamic_folder_dialog)
        dynamic_clear_btn = QPushButton("解除")
        dynamic_clear_btn.clicked.connect(self.clear_dynamic_selection)
        dynamic_layout.addWidget(self.dynamic_label)
        dynamic_layout.addWidget(dynamic_file_btn)
        dynamic_layout.addWidget(dynamic_folder_btn)
        dynamic_layout.addWidget(dynamic_clear_btn)
        layout.addLayout(dynamic_layout)

        fs_layout = QHBoxLayout()
        fs_label = QLabel("サンプリング周波数 [Hz]")
        self.fs_input = QLineEdit("200")
        fs_layout.addWidget(fs_label)
        fs_layout.addWidget(self.fs_input)
        layout.addLayout(fs_layout)

        # === 軸割当てパラメータ（w_ref / w_prev / hysteresis） ===
        align_group = QGroupBox("軸割当てパラメータ（参照×直前ハイブリッド）")
        align_layout = QGridLayout()
        self.wref_spin = QDoubleSpinBox()
        self.wref_spin.setRange(0.0, 1.0); self.wref_spin.setSingleStep(0.05); self.wref_spin.setDecimals(3)
        self.wref_spin.setValue(0.7)
        self.wref_spin.setToolTip("参照フレームへの重み（0〜1）。w_ref + w_prev は内部で自動正規化。")

        self.wprev_spin = QDoubleSpinBox()
        self.wprev_spin.setRange(0.0, 1.0); self.wprev_spin.setSingleStep(0.05); self.wprev_spin.setDecimals(3)
        self.wprev_spin.setValue(0.3)
        self.wprev_spin.setToolTip("直前フレームへの重み（0〜1）。w_ref + w_prev は内部で自動正規化。")

        self.hys_spin = QDoubleSpinBox()
        self.hys_spin.setRange(0.0, 1.0); self.hys_spin.setSingleStep(0.01); self.hys_spin.setDecimals(3)
        self.hys_spin.setValue(0.05)
        self.hys_spin.setToolTip("前回と異なるPermutationに与える罰（0〜1程度）。大きいほど入れ替わりに厳しく。")

        align_layout.addWidget(QLabel("w_ref"), 0, 0);  align_layout.addWidget(self.wref_spin, 0, 1)
        align_layout.addWidget(QLabel("w_prev"), 1, 0); align_layout.addWidget(self.wprev_spin, 1, 1)
        align_layout.addWidget(QLabel("hysteresis"), 2, 0); align_layout.addWidget(self.hys_spin, 2, 1)
        align_group.setLayout(align_layout)
        layout.addWidget(align_group)

        # --- マーカ名設定（左右/クラスタ含む完全版） ---
        marker_group = QGroupBox("マーカ名設定（解剖点・クラスタ10点/部位）")
        marker_layout = QVBoxLayout()
        marker_defs = [
            ("右腸骨稜", "R_IC"), ("左腸骨稜", "L_IC"),
            ("右大転子", "R_GT"), ("左大転子", "L_GT"),
            ("右大腿骨外側顆", "R_LE"), ("左大腿骨外側顆", "L_LE"),
            ("右大腿骨内側顆", "R_ME"), ("左大腿骨内側顆", "L_ME"),
            ("右脛骨外側顆", "R_LT"), ("左脛骨外側顆", "L_LT"),
            ("右脛骨内側顆", "R_MT"), ("左脛骨内側顆", "L_MT"),
            ("右外果", "R_LM"), ("左外果", "L_LM"),
            ("右内果", "R_MM"), ("左内果", "L_MM"),
            ("右第1中足骨頭", "R_MT1"), ("左第1中足骨頭", "L_MT1"),
            ("右第5中足骨頭", "R_MT5"), ("左第5中足骨頭", "L_MT5"),
            ("右踵骨", "R_CAL"), ("左踵骨", "L_CAL"),
        ]
        for i in range(1, 11):
            marker_defs.append((f"右大腿クラスタ{i}", f"R_D_C{i}"))
            marker_defs.append((f"左大腿クラスタ{i}", f"L_D_C{i}"))
            marker_defs.append((f"右下腿クラスタ{i}", f"R_K_C{i}"))
            marker_defs.append((f"左下腿クラスタ{i}", f"L_K_C{i}"))

        self.marker_inputs = {}
        for jp_name, en_name in marker_defs:
            hbox = QHBoxLayout()
            label = QLabel(jp_name)
            lineedit = QLineEdit(en_name)
            hbox.addWidget(label)
            hbox.addWidget(lineedit)
            marker_layout.addLayout(hbox)
            self.marker_inputs[en_name] = lineedit
        marker_group.setLayout(marker_layout)
        layout.addWidget(marker_group)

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
            ("関節角度・角速度CSV保存", "csv"),
            ("座標系アニメ出力（GIF/MP4）", "movie"),
        ]
        output_group = QGroupBox("出力内容")
        opt_layout = QVBoxLayout()
        for label, key in options:
            chk = QCheckBox(label)
            chk.setChecked(key != "movie")  # 既定でCSVのみON
            opt_layout.addWidget(chk)
            self.output_options[key] = chk
        output_group.setLayout(opt_layout)
        layout.addWidget(output_group)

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

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(container)

        main_layout = QVBoxLayout(self)
        main_layout.addWidget(scroll)
        self.setLayout(main_layout)

        self.static_trc = None
        self.dynamic_trc = None
        self.dynamic_trc_folder = None
        self.output_dir = None
        self.update_required_highlight()

    def update_required_highlight(self):
        if not self.static_trc:
            self.static_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.static_label.setStyleSheet("")
        if not self.dynamic_trc and not self.dynamic_trc_folder:
            self.dynamic_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.dynamic_label.setStyleSheet("")
        if not self.output_dir:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_static_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "静止trcファイル選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.static_trc = path
            self.static_label.setText(f"選択: {os.path.basename(path)}")
        self.update_required_highlight()

    def open_dynamic_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "動作trcファイル選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.dynamic_trc = path
            self.dynamic_trc_folder = None
            self.dynamic_label.setText(f"ファイル: {os.path.basename(path)}")
        self.update_required_highlight()

    def open_dynamic_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "動作trcフォルダ選択", "")
        if folder:
            self.dynamic_trc_folder = folder
            self.dynamic_trc = None
            self.dynamic_label.setText(f"フォルダ: {folder}")
        self.update_required_highlight()

    def clear_static_selection(self):
        self.static_trc = None
        self.static_label.setText("静止trc未選択")
        self.update_required_highlight()

    def clear_dynamic_selection(self):
        self.dynamic_trc = None
        self.dynamic_trc_folder = None
        self.dynamic_label.setText("動作trc未選択")
        self.update_required_highlight()

    def open_output_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダ選択", "")
        if path:
            self.output_dir = path
            self.out_label.setText(f"出力先: {path}")
        self.update_required_highlight()

    def run_analysis(self):
        self.update_required_highlight()
        if not self.static_trc or (not self.dynamic_trc and not self.dynamic_trc_folder):
            QMessageBox.warning(self, "警告", "静止trcと動作trc（ファイルまたはフォルダ）の両方を選択してください。")
            return
        if self.output_dir is None:
            QMessageBox.warning(self, "警告", "出力先を選択してください。")
            return
        try:
            frame_rate = float(self.fs_input.text())
        except:
            QMessageBox.warning(self, "警告", "サンプリング周波数[Hz]は数値で入力してください。")
            return

        # GUIから軸割当てパラメータを取得
        align_params = {
            "w_ref": self.wref_spin.value(),
            "w_prev": self.wprev_spin.value(),
            "hysteresis": self.hys_spin.value(),
        }

        marker_dict = {k: self.marker_inputs[k].text() for k in self.marker_inputs}
        selected_outputs = {k: self.output_options[k].isChecked() for k in self.output_options}
        messages = []

        if self.dynamic_trc_folder:
            trc_files = [f for f in os.listdir(self.dynamic_trc_folder) if f.lower().endswith('.trc')]
            if not trc_files:
                QMessageBox.warning(self, "警告", "選択したフォルダにtrcファイルがありません。")
                return
            for fname in trc_files:
                try:
                    path = os.path.join(self.dynamic_trc_folder, fname)
                    msg = analyze_lower_limb(
                        static_trc=self.static_trc,
                        dynamic_trc=path,
                        marker_dict=marker_dict,
                        frame_rate=frame_rate,
                        output_dir=self.output_dir,   # ←関数内で result/ を作成してそこに保存
                        output_flags=selected_outputs,
                        align_params=align_params
                    )
                    messages.append(f"{fname}: {msg}")
                except Exception as e:
                    import traceback
                    messages.append(f"{fname}: エラー {e}\n{traceback.format_exc()}")
            self.preview.setText(
                "使用パラメータ: "
                f"w_ref={align_params['w_ref']}, w_prev={align_params['w_prev']}, hysteresis={align_params['hysteresis']}\n"
                + '\n'.join(messages)
            )
        else:
            try:
                msg = analyze_lower_limb(
                    static_trc=self.static_trc,
                    dynamic_trc=self.dynamic_trc,
                    marker_dict=marker_dict,
                    frame_rate=frame_rate,
                    output_dir=self.output_dir,   # ←関数内で result/ を作成してそこに保存
                    output_flags=selected_outputs,
                    align_params=align_params
                )
                self.preview.setText(
                    "使用パラメータ: "
                    f"w_ref={align_params['w_ref']}, w_prev={align_params['w_prev']}, hysteresis={align_params['hysteresis']}\n"
                    + msg
                )
            except Exception as e:
                import traceback
                self.preview.setText(f"エラー: {e}\n{traceback.format_exc()}")

        QMessageBox.information(self, "完了", "解析処理が完了しました！")

# ========== 起動 ==========
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = PCTGUI()
    w.setWindowTitle("下肢PCT法による関節角度解析（ハイブリッド割当て可変・result配下保存&README付き）")
    w.show()
    sys.exit(app.exec_())
