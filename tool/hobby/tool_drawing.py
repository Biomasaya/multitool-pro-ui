import sys
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton, QLabel, QSizePolicy, QScrollArea
)
from PyQt5.QtCore import Qt
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import colorsys
from mpl_toolkits.mplot3d import Axes3D

ani_instances = []

# ==== 1〜20: 各アニメーション関数 ====

def anim_shape_1():
    global ani_instances
    n_lines = 120
    radius = 12
    angles = np.linspace(0, 2*np.pi, n_lines, endpoint=False)
    perm = np.random.permutation(n_lines)
    x_vals = radius * np.cos(angles)
    y_vals = radius * np.sin(angles)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)

    lines = [ax.plot([], [], color='deepskyblue', lw=1)[0] for _ in range(n_lines)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=15)
    ani_instances.append(ani)
    plt.show()


def anim_shape_2():
    global ani_instances
    n_lines = 120
    a = 2
    theta = np.linspace(0, 4 * np.pi, n_lines)
    r = a * theta
    x_vals = r * np.cos(theta)
    y_vals = r * np.sin(theta)
    perm = np.random.permutation(n_lines)
    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-30, 30)
    ax.set_ylim(-30, 30)
    lines = [ax.plot([], [], color='violet', lw=1)[0] for _ in range(n_lines)]
    def init():
        for l in lines:
            l.set_data([], [])
        return lines
    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines
    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=15)
    ani_instances.append(ani)
    plt.show()


def anim_shape_3():
    global ani_instances
    n_lines = 80
    angles = np.linspace(0, 2*np.pi, n_lines, endpoint=False)
    perm = np.random.permutation(n_lines)
    lengths = np.random.uniform(10, 14, n_lines)
    x_vals = lengths * np.cos(angles)
    y_vals = lengths * np.sin(angles)
    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)
    lines = [ax.plot([], [], color='white', lw=2)[0] for _ in range(n_lines)]
    def init():
        for l in lines:
            l.set_data([], [])
        return lines
    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines
    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=20)
    ani_instances.append(ani)
    plt.show()


def anim_shape_4():
    global ani_instances
    n_lines = 48
    length = 18
    colors = plt.cm.hsv(np.linspace(0,1,n_lines))
    angles = np.linspace(0, 2*np.pi, n_lines, endpoint=False)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-20, 20)
    ax.set_ylim(-20, 20)

    lines = [ax.plot([], [], color=colors[i], lw=2)[0] for i in range(n_lines)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(n_lines):
            r = length * (frame/40)
            x = r * np.cos(angles[i])
            y = r * np.sin(angles[i])
            lines[i].set_data([0, x], [0, y])
        return lines

    ani = FuncAnimation(fig, update, frames=41, init_func=init, blit=True, interval=25)
    ani_instances.append(ani)
    plt.show()


def anim_shape_5():
    global ani_instances
    n_lines = 30
    radius = 10
    angles = np.linspace(0, 2*np.pi, n_lines, endpoint=False)
    perm = np.random.permutation(n_lines)
    x_vals = radius * np.cos(angles)
    y_vals = radius * np.sin(angles)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-12, 12)
    ax.set_ylim(-12, 12)

    balls = [ax.plot([], [], 'o', color='orange', markersize=15, markeredgecolor='black', markeredgewidth=2)[0] for _ in range(n_lines)]

    def init():
        for b in balls:
            b.set_data([], [])
        return balls

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            balls[idx].set_data([x_vals[idx]], [y_vals[idx]])
        return balls

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=40)
    ani_instances.append(ani)
    plt.show()


