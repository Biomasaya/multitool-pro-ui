import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import butter, filtfilt

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea, QComboBox, QCheckBox
)
from PyQt5.QtCore import Qt

# ===========================
# フィルタ関連ユーティリティ
# ===========================
def butter_filter(data, fs, low=None, high=None, btype='band'):
    """
    Butterworthフィルタの係数計算
    """
    nyq = 0.5 * fs
    if btype == 'band':
        low /= nyq
        high /= nyq
        b, a = butter(4, [low, high], btype='band')
    elif btype == 'low':
        high /= nyq
        b, a = butter(4, high, btype='low')
    elif btype == 'high':
        low /= nyq
        b, a = butter(4, low, btype='high')
    else:
        raise ValueError("無効なフィルタタイプです")
    return b, a

def rms_process(signal, window):
    """
    RMS（Root Mean Square）処理
    """
    return np.sqrt(np.convolve(signal ** 2, np.ones(window) / window, mode='same'))

# ===========================
# メインGUIクラス
# ===========================
class CSVFilterGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EMGフィルタ・RMS処理ツール")
        self.resize(850, 1000)
        self.file_paths = []
        self.selected_folder = ""
        self.build_ui()
        self.update_required_highlight()

    def build_ui(self):
        main_widget = QWidget()
        layout = QVBoxLayout(main_widget)

        main_widget.setMinimumHeight(1200)

        # ----- ファイル選択行 -----
        file_layout = QHBoxLayout()
        self.file_label = QLabel("ファイル未選択")
        file_btn = QPushButton("ファイル選択")
        file_btn.clicked.connect(self.select_input_files)
        file_clear_btn = QPushButton("解除")
        file_clear_btn.clicked.connect(self.clear_file_selection)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        file_layout.addWidget(file_clear_btn)
        layout.addLayout(file_layout)

        # ----- フォルダ選択行 -----
        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("フォルダ未選択")
        folder_btn = QPushButton("フォルダ選択")
        folder_btn.clicked.connect(self.select_input_folder)
        folder_clear_btn = QPushButton("解除")
        folder_clear_btn.clicked.connect(self.clear_folder_selection)
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(folder_btn)
        folder_layout.addWidget(folder_clear_btn)
        layout.addLayout(folder_layout)

        self.output_btn = QPushButton("出力フォルダを選択")
        self.output_btn.clicked.connect(self.select_output_folder)
        self.output_label = QLabel("未選択")
        layout.addWidget(self.output_btn)
        layout.addWidget(self.output_label)

        self.filename_label = QLabel("出力ファイル名（未入力は元名＋_processed）:")
        self.filename_input = QLineEdit()
        layout.addWidget(self.filename_label)
        layout.addWidget(self.filename_input)

        self.preview_label = QLabel("ファイル上部プレビュー（10行）:")
        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(150)
        layout.addWidget(self.preview_label)
        layout.addWidget(self.preview_text)

        # 各種パラメータ
        layout.addWidget(QLabel("ヘッダー行数:"))
        self.header_input = QLineEdit("9")
        self.header_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.header_input)

        layout.addWidget(QLabel("サンプリング周波数 / Hz:"))
        self.fs_input = QLineEdit("1000")
        self.fs_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.fs_input)

        layout.addWidget(QLabel("列名の再設定（任意・カンマ区切り）:"))
        self.rename_input = QLineEdit()
        self.rename_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.rename_input)

        layout.addWidget(QLabel("除外する列番号（例: 0,2,5）:"))
        self.exclude_input = QLineEdit()
        self.exclude_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.exclude_input)

        # プレビューグラフ
        self.plot_btn = QPushButton("現在のデータをプロット")
        self.plot_btn.clicked.connect(self.plot_current_data)
        layout.addWidget(self.plot_btn)

        layout.addWidget(QLabel("フィルタ設定:"))
        self.bandpass_cb = QCheckBox("バンドパス")
        self.bandpass_cb.setChecked(True)
        self.bp_low = QLineEdit("25")
        self.bp_high = QLineEdit("100")
        bp_row = QHBoxLayout()
        bp_row.addWidget(self.bandpass_cb)
        bp_row.addWidget(QLabel("下限 / Hz:"))
        bp_row.addWidget(self.bp_low)
        bp_row.addWidget(QLabel("上限 / Hz:"))
        bp_row.addWidget(self.bp_high)
        layout.addLayout(bp_row)

        self.lowpass_cb = QCheckBox("ローパス")
        self.lp_cut = QLineEdit("7")
        lp_row = QHBoxLayout()
        lp_row.addWidget(self.lowpass_cb)
        lp_row.addWidget(QLabel("カットオフ / Hz:"))
        lp_row.addWidget(self.lp_cut)
        layout.addLayout(lp_row)

        self.highpass_cb = QCheckBox("ハイパス")
        self.hp_cut = QLineEdit("300")
        hp_row = QHBoxLayout()
        hp_row.addWidget(self.highpass_cb)
        hp_row.addWidget(QLabel("カットオフ / Hz:"))
        hp_row.addWidget(self.hp_cut)
        layout.addLayout(hp_row)

        self.rms_cb = QCheckBox("RMS処理")
        self.rms_cb.setChecked(True)
        self.rms_window = QLineEdit("100")
        rms_row = QHBoxLayout()
        rms_row.addWidget(self.rms_cb)
        rms_row.addWidget(QLabel("RMSウィンドウサイズ / サンプル:"))
        rms_row.addWidget(self.rms_window)
        layout.addLayout(rms_row)

        self.mvc_cb = QCheckBox("MVC計算")
        self.mvc_cb.setChecked(True)
        layout.addWidget(self.mvc_cb)

        self.save_plot_cb = QCheckBox("グラフ画像を保存")
        self.save_plot_cb.setChecked(False)
        layout.addWidget(self.save_plot_cb)

        self.legend_cb = QCheckBox("凡例を表示")
        self.legend_cb.setChecked(False)
        layout.addWidget(self.legend_cb)

        self.graph_title_label = QLabel("グラフタイトル（空欄で非表示）:")
        self.graph_title_input = QLineEdit()
        layout.addWidget(self.graph_title_label)
        layout.addWidget(self.graph_title_input)

        self.xaxis_label = QLabel("横軸として使用する列名:")
        self.xaxis_combo = QComboBox()
        layout.addWidget(self.xaxis_label)
        layout.addWidget(self.xaxis_combo)

        self.run_btn = QPushButton("処理実行")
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

        self.detail_btn = QPushButton("処理内容の詳細を表示")
        self.detail_btn.setStyleSheet("background:#81d4fa; color:black")
        self.detail_btn.clicked.connect(self.show_details)
        layout.addWidget(self.detail_btn)

        layout.addStretch(1)

        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(main_widget)

        scroll_area.setMinimumHeight(200)

        outer_layout = QVBoxLayout(self)
        outer_layout.addWidget(scroll_area)
        self.setLayout(outer_layout)

    def update_required_highlight(self):
        # ファイルまたはフォルダいずれも未選択で赤
        if not self.file_paths and not self.selected_folder:
            self.file_label.setStyleSheet("background-color: #ff5555;")
            self.folder_label.setStyleSheet("background-color: #ff5555;")
        else:
            # ファイル優先
            if self.file_paths:
                self.file_label.setStyleSheet("")
                self.folder_label.setStyleSheet("")
            elif self.selected_folder:
                self.folder_label.setStyleSheet("")
                self.file_label.setStyleSheet("")
        # 出力先
        out_dir = self.output_label.text()
        if not out_dir or out_dir == "未選択" or not os.path.isdir(out_dir):
            self.output_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_label.setStyleSheet("")

    # --- ファイル選択 ---
    def select_input_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "CSVファイルを選択", "", "CSV Files (*.csv *.CSV)")
        if files:
            self.file_paths = files
            self.selected_folder = ""
            self.file_label.setText("、".join([os.path.basename(f) for f in files]))
            self.folder_label.setText("フォルダ未選択")
            self.update_preview()
        else:
            self.file_label.setText("ファイル未選択")
        self.update_required_highlight()

    def clear_file_selection(self):
        self.file_paths = []
        self.file_label.setText("ファイル未選択")
        self.update_preview()
        # プレビューや列名コンボ等クリア
        self.preview_text.clear()
        self.xaxis_combo.clear()
        self.update_required_highlight()

    # --- フォルダ選択 ---
    def select_input_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
        if folder:
            csvs = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
            self.file_paths = csvs
            self.selected_folder = folder
            self.folder_label.setText(os.path.basename(folder))
            self.file_label.setText("ファイル未選択")
            self.update_preview()
        else:
            self.folder_label.setText("フォルダ未選択")
        self.update_required_highlight()

    def clear_folder_selection(self):
        self.selected_folder = ""
        self.file_paths = []
        self.folder_label.setText("フォルダ未選択")
        self.update_preview()
        # プレビューや列名コンボ等クリア
        self.preview_text.clear()
        self.xaxis_combo.clear()
        self.update_required_highlight()

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "出力先フォルダを選択")
        if folder:
            self.output_label.setText(folder)
        self.update_required_highlight()

    # --- プレビュー ---
    def update_preview(self):
        if not self.file_paths:
            return
        try:
            header = int(self.header_input.text()) if self.header_input.text().isdigit() else 0
            fs = float(self.fs_input.text()) if self.fs_input.text().strip() else 1000
            df = pd.read_csv(self.file_paths[0], skiprows=header)
            # 欠損が多い列は自動除外
            valid_cols = df.columns[df.isna().mean() < 0.9]
            df = df[valid_cols]
            exclude_text = self.exclude_input.text()
            if exclude_text:
                exclude_indices = [
                    int(i.strip()) for i in exclude_text.split(",") if i.strip().isdigit()
                ]
                df = df.drop(df.columns[exclude_indices], axis=1)
            rename_list = [x.strip() for x in self.rename_input.text().split(",") if x.strip()]
            if rename_list and len(rename_list) == len(df.columns):
                df.columns = rename_list
            df.insert(0, "Time", np.arange(len(df)) / fs)
            self.preview_text.setText(df.head(10).to_string(index=False))
            self.xaxis_combo.clear()
            self.xaxis_combo.addItems(df.columns.astype(str))
        except Exception as e:
            self.preview_text.setText(f"プレビューエラー: {e}")

    # --- 現データをプロット ---
    def plot_current_data(self):
        if not self.file_paths:
            return
        try:
            header = int(self.header_input.text()) if self.header_input.text().isdigit() else 0
            fs = float(self.fs_input.text()) if self.fs_input.text().strip() else 1000
            df = pd.read_csv(self.file_paths[0], skiprows=header)
            rename_list = [x.strip() for x in self.rename_input.text().split(",") if x.strip()]
            if rename_list and len(rename_list) == len(df.columns):
                df.columns = rename_list
            exclude_text = self.exclude_input.text()
            if exclude_text:
                exclude_indices = [
                    int(i.strip()) for i in exclude_text.split(",") if i.strip().isdigit()
                ]
                df = df.drop(df.columns[exclude_indices], axis=1)
            time = np.arange(len(df)) / fs
            plt.figure(figsize=(10, 4))
            for col in df.columns:
                plt.plot(time, df[col], label=col)
            plt.xlabel("Time / s")
            plt.ylabel("Signal / mV")
            plt.tight_layout()
            if self.legend_cb.isChecked():
                plt.legend(frameon=False)
            plt.grid(False)
            plt.show()
        except Exception as e:
            QMessageBox.warning(self, "プロットエラー", f"プロット中にエラーが発生:\n{e}")

    # --- MVC計算 ---
    def calculate_mvc(self, sig, fs, duration_sec=10, interval_sec=2):
        samples_per_interval = int(fs * interval_sec)
        total_samples = int(fs * duration_sec)
        if len(sig) < total_samples:
            raise ValueError("データが10秒未満です")
        max_mean = 0
        for start in range(0, total_samples - samples_per_interval + 1):
            interval_mean = np.mean(sig[start:start + samples_per_interval])
            if interval_mean > max_mean:
                max_mean = interval_mean
        return max_mean

    # --- 処理説明 ---
    def show_details(self):
        text = (
            "【Butterworthフィルタ+filtfilt（二方向処理）】\n"
            " y(t) = filtfilt(b, a, x(t))\n\n"
            "【RMS処理（移動平均平方根）】\n"
            " RMS(t) = √[ (1/T) Σ_{i=t-T/2}^{t+T/2} x(i)² ]\n\n"
            "【MVC算出】\n"
            " 10秒区間中、2秒区間の平均値最大をMVCとする\n"
            "【筋活動度（%MVC）】\n"
            " Activity(%) = [ RMS(t) / MVC ] × 100"
        )
        QMessageBox.information(self, "詳細情報", text)

    # --- メイン処理 ---
    def run_processing(self):
        self.update_required_highlight()
        if not self.file_paths:
            QMessageBox.warning(self, "エラー", "ファイルまたはフォルダが選択されていません。")
            return
        out_dir = self.output_label.text()
        if not os.path.isdir(out_dir):
            QMessageBox.warning(self, "エラー", "出力先フォルダが無効です。")
            return

        header = int(self.header_input.text()) if self.header_input.text().isdigit() else 0
        fs = float(self.fs_input.text()) if self.fs_input.text().strip() else 1000
        rename_list = [x.strip() for x in self.rename_input.text().split(",") if x.strip()]
        exclude_text = self.exclude_input.text()
        exclude_indices = [int(i.strip()) for i in exclude_text.split(",") if i.strip().isdigit()] if exclude_text else []

        for file_path in self.file_paths:
            try:
                df = pd.read_csv(file_path, skiprows=header)
                valid_cols = df.columns[df.isna().mean() < 0.9]
                df = df[valid_cols]
                if rename_list and len(rename_list) == len(df.columns):
                    df.columns = rename_list
                if exclude_indices:
                    df = df.drop(df.columns[exclude_indices], axis=1)
                filtered_df = pd.DataFrame()
                filtered_df["Time"] = np.arange(len(df)) / fs
                base = os.path.basename(file_path)
                name, _ = os.path.splitext(base)
                custom_name = self.filename_input.text().strip()
                output_name = custom_name if custom_name else f"{name}_processed"
                mvc_results = {}
                for col in df.columns:
                    sig = df[col].values.astype(float)
                    if self.bandpass_cb.isChecked():
                        low = float(self.bp_low.text())
                        high = float(self.bp_high.text())
                        b, a = butter_filter(sig, fs, low, high, btype='band')
                        sig = filtfilt(b, a, sig)
                    if self.lowpass_cb.isChecked():
                        high = float(self.lp_cut.text())
                        b, a = butter_filter(sig, fs, high=high, btype='low')
                        sig = filtfilt(b, a, sig)
                    if self.highpass_cb.isChecked():
                        low = float(self.hp_cut.text())
                        b, a = butter_filter(sig, fs, low=low, btype='high')
                        sig = filtfilt(b, a, sig)
                    if self.rms_cb.isChecked():
                        T = int(self.rms_window.text())
                        sig = rms_process(sig, T)
                    filtered_df[col] = sig
                    mvc = None
                    if self.mvc_cb.isChecked():
                        try:
                            mvc = self.calculate_mvc(sig, fs)
                            mvc_results[col] = mvc
                            filtered_df[f"{col}_Activity(%)"] = (sig / mvc) * 100
                        except ValueError as ve:
                            QMessageBox.warning(self, "MVC計算エラー", f"{col}: {ve}")
                    # --- グラフ保存 ---
                    if self.save_plot_cb.isChecked():
                        x_column = self.xaxis_combo.currentText()
                        x_data = filtered_df[x_column].values if x_column in filtered_df.columns else filtered_df["Time"].values
                        plt.figure(figsize=(8, 3))
                        plt.plot(x_data, sig, label=f"{col} / mV")
                        if mvc is not None:
                            plt.axhline(mvc, linestyle='--', label="MVC / mV")
                        plt.xlabel(f"{x_column} / s" if x_column == "Time" else x_column)
                        plt.ylabel(f"{col} / mV")
                        if self.graph_title_input.text().strip():
                            plt.title(self.graph_title_input.text().strip())
                        if self.legend_cb.isChecked():
                            plt.legend(frameon=False)
                        plt.grid(False)
                        plt.tight_layout()
                        plot_path = os.path.join(out_dir, f"{output_name}_{col}_plot.png")
                        plt.savefig(plot_path)
                        plt.close()
                # --- MVC値CSV出力 ---
                if self.mvc_cb.isChecked() and len(mvc_results) > 0:
                    mvc_df = pd.DataFrame(list(mvc_results.items()), columns=['Channel', 'MVC / mV'])
                    mvc_df = mvc_df.sort_values("Channel")
                    mvc_df.to_csv(os.path.join(out_dir, f"{output_name}_mvc.csv"), index=False)
                # --- CSV出力 ---
                out_path = os.path.join(out_dir, f"{output_name}.csv")
                filtered_df.to_csv(out_path, index=False)
            except Exception as e:
                QMessageBox.warning(self, "処理エラー", f"{file_path} の処理中にエラーが発生:\n{e}")
        QMessageBox.information(self, "完了", "すべてのファイルの処理が完了しました。")

# ===========================
# 実行部
# ===========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = CSVFilterGUI()
    gui.show()
    sys.exit(app.exec_())
