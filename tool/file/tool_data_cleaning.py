# === 必要なライブラリのインストールとインポート ===
import sys
import os
import re
import pandas as pd
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QLineEdit,
    QPushButton, QFileDialog, QTextEdit, QMessageBox, QCheckBox, QScrollArea
)

class DataCleaningGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CSV/Excel 整形ツール - 多機能対応")
        self.resize(900, 950)

        # --- メインウィジェットとレイアウト ---
        main_widget = QWidget()
        self.layout = QVBoxLayout(main_widget)

        # ファイル選択と解除
        self.file_label = QLabel("ファイル/フォルダ未選択")
        self.file_btn = QPushButton("CSV/Excelファイル または フォルダを選択")
        self.file_btn.clicked.connect(self.load_file_or_folder)
        self.clear_btn = QPushButton("選択ファイル/フォルダを解除")
        self.clear_btn.clicked.connect(self.clear_selection)

        # 出力先設定
        self.output_label = QLabel("出力先未選択")
        self.output_btn = QPushButton("出力先フォルダを選択")
        self.output_btn.clicked.connect(self.select_output_folder)

        # プレビュー
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(150)

        # 優先：行列範囲削除
        self.range_row_label = QLabel("行範囲削除（例: 0-7）")
        self.range_row_input = QLineEdit()
        self.range_row_input.textChanged.connect(self.update_preview)
        self.range_col_label = QLabel("列範囲削除（例: 1-3）")
        self.range_col_input = QLineEdit()
        self.range_col_input.textChanged.connect(self.update_preview)

        # 行挿入
        self.insert_check = QCheckBox("新しい行を挿入する")
        self.insert_check.stateChanged.connect(self.update_preview)
        self.insert_input = QLineEdit()
        self.insert_input.setPlaceholderText("例: A,B,C")
        self.insert_input.textChanged.connect(self.update_preview)
        self.insert_position = QLineEdit("1")
        self.insert_position.setPlaceholderText("挿入先の行番号 (1スタート)")
        self.insert_position.textChanged.connect(self.update_preview)

        # 指定行・列削除
        self.remove_row_check = QCheckBox("指定行を削除（1スタート, カンマ区切り）")
        self.remove_row_check.stateChanged.connect(self.update_preview)
        self.remove_row_input = QLineEdit()
        self.remove_row_input.textChanged.connect(self.update_preview)
        self.remove_col_check = QCheckBox("指定列を削除（列名または番号）")
        self.remove_col_check.stateChanged.connect(self.update_preview)
        self.remove_col_input = QLineEdit()
        self.remove_col_input.textChanged.connect(self.update_preview)

        # 行列変換
        self.transpose_check = QCheckBox("行と列を入れ替える")
        self.transpose_check.stateChanged.connect(self.update_preview)

        # 空白除去
        self.strip_check = QCheckBox("全列の前後空白を除去")
        self.strip_check.stateChanged.connect(self.update_preview)

        # 大文字・小文字
        self.upper_check = QCheckBox("すべて大文字に")
        self.upper_check.stateChanged.connect(self.update_preview)
        self.lower_check = QCheckBox("すべて小文字に")
        self.lower_check.stateChanged.connect(self.update_preview)

        # 全角⇔半角
        self.z2h_check = QCheckBox("全角→半角（記号除外）")
        self.z2h_check.stateChanged.connect(self.update_preview)
        self.h2z_check = QCheckBox("半角→全角（記号除外）")
        self.h2z_check.stateChanged.connect(self.update_preview)

        # 重複・空削除
        self.dropna_check = QCheckBox("空の行/列を削除")
        self.dropna_check.stateChanged.connect(self.update_preview)
        self.dup_check = QCheckBox("重複行を削除")
        self.dup_check.stateChanged.connect(self.update_preview)

        # 実行ボタン
        self.run_btn = QPushButton("すべて処理実行")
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
        self.run_btn.clicked.connect(self.run_all_processing)

        # --- レイアウトに追加 ---
        self.layout.addWidget(self.file_btn)
        self.layout.addWidget(self.clear_btn)
        self.layout.addWidget(self.file_label)
        self.layout.addWidget(self.output_btn)
        self.layout.addWidget(self.output_label)
        self.layout.addWidget(QLabel("ファイルプレビュー:"))
        self.layout.addWidget(self.preview)

        self.layout.addWidget(self.range_row_label)
        self.layout.addWidget(self.range_row_input)
        self.layout.addWidget(self.range_col_label)
        self.layout.addWidget(self.range_col_input)

        self.layout.addWidget(self.insert_check)
        self.layout.addWidget(QLabel("新しい行の内容 (カンマ区切り):"))
        self.layout.addWidget(self.insert_input)
        self.layout.addWidget(QLabel("挿入位置 (1から):"))
        self.layout.addWidget(self.insert_position)

        self.layout.addWidget(self.remove_row_check)
        self.layout.addWidget(self.remove_row_input)
        self.layout.addWidget(self.remove_col_check)
        self.layout.addWidget(self.remove_col_input)

        self.layout.addWidget(self.transpose_check)
        self.layout.addWidget(self.strip_check)
        self.layout.addWidget(self.upper_check)
        self.layout.addWidget(self.lower_check)
        self.layout.addWidget(self.z2h_check)
        self.layout.addWidget(self.h2z_check)
        self.layout.addWidget(self.dropna_check)
        self.layout.addWidget(self.dup_check)

        self.layout.addWidget(self.run_btn)

        # --- QScrollAreaで全体を包む ---
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(main_widget)

        scroll_layout = QVBoxLayout(self)
        scroll_layout.addWidget(scroll)
        self.setLayout(scroll_layout)

        self.paths = []
        self.output_dir = ""
        self.update_required_highlight()

    def update_required_highlight(self):
        # ファイル/フォルダ
        if not self.paths:
            self.file_btn.setStyleSheet("background-color: #ff5555;")
            self.file_label.setStyleSheet("background-color: #ffcccc;")
        else:
            self.file_btn.setStyleSheet("")
            self.file_label.setStyleSheet("")
        # 出力フォルダ
        if not self.output_dir:
            self.output_btn.setStyleSheet("background-color: #ff5555;")
            self.output_label.setStyleSheet("background-color: #ffcccc;")
        else:
            self.output_btn.setStyleSheet("")
            self.output_label.setStyleSheet("")

    def load_file_or_folder(self):
        files, _ = QFileDialog.getOpenFileNames(self, "CSV/Excelファイルを選択", "", "CSV/Excel Files (*.csv *.xls *.xlsx)")
        if files:
            self.paths = files
        else:
            folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
            if folder:
                self.paths = [os.path.join(folder, f) for f in os.listdir(folder)
                              if f.lower().endswith((".csv", ".xls", ".xlsx"))]
        self.file_label.setText(f"選択件数: {len(self.paths)} ファイル")
        self.update_preview()
        self.update_required_highlight()

    def clear_selection(self):
        self.paths = []
        self.file_label.setText("ファイル/フォルダ未選択")
        self.preview.clear()
        self.update_required_highlight()

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "出力先フォルダを選択")
        if folder:
            self.output_dir = folder
            self.output_label.setText(folder)
        self.update_required_highlight()

    def update_preview(self):
        if not self.paths:
            return
        try:
            df = self.load_dataframe(self.paths[0])
            df = self.apply_cleaning_to_df(df)
            self.preview.setText(df.head(10).to_string(index=False))
        except Exception as e:
            self.preview.setText(f"プレビューエラー: {e}")

    def load_dataframe(self, path):
        try:
            if path.lower().endswith(".csv"):
                try:
                    return pd.read_csv(path, encoding='utf-8-sig', engine='python')
                except UnicodeDecodeError:
                    return pd.read_csv(path, encoding='shift_jis', engine='python')
            elif path.lower().endswith(".xls"):
                return pd.read_excel(path, engine='xlrd')
            elif path.lower().endswith(".xlsx"):
                return pd.read_excel(path, engine='openpyxl')
        except Exception as e:
            raise Exception(f"読み込みエラー: {e}")

    def run_all_processing(self):
        self.update_required_highlight()
        if not self.paths or not self.output_dir:
            QMessageBox.warning(self, "警告", "ファイルと出力先フォルダを選択してください。")
            return
        for path in self.paths:
            try:
                df = self.load_dataframe(path)
                df = self.apply_cleaning_to_df(df)
                name = os.path.basename(path)
                out_path = os.path.join(self.output_dir, name)
                if out_path.endswith(".csv"):
                    df.to_csv(out_path, index=False)
                else:
                    df.to_excel(out_path, index=False)
            except Exception as e:
                QMessageBox.critical(self, "処理失敗", f"{os.path.basename(path)} の処理中にエラー: {e}")
        QMessageBox.information(self, "完了", "すべてのファイルの処理が完了しました。")

    def apply_cleaning_to_df(self, df):
        try:
            # 行の範囲 or 個別指定
            row_range = self.range_row_input.text().strip()
            if row_range:
                if '-' in row_range:
                    start, end = map(int, row_range.split('-'))
                    df = df.drop(index=range(start, end+1))
                else:
                    indices = [int(i.strip()) for i in row_range.split(',') if i.strip().isdigit()]
                    df = df.drop(index=indices)

            # 列の範囲 or 個別指定
            col_range = self.range_col_input.text().strip()
            if col_range:
                if '-' in col_range:
                    start, end = map(int, col_range.split('-'))
                    df.drop(df.columns[start:end+1], axis=1, inplace=True)
                else:
                    indices = [int(i.strip()) for i in col_range.split(',') if i.strip().isdigit()]
                    df.drop(df.columns[indices], axis=1, inplace=True)

            if self.insert_check.isChecked():
                new_row = [x.strip() for x in self.insert_input.text().split(",")]
                insert_at = int(self.insert_position.text()) - 1
                if len(new_row) != len(df.columns):
                    raise ValueError(f"列数が一致しません（必要: {len(df.columns)}列）")
                new_df = pd.DataFrame([new_row], columns=df.columns)
                df = pd.concat([df.iloc[:insert_at], new_df, df.iloc[insert_at:]], ignore_index=True)

            if self.remove_row_check.isChecked():
                rows = [int(i)-1 for i in self.remove_row_input.text().split(',') if i.strip().isdigit()]
                df = df.drop(index=rows)

            if self.remove_col_check.isChecked():
                cols = [i.strip() for i in self.remove_col_input.text().split(',')]
                df = df.drop(columns=cols, errors='ignore')

            if self.transpose_check.isChecked():
                df = df.transpose()

            if self.strip_check.isChecked():
                df = df.applymap(lambda x: x.strip() if isinstance(x, str) else x)

            if self.upper_check.isChecked():
                df = df.applymap(lambda x: x.upper() if isinstance(x, str) else x)

            if self.lower_check.isChecked():
                df = df.applymap(lambda x: x.lower() if isinstance(x, str) else x)

            if self.z2h_check.isChecked():
                import jaconv
                df = df.applymap(lambda x: jaconv.z2h(x, kana=False, ascii=True, digit=True) if isinstance(x, str) else x)

            if self.h2z_check.isChecked():
                import jaconv
                df = df.applymap(lambda x: jaconv.h2z(x, kana=False, ascii=True, digit=True) if isinstance(x, str) else x)

            if self.dropna_check.isChecked():
                df.dropna(axis=0, how='all', inplace=True)
                df.dropna(axis=1, how='all', inplace=True)

            if self.dup_check.isChecked():
                df.drop_duplicates(inplace=True)

        except Exception as e:
            raise e
        return df

# === アプリ起動 ===
if __name__ == "__main__":
    app = QApplication(sys.argv)
    tool = DataCleaningGUI()
    tool.show()
    sys.exit(app.exec_())