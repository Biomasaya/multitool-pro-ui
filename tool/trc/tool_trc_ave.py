from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel, QFileDialog, QTextEdit, QMessageBox

class TrcAveGUI(QWidget):
    def __init__(self, name="平均"):
        super().__init__()
        self.setWindowTitle(name)
        layout = QVBoxLayout()
        self.file_label = QLabel("trcファイル未選択")
        btn = QPushButton("trcファイル選択")
        btn.clicked.connect(self.open_file)
        layout.addWidget(self.file_label)
        layout.addWidget(btn)
        self.preview = QTextEdit()
        layout.addWidget(self.preview)
        self.setLayout(layout)
        self.df = None

    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイルを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.file_label.setText(f"選択: {path.split('/')[-1]}")
            self.df = load_trc_file(path)
            # 平均処理例：全列平均値（ざっくり例）
            ave = self.df.mean(numeric_only=True)
            self.preview.setText(ave.to_string())
