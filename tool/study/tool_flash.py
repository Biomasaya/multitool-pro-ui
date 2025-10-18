import sys
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QSizePolicy, QScrollArea
)
import matplotlib.pyplot as plt
import matplotlib.animation as animation
from PyQt5.QtCore import Qt 

# =========================
#  モデル共通パラメータ設定
# =========================
L1 = 0.3  # 上腕長（肩-肘の長さ）/ m
L2 = 0.3  # 前腕長（肘-手首の長さ）/ m
Tf = 1.0  # 動作時間 / s
dt = 0.005  # シミュレーションの時間刻み / s

# =========================
#  最小躍度軌道生成関数
# =========================
def min_jerk(start, end, s):
    """
    最小躍度（jerk）軌道の補間式（5次多項式）  
    s: 0～1の正規化時間（= t/Tf）
    """
    # 参考: Flash & Hogan, J Neurosci, 1985
    return start + (end - start) * (10*s**3 - 15*s**4 + 6*s**5)

# =========================
#  シミュレーション本体
# =========================
def run_sim(x0, y0, xf, yf):
    """
    入力: 始点(x0, y0), 終点(xf, yf) [m]
    出力: 各時刻の手先位置(x, y), 各関節角度(theta1, theta2), 速度v, 加速度a, 躍度j
    """
    t = np.arange(0, Tf+dt, dt)      # 時間配列
    s = t / Tf                       # 0～1で正規化
    x = min_jerk(x0, xf, s)          # x軸の最小躍度軌道
    y = min_jerk(y0, yf, s)          # y軸の最小躍度軌道

    # 速度・加速度・躍度（各成分ごと/全体のノルムも計算）
    vx = np.gradient(x, dt)          # x速度
    vy = np.gradient(y, dt)          # y速度
    v = np.sqrt(vx**2 + vy**2)       # 合速度

    ax = np.gradient(vx, dt)         # x加速度
    ay = np.gradient(vy, dt)         # y加速度
    a = np.sqrt(ax**2 + ay**2)       # 合加速度

    jx = np.gradient(ax, dt)         # x躍度
    jy = np.gradient(ay, dt)         # y躍度
    j = np.sqrt(jx**2 + jy**2)       # 合躍度

    # ======== 各時刻で逆運動学を解いて関節角度を計算 ========
    # (2関節ロボットアームの順運動学・逆運動学に基づく)
    theta1 = []
    theta2 = []
    for xi, yi in zip(x, y):
        # 手先(xi, yi)に到達するための肘角・肩角を求める
        D = (xi**2 + yi**2 - L1**2 - L2**2) / (2*L1*L2)
        # ロボットの可動範囲外はnp.nanで埋める
        if np.abs(D) > 1.0:
            theta1.append(np.nan)
            theta2.append(np.nan)
            continue
        th2 = np.arccos(D)   # 肘関節角
        # atan2による2関節アームの逆運動学
        th1 = np.arctan2(yi, xi) - np.arctan2(L2*np.sin(th2), L1 + L2*np.cos(th2))
        theta1.append(th1)
        theta2.append(th2)
    theta1 = np.array(theta1)  # 肩関節角(rad)
    theta2 = np.array(theta2)  # 肘関節角(rad)
    return t, x, y, theta1, theta2, v, a, j

# ==============
# アニメ保存用リスト（Pythonガーベジコレクション対策）
ani_list = []

# =========================
#  アニメーション表示・保存
# =========================
def show_animation(t, x, y, theta1, theta2, save_name="animation"):
    """
    2リンクアームの運動を逐次表示しつつ、
    mp4/gifで保存する
    """
    fig, ax = plt.subplots()
    ax.set_aspect('equal')
    ax.set_xlim(-0.2, 0.7)
    ax.set_ylim(-0.2, 0.7)
    ax.set_xlabel('X / m')
    ax.set_ylabel('Y / m')
    # アームの可視化（関節点を順に結ぶ）
    line, = ax.plot([], [], 'o-', lw=4)
    # 手先の軌跡
    traj, = ax.plot([], [], '-', lw=1, color='gray')
    # 開始・終了点をプロット
    ax.plot([x[0]], [y[0]], 'go', label='Start')
    ax.plot([x[-1]], [y[-1]], 'ro', label='Goal')
    ax.legend(frameon=False)  # 凡例の枠線なし

    x_traj, y_traj = [], []

    def init():
        # 初期化（空状態）
        line.set_data([], [])
        traj.set_data([], [])
        return line, traj

    def animate(i):
        # 各フレームごとに関節・手先の位置を更新
        th1_i = theta1[i]
        th2_i = theta2[i]
        if np.isnan(th1_i) or np.isnan(th2_i):
            return line, traj
        # 関節位置計算（順運動学）
        x1 = L1 * np.cos(th1_i)
        y1 = L1 * np.sin(th1_i)
        x2 = x1 + L2 * np.cos(th1_i + th2_i)
        y2 = y1 + L2 * np.sin(th1_i + th2_i)
        line.set_data([0, x1, x2], [0, y1, y2])
        # 軌跡追加
        x_traj.append(x2)
        y_traj.append(y2)
        traj.set_data(x_traj, y_traj)
        return line, traj

    ani = animation.FuncAnimation(
        fig, animate, frames=len(t), interval=dt*1000, blit=True, init_func=init
    )
    ani_list.append(ani)  # 必須: ローカル変数で消えるのを防ぐ

    # --- 保存（mp4とgifの両方） ---
    ani.save(f"{save_name}.mp4", writer=animation.FFMpegWriter(fps=int(1/dt)))
    ani.save(f"{save_name}.gif", writer=animation.PillowWriter(fps=int(1/dt)))
    plt.show()

