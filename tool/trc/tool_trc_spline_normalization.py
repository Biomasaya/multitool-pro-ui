import os
import re
import numpy as np
import pandas as pd

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QScrollArea,
    QLabel, QPushButton, QFileDialog, QLineEdit, QTextEdit, QMessageBox, QCheckBox,
    QComboBox
)
from scipy.interpolate import (
    CubicSpline, PchipInterpolator, Akima1DInterpolator,
    InterpolatedUnivariateSpline, UnivariateSpline
)

# =========================
# TRC I/O
# =========================

def load_trc(path, header_rows=6):
    """
    Cortex/Visual3D 系 TRC を想定。
    - 4行目: マーカ名（タブ区切り）
    - 7行目以降: データ（空白区切り）
    - カラム名: marker_X, marker_Y, marker_Z
    返り値: df (数値化済み)
    """
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    marker_names_raw = lines[3].strip().split('\t')
    marker_names = [name.strip() for name in marker_names_raw if name.strip() != '']
    columns = marker_names[:2]  # 多くは ['Frame#', 'Time']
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

def read_trc_header(path, header_rows=6):
    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
        header = [next(f) for _ in range(header_rows)]
    return header

def save_trc_with_header(path_out, header_lines, df):
    """
    ヘッダを原文ママで出力し、データ部はタブ区切りで出力（ヘッダ行なし）。
    """
    os.makedirs(os.path.dirname(path_out), exist_ok=True)
    with open(path_out, 'w', encoding='utf-8', newline='') as f:
        for ln in header_lines:
            f.write(ln if ln.endswith('\n') else (ln + '\n'))
        df.to_csv(f, sep='\t', index=False, header=False, float_format='%.6f')

# =========================
# 欠損補完ユーティリティ
# =========================

def _detect_marker_triplets(df, suffixes=('_X','_Y','_Z')):
    groups = {}
    for c in df.columns:
        if isinstance(c, str):
            for s in suffixes:
                if c.endswith(s):
                    base = c[:-len(s)]
                    groups.setdefault(base, {})[s] = c
    groups = {b: (cols[suffixes[0]], cols[suffixes[1]], cols[suffixes[2]])
              for b, cols in groups.items() if all(s in cols for s in suffixes)}
    return groups  # base -> (colX, colY, colZ)

def _runs_of_true(mask):
    runs = []
    n = len(mask)
    i = 0
    while i < n:
        if mask[i]:
            j = i
            while j+1 < n and mask[j+1]:
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    return runs

def _kabsch(A, B):
    # A, B: (M,3), M>=3
    Ac = A - A.mean(0)
    Bc = B - B.mean(0)
    U, S, Vt = np.linalg.svd(Ac.T @ Bc)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1] *= -1
        R = Vt.T @ U.T
    t = B.mean(0) - R @ A.mean(0)
    return R, t

def _fill_short_gaps_parametric(df, time_col=None, short_gap_frames=10, suffixes=('_X','_Y','_Z')):
    """
    端の外挿なし。短欠損（<= short_gap_frames）のみ三次スプラインで埋める。
    """
    groups = _detect_marker_triplets(df, suffixes)
    out = df.copy()
    report = {base: {'spline': 0, 'rigid': 0, 'anatomy': 0} for base in groups.keys()}

    if time_col is None:
        t = np.arange(len(out), dtype=float)
    else:
        t = pd.to_numeric(out[time_col], errors='coerce').to_numpy()

    for base, (cx, cy, cz) in groups.items():
        P = np.column_stack([
            pd.to_numeric(out[cx], errors='coerce').to_numpy(),
            pd.to_numeric(out[cy], errors='coerce').to_numpy(),
            pd.to_numeric(out[cz], errors='coerce').to_numpy(),
        ])
        finite_row = np.isfinite(P).all(axis=1) & np.isfinite(t)
        if finite_row.sum() < 2:
            continue

        cs = CubicSpline(t[finite_row], P[finite_row], axis=0, bc_type='natural', extrapolate=False)
        Phat = cs(t)

        miss_any = ~np.isfinite(P).all(axis=1)
        for s, e in _runs_of_true(miss_any):
            run_len = e - s + 1
            left_ok  = s-1 >= 0 and finite_row[s-1]
            right_ok = e+1 < len(finite_row) and finite_row[e+1]
            if run_len <= short_gap_frames and left_ok and right_ok:
                P[s:e+1, :] = Phat[s:e+1, :]
                report[base]['spline'] += run_len

        out.loc[:, cx], out.loc[:, cy], out.loc[:, cz] = P[:,0], P[:,1], P[:,2]

    return out, report