def anim_shape_6():
    global ani_instances
    a, b, c = 0.2, 0.2, 5.7
    dt = 0.008
    steps = 7000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0, 1, 0

    for i in range(steps-1):
        xs[i+1] = xs[i] + (-ys[i] - zs[i]) * dt
        ys[i+1] = ys[i] + (xs[i] + a*ys[i]) * dt
        zs[i+1] = zs[i] + (b + zs[i]*(xs[i] - c)) * dt

    fig, ax = plt.subplots(figsize=(7,7))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_xlim(-12, 12)
    ax.set_ylim(-12, 12)

    def update(frame):
        ax.clear()
        ax.set_facecolor('black')
        ax.axis('off')
        ax.set_xlim(-12, 12)
        ax.set_ylim(-12, 12)
        ax.plot(xs[:frame], ys[:frame], color='orange', lw=0.6, alpha=0.9)
        return []

    ani = FuncAnimation(fig, update, frames=steps, interval=1)
    ani_instances.append(ani)
    plt.show()


def anim_shape_7():
    global ani_instances
    b = 0.208186
    dt = 0.01
    steps = 7000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0.1, 0, 0

    for i in range(steps-1):
        xs[i+1] = xs[i] + (np.sin(ys[i]) - b * xs[i]) * dt
        ys[i+1] = ys[i] + (np.sin(zs[i]) - b * ys[i]) * dt
        zs[i+1] = zs[i] + (np.sin(xs[i]) - b * zs[i]) * dt

    fig, ax = plt.subplots(figsize=(7,7))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_xlim(-10, 10)
    ax.set_ylim(-10, 10)

    def update(frame):
        ax.clear()
        ax.set_facecolor('black')
        ax.axis('off')
        ax.set_xlim(-10, 10)
        ax.set_ylim(-10, 10)
        ax.plot(xs[:frame], ys[:frame], color='lime', lw=0.7, alpha=0.85)
        return []

    ani = FuncAnimation(fig, update, frames=steps, interval=1)
    ani_instances.append(ani)
    plt.show()


def anim_shape_8():
    global ani_instances
    def heart(t, scale=1.0):
        x = scale * 16 * np.sin(t)**3
        y = scale * (13 * np.cos(t) - 5 * np.cos(2*t) - 2 * np.cos(3*t) - np.cos(4*t))
        return x, y

    t = np.linspace(0, 2 * np.pi, 500)

    fig, ax = plt.subplots()
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.set_aspect('equal')
    ax.axis('off')

    line, = ax.plot([], [], lw=3)

    def init():
        ax.set_xlim(-20, 20)
        ax.set_ylim(-20, 20)
        return line,

    def update(frame):
        scale = 0.1 + frame / 30
        hue = frame / 50
        rgb = colorsys.hsv_to_rgb(hue, 1, 1)
        line.set_color(rgb)
        x, y = heart(t, scale)
        line.set_data(x, y)
        return line,

    ani = FuncAnimation(fig, update, frames=50, init_func=init, blit=True, interval=40)
    ani_instances.append(ani)
    plt.show()


def anim_shape_9():
    import subprocess
    import sys
    subprocess.Popen([sys.executable, "tool/hobby/turtle_heart.py"])


