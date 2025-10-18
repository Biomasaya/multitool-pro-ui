from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QPushButton, QLabel, QLineEdit, QTextEdit, QFileDialog
)
import pandas as pd
import pygame

class CSVAveGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CSV 平均")
        layout = QVBoxLayout(self)
        self.file_path_edit = QLineEdit()
        file_btn = QPushButton("CSVファイル選択")
        file_btn.clicked.connect(self.select_file)
        layout.addWidget(file_btn)
        layout.addWidget(self.file_path_edit)
        
        # ↓ ここが装飾付き「平均値計算」ボタン
        run_btn = QPushButton("平均値計算")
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
        run_btn.clicked.connect(self.run_ave)
        layout.addWidget(run_btn)
        
        self.result = QTextEdit()
        self.result.setReadOnly(True)
        layout.addWidget(self.result)

    def select_file(self):
        file, _ = QFileDialog.getOpenFileName(self, "CSVファイル選択", "", "CSV Files (*.csv);;All Files (*)")
        if file:
            self.file_path_edit.setText(file)

    def run_ave(self):
        try:
            df = pd.read_csv(self.file_path_edit.text())
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            pygame.mixer.music.load("sound/level_up.mp3")
            pygame.mixer.music.play()
            self.result.setPlainText(df.head(1).to_csv(index=False))
        except Exception as e:
            self.result.setPlainText(f"Error: {e}")