def _fill_long_gaps_rigidbody(df, cluster_groups, time_col=None, short_gap_frames=10, long_gap_frames=60, suffixes=('_X','_Y','_Z')):
    """
    クラスタごとに：アンカー形状（観測最多フレーム）を基準に、各フレームの共通観測点から剛体変換を推定。
    長欠損（short_gap_frames < len <= long_gap_frames）だけ置換。
    """
    out = df.copy()
    report = {}

    def _ensure(b):
        if b not in report:
            report[b] = {'spline': 0, 'rigid': 0, 'anatomy': 0}

    if time_col is None:
        _ = None  # 未使用

    groups_all = _detect_marker_triplets(out, suffixes)

    for cluster in cluster_groups or []:
        bases = [b for b in cluster if b in groups_all]
        if len(bases) < 3:
            continue

        Ps = []
        mask = []
        for b in bases:
            cx, cy, cz = groups_all[b]
            P = np.column_stack([
                pd.to_numeric(out[cx], errors='coerce').to_numpy(),
                pd.to_numeric(out[cy], errors='coerce').to_numpy(),
                pd.to_numeric(out[cz], errors='coerce').to_numpy()
            ])
            Ps.append(P)
            mask.append(np.isfinite(P).all(axis=1))
            _ensure(b)
        Ps = np.stack(Ps, axis=1)     # (F, M, 3)
        mask = np.stack(mask, axis=1) # (F, M)
        F, M, _ = Ps.shape

        obs_counts = mask.sum(axis=1)
        anchor = int(np.argmax(obs_counts))
        if obs_counts[anchor] < 3:
            continue
        A_all = Ps[anchor]         # (M,3)
        A_valid = mask[anchor]     # (M,)

        # マーカ別：長欠損 runs
        long_runs_per_marker = []
        for m in range(M):
            miss = ~mask[:, m]
            runs = []
            for s, e in _runs_of_true(miss):
                run_len = e - s + 1
                if short_gap_frames < run_len <= long_gap_frames:
                    runs.append((s, e))
            long_runs_per_marker.append(runs)

        # 各フレームで R,t
        for f in range(F):
            obs_idx = np.where(mask[f])[0]
            if len(obs_idx) < 3:
                continue
            common = [i for i in obs_idx if A_valid[i]]
            if len(common) < 3:
                continue
            A = A_all[common]
            B = Ps[f, common]
            try:
                Rm, tv = _kabsch(A, B)
            except np.linalg.LinAlgError:
                continue

            # 欠損点のみ、長欠損範囲だけ置換
            for m in range(M):
                if mask[f, m]:
                    continue
                runs = long_runs_per_marker[m]
                if not any(s <= f <= e for s, e in runs):
                    continue
                if not A_valid[m]:
                    continue
                p_hat = Rm @ A_all[m] + tv
                Ps[f, m] = p_hat
                mask[f, m] = True
                report[bases[m]]['rigid'] += 1

        # 反映
        for m, b in enumerate(bases):
            cx, cy, cz = groups_all[b]
            out.loc[:, cx] = Ps[:, m, 0]
            out.loc[:, cy] = Ps[:, m, 1]
            out.loc[:, cz] = Ps[:, m, 2]

    return out, report

def _best_anchor_frame(static_df, bases, min_points=3):
    groups = _detect_marker_triplets(static_df)
    idxs = [bases[i] for i in range(len(bases)) if bases[i] in groups]
    if not idxs:
        return None
    counts = []
    for f in range(len(static_df)):
        cnt = 0
        for b in idxs:
            cx, cy, cz = groups[b]
            p = np.array([
                static_df.at[f, cx],
                static_df.at[f, cy],
                static_df.at[f, cz]
            ], float)
            if np.isfinite(p).all():
                cnt += 1
        counts.append(cnt)
    if max(counts) < min_points:
        return None
    return int(np.argmax(counts))

def _get_positions(df, bases):
    groups = _detect_marker_triplets(df)
    out = {}
    for b in bases:
        if b in groups:
            cx, cy, cz = groups[b]
            P = np.column_stack([
                pd.to_numeric(df[cx], errors='coerce').to_numpy(),
                pd.to_numeric(df[cy], errors='coerce').to_numpy(),
                pd.to_numeric(df[cz], errors='coerce').to_numpy(),
            ])
            out[b] = P  # (F,3)
    return out  # dict: base -> (F,3)

