import sys
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton, QLabel, QSizePolicy
from PyQt5.QtCore import Qt
from mpl_toolkits.mplot3d import Axes3D

# matplotlib日本語化（Macの場合）
plt.rcParams['font.family'] = 'Hiragino Sans'

ani_instances = []

# --- 1. モンテカルロ円周率推定 ---
def anim_monte_carlo_pi():
    global ani_instances
    N = 2000
    np.random.seed(42)
    x = np.random.uniform(-1, 1, N)
    y = np.random.uniform(-1, 1, N)
    inside = x**2 + y**2 <= 1

    fig, ax = plt.subplots(figsize=(6,6))
    ax.set_aspect('equal')
    ax.set_xlim(-1, 1)
    ax.set_ylim(-1, 1)
    ax.set_facecolor('black')
    fig.patch.set_facecolor('black')
    ax.axis('off')
    circle = plt.Circle((0, 0), 1, edgecolor='white', facecolor='none', lw=2)
    ax.add_patch(circle)
    dots_in, = ax.plot([], [], 'o', color='lime', markersize=3, alpha=0.7)
    dots_out, = ax.plot([], [], 'o', color='red', markersize=3, alpha=0.7)
    txt = ax.text(-0.98, 0.98, '', color='white', fontsize=14, va='top')
    def init():
        dots_in.set_data([], [])
        dots_out.set_data([], [])
        txt.set_text('')
        return dots_in, dots_out, txt
    def update(frame):
        xin = x[:frame][inside[:frame]]
        yin = y[:frame][inside[:frame]]
        xout = x[:frame][~inside[:frame]]
        yout = y[:frame][~inside[:frame]]
        dots_in.set_data(xin, yin)
        dots_out.set_data(xout, yout)
        pi = 4 * xin.size / frame if frame != 0 else 0
        txt.set_text(f'n = {frame}\nπ ≈ {pi:.5f}')
        return dots_in, dots_out, txt
    ani = FuncAnimation(fig, update, frames=N+1, init_func=init, blit=True, interval=1)
    ani_instances.append(ani)
    plt.show()

# --- 2. バッファンの針 ---
def anim_buffon():
    global ani_instances
    np.random.seed(42)
    N = 999
    L = 1.0
    d = 1.0
    n_lines = 6
    x_c = np.random.uniform(0, n_lines * d, N)
    y_c = np.random.uniform(-2, 2, N)
    theta = np.random.uniform(0, np.pi, N)
    def endpoints(xc, yc, th):
        x1 = xc - (L/2) * np.cos(th)
        x2 = xc + (L/2) * np.cos(th)
        y1 = yc - (L/2) * np.sin(th)
        y2 = yc + (L/2) * np.sin(th)
        return x1, x2, y1, y2
    def check_cross(x1, x2):
        return np.floor(x1/d) != np.floor(x2/d)
    frames_per_drop = 2
    total_frames = frames_per_drop * N
    fig = plt.figure(figsize=(10, 6))
    ax = fig.add_subplot(111, projection='3d')
    ax.set_facecolor('black')
    fig.patch.set_facecolor('black')
    ax.set_xlim(0, n_lines * d)
    ax.set_ylim(-2, 2)
    ax.set_zlim(0, 5)
    ax.set_axis_off()
    ax.grid(False)
    for i in range(n_lines + 1):
        ax.plot([i*d, i*d], [-2, 2], [0, 0], color='white', lw=2)
    lines = []
    for _ in range(N):
        l, = ax.plot([], [], [], lw=2)
        lines.append(l)
    txt = ax.text2D(0.02, 0.98, '', color='white', fontsize=16, ha='left', va='top', transform=ax.transAxes)
    def init():
        for l in lines:
            l.set_data_3d([], [], [])
            l.set_color('yellow')
        txt.set_text('')
        return lines + [txt]
    def update(frame):
        n_dropped = frame // frames_per_drop
        for i in range(n_dropped):
            x1, x2, y1, y2 = endpoints(x_c[i], y_c[i], theta[i])
            color = 'lime' if check_cross(x1, x2) else 'red'
            lines[i].set_data_3d([x1, x2], [y1, y2], [0, 0])
            lines[i].set_color(color)
        if n_dropped < N:
            prog = (frame % frames_per_drop) / frames_per_drop
            z = 5 * (1 - prog)
            th = theta[n_dropped] * prog + (np.pi/2) * (1 - prog)
            x1, x2, y1, y2 = endpoints(x_c[n_dropped], y_c[n_dropped], th)
            lines[n_dropped].set_data_3d([x1, x2], [y1, y2], [z, z])
            lines[n_dropped].set_color('yellow')
        count = sum(
            check_cross(*endpoints(x_c[i], y_c[i], theta[i])[:2])
            for i in range(n_dropped)
        )
        pi_est = (2*L*n_dropped) / (d * max(count,1)) if count > 0 else 0
        txt.set_text(f'n = {n_dropped}\nπ ≈ {pi_est:.5f}')
        return lines + [txt]
    ani = FuncAnimation(fig, update, frames=total_frames+1, init_func=init, blit=True, interval=2)
    ani_instances.append(ani)
    plt.show()

