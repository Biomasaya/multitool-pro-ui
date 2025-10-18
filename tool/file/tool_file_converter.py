import sys
import os
import pandas as pd
from PyQt5 import QtWidgets, QtCore

class FileConverterGUI(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("ファイル変換ツール（.csv/.xls/.xlsx/.trc/.sto/.mot対応）")
        self.resize(1000, 850)
        self.selected_files = []
        self.allowed_extensions = ['.csv', '.CSV', '.xls', '.xlsx', '.trc', '.sto', '.mot']

        self.init_ui()
        self.update_required_highlight()

    def init_ui(self):
        # --- スクロール対応ここから ---
        main_widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(main_widget)
        # --- スクロール対応ここまで ---

        # --- ファイル選択ボタン群 ---
        file_select_layout = QtWidgets.QHBoxLayout()
        self.select_file_button = QtWidgets.QPushButton("ファイルを選択")
        self.select_file_button.clicked.connect(self.select_files)
        self.select_folder_button = QtWidgets.QPushButton("フォルダを選択")
        self.select_folder_button.clicked.connect(self.select_folder)
        self.clear_selection_button = QtWidgets.QPushButton("選択解除")
        self.clear_selection_button.clicked.connect(self.clear_selection)
        file_select_layout.addWidget(self.select_file_button)
        file_select_layout.addWidget(self.select_folder_button)
        file_select_layout.addWidget(self.clear_selection_button)
        layout.addLayout(file_select_layout)

        # --- ファイル名キーワードフィルター ---
        keyword_layout = QtWidgets.QHBoxLayout()
        keyword_layout.addWidget(QtWidgets.QLabel("ファイル名キーワード:"))
        self.keyword_input = QtWidgets.QLineEdit()
        self.keyword_input.textChanged.connect(self.apply_filters)
        keyword_layout.addWidget(self.keyword_input)
        layout.addLayout(keyword_layout)

        # --- スキップ行数 ---
        layout.addWidget(QtWidgets.QLabel("除外したい行番号（例: 0-3, 6, 10）:"))
        self.exclude_rows_input = QtWidgets.QLineEdit()
        self.exclude_rows_input.setPlaceholderText("例: 0-3, 6, 10")
        self.exclude_rows_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.exclude_rows_input)

        # --- 除外列番号 ---
        layout.addWidget(QtWidgets.QLabel("除外したい列番号（例: 0-3, 6, 10）:"))
        self.exclude_columns_input = QtWidgets.QLineEdit()
        self.exclude_columns_input.setPlaceholderText("例: 0-3, 6, 10")
        self.exclude_columns_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.exclude_columns_input)

        # --- 拡張子フィルター ---
        ext_filter_group = QtWidgets.QGroupBox("表示する拡張子")
        ext_filter_layout = QtWidgets.QHBoxLayout()
        self.ext_checkboxes = {}
        for ext in self.allowed_extensions:
            cb = QtWidgets.QCheckBox(ext)
            cb.setChecked(True)
            cb.stateChanged.connect(self.apply_filters)
            self.ext_checkboxes[ext] = cb
            ext_filter_layout.addWidget(cb)
        ext_filter_group.setLayout(ext_filter_layout)
        layout.addWidget(ext_filter_group)

        # --- ファイル一覧・プレビュー ---
        layout.addWidget(QtWidgets.QLabel("対象ファイル一覧："))
        self.file_list = QtWidgets.QListWidget()
        self.file_list.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.file_list.customContextMenuRequested.connect(self.show_context_menu)
        self.file_list.itemClicked.connect(self.preview_file)
        layout.addWidget(self.file_list)

        layout.addWidget(QtWidgets.QLabel("ファイルプレビュー："))
        self.preview_box = QtWidgets.QTextEdit()
        self.preview_box.setReadOnly(True)
        self.preview_box.setPlaceholderText("ここにプレビューが表示されます（1～5行）")
        layout.addWidget(self.preview_box)

        # --- 出力形式チェック ---
        output_format_layout = QtWidgets.QVBoxLayout()
        output_format_layout.addWidget(QtWidgets.QLabel("出力形式（複数選択可）:"))
        self.output_format_list = QtWidgets.QListWidget()
        self.output_format_list.setSelectionMode(QtWidgets.QListWidget.MultiSelection)
        for ext in self.allowed_extensions:
            item = QtWidgets.QListWidgetItem(ext)
            item.setCheckState(QtCore.Qt.Unchecked)
            self.output_format_list.addItem(item)
        output_format_layout.addWidget(self.output_format_list)
        layout.addLayout(output_format_layout)

        # --- 変換ボタン ---
        self.convert_button = QtWidgets.QPushButton("変換して保存")
        self.convert_button.setStyleSheet("""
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
        self.convert_button.clicked.connect(self.convert_files)
        layout.addWidget(self.convert_button)

        # --- スクロール対応ここから ---
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(main_widget)
        scroll_layout = QtWidgets.QVBoxLayout(self)
        scroll_layout.addWidget(scroll)
        self.setLayout(scroll_layout)

    def update_required_highlight(self):
        # ファイル/フォルダ選択
        if not self.selected_files:
            self.select_file_button.setStyleSheet("background-color: #ff5555;")
            self.select_folder_button.setStyleSheet("background-color: #ff5555;")
        else:
            self.select_file_button.setStyleSheet("")
            self.select_folder_button.setStyleSheet("")
        # 出力形式
        any_checked = any(self.output_format_list.item(i).checkState() == QtCore.Qt.Checked
                          for i in range(self.output_format_list.count()))
        if not any_checked:
            self.output_format_list.setStyleSheet("background-color: #ffcccc;")
        else:
            self.output_format_list.setStyleSheet("")

    # ファイル選択ダイアログからファイルを追加
    def select_files(self):
        files, _ = QtWidgets.QFileDialog.getOpenFileNames(self, "ファイルを選択", "", "All Files (*)")
        self.selected_files.extend(files)
        self.apply_filters()
        self.update_required_highlight()

    # フォルダを選択し、その中のすべてのファイルを追加
    def select_folder(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "フォルダを選択")
        if folder:
            for root, _, files in os.walk(folder):
                for file in files:
                    self.selected_files.append(os.path.join(root, file))
            self.apply_filters()
        self.update_required_highlight()

        # ⭐追加：ファイル選択を解除する処理
    def clear_selection(self):
        self.selected_files = []               # ファイルリスト初期化
        self.file_list.clear()                 # 表示リストをクリア
        self.preview_box.clear()               # プレビューもクリア
        self.update_required_highlight()

    # チェックボックスやキーワードでファイルリストをフィルタリング
    def apply_filters(self):
        self.file_list.clear()
        keyword = self.keyword_input.text().lower()
        selected_exts = [ext for ext, cb in self.ext_checkboxes.items() if cb.isChecked()]
        for file_path in self.selected_files:
            fname = os.path.basename(file_path)
            if any(fname.endswith(ext) for ext in selected_exts):
                if keyword in fname.lower():
                    self.file_list.addItem(file_path)
        self.update_required_highlight()

    # ファイルを選択したときにプレビューを表示
    def preview_file(self, item):
        file_path = item.text()
        try:
            df = self.read_file(file_path, max_rows=5)
            self.preview_box.setText(df.to_string(index=False))
        except Exception as e:
            self.preview_box.setText(f"プレビュー失敗：{str(e)}")

    # 拡張子ごとに読み込み方法を切り替える関数
    def read_file(self, file_path, max_rows=None):
        _, ext = os.path.splitext(file_path.lower())
        skip_rows = self.parse_column_range(self.exclude_rows_input.text())
        try:
            if ext in ['.csv', '.CSV']:
                return pd.read_csv(file_path, skiprows=skip_rows, nrows=max_rows, header=None)
            elif ext in ['.xls', '.xlsx']:
                return pd.read_excel(file_path, skiprows=skip_rows, nrows=max_rows, header=None)
            elif ext in ['.mot', '.sto', '.trc']:
                return pd.read_csv(file_path, delimiter='\t', skiprows=skip_rows, nrows=max_rows, header=None)
            else:
                raise ValueError("未対応の形式です")
        except Exception as e:
            raise e


    # 実際の変換処理を行う関数
    def convert_files(self):
        self.update_required_highlight()
        # 保存先フォルダを選択
        output_dir = QtWidgets.QFileDialog.getExistingDirectory(self, "変換後の保存フォルダを選択")
        if not output_dir:
            return

        # 選択された出力形式を取得
        selected_formats = []
        for i in range(self.output_format_list.count()):
            item = self.output_format_list.item(i)
            if item.checkState() == QtCore.Qt.Checked:
                selected_formats.append(item.text().lower())

        if not selected_formats:
            QtWidgets.QMessageBox.warning(self, "エラー", "少なくとも1つの出力形式を選択してください。")
            return

        # 各ファイルに対して処理を実行
        for index in range(self.file_list.count()):
            file_path = self.file_list.item(index).text()
            try:
                skip_rows = self.parse_column_range(self.exclude_rows_input.text())  # ⭐ ここを追加
                _, ext = os.path.splitext(file_path.lower())  # ⭐ 拡張子確認も再度必要

                # 拡張子ごとに読み込み方法を調整（read_file 使わず手動読み込み）
                if ext in ['.csv', '.CSV']:
                    df = pd.read_csv(file_path, skiprows=skip_rows, header=None)
                elif ext in ['.xls', '.xlsx']:
                    df = pd.read_excel(file_path, skiprows=skip_rows, header=None)
                elif ext in ['.mot', '.sto', '.trc']:
                    df = pd.read_csv(file_path, delimiter='\t', skiprows=skip_rows, header=None)
                else:
                    raise ValueError("未対応の形式です")

                # 除外列の適用
                exclude_cols = self.parse_column_range(self.exclude_columns_input.text())
                if isinstance(df, pd.DataFrame) and exclude_cols:
                    df = df.drop(df.columns[exclude_cols], axis=1)

            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "読み込みエラー", f"{file_path} の読み込みに失敗しました。\n{str(e)}")
                continue

            base_name = os.path.splitext(os.path.basename(file_path))[0]

            # 指定された出力形式で保存
            for ext in selected_formats:
                try:
                    output_path = os.path.join(output_dir, f"{base_name}_converted{ext if ext.startswith('.') else '.' + ext}")
                    if ext in ['.csv', '.CSV']:
                        df.to_csv(output_path, index=False, header=False)
                    elif ext in ['.xls', '.xlsx']:
                        df.to_excel(output_path, index=False, header=False, engine="openpyxl")
                    elif ext in ['.trc', '.sto', '.mot']:
                        df.to_csv(output_path, sep='\t', index=False, header=False, quoting=0)
                    else:
                        raise ValueError("未対応の出力形式です")
                except Exception as e:
                    QtWidgets.QMessageBox.warning(self, "変換エラー", f"{file_path} の {ext} への変換に失敗しました。\n{str(e)}")

        # 成功メッセージを表示
        QtWidgets.QMessageBox.information(self, "変換完了", "✅ すべてのファイルの変換が完了しました。")

    # ファイル一覧で右クリックしたときのメニュー（リストから削除）
    def show_context_menu(self, pos):
        item = self.file_list.itemAt(pos)
        if item:
            ret = QtWidgets.QMessageBox.question(self, "ファイルの削除", f"選択したファイル「{item.text()}」をリストから削除しますか？", QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No)
            if ret == QtWidgets.QMessageBox.Yes:
                self.selected_files.remove(item.text())
                self.apply_filters()

    def update_preview(self):
        current_item = self.file_list.currentItem()
        if current_item:
            file_path = current_item.text()
            try:
                df = self.read_file(file_path, max_rows=5)
                exclude_cols = self.parse_column_range(self.exclude_columns_input.text())
                if isinstance(df, pd.DataFrame) and exclude_cols:
                    df = df.drop(df.columns[exclude_cols], axis=1)
                self.preview_box.setText(df.to_string(index=False))
            except Exception as e:
                self.preview_box.setText(f"プレビュー失敗：{str(e)}")

    def parse_column_range(self, text):
        exclude = set()
        parts = text.split(',')
        for part in parts:
            part = part.strip()
            try:
                if '-' in part:
                    start, end = map(int, part.split('-'))
                    if start <= end:
                        exclude.update(range(start, end + 1))
                elif part.isdigit():
                    exclude.add(int(part))
            except ValueError:
                continue  # 無効な入力（例: "a-b"）はスキップ
        return sorted(exclude)



# =============================
# アプリの起動処理
# =============================
if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    win = FileConverterGUI()
    win.show()
    sys.exit(app.exec_())