import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter, FFMpegWriter
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QFileDialog, QLineEdit, QGroupBox, QTextEdit, QCheckBox, QMessageBox 
)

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

def get_xyz(df, name):
    cols = [f'{name}_X', f'{name}_Y', f'{name}_Z']
    for c in cols:
        if c not in df.columns:
            raise ValueError(f"カラム {c} が存在しません！（マーカ名入力間違いの可能性）")
    return df[cols].to_numpy()

def relocate_markers(xyz_dict, target_marker, target_pos):
    if target_marker not in xyz_dict:
        raise ValueError(f"{target_marker} がマーカに含まれていません")
    dh0 = xyz_dict[target_marker][0].copy()
    move_vec = np.array(target_pos) - dh0
    new_xyz_dict = {}
    for mk in xyz_dict:
        new_xyz_dict[mk] = xyz_dict[mk] + move_vec
    return new_xyz_dict

def save_lower_limb_animation(df, marker_dict, output_dir, fname_base="lower_limb_anim",
                              save_gif=True, save_mp4=True, show_window=False, pairs_and_colors_all=None):
    if pairs_and_colors_all is None:
        pairs_and_colors_all = [
            # 体幹（黒線）
            ('R_IC', 'L_IC', 'k'),
            ('R_IC', 'R_GT', 'k'),
            ('R_GT', 'L_GT', 'k'),
            ('L_IC', 'L_GT', 'k'),

            # 右大腿（赤線）
            ('R_GT', 'R_LE', 'r'),
            ('R_GT', 'R_ME', 'r'),
            ('R_LE', 'R_ME', 'r'),

            # 右下腿（橙色線）
            ('R_LT', 'R_MT', 'darkorange'),
            ('R_LT', 'R_LM', 'darkorange'),
            ('R_MT', 'R_MM', 'darkorange'),
            ('R_LM', 'R_MM', 'darkorange'),

            # 右足部（オレンジ色線）
            ('R_LM', 'R_MM', 'orange'),
            ('R_CAL', 'R_LM', 'orange'),
            ('R_CAL', 'R_MM', 'orange'),
            ('R_CAL', 'R_MT1', 'orange'),
            ('R_CAL', 'R_MT5', 'orange'),
            ('R_MM', 'R_MT1', 'orange'),
            ('R_LM', 'R_MT5', 'orange'),
            ('R_MT1', 'R_MT5', 'orange'),

            # 左大腿（藍色線）
            ('L_GT', 'L_LE', 'navy'),
            ('L_GT', 'L_ME', 'navy'),
            ('L_LE', 'L_ME', 'navy'),

            # 左下腿（青色線）
            ('L_LT', 'L_MT', 'b'),
            ('L_LT', 'L_LM', 'b'),
            ('L_MT', 'L_MM', 'b'),
            ('L_LM', 'L_MM', 'b'),

            # 左足部（水色線）
            ('L_LM', 'L_MM', 'deepskyblue'),
            ('L_CAL', 'L_LM', 'deepskyblue'),
            ('L_CAL', 'L_MM', 'deepskyblue'),
            ('L_CAL', 'L_MT1', 'deepskyblue'),
            ('L_CAL', 'L_MT5', 'deepskyblue'),
            ('L_MM', 'L_MT1', 'deepskyblue'),
            ('L_LM', 'L_MT5', 'deepskyblue'),
            ('L_MT1', 'L_MT5', 'deepskyblue'),
        ]
    pairs_and_colors = [p for p in pairs_and_colors_all if p[0] in marker_dict and p[1] in marker_dict]

    xyz = {}
    for mk in marker_dict:
        arr = get_xyz(df, marker_dict[mk])
        if np.isnan(arr).all():
            raise ValueError(f"マーカ {mk} ({marker_dict[mk]}) の全データがNaNです。trcファイルを確認してください。")
        xyz[mk] = arr

    xyz = relocate_markers(xyz, 'L_IC', [600, 800, 1200])

    valid_mask = np.ones(next(iter(xyz.values())).shape[0], dtype=bool)
    for arr in xyz.values():
        valid_mask &= ~np.isnan(arr).any(axis=1)
    if not np.any(valid_mask):
        raise ValueError("全マーカがNaNまたは欠損です。有効なデータがありません。")
    n_points = next(iter(xyz.values())).shape[0]

    marker_names_list = list(xyz.keys())

    def make_fig():
        fig = plt.figure(figsize=(7,7))
        ax = fig.add_subplot(111, projection='3d')
        ax.set_xlabel('X / mm')
        ax.set_ylabel('Y / mm')
        ax.set_zlabel('Z / mm')
        coords0 = np.array([xyz[mk][0] for mk in marker_names_list])
        scat = ax.scatter(coords0[:,0], coords0[:,1], coords0[:,2], c='m', s=40)
        lines = [ax.plot([], [], [], color=c, lw=2)[0] for (_, _, c) in pairs_and_colors]
        ax.set_xlim(0, 1500)
        ax.set_ylim(0, 1500)
        ax.set_zlim(0, 1500)
        return fig, ax, scat, lines

    def update(i, scat, lines):
        coords = np.array([xyz[mk][i] for mk in marker_names_list])
        scat._offsets3d = (coords[:,0], coords[:,1], coords[:,2])
        for k, (a, b, c) in enumerate(pairs_and_colors):
            pa = xyz[a][i]
            pb = xyz[b][i]
            lines[k].set_data([pa[0], pb[0]], [pa[1], pb[1]])
            lines[k].set_3d_properties([pa[2], pb[2]])
        return [scat] + lines

    out_files = {}
    ani_show = None

    # 画面再生
    if show_window:
        fig2, ax2, scat2, lines2 = make_fig()
        def update_show(i): return update(i, scat2, lines2)
        ani_show = FuncAnimation(fig2, update_show, frames=n_points, interval=10, blit=False)
        plt.show()

    # GIF/MP4保存
    if save_gif or save_mp4:
        fig, ax, scat, lines = make_fig()
        def update_save(i): return update(i, scat, lines)
        ani = FuncAnimation(fig, update_save, frames=n_points, interval=10, blit=True)
        if save_gif:
            out_gif_dir = os.path.join(output_dir, "gif")
            os.makedirs(out_gif_dir, exist_ok=True)
            gif_path = os.path.join(out_gif_dir, f"{fname_base}.gif")
            ani.save(gif_path, writer=PillowWriter(fps=30))
            out_files['gif'] = gif_path
        if save_mp4:
            out_mp4_dir = os.path.join(output_dir, "mp4")
            os.makedirs(out_mp4_dir, exist_ok=True)
            mp4_path = os.path.join(out_mp4_dir, f"{fname_base}.mp4")
            ani.save(mp4_path, writer=FFMpegWriter(fps=30))
            out_files['mp4'] = mp4_path
        plt.close(fig)
    return out_files, ani_show

class LowerAnimationGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("下肢アニメーション生成")
        layout = QVBoxLayout()
        # ファイル選択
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
        # フォルダ選択
        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("trcフォルダ未選択")
        folder_btn = QPushButton("trcフォルダ選択")
        folder_btn.clicked.connect(self.open_folder_dialog)
        folder_clear_btn = QPushButton("解除")
        folder_clear_btn.clicked.connect(self.clear_folder_selection_folder)
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(folder_btn)
        folder_layout.addWidget(folder_clear_btn)
        layout.addLayout(folder_layout)
        # マーカ名
        marker_names = [
            ('右腸骨稜', 'R_IC'), ('左腸骨稜', 'L_IC'),
            ('右大転子', 'R_GT'), ('左大転子', 'L_GT'),
            ('右大腿骨外側顆', 'R_LE'), ('左大腿骨外側顆', 'L_LE'),
            ('右大腿骨内側顆', 'R_ME'), ('左大腿骨内側顆', 'L_ME'),
            ('右脛骨外側顆', 'R_LT'), ('左脛骨外側顆', 'L_LT'),
            ('右脛骨内側顆', 'R_MT'), ('左脛骨内側顆', 'L_MT'),
            ('右外果', 'R_LM'), ('左外果', 'L_LM'),
            ('右内果', 'R_MM'), ('左内果', 'L_MM'),
            ('右第1中足骨頭', 'R_MT1'), ('左第1中足骨頭', 'L_MT1'),
            ('右第5中足骨頭', 'R_MT5'), ('左第5中足骨頭', 'L_MT5'),
            ('右踵骨', 'R_CAL'), ('左踵骨', 'L_CAL')
        ]
        self.marker_inputs = {}
        marker_group = QGroupBox("マーカ名指定（trcファイルの列名と一致するように！）")
        marker_layout = QVBoxLayout()
        for jp_name, en_name in marker_names:
            hbox = QHBoxLayout()
            label = QLabel(jp_name)
            lineedit = QLineEdit(en_name)
            hbox.addWidget(label)
            hbox.addWidget(lineedit)
            marker_layout.addLayout(hbox)
            self.marker_inputs[en_name] = lineedit
        marker_group.setLayout(marker_layout)
        layout.addWidget(marker_group)
        # 出力先
        out_layout = QHBoxLayout()
        self.out_label = QLabel("出力先未選択")
        out_btn = QPushButton("出力先選択")
        out_btn.clicked.connect(self.open_output_dialog)
        out_layout.addWidget(self.out_label)
        out_layout.addWidget(out_btn)
        layout.addLayout(out_layout)
        # 出力オプション
        options_layout = QHBoxLayout()
        self.chk_gif = QCheckBox("GIF出力")
        self.chk_gif.setChecked(True)
        self.chk_mp4 = QCheckBox("MP4出力")
        self.chk_mp4.setChecked(True)
        self.chk_show = QCheckBox("画面にアニメ表示")
        self.chk_show.setChecked(False)
        options_layout.addWidget(self.chk_gif)
        options_layout.addWidget(self.chk_mp4)
        options_layout.addWidget(self.chk_show)
        layout.addLayout(options_layout)
        # 実行
        run_btn = QPushButton("アニメーション生成")
        run_btn.clicked.connect(self.run_animation)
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
        layout.addWidget(run_btn)
        # ログ
        self.preview = QTextEdit()
        self.preview.setReadOnly(True)
        layout.addWidget(self.preview)
        self.setLayout(layout)
        self.trc_path = None
        self.trc_folder_path = None
        self.output_dir = None
        self.ani_show = None

        self.update_required_highlight()

    # --- 未選択時は赤背景 ---
    def update_required_highlight(self):
        if not self.trc_path and not self.trc_folder_path:
            self.file_label.setStyleSheet("background-color: #ff5555;")
            self.folder_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.file_label.setStyleSheet("" if self.trc_path else "background-color: #ff5555;")
            self.folder_label.setStyleSheet("" if self.trc_folder_path else "background-color: #ff5555;")
        if not self.output_dir:
            self.out_label.setStyleSheet("background-color: #ff5555;")
        else:
            self.out_label.setStyleSheet("")

    def open_file_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "trcファイルを選択", "", "TRC Files (*.trc);;All Files (*)")
        if path:
            self.trc_path = path
            self.file_label.setText(f"選択: {os.path.basename(path)}")
            self.trc_folder_path = None
            self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, "trcフォルダ選択", "")
        if folder:
            self.trc_folder_path = folder
            self.folder_label.setText(f"選択: {folder}")
            self.trc_path = None
            self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()

    def clear_file_selection(self):
        self.trc_path = None
        self.file_label.setText("trcファイル未選択")
        self.update_required_highlight()

    def clear_folder_selection_folder(self):
        self.trc_folder_path = None
        self.folder_label.setText("trcフォルダ未選択")
        self.update_required_highlight()

    def open_output_dialog(self):
        path = QFileDialog.getExistingDirectory(self, "出力先フォルダ選択", "")
        if path:
            self.output_dir = path
            self.out_label.setText(f"出力先: {path}")
        self.update_required_highlight()

    def run_animation(self):
        if not self.output_dir:
            self.update_required_highlight()
            msg = "出力先を選択してください"
            self.preview.setText(msg)
            QMessageBox.warning(self, "警告", msg)
            return

        save_gif = self.chk_gif.isChecked()
        save_mp4 = self.chk_mp4.isChecked()
        show_anim = self.chk_show.isChecked()

        if not save_gif and not save_mp4 and not show_anim:
            self.update_required_highlight()
            msg = "出力オプションを1つ以上選択してください"
            self.preview.setText(msg)
            QMessageBox.warning(self, "警告", msg)
            return

        marker_dict = {k: self.marker_inputs[k].text() for k in self.marker_inputs}
        pairs_and_colors_all = [
            # 体幹（黒線）
            ('R_IC', 'L_IC', 'k'),
            ('R_IC', 'R_GT', 'k'),
            ('R_GT', 'L_GT', 'k'),
            ('L_IC', 'L_GT', 'k'),
            # 右大腿（赤線）
            ('R_GT', 'R_LE', 'r'),
            ('R_GT', 'R_ME', 'r'),
            ('R_LE', 'R_ME', 'r'),
            # 右下腿（橙色線）
            ('R_LT', 'R_MT', 'darkorange'),
            ('R_LT', 'R_LM', 'darkorange'),
            ('R_MT', 'R_MM', 'darkorange'),
            ('R_LM', 'R_MM', 'darkorange'),
            # 右足部（オレンジ色線）
            ('R_LM', 'R_MM', 'orange'),
            ('R_CAL', 'R_LM', 'orange'),
            ('R_CAL', 'R_MM', 'orange'),
            ('R_CAL', 'R_MT1', 'orange'),
            ('R_CAL', 'R_MT5', 'orange'),
            ('R_MM', 'R_MT1', 'orange'),
            ('R_LM', 'R_MT5', 'orange'),
            ('R_MT1', 'R_MT5', 'orange'),
            # 左大腿（藍色線）
            ('L_GT', 'L_LE', 'navy'),
            ('L_GT', 'L_ME', 'navy'),
            ('L_LE', 'L_ME', 'navy'),
            # 左下腿（青色線）
            ('L_LT', 'L_MT', 'b'),
            ('L_LT', 'L_LM', 'b'),
            ('L_MT', 'L_MM', 'b'),
            ('L_LM', 'L_MM', 'b'),
            # 左足部（水色線）
            ('L_LM', 'L_MM', 'deepskyblue'),
            ('L_CAL', 'L_LM', 'deepskyblue'),
            ('L_CAL', 'L_MM', 'deepskyblue'),
            ('L_CAL', 'L_MT1', 'deepskyblue'),
            ('L_CAL', 'L_MT5', 'deepskyblue'),
            ('L_MM', 'L_MT1', 'deepskyblue'),
            ('L_LM', 'L_MT5', 'deepskyblue'),
            ('L_MT1', 'L_MT5', 'deepskyblue'),
        ]
        results = []
        if self.trc_folder_path:
            trc_files = [f for f in os.listdir(self.trc_folder_path) if f.endswith('.trc')]
            if not trc_files:
                msg = "trcフォルダにtrcファイルがありません"
                self.preview.setText(msg)
                QMessageBox.warning(self, "警告", msg)
                return
            for fname in trc_files:
                path = os.path.join(self.trc_folder_path, fname)
                try:
                    df = load_trc_file(path)
                    out_files, ani_show = save_lower_limb_animation(
                        df, marker_dict, self.output_dir,
                        fname_base=os.path.splitext(fname)[0] + "_lower_limb",
                        save_gif=save_gif, save_mp4=save_mp4, show_window=show_anim,
                        pairs_and_colors_all=pairs_and_colors_all
                    )
                    if show_anim:
                        self.ani_show = ani_show
                    out_msgs = [f"{k.upper()}: {v}" for k,v in out_files.items()]
                    results.append(f"{fname}: 完了\n" + "\n".join(out_msgs))
                except Exception as e:
                    import traceback
                    msg = f"{fname}: エラー: {e}"
                    results.append(msg + f"\n{traceback.format_exc()}")
                    QMessageBox.critical(self, "エラー", msg)
            finmsg = "全ファイルの処理が完了しました。\n\n" + "\n\n".join(results)
            self.preview.setText(finmsg)
            QMessageBox.information(self, "完了", "全ファイルの処理が完了しました！")
        elif self.trc_path:
            try:
                df = load_trc_file(self.trc_path)
                base = os.path.splitext(os.path.basename(self.trc_path))[0]
                out_files, ani_show = save_lower_limb_animation(
                    df, marker_dict, self.output_dir, fname_base=base + "_lower_limb",
                    save_gif=save_gif, save_mp4=save_mp4, show_window=show_anim,
                    pairs_and_colors_all=pairs_and_colors_all
                )
                if show_anim:
                    self.ani_show = ani_show
                out_msgs = [f"{k.upper()}: {v}" for k,v in out_files.items()]
                msg = "完了\n" + "\n".join(out_msgs)
                self.preview.setText(msg)
                QMessageBox.information(self, "完了", "アニメーション出力が完了しました！")
            except Exception as e:
                import traceback
                errmsg = f"エラー: {e}"
                self.preview.setText(errmsg + "\n" + traceback.format_exc())
                QMessageBox.critical(self, "エラー", errmsg)
        else:
            msg = "trcファイルまたはtrcフォルダを選択してください"
            self.preview.setText(msg)
            QMessageBox.warning(self, "警告", msg)

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = LowerAnimationGUI()
    w.show()
    sys.exit(app.exec_())