def anim_shape_10():
    global ani_instances
    def heart(t, scale=1.0):
        x = scale * 16 * np.sin(t) ** 3
        y = scale * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        return x, y

    n_lines = 180
    scale = 1.0
    t_vals = np.linspace(0, 2 * np.pi, n_lines, endpoint=False)
    x_vals, y_vals = heart(t_vals, scale=scale)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_xlim(-20, 20)
    ax.set_ylim(-20, 20)

    lines = []
    for _ in range(n_lines):
        l, = ax.plot([], [], color='red', lw=1)
        lines.append(l)

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            lines[i].set_data([0, x_vals[i]], [0, y_vals[i]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=15)
    ani_instances.append(ani)
    plt.show()


def anim_shape_11():
    global ani_instances
    def heart(t, scale=1.0):
        x = scale * 16 * np.sin(t) ** 3
        y = scale * (13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))
        return x, y

    n_lines = 180
    scale = 1.0
    t_vals = np.linspace(0, 2 * np.pi, n_lines, endpoint=False)
    x_vals, y_vals = heart(t_vals, scale=scale)
    perm = np.random.permutation(n_lines)

    fig, ax = plt.subplots(figsize=(6, 6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_xlim(-20, 20)
    ax.set_ylim(-20, 20)

    lines = []
    for _ in range(n_lines):
        l, = ax.plot([], [], color='red', lw=1)
        lines.append(l)

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=18)
    ani_instances.append(ani)
    plt.show()


def anim_shape_12():
    global ani_instances
    n_walks = 16
    n_steps = 4000
    colors = plt.cm.rainbow(np.linspace(0,1,n_walks))
    walks = []

    for i in range(n_walks):
        x = [0]
        y = [0]
        for _ in range(n_steps):
            angle = np.random.uniform(0, 2*np.pi)
            x.append(x[-1] + np.cos(angle)*0.8)
            y.append(y[-1] + np.sin(angle)*0.8)
        walks.append((x, y))

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-30, 30)
    ax.set_ylim(-30, 30)

    lines = [ax.plot([], [], color=colors[i], lw=1)[0] for i in range(n_walks)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i, (x, y) in enumerate(walks):
            lines[i].set_data(x[:frame], y[:frame])
        return lines

    ani = FuncAnimation(fig, update, frames=n_steps+1, init_func=init, blit=True, interval=35)
    ani_instances.append(ani)
    plt.show()


def anim_shape_13():
    global ani_instances
    def star(t, scale=1.0):
        r = scale * (1 + 0.5 * np.cos(5 * t))
        x = r * np.cos(t)
        y = r * np.sin(t)
        return x, y

    n_lines = 100
    scale = 12
    t_vals = np.linspace(0, 2 * np.pi, n_lines, endpoint=False)
    x_vals, y_vals = star(t_vals, scale)
    perm = np.random.permutation(n_lines)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-15, 15)
    ax.set_ylim(-15, 15)

    lines = [ax.plot([], [], color='gold', lw=1)[0] for _ in range(n_lines)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=18)
    ani_instances.append(ani)
    plt.show()


def anim_shape_14():
    global ani_instances
    k = 7
    n_lines = 180
    a = 9
    t_vals = np.linspace(0, 2*np.pi, n_lines, endpoint=False)
    r = a * np.cos(k * t_vals)
    x_vals = r * np.cos(t_vals)
    y_vals = r * np.sin(t_vals)
    perm = np.random.permutation(n_lines)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-10, 10)
    ax.set_ylim(-10, 10)

    lines = [ax.plot([], [], color='magenta', lw=1.3)[0] for _ in range(n_lines)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=14)
    ani_instances.append(ani)
    plt.show()


def anim_shape_15():
    global ani_instances
    sigma = 10
    rho = 28
    beta = 8/3
    dt = 0.008
    steps = 8000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0, 1, 1.05

    for i in range(steps - 1):
        xs[i+1] = xs[i] + sigma * (ys[i] - xs[i]) * dt
        ys[i+1] = ys[i] + (xs[i] * (rho - zs[i]) - ys[i]) * dt
        zs[i+1] = zs[i] + (xs[i] * ys[i] - beta * zs[i]) * dt

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-25, 25)
    ax.set_ylim(-30, 30)

    line, = ax.plot([], [], color='cyan', lw=0.5)

    def init():
        line.set_data([], [])
        return line,

    def update(frame):
        line.set_data(xs[:frame], ys[:frame])
        return line,

    ani = FuncAnimation(fig, update, frames=steps, init_func=init, blit=True, interval=1)
    ani_instances.append(ani)
    plt.show()


