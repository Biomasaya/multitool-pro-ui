import os
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QTextEdit,
    QFileDialog, QMessageBox, QHBoxLayout, QScrollArea, QApplication
)
from PyQt5.QtGui import QFont, QTextCharFormat, QColor

class FileDeleterGUI(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder = None
        self.extension = ".trc"
        self.delete_keywords = ["Unnamed"]
        self.files = []

        self.setWindowTitle("拡張子・キーワードによるファイル削除ツール")
        self.setMinimumSize(510, 520)

        # --- 本体Widgetを作り、それをQScrollAreaに包む ---
        main_widget = QWidget()
        layout = QVBoxLayout(main_widget)

        # 拡張子
        layout.addWidget(QLabel("残したい拡張子（例: trc, csv, txt）"))
        self.ext_entry = QLineEdit("trc")
        self.ext_entry.setFixedWidth(120)
        layout.addWidget(self.ext_entry)

        # キーワード
        layout.addWidget(QLabel("ファイル名に含まれると削除する文字列（カンマ区切り、例: Unnamed,Sample）"))
        self.keywords_entry = QLineEdit("Unnamed")
        self.keywords_entry.setFixedWidth(240)
        layout.addWidget(self.keywords_entry)

        # 横並びボタン
        btn_layout = QHBoxLayout()
        self.update_btn = QPushButton("プレビュー更新")
        self.update_btn.setStyleSheet("background:#81d4fa; color:black")
        self.update_btn.clicked.connect(self.refresh_filelist)
        btn_layout.addWidget(self.update_btn)

        self.select_btn = QPushButton("フォルダ選択")
        self.select_btn.clicked.connect(self.select_folder)
        btn_layout.addWidget(self.select_btn)
        layout.addLayout(btn_layout)

        # ファイルリスト
        self.text = QTextEdit()
        self.text.setFont(QFont("Consolas", 11))
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(360)
        layout.addWidget(self.text)

        # 実行ボタン
        self.delete_btn = QPushButton("実行（削除）")
        self.delete_btn.setEnabled(False)
        self.delete_btn.setStyleSheet("""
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
        self.delete_btn.clicked.connect(self.confirm_delete)
        layout.addWidget(self.delete_btn)

        # --- QScrollAreaで全体をスクロール可能に ---
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setWidget(main_widget)

        scroll_layout = QVBoxLayout(self)
        scroll_layout.addWidget(scroll)
        self.setLayout(scroll_layout)

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
        if not folder:
            return
        self.folder = folder
        self.files = os.listdir(self.folder)
        self.refresh_filelist()
        self.delete_btn.setEnabled(True)

    def refresh_filelist(self):
        self.text.clear()
        if not self.folder:
            self.text.setPlainText("フォルダが選択されていません。")
            return
        self.extension = self.ext_entry.text().strip()
        if not self.extension.startswith("."):
            self.extension = "." + self.extension
        self.delete_keywords = [k.strip() for k in self.keywords_entry.text().split(",") if k.strip()]
        self.files = os.listdir(self.folder)

        cursor = self.text.textCursor()
        for filename in self.files:
            path = os.path.join(self.folder, filename)
            if not os.path.isfile(path):
                continue
            is_keyword = any(k in filename for k in self.delete_keywords)
            is_ext_keep = filename.lower().endswith(self.extension.lower())
            if (not is_ext_keep) or is_keyword:
                fmt = QTextCharFormat()
                fmt.setForeground(QColor("#888"))
                fmt.setFontStrikeOut(True)
                cursor.setCharFormat(fmt)
                cursor.insertText(filename + "\n")
            else:
                fmt = QTextCharFormat()
                fmt.setForeground(QColor("#000"))
                fmt.setFontStrikeOut(False)
                cursor.setCharFormat(fmt)
                cursor.insertText(filename + "\n")
        self.text.setTextCursor(cursor)

    def confirm_delete(self):
        self.extension = self.ext_entry.text().strip()
        if not self.extension.startswith("."):
            self.extension = "." + self.extension
        self.delete_keywords = [k.strip() for k in self.keywords_entry.text().split(",") if k.strip()]
        delete_files = []
        for filename in self.files:
            path = os.path.join(self.folder, filename)
            if not os.path.isfile(path):
                continue
            is_keyword = any(k in filename for k in self.delete_keywords)
            is_ext_keep = filename.lower().endswith(self.extension.lower())
            if (not is_ext_keep) or is_keyword:
                delete_files.append(filename)
        if not delete_files:
            QMessageBox.information(self, "削除対象なし", "削除対象となるファイルはありません。")
            return
        confirm = QMessageBox.question(
            self,
            "本当に削除しますか？",
            f"{len(delete_files)}個のファイルを削除します。\n\n"
            "※この操作は元に戻せません。本当に削除してもよろしいですか？"
        )
        if confirm == QMessageBox.Yes:
            deleted = []
            for f in delete_files:
                try:
                    os.remove(os.path.join(self.folder, f))
                    deleted.append(f)
                except Exception as e:
                    print(e)
            QMessageBox.information(self, "削除完了", "ファイルの削除が完了しました。")
            self.refresh_filelist()

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = FileDeleterGUI()
    w.show()
    sys.exit(app.exec_())