def _transport_anatomy_from_static(static_df, dynamic_df, segments):
    out = dynamic_df.copy()
    report = {}

    dyn_groups = _detect_marker_triplets(dynamic_df)
    sta_groups = _detect_marker_triplets(static_df)

    F = len(dynamic_df)

    for seg in segments:
        name = seg.get('name', 'segment')
        anat_bases = seg.get('anat_bases', [])
        drv1 = seg.get('driver_primary', [])
        drv2 = seg.get('driver_fallback', [])

        # --- アンカー決定（一次ドライバ） ---
        anchor = _best_anchor_frame(static_df, drv1, min_points=3)
        if anchor is None and drv2:
            anchor = _best_anchor_frame(static_df, drv2, min_points=3)
        if anchor is None:
            continue

        # --- アンカー形状の準備 ---
        drv_bases_for_anchor = [b for b in (drv1 if drv1 else []) if b in sta_groups]
        if (not drv_bases_for_anchor) and drv2:
            drv_bases_for_anchor = [b for b in drv2 if b in sta_groups]
        A0 = []
        drv_bases_final = []
        for b in drv_bases_for_anchor:
            cx, cy, cz = sta_groups[b]
            p0 = np.array([
                static_df.at[anchor, cx],
                static_df.at[anchor, cy],
                static_df.at[anchor, cz]
            ], float)
            if np.isfinite(p0).all():
                A0.append(p0)
                drv_bases_final.append(b)
        if len(A0) < 3:
            continue
        A0 = np.stack(A0, axis=0)  # (M,3)

        anat_anchor = {}
        for b in anat_bases:
            if b in sta_groups:
                cx, cy, cz = sta_groups[b]
                p0 = np.array([
                    static_df.at[anchor, cx],
                    static_df.at[anchor, cy],
                    static_df.at[anchor, cz]
                ], float)
                if np.isfinite(p0).all():
                    anat_anchor[b] = p0

        drv1_dyn = _get_positions(dynamic_df, drv1) if drv1 else {}
        drv2_dyn = _get_positions(dynamic_df, drv2) if drv2 else {}

        for b in anat_bases:
            if b not in report:
                report[b] = {'spline': 0, 'rigid': 0, 'anatomy': 0}

        # --- 各フレームで R,t → 解剖点を運搬補完 ---
        for f in range(F):
            common = []
            B = []
            for i, b in enumerate(drv_bases_final):
                Pdyn = drv1_dyn.get(b, None)
                if Pdyn is not None:
                    pf = Pdyn[f]
                    if np.isfinite(pf).all():
                        common.append(i)
                        B.append(pf)
            use_fallback = False
            if len(common) < 3 and drv2:
                common = []
                B = []
                drv_bases_final_fb = [b for b in drv2 if b in sta_groups]
                A0_fb = []
                drv_bases_final_fb2 = []
                for b in drv_bases_final_fb:
                    cx, cy, cz = sta_groups[b]
                    p0 = np.array([
                        static_df.at[anchor, cx],
                        static_df.at[anchor, cy],
                        static_df.at[anchor, cz]
                    ], float)
                    if np.isfinite(p0).all():
                        A0_fb.append(p0)
                        drv_bases_final_fb2.append(b)
                if len(A0_fb) >= 3:
                    for i, b in enumerate(drv_bases_final_fb2):
                        Pdyn = drv2_dyn.get(b, None)
                        if Pdyn is not None:
                            pf = Pdyn[f]
                            if np.isfinite(pf).all():
                                common.append(i)
                                B.append(pf)
                    if len(common) >= 3:
                        A0_use = np.stack([A0_fb[i] for i in common], axis=0)
                        B = np.stack(B, axis=0)
                        try:
                            Rm, tv = _kabsch(A0_use, B)
                            use_fallback = True
                        except np.linalg.LinAlgError:
                            Rm = None
                    else:
                        Rm = None
                else:
                    Rm = None
            else:
                if len(common) >= 3:
                    A0_use = np.stack([A0[i] for i in common], axis=0)
                    B = np.stack(B, axis=0)
                    try:
                        Rm, tv = _kabsch(A0_use, B)
                    except np.linalg.LinAlgError:
                        Rm = None
                else:
                    Rm = None

            if Rm is None:
                continue

            dyn_groups_now = dyn_groups
            for b, p0 in anat_anchor.items():
                if b not in dyn_groups_now:
                    continue
                cx, cy, cz = dyn_groups_now[b]
                px = out.at[f, cx]; py = out.at[f, cy]; pz = out.at[f, cz]
                if np.isfinite(px) and np.isfinite(py) and np.isfinite(pz):
                    continue
                p_hat = Rm @ p0 + tv
                out.at[f, cx] = p_hat[0]
                out.at[f, cy] = p_hat[1]
                out.at[f, cz] = p_hat[2]
                report[b]['anatomy'] += 1

    return out, report

