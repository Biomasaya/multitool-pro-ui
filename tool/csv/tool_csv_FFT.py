import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea
)
from PyQt5.QtCore import Qt
import pygame

# ========================
# グラフサイズ
# ========================
def parse_aspect_ratio(aspect_ratio_str, default=(8,8)):
    try:
        w, h = [float(x) for x in aspect_ratio_str.replace("：", ":").split(":")]
        if w > 0 and h > 0:
            base = 8
            return (base * w / max(w, h), base * h / max(w, h))
    except:
        pass
    return default

# ========================
# FFT解析メイン処理
# ========================
def process_fft(file_path, output_dir, fs, header_rows,
               colname_str, delcol_str, aspect_ratio_str,
               fmin, fmax, xlabel, ylabel,
               band_defs_str, num_band_str, den_bands_str,
               label_fontsize=32, tick_fontsize=20, legend_fontsize=20):
    fname = os.path.splitext(os.path.basename(file_path))[0]
    raw_dir = os.path.join(output_dir, fname, 'raw_data')
    fft_dir = os.path.join(output_dir, fname, 'fft_data')
    aspect = parse_aspect_ratio(aspect_ratio_str)
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(fft_dir, exist_ok=True)
    df = pd.read_csv(file_path, skiprows=header_rows, header=None)
    n_cols = df.shape[1]
    user_cols = [c.strip() for c in colname_str.replace("，", ",").split(",") if c.strip()]
    if not user_cols:
        col_names = ['Time'] + [str(i) for i in range(1, n_cols + 1)]
    else:
        auto_names = [str(i) for i in range(1, n_cols + 1)]
        padded_cols = (user_cols + auto_names)[:n_cols]
        col_names = ['Time'] + padded_cols
    df.columns = col_names[1:]
    del_cols = [c.strip() for c in delcol_str.replace("，", ",").split(",") if c.strip()]
    if del_cols:
        to_drop = []
        for c in del_cols:
            if c in df.columns:
                to_drop.append(c)
            else:
                try:
                    idx = int(c)
                    col_candidate = df.columns[idx-1]
                    to_drop.append(col_candidate)
                except:
                    continue
        df = df.drop(columns=to_drop)
    df.insert(0, 'Time', df.index / fs)
    df.to_csv(os.path.join(raw_dir, 'cleaned_signal_raw.csv'), index=False)

    # --- 帯域定義と含有率設定のパース ---
    band_defs = {}
    for item in band_defs_str.replace('，',',').split(','):
        name, rng = item.split(':')
        f0, f1 = [float(x) for x in rng.split('-')]
        band_defs[name.strip()] = (f0, f1)
    num_band = num_band_str.strip()
    den_bands = [b.strip() for b in den_bands_str.replace('，',',').split(',')]

    # ここでリストを初期化
    summary_list = []

    # ========== 各信号列ごとにFFT ==========
    for col in df.columns:
        if col == 'Time':
            continue
        signal = pd.to_numeric(df[col], errors='coerce').fillna(0).values
        N = len(signal)
        freq = np.fft.rfftfreq(N, d=1/fs)
        fft_vals = np.fft.rfft(signal)
        amplitude = np.abs(fft_vals) / N * 2  # 直流成分以外は2倍（片側振幅）

        # --- 周波数レンジでマスク ---
        mask = (freq >= fmin) & (freq <= fmax)
        freq_m = freq[mask]
        amp_m  = amplitude[mask]

        # --- 各バンドのパワー計算 ---
        band_powers = {}
        for name, (b0,b1) in band_defs.items():
            mask_b = (freq >= b0) & (freq < b1)
            band_powers[name] = np.sum(amplitude[mask_b]**2)

        # --- 含有率計算 ---
        denom = sum(band_powers[b] for b in den_bands if b in band_powers)
        content_rate = band_powers.get(num_band, np.nan) / denom if denom>0 else np.nan

        # summary用リストに追加
        rec = {'Channel': col}
        rec.update(band_powers)
        rec[f'{num_band}_content_rate'] = content_rate
        summary_list.append(rec)


        # ----- グラフ（振幅スペクトル） -----
        plt.figure(figsize=aspect)
        plt.plot(freq_m, amp_m)
        plt.xlabel(xlabel, fontsize=label_fontsize)
        plt.ylabel(ylabel, fontsize=label_fontsize)
        plt.xticks(fontsize=tick_fontsize)
        plt.yticks(fontsize=tick_fontsize)
        plt.tight_layout()
        plt.savefig(os.path.join(fft_dir, f'fft_{col}.png'), dpi=300)
        plt.close()
        # ----- CSV保存 -----
        fft_df = pd.DataFrame({xlabel: freq_m, ylabel: amp_m})
        fft_df.to_csv(os.path.join(fft_dir, f'fft_{col}.csv'), index=False)

    # --- 全チャネルのバンドパワー＆含有率をまとめてCSV出力 ---
    summary_df = pd.DataFrame(summary_list)
    summary_df.to_csv(os.path.join(fft_dir, 'band_power_and_content.csv'), index=False)

        # --- 元波形もグラフ保存したい場合はこちらのコメント外す ---
        # plt.figure(figsize=aspect)
        # plt.plot(df['Time'], signal)
        # plt.xlabel('Time / s', fontsize=label_fontsize)
        # plt.ylabel(f'{col}', fontsize=label_fontsize)
        # plt.xticks(fontsize=tick_fontsize)
        # plt.yticks(fontsize=tick_fontsize)
        # plt.tight_layout()
        # plt.savefig(os.path.join(raw_dir, f'plot_channel_{col}_raw.png'), dpi=300)
        # plt.close()

    # ---- 全列まとめて元波形（オプション） ----
    # plt.figure(figsize=aspect)
    # for col in df.columns:
    #     if col == 'Time':
    #         continue
    #     plt.plot(df['Time'], df[col], label=col)
    # plt.xlabel('Time / s', fontsize=label_fontsize)
    # plt.ylabel('Amplitude', fontsize=label_fontsize)
    # plt.xticks(fontsize=tick_fontsize)
    # plt.yticks(fontsize=tick_fontsize)
    # plt.tight_layout()
    # plt.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc='upper left')
    # plt.savefig(os.path.join(raw_dir, 'all_channels_signal_raw.png'), dpi=300, bbox_inches='tight')
    # plt.close()

