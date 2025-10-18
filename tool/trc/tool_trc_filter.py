import sys
import os
import numpy as np
import pandas as pd
from scipy.signal import butter, filtfilt
from PyQt5.QtWidgets import (
    QApplication, QWidget, QPushButton, QLabel, QFileDialog,
    QVBoxLayout, QMessageBox, QLineEdit, QCheckBox
)
import matplotlib.pyplot as plt

def load_trc_file(path):
    with open(path, 'r') as f:
        lines = f.readlines()
    # 4行目(3インデックス)からマーカ名抽出
    marker_names_raw = lines[3].strip().split('\t')
    marker_names = [name.strip() for name in marker_names_raw if name.strip() != '']
    columns = marker_names[:2]  # Frame#とTime
    # 2列目以降をXYZごとに展開
    for marker in marker_names[2:]:
        columns += [f"{marker}_X", f"{marker}_Y", f"{marker}_Z"]
    # 7行目以降がデータ
    data_lines = []
    for line in lines[6:]:
        items = line.strip().replace('\t', ' ').split()
        if items:
            data_lines.append(items)
    df = pd.DataFrame(data_lines, columns=columns)
    df = df.apply(pd.to_numeric, errors='coerce')
    return lines[:6], marker_names, df  # ヘッダ行も返す

def save_trc(header, marker_names, df, path):
    with open(path, "w", encoding="utf-8") as f:
        for line in header:
            f.write(line)
        f.write('\t'.join(["Frame#","Time"] + marker_names) + '\n')
        df.to_csv(f, sep='\t', index=False, header=False, float_format="%.8f")

def butter_filter(df, cutoff, fs, order=4):
    nyq = 0.5 * fs
    b, a = butter(order, cutoff/nyq, btype='low')
    df_f = df.copy()
    for col in df_f.columns:
        if col.endswith(("_X","_Y","_Z")):
            try:
                df_f[col] = filtfilt(b, a, df_f[col].values)
            except Exception:
                pass
    return df_f

def moving_average_filter(df, window):
    df_f = df.copy()
    for col in df_f.columns:
        if col.endswith(("_X","_Y","_Z")):
            df_f[col] = df_f[col].rolling(window=window, center=True, min_periods=1).mean()
    return df_f

def parse_aspect(aspect_str):
    if ":" in aspect_str:
        x, y = aspect_str.replace("：", ":").split(":")
        return float(x) / float(y)
    return float(aspect_str) if aspect_str else 1.0

def plot_trc(df_raw, df_filt, marker, save_prefix, aspect_ratio, label_fontsize, tick_fontsize, legend_fontsize):
    axes = ["_X", "_Y", "_Z"]
    w = 6.4
    h = w / aspect_ratio
    for axis in axes:
        col = marker+axis
        if col not in df_raw.columns or col not in df_filt.columns:
            continue
        plt.figure(figsize=(w,h))
        plt.plot(df_raw["Time"], df_raw[col], label="Raw")
        plt.plot(df_filt["Time"], df_filt[col], label="Filtered")
        plt.xlabel("Time / s", fontsize=label_fontsize)
        plt.ylabel(f"{col} / mm", fontsize=label_fontsize)
        plt.legend(frameon=False, fontsize=legend_fontsize)
        plt.tick_params(labelsize=tick_fontsize)
        plt.xlim(df_raw["Time"].min(), df_raw["Time"].max())
        plt.savefig(f"{save_prefix}_{col}_raw_vs_filtered.png", bbox_inches="tight", dpi=300)
        plt.close()

class TrcFilterGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(".trcフィルタツール")
        self.resize(600, 420)

        self.input_paths = []
        self.output_dir = ""

        layout = QVBoxLayout()

        # ---- 入力選択 ----
        self.input_file_btn = QPushButton(".trcファイルを選択（複数可）")
        self.input_file_btn.clicked.connect(self.select_input_files)
        layout.addWidget(self.input_file_btn)

        self.input_folder_btn = QPushButton("フォルダを選択して一括処理（.trcファイル）")
        self.input_folder_btn.clicked.connect(self.select_input_folder)
        layout.addWidget(self.input_folder_btn)

        self.input_label = QLabel("選択された入力ファイル: なし")
        layout.addWidget(self.input_label)

        self.clear_btn = QPushButton("選択解除（ファイル／フォルダ／出力先）")
        self.clear_btn.clicked.connect(self.clear_selection)
        layout.addWidget(self.clear_btn)

        self.output_btn = QPushButton("出力フォルダを選択")
        self.output_btn.clicked.connect(self.select_output_folder)
        layout.addWidget(self.output_btn)

        self.output_label = QLabel("出力フォルダ: 未設定")
        layout.addWidget(self.output_label)

        # ---- フィルタ方式選択 ----
        self.cb_butter = QCheckBox("バターワースローパスフィルタ")
        self.cb_butter.setChecked(True)
        layout.addWidget(self.cb_butter)

        self.cutoff_label = QLabel("カットオフ周波数（Hz）")
        layout.addWidget(self.cutoff_label)
        self.cutoff_edit = QLineEdit("4")
        layout.addWidget(self.cutoff_edit)

        # ---- サンプリング周波数 ----
        self.fs_label = QLabel("サンプリング周波数（Hz）")
        layout.addWidget(self.fs_label)
        self.fs_edit = QLineEdit("200")  # デフォルト200Hzなど
        layout.addWidget(self.fs_edit)

        self.cb_ma = QCheckBox("移動平均フィルタ")
        layout.addWidget(self.cb_ma)

        self.window_label = QLabel("移動平均の窓サイズ")
        layout.addWidget(self.window_label)
        self.window_edit = QLineEdit("5")
        layout.addWidget(self.window_edit)

        # --- グラフ設定 ---
        self.aspect_label = QLabel("グラフ縦横比 (例: 1:1 や 4:3)")
        layout.addWidget(self.aspect_label)
        self.aspect_ratio_edit = QLineEdit("1:1")  # 正方形デフォルト
        layout.addWidget(self.aspect_ratio_edit)

        self.label_fontsize_label = QLabel("グラフ軸ラベルのフォントサイズ")
        layout.addWidget(self.label_fontsize_label)
        self.label_fontsize_edit = QLineEdit("24")
        layout.addWidget(self.label_fontsize_edit)

        self.tick_fontsize_label = QLabel("軸目盛のフォントサイズ")
        layout.addWidget(self.tick_fontsize_label)
        self.tick_fontsize_edit = QLineEdit("16")
        layout.addWidget(self.tick_fontsize_edit)

        self.legend_fontsize_label = QLabel("凡例フォントサイズ")
        layout.addWidget(self.legend_fontsize_label)
        self.legend_fontsize_edit = QLineEdit("18")
        layout.addWidget(self.legend_fontsize_edit)

        # ---- 実行ボタン ----
        self.run_btn = QPushButton("フィルタ実行")
        self.run_btn.clicked.connect(self.run_filter)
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
        layout.addWidget(self.run_btn)

        layout.addStretch()
        self.setLayout(layout)
        self.update_required_highlight()

        # 入力変更時に色変更
        self.cutoff_edit.textChanged.connect(self.update_required_highlight)
        self.window_edit.textChanged.connect(self.update_required_highlight)
        self.label_fontsize_edit.textChanged.connect(self.update_required_highlight)
        self.tick_fontsize_edit.textChanged.connect(self.update_required_highlight)
        self.legend_fontsize_edit.textChanged.connect(self.update_required_highlight)
        self.aspect_ratio_edit.textChanged.connect(self.update_required_highlight)

    def update_required_highlight(self):
        # 入力ファイル
        if not self.input_paths:
            self.input_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.input_label.setStyleSheet("")
        # 出力フォルダ
        if not self.output_dir:
            self.output_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_label.setStyleSheet("")
        # カットオフ
        if not self.cutoff_edit.text().strip():
            self.cutoff_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.cutoff_edit.setStyleSheet("")
        if not self.fs_edit.text().strip():
            self.fs_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.fs_edit.setStyleSheet("")
        # 移動平均窓
        if not self.window_edit.text().strip():
            self.window_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.window_edit.setStyleSheet("")
        # グラフ設定
        if not self.label_fontsize_edit.text().strip():
            self.label_fontsize_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.label_fontsize_edit.setStyleSheet("")
        if not self.tick_fontsize_edit.text().strip():
            self.tick_fontsize_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.tick_fontsize_edit.setStyleSheet("")
        if not self.legend_fontsize_edit.text().strip():
            self.legend_fontsize_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.legend_fontsize_edit.setStyleSheet("")
        if not self.aspect_ratio_edit.text().strip():
            self.aspect_ratio_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.aspect_ratio_edit.setStyleSheet("")

    def select_input_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, ".trcファイルを選択", "", "TRC Files (*.trc)")
        if files:
            self.input_paths = files
            self.input_label.setText(f"選択されたファイル: {', '.join([os.path.basename(f) for f in files])}")
        else:
            self.input_paths = []
            self.input_label.setText("選択された入力ファイル: なし")
        self.update_required_highlight()

    def select_input_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "入力フォルダを選択")
        if folder:
            trc_files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".trc")]
            self.input_paths = trc_files
            self.input_label.setText(f"フォルダ内ファイル: {', '.join([os.path.basename(f) for f in trc_files])}")
        else:
            self.input_paths = []
            self.input_label.setText("選択された入力ファイル: なし")
        self.update_required_highlight()

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "出力フォルダを選択")
        if folder:
            self.output_dir = folder
            self.output_label.setText(f"出力フォルダ: {folder}")
        else:
            self.output_dir = ""
            self.output_label.setText("出力フォルダ: 未設定")
        self.update_required_highlight()

    def clear_selection(self):
        self.input_paths = []
        self.output_dir = ""
        self.input_label.setText("選択された入力ファイル: なし")
        self.output_label.setText("出力フォルダ: 未設定")
        self.update_required_highlight()

    def run_filter(self):
        self.update_required_highlight()
        if not self.input_paths or not self.output_dir:
            QMessageBox.warning(self, "エラー", "入力と出力先を設定してください")
            return
        butter_on = self.cb_butter.isChecked()
        ma_on = self.cb_ma.isChecked()
        if not (butter_on or ma_on):
            QMessageBox.warning(self, "エラー", "少なくとも1つフィルタ方式を選んでください")
            return

        try:
            cutoff = float(self.cutoff_edit.text())
            window = int(self.window_edit.text())
            fs = float(self.fs_edit.text())
            aspect = parse_aspect(self.aspect_ratio_edit.text())
            label_fs = int(self.label_fontsize_edit.text())
            tick_fs = int(self.tick_fontsize_edit.text())
            legend_fs = int(self.legend_fontsize_edit.text())
        except Exception:
            QMessageBox.warning(self, "エラー", "数値入力に誤りがあります")
            return

        trc_dir = os.path.join(self.output_dir, "trc")
        png_dir = os.path.join(self.output_dir, "png")
        os.makedirs(trc_dir, exist_ok=True)
        os.makedirs(png_dir, exist_ok=True)

        for trc_path in self.input_paths:
            try:
                header, marker_names, df = load_trc_file(trc_path)
                if "Time" not in df.columns or len(df["Time"]) < 2:
                    continue
                fs = 1.0 / np.mean(np.diff(df["Time"].values))
                name = os.path.splitext(os.path.basename(trc_path))[0]
                # バターワース
                if butter_on:
                    df_but = butter_filter(df, cutoff, fs)
                    save_trc(header, marker_names, df_but, os.path.join(trc_dir, f"{name}_butter.trc"))
                    for marker in set(c[:-2] for c in df.columns if c.endswith("_X")):
                        plot_trc(df, df_but, marker, os.path.join(png_dir, f"{name}_butter_{marker}"), aspect, label_fs, tick_fs, legend_fs)
                # 移動平均
                if ma_on:
                    df_ma = moving_average_filter(df, window)
                    save_trc(header, marker_names, df_ma, os.path.join(trc_dir, f"{name}_ma.trc"))
                    for marker in set(c[:-2] for c in df.columns if c.endswith("_X")):
                        plot_trc(df, df_ma, marker, os.path.join(png_dir, f"{name}_ma_{marker}"), aspect, label_fs, tick_fs, legend_fs)
            except Exception as e:
                print("error: ", trc_path, e)

        QMessageBox.information(self, "完了", "処理が完了しました")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = TrcFilterGUI()
    win.show()
    sys.exit(app.exec_())