def anim_shape_16():
    global ani_instances
    A = 9
    B = 9
    a = 3
    b = 2
    delta = np.pi/2

    n_lines = 200
    t_vals = np.linspace(0, 2 * np.pi, n_lines)
    x_vals = A * np.sin(a * t_vals + delta)
    y_vals = B * np.sin(b * t_vals)
    perm = np.random.permutation(n_lines)

    fig, ax = plt.subplots(figsize=(6,6))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_aspect('equal')
    ax.set_xlim(-10, 10)
    ax.set_ylim(-10, 10)

    lines = [ax.plot([], [], color='aqua', lw=1.2)[0] for _ in range(n_lines)]

    def init():
        for l in lines:
            l.set_data([], [])
        return lines

    def update(frame):
        for i in range(frame):
            idx = perm[i]
            lines[idx].set_data([0, x_vals[idx]], [0, y_vals[idx]])
        return lines

    ani = FuncAnimation(fig, update, frames=n_lines+1, init_func=init, blit=True, interval=12)
    ani_instances.append(ani)
    plt.show()


def anim_shape_17():
    global ani_instances
    sigma, rho, beta = 10, 28, 8/3
    dt = 0.008
    steps = 8000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0, 1, 1.05

    for i in range(steps-1):
        xs[i+1] = xs[i] + sigma * (ys[i] - xs[i]) * dt
        ys[i+1] = ys[i] + (xs[i]*(rho-zs[i]) - ys[i]) * dt
        zs[i+1] = zs[i] + (xs[i]*ys[i] - beta*zs[i]) * dt

    fig, ax = plt.subplots(figsize=(7,7))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_xlim(-25, 25)
    ax.set_ylim(-30, 30)

    colors = plt.cm.twilight(np.linspace(0, 1, steps-1))

    def update(frame):
        ax.clear()
        ax.set_facecolor('black')
        ax.axis('off')
        ax.set_xlim(-25, 25)
        ax.set_ylim(-30, 30)
        ax.plot(xs[:frame], ys[:frame], color='white', lw=0.5, alpha=0.4)
        ax.scatter(xs[:frame], ys[:frame], c=colors[:frame], s=0.7)
        return []

    ani = FuncAnimation(fig, update, frames=steps, interval=1)
    ani_instances.append(ani)
    plt.show()


def anim_shape_18():
    global ani_instances
    sigma, rho, beta = 10, 28, 8/3
    dt = 0.008
    steps = 7000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0, 1, 1.05

    for i in range(steps-1):
        xs[i+1] = xs[i] + sigma * (ys[i] - xs[i]) * dt
        ys[i+1] = ys[i] + (xs[i]*(rho-zs[i]) - ys[i]) * dt
        zs[i+1] = zs[i] + (xs[i]*ys[i] - beta*zs[i]) * dt

    fig = plt.figure(figsize=(8,8))
    ax = fig.add_subplot(111, projection='3d')
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_zticks([])
    ax.grid(False)
    ax.set_xlim(-25, 25)
    ax.set_ylim(-30, 30)
    ax.set_zlim(0, 50)

    line, = ax.plot([], [], [], color='deepskyblue', lw=0.8)

    def update(frame):
        line.set_data(xs[:frame], ys[:frame])
        line.set_3d_properties(zs[:frame])
        return line,

    ani = FuncAnimation(fig, update, frames=steps, interval=1, blit=True)
    ani_instances.append(ani)
    plt.show()


def anim_shape_19():
    global ani_instances
    a, b, c, d = 0.1, 0.1, 14, 0.1
    dt = 0.01
    steps = 9000

    xs = np.zeros(steps)
    ys = np.zeros(steps)
    zs = np.zeros(steps)
    xs[0], ys[0], zs[0] = 0.1, 0, 0

    for i in range(steps-1):
        xs[i+1] = xs[i] + (a*(ys[i] - xs[i])) * dt
        ys[i+1] = ys[i] + (xs[i]*(c-zs[i]) - ys[i]) * dt
        zs[i+1] = zs[i] + (xs[i]*ys[i] - b*zs[i]) * dt

    fig, ax = plt.subplots(figsize=(7,7))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_xlim(-25, 25)
    ax.set_ylim(-25, 25)

    def update(frame):
        ax.clear()
        ax.set_facecolor('black')
        ax.axis('off')
        ax.set_xlim(-25, 25)
        ax.set_ylim(-25, 25)
        ax.plot(xs[:frame], ys[:frame], color='yellow', lw=0.6, alpha=0.85)
        return []

    ani = FuncAnimation(fig, update, frames=steps, interval=1)
    ani_instances.append(ani)
    plt.show()


