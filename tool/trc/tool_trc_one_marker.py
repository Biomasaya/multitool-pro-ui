import sys
import os
import glob
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import animation
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog,
    QHBoxLayout, QLineEdit, QTextEdit, QMessageBox, QCheckBox, QGroupBox
)
from mpl_toolkits.mplot3d import Axes3D

def load_trc_file(path):
    with open(path, 'r') as f:
        lines = f.readlines()
    marker_names_raw = lines[3].strip().split('\t')
    marker_names = [name.strip() for name in marker_names_raw if name.strip() != '']
    columns = marker_names[:2]
    for marker in marker_names[2:]:
        columns += [f"{marker}_X", f"{marker}_Y", f"{marker}_Z"]
    data_lines = []
    for line in lines[6:]:
        items = line.strip().replace('\t', ' ').split()
        if items:
            data_lines.append(items)
    df = pd.DataFrame(data_lines, columns=columns)
    df = df.apply(pd.to_numeric, errors='coerce')
    return df

def plot_marker_trajectory(df, marker, save_prefix, planes, save_png, save_gif, save_mp4):
    X = df[f"{marker}_X"].values
    Y = df[f"{marker}_Y"].values
    Z = df[f"{marker}_Z"].values
    T = df["Time"].values
    for plane in planes:
        if plane == "XY":
            plane_jp = "水平面"
            plt.figure()
            plt.plot(X, Y)
            plt.xlabel("X / mm")
            plt.ylabel("Y / mm")
            if save_png:
                plt.savefig(f"{save_prefix}_{marker}_XY_{plane_jp}.png", bbox_inches="tight", dpi=300)
            plt.close()
            if save_gif or save_mp4:
                make_2d_animation(X, Y, T, f"{save_prefix}_{marker}_XY_{plane_jp}", save_gif, save_mp4, xlabel="X / mm", ylabel="Y / mm")
        elif plane == "YZ":
            plane_jp = "矢状面"
            plt.figure()
            plt.plot(Y, Z)
            plt.xlabel("Y / mm")
            plt.ylabel("Z / mm")
            if save_png:
                plt.savefig(f"{save_prefix}_{marker}_YZ_{plane_jp}.png", bbox_inches="tight", dpi=300)
            plt.close()
            if save_gif or save_mp4:
                make_2d_animation(Y, Z, T, f"{save_prefix}_{marker}_YZ_{plane_jp}", save_gif, save_mp4, xlabel="Y / mm", ylabel="Z / mm")
        elif plane == "XZ":
            plane_jp = "全額面"
            plt.figure()
            plt.plot(X, Z)
            plt.xlabel("X / mm")
            plt.ylabel("Z / mm")
            if save_png:
                plt.savefig(f"{save_prefix}_{marker}_XZ_{plane_jp}.png", bbox_inches="tight", dpi=300)
            plt.close()
            if save_gif or save_mp4:
                make_2d_animation(X, Z, T, f"{save_prefix}_{marker}_XZ_{plane_jp}", save_gif, save_mp4, xlabel="X / mm", ylabel="Z / mm")
        elif plane == "3D":
            plt.figure()
            ax = plt.axes(projection="3d")
            ax.plot(X, Y, Z)
            ax.set_xlabel("X / mm")
            ax.set_ylabel("Y / mm")
            ax.set_zlabel("Z / mm")
            if save_png:
                plt.savefig(f"{save_prefix}_{marker}_3D.png", bbox_inches="tight", dpi=300)
            plt.close()
            if save_gif or save_mp4:
                make_3d_animation(X, Y, Z, T, f"{save_prefix}_{marker}_3D", save_gif, save_mp4)

