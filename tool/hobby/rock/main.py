import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import pygame
import random
import os
import time

plt.rcParams['font.family'] = 'Hiragino Sans'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
relative_sound_files = [
    'sound/1.mp3',
    'sound/2.mp3',
    'sound/3.mp3',
]
sound_files = [os.path.join(BASE_DIR, rel) for rel in relative_sound_files]
pygame.mixer.init()
def play_random_sound():
    sound_file = random.choice(sound_files)
    if not os.path.exists(sound_file):
        print(f"ファイルがありません: {sound_file}")
        return
    try:
        pygame.mixer.music.load(sound_file)
        pygame.mixer.music.play()
    except Exception as e:
        print(f"Error playing sound: {e}")

size = 300
extent = (-2, 2, -2, 2)
X, Y = np.meshgrid(np.linspace(extent[0], extent[1], size),
                   np.linspace(extent[2], extent[3], size))
# --- 岩っぽいテクスチャ生成 ---
np.random.seed(42)
rock_base = 0.65 + 0.17 * np.random.randn(size, size)  # 灰色ベース＋ノイズ
rock_base = np.clip(rock_base, 0, 1)

cracks = []

def create_crack(x, y):
    # ランダムな方向へ分岐したギザギザの折れ線を複数生成
    crack_paths = []
    for _ in range(random.randint(3,5)):
        theta = np.random.uniform(0, 2*np.pi)
        total_len = np.random.uniform(0.7, 1.4)
        n_points = random.randint(6, 12)  # 屈曲点の数
        points = [(x, y)]
        angle = theta
        length = total_len / n_points
        for i in range(n_points):
            # ランダムに方向を変える
            angle += np.random.uniform(-np.pi/7, np.pi/7)
            px = points[-1][0] + length * np.cos(angle) + np.random.normal(0, 0.06)
            py = points[-1][1] + length * np.sin(angle) + np.random.normal(0, 0.06)
            points.append((px, py))
        crack_paths.append(points)
    return crack_paths

def onclick(event):
    if event.inaxes:
        x0 = event.xdata
        y0 = event.ydata
        play_random_sound()
        crack_time = time.time()
        cracks.append({'paths': create_crack(x0, y0), 'born': crack_time})
        print(f"Crack at ({x0:.2f}, {y0:.2f})")

def update(frame):
    now = time.time()
    cracks[:] = [c for c in cracks if now - c['born'] < 60]
    # ヒビ線を再描画
    for ln in crack_artists:
        ln.remove()
    crack_artists.clear()
    for crack in cracks:
        for path in crack['paths']:
            x, y = zip(*path)
            # ヒビ：黒+薄い白でエッジ強調
            l1, = ax.plot(x, y, color='white', lw=4, alpha=0.16, zorder=2)
            l2, = ax.plot(x, y, color='black', lw=1.7, alpha=0.87, zorder=3)
            crack_artists.extend([l1, l2])
    return crack_artists

fig, ax = plt.subplots(figsize=(8,8))
im = ax.imshow(rock_base, cmap='gray', vmin=0, vmax=1, extent=extent, origin='lower', alpha=1.0)
ax.set_xticks([])
ax.set_yticks([])
ax.set_title("クリックでヒビ")
fig.canvas.mpl_connect('button_press_event', onclick)
crack_artists = []
ani = FuncAnimation(fig, update, interval=30, blit=True)
plt.show()
