import sys
import subprocess
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QLabel,
    QSizePolicy, QScrollArea
)
from PyQt5.QtCore import Qt

class GameLauncher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ミニゲームランチャー")
        self.setGeometry(180, 130, 420, 650)

        main_layout = QVBoxLayout(self)
        label = QLabel("遊びたいゲームを選択してください", self)
        label.setStyleSheet("font-size:15px; margin-bottom:10px; color: #DDDDFF; font-weight: bold;")
        main_layout.addWidget(label, alignment=Qt.AlignLeft)

        # --- スクロール部分 ---
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(10)

        # --- ゲームボタン定義 ---
        game_buttons = [
            ("オセロ", self.launch_othello),
            ("チェス", self.launch_chess),
            ("はさみ将棋", self.launch_hasami),
            ("マインスイーパー", self.launch_mine),
            ("まるばつゲーム", self.launch_marubatsu),
            ("テトリス", self.launch_tetris),
            ("パックマンver1", self.launch_PACMAN_1),
            ("パックマンver2", self.launch_PACMAN_2),
            ("スペースインベーダーver1", self.launch_invader),
            ("スペースインベーダーver2", self.launch_invader_2),
            ("スペースインベーダーver3", self.launch_invader_3),
            ("マリオ", self.launch_mario),
        ]

        for name, func in game_buttons:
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
            btn.clicked.connect(func)
            scroll_layout.addWidget(btn)

        scroll_layout.addStretch()
        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        main_layout.addWidget(scroll)
        self.setLayout(main_layout)

        # --- 背景色など全体設定 ---
        self.setStyleSheet("""
            QWidget {
                background-color: #191933;
            }
        """)

    # ---- 各ゲーム起動関数 ----
    def launch_othello(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/reversi/main.py"])

    def launch_chess(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/chess/main.py"])

    def launch_hasami(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/HasamiShogi/main.py"])

    def launch_mine(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/mine_sweeper/main.py"])

    def launch_marubatsu(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/marubatsu/main.py"])

    def launch_tetris(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/tetris/main.py"])

    def launch_PACMAN_1(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/PACMAN1/main.py"])

    def launch_PACMAN_2(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/PACMAN2/main.py"])

    def launch_invader(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/Space_Invaders/main.py"])

    def launch_invader_2(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/Space_Invaders_2/main.py"])

    def launch_invader_3(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/Space_Invaders_3/main.py"])

    def launch_mario(self):
        subprocess.Popen([sys.executable, "tool/hobby/game/Mario/main.py"])

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = GameLauncher()
    win.show()
    sys.exit(app.exec_())
