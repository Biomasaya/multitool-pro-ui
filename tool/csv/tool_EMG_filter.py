import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import butter, filtfilt

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea, QCheckBox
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
            base = 8  # 横基準の長さ
            return (base * w / max(w, h), base * h / max(w, h))
    except:
        pass
    return default

# ========================
# EMG解析処理
# ========================
def process_emg(
    file_path, output_dir, fs, lowcut, highcut, window_size, header_rows,
    colname_str, delcol_str, aspect_ratio_str,
    label_fontsize=32, tick_fontsize=20, legend_fontsize=20,
    auto_time=True, auto_colname=True
):

    import os, numpy as np, pandas as pd
    from scipy.signal import butter, filtfilt
    import matplotlib.pyplot as plt

    # サブフォルダ準備
    fname = os.path.splitext(os.path.basename(file_path))[0]
    raw_dir = os.path.join(output_dir, fname, 'raw_data')
    filtered_dir = os.path.join(output_dir, fname, 'filtered_data')
    rms_dir = os.path.join(output_dir, fname, 'rms_data')
    mvc_dir = os.path.join(output_dir, fname, 'mvc_data')
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(filtered_dir, exist_ok=True)
    os.makedirs(rms_dir, exist_ok=True)
    os.makedirs(mvc_dir, exist_ok=True)

    # 縦横比
    aspect = parse_aspect_ratio(aspect_ratio_str)

    # ─── CSV の読み込み ───
    if auto_colname:
        # ヘッダー行を飛ばして読込
        df = pd.read_csv(file_path, skiprows=header_rows, header=None)
    else:
        # 元CSVのヘッダーをそのまま使う
        df = pd.read_csv(file_path, header=0)

    # ─── 列名の付与 ───
    if auto_colname:
        n_cols    = df.shape[1]
        user_cols = [c.strip() for c in colname_str.replace("，", ",").split(",") if c.strip()]
        if not user_cols:
            col_names = ['Time'] + [str(i) for i in range(1, n_cols+1)]
        else:
            auto_names   = [str(i) for i in range(1, n_cols+1)]
            padded_cols  = (user_cols + auto_names)[:n_cols]
            col_names    = ['Time'] + padded_cols
        df.columns = col_names[1:]
    # else: df.columns はそのまま

    # ─── 不要列の削除 ───
    del_cols = [c.strip() for c in delcol_str.replace("，", ",").split(",") if c.strip()]
    if del_cols:
        to_drop = []
        for c in del_cols:
            if c in df.columns:
                to_drop.append(c)
            else:
                try:
                    idx = int(c)
                    to_drop.append(df.columns[idx-1])
                except:
                    pass
        df = df.drop(columns=to_drop)

    # ─── 時間列の挿入 ───
    if auto_time:
        df.insert(0, 'Time', df.index / fs)
    # 生データを保存
    df.to_csv(os.path.join(raw_dir, 'cleaned_emg_raw.csv'), index=False)

    def bandpass_filter(signal, lowcut, highcut, fs, order=4):
        nyq = 0.5 * fs
        low = lowcut / nyq
        high = highcut / nyq
        b, a = butter(order, [low, high], btype='band')
        return filtfilt(b, a, signal)

    df_filtered = df.copy()
    for col in df.columns:
        if col == 'Time':
            continue
        data = pd.to_numeric(df[col], errors='coerce').fillna(method='ffill').fillna(0)
        if len(data) < 12:
            df_filtered[col] = np.nan
            continue
        try:
            df_filtered[col] = bandpass_filter(data.values, lowcut, highcut, fs)
        except Exception as e:
            print(f'Error filtering column {col}: {e}')
            df_filtered[col] = np.nan
    df_filtered.to_csv(os.path.join(filtered_dir, 'cleaned_emg_bandpass.csv'), index=False)

    for col in df.columns:
        if col == 'Time':
            continue
        plt.figure(figsize=aspect)
        plt.plot(df['Time'], df[col])
        plt.xlabel('Time / s', fontsize=label_fontsize)
        plt.ylabel(f'{col} / mV', fontsize=label_fontsize)
        plt.xticks(fontsize=tick_fontsize)
        plt.yticks(fontsize=tick_fontsize)
        plt.xlim(df['Time'].iloc[0], df['Time'].iloc[-1])
        plt.grid(False)
        plt.tight_layout()
        plt.savefig(os.path.join(raw_dir, f'plot_channel_{col}_raw.png'), dpi=300)
        plt.close()
    plt.figure(figsize=aspect)
    for col in df.columns:
        if col == 'Time':
            continue
        plt.plot(df['Time'], df[col], label=f'{col} / mV')
    plt.xlabel('Time / s', fontsize=label_fontsize)
    plt.ylabel('EMG / mV', fontsize=label_fontsize)
    plt.xticks(fontsize=tick_fontsize)
    plt.yticks(fontsize=tick_fontsize)
    plt.xlim(df['Time'].iloc[0], df['Time'].iloc[-1])
    plt.grid(False)
    plt.tight_layout()
    plt.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc='upper left')
    plt.savefig(os.path.join(raw_dir, 'all_channels_emg_raw.png'), dpi=300, bbox_inches='tight')
    plt.close()

    for col in df_filtered.columns:
        if col == 'Time':
            continue
        plt.figure(figsize=aspect)
        plt.plot(df_filtered['Time'], df_filtered[col])
        plt.xlabel('Time / s', fontsize=label_fontsize)
        plt.ylabel(f'{col} / mV', fontsize=label_fontsize)
        plt.xticks(fontsize=tick_fontsize)
        plt.yticks(fontsize=tick_fontsize)
        plt.xlim(df_filtered['Time'].iloc[0], df_filtered['Time'].iloc[-1])
        plt.grid(False)
        plt.tight_layout()
        plt.savefig(os.path.join(filtered_dir, f'plot_channel_{col}_bandpass.png'), dpi=300)
        plt.close()
    plt.figure(figsize=aspect)
    for col in df_filtered.columns:
        if col == 'Time':
            continue
        plt.plot(df_filtered['Time'], df_filtered[col], label=f'{col} / mV')
    plt.xlabel('Time / s', fontsize=label_fontsize)
    plt.ylabel('EMG / mV', fontsize=label_fontsize)
    plt.xticks(fontsize=tick_fontsize)
    plt.yticks(fontsize=tick_fontsize)
    plt.xlim(df_filtered['Time'].iloc[0], df_filtered['Time'].iloc[-1])
    plt.grid(False)
    plt.tight_layout()
    plt.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc='upper left')
    plt.savefig(os.path.join(filtered_dir, 'all_channels_emg_bandpass.png'), dpi=300, bbox_inches='tight')
    plt.close()

    def rms(signal, window_size):
        return np.sqrt(np.convolve(signal ** 2, np.ones(window_size) / window_size, mode='same'))

    df_rms = pd.DataFrame()
    df_rms['Time'] = df_filtered['Time']
    for col in df_filtered.columns:
        if col == 'Time':
            continue
        data = pd.to_numeric(df_filtered[col], errors='coerce').fillna(0)
        df_rms[col] = rms(data.values, window_size)
    df_rms.to_csv(os.path.join(rms_dir, 'cleaned_emg_rms.csv'), index=False)

    for col in df_rms.columns:
        if col == 'Time':
            continue
        plt.figure(figsize=aspect)
        plt.plot(df_rms['Time'], df_rms[col])
        plt.xlabel('Time / s', fontsize=label_fontsize)
        plt.ylabel(f'{col} / mV', fontsize=label_fontsize)
        plt.xticks(fontsize=tick_fontsize)
        plt.yticks(fontsize=tick_fontsize)
        plt.xlim(df_rms['Time'].iloc[0], df_rms['Time'].iloc[-1])
        plt.grid(False)
        plt.tight_layout()
        plt.savefig(os.path.join(rms_dir, f'plot_channel_{col}_rms.png'), dpi=300)
        plt.close()
    plt.figure(figsize=aspect)
    for col in df_rms.columns:
        if col == 'Time':
            continue
        plt.plot(df_rms['Time'], df_rms[col], label=f'{col} / mV')
    plt.xlabel('Time / s', fontsize=label_fontsize)
    plt.ylabel('EMG / mV', fontsize=label_fontsize)
    plt.xticks(fontsize=tick_fontsize)
    plt.yticks(fontsize=tick_fontsize)
    plt.xlim(df_rms['Time'].iloc[0], df_rms['Time'].iloc[-1])
    plt.grid(False)
    plt.tight_layout()
    plt.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc='upper left')
    plt.savefig(os.path.join(rms_dir, 'all_channels_emg_rms.png'), dpi=300, bbox_inches='tight')
    plt.close()
    df_rms = pd.read_csv(os.path.join(rms_dir, 'cleaned_emg_rms.csv'))
    window_length = 2
    step_size = int(window_length * fs)
    mvc_dict = {}
    for col in df_rms.columns:
        if col == 'Time':
            continue
        values = df_rms[col].values
        means = [
            np.mean(values[i:i+step_size])
            for i in range(0, len(values), step_size)
            if len(values[i:i+step_size]) > 0
        ]
        mvc = np.max(means)
        mvc_dict[col] = mvc
    mvc_df = pd.DataFrame(list(mvc_dict.items()), columns=['Channel', 'MVC / mV'])
    mvc_df = mvc_df.sort_values("Channel")
    mvc_df.to_csv(os.path.join(mvc_dir, 'mvc.csv'), index=False)