def anim_shape_20():
    global ani_instances
    def draw_branch(ax, x, y, angle, length, lines, depth, max_depth):
        if depth > max_depth or length < 1:
            return
        x2 = x + length * np.cos(angle)
        y2 = y + length * np.sin(angle)
        lines.append(([x, x2], [y, y2]))
        draw_branch(ax, x2, y2, angle - np.pi/6, length * 0.7, lines, depth+1, max_depth)
        draw_branch(ax, x2, y2, angle + np.pi/6, length * 0.7, lines, depth+1, max_depth)

    fig, ax = plt.subplots(figsize=(6,8))
    fig.patch.set_facecolor('black')
    ax.set_facecolor('black')
    ax.axis('off')
    ax.set_xlim(-20, 20)
    ax.set_ylim(0, 40)

    lines = []
    draw_branch(ax, 0, 0, np.pi/2, 12, lines, 0, 5)

    def init():
        return []

    def update(frame):
        for i in range(frame):
            ax.plot(lines[i][0], lines[i][1], color='lime', lw=1)
        return []

    ani = FuncAnimation(fig, update, frames=len(lines)+1, init_func=init, interval=15)
    ani_instances.append(ani)
    plt.show()


# ==== ボタン名リスト ====
shape_names = [
    "1: 円形放射アニメ",
    "2: 渦巻きアニメ",
    "3: ランダム長放射アニメ",
    "4: 色相展開・放射成長",
    "5: オレンジボールサークル",
    "6: Rösslerアトラクタ",
    "7: Sinベースカオスアトラクタ",
    "8: ハート型カラースケール",
    "9: タートルグラフィックス・ハート",
    "10: ハート線描アニメ（直線）",
    "11: ハート線描アニメ（ランダム順）",
    "12: 多重ランダムウォーク",
    "13: 星形パターン",
    "14: ローズ曲線（花模様）",
    "15: ローレンツアトラクタ（xy）",
    "16: リサージュ図形",
    "17: ローレンツxyグラデーション",
    "18: ローレンツアトラクタ（3D）",
    "19: 別バージョンLorenz風カオス",
    "20: 分岐樹（フラクタルツリー）"
]

shape_funcs = [
    anim_shape_1, anim_shape_2, anim_shape_3, anim_shape_4, anim_shape_5,
    anim_shape_6, anim_shape_7, anim_shape_8, anim_shape_9, anim_shape_10,
    anim_shape_11, anim_shape_12, anim_shape_13, anim_shape_14, anim_shape_15,
    anim_shape_16, anim_shape_17, anim_shape_18, anim_shape_19, anim_shape_20
]

# ==== GUI本体 ====
class ShapeGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("図形アニメーションセレクター")
        self.setGeometry(150, 100, 440, 700)

        layout = QVBoxLayout(self)
        label = QLabel("20種類の図形アニメーションを選択してください", self)
        label.setStyleSheet("font-size:14px; margin-bottom:6px;")
        layout.addWidget(label, alignment=Qt.AlignLeft)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(8)

        for i, (func, name) in enumerate(zip(shape_funcs, shape_names)):
            btn = QPushButton(name)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setFixedHeight(38)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #222244;
                    color: white;
                    border-radius: 9px;
                    font-size: 15px;
                    font-weight: bold;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #445566;
                }
            """)
            btn.clicked.connect(func)
            scroll_layout.addWidget(btn)

        scroll_widget.setLayout(scroll_layout)
        scroll.setWidget(scroll_widget)
        layout.addWidget(scroll)
        self.setLayout(layout)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = ShapeGUI()
    gui.show()
    sys.exit(app.exec_())
