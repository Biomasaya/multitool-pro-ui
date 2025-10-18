import sys
import subprocess
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QLabel,
    QSizePolicy, QScrollArea
)
from PyQt5.QtCore import Qt

class AnimeLauncher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("アニメーションランチャー")
        self.setGeometry(180, 130, 420, 650)

        main_layout = QVBoxLayout(self)
        label = QLabel("アニメーションを選択してください", self)
        label.setStyleSheet("font-size:15px; margin-bottom:10px; color: #DDDDFF; font-weight: bold;")
        main_layout.addWidget(label, alignment=Qt.AlignLeft)

        # スクロールエリア
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(10)

        # ここに追加したいアニメーションをどんどん追加してOK
        anime_buttons = [
            ("水面", "tool/hobby/water/main.py"),
            ("岩面", "tool/hobby/rock/main.py"),
            # ("新作アニメ", "tool/hobby/anime/new/main.py"),
        ]

        for name, path in anime_buttons:
            btn = QPushButton(name)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(46)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #222244;
                    color: #FFF;
                    border-radius: 12px;
                    font-size: 17px;
                    font-weight: bold;
                    margin-bottom: 4px;
                    border: none;
                    letter-spacing: 2px;
                }
                QPushButton:hover {
                    background-color: #445566;
                    color: #FDECB2;
                }
            """)
            # ラムダ式で引数渡し
            btn.clicked.connect(lambda _, p=path: self.launch_anime(p))
            scroll_layout.addWidget(btn)

        scroll_layout.addStretch()
        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        main_layout.addWidget(scroll)
        self.setLayout(main_layout)

        # 背景色
        self.setStyleSheet("""
            QWidget {
                background-color: #191933;
            }
        """)

    def launch_anime(self, rel_path):
        """
        アニメをサブプロセスで起動
        rel_path: プロジェクトルートからの相対パス
        """
        subprocess.Popen([sys.executable, rel_path])

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = AnimeLauncher()
    win.show()
    sys.exit(app.exec_())
