# emg_trigger_gui.py
# 完全統合版 + 修正版：ANCプレビュー & 時間抽出対応、プレビュー更新対応

import os
import sys
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea, QCheckBox
)
from PyQt5.QtCore import Qt

# ========================
# トリガ検出（ANCファイル）
# ========================
def find_trigger_times(anc_path, time_col=0, switch_col=1, threshold=10000, delay=0.5, header=7):
    # header: CSV上部の行数をスキップ
    df = pd.read_csv(anc_path, skiprows=header, header=None, sep=None, engine='python')
    t = df.iloc[:, time_col].reset_index(drop=True)
    s = df.iloc[:, switch_col].reset_index(drop=True)
    s_before = s.shift(1)
    idxs = np.where((s_before >= threshold) & (s < threshold))[0]
    if len(idxs) == 0:
        raise RuntimeError(f"トリガが見つかりません: {os.path.basename(anc_path)}")
    trigger_index = idxs[-1]
    trigger_time = t.iloc[trigger_index] + delay
    return trigger_time, trigger_index

# ========================
# EMGファイル処理（Time列をトリガ基準に）
# ========================
def process_emg_with_trigger(
        emg_path, anc_path,
        fs, header_rows, colname_str, delcol_str, output_dir,
        anc_time_col, anc_switch_col, anc_thresh, anc_delay, anc_header,
        round_time=False
    ):
    # 1) トリガ時刻検出
    trigger_time, trigger_idx = find_trigger_times(
        anc_path, anc_time_col, anc_switch_col, anc_thresh, anc_delay, anc_header
    )
    fname = os.path.splitext(os.path.basename(emg_path))[0]

    # 2) EMGデータ読み込み（ヘッダー行だけ skiprows で飛ばす）
    #    → 以降、df.index=0 は「CSVヘッダー除去後の一行目」
    df = pd.read_csv(emg_path, skiprows=header_rows, header=None)

    # 3) （不要）トリガ前行除去はしない
    #    df = df.iloc[trigger_idx:].reset_index(drop=True)

    # 4) 列名付け・削除列処理は従来どおり
    n_cols = df.shape[1]
    user_cols = [c.strip() for c in colname_str.replace("，",",").split(",") if c.strip()]
    if user_cols:
        auto_names = [str(i) for i in range(1, n_cols+1)]
        col_names = (user_cols + auto_names)[:n_cols]
    else:
        col_names = [str(i) for i in range(1, n_cols+1)]
    df.columns = col_names

    for c in [c.strip() for c in delcol_str.replace("，",",").split(",") if c.strip()]:
        if c in df.columns:
            df.drop(columns=c, inplace=True)
        else:
            try:
                idx = int(c)
                df.drop(df.columns[idx-1], axis=1, inplace=True)
            except:
                pass

    # 5) Time列を挿入
    #    index=0 の行に trigger_time, index=1 に trigger_time+1/fs … が入る
    time_series = trigger_time + np.arange(len(df)) / fs
    if round_time:
        time_series = np.round(time_series, 3)
    df.insert(0, 'Time', time_series)

    # 6) 保存
    os.makedirs(output_dir, exist_ok=True)
    out_path = os.path.join(output_dir, fname + '_trigger_aligned.csv')
    df.to_csv(out_path, index=False)

    return trigger_time, out_path

