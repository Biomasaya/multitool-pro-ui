import sys
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSpacerItem
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
import matplotlib.pyplot as plt

class ElbowLookGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3D肘位置イメージ可視化ツール")
        self.setGeometry(100, 100, 800, 650)

        # ===== レイアウト =====
        main_layout = QVBoxLayout()
        self.setLayout(main_layout)

        lbl = QLabel("「肘候補円と肘平面」の可視化（3D）")
        main_layout.addWidget(lbl)

        # matplotlib FigureCanvas 埋め込み
        self.fig = plt.figure(figsize=(8,6))
        self.canvas = FigureCanvas(self.fig)
        main_layout.addWidget(self.canvas)

        # ==== ボタン群 ====
        hbox = QHBoxLayout()

        # 可視化ボタン（リロード用途）
        self.btn_reload = QPushButton("再描画", self)
        self.btn_reload.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.btn_reload.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover { background-color: #1E88E5; }
            QPushButton:pressed { background-color: #1565C0; }
        """)
        self.btn_reload.clicked.connect(self.plot_figure)
        hbox.addWidget(self.btn_reload)

        # PNG保存ボタン
        self.btn_save = QPushButton("PNG保存", self)
        self.btn_save.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.btn_save.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover { background-color: #388E3C; }
            QPushButton:pressed { background-color: #1B5E20; }
        """)
        self.btn_save.clicked.connect(self.save_png)
        hbox.addWidget(self.btn_save)

        # 終了ボタン
        self.btn_quit = QPushButton("終了", self)
        self.btn_quit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.btn_quit.setStyleSheet("""
            QPushButton {
                background-color: #F44336;
                color: white;
                border-radius: 12px;
                padding: 10px 24px;
                font-size: 16px;
                font-weight: bold;
                border: none;
            }
            QPushButton:hover { background-color: #D32F2F; }
            QPushButton:pressed { background-color: #B71C1C; }
        """)
        self.btn_quit.clicked.connect(self.close)
        hbox.addWidget(self.btn_quit)

        main_layout.addLayout(hbox)
        main_layout.addSpacerItem(QSpacerItem(20, 30, QSizePolicy.Minimum, QSizePolicy.Expanding))

        # 起動時に一度プロット
        self.plot_figure()

    def plot_figure(self):
        # ==== パラメータ ====
        shoulder = np.array([0, 0, 0])
        hand = np.array([150, 80, 30])
        upper_len = 100
        fore_len = 100

        # --- 球面座標データ ---
        u = np.linspace(0, 2*np.pi, 50)
        v = np.linspace(0, np.pi, 50)
        x1 = shoulder[0] + upper_len * np.outer(np.cos(u), np.sin(v))
        y1 = shoulder[1] + upper_len * np.outer(np.sin(u), np.sin(v))
        z1 = shoulder[2] + upper_len * np.outer(np.ones_like(u), np.cos(v))
        x2 = hand[0] + fore_len * np.outer(np.cos(u), np.sin(v))
        y2 = hand[1] + fore_len * np.outer(np.sin(u), np.sin(v))
        z2 = hand[2] + fore_len * np.outer(np.ones_like(u), np.cos(v))

        # --- 交点円の計算 ---
        d = np.linalg.norm(hand - shoulder)
        ex = (hand - shoulder) / d
        a = (upper_len**2 - fore_len**2 + d**2) / (2*d)
        circle_center = shoulder + a * ex
        r = np.sqrt(max(upper_len**2 - a**2, 0))
        n = ex  # 円面の法線

        # --- 円周上の点群 ---
        if abs(n[0]) < 1e-8 and abs(n[1]) < 1e-8:
            v1 = np.array([1,0,0])
        else:
            v1 = np.cross(n, np.array([0,0,1]))
            v1 = v1 / np.linalg.norm(v1)
        v2 = np.cross(n, v1)
        theta = np.linspace(0, 2*np.pi, 100)
        circle_pts = np.array([
            circle_center + r * (np.cos(t)*v1 + np.sin(t)*v2)
            for t in theta
        ])
        elbow1 = circle_pts[0]
        elbow2 = circle_pts[50]

        # --- 平面方程式 ---
        plane_normal = np.cross(hand-shoulder, elbow1-shoulder)
        plane_normal = plane_normal / np.linalg.norm(plane_normal)
        plane_d = -np.dot(plane_normal, shoulder)
        xx, yy = np.meshgrid(
            np.linspace(-50, 200, 20),
            np.linspace(-100, 150, 20)
        )
        zz = (-plane_normal[0]*xx - plane_normal[1]*yy - plane_d) / plane_normal[2]

        # --- 描画 ---
        self.fig.clf()
        ax = self.fig.add_subplot(111, projection='3d')
        # 球
        ax.plot_surface(x1, y1, z1, color='b', alpha=0.12)
        ax.plot_surface(x2, y2, z2, color='orange', alpha=0.12)
        # 円
        ax.plot(circle_pts[:,0], circle_pts[:,1], circle_pts[:,2], color='g', linewidth=2, label='Intersection Circle')
        # 平面
        ax.plot_surface(xx, yy, zz, color='purple', alpha=0.18)
        # 肩・手
        ax.scatter([shoulder[0]], [shoulder[1]], [shoulder[2]], color='k', s=80, label='Shoulder')
        ax.scatter([hand[0]], [hand[1]], [hand[2]], color='k', s=80, label='Hand')
        # 2つの肘
        ax.scatter([elbow1[0], elbow2[0]], [elbow1[1], elbow2[1]], [elbow1[2], elbow2[2]], color='r', s=120, label='Elbow Solutions')
        # ラベル
        ax.text(shoulder[0], shoulder[1], shoulder[2]+10, 'Shoulder', color='k')
        ax.text(hand[0], hand[1], hand[2]+10, 'Hand', color='k')
        ax.text(elbow1[0], elbow1[1], elbow1[2]+10, 'Elbow1', color='r')
        ax.text(elbow2[0], elbow2[1], elbow2[2]+10, 'Elbow2', color='r')
        # 軸
        ax.set_xlabel('X / mm')
        ax.set_ylabel('Y / mm')
        ax.set_zlabel('Z / mm')
        ax.legend(frameon=False)
        ax.view_init(elev=25, azim=25)
        self.fig.tight_layout()
        self.canvas.draw()

    def save_png(self):
        # PNGとして保存
        self.fig.savefig("elbow_3d.png", dpi=200, bbox_inches='tight')

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ElbowLookGUI()
    win.show()
    sys.exit(app.exec_())