# ========================
# メインウィジェット
# ========================
class CSVFFTGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("FFT周波数解析ツール")
        self.resize(820, 950)
        self.selected_mode = "files"
        self.build_ui()

    def build_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        inner = QWidget()
        main_layout = QVBoxLayout(inner)

        # --- ファイル選択 ---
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

        # --- 出力フォルダ ---
        output_group = QGroupBox("出力フォルダ")
        output_layout = QHBoxLayout(output_group)
        self.output_dir_edit = QLineEdit()
        output_btn = QPushButton("選択")
        output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_dir_edit)
        output_layout.addWidget(output_btn)
        main_layout.addWidget(output_group)

        # 入力監視
        self.file_path_edit.textChanged.connect(self.update_required_highlight)
        self.output_dir_edit.textChanged.connect(self.update_required_highlight)
        self.update_required_highlight()

        # --- パラメータ ---
        param_group = QGroupBox("解析パラメータ設定")
        param_layout = QVBoxLayout(param_group)
        self.fs_edit = QLineEdit("1000")
        self.header_rows_edit = QLineEdit("0")
        row0 = QHBoxLayout()
        row0.addWidget(QLabel("サンプリング周波数 [Hz]:"))
        row0.addWidget(self.fs_edit)
        row0.addWidget(QLabel("ヘッダー行数:"))
        row0.addWidget(self.header_rows_edit)
        param_layout.addLayout(row0)
        main_layout.addWidget(param_group)

        # --- 削除列 ---
        delcol_group = QGroupBox("削除する列（カンマ区切り、列名または番号）")
        delcol_layout = QHBoxLayout(delcol_group)
        self.delcol_edit = QLineEdit()
        delcol_btn = QPushButton("削除列反映")
        delcol_btn.clicked.connect(self.update_preview)
        delcol_layout.addWidget(self.delcol_edit)
        delcol_layout.addWidget(delcol_btn)
        main_layout.addWidget(delcol_group)

        # --- 列名指定 ---
        colname_group = QGroupBox("列名（カンマ区切り、省略時は自動連番）")
        colname_layout = QHBoxLayout(colname_group)
        self.colname_edit = QLineEdit()
        reflect_btn = QPushButton("列名反映")
        reflect_btn.clicked.connect(self.update_preview)
        colname_layout.addWidget(self.colname_edit)
        colname_layout.addWidget(reflect_btn)
        main_layout.addWidget(colname_group)

        # --- グラフ縦横比 ---
        aspect_group = QGroupBox("グラフ縦横比 (例: 1:1 や 4:3)")
        aspect_layout = QHBoxLayout(aspect_group)
        self.aspect_ratio_edit = QLineEdit("1:1")
        aspect_layout.addWidget(self.aspect_ratio_edit)
        main_layout.addWidget(aspect_group)

        # --- 周波数レンジ設定 ---
        freq_group = QGroupBox("プロットする周波数範囲 [Hz]")
        freq_layout = QHBoxLayout(freq_group)
        self.fmin_edit = QLineEdit("0")
        self.fmax_edit = QLineEdit("fs/2")
        freq_layout.addWidget(QLabel("最小 f_min:"))
        freq_layout.addWidget(self.fmin_edit)
        freq_layout.addWidget(QLabel("最大 f_max:"))
        freq_layout.addWidget(self.fmax_edit)
        main_layout.addWidget(freq_group)

        # --- 帯域設定 ---
        band_group = QGroupBox("帯域設定 (例：delta:0.5-4,theta:4-8,alpha:8-13,beta:13-30)")
        band_layout = QHBoxLayout(band_group)
        self.band_defs_edit = QLineEdit("delta:0.5-4,theta:4-8,alpha:8-13,beta:13-30")
        band_layout.addWidget(self.band_defs_edit)
        main_layout.addWidget(band_group)

        # --- 含有率設定 ---
        content_group = QGroupBox("含有率設定 (分子バンド名, 分母バンド名リスト)")
        content_layout = QHBoxLayout(content_group)
        content_layout.addWidget(QLabel("分子バンド名:"))
        self.num_band_edit = QLineEdit("alpha")
        content_layout.addWidget(self.num_band_edit)
        content_layout.addWidget(QLabel("分母バンド名（カンマ区切り）:"))
        self.den_bands_edit = QLineEdit("theta,alpha,beta")
        content_layout.addWidget(self.den_bands_edit)
        main_layout.addWidget(content_group)

        # --- 軸ラベル設定 ---
        label_group = QGroupBox("軸ラベル設定")
        label_layout = QHBoxLayout(label_group)
        self.xlabel_edit = QLineEdit('Frequency / Hz')
        self.ylabel_edit = QLineEdit('Magnitude')
        label_layout.addWidget(QLabel('X軸ラベル:'))
        label_layout.addWidget(self.xlabel_edit)
        label_layout.addWidget(QLabel('Y軸ラベル:'))
        label_layout.addWidget(self.ylabel_edit)
        main_layout.addWidget(label_group)

        # --- フォントサイズ設定 ---
        fontsize_group = QGroupBox("グラフのフォントサイズ")
        fontsize_layout = QHBoxLayout(fontsize_group)
        self.label_fontsize_edit = QLineEdit("32")
        self.tick_fontsize_edit = QLineEdit("20")
        self.legend_fontsize_edit = QLineEdit("20")
        fontsize_layout.addWidget(QLabel("軸ラベル:"))
        fontsize_layout.addWidget(self.label_fontsize_edit)
        fontsize_layout.addWidget(QLabel("軸目盛:"))
        fontsize_layout.addWidget(self.tick_fontsize_edit)
        fontsize_layout.addWidget(QLabel("凡例:"))
        fontsize_layout.addWidget(self.legend_fontsize_edit)
        main_layout.addWidget(fontsize_group)

        # --- プレビュー ---
        preview_group = QGroupBox("ファイル上部プレビュー（10行）")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_edit = QTextEdit()
        self.preview_edit.setReadOnly(True)
        preview_layout.addWidget(self.preview_edit)
        main_layout.addWidget(preview_group)

        # --- 実行ボタン ---
        run_btn = QPushButton("FFT解析実行")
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

        scroll.setWidget(inner)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        self.setLayout(layout)

        # パラメータ変更時にプレビュー自動更新
        self.header_rows_edit.textChanged.connect(self.update_preview)
        self.fs_edit.textChanged.connect(self.update_preview)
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
            df = pd.read_csv(file, skiprows=header_rows, header=None, nrows=10)
            n_cols = df.shape[1]
            user_cols = [c.strip() for c in self.colname_edit.text().replace("，", ",").split(",") if c.strip()]
            if user_cols:
                auto_names = [str(i) for i in range(1, n_cols + 1)]
                padded_cols = (user_cols + auto_names)[0:n_cols]
                col_names = ['Time'] + padded_cols
            else:
                col_names = ['Time'] + [str(i) for i in range(1, n_cols + 1)]
            df.columns = col_names[1:]
            del_cols = [c.strip() for c in self.delcol_edit.text().replace("，", ",").split(",") if c.strip()]
            if del_cols:
                to_drop = []
                for c in del_cols:
                    if c in df.columns:
                        to_drop.append(c)
                    else:
                        try:
                            idx = int(c)
                            col_candidate = df.columns[idx-1]
                            to_drop.append(col_candidate)
                        except:
                            continue
                df = df.drop(columns=to_drop)
            df.insert(0, 'Time', df.index / fs)
            preview_str = df.head(10).to_csv(index=False)
        except Exception as e:
            preview_str = f"読み込みエラー：{e}"
        self.preview_edit.setPlainText(preview_str)

    def run_processing(self):
        output_dir = self.output_dir_edit.text()
        mode = self.selected_mode
        try:
            fs = int(self.fs_edit.text())
            header_rows = int(self.header_rows_edit.text())
            label_fontsize = int(self.label_fontsize_edit.text())
            tick_fontsize = int(self.tick_fontsize_edit.text())
            legend_fontsize = int(self.legend_fontsize_edit.text())
        except Exception:
            QMessageBox.critical(self, "エラー", "パラメータが不正です。数値で入力してください。")
            return
        if not self.file_path_edit.text() or not output_dir:
            QMessageBox.critical(self, "エラー", "入力ファイル（またはフォルダ）と出力先フォルダを指定してください。")
            return
        # ① ラベル文字列をここで取っておく
        xlabel = self.xlabel_edit.text()
        ylabel = self.ylabel_edit.text()
        band_defs_str = self.band_defs_edit.text()
        num_band_str   = self.num_band_edit.text()
        den_bands_str  = self.den_bands_edit.text()

        try:
            if mode == "files":
                files = self.file_path_edit.text().split(";")
            else:
                folder = self.file_path_edit.text()
                files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]

            for file_path in files:
                # 周波数レンジ
                fmin = float(self.fmin_edit.text())
                fmax_text = self.fmax_edit.text().strip().lower()
                fmax = fs/2 if fmax_text == "fs/2" else float(fmax_text)

                process_fft(
                    file_path, output_dir, fs, header_rows,
                    self.colname_edit.text(), self.delcol_edit.text(), self.aspect_ratio_edit.text(),
                    fmin, fmax, xlabel, ylabel,
                    band_defs_str, num_band_str, den_bands_str,
                    label_fontsize, tick_fontsize, legend_fontsize
                )
            # ----------- ここが重要！-----------
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load("sound/level_up.mp3")
            pygame.mixer.music.play()

            QMessageBox.information(self, "完了", f"すべてのFFT処理が完了しました！\n{len(files)}ファイル")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"処理中にエラーが発生しました:\n{e}")

# ========================
# 実行
# ========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = CSVFFTGUI()
    win.show()
    sys.exit(app.exec_())