# =========================
#  関節角度のグラフ表示
# =========================
def show_angle_plots(t, theta1, theta2):
    """
    時系列の肩角・肘角を可視化
    """
    imax_theta1 = np.nanargmax(np.abs(theta1))  # 絶対値最大時刻
    imax_theta2 = np.nanargmax(np.abs(theta2))

    # --- 肩角グラフ ---
    plt.figure()
    plt.plot(t, np.rad2deg(theta1), label='Shoulder / deg')
    plt.axvline(t[imax_theta1], color='red', linestyle='-', label='max')
    plt.xlabel('Time / s')
    plt.ylabel('Shoulder angle / deg')
    plt.xlim(np.nanmin(t), np.nanmax(t))
    plt.legend(frameon=False)
    plt.show()
    # --- 肘角グラフ ---
    plt.figure()
    plt.plot(t, np.rad2deg(theta2), label='Elbow / deg')
    plt.axvline(t[imax_theta2], color='red', linestyle='-', label='max')
    plt.xlabel('Time / s')
    plt.ylabel('Elbow angle / deg')
    plt.xlim(np.nanmin(t), np.nanmax(t))
    plt.legend(frameon=False)
    plt.show()
    # --- 両方 ---
    plt.figure()
    plt.plot(t, np.rad2deg(theta1), label='Shoulder / deg')
    plt.plot(t, np.rad2deg(theta2), label='Elbow / deg')
    plt.xlabel('Time / s')
    plt.ylabel('Angle / deg')
    plt.xlim(np.nanmin(t), np.nanmax(t))
    plt.legend(frameon=False)
    plt.show()

# =========================
#  メインGUIクラス
# =========================
class FlashGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("二関節アーム運動ビジュアライザ")
        self.setGeometry(100, 100, 550, 220)

        # --- ボタン専用のウィジェットを作る（これがミソ！） ---
        button_widget = QWidget(self)
        button_layout = QVBoxLayout(button_widget)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(4)  # ボタン間のスペース

        self.cases = [
            [L1+L2, 0, 0.3, 0.3, "腕を伸ばした位置 → 斜め上"],
            [0.3, 0.3, 0, L1+L2, "斜め上 → 真上"],
            [0, 0, 0, L1+L2, "原点 → 真上"],
            [L1+L2, 0, 0, L1+L2, "腕を伸ばした位置 → 真上"]
        ]
        for x0, y0, xf, yf, label in self.cases:
            btn = QPushButton(label, self)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(34)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #4CAF50;
                    color: white;
                    border-radius: 10px;
                    padding: 6px 10px;
                    font-size: 15px;
                    font-weight: bold;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #45a049;
                }
                QPushButton:pressed {
                    background-color: #357a38;
                }
            """)
            btn.clicked.connect(lambda checked, x0=x0, y0=y0, xf=xf, yf=yf: self.run_case(x0, y0, xf, yf))
            button_layout.addWidget(btn)
        # button_layout.addStretch()  # ←絶対入れない！

        # --- メインレイアウト ---
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 16, 24, 16)
        main_layout.setSpacing(5)

        lbl = QLabel("スタート-ゴールを選択してください", self)
        lbl.setStyleSheet("""
            font-size: 13px;
            min-height: 10px;
            max-height: 18px;
            margin: 0;
            padding: 0;
        """)
        main_layout.addWidget(lbl, alignment=Qt.AlignLeft)
        main_layout.addWidget(button_widget, alignment=Qt.AlignTop)

    def run_case(self, x0, y0, xf, yf):
        """
        ボタン押下時の処理：  
        指定スタート・ゴールでシミュレーション→アニメ＆グラフ表示
        """
        t, x, y, theta1, theta2, v, a, j = run_sim(x0, y0, xf, yf)
        # ファイル名は英数字で生成
        case_name = f"anim_{x0:.2f}_{y0:.2f}_to_{xf:.2f}_{yf:.2f}"
        show_animation(t, x, y, theta1, theta2, save_name=case_name)
        show_angle_plots(t, theta1, theta2)

# =========================
#  メイン実行部
# =========================
if __name__ == "__main__":
    # PyQtアプリ立ち上げ
    app = QApplication(sys.argv)
    gui = FlashGUI()
    gui.show()
    sys.exit(app.exec_())
