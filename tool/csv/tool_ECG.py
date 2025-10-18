import os
import sys
import numpy as np
import pandas as pd
import scipy.signal
import matplotlib.pyplot as plt

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea, QCheckBox
)
from PyQt5.QtCore import Qt
import pygame

plt.rcParams['font.family'] = 'Hiragino Sans' # Mac推奨
# plt.rcParams['font.family'] = 'IPAexGothic' # Windowsならこっち

def parse_aspect_ratio(aspect_ratio_str, default=(8,8)):
    try:
        w, h = [float(x) for x in aspect_ratio_str.replace("：", ":").split(":")]
        if w > 0 and h > 0:
            base = 8
            return (base * w / max(w, h), base * h / max(w, h))
    except:
        pass
    return default

def highlight_if_empty(widget, text):
    if not text.strip():
        widget.setStyleSheet("background-color: #ff5555;")
    else:
        widget.setStyleSheet("")

def process_ecg(
    file_path, output_dir, fs, header_rows,
    colnames_str, delcols_str,
    time_col, signal_col,
    xlabel, ylabel, aspect_ratio_str,
    label_fs, tick_fs, legend_fs,
    threshold_value=800,
    auto_time=True, auto_colname=True
):
    fname = os.path.splitext(os.path.basename(file_path))[0]
    out_dir = os.path.join(output_dir, fname)
    os.makedirs(out_dir, exist_ok=True)
    aspect = parse_aspect_ratio(aspect_ratio_str)

    # ヘッダーの飛ばし・列名生成
    if auto_colname:
        df = pd.read_csv(file_path, skiprows=header_rows, header=None)
        ncols = df.shape[1]
        user_cols = [c.strip() for c in colnames_str.replace("，", ",").split(",") if c.strip()]
        auto_names = [f'col{i+1}' for i in range(len(user_cols), ncols)]
        cols = (user_cols + auto_names)[:ncols]
        df.columns = cols
    else:
        df = pd.read_csv(file_path, skiprows=header_rows, header=0)

    # ---- 追加1: 入力データ全体のチェック ----
    for col in df.columns:
        arr = pd.to_numeric(df[col], errors='coerce').values
        print(f"[{fname}] {col} : all NaN={np.isnan(arr).all()}  all 0={np.all(arr==0)}")

    # 削除列
    dels = [c.strip() for c in delcols_str.replace("，", ",").split(",") if c.strip()]
    to_drop = []
    for d in dels:
        if d in df.columns:
            to_drop.append(d)
        else:
            try:
                idx = int(d)
                if 1 <= idx <= df.shape[1]:
                    to_drop.append(df.columns[idx-1])
            except:
                continue
    df = df.drop(columns=to_drop)

    # 時間列の自動生成
    if auto_time:
        df.insert(0, 'Time', df.index / fs)

    # 時刻列/信号列の決定
    try:
        t = pd.to_numeric(df[time_col], errors='coerce').values
    except:
        idx = int(time_col) - 1
        t = pd.to_numeric(df.iloc[:, idx], errors='coerce').values
    try:
        sig = pd.to_numeric(df[signal_col], errors='coerce').values
    except:
        idx = int(signal_col) - 1
        sig = pd.to_numeric(df.iloc[:, idx], errors='coerce').values

    # === この下を追加（時刻列・信号列が決まった直後に） ===
    print("="*40)
    print(f"DEBUG: ファイル名 = {file_path}")
    print(f"DEBUG: df.columns = {df.columns}")
    print(f"DEBUG: time_col = {time_col}, signal_col = {signal_col}")
    print(f"DEBUG: t[:10] = {t[:10]}")
    print(f"DEBUG: sig[:10] = {sig[:10]}")
    print(f"DEBUG: np.isnan(sig).sum() = {np.isnan(sig).sum()}, np.sum(sig==0) = {np.sum(sig==0)}")
    print("="*40)


    # ---- 追加2: 解析対象列のNaN/ゼロチェック ----
    print(f"[{fname}] sig: size={sig.size}  NaN={np.isnan(sig).sum()}  zero={np.sum(sig==0)}  max={np.nanmax(sig)}  min={np.nanmin(sig)}")
    print("t[:10] =", t[:10])
    print("sig[:10] =", sig[:10])
    print("t.shape, sig.shape =", t.shape, sig.shape)
    print("df.columns =", df.columns)
    print("df.head() =\n", df.head())

    # ==== 元データの保存 ====
    df_raw = pd.DataFrame({
        f"{xlabel}": t,
        f"{ylabel}": sig
    })
    df_raw.to_csv(os.path.join(out_dir, "raw_signal.csv"), index=False)

    # ==== 元データのグラフ ====
    plt.figure(figsize=aspect)
    plt.plot(t, sig)
    plt.xlabel(xlabel, fontsize=label_fs)
    plt.ylabel(ylabel, fontsize=label_fs)
    plt.xticks(fontsize=tick_fs)
    plt.yticks(fontsize=tick_fs)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, "raw_signal.png"), dpi=300)
    plt.close()

    # R波検出
    thr = threshold_value
    peaks, _ = scipy.signal.find_peaks(sig, height=thr, distance=int(fs*0.25))
    r_times = t[peaks]
    rri = np.diff(r_times)
    rri_t = r_times[1:]

    # ---- 追加3: Rピーク・RRIの内容確認 ----
    print(f"[{fname}] 検出Rピーク数: {len(peaks)}  r_times[:5]={r_times[:5]}")
    print(f"[{fname}] RRI: all NaN={np.isnan(rri).all()}  all 0={np.all(rri==0)}  size={rri.size}")

    # RRI・HRV指標
    def time_domain_metrics(rri):
        rri_ms = rri*1000
        HR = 60/np.mean(rri) if len(rri) > 0 else np.nan
        meanNN = np.mean(rri_ms) if len(rri) > 0 else np.nan
        SDNN = np.std(rri_ms, ddof=1) if len(rri) > 1 else np.nan
        RMSSD = np.sqrt(np.mean(np.diff(rri_ms)**2)) if len(rri_ms)>1 else np.nan
        NN50 = np.sum(np.abs(np.diff(rri_ms)) > 50) if len(rri_ms)>1 else np.nan
        pNN50 = 100*NN50/len(rri_ms) if len(rri_ms)>1 else np.nan
        return dict(HR=HR, meanNN=meanNN, SDNN=SDNN, RMSSD=RMSSD, NN50=NN50, pNN50=pNN50)
    td = time_domain_metrics(rri)

    # PSD（補間長さ不一致の修正＋ms単位に統一）
    freqs, psd = np.array([]), np.array([])
    LF = HF = TP = LF_HF = nLF = nHF = np.nan

    if rri.size >= 3:
        fs_interp = 4.0  # 4 Hz に等間隔再サンプル
        # 0秒からの拍境界時刻（N+1 長）
        t_rr = np.r_[0.0, np.cumsum(rri)]
        # RRI（秒）の平均を引いて中心化（N 長）
        rri_centered = rri - np.mean(rri)
        # 先頭(0秒)用に値を複製して N+1 長へ
        rri_for_interp = np.r_[rri_centered[0], rri_centered]
        # データ範囲内で等間隔時系列を生成
        t_new = np.arange(t_rr[0], t_rr[-1], 1.0/fs_interp)

        if t_new.size >= 16:  # あまりに短い場合はPSDをスキップ
            # 秒→ms に変換してPSDの単位を ms^2/Hz に揃える
            rri_i_ms = 1000.0 * np.interp(t_new, t_rr, rri_for_interp)
            nperseg = min(256, len(rri_i_ms))
            freqs, psd = scipy.signal.welch(rri_i_ms, fs=fs_interp, nperseg=nperseg)

            # 周波数帯域
            lf_band = (freqs >= 0.04) & (freqs < 0.15)
            hf_band = (freqs >= 0.15) & (freqs < 0.40)
            band_all = (freqs >= 0.04) & (freqs < 0.40)

            # 面積（ms^2）
            LF = np.trapz(psd[lf_band], freqs[lf_band]) if lf_band.any() else np.nan
            HF = np.trapz(psd[hf_band], freqs[hf_band]) if hf_band.any() else np.nan
            TP = np.trapz(psd[band_all], freqs[band_all]) if band_all.any() else np.nan

            LF_HF = (LF / HF) if (isinstance(HF, (float, np.floating)) and HF > 0) else np.nan
            nLF   = (LF / TP) if (isinstance(TP, (float, np.floating)) and TP > 0) else np.nan
            nHF   = (HF / TP) if (isinstance(TP, (float, np.floating)) and TP > 0) else np.nan

            print(f"[{fname}] PSD computed: LF={LF}, HF={HF}, TP={TP}, LF/HF={LF_HF}, nLF={nLF}, nHF={nHF}")

    # 保存用キー（単位付きの列名に変更）
    td['LF / ms²'] = LF
    td['HF / ms²'] = HF
    td['LF/HF']    = LF_HF
    td['nLF / ']   = nLF
    td['nHF / ']   = nHF

    # --- PSD図（ms^2/Hz 表示） ---
    if freqs.size > 0:
        lf_band = (freqs >= 0.04) & (freqs < 0.15)
        hf_band = (freqs >= 0.15) & (freqs < 0.40)
        plt.figure(figsize=aspect)
        plt.plot(freqs, psd, 'k-', label='PSD')
        plt.fill_between(freqs, psd, 0, where=lf_band, alpha=0.5, label='LF(0.04-0.15Hz)')
        plt.fill_between(freqs, psd, 0, where=hf_band, alpha=0.5, label='HF(0.15-0.40Hz)')
        plt.xlim(0, 0.5)
        plt.xlabel('Frequency / Hz', fontsize=label_fs)
        plt.ylabel('Power / (ms²/Hz)', fontsize=label_fs)
        plt.xticks(fontsize=tick_fs)
        plt.yticks(fontsize=tick_fs)
        plt.legend(frameon=False, fontsize=legend_fs)
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, 'rri_psd.png'), dpi=300)
        plt.close()

    # === 1. ECGとR波表示 ===
    plt.figure(figsize=aspect)
    plt.plot(t, sig, label='ECG')
    plt.plot(r_times, sig[peaks], 'ko', label='R波')
    plt.xlabel(xlabel, fontsize=label_fs)
    plt.ylabel(ylabel, fontsize=label_fs)
    plt.xticks(fontsize=tick_fs)
    plt.yticks(fontsize=tick_fs)
    plt.legend(frameon=False, fontsize=legend_fs)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, 'ecg_rpeaks.png'), dpi=300)
    plt.close()

    # === 2. RRIデータ（横軸：拍数） ===
    hakusu = np.arange(1, len(rri) + 1, 1)
    plt.figure(figsize=aspect)
    plt.plot(hakusu, rri, 'bo', label='RRI')
    plt.xlabel('RRIの拍数 / 拍', fontsize=label_fs)
    plt.ylabel('RRI / s', fontsize=label_fs)
    plt.xticks(fontsize=tick_fs)
    plt.yticks(fontsize=tick_fs)
    plt.legend(frameon=False, fontsize=legend_fs)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, 'rri_beat.png'), dpi=300)
    plt.close()

    # === 3. RRIデータ（横軸：時刻） ===
    timeRRI = np.insert(np.cumsum(rri), 0, 0)[1:]  # 1拍目はrri[0]の位置
    plt.figure(figsize=aspect)
    plt.plot(timeRRI, rri, 'bo', label='RRI')
    plt.xlabel('Time / s', fontsize=label_fs)
    plt.ylabel('RRI / s', fontsize=label_fs)
    plt.xticks(fontsize=tick_fs)
    plt.yticks(fontsize=tick_fs)
    plt.legend(frameon=False, fontsize=legend_fs)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, 'rri_time.png'), dpi=300)
    plt.close()

    # === 4. RRI等間隔時系列化（スプライン補間＋1Hz再サンプル） ===
    from scipy.interpolate import interp1d
    if len(timeRRI) > 3:
        f = interp1d(timeRRI, rri, kind='cubic')
        x_re = np.arange(timeRRI[0], timeRRI[-1], 1)  # 1Hz間隔
        f_re = f(x_re)
        plt.figure(figsize=aspect)
        plt.plot(timeRRI, rri, 'bo', label='RRI')
        plt.plot(x_re, f_re, 'yo', label='RRI(resample)')
        plt.xlabel('Time / s', fontsize=label_fs)
        plt.ylabel('RRI / s', fontsize=label_fs)
        plt.xticks(fontsize=tick_fs)
        plt.yticks(fontsize=tick_fs)
        plt.legend(frameon=False, fontsize=legend_fs)
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, 'rri_equal.png'), dpi=300)
        plt.close()
        # ここでのみ保存
        pd.DataFrame({'Time / s': x_re, 'RRI / s': f_re}).to_csv(os.path.join(out_dir, 'rri_equal.csv'), index=False)

    # === 3. RRIデータ（横軸：時刻） ===
    timeRRI = np.insert(np.cumsum(rri), 0, 0)[1:]  # 1拍目はrri[0]の位置
    plt.figure(figsize=aspect)
    plt.plot(timeRRI, rri, 'bo', label='RRI')
    if len(timeRRI) > 3:
        from scipy.interpolate import interp1d
        f = interp1d(timeRRI, rri, kind='cubic')
        x_dense = np.linspace(timeRRI[0], timeRRI[-1], 1000)
        plt.plot(x_dense, f(x_dense), color='deepskyblue', linestyle='-', label='RRI(cubic-spline)')
    plt.xlabel('Time / s', fontsize=label_fs)
    plt.ylabel('RRI / s', fontsize=label_fs)
    plt.xticks(fontsize=tick_fs)
    plt.yticks(fontsize=tick_fs)
    plt.legend(frameon=False, fontsize=legend_fs)
    plt.tight_layout()
    plt.savefig(os.path.join(out_dir, 'rri_time_2.png'), dpi=300)
    plt.close()

    # === 4. RRI等間隔時系列化（スプライン補間＋1Hz再サンプル） ===
    if len(timeRRI) > 3:
        from scipy.interpolate import interp1d
        f = interp1d(timeRRI, rri, kind='cubic')
        x_re = np.arange(timeRRI[0], timeRRI[-1], 1)
        f_re = f(x_re)
        plt.figure(figsize=aspect)
        plt.plot(timeRRI, rri, 'bo', label='RRI')
        plt.plot(x_re, f_re, 'yo', label='RRI(resample)')
        plt.plot(x_re, f_re, color='deepskyblue', linestyle='-', label='RRI(cubic-spline)')
        plt.xlabel('Time / s', fontsize=label_fs)
        plt.ylabel('RRI / s', fontsize=label_fs)
        plt.xticks(fontsize=tick_fs)
        plt.yticks(fontsize=tick_fs)
        plt.legend(frameon=False, fontsize=legend_fs)
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, 'rri_equal_2.png'), dpi=300)
        plt.close()
        # ここでのみ保存
        pd.DataFrame({'Time / s': x_re, 'RRI / s': f_re}).to_csv(os.path.join(out_dir, 'rri_equal_2.csv'), index=False)

    pd.DataFrame({'R_peak_time / s': r_times}).to_csv(os.path.join(out_dir, 'r_peaks.csv'), index=False)
    pd.DataFrame({'RRI_time / s': rri_t, 'RRI / s': rri}).to_csv(os.path.join(out_dir, 'rri.csv'), index=False)
    # 列順を明示（LF/HF系が必ず出るように）
    cols_order = ['HR', 'meanNN', 'SDNN', 'RMSSD', 'NN50', 'pNN50',
                  'LF / ms²', 'HF / ms²', 'LF/HF', 'nLF / ', 'nHF / ']
    pd.DataFrame([td])[cols_order].to_csv(os.path.join(out_dir, 'hrv_metrics.csv'), index=False)
    return td

class ECGGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ECG R波・RRI解析ツール")
        self.resize(820, 950)
        self.selected_mode = "files"
        self.build_ui()

    def build_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        inner = QWidget()
        main_layout = QVBoxLayout(inner)

        file_group = QGroupBox("ファイル選択")
        file_layout = QVBoxLayout(file_group)
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        file_btn = QPushButton("ファイルを選択（複数可）")
        file_btn.clicked.connect(self.select_files)
        folder_btn = QPushButton("フォルダを選択（CSV一括処理）")
        folder_btn.clicked.connect(self.select_folder)
        clear_file_btn = QPushButton("選択解除")
        clear_file_btn.clicked.connect(self.clear_input)
        file_layout.addWidget(file_btn)
        file_layout.addWidget(folder_btn)
        file_layout.addWidget(clear_file_btn)
        file_layout.addWidget(QLabel("選択されたファイルパス（または先頭ファイル）:"))
        file_layout.addWidget(self.file_path_edit)
        main_layout.addWidget(file_group)

        output_group = QGroupBox("出力フォルダ")
        output_layout = QHBoxLayout(output_group)
        self.output_dir_edit = QLineEdit()
        output_btn = QPushButton("選択")
        output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_dir_edit)
        output_layout.addWidget(output_btn)
        main_layout.addWidget(output_group)

        self.file_path_edit.textChanged.connect(self.update_required_highlight)
        self.output_dir_edit.textChanged.connect(self.update_required_highlight)
        self.update_required_highlight()

        param_group = QGroupBox("解析パラメータ設定")
        param_layout = QVBoxLayout(param_group)
        self.fs_edit = QLineEdit("500")
        self.header_rows_edit = QLineEdit("4")
        row0 = QHBoxLayout()
        row0.addWidget(QLabel("サンプリング周波数 [Hz]:"))
        row0.addWidget(self.fs_edit)
        row0.addWidget(QLabel("ヘッダー行数:"))
        row0.addWidget(self.header_rows_edit)
        # ECGGUI.build_ui 内 param_group付近に追記
        self.threshold_edit = QLineEdit("800")  # デフォルト800μV
        row_thr = QHBoxLayout()
        row_thr.addWidget(QLabel("Rピーク検出しきい値 [μV]:"))  # パーセンタイル→μV
        row_thr.addWidget(self.threshold_edit)
        param_layout.addLayout(row_thr)
        param_layout.addLayout(row0)
        main_layout.addWidget(param_group)

        # --------- 追加: 自動生成のチェックボックス ---------
        self.auto_time_cb = QCheckBox("時間列を自動生成")
        self.auto_time_cb.setChecked(True)
        param_layout.addWidget(self.auto_time_cb)
        self.auto_time_cb.stateChanged.connect(self.update_preview)

        self.auto_colname_cb = QCheckBox("列名を自動生成")
        self.auto_colname_cb.setChecked(True)
        param_layout.addWidget(self.auto_colname_cb)
        self.auto_colname_cb.stateChanged.connect(self.update_preview)

        delcol_group = QGroupBox("削除する列（カンマ区切り、列名または番号）")
        delcol_layout = QHBoxLayout(delcol_group)
        self.delcol_edit = QLineEdit()
        delcol_btn = QPushButton("削除列反映")
        delcol_btn.clicked.connect(self.update_preview)
        delcol_layout.addWidget(self.delcol_edit)
        delcol_layout.addWidget(delcol_btn)
        main_layout.addWidget(delcol_group)

        colname_group = QGroupBox("列名（カンマ区切り、省略時は自動連番）")
        colname_layout = QHBoxLayout(colname_group)
        self.colname_edit = QLineEdit()
        reflect_btn = QPushButton("列名反映")
        reflect_btn.clicked.connect(self.update_preview)
        colname_layout.addWidget(self.colname_edit)
        colname_layout.addWidget(reflect_btn)
        main_layout.addWidget(colname_group)

        signal_group = QGroupBox("解析対象列指定")
        signal_layout = QHBoxLayout(signal_group)
        self.timecol_edit = QLineEdit("1")
        self.sigcol_edit = QLineEdit("4")
        signal_layout.addWidget(QLabel("時刻列:"))
        signal_layout.addWidget(self.timecol_edit)
        signal_layout.addWidget(QLabel("信号列:"))
        signal_layout.addWidget(self.sigcol_edit)
        main_layout.addWidget(signal_group)

        aspect_group = QGroupBox("グラフ縦横比 (例: 1:1 や 4:3)")
        aspect_layout = QHBoxLayout(aspect_group)
        self.aspect_ratio_edit = QLineEdit("1:1")
        aspect_layout.addWidget(self.aspect_ratio_edit)
        main_layout.addWidget(aspect_group)

        label_group = QGroupBox("軸ラベル設定")
        label_layout = QHBoxLayout(label_group)
        self.xlabel_edit = QLineEdit('Time / s')
        self.ylabel_edit = QLineEdit('ECG / μV')
        label_layout.addWidget(QLabel('X軸ラベル:'))
        label_layout.addWidget(self.xlabel_edit)
        label_layout.addWidget(QLabel('Y軸ラベル:'))
        label_layout.addWidget(self.ylabel_edit)
        main_layout.addWidget(label_group)

        fontsize_group = QGroupBox("グラフのフォントサイズ")
        fontsize_layout = QHBoxLayout(fontsize_group)
        self.label_fontsize_edit = QLineEdit("16")
        self.tick_fontsize_edit = QLineEdit("12")
        self.legend_fontsize_edit = QLineEdit("12")
        fontsize_layout.addWidget(QLabel("軸ラベル:"))
        fontsize_layout.addWidget(self.label_fontsize_edit)
        fontsize_layout.addWidget(QLabel("軸目盛:"))
        fontsize_layout.addWidget(self.tick_fontsize_edit)
        fontsize_layout.addWidget(QLabel("凡例:"))
        fontsize_layout.addWidget(self.legend_fontsize_edit)
        main_layout.addWidget(fontsize_group)

        preview_group = QGroupBox("ファイル上部プレビュー（10行）")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_edit = QTextEdit()
        self.preview_edit.setReadOnly(True)
        preview_layout.addWidget(self.preview_edit)
        main_layout.addWidget(preview_group)

        run_btn = QPushButton("ECG解析実行")
        run_btn.setStyleSheet("""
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
        run_btn.clicked.connect(self.run_processing)
        main_layout.addWidget(run_btn)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        main_layout.addWidget(self.log)

        scroll.setWidget(inner)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        self.setLayout(layout)

        self.header_rows_edit.textChanged.connect(self.update_preview)
        self.fs_edit.textChanged.connect(self.update_preview)
        self.colname_edit.textChanged.connect(self.update_preview)
        self.delcol_edit.textChanged.connect(self.update_preview)
        self.update_preview()

    def update_required_highlight(self):
        file_ok = bool(self.file_path_edit.text().strip())
        if not file_ok:
            self.file_path_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_path_edit.setStyleSheet("")
        output_ok = bool(self.output_dir_edit.text().strip())
        if not output_ok:
            self.output_dir_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_dir_edit.setStyleSheet("")

    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "時系列データCSVを複数選択", "", "CSV Files (*.csv);;All Files (*)")
        if files:
            self.file_path_edit.setText(";".join(files))
            self.selected_mode = "files"
            self.update_preview()
        self.update_required_highlight()

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "処理するフォルダを選択")
        if folder:
            csvs = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
            if csvs:
                self.file_path_edit.setText(folder)
                self.selected_mode = "folder"
                self.update_preview()
            else:
                QMessageBox.warning(self, "警告", "このフォルダにCSVがありません。")
                self.file_path_edit.setText("")
                self.update_preview()
        self.update_required_highlight()

    def select_output_dir(self):
        dir_path = QFileDialog.getExistingDirectory(self, "出力フォルダを選択")
        if dir_path:
            self.output_dir_edit.setText(dir_path)
        self.update_required_highlight()

    def clear_input(self):
        reply = QMessageBox.question(self, "確認", "選択内容を解除してよろしいですか？",
                                     QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.Yes:
            self.file_path_edit.setText("")
            self.selected_mode = "files"
            self.update_preview()
            self.update_required_highlight()

    def update_preview(self):
        file_path = self.file_path_edit.text()
        if not file_path or (self.selected_mode == "files" and not os.path.isfile(file_path.split(";")[0])):
            self.preview_edit.setPlainText("ファイル未選択")
            return
        try:
            if self.selected_mode == "files":
                file = file_path.split(";")[0]
            else:
                folder = file_path
                files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
                file = files[0] if files else ""
            if not file or not os.path.isfile(file):
                self.preview_edit.setPlainText("ファイル未選択")
                return
            header_rows = int(self.header_rows_edit.text())
            fs = float(self.fs_edit.text())
            # 自動or手動で列名
            if self.auto_colname_cb.isChecked():
                df = pd.read_csv(file, skiprows=header_rows, header=None, nrows=10)
                ncols = df.shape[1]
                user_cols = [c.strip() for c in self.colname_edit.text().replace("，", ",").split(",") if c.strip()]
                auto_names = [f'col{i+1}' for i in range(len(user_cols), ncols)]
                cols = (user_cols + auto_names)[:ncols]
                df.columns = cols
            else:
                df = pd.read_csv(file, skiprows=header_rows, header=0, nrows=10)
            # 削除列
            dels = [c.strip() for c in self.delcol_edit.text().replace("，", ",").split(",") if c.strip()]
            to_drop = []
            for d in dels:
                if d in df.columns:
                    to_drop.append(d)
                else:
                    try:
                        idx = int(d)
                        if 1 <= idx <= df.shape[1]:
                            to_drop.append(df.columns[idx-1])
                    except:
                        continue
            df = df.drop(columns=to_drop)
            # 時間列自動生成
            if self.auto_time_cb.isChecked():
                df.insert(0, 'Time', df.index / fs)
            preview_str = df.head(10).to_csv(index=False)
        except Exception as e:
            preview_str = f"読み込みエラー：{e}"
        self.preview_edit.setPlainText(preview_str)

    def run_processing(self):
        output_dir = self.output_dir_edit.text()
        mode = self.selected_mode
        try:
            fs = float(self.fs_edit.text())
            header_rows = int(self.header_rows_edit.text())
            label_fs = int(self.label_fontsize_edit.text())
            tick_fs = int(self.tick_fontsize_edit.text())
            legend_fs = int(self.legend_fontsize_edit.text())
            threshold_value = float(self.threshold_edit.text())
        except Exception:
            QMessageBox.critical(self, "エラー", "パラメータが不正です。数値で入力してください。")
            return
        if not self.file_path_edit.text() or not output_dir:
            QMessageBox.critical(self, "エラー", "入力ファイル（またはフォルダ）と出力先フォルダを指定してください。")
            return

        time_col = self.timecol_edit.text().strip()
        signal_col = self.sigcol_edit.text().strip()
        xlabel = self.xlabel_edit.text()
        ylabel = self.ylabel_edit.text()
        aspect = self.aspect_ratio_edit.text()
        files = []
        td_list = []
        if mode == "files":
            files = self.file_path_edit.text().split(";")
        else:
            folder = self.file_path_edit.text()
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]

        for file_path in files:
            try:
                td = process_ecg(
                    file_path, output_dir, fs, header_rows,
                    self.colname_edit.text(), self.delcol_edit.text(),
                    time_col, signal_col,
                    xlabel, ylabel, aspect,
                    label_fs, tick_fs, legend_fs,
                    threshold_value=threshold_value, 
                    auto_time=self.auto_time_cb.isChecked(),
                    auto_colname=self.auto_colname_cb.isChecked()
                )
                td['filename'] = os.path.basename(file_path)  # どのファイルの指標か
                # 各ファイル用フォルダに summary_hrv_metrics.csv を1行で保存
                fname = os.path.splitext(os.path.basename(file_path))[0]
                per_dir = os.path.join(output_dir, fname)
                os.makedirs(per_dir, exist_ok=True)
                pd.DataFrame([td]).to_csv(
                    os.path.join(per_dir, "summary_hrv_metrics.csv"),
                    index=False
                )
                td_list.append(td)  # ←リストに追加
                self.log.append(f"完了: {os.path.basename(file_path)}")
            except Exception as e:
                self.log.append(f"エラー: {os.path.basename(file_path)}: {e}")

        # --- 末尾: サマリCSVの保存先をフォルダに ---
        if td_list:
            summary_dir = os.path.join(output_dir, "_summary")  # ここでまとめ用フォルダを作る
            os.makedirs(summary_dir, exist_ok=True)
            summary_path = os.path.join(summary_dir, "summary_hrv_metrics.csv")
            pd.DataFrame(td_list).to_csv(summary_path, index=False)
            self.log.append(f"サマリを書き出しました: {summary_path}")
    
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load("sound/level_up.mp3")
        pygame.mixer.music.play()
        QMessageBox.information(self, "完了", "ECG解析が終了しました。")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ECGGUI()
    win.show()
    sys.exit(app.exec_())