def make_2d_animation(X, Y, T, prefix, save_gif=True, save_mp4=True, xlabel="X", ylabel="Y"):
    fig, ax = plt.subplots()
    line, = ax.plot([], [], 'o-', lw=2)
    ax.set_xlim(np.nanmin(X), np.nanmax(X))
    ax.set_ylim(np.nanmin(Y), np.nanmax(Y))
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    def init():
        line.set_data([], [])
        return (line,)
    def animate(i):
        line.set_data(X[:i+1], Y[:i+1])
        return (line,)
    ani = animation.FuncAnimation(fig, animate, init_func=init, frames=len(X), interval=30, blit=True)
    if save_gif:
        ani.save(f"{prefix}.gif", writer='pillow')
    if save_mp4:
        ani.save(f"{prefix}.mp4", writer='ffmpeg')
    plt.close(fig)

def make_3d_animation(X, Y, Z, T, prefix, save_gif=True, save_mp4=True):
    fig = plt.figure()
    ax = fig.add_subplot(111, projection='3d')
    line, = ax.plot([], [], [], 'o-', lw=2)
    ax.set_xlim(np.nanmin(X), np.nanmax(X))
    ax.set_ylim(np.nanmin(Y), np.nanmax(Y))
    ax.set_zlim(np.nanmin(Z), np.nanmax(Z))
    ax.set_xlabel("X / mm")
    ax.set_ylabel("Y / mm")
    ax.set_zlabel("Z / mm")
    def init():
        line.set_data([], [])
        line.set_3d_properties([])
        return (line,)
    def animate(i):
        line.set_data(X[:i+1], Y[:i+1])
        line.set_3d_properties(Z[:i+1])
        return (line,)
    ani = animation.FuncAnimation(fig, animate, init_func=init, frames=len(X), interval=30, blit=True)
    if save_gif:
        ani.save(f"{prefix}.gif", writer='pillow')
    if save_mp4:
        ani.save(f"{prefix}.mp4", writer='ffmpeg')
    plt.close(fig)

def overlay_and_stat(trc_list, marker, save_prefix, planes):
    trajs = []
    for df in trc_list:
        try:
            X = df[f"{marker}_X"].values
            Y = df[f"{marker}_Y"].values
            Z = df[f"{marker}_Z"].values
            trj = np.stack([X, Y, Z], axis=1)
            trajs.append(trj)
        except Exception:
            pass
    if not trajs:
        return
    lens = [len(t) for t in trajs]
    minlen = min(lens)
    arr = np.stack([t[:minlen] for t in trajs], axis=0)  # [nfile, nframe, 3]
    mean = arr.mean(axis=0)
    std = arr.std(axis=0)
    for plane in planes:
        if plane == "XY":
            plane_jp = "水平面"
            plt.figure()
            for trj in trajs:
                plt.plot(trj[:minlen, 0], trj[:minlen, 1], alpha=0.3)
            plt.plot(mean[:, 0], mean[:, 1], color="k", lw=2, label="Mean")
            plt.fill_between(mean[:, 0], mean[:, 1] - std[:, 1], mean[:, 1] + std[:, 1], color='k', alpha=0.2, label="Std")
            plt.xlabel("X / mm")
            plt.ylabel("Y / mm")
            plt.legend(frameon=False)
            plt.savefig(f"{save_prefix}_{marker}_XY_{plane_jp}_overlay_meanstd.png", bbox_inches="tight", dpi=300)
            plt.close()
        elif plane == "YZ":
            plane_jp = "矢状面"
            plt.figure()
            for trj in trajs:
                plt.plot(trj[:minlen, 1], trj[:minlen, 2], alpha=0.3)
            plt.plot(mean[:, 1], mean[:, 2], color="k", lw=2, label="Mean")
            plt.fill_between(mean[:, 1], mean[:, 2] - std[:, 2], mean[:, 2] + std[:, 2], color='k', alpha=0.2, label="Std")
            plt.xlabel("Y / mm")
            plt.ylabel("Z / mm")
            plt.legend(frameon=False)
            plt.savefig(f"{save_prefix}_{marker}_YZ_{plane_jp}_overlay_meanstd.png", bbox_inches="tight", dpi=300)
            plt.close()
        elif plane == "XZ":
            plane_jp = "全額面"
            plt.figure()
            for trj in trajs:
                plt.plot(trj[:minlen, 0], trj[:minlen, 2], alpha=0.3)
            plt.plot(mean[:, 0], mean[:, 2], color="k", lw=2, label="Mean")
            plt.fill_between(mean[:, 0], mean[:, 2] - std[:, 2], mean[:, 2] + std[:, 2], color='k', alpha=0.2, label="Std")
            plt.xlabel("X / mm")
            plt.ylabel("Z / mm")
            plt.legend(frameon=False)
            plt.savefig(f"{save_prefix}_{marker}_XZ_{plane_jp}_overlay_meanstd.png", bbox_inches="tight", dpi=300)
            plt.close()
        # 3Dは日本語つけずにそのままでOK
        elif plane == "3D":
            fig = plt.figure()
            ax = fig.add_subplot(111, projection='3d')
            for trj in trajs:
                ax.plot(trj[:minlen, 0], trj[:minlen, 1], trj[:minlen, 2], alpha=0.3)
            ax.plot(mean[:, 0], mean[:, 1], mean[:, 2], color="k", lw=2, label="Mean")
            ax.set_xlabel("X / mm")
            ax.set_ylabel("Y / mm")
            ax.set_zlabel("Z / mm")
            plt.legend(frameon=False)
            plt.savefig(f"{save_prefix}_{marker}_3D_overlay_meanstd.png", bbox_inches="tight", dpi=300)
            plt.close()