def fill_trc_gaps_with_anatomy(static_df,
                               dynamic_df,
                               short_gap_frames=10,
                               long_gap_frames=60,
                               rigid_clusters=None,
                               anatomy_segments=None):
    """
    1) 短欠損：パラメトリック（三次）で補完
    2) 長欠損：クラスタ剛体で補完
    3) 解剖点：静止TRCアンカーからドライバ剛体で運搬補完
    """
    df1, rep1 = _fill_short_gaps_parametric(dynamic_df, time_col=None,
                                            short_gap_frames=short_gap_frames)
    df2, rep2 = _fill_long_gaps_rigidbody(df1, cluster_groups=rigid_clusters,
                                          time_col=None,
                                          short_gap_frames=short_gap_frames,
                                          long_gap_frames=long_gap_frames)
    if anatomy_segments:
        df3, rep3 = _transport_anatomy_from_static(static_df, df2, anatomy_segments)
    else:
        df3, rep3 = df2, {}

    report = {}
    bases = set(rep1.keys()) | set(rep2.keys()) | set(rep3.keys())
    for b in bases:
        report[b] = {
            'spline': rep1.get(b, {}).get('spline', 0),
            'rigid':  rep2.get(b, {}).get('rigid', 0),
            'anatomy': rep3.get(b, {}).get('anatomy', 0),
        }
    return df3, report

# =========================
# 正規化（リサンプリング）
# =========================

def _finite_xy(x, y):
    m = np.isfinite(x) & np.isfinite(y)
    x2, y2 = x[m], y[m]
    if len(x2) == 0:
        return x[:1], y[:1]  # ダミー（後段でフォールバック）
    # x が単調増加でない場合にソート＆重複除去
    idx = np.argsort(x2)
    x2, y2 = x2[idx], y2[idx]
    uniq, ui = np.unique(x2, return_index=True)
    return x2[ui], y2[ui]

def _endpoint_slopes(x, y):
    # 端傾き（clamped用）：単純な1次差分
    if len(x) >= 2:
        s0 = (y[1] - y[0]) / (x[1] - x[0]) if x[1] != x[0] else 0.0
        s1 = (y[-1] - y[-2]) / (x[-1] - x[-2]) if x[-1] != x[-2] else 0.0
        return float(s0), float(s1)
    return 0.0, 0.0

def _interp_1d(x, y, xnew, method, bc_option='natural', s_param=0.0, warnings=None, col_name=None):
    """
    method: one of
      'cubic', 'cubic_notaknot', 'cubic_clamped', 'cubic_periodic',
      'linear', 'quadratic', 'quintic',
      'pchip', 'akima', 'cubic_smoothing'
    """
    x, y = _finite_xy(x, y)

    if len(x) == 1:
        # 定数で埋める
        return np.full_like(xnew, y[0], dtype=float)

    try:
        if method == 'linear':
            # np.interp は外挿しないので左右は端値保持にする
            ynew = np.interp(xnew, x, y, left=y[0], right=y[-1])
            return ynew.astype(float)

        elif method == 'quadratic':
            k = 2
            if len(x) < k+1:
                if warnings is not None:
                    warnings.append(f"[fallback→linear] 点不足 (k=2) {col_name or ''}")
                return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)
            spl = InterpolatedUnivariateSpline(x, y, k=k)
            return spl(xnew).astype(float)

        elif method == 'quintic':
            k = 5
            if len(x) < k+1:
                if len(x) >= 4:
                    # cubic にフォールバック
                    s0, s1 = _endpoint_slopes(x, y)
                    cs = CubicSpline(x, y, bc_type=((1, s0), (1, s1)))
                    return cs(xnew).astype(float)
                if warnings is not None:
                    warnings.append(f"[fallback→linear] 点不足 (k=5) {col_name or ''}")
                return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)
            spl = InterpolatedUnivariateSpline(x, y, k=k)
            return spl(xnew).astype(float)

        elif method == 'pchip':
            if len(x) < 2:
                return np.full_like(xnew, y[0], dtype=float)
            f = PchipInterpolator(x, y, extrapolate=True)
            return f(xnew).astype(float)

        elif method == 'akima':
            if len(x) < 5:
                if warnings is not None:
                    warnings.append(f"[fallback→linear] 点不足 (Akimaは>=5推奨) {col_name or ''}")
                return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)
            f = Akima1DInterpolator(x, y)
            return f(xnew).astype(float)

        elif method.startswith('cubic'):
            bc = 'natural'
            if method == 'cubic_notaknot':
                bc = 'not-a-knot'
            elif method == 'cubic_clamped':
                s0, s1 = _endpoint_slopes(x, y)
                bc = ((1, s0), (1, s1))
            elif method == 'cubic_periodic':
                # 端点一致性チェック
                if abs(y[0] - y[-1]) > 1e-9:
                    if warnings is not None:
                        warnings.append(f"[cubic_periodic→natural] 端点が一致しない列を natural にフォールバック {col_name or ''}")
                    bc = 'natural'
                else:
                    bc = 'periodic'
            cs = CubicSpline(x, y, bc_type=bc, extrapolate=True)
            return cs(xnew).astype(float)

        elif method == 'cubic_smoothing':
            # s は絶対量（総二乗残差に対する許容値）。小さければ補間に近づく
            k = 3
            if len(x) < k+1:
                if warnings is not None:
                    warnings.append(f"[fallback→linear] 点不足 (smoothing k=3) {col_name or ''}")
                return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)
            s_val = float(s_param) if s_param is not None else 0.0
            us = UnivariateSpline(x, y, k=k, s=max(0.0, s_val))
            return us(xnew).astype(float)

        else:
            # 未知 → 線形
            if warnings is not None:
                warnings.append(f"[fallback→linear] 未知の method={method} {col_name or ''}")
            return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)

    except Exception as e:
        if warnings is not None:
            warnings.append(f"[fallback→linear] {col_name or ''} : {e}")
        return np.interp(xnew, x, y, left=y[0], right=y[-1]).astype(float)