# ========================
# GUIクラス
# ========================
class SynchronizationGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EMG-ANC同期ツール（トリガ時刻基準）")
        self.resize(950, 960)
        self.build_ui()

    def build_ui(self):
        # スクロール対応
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QVBoxLayout(inner)

        # --- CSVファイル選択 ---
        csv_group = QGroupBox("EMG CSVファイル")
        csv_layout = QVBoxLayout(csv_group)
        self.csv_path_edit = QLineEdit()
        self.csv_path_edit.setReadOnly(True)
        csv_btn = QPushButton("CSVファイル選択（複数可）")
        csv_btn.clicked.connect(self.select_csvs)
        csv_folder_btn = QPushButton("CSVフォルダ選択")
        csv_folder_btn.clicked.connect(self.select_csv_folder)
        csv_clear_btn = QPushButton("選択解除")
        csv_clear_btn.clicked.connect(lambda: self.csv_path_edit.setText(""))
        csv_layout.addWidget(csv_btn)
        csv_layout.addWidget(csv_folder_btn)
        csv_layout.addWidget(csv_clear_btn)
        csv_layout.addWidget(QLabel("選択されたCSVファイル:"))
        csv_layout.addWidget(self.csv_path_edit)
        layout.addWidget(csv_group)

        # --- ANCファイル選択 ---
        anc_group = QGroupBox("ANCファイル")
        anc_layout = QVBoxLayout(anc_group)
        self.anc_path_edit = QLineEdit()
        self.anc_path_edit.setReadOnly(True)
        anc_btn = QPushButton("ANCファイル選択（複数可）")
        anc_btn.clicked.connect(self.select_ancs)
        anc_folder_btn = QPushButton("ANCフォルダ選択")
        anc_folder_btn.clicked.connect(self.select_anc_folder)
        anc_clear_btn = QPushButton("選択解除")
        anc_clear_btn.clicked.connect(lambda: self.anc_path_edit.setText(""))
        anc_layout.addWidget(anc_btn)
        anc_layout.addWidget(anc_folder_btn)
        anc_layout.addWidget(anc_clear_btn)
        anc_layout.addWidget(QLabel("選択されたANCファイル:"))
        anc_layout.addWidget(self.anc_path_edit)
        layout.addWidget(anc_group)

        # --- 出力フォルダ ---
        output_group = QGroupBox("出力フォルダ")
        output_layout = QHBoxLayout(output_group)
        self.output_dir_edit = QLineEdit()
        output_btn = QPushButton("選択")
        output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_dir_edit)
        output_layout.addWidget(output_btn)
        layout.addWidget(output_group)

        # --- パラメータ設定 ---
        param_group = QGroupBox("パラメータ設定")
        param_layout = QVBoxLayout(param_group)
        # --- 丸めオプション ---
        self.round_checkbox = QCheckBox("検出時間を丸める（小数点第4位を四捨五入）")
        self.round_checkbox.setChecked(True)
        param_layout.addWidget(self.round_checkbox)
        # サンプリング周波数
        self.fs_edit = QLineEdit("1000")
        param_layout.addWidget(QLabel("サンプリング周波数 [Hz]:"))
        param_layout.addWidget(self.fs_edit)
        # CSVヘッダー行数（スキップ行数）
        self.header_edit = QLineEdit("10")
        param_layout.addWidget(QLabel("CSV ヘッダー行数（スキップ数）:"))
        param_layout.addWidget(self.header_edit)
        # 列名・削除列
        self.colname_edit = QLineEdit()
        param_layout.addWidget(QLabel("列名（カンマ区切り）:"))
        param_layout.addWidget(self.colname_edit)
        self.delcol_edit = QLineEdit()
        param_layout.addWidget(QLabel("削除する列（カンマ区切り, 名前/番号）:"))
        param_layout.addWidget(self.delcol_edit)
        # ANC設定
        self.anc_time_col_edit = QLineEdit("0")
        self.anc_switch_col_edit = QLineEdit("1")
        self.anc_thresh_edit = QLineEdit("10000")
        self.anc_delay_edit = QLineEdit("0.5")
        self.anc_header_edit = QLineEdit("11")
        param_layout.addWidget(QLabel("ANC 時間列:"))
        param_layout.addWidget(self.anc_time_col_edit)
        param_layout.addWidget(QLabel("ANC 同期列:"))
        param_layout.addWidget(self.anc_switch_col_edit)
        param_layout.addWidget(QLabel("ANC 閾値:"))
        param_layout.addWidget(self.anc_thresh_edit)
        param_layout.addWidget(QLabel("ANC 遅延 [秒]:"))
        param_layout.addWidget(self.anc_delay_edit)
        param_layout.addWidget(QLabel("ANC ヘッダー行数（スキップ数）:"))
        param_layout.addWidget(self.anc_header_edit)
        layout.addWidget(param_group)

        # --- プレビュー: CSV, ANC ---
        csv_preview_grp = QGroupBox("CSVプレビュー（先頭10行）")
        vp1 = QVBoxLayout(csv_preview_grp)
        self.csv_preview = QTextEdit()
        self.csv_preview.setReadOnly(True)
        vp1.addWidget(self.csv_preview)
        layout.addWidget(csv_preview_grp)

        anc_preview_grp = QGroupBox("ANCプレビュー（先頭10行）")
        vp2 = QVBoxLayout(anc_preview_grp)
        self.anc_preview = QTextEdit()
        self.anc_preview.setReadOnly(True)
        vp2.addWidget(self.anc_preview)
        layout.addWidget(anc_preview_grp)

        # --- トリガ検出ログ ---
        log_grp = QGroupBox("トリガ検出ログ")
        vl = QVBoxLayout(log_grp)
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        vl.addWidget(self.log_edit)
        layout.addWidget(log_grp)

        # --- 実行ボタン ---
        run_btn = QPushButton("処理実行")
        run_btn.setStyleSheet("""
            QPushButton { background-color: #4CAF50; color: white; border-radius: 12px; padding: 10px 24px; font-size: 16px; font-weight: bold; border: none;} 
            QPushButton:hover { background-color: #45a049;} 
            QPushButton:pressed { background-color: #357a38;} """)
        run_btn.clicked.connect(self.run_processing)
        layout.addWidget(run_btn)

        scroll.setWidget(inner)
        outer = QVBoxLayout(self)
        outer.addWidget(scroll)
        self.setLayout(outer)

        # --- シグナル設定: プレビュー & ハイライト ---
        for w in [self.csv_path_edit, self.header_edit]:
            w.textChanged.connect(self.update_previews)
        for w in [self.anc_path_edit, self.anc_header_edit]:
            w.textChanged.connect(self.update_previews)
        for w in [self.csv_path_edit, self.anc_path_edit, self.output_dir_edit]:
            w.textChanged.connect(self.update_required_highlight)
        self.update_required_highlight()
        self.update_previews()

    def select_csvs(self):
        files, _ = QFileDialog.getOpenFileNames(self, "CSVファイル選択", "", "CSV Files (*.csv)")
        if files:
            self.csv_path_edit.setText(";".join(files))

    def select_csv_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "CSVフォルダ選択")
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith('.csv')]
            self.csv_path_edit.setText(";".join(files))

    def select_ancs(self):
        files, _ = QFileDialog.getOpenFileNames(self, "ANCファイル選択", "", "ANC Files (*.anc *.csv)")
        if files:
            self.anc_path_edit.setText(";".join(files))

    def select_anc_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "ANCフォルダ選択")
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(('.anc','.csv'))]
            self.anc_path_edit.setText(";".join(files))

    def select_output_dir(self):
        d = QFileDialog.getExistingDirectory(self, "出力先フォルダ")
        if d:
            self.output_dir_edit.setText(d)

    def update_required_highlight(self):
        for w in [self.csv_path_edit, self.anc_path_edit, self.output_dir_edit]:
            if not w.text().strip(): w.setStyleSheet("background-color: #ff5555;")
            else: w.setStyleSheet("")

    def update_previews(self):
        # CSVプレビュー
        try:
            csv_file = self.csv_path_edit.text().split(';')[0]
            hdr = int(self.header_edit.text()) if self.header_edit.text().isdigit() else 0
            if os.path.isfile(csv_file):
                df = pd.read_csv(csv_file, skiprows=hdr, nrows=10, header=None)
                self.csv_preview.setPlainText(df.to_csv(index=False, header=False))
            else:
                self.csv_preview.setPlainText("未選択または不正なCSV")
        except Exception as e:
            self.csv_preview.setPlainText(f"CSV読込エラー: {e}")
        # ANCプレビュー
        try:
            anc_file = self.anc_path_edit.text().split(';')[0]
            hdr2 = int(self.anc_header_edit.text()) if self.anc_header_edit.text().isdigit() else 0
            if os.path.isfile(anc_file):
                df2 = pd.read_csv(anc_file, skiprows=hdr2, nrows=10, header=None)
                self.anc_preview.setPlainText(df2.to_csv(index=False, header=False))
            else:
                self.anc_preview.setPlainText("未選択または不正なANC")
        except Exception as e:
            self.anc_preview.setPlainText(f"ANC読込エラー: {e}")

    def run_processing(self):
        self.log_edit.clear()
        csv_paths = [p for p in self.csv_path_edit.text().split(';') if p]
        anc_paths = [p for p in self.anc_path_edit.text().split(';') if p]
        anc_dict = {os.path.splitext(os.path.basename(p))[0]: p for p in anc_paths}
        fs = int(self.fs_edit.text())
        hdr = int(self.header_edit.text())
        colnames = self.colname_edit.text()
        delcols = self.delcol_edit.text()
        anc_time = int(self.anc_time_col_edit.text())
        anc_sync = int(self.anc_switch_col_edit.text())
        anc_thresh = float(self.anc_thresh_edit.text())
        anc_delay = float(self.anc_delay_edit.text())
        anc_hdr = int(self.anc_header_edit.text())
        outdir = self.output_dir_edit.text()
        for emg in csv_paths:
            name = os.path.splitext(os.path.basename(emg))[0]
            if name in anc_dict:
                try:
                    tr_time, outp = process_emg_with_trigger(emg,
                        anc_dict[name], fs, hdr, colnames, delcols, outdir,
                        anc_time, anc_sync, anc_thresh, anc_delay, anc_hdr, round_time=self.round_checkbox.isChecked())
                    self.log_edit.append(f"{name}: トリガ時刻={tr_time:.3f}s 保存={outp}")
                except Exception as e:
                    self.log_edit.append(f"{name}: 処理失敗: {e}")
            else:
                self.log_edit.append(f"{name}: 対応するANCファイルなし")
        QMessageBox.information(self, "完了", "全処理完了")

# ========================
# 実行
# ========================
if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = SynchronizationGUI()
    win.show()
    sys.exit(app.exec_())