# ========================
# メインウィジェット
# ========================
class EMGFilterGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EMG自動解析ツール")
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
        # 初期チェック
        self.update_required_highlight()

        # --- パラメータ ---
        param_group = QGroupBox("解析パラメータ設定")
        param_layout = QVBoxLayout(param_group)
        self.fs_edit = QLineEdit("1000")
        self.lowcut_edit = QLineEdit("20")
        self.highcut_edit = QLineEdit("450")
        self.window_size_edit = QLineEdit("100")
        self.header_rows_edit = QLineEdit("18")
        # サンプリング周波数
        row0 = QHBoxLayout()
        row0.addWidget(QLabel("サンプリング周波数 [Hz]:"))
        row0.addWidget(self.fs_edit)
        row0.addWidget(QLabel("バンドパスLowCut [Hz]:"))
        row0.addWidget(self.lowcut_edit)
        param_layout.addLayout(row0)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("バンドパスHighCut [Hz]:"))
        row1.addWidget(self.highcut_edit)
        row1.addWidget(QLabel("RMSウィンドウサイズ [サンプル]:"))
        row1.addWidget(self.window_size_edit)
        param_layout.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("ヘッダー行数:"))
        row2.addWidget(self.header_rows_edit)
        param_layout.addLayout(row2)
        main_layout.addWidget(param_group)

        # --- 自動生成のオンオフ ---
        self.auto_time_cb = QCheckBox("時間列を自動生成")
        self.auto_time_cb.setChecked(True)
        param_layout.addWidget(self.auto_time_cb)
        self.auto_time_cb.stateChanged.connect(self.update_preview)

        self.auto_colname_cb = QCheckBox("列名を自動生成")
        self.auto_colname_cb.setChecked(True)
        param_layout.addWidget(self.auto_colname_cb)
        self.auto_colname_cb.stateChanged.connect(self.update_preview)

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
        self.aspect_ratio_edit = QLineEdit("1:1")  # デフォルト正方形
        aspect_layout.addWidget(self.aspect_ratio_edit)
        main_layout.addWidget(aspect_group)

        # --- フォントサイズ設定 ---
        fontsize_group = QGroupBox("グラフのフォントサイズ")
        fontsize_layout = QHBoxLayout(fontsize_group)
        self.label_fontsize_edit = QLineEdit("32")   # 軸ラベル デフォルト
        self.tick_fontsize_edit = QLineEdit("20")    # 軸メモリ デフォルト
        self.legend_fontsize_edit = QLineEdit("20")  # 凡例 デフォルト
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
        run_btn = QPushButton("EMG処理実行")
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
        # 初回プレビュー
        self.update_preview()

    def update_required_highlight(self):
        # ファイル選択チェック
        file_ok = bool(self.file_path_edit.text().strip())
        if not file_ok:
            self.file_path_edit.setStyleSheet("background-color: #ff5555;")  # 赤っぽく
        else:
            self.file_path_edit.setStyleSheet("")  # デフォルトに戻す

        # 出力フォルダチェック
        output_ok = bool(self.output_dir_edit.text().strip())
        if not output_ok:
            self.output_dir_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_dir_edit.setStyleSheet("")

    #  --- ファイル選択ダイアログ ---
    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "EMGデータCSVを複数選択", "", "CSV Files (*.csv);;All Files (*)")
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
            # --- ファイル選択 ---
            if self.selected_mode == "files":
                file = file_path.split(";")[0]
            else:
                folder = file_path
                files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
                file = files[0] if files else ""
            if not file or not os.path.isfile(file):
                raise FileNotFoundError

            header_rows = int(self.header_rows_edit.text())
            fs = float(self.fs_edit.text())

            # --- 読み込み（オンオフ切替） ---
            if self.auto_colname_cb.isChecked():
                df = pd.read_csv(file, skiprows=header_rows, header=None, nrows=10)
            else:
                # 元列名を使いつつ、先頭 header_rows 行を飛ばす
                df = pd.read_csv(file, skiprows=header_rows, header=0, nrows=10)

            # --- 列名付与（オンオフ切替） ---
            if self.auto_colname_cb.isChecked():
                n_cols    = df.shape[1]
                user_cols = [c.strip() for c in self.colname_edit.text().replace("，", ",").split(",") if c.strip()]
                if user_cols:
                    auto_names  = [str(i) for i in range(1, n_cols+1)]
                    padded_cols = (user_cols + auto_names)[:n_cols]
                    col_names   = ['Time'] + padded_cols
                else:
                    col_names = ['Time'] + [str(i) for i in range(1, n_cols+1)]
                df.columns = col_names[1:]
            # else: 元CSVのヘッダー行が df.columns

            # --- 削除列処理（既存ロジック） ---
            del_cols = [c.strip() for c in self.delcol_edit.text().replace("，", ",").split(",") if c.strip()]
            if del_cols:
                to_drop = []
                for c in del_cols:
                    if c in df.columns:
                        to_drop.append(c)
                    else:
                        try:
                            idx = int(c)
                            to_drop.append(df.columns[idx-1])
                        except:
                            pass
                df = df.drop(columns=to_drop)

            # --- 時間列挿入（オンオフ切替） ---
            if self.auto_time_cb.isChecked():
                df.insert(0, 'Time', df.index / fs)
            else:
                # もし既存データに 'Time' があるなら先頭に移動
                if 'Time' in df.columns:
                    cols = ['Time'] + [c for c in df.columns if c != 'Time']
                    df = df[cols]

            preview_str = df.head(10).to_csv(index=False)

        except Exception as e:
            preview_str = f"読み込みエラー：{e}"

        self.preview_edit.setPlainText(preview_str)

    def run_processing(self):
        output_dir = self.output_dir_edit.text()
        mode = self.selected_mode
        try:
            fs = int(self.fs_edit.text())
            lowcut = float(self.lowcut_edit.text())
            highcut = float(self.highcut_edit.text())
            window_size = int(self.window_size_edit.text())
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
        try:
            if mode == "files":
                files = self.file_path_edit.text().split(";")
            elif mode == "folder":
                folder = self.file_path_edit.text()
                files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
            else:
                files = []
            if not files or files == ['']:
                QMessageBox.warning(self, "警告", "対象ファイルが見つかりません。")
                return
            for file_path in files:
                process_emg(
                    file_path, output_dir, fs, lowcut, highcut, window_size, header_rows,
                    self.colname_edit.text(), self.delcol_edit.text(), self.aspect_ratio_edit.text(),
                    label_fontsize, tick_fontsize, legend_fontsize, auto_time=self.auto_time_cb.isChecked(), auto_colname=self.auto_colname_cb.isChecked()
                )
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load("sound/level_up.mp3")
            pygame.mixer.music.play()
            QMessageBox.information(self, "完了", f"すべての処理が完了しました！\n{len(files)}ファイル")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"処理中にエラーが発生しました:\n{e}")

# ========================
# 実行
# ========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = EMGFilterGUI()
    win.show()
    sys.exit(app.exec_())