# --- 3. モンテカルロ積分アニメ (f(x) = x^2, 日本語) ---
def anim_monte_carlo_integ():
    global ani_instances
    f = lambda x: x**2
    N = 1000
    x = np.random.uniform(0, 1, N)
    y = np.random.uniform(0, 1, N)
    under = y <= f(x)
    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis('off')
    xx = np.linspace(0, 1, 300)
    ax.plot(xx, f(xx), color='white', lw=2)
    dots_in, = ax.plot([], [], 'o', color='lime', markersize=2, alpha=0.7)
    dots_out, = ax.plot([], [], 'o', color='red', markersize=2, alpha=0.7)
    txt = ax.text(0.02, 0.98, '', color='white', fontsize=14, va='top')
    def init():
        dots_in.set_data([], [])
        dots_out.set_data([], [])
        txt.set_text('')
        return dots_in, dots_out, txt
    def update(frame):
        xin = x[:frame][under[:frame]]
        yin = y[:frame][under[:frame]]
        xout = x[:frame][~under[:frame]]
        yout = y[:frame][~under[:frame]]
        dots_in.set_data(xin, yin)
        dots_out.set_data(xout, yout)
        area_est = xin.size / max(frame,1)
        txt.set_text(f'n={frame}\n積分値 ≈ {area_est:.5f}')
        return dots_in, dots_out, txt
    ani = FuncAnimation(fig, update, frames=N+1, init_func=init, blit=True, interval=3)
    ani_instances.append(ani)
    plt.show()

# --- 4. フーリエ変換アニメ ---
def anim_fourier_transform():
    global ani_instances
    fs = 50   # サンプリング周波数 [Hz]
    T = 4     # 信号長 [秒]
    t = np.linspace(0, T, int(fs*T), endpoint=False)
    freqs = [2, 3]
    signal = np.sin(2*np.pi*freqs[0]*t) + 0.8*np.sin(2*np.pi*freqs[1]*t)

    N = len(t)
    freq_list = np.fft.fftfreq(N, d=1/fs)
    fft_vals = np.fft.fft(signal)/N

    fig, ax = plt.subplots(2, 2, figsize=(10, 7))
    plt.subplots_adjust(wspace=0.35, hspace=0.8)
    # fig.patch.set_facecolor('black')
    # for a in ax.flatten():
    #     a.set_facecolor('black')

    def update(i):
        ax[0,0].cla()
        ax[0,1].cla()
        ax[1,0].cla()
        ax[1,1].cla()
        # 元波形
        ax[0,0].plot(t, signal, color='C0')
        ax[0,0].set_xlabel('Time / s')
        ax[0,0].set_ylabel('Amplitude')
        # 周波数スペクトル
        ax[0,1].stem(freq_list[:N//2], np.abs(fft_vals[:N//2]), linefmt='w-', markerfmt='wo', basefmt='w-')
        ax[0,1].set_xlabel('Frequency / Hz')
        ax[0,1].set_ylabel('Magnitude')
        # “回しながら重心”の図
        f = freq_list[i]
        if f < 0: f = -f
        z = signal * np.exp(-2j*np.pi*f*t)
        ax[1,0].plot(np.real(z), np.imag(z), color='C1')
        cm = np.sum(z) / N
        ax[1,0].plot(np.real(cm), np.imag(cm), 'ro', label='center of mass')
        ax[1,0].set_aspect('equal')
        ax[1,0].set_xlabel('Real')
        ax[1,0].set_ylabel('Imag')
        ax[1,0].legend(frameon=False)
        ax[1,0].set_title(f'{f:.2f} Hzで回転')
        # “重心x座標 vs 周波数”の図
        x_cm = []
        for f_ in freq_list[:N//2]:
            z_ = signal * np.exp(-2j*np.pi*f_*t)
            cm_ = np.sum(z_) / N
            x_cm.append(np.real(cm_))
        ax[1,1].plot(freq_list[:N//2], x_cm, color='C2')
        ax[1,1].plot([f], [np.real(cm)], 'ro')
        ax[1,1].set_xlabel('Frequency / Hz')
        ax[1,1].set_ylabel('Re(Center of mass)')
    ani = FuncAnimation(fig, update, frames=range(1, N//2), interval=100, repeat=True)
    ani_instances.append(ani)
    plt.show()

# --- GUI ---
class MonteGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("モンテカルロ法アニメ集")
        self.setGeometry(250, 120, 460, 270)

        button_widget = QWidget(self)
        button_layout = QVBoxLayout(button_widget)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.setSpacing(6)

        btn1 = QPushButton("1: モンテカルロ円周率推定", self)
        btn2 = QPushButton("2: バッファンの針", self)
        btn3 = QPushButton("3: モンテカルロ積分（x², 日本語）", self)
        btn4 = QPushButton("4: フーリエ変換アニメ（信号回転・重心可視化）", self)
        for btn in [btn1, btn2, btn3, btn4]:
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(38)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #222244;
                    color: white;
                    border-radius: 10px;
                    font-size: 15px;
                    font-weight: bold;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #445566;
                }
            """)
        btn1.clicked.connect(anim_monte_carlo_pi)
        btn2.clicked.connect(anim_buffon)
        btn3.clicked.connect(anim_monte_carlo_integ)
        btn4.clicked.connect(anim_fourier_transform)
        for btn in [btn1, btn2, btn3, btn4]:
            button_layout.addWidget(btn)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 18, 24, 18)
        main_layout.setSpacing(8)
        label = QLabel("アニメーションを選択してください", self)
        label.setStyleSheet("""
            font-size: 15px;
            min-height: 10px;
            max-height: 18px;
            margin: 0;
            padding: 0;
        """)
        main_layout.addWidget(label, alignment=Qt.AlignLeft)
        main_layout.addWidget(button_widget, alignment=Qt.AlignTop)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = MonteGUI()
    gui.show()
    sys.exit(app.exec_())