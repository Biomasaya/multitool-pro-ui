import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import pygame
import random
import os

plt.rcParams['font.family'] = 'Hiragino Sans' # Mac推奨

# この.pyのあるディレクトリ（water）を基準にする
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

relative_sound_files = [
    'Water_Drop01/Water_Drop01-1(Mid-Reverb).mp3',
    'Water_Drop01/Water_Drop01-2(Low-Reverb).mp3',
    'Water_Drop01/Water_Drop01-3(High-Reverb).mp3',
    'Water_Drop01/Water_Drop01-4(Mid-Dry).mp3',
    'Water_Drop01/Water_Drop01-5(Low-Dry).mp3',
    'Water_Drop01/Water_Drop01-6(High-Dry).mp3',
    'Water_Drop02/Water_Drop02-1(Low-Reverb).mp3',
    'Water_Drop02/Water_Drop02-2(High-Reverb).mp3',
    'Water_Drop02/Water_Drop02-3(Low-Delay).mp3',
    'Water_Drop02/Water_Drop02-4(High-Delay).mp3',
    'Water_Drop02/Water_Drop02-5(Low-Dry).mp3',
    'Water_Drop02/Water_Drop02-6(High-Dry).mp3',
    'Water_Drop03/Water_Drop03-1(Low-Reverb).mp3',
    'Water_Drop03/Water_Drop03-2(High-Reverb).mp3',
    'Water_Drop03/Water_Drop03-3(Low-Dry).mp3',
    'Water_Drop03/Water_Drop03-4(High-Dry).mp3',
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
Z = np.zeros_like(X)
ripples = []

def ripple(x0, y0, t, v=0.3, A=0.3, sigma=0.15):
    R = np.sqrt((X - x0)**2 + (Y - y0)**2)
    return A * np.exp(-((R - v * t)**2) / (2 * sigma**2)) * np.sin(16 * (R - v * t))

def onclick(event):
    if event.inaxes:
        x0 = event.xdata
        y0 = event.ydata
        ripples.append({'x0': x0, 'y0': y0, 't': 0})
        play_random_sound()
        print(f"Ripple at ({x0:.2f}, {y0:.2f})")

def update(frame):
    global Z
    Z = np.zeros_like(X)
    to_remove = []
    for ripple_dict in ripples:
        ripple_dict['t'] += 0.04
        Z += ripple(ripple_dict['x0'], ripple_dict['y0'], ripple_dict['t'])
        if ripple_dict['t'] > 2.3:
            to_remove.append(ripple_dict)
    for r in to_remove:
        ripples.remove(r)
    im.set_array(Z)
    return [im]

fig, ax = plt.subplots(figsize=(8,8))
im = ax.imshow(Z, cmap='Blues', vmin=-0.4, vmax=0.4, extent=extent, origin='lower', alpha=0.95)
ax.set_xticks([])
ax.set_yticks([])
ax.set_title("クリックで波紋")
fig.canvas.mpl_connect('button_press_event', onclick)
ani = FuncAnimation(fig, update, interval=30, blit=True)
plt.show()