class OneMarkerGUI(QWidget):
    def __init__(self, name="TRCマーカ軌跡可視化"):
        super().__init__()
        self.setWindowTitle(name)
        self.folder_path = None
        self.file_path = None
        self.output_path = None
        layout = QVBoxLayout()

        # ファイル・フォルダ選択
        file_layout = QHBoxLayout()
        self.file_label = QLabel("trcファイル未選択")
        file_btn = QPushButton("trcファイル選択")
        file_btn.clicked.connect(self.open_file_dialog)
        file_clear_btn = QPushButton("解除")
        file_clear_btn.clicked.connect(self.clear_file_selection)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        file_layout.addWidget(file_clear_btn)
        layout.addLayout(file_layout)

        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("trcフォルダ未選択")
        folder_btn = QPushButton("trcフォルダ選択")
        folder_btn.clicked.connect(self.open_folder_dialog)
        folder_clear_btn = QPushButton("解除")
        folder_clear_btn.clicked.connect(self.clear_folder_selection)
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(folder_btn)
        folder_layout.addWidget(folder_clear_btn)
        layout.addLayout(folder_layout)

        # マーカ名
        marker_layout = QHBoxLayout()
        marker_layout.addWidget(QLabel("マーカ名:"))
        self.marker_input = QLineEdit("yubi_R")
        marker_layout.addWidget(self.marker_input)
        layout.addLayout(marker_layout)

        # 描画面
        plane_group = QGroupBox("描画面")
        plane_layout = QHBoxLayout()
        self.plane_xy = QCheckBox("水平面（XY）")
        self.plane_xy.setChecked(True)
        self.plane_yz = QCheckBox("矢状面（YZ）")
        self.plane_xz = QCheckBox("全額面（XZ）")
        self.plane_3d = QCheckBox("3D")
        plane_layout.addWidget(self.plane_xy)
        plane_layout.addWidget(self.plane_yz)
        plane_layout.addWidget(self.plane_xz)
        plane_layout.addWidget(self.plane_3d)
        plane_group.setLayout(plane_layout)
        layout.addWidget(plane_group)

        # gif, mp4
        anim_layout = QHBoxLayout()
        self.gif_cb = QCheckBox("gif保存")
        self.mp4_cb = QCheckBox("mp4保存")
        anim_layout.addWidget(self.gif_cb)
        anim_layout.addWidget(self.mp4_cb)
        layout.addLayout(anim_layout)

        # 出力先
        out_layout = QHBoxLayout()
        self.out_label = QLabel("出力先未選択")
        out_btn = QPushButton("出力先選択")
        out_btn.clicked.connect(self.open_output_dialog)
        out_layout.addWidget(self.out_label)
        out_layout.addWidget(out_btn)
        layout.addLayout(out_layout)

        self.update_required_highlight()

        self.run_btn = QPushButton("軌跡図示/動画出力")
        self.run_btn.setStyleSheet("""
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
        self.run_btn.clicked.connect(self.process_files_and_folder)
        layout.addWidget(self.run_btn)

        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.setLayout(layout)

    # --- 未選択時は赤で強調 ---
    def update_required_highlight(self):
        # ファイル
        if not self.file_path:
            self.file_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_label.setStyleSheet("")
        # フォルダ
        if not self.folder_path:
            self.folder_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.folder_label.setStyleSheet("")
        # 出力先
        if not self.output_path:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイルを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.file_path = path
            self.file_label.setText(f"選択: {os.path.basename(path)}")
        else:
            self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()

    def clear_file_selection(self):
        self.file_path = None
        self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()

    def open_folder_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "trcファイルが入ったフォルダを選択", "")
        if path:
            self.folder_path = path
            self.folder_label.setText(f"選択: {os.path.basename(path)}")
        else:
            self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def clear_folder_selection(self):
        self.folder_path = None
        self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def open_output_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダを選択", "")
        if path:
            self.output_path = path
            self.out_label.setText(f"選択: {os.path.basename(path)}")
        else:
            self.out_label.setText("出力先未選択")
        self.update_required_highlight()

    def process_files_and_folder(self):
        if not self.output_path:
            QMessageBox.warning(self, "警告", "出力フォルダを選択してください")
            return
        if not (self.file_path or self.folder_path):
            QMessageBox.warning(self, "警告", "trcファイルまたはtrcフォルダを選択してください")
            return

        png_dir = os.path.join(self.output_path, "png")
        os.makedirs(png_dir, exist_ok=True)

        trc_files = []
        if self.file_path:
            trc_files.append(self.file_path)
        if self.folder_path:
            trc_files += [f for f in glob.glob(os.path.join(self.folder_path, "*.trc")) if f not in trc_files]
        if not trc_files:
            QMessageBox.warning(self, "警告", "trcファイルが見つかりません")
            return

        marker = self.marker_input.text()
        planes = []
        if self.plane_xy.isChecked(): planes.append("XY")
        if self.plane_yz.isChecked(): planes.append("YZ")
        if self.plane_xz.isChecked(): planes.append("XZ")
        if self.plane_3d.isChecked(): planes.append("3D")
        save_gif = self.gif_cb.isChecked()
        save_mp4 = self.mp4_cb.isChecked()

        log = ""
        trc_dfs = []
        for trc_path in trc_files:
            try:
                df = load_trc_file(trc_path)
                base_name = os.path.splitext(os.path.basename(trc_path))[0]
                plot_marker_trajectory(
                    df, marker, os.path.join(png_dir, base_name),
                    planes=planes, save_png=True, save_gif=save_gif, save_mp4=save_mp4
                )
                trc_dfs.append(df)
                log += f"{os.path.basename(trc_path)}: OK\n"
            except Exception as e:
                log += f"{os.path.basename(trc_path)}: エラー {str(e)}\n"

        # 重ね書き平均std
        if len(trc_dfs) > 1:
            overlay_and_stat(trc_dfs, marker, os.path.join(png_dir, "overlay"), planes=planes)
        self.preview.setText(log)
        QMessageBox.information(self, "完了", "trcファイルの軌跡図示・動画出力が完了しました")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = OneMarkerGUI()
    win.show()
    sys.exit(app.exec_())
