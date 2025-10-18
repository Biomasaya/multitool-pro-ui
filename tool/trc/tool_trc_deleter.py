import os
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton, QFileDialog, QHBoxLayout,
    QVBoxLayout, QMessageBox
)
from PyQt5.QtCore import pyqtSignal, QObject, QThread
import sys

def trim_trc_columns_and_header(input_folder, output_folder, max_col):
    trc_files = [f for f in os.listdir(input_folder) if f.lower().endswith('.trc')]
    for fname in trc_files:
        in_path = os.path.join(input_folder, fname)
        out_path = os.path.join(output_folder, fname)
        with open(in_path, 'r') as f:
            lines = f.readlines()
        new_header = []
        for i in range(6):
            cols = lines[i].rstrip('\n').split('\t')
            if len(cols) < max_col:
                cols = lines[i].rstrip('\n').split()
            cols = cols[:max_col]
            new_header.append('\t'.join(cols) + '\n')
        data_lines = lines[6:]
        new_data = []
        for l in data_lines:
            items = l.rstrip('\n').split('\t')
            if len(items) < max_col:
                items = l.rstrip('\n').split()
            items = items[:max_col]
            new_data.append('\t'.join(items) + '\n')
        with open(out_path, 'w') as f:
            f.writelines(new_header)
            f.writelines(new_data)

class Worker(QObject):
    finished = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, input_folder, output_folder, max_col):
        super().__init__()
        self.input_folder = input_folder
        self.output_folder = output_folder
        self.max_col = max_col

    def run(self):
        try:
            trim_trc_columns_and_header(self.input_folder, self.output_folder, self.max_col)
            self.finished.emit()
        except Exception as e:
            self.error.emit(str(e))

class TrcDeleterGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('TRC列トリミングツール')
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()

        hlayout1 = QHBoxLayout()
        self.input_edit = QLineEdit()
        btn_input = QPushButton('入力フォルダ選択')
        btn_input.clicked.connect(self.select_input)
        hlayout1.addWidget(QLabel('入力フォルダ'))
        hlayout1.addWidget(self.input_edit)
        hlayout1.addWidget(btn_input)
        layout.addLayout(hlayout1)

        hlayout2 = QHBoxLayout()
        self.output_edit = QLineEdit()
        btn_output = QPushButton('出力フォルダ選択')
        btn_output.clicked.connect(self.select_output)
        hlayout2.addWidget(QLabel('出力フォルダ'))
        hlayout2.addWidget(self.output_edit)
        hlayout2.addWidget(btn_output)
        layout.addLayout(hlayout2)

        hlayout3 = QHBoxLayout()
        self.col_edit = QLineEdit('53')
        hlayout3.addWidget(QLabel('最大列数'))
        hlayout3.addWidget(self.col_edit)
        layout.addLayout(hlayout3)

        self.input_edit.textChanged.connect(self.update_required_highlight)
        self.output_edit.textChanged.connect(self.update_required_highlight)
        self.col_edit.textChanged.connect(self.update_required_highlight)
        self.update_required_highlight()

        self.run_button = QPushButton('実行')
        self.run_button.setStyleSheet("""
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
        self.run_button.clicked.connect(self.run_process)
        layout.addWidget(self.run_button)

        layout.addStretch()

        self.setLayout(layout)

    def update_required_highlight(self):
        # 入力フォルダ
        if not self.input_edit.text().strip():
            self.input_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.input_edit.setStyleSheet("")
        # 出力フォルダ
        if not self.output_edit.text().strip():
            self.output_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.output_edit.setStyleSheet("")
        # 最大列数
        if not self.col_edit.text().strip():
            self.col_edit.setStyleSheet("background-color: #ff5555;")
        else:
            self.col_edit.setStyleSheet("")

    def select_input(self):
        dir_path = QFileDialog.getExistingDirectory(self, '入力フォルダを選択')
        if dir_path:
            self.input_edit.setText(dir_path)
        self.update_required_highlight()

    def select_output(self):
        dir_path = QFileDialog.getExistingDirectory(self, '出力フォルダを選択')
        if dir_path:
            self.output_edit.setText(dir_path)
        self.update_required_highlight()

    def run_process(self):
        input_folder = self.input_edit.text().strip()
        try:
            max_col = int(self.col_edit.text())
        except ValueError:
            QMessageBox.critical(self, "エラー", "最大列数を整数で入力してください")
            return
        if not os.path.exists(input_folder):
            QMessageBox.critical(self, "エラー", "入力フォルダが存在しません")
            return

        # 入力フォルダ名から自動で出力フォルダ名を生成
        base_name = os.path.basename(os.path.normpath(input_folder))
        parent_dir = os.path.dirname(os.path.normpath(input_folder))
        output_folder = os.path.join(parent_dir, base_name + "_trimmed")

        # 既に存在する場合は警告
        if os.path.exists(output_folder):
            reply = QMessageBox.question(
                self, "警告",
                f"出力フォルダ {output_folder} は既に存在します。上書きしますか？",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No
            )
            if reply == QMessageBox.No:
                return
        else:
            os.makedirs(output_folder)

        self.output_edit.setText(output_folder)  # フィールドにも反映

        self.run_button.setEnabled(False)

        self.thread = QThread()
        self.worker = Worker(input_folder, output_folder, max_col)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self.on_finished)
        self.worker.error.connect(self.on_error)
        self.worker.finished.connect(self.thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.start()


    def on_finished(self):
        self.run_button.setEnabled(True)
        QMessageBox.information(self, "完了", "全ファイルの処理が完了しました！")

    def on_error(self, msg):
        self.run_button.setEnabled(True)
        QMessageBox.critical(self, "エラー", f"エラーが発生しました: {msg}")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    win = TrcDeleterGUI()
    win.show()
    sys.exit(app.exec_())
