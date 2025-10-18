import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import pycwt as wavelet  # pip install pycwt

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea, QComboBox
)
from PyQt5.QtCore import Qt
import pygame

def parse_aspect_ratio(aspect_ratio_str, default=(8,8)):
    try:
        w, h = [float(x) for x in aspect_ratio_str.replace("：", ":").split(":")]
        if w > 0 and h > 0:
            base = 8
            return (base * w / max(w, h), base * h / max(w, h))
    except:
        pass
    return default

def process_wavelet(file_path, output_dir, fs, header_rows, colname_str, delcol_str, aspect_ratio_str,
                    mother_wavelet, min_freq, max_freq, num_voices, label_fontsize=32, tick_fontsize=20, legend_fontsize=20):
    fname = os.path.splitext(os.path.basename(file_path))[0]
    raw_dir = os.path.join(output_dir, fname, 'raw_data')
    wavelet_dir = os.path.join(output_dir, fname, 'wavelet_data')
    aspect = parse_aspect_ratio(aspect_ratio_str)
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(wavelet_dir, exist_ok=True)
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

    # --- Wavelet parameters ---
    dt = 1.0 / fs
    mother_dict = {
        'morlet': wavelet.Morlet(),
        'paul': wavelet.Paul(),
        'dog': wavelet.DOG()
    }
    mother = mother_dict.get(mother_wavelet, wavelet.Morlet())

    for col in df.columns:
        if col == 'Time':
            continue
        signal = pd.to_numeric(df[col], errors='coerce').fillna(0).values
        t = df['Time'].values

        # 周波数→スケール変換
        s0 = 1. / max_freq  # 最小スケール
        dj = 1.0 / num_voices  # スケール分解能
        J = int(np.log2((1. / min_freq) / s0) / dj)  # スケール数

        # ---- CWT ----
        cwt_ret = wavelet.cwt(signal, dt, dj, s0, J, mother)
        if len(cwt_ret) == 4:
            wave, scales, freqs, coi = cwt_ret
        elif len(cwt_ret) == 6:
            wave, scales, freqs, coi, _, _ = cwt_ret
        else:
            raise RuntimeError(f"pycwt.cwt() unexpected number of return values: {len(cwt_ret)}")
        power = (np.abs(wave)) ** 2

        # 保存（CSV: t, freq, power）
        T, F = np.meshgrid(t, freqs)
        out_csv = pd.DataFrame({
            'Time / s': T.flatten(),
            'Frequency / Hz': F.flatten(),
            'Power': power.flatten()
        })
        out_csv.to_csv(os.path.join(wavelet_dir, f'wavelet_{col}.csv'), index=False)

        # --- スペクトル画像 ---
        plt.figure(figsize=aspect)
        vmax = np.percentile(power, 98)
        vmin = np.percentile(power, 1)
        plt.pcolormesh(t, freqs, power, shading='auto', cmap='viridis', vmin=vmin, vmax=vmax)
        plt.xlabel('Time / s', fontsize=label_fontsize)
        plt.ylabel('Frequency / Hz', fontsize=label_fontsize)
        plt.xticks(fontsize=tick_fontsize)
        plt.yticks(fontsize=tick_fontsize)
        plt.colorbar(label='Power')
        plt.tight_layout()
        plt.savefig(os.path.join(wavelet_dir, f'wavelet_{col}.png'), dpi=300)
        plt.close()

class CSVWaveletGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Wavelet時周波数解析ツール")
        self.resize(820, 1050)
        self.selected_mode = "files"
        self.build_ui()

    def build_ui(self):
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        inner = QWidget()
        main_layout = QVBoxLayout(inner)

        # ファイル選択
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

        # 出力フォルダ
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

        # 列名
        colname_group = QGroupBox("列名（カンマ区切り、省略時は自動連番）")
        colname_layout = QHBoxLayout(colname_group)
        self.colname_edit = QLineEdit()
        reflect_btn = QPushButton("列名反映")
        reflect_btn.clicked.connect(self.update_preview)
        colname_layout.addWidget(self.colname_edit)
        colname_layout.addWidget(reflect_btn)
        main_layout.addWidget(colname_group)

        # 削除列
        delcol_group = QGroupBox("削除する列（カンマ区切り、列名または番号）")
        delcol_layout = QHBoxLayout(delcol_group)
        self.delcol_edit = QLineEdit()
        delcol_btn = QPushButton("削除列反映")
        delcol_btn.clicked.connect(self.update_preview)
        delcol_layout.addWidget(self.delcol_edit)
        delcol_layout.addWidget(delcol_btn)
        main_layout.addWidget(delcol_group)

        # パラメータ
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

        # 母ウェーブレット選択
        wavelet_group = QGroupBox("母ウェーブレット選択")
        wavelet_layout = QHBoxLayout(wavelet_group)
        self.wavelet_combo = QComboBox()
        self.wavelet_combo.addItems(["morlet", "paul", "dog"])
        wavelet_layout.addWidget(QLabel("Mother Wavelet:"))
        wavelet_layout.addWidget(self.wavelet_combo)
        main_layout.addWidget(wavelet_group)

        # 周波数レンジ
        freq_group = QGroupBox("周波数レンジ設定")
        freq_layout = QHBoxLayout(freq_group)
        self.min_freq_edit = QLineEdit("1")
        self.max_freq_edit = QLineEdit("300")
        freq_layout.addWidget(QLabel("最小周波数 [Hz]:"))
        freq_layout.addWidget(self.min_freq_edit)
        freq_layout.addWidget(QLabel("最大周波数 [Hz]:"))
        freq_layout.addWidget(self.max_freq_edit)
        main_layout.addWidget(freq_group)

        # 解像度
        res_group = QGroupBox("解像度設定（スケール数）")
        res_layout = QHBoxLayout(res_group)
        self.num_voices_edit = QLineEdit("12")
        res_layout.addWidget(QLabel("voices/octave:"))
        res_layout.addWidget(self.num_voices_edit)
        main_layout.addWidget(res_group)

        # グラフ縦横比
        aspect_group = QGroupBox("グラフ縦横比 (例: 1:1 や 4:3)")
        aspect_layout = QHBoxLayout(aspect_group)
        self.aspect_ratio_edit = QLineEdit("1:1")
        aspect_layout.addWidget(self.aspect_ratio_edit)
        main_layout.addWidget(aspect_group)

        # フォントサイズ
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

        # プレビュー
        preview_group = QGroupBox("ファイル上部プレビュー（10行）")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_edit = QTextEdit()
        self.preview_edit.setReadOnly(True)
        preview_layout.addWidget(self.preview_edit)
        main_layout.addWidget(preview_group)

        # 実行ボタン
        run_btn = QPushButton("Wavelet解析実行")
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
            mother_wavelet = self.wavelet_combo.currentText()
            min_freq = float(self.min_freq_edit.text())
            max_freq = float(self.max_freq_edit.text())
            num_voices = int(self.num_voices_edit.text())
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
                process_wavelet(
                    file_path, output_dir, fs, header_rows,
                    self.colname_edit.text(), self.delcol_edit.text(), self.aspect_ratio_edit.text(),
                    mother_wavelet, min_freq, max_freq, num_voices,
                    label_fontsize, tick_fontsize, legend_fontsize
                )
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load("sound/level_up.mp3")
            pygame.mixer.music.play()
            QMessageBox.information(self, "完了", f"すべてのWavelet処理が完了しました！\n{len(files)}ファイル")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"処理中にエラーが発生しました:\n{e}")

# ========================
# 実行
# ========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = CSVWaveletGUI()
    win.show()
    sys.exit(app.exec_())
