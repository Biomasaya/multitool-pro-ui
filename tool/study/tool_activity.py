import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import platform
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel,
    QLineEdit, QPushButton, QTextEdit, QFileDialog, QMessageBox, QScrollArea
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

def process_emg(file_path, output_dir, header_rows, colname_str, delcol_str, aspect_ratio_str, mvc_list, label_fontsize=20, tick_fontsize=18, legend_fontsize=18):
    fname = os.path.splitext(os.path.basename(file_path))[0]
    out_dir = os.path.join(output_dir, fname)
    os.makedirs(out_dir, exist_ok=True)

    df = pd.read_csv(file_path, skiprows=header_rows, header=None)
    n_cols = df.shape[1]
    # 列名付与
    user_cols = [c.strip() for c in colname_str.replace("，", ",").split(",") if c.strip()]
    if not user_cols:
        col_names = [str(i) for i in range(1, n_cols + 1)]
    else:
        auto_names = [str(i) for i in range(1, n_cols + 1)]
        col_names = (user_cols + auto_names)[:n_cols]
    df.columns = col_names
    # 削除列（Time列は消さないよう注意）
    del_cols = [c.strip() for c in delcol_str.replace("，", ",").split(",") if c.strip()]
    if del_cols:
        to_drop = []
        for c in del_cols:
            if c in df.columns and c != 'Time':
                to_drop.append(c)
            elif c == 'Time':
                continue  # Time列は削除不可
            else:
                try:
                    idx = int(c)
                    col_candidate = df.columns[idx-1]
                    if col_candidate != 'Time':
                        to_drop.append(col_candidate)
                except:
                    continue
        df = df.drop(columns=to_drop)
    # 必ずTime列が残っている想定
    if 'Time' not in df.columns:
        QMessageBox.critical(None, "エラー", "Time列が存在しません。")
        return

    data_cols = [col for col in df.columns if col != 'Time']
    activity_df = pd.DataFrame()
    activity_df['Time'] = df['Time']
    for i, col in enumerate(data_cols):
        mvc = mvc_list[i]
        if mvc == 0:
            activity_df[col] = np.nan
        else:
            activity_df[col] = df[col] / mvc

    activity_df.to_csv(os.path.join(out_dir, 'muscle_activity.csv'), index=False)

    aspect = parse_aspect_ratio(aspect_ratio_str)
    # 全体グラフ
    plt.figure(figsize=aspect)
    for col in data_cols:
        plt.plot(activity_df['Time'], activity_df[col], label=f'{col}')
    plt.xlabel('Time / s', fontsize=label_fontsize)
    plt.ylabel('筋活動度', fontsize=label_fontsize)
    plt.xlim(activity_df['Time'].iloc[0], activity_df['Time'].iloc[-1])
    plt.tick_params(axis='both', labelsize=tick_fontsize)
    plt.tight_layout()
    plt.legend(frameon=False, bbox_to_anchor=(1.01, 1), loc='upper left', fontsize=legend_fontsize)
    plt.savefig(os.path.join(out_dir, 'all_channels_muscle_activity.png'), dpi=300, bbox_inches='tight')
    plt.close()

    # 列ごとに個別画像
    for col in data_cols:
        plt.figure(figsize=aspect)
        plt.plot(activity_df['Time'], activity_df[col])
        plt.xlabel('Time / s', fontsize=label_fontsize)
        plt.ylabel('筋活動度', fontsize=label_fontsize)
        plt.xlim(activity_df['Time'].iloc[0], activity_df['Time'].iloc[-1])
        plt.tick_params(axis='both', labelsize=tick_fontsize)
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f'{col}_muscle_activity.png'), dpi=300)
        plt.close()

class ActivityGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("筋活動度算出ツール")
        self.resize(820, 600)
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

        # --- パラメータ ---
        param_group = QGroupBox("解析パラメータ設定")
        param_layout = QVBoxLayout(param_group)
        self.header_rows_edit = QLineEdit("1")
        row0 = QHBoxLayout()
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

        # --- MVC値入力欄 ---
        mvc_group = QGroupBox("最大等尺性収縮時(MVC)値 / mV（カンマ区切りで列数と一致必須）")
        mvc_layout = QHBoxLayout(mvc_group)
        self.mvc_edit = QLineEdit()
        mvc_layout.addWidget(self.mvc_edit)
        main_layout.addWidget(mvc_group)

        self.file_path_edit.textChanged.connect(self.update_required_highlight)
        self.output_dir_edit.textChanged.connect(self.update_required_highlight)
        self.mvc_edit.textChanged.connect(self.update_required_highlight)
        # 初回チェック
        self.update_required_highlight()

        # --- グラフ縦横比 ---
        aspect_group = QGroupBox("グラフ縦横比 (例: 1:1 や 4:3)")
        aspect_layout = QHBoxLayout(aspect_group)
        self.aspect_ratio_edit = QLineEdit("1:1")
        aspect_layout.addWidget(self.aspect_ratio_edit)
        main_layout.addWidget(aspect_group)

        # --- フォントサイズ設定 ---
        font_group = QGroupBox("グラフのフォントサイズ設定")
        font_layout = QHBoxLayout(font_group)
        self.label_fontsize_edit = QLineEdit("20")
        self.tick_fontsize_edit = QLineEdit("18")
        self.legend_fontsize_edit = QLineEdit("18")
        font_layout.addWidget(QLabel("軸ラベル:"))
        font_layout.addWidget(self.label_fontsize_edit)
        font_layout.addWidget(QLabel("軸メモリ:"))
        font_layout.addWidget(self.tick_fontsize_edit)
        font_layout.addWidget(QLabel("凡例:"))
        font_layout.addWidget(self.legend_fontsize_edit)
        main_layout.addWidget(font_group)

        # --- プレビュー ---
        preview_group = QGroupBox("ファイル上部プレビュー（10行）")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_edit = QTextEdit()
        self.preview_edit.setReadOnly(True)
        preview_layout.addWidget(self.preview_edit)
        main_layout.addWidget(preview_group)

        # --- 実行ボタン ---
        run_btn = QPushButton("筋活動度算出")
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
        self.update_preview()

    def update_required_highlight(self):
        # ファイル選択チェック
        file_ok = bool(self.file_path_edit.text().strip())
        if not file_ok:
            self.file_path_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_path_edit.setStyleSheet("")

        # 出力フォルダチェック
        output_ok = bool(self.output_dir_edit.text().strip())
        if not output_ok:
            self.output_dir_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_dir_edit.setStyleSheet("")

        # MVC値チェック
        mvc_ok = bool(self.mvc_edit.text().strip())
        if not mvc_ok:
            self.mvc_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.mvc_edit.setStyleSheet("")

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
            df = pd.read_csv(file, skiprows=header_rows, header=None, nrows=10)
            n_cols = df.shape[1]
            user_cols = [c.strip() for c in self.colname_edit.text().replace("，", ",").split(",") if c.strip()]
            if not user_cols:
                col_names = [str(i) for i in range(1, n_cols + 1)]
            else:
                auto_names = [str(i) for i in range(1, n_cols + 1)]
                col_names = (user_cols + auto_names)[:n_cols]
            df.columns = col_names
            del_cols = [c.strip() for c in self.delcol_edit.text().replace("，", ",").split(",") if c.strip()]
            if del_cols:
                to_drop = []
                for c in del_cols:
                    if c in df.columns and c != 'Time':
                        to_drop.append(c)
                    elif c == 'Time':
                        continue
                    else:
                        try:
                            idx = int(c)
                            col_candidate = df.columns[idx-1]
                            if col_candidate != 'Time':
                                to_drop.append(col_candidate)
                        except:
                            continue
                df = df.drop(columns=to_drop)
            preview_str = df.head(10).to_csv(index=False)
        except Exception as e:
            preview_str = f"読み込みエラー：{e}"
        self.preview_edit.setPlainText(preview_str)

    def run_processing(self):
        output_dir = self.output_dir_edit.text()
        mode = self.selected_mode
        try:
            header_rows = int(self.header_rows_edit.text())
        except Exception:
            QMessageBox.critical(self, "エラー", "パラメータが不正です。数値で入力してください。")
            return
        if not self.file_path_edit.text() or not output_dir:
            QMessageBox.critical(self, "エラー", "入力ファイル（またはフォルダ）と出力先フォルダを指定してください。")
            return

        # 先頭ファイルで列数決定
        if mode == "files":
            file_list = self.file_path_edit.text().split(";")
            first_file = file_list[0]
        elif mode == "folder":
            folder = self.file_path_edit.text()
            file_list = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
            if not file_list:
                QMessageBox.warning(self, "警告", "対象ファイルが見つかりません。")
                return
            first_file = file_list[0]
        else:
            file_list = []
            first_file = ""

        if not os.path.isfile(first_file):
            QMessageBox.critical(self, "エラー", "最初のCSVファイルが存在しません。")
            return
        try:
            header_rows = int(self.header_rows_edit.text())
            df_check = pd.read_csv(first_file, skiprows=header_rows, header=None)
            col_count = df_check.shape[1]
            user_cols = [c.strip() for c in self.colname_edit.text().replace("，", ",").split(",") if c.strip()]
            if not user_cols:
                col_names = [str(i) for i in range(1, col_count + 1)]
            else:
                auto_names = [str(i) for i in range(1, col_count + 1)]
                col_names = (user_cols + auto_names)[:col_count]
            df_check.columns = col_names
            del_cols = [c.strip() for c in self.delcol_edit.text().replace("，", ",").split(",") if c.strip()]
            if del_cols:
                to_drop = []
                for c in del_cols:
                    if c in df_check.columns and c != 'Time':
                        to_drop.append(c)
                    elif c == 'Time':
                        continue
                    else:
                        try:
                            idx = int(c)
                            col_candidate = df_check.columns[idx-1]
                            if col_candidate != 'Time':
                                to_drop.append(col_candidate)
                        except:
                            continue
                df_check = df_check.drop(columns=to_drop)
            # Time列の存在チェック
            if 'Time' not in df_check.columns:
                QMessageBox.critical(self, "エラー", "Time列が存在しません。")
                return
            n_data_cols = len([c for c in df_check.columns if c != 'Time'])
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"CSV読み込みエラー: {e}")
            return

        mvc_str = self.mvc_edit.text()
        if mvc_str.strip() == "":
            QMessageBox.critical(self, "エラー", "最大等尺性収縮時(MVC)値をカンマ区切りで全列分入力してください。")
            return
        try:
            mvc_list = [float(x.strip()) for x in mvc_str.replace("，", ",").split(",")]
        except Exception:
            QMessageBox.critical(self, "エラー", "MVC値の入力が不正です。カンマ区切りで数値を入力してください。")
            return
        if len(mvc_list) != n_data_cols:
            diff = len(mvc_list) - n_data_cols
            if diff > 0:
                msg = (f"MVC値の数がデータ列数({n_data_cols})より{diff}個多いです。\n"
                       f"MVC値の入力数: {len(mvc_list)} 列, データ列数: {n_data_cols} 列")
            elif diff < 0:
                msg = (f"MVC値の数がデータ列数({n_data_cols})より{-diff}個少ないです。\n"
                       f"MVC値の入力数: {len(mvc_list)} 列, データ列数: {n_data_cols} 列")
            else:
                msg = (f"MVC値の数がデータ列数({n_data_cols})と一致しません。")
            QMessageBox.critical(self, "エラー", msg)
            return

        # フォントサイズ取得
        try:
            label_fontsize = int(self.label_fontsize_edit.text())
        except:
            label_fontsize = 20
        try:
            tick_fontsize = int(self.tick_fontsize_edit.text())
        except:
            tick_fontsize = 18
        try:
            legend_fontsize = int(self.legend_fontsize_edit.text())
        except:
            legend_fontsize = 18

        try:
            for file_path in file_list:
                process_emg(
                    file_path, output_dir, header_rows,
                    self.colname_edit.text(), self.delcol_edit.text(), self.aspect_ratio_edit.text(),
                    mvc_list=mvc_list,
                    label_fontsize=label_fontsize, tick_fontsize=tick_fontsize, legend_fontsize=legend_fontsize
                )
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load("sound/level_up.mp3")
            pygame.mixer.music.play()
            QMessageBox.information(self, "完了", f"すべての処理が完了しました！\n{len(file_list)}ファイル")
        except Exception as e:
            QMessageBox.critical(self, "エラー", f"処理中にエラーが発生しました:\n{e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ActivityGUI()
    win.show()
    sys.exit(app.exec_())
