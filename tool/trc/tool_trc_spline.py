import os
import re
import warnings
import numpy as np
import pandas as pd

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QScrollArea,
    QLabel, QPushButton, QFileDialog, QLineEdit, QTextEdit, QMessageBox, QCheckBox, QComboBox
)

from scipy.interpolate import (
    CubicSpline,
    PchipInterpolator,
    Akima1DInterpolator,
    InterpolatedUnivariateSpline,
    CubicHermiteSpline,
    UnivariateSpline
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

# ---- 1D 補間器の構築 ----

def _finite_diff_end_slope(x, y, at_left=True):
    """端点傾き（一次精度）"""
    if at_left:
        if len(x) >= 2:
            return (y[1] - y[0]) / (x[1] - x[0])
    else:
        if len(x) >= 2:
            return (y[-1] - y[-2]) / (x[-1] - x[-2])
    return 0.0

def _catmull_rom_slopes(x, y, tau=0.0):
    """
    非一様刻み対応の簡易 Catmull–Rom/ Cardinal 風勾配推定。
    m_i = (1-τ) * 重み付き中心差分, 端点は片側差分
    """
    n = len(x)
    m = np.empty(n, dtype=float)
    if n < 2:
        return np.zeros(n, dtype=float)
    m[0]  = (1.0 - tau) * (y[1] - y[0]) / (x[1] - x[0])
    m[-1] = (1.0 - tau) * (y[-1] - y[-2]) / (x[-1] - x[-2])
    for i in range(1, n-1):
        dxp = x[i+1] - x[i]
        dxm = x[i]   - x[i-1]
        s1 = (y[i]   - y[i-1]) / dxm
        s2 = (y[i+1] - y[i])   / dxp
        m[i] = (1.0 - tau) * (dxp * s1 + dxm * s2) / (dxp + dxm)
    return m

def _build_interpolator(x, y, method, params):
    """
    method: 文字列キー
    戻り値: f(xq) を返す callable
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if np.any(~np.isfinite(x)) or np.any(~np.isfinite(y)):
        raise ValueError("x or y has non-finite values.")
    if np.any(np.diff(x) <= 0):
        # x は厳密昇順が必要
        order = np.argsort(x)
        x = x[order]; y = y[order]
        if np.any(np.diff(x) <= 0):
            raise ValueError("x must be strictly increasing for interpolation.")

    m = method

    # --- 線形 ---
    if m == 'linear':
        from scipy.interpolate import interp1d
        f = interp1d(x, y, kind='linear', bounds_error=False, fill_value=np.nan, assume_sorted=True)
        return lambda xq: f(xq)

    # --- 二次 / 五次 (補間スプライン) ---
    if m == 'quadratic':
        if len(x) < 3:
            raise ValueError("Quadratic needs >=3 points.")
        spl = InterpolatedUnivariateSpline(x, y, k=2)
        return lambda xq: spl(xq)

    if m == 'quintic':
        if len(x) < 6:
            raise ValueError("Quintic needs >=6 points.")
        spl = InterpolatedUnivariateSpline(x, y, k=5)
        return lambda xq: spl(xq)

    # --- 三次 (バリエーション) ---
    if m == 'cubic_notaknot':
        cs = CubicSpline(x, y, bc_type='not-a-knot', extrapolate=False)
        return lambda xq: cs(xq)

    if m == 'cubic_natural':
        cs = CubicSpline(x, y, bc_type='natural', extrapolate=False)
        return lambda xq: cs(xq)

    if m == 'cubic_clamped':
        # 端傾きは有限差分で自動推定
        if len(x) < 2:
            raise ValueError("Clamped cubic needs >=2 points.")
        dy0 = _finite_diff_end_slope(x, y, at_left=True)
        dyn = _finite_diff_end_slope(x, y, at_left=False)
        cs = CubicSpline(x, y, bc_type=((1, dy0), (1, dyn)), extrapolate=False)
        return lambda xq: cs(xq)

    if m == 'cubic_periodic':
        # SciPy の periodic は y[0]==y[-1] を要求
        if not np.isclose(y[0], y[-1], atol=1e-8, rtol=1e-8):
            raise ValueError("Periodic cubic requires y[0]==y[-1].")
        cs = CubicSpline(x, y, bc_type='periodic', extrapolate=False)
        return lambda xq: cs(xq)

    # --- 形状保全・単調性重視 ---
    if m == 'pchip':
        if len(x) < 2:
            raise ValueError("PCHIP needs >=2 points.")
        pch = PchipInterpolator(x, y, extrapolate=False)
        return lambda xq: pch(xq)

    if m == 'akima':
        if len(x) < 5:
            raise ValueError("Akima needs >=5 points.")
        ak = Akima1DInterpolator(x, y)
        return lambda xq: ak(xq)

    # --- エルミート（Catmull–Rom/Cardinal 風） ---
    if m == 'hermite_catmull':
        tau = float(params.get('tau', 0.0))
        if len(x) < 2:
            raise ValueError("Hermite needs >=2 points.")
        dydx = _catmull_rom_slopes(x, y, tau=max(0.0, min(1.0, tau)))
        hs = CubicHermiteSpline(x, y, dydx)
        return lambda xq: hs(xq)

    # --- スムージングスプライン（近似） ---
    if m == 'smoothing_cubic':
        s = float(params.get('s', 0.0))
        if len(x) < 4:
            raise ValueError("Cubic smoothing needs >=4 points.")
        us = UnivariateSpline(x, y, k=3, s=max(0.0, s))
        return lambda xq: us(xq)

    if m == 'smoothing_quintic':
        s = float(params.get('s', 0.0))
        if len(x) < 6:
            raise ValueError("Quintic smoothing needs >=6 points.")
        us = UnivariateSpline(x, y, k=5, s=max(0.0, s))
        return lambda xq: us(xq)

    # フォールバック
    cs = CubicSpline(x, y, bc_type='not-a-knot', extrapolate=False)
    return lambda xq: cs(xq)

def _interpolate_1d(x_all, y_all, finite_mask, method, params):
    """
    全フレーム x_all に対して、有限な点のみ使って補間器を作成し yhat を返す。
    エラー時はフォールバック（PCHIP→線形→最近傍）で堅牢化。
    """
    x_obs = x_all[finite_mask]
    y_obs = y_all[finite_mask]
    if len(x_obs) < 2:
        return np.full_like(y_all, np.nan, dtype=float)

    try:
        f = _build_interpolator(x_obs, y_obs, method, params)
        yhat = f(x_all)
        return np.asarray(yhat, dtype=float)
    except Exception as e_main:
        # フォールバック
        try:
            f = _build_interpolator(x_obs, y_obs, 'pchip', {})
            return np.asarray(f(x_all), dtype=float)
        except Exception:
            try:
                from scipy.interpolate import interp1d
                f = interp1d(x_obs, y_obs, kind='linear', bounds_error=False, fill_value=np.nan, assume_sorted=True)
                return np.asarray(f(x_all), dtype=float)
            except Exception:
                yhat = np.full_like(y_all, np.nan, dtype=float)
                # 最近傍で最低限
                for i, xi in enumerate(x_all):
                    j = np.argmin(np.abs(x_obs - xi))
                    yhat[i] = y_obs[j]
                return yhat

def _fill_short_gaps_parametric(df, time_col=None, short_gap_frames=10,
                                suffixes=('_X','_Y','_Z'),
                                interp_method='cubic_notaknot',
                                interp_params=None):
    """
    端の外挿なし。短欠損（<= short_gap_frames）のみ選択法で埋める。
    """
    if interp_params is None:
        interp_params = {}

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

        # 各軸ごとに yhat を作る
        Phat = np.empty_like(P, dtype=float)
        for k in range(3):
            Phat[:, k] = _interpolate_1d(t, P[:, k], np.isfinite(P[:, k]) & np.isfinite(t),
                                         interp_method, interp_params)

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

        # 補完対象のアンカー座標（解剖点）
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

        # 動作側：ドライバの座標列
        drv1_dyn = _get_positions(dynamic_df, drv1) if drv1 else {}
        drv2_dyn = _get_positions(dynamic_df, drv2) if drv2 else {}

        # レポート初期化
        for b in anat_bases:
            if b not in report:
                report[b] = {'spline': 0, 'rigid': 0, 'anatomy': 0}

        # --- 各フレームで R,t → 解剖点を運搬補完 ---
        for f in range(F):
            # 一次ドライバ
            common = []
            B = []
            for i, b in enumerate(drv_bases_final):
                Pdyn = drv1_dyn.get(b, None)
                if Pdyn is not None:
                    pf = Pdyn[f]
                    if np.isfinite(pf).all():
                        common.append(i)
                        B.append(pf)

            Rm = None; tv = None
            if len(common) >= 3:
                A0_use = np.stack([A0[i] for i in common], axis=0)
                B = np.stack(B, axis=0)
                try:
                    Rm, tv = _kabsch(A0_use, B)
                except np.linalg.LinAlgError:
                    Rm = None

            # フォールバック
            if Rm is None and drv2:
                drv_bases_final_fb = [b for b in drv2 if b in sta_groups]
                A0_fb = []
                for b in drv_bases_final_fb:
                    cx, cy, cz = sta_groups[b]
                    p0 = np.array([
                        static_df.at[anchor, cx],
                        static_df.at[anchor, cy],
                        static_df.at[anchor, cz]
                    ], float)
                    if np.isfinite(p0).all():
                        A0_fb.append(p0)
                if len(A0_fb) >= 3:
                    B = []
                    idxs = []
                    for i, b in enumerate(drv_bases_final_fb):
                        Pdyn = drv2_dyn.get(b, None)
                        if Pdyn is not None:
                            pf = Pdyn[f]
                            if np.isfinite(pf).all():
                                idxs.append(i)
                                B.append(pf)
                    if len(idxs) >= 3:
                        A0_use = np.stack([A0_fb[i] for i in idxs], axis=0)
                        B = np.stack(B, axis=0)
                        try:
                            Rm, tv = _kabsch(A0_use, B)
                        except np.linalg.LinAlgError:
                            Rm = None

            if Rm is None:
                continue

            for b, p0 in anat_anchor.items():
                if b not in dyn_groups:
                    continue
                cx, cy, cz = dyn_groups[b]
                px = out.at[f, cx]; py = out.at[f, cy]; pz = out.at[f, cz]
                if np.isfinite(px) and np.isfinite(py) and np.isfinite(pz):
                    continue  # 実測があるときは触らない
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
                               anatomy_segments=None,
                               interp_method='cubic_notaknot',
                               interp_params=None):
    """
    1) 短欠損：選択スプラインで補完
    2) 長欠損：クラスタ剛体で補完
    3) 解剖点：静止TRCアンカーからドライバ剛体で運搬補完
    """
    df1, rep1 = _fill_short_gaps_parametric(dynamic_df, time_col=None,
                                            short_gap_frames=short_gap_frames,
                                            interp_method=interp_method,
                                            interp_params=interp_params or {})
    df2, rep2 = _fill_long_gaps_rigidbody(df1, cluster_groups=rigid_clusters,
                                          time_col=None,
                                          short_gap_frames=short_gap_frames,
                                          long_gap_frames=long_gap_frames)
    if anatomy_segments:
        df3, rep3 = _transport_anatomy_from_static(static_df, df2, anatomy_segments)
    else:
        df3, rep3 = df2, {}

    # レポート結合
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
# GUI
# =========================

def _parse_marker_list(text):
    if not text:
        return []
    # 全角カンマや空白も区切りに
    parts = re.split(r'[,\s、，]+', text.strip())
    return [p for p in (s.strip() for s in parts) if p]

class TrcSplineGUI(QWidget):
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
        prm_v = QVBoxLayout()

        row = QHBoxLayout()
        self.short_edit = QLineEdit("10"); row.addWidget(QLabel("短欠損しきい値（フレーム）")); row.addWidget(self.short_edit)
        self.long_edit  = QLineEdit("60"); row.addWidget(QLabel("長欠損しきい値（フレーム）")); row.addWidget(self.long_edit)
        prm_v.addLayout(row)

        # --- 補間法選択 ---
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("短欠損の補間法"))
        self.method_cb = QComboBox()
        # 表示名 と 内部キー
        self._method_items = [
            ("三次 Not-a-knot (推奨デフォルト)", "cubic_notaknot"),
            ("三次 Natural", "cubic_natural"),
            ("三次 Clamped（端傾き=自動推定）", "cubic_clamped"),
            ("三次 Periodic（y[0]=y[-1] 必須）", "cubic_periodic"),
            ("線形", "linear"),
            ("二次 (k=2)", "quadratic"),
            ("五次 (k=5)", "quintic"),
            ("PCHIP（単調性保存）", "pchip"),
            ("Akima（ローカル安定）", "akima"),
            ("エルミート（Catmull–Rom / τ）", "hermite_catmull"),
            ("スムージング（Cubic, s）", "smoothing_cubic"),
            ("スムージング（Quintic, s）", "smoothing_quintic"),
        ]
        for name, key in self._method_items:
            self.method_cb.addItem(name, key)
        self.method_cb.setCurrentIndex(0)  # デフォルト: 三次 Not-a-knot
        row2.addWidget(self.method_cb)
        prm_v.addLayout(row2)

        # 追加パラメータ（τ, s）
        row3 = QHBoxLayout()
        self.tau_edit = QLineEdit("0.0")
        self.s_edit   = QLineEdit("0.0")
        row3.addWidget(QLabel("τ（Hermite 用）")); row3.addWidget(self.tau_edit)
        row3.addWidget(QLabel("s（Smoothing 用）")); row3.addWidget(self.s_edit)
        prm_v.addLayout(row3)

        prm_box.setLayout(prm_v)
        layout.addWidget(prm_box)

        # --- クラスタ定義（長欠損の剛体補完に使用） ---
        clu_box = QGroupBox("クラスタ定義（カンマ区切り）")
        clu_l = QVBoxLayout()
        # 右大腿
        self.r_thigh = QLineEdit(",".join([f"R_D_C{i}" for i in range(1,11)]))
        # 左大腿
        self.l_thigh = QLineEdit(",".join([f"L_D_C{i}" for i in range(1,11)]))
        # 右下腿
        self.r_shank = QLineEdit(",".join([f"R_K_C{i}" for i in range(1,11)]))
        # 左下腿
        self.l_shank = QLineEdit(",".join([f"L_K_C{i}" for i in range(1,11)]))

        row = QHBoxLayout(); row.addWidget(QLabel("右大腿クラスタ")); row.addWidget(self.r_thigh); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("左大腿クラスタ")); row.addWidget(self.l_thigh); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("右下腿クラスタ")); row.addWidget(self.r_shank); clu_l.addLayout(row)
        row = QHBoxLayout(); row.addWidget(QLabel("左下腿クラスタ")); row.addWidget(self.l_shank); clu_l.addLayout(row)

        clu_box.setLayout(clu_l)
        layout.addWidget(clu_box)

        # --- 解剖点の運搬補完（静止TRCアンカー） ---
        anat_box = QGroupBox("解剖点の運搬補完（静止TRCアンカーから剛体追随）")
        anat_l = QVBoxLayout()

        # 骨盤（解剖点 + ドライバ）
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

        # 右足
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

        # 左足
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

        # 実行とログ
        self.run_btn = QPushButton("欠損補完を実行")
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

    # ---- helper for method params ----
    def _current_interp_method_and_params(self):
        key = self.method_cb.currentData()
        params = {}
        if key == 'hermite_catmull':
            try:
                params['tau'] = float(self.tau_edit.text())
            except:
                params['tau'] = 0.0
        if key in ('smoothing_cubic', 'smoothing_quintic'):
            try:
                params['s'] = float(self.s_edit.text())
            except:
                params['s'] = 0.0
        return key, params

    # ---- segments & clusters ----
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

    def _process_one(self, static_path, dynamic_path, out_dir, short_frames, long_frames, interp_method, interp_params):
        try:
            static_df  = load_trc(static_path)
            dynamic_df = load_trc(dynamic_path)
            header = read_trc_header(dynamic_path)

            clusters = self._make_clusters()
            segments = self._make_segments()

            filled_df, report = fill_trc_gaps_with_anatomy(
                static_df, dynamic_df,
                short_gap_frames=short_frames,
                long_gap_frames=long_frames,
                rigid_clusters=clusters,
                anatomy_segments=segments,
                interp_method=interp_method,
                interp_params=interp_params
            )

            # 出力
            base = os.path.splitext(os.path.basename(dynamic_path))[0]
            out_trc = os.path.join(out_dir, f"{base}_filled.trc")
            save_trc_with_header(out_trc, header, filled_df)

            # レポートCSV（追記）
            rep_df = pd.DataFrame(report).T.sort_index()
            rep_csv = os.path.join(out_dir, "gapfill_report.csv")
            if os.path.exists(rep_csv):
                old = pd.read_csv(rep_csv)
                rep_df2 = rep_df.reset_index().rename(columns={'index':'MarkerBase'})
                rep_df2.insert(0, 'File', base)
                all_ = pd.concat([old, rep_df2], axis=0, ignore_index=True)
                all_.to_csv(rep_csv, index=False)
            else:
                rep_df2 = rep_df.reset_index().rename(columns={'index':'MarkerBase'})
                rep_df2.insert(0, 'File', base)
                rep_df2.to_csv(rep_csv, index=False)

            return f"[OK] {base}_filled.trc を保存しました。"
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

        # 補間法とパラメータ
        interp_method, interp_params = self._current_interp_method_and_params()

        msgs = []
        if self.dynamic_trc_folder:
            files = [f for f in os.listdir(self.dynamic_trc_folder) if f.lower().endswith('.trc')]
            if not files:
                QMessageBox.warning(self, "警告", "選択フォルダに .trc が見つかりません。")
                return
            for fn in sorted(files):
                path = os.path.join(self.dynamic_trc_folder, fn)
                msgs.append(self._process_one(self.static_trc, path, self.output_dir,
                                              short_frames, long_frames, interp_method, interp_params))
        else:
            msgs.append(self._process_one(self.static_trc, self.dynamic_trc, self.output_dir,
                                          short_frames, long_frames, interp_method, interp_params))

        self.log.setText("\n".join(msgs))
        QMessageBox.information(self, "完了", "欠損補完が完了しました。")

# =========================
# main
# =========================

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = TrcSplineGUI()
    w.setWindowTitle("TRC 欠損補完ツール（選択スプライン＋剛体＋解剖点運搬）")
    w.resize(980, 760)
    w.show()
    sys.exit(app.exec_())