def normalize_trc_dataframe(df_in,
                            n_samples=100,
                            method_key='cubic',          # デフォルト：CubicSpline(natural)
                            bc_option='natural',         # 互換保持（未使用: method_key に含める方針）
                            s_param=0.0,
                            use_time_param=True,
                            time_output_01=True,
                            warnings=None):
    """
    df_in: 欠損補完後のTRC DataFrame（数値化済み）
    出力: 同じ列構造で、Frame#=1..N, Time=0..1(既定) の正規化系列
    """
    df = df_in.copy()
    cols = list(df.columns)
    if len(cols) < 2:
        raise ValueError("TRCの最初の2列（Frame#, Time）が見つかりません。")

    # パラメタ化
    if use_time_param and ('Time' in cols):
        t = pd.to_numeric(df['Time'], errors='coerce').to_numpy(dtype=float)
        t_min, t_max = np.nanmin(t), np.nanmax(t)
        if not np.isfinite(t_min) or not np.isfinite(t_max) or t_max == t_min:
            # フォールバック：フレーム
            u = np.linspace(0.0, 1.0, len(df))
        else:
            u = (t - t_min) / (t_max - t_min)
    else:
        u = np.linspace(0.0, 1.0, len(df))

    u_new = np.linspace(0.0, 1.0, int(n_samples))

    # 出力の枠
    out = pd.DataFrame()
    out['Frame#'] = np.arange(1, len(u_new) + 1, dtype=int)
    if time_output_01:
        out['Time'] = u_new
    else:
        # 元Timeを線形に引き伸ばす（use_time_param=Trueで元Timeが妥当なときのみ意味あり）
        if use_time_param and ('Time' in cols):
            t = pd.to_numeric(df['Time'], errors='coerce').to_numpy(dtype=float)
            t_min, t_max = np.nanmin(t), np.nanmax(t)
            if np.isfinite(t_min) and np.isfinite(t_max) and t_max > t_min:
                out['Time'] = t_min + u_new * (t_max - t_min)
            else:
                out['Time'] = u_new
        else:
            out['Time'] = u_new

    # 各列を補間（Frame#, Time 以外）
    for c in cols[2:]:
        y = pd.to_numeric(df[c], errors='coerce').to_numpy(dtype=float)
        y_new = _interp_1d(u, y, u_new, method=method_key, bc_option=bc_option, s_param=s_param, warnings=warnings, col_name=c)
        out[c] = y_new

    return out

# =========================
# GUI
# =========================

def _parse_marker_list(text):
    if not text:
        return []
    parts = re.split(r'[,\s、，]+', text.strip())
    return [p for p in (s.strip() for s in parts) if p]

class TrcSplineNormalizationGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.static_trc = None
        self.dynamic_trc = None
        self.dynamic_trc_folder = None
        self.output_dir = None

        container = QWidget()
        layout = QVBoxLayout(container)

        # --- 入出力 ---
        io_box = QGroupBox("入出力")
        io_l = QVBoxLayout()

        # 静止TRC
        hb = QHBoxLayout()
        self.static_lbl = QLabel("静止TRC: 未選択")
        btn = QPushButton("選択")
        btn.clicked.connect(self._pick_static)
        hb.addWidget(self.static_lbl); hb.addWidget(btn)
        io_l.addLayout(hb)

        # 動作TRC（ファイル or フォルダ）
        hb = QHBoxLayout()
        self.dynamic_lbl = QLabel("動作TRC: 未選択")
        btnf = QPushButton("ファイル") ; btnf.clicked.connect(self._pick_dynamic_file)
        btnD = QPushButton("フォルダ") ; btnD.clicked.connect(self._pick_dynamic_folder)
        hb.addWidget(self.dynamic_lbl); hb.addWidget(btnf); hb.addWidget(btnD)
        io_l.addLayout(hb)

        # 出力先
        hb = QHBoxLayout()
        self.out_lbl = QLabel("出力先: 未選択")
        btno = QPushButton("選択"); btno.clicked.connect(self._pick_outdir)
        hb.addWidget(self.out_lbl); hb.addWidget(btno)
        io_l.addLayout(hb)

        io_box.setLayout(io_l)
        layout.addWidget(io_box)

        # --- 欠損補完パラメータ ---
        prm_box = QGroupBox("欠損補完パラメータ")
        prm_l = QHBoxLayout()
        self.short_edit = QLineEdit("10"); prm_l.addWidget(QLabel("短欠損しきい値（フレーム）")); prm_l.addWidget(self.short_edit)
        self.long_edit  = QLineEdit("60"); prm_l.addWidget(QLabel("長欠損しきい値（フレーム）")); prm_l.addWidget(self.long_edit)
        prm_box.setLayout(prm_l)
        layout.addWidget(prm_box)

        # --- クラスタ定義 ---
        clu_box = QGroupBox("クラスタ定義（カンマ区切り）")
        clu_l = QVBoxLayout()
        self.r_thigh = QLineEdit(",".join([f"R_D_C{i}" for i in range(1,11)]))
        self.l_thigh = QLineEdit(",".join([f"L_D_C{i}" for i in range(1,11)]))
        self.r_shank = QLineEdit(",".join([f"R_K_C{i}" for i in range(1,11)]))
        self.l_shank = QLineEdit(",".join([f"L_K_C{i}" for i in range(1,11)]))

        row = QHBoxLayout(); row.addWidget(QLabel("右大腿クラスタ")); row.addWidget(self.r_thigh); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("左大腿クラスタ")); row.addWidget(self.l_thigh); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("右下腿クラスタ")); row.addWidget(self.r_shank); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("左下腿クラスタ")); row.addWidget(self.l_shank); clu_l.addLayout(row)

        clu_box.setLayout(clu_l)
        layout.addWidget(clu_box)

        # --- 解剖点の運搬補完 ---
        anat_box = QGroupBox("解剖点の運搬補完（静止TRCアンカーから剛体追随）")
        anat_l = QVBoxLayout()

        self.use_pelvis = QCheckBox("骨盤 解剖点を運搬補完する")
        self.use_pelvis.setChecked(True)
        self.pelvis_anat = QLineEdit("R_IC,L_IC,R_GT,L_GT")
        self.pelvis_drv1 = QLineEdit("R_IC,L_IC,R_GT,L_GT")
        self.pelvis_drv2 = QLineEdit("")

        g = QGroupBox("骨盤")
        gl = QVBoxLayout()
        r = QHBoxLayout(); r.addWidget(QLabel("解剖点")); r.addWidget(self.pelvis_anat); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("一次ドライバ")); r.addWidget(self.pelvis_drv1); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("フォールバック")); r.addWidget(self.pelvis_drv2); gl.addLayout(r)
        g.setLayout(gl)
        anat_l.addWidget(self.use_pelvis); anat_l.addWidget(g)

        self.use_rfoot = QCheckBox("右足部 解剖点を運搬補完する")
        self.use_rfoot.setChecked(True)
        self.rfoot_anat = QLineEdit("R_MT1,R_MT5,R_CAL")
        self.rfoot_drv1 = QLineEdit("R_MT1,R_MT5,R_CAL")
        self.rfoot_drv2 = QLineEdit(",".join([f"R_K_C{i}" for i in range(1,11)]))

        g = QGroupBox("右足部")
        gl = QVBoxLayout()
        r = QHBoxLayout(); r.addWidget(QLabel("解剖点")); r.addWidget(self.rfoot_anat); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("一次ドライバ")); r.addWidget(self.rfoot_drv1); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("フォールバック")); r.addWidget(self.rfoot_drv2); gl.addLayout(r)
        g.setLayout(gl)
        anat_l.addWidget(self.use_rfoot); anat_l.addWidget(g)

        self.use_lfoot = QCheckBox("左足部 解剖点を運搬補完する")
        self.use_lfoot.setChecked(True)
        self.lfoot_anat = QLineEdit("L_MT1,L_MT5,L_CAL")
        self.lfoot_drv1 = QLineEdit("L_MT1,L_MT5,L_CAL")
        self.lfoot_drv2 = QLineEdit(",".join([f"L_K_C{i}" for i in range(1,11)]))

        g = QGroupBox("左足部")
        gl = QVBoxLayout()
        r = QHBoxLayout(); r.addWidget(QLabel("解剖点")); r.addWidget(self.lfoot_anat); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("一次ドライバ")); r.addWidget(self.lfoot_drv1); gl.addLayout(r)
        r = QHBoxLayout(); r.addWidget(QLabel("フォールバック")); r.addWidget(self.lfoot_drv2); gl.addLayout(r)
        g.setLayout(gl)
        anat_l.addWidget(self.use_lfoot); anat_l.addWidget(g)

        anat_box.setLayout(anat_l)
        layout.addWidget(anat_box)

        # --- 正規化（リサンプリング） ---
        norm_box = QGroupBox("正規化（リサンプリング）")
        nvl = QVBoxLayout()

        self.norm_enable = QCheckBox("正規化を行う")
        self.norm_enable.setChecked(True)

        row = QHBoxLayout()
        row.addWidget(QLabel("出力サンプル数 N"))
        self.n_samples_edit = QLineEdit("100")
        row.addWidget(self.n_samples_edit)
        nvl.addWidget(self.norm_enable); nvl.addLayout(row)

        row = QHBoxLayout()
        row.addWidget(QLabel("補間法"))
        self.method_combo = QComboBox()
        # 表示名 → 内部キー
        self.method_items = [
            ("CubicSpline (natural)",      "cubic"),
            ("CubicSpline (not-a-knot)",   "cubic_notaknot"),
            ("CubicSpline (clamped, finite-diff slope)", "cubic_clamped"),
            ("CubicSpline (periodic, 非閉路はnaturalへfallback)", "cubic_periodic"),
            ("Linear",                     "linear"),
            ("Quadratic spline (k=2)",     "quadratic"),
            ("Quintic spline (k=5)",       "quintic"),
            ("PCHIP (monotone)",           "pchip"),
            ("Akima",                      "akima"),
            ("Cubic smoothing spline (s>0)", "cubic_smoothing"),
        ]
        for name, key in self.method_items:
            self.method_combo.addItem(name, key)
        self.method_combo.setCurrentIndex(0)
        row.addWidget(self.method_combo)
        nvl.addLayout(row)

        row = QHBoxLayout()
        row.addWidget(QLabel("s（Cubic smoothing 用）"))
        self.s_edit = QLineEdit("0.0")
        row.addWidget(self.s_edit)
        nvl.addLayout(row)

        row = QHBoxLayout()
        self.use_time_chk = QCheckBox("Time 列でパラメタ化（無効時はフレーム）")
        self.use_time_chk.setChecked(True)
        row.addWidget(self.use_time_chk)
        nvl.addLayout(row)

        row = QHBoxLayout()
        self.time01_chk = QCheckBox("Time を 0–1 に正規化して出力")
        self.time01_chk.setChecked(True)
        row.addWidget(self.time01_chk)
        nvl.addLayout(row)

        norm_box.setLayout(nvl)
        layout.addWidget(norm_box)

        # 実行とログ
        self.run_btn = QPushButton("欠損補完 ＋（任意で）正規化 を実行")
        self.run_btn.clicked.connect(self._run)
        self.log = QTextEdit(); self.log.setReadOnly(True)
        layout.addWidget(self.run_btn); layout.addWidget(self.log)

        # スクロール親
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(container)
        root = QVBoxLayout(self); root.addWidget(scroll)
        self.setLayout(root)

    # ---- pickers ----
    def _pick_static(self):
        path, _ = QFileDialog.getOpenFileName(self, "静止TRCを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.static_trc = path
            self.static_lbl.setText(f"静止TRC: {os.path.basename(path)}")

    def _pick_dynamic_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "動作TRC（ファイル）を選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.dynamic_trc = path
            self.dynamic_trc_folder = None
            self.dynamic_lbl.setText(f"動作TRC: {os.path.basename(path)}")

    def _pick_dynamic_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "動作TRC（フォルダ）を選択", "")
        if folder:
            self.dynamic_trc_folder = folder
            self.dynamic_trc = None
            self.dynamic_lbl.setText(f"動作TRC（フォルダ）: {folder}")

    def _pick_outdir(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダを選択", "")
        if path:
            self.output_dir = path
            self.out_lbl.setText(f"出力先: {path}")

    # ---- helpers ----
    def _make_segments(self):
        segments = []
        if self.use_pelvis.isChecked():
            segments.append({
                'name': 'Pelvis',
                'anat_bases': _parse_marker_list(self.pelvis_anat.text()),
                'driver_primary': _parse_marker_list(self.pelvis_drv1.text()),
                'driver_fallback': _parse_marker_list(self.pelvis_drv2.text()),
            })
        if self.use_rfoot.isChecked():
            segments.append({
                'name': 'RightFoot',
                'anat_bases': _parse_marker_list(self.rfoot_anat.text()),
                'driver_primary': _parse_marker_list(self.rfoot_drv1.text()),
                'driver_fallback': _parse_marker_list(self.rfoot_drv2.text()),
            })
        if self.use_lfoot.isChecked():
            segments.append({
                'name': 'LeftFoot',
                'anat_bases': _parse_marker_list(self.lfoot_anat.text()),
                'driver_primary': _parse_marker_list(self.lfoot_drv1.text()),
                'driver_fallback': _parse_marker_list(self.lfoot_drv2.text()),
            })
        return segments

    def _make_clusters(self):
        clusters = []
        r_thigh = _parse_marker_list(self.r_thigh.text())
        l_thigh = _parse_marker_list(self.l_thigh.text())
        r_shank = _parse_marker_list(self.r_shank.text())
        l_shank = _parse_marker_list(self.l_shank.text())
        if len(r_thigh) >= 3: clusters.append(r_thigh)
        if len(l_thigh) >= 3: clusters.append(l_thigh)
        if len(r_shank) >= 3: clusters.append(r_shank)
        if len(l_shank) >= 3: clusters.append(l_shank)
        return clusters

    def _process_one(self, static_path, dynamic_path, out_dir, short_frames, long_frames):
        try:
            static_df  = load_trc(static_path)
            dynamic_df = load_trc(dynamic_path)
            header = read_trc_header(dynamic_path)

            # 構成
            clusters = self._make_clusters()
            segments = self._make_segments()

            # 1) 欠損補完
            filled_df, report = fill_trc_gaps_with_anatomy(
                static_df, dynamic_df,
                short_gap_frames=short_frames,
                long_gap_frames=long_frames,
                rigid_clusters=clusters,
                anatomy_segments=segments
            )

            base = os.path.splitext(os.path.basename(dynamic_path))[0]

            # 2) 出力（欠損補完のみ）
            out_trc_filled = os.path.join(out_dir, f"{base}_filled.trc")
            save_trc_with_header(out_trc_filled, header, filled_df)

            msgs = [f"[OK] {base}_filled.trc を保存しました。"]

            # 3) （任意）正規化
            if self.norm_enable.isChecked():
                try:
                    N = int(float(self.n_samples_edit.text()))
                    if N < 2:
                        raise ValueError
                except:
                    return "[ERR] 正規化 N は2以上の整数で指定してください。"

                method_key = self.method_combo.currentData()
                try:
                    s_val = float(self.s_edit.text())
                except:
                    s_val = 0.0

                warnings = []
                norm_df = normalize_trc_dataframe(
                    filled_df,
                    n_samples=N,
                    method_key=method_key,
                    s_param=s_val,
                    use_time_param=self.use_time_chk.isChecked(),
                    time_output_01=self.time01_chk.isChecked(),
                    warnings=warnings
                )

                out_trc_norm = os.path.join(out_dir, f"{base}_filled_norm{N:03d}.trc")
                save_trc_with_header(out_trc_norm, header, norm_df)
                msgs.append(f"[OK] {base}_filled_norm{N:03d}.trc を保存しました。")
                if warnings:
                    msgs.append("[WARN] " + " / ".join(warnings))

            return "\n".join(msgs)

        except Exception as e:
            import traceback
            return f"[ERR] {os.path.basename(dynamic_path)} : {e}\n{traceback.format_exc()}"

    def _run(self):
        if not self.static_trc:
            QMessageBox.warning(self, "警告", "静止TRCを選択してください。")
            return
        if not (self.dynamic_trc or self.dynamic_trc_folder):
            QMessageBox.warning(self, "警告", "動作TRC（ファイルまたはフォルダ）を選択してください。")
            return
        if not self.output_dir:
            QMessageBox.warning(self, "警告", "出力先フォルダを選択してください。")
            return
        try:
            short_frames = int(float(self.short_edit.text()))
            long_frames  = int(float(self.long_edit.text()))
            if short_frames < 0 or long_frames < 0 or short_frames >= long_frames:
                raise ValueError
        except:
            QMessageBox.warning(self, "警告", "しきい値は 0 ≤ 短欠損 < 長欠損 の整数で指定してください。")
            return

        msgs = []
        if self.dynamic_trc_folder:
            files = [f for f in os.listdir(self.dynamic_trc_folder) if f.lower().endswith('.trc')]
            if not files:
                QMessageBox.warning(self, "警告", "選択フォルダに .trc が見つかりません。")
                return
            for fn in sorted(files):
                path = os.path.join(self.dynamic_trc_folder, fn)
                msgs.append(self._process_one(self.static_trc, path, self.output_dir, short_frames, long_frames))
        else:
            msgs.append(self._process_one(self.static_trc, self.dynamic_trc, self.output_dir, short_frames, long_frames))

        self.log.setText("\n".join(msgs))
        QMessageBox.information(self, "完了", "処理が完了しました。")

# =========================
# main
# =========================

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = TrcSplineNormalizationGUI()
    w.setWindowTitle("TRC 欠損補完＋正規化ツール（スプライン選択可）")
    w.resize(980, 820)
    w.show()
    sys.exit(app.exec_())
