import os
import numpy as np
import pandas as pd
from scipy import signal
from PyQt5.QtWidgets import (
    QApplication, QWidget, QPushButton, QLabel, QFileDialog,
    QVBoxLayout, QMessageBox, QLineEdit, QCheckBox
)
from PyQt5 import QtCore

# =============================
# GUIツール本体
# =============================
class TrcOpenSimGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(".trcマーカーデータ 座標入れ替えツール (X,Y,Z → Y,Z,X) + ローパスフィルタ")
        self.resize(600, 400)

        self.input_paths = []
        self.output_dir = ""

        layout = QVBoxLayout()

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

        self.filename_label = QLabel("出力ファイル名（空欄の場合は _xyz_changed を付加、複数時は連番）")
        layout.addWidget(self.filename_label)

        self.filename_input = QLineEdit()
        layout.addWidget(self.filename_input)

        self.filter_cb = QCheckBox("ローパスフィルタを適用する")
        self.filter_cb.setChecked(False)
        layout.addWidget(self.filter_cb)

        self.cutoff_label = QLabel("カットオフ周波数（Hz）[デフォルト: 4]")
        layout.addWidget(self.cutoff_label)
        self.cutoff_input = QLineEdit("4")
        layout.addWidget(self.cutoff_input)

        self.fs_label = QLabel("サンプリング周波数（Hz）[デフォルト: 200]")
        layout.addWidget(self.fs_label)
        self.fs_input = QLineEdit("200")
        layout.addWidget(self.fs_input)

        self.cutoff_input.textChanged.connect(self.update_required_highlight)
        self.fs_input.textChanged.connect(self.update_required_highlight)
        self.filename_input.textChanged.connect(self.update_required_highlight)  # 必須でなければ不要
        self.update_required_highlight()

        self.run_btn = QPushButton("座標入れ替えを実行")
        self.run_btn.clicked.connect(self.run_processing)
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
        if not self.cutoff_input.text().strip():
            self.cutoff_input.setStyleSheet("background-color: #ff5555;")
        else:
            self.cutoff_input.setStyleSheet("")

        # サンプリング周波数
        if not self.fs_input.text().strip():
            self.fs_input.setStyleSheet("background-color: #ff5555;")
        else:
            self.fs_input.setStyleSheet("")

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
        self.filename_input.clear()
        self.update_required_highlight()


    def butter_lowpass_filter(self, data, cutoff, fs, order=4):
        nyq = 0.5 * fs
        normal_cutoff = cutoff / nyq
        b, a = signal.butter(order, normal_cutoff, btype='low', analog=False)
        return signal.filtfilt(b, a, data)

    def run_processing(self):
        if not self.input_paths or not self.output_dir:
            QMessageBox.warning(self, "エラー", "入力ファイルまたは出力フォルダが未設定です。")
            return

        custom_name = self.filename_input.text().strip()
        multiple_files = len(self.input_paths) > 1

        apply_filter = self.filter_cb.isChecked()
        try:
            cutoff = float(self.cutoff_input.text())
            fs = float(self.fs_input.text())
        except ValueError:
            QMessageBox.warning(self, "エラー", "カットオフ周波数およびサンプリング周波数は数値で入力してください。")
            return

        # 出力フォルダ名に入力元のフォルダ名を含める（なければ "output" を使う）
        if len(self.input_paths) > 1:
            # フォルダ選択 or 複数ファイル選択時
            base_folder = os.path.dirname(self.input_paths[0])
            base_name = os.path.basename(base_folder.rstrip("/\\"))
        else:
            # 単一ファイル
            base_name = os.path.splitext(os.path.basename(self.input_paths[0]))[0]

        folder_name = f"{base_name}_trc_xyz_changed"
        common_output_dir = os.path.join(self.output_dir, folder_name)
        os.makedirs(common_output_dir, exist_ok=True)

        os.makedirs(common_output_dir, exist_ok=True)

        for idx, input_path in enumerate(self.input_paths):
            original_name = os.path.basename(input_path)
            name, ext = os.path.splitext(original_name)

            if custom_name:
                suffix = f"_{idx+1}" if multiple_files else ""
                output_file = f"{custom_name}{suffix}{ext}"
            else:
                output_file = f"{name}_xyz_changed{ext}"

            output_path = os.path.join(common_output_dir, output_file)

            with open(input_path, 'r') as f:
                lines = f.readlines()

            header_lines = lines[:5]
            data_lines = lines[6:]

            frame_times = []
            swapped_data = []
            for line in data_lines:
                parts = line.strip().split('\t')
                if len(parts) < 2:
                    continue
                frame_times.append(parts[:2])
                coords = []
                for c in parts[2:]:
                    try:
                        coords.append(float(c))
                    except ValueError:
                        coords.append(np.nan)  # 空欄などはNaNとして処理
                swapped = []
                for i in range(0, len(coords), 3):
                    if i + 2 < len(coords):
                        x, y, z = coords[i:i+3]
                        swapped.extend([y, z, x])
                swapped_data.append(swapped)

            swapped_data = np.array(swapped_data)

            if apply_filter:
                for i in range(swapped_data.shape[1]):
                    swapped_data[:, i] = self.butter_lowpass_filter(swapped_data[:, i], cutoff, fs)

            output_lines = []
            for t, row in zip(frame_times, swapped_data):
                formatted = [f"{v:.5f}" for v in row]
                output_lines.append('\t'.join(t + formatted))

            with open(output_path, 'w') as f:
                for line in header_lines:
                    f.write(line)
                f.write('\n')
                for line in output_lines:
                    f.write(line + '\n')

        QMessageBox.information(self, "完了", f"{len(self.input_paths)} 個の.trcファイルを変換しました。")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    gui = TrcOpenSimGUI()
    gui.show()
    sys.exit(app.exec_())
