import sys
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from PyQt5.QtWidgets import *

class CSVGraphGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CSVグラフ作成ツール")
        self.resize(800, 900)
        self.file_paths = []

        outer_layout = QVBoxLayout()
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        inner_widget = QWidget()
        layout = QVBoxLayout(inner_widget)

        file_layout = QHBoxLayout()
        self.select_file_btn = QPushButton("ファイルを選択")
        self.select_file_btn.clicked.connect(self.select_files)
        self.select_folder_btn = QPushButton("フォルダを選択")
        self.select_folder_btn.clicked.connect(self.select_folder)
        self.clear_btn = QPushButton("選択解除")
        self.clear_btn.clicked.connect(self.clear_files)
        file_layout.addWidget(self.select_file_btn)
        file_layout.addWidget(self.select_folder_btn)
        file_layout.addWidget(self.clear_btn)
        layout.addLayout(file_layout)

        self.header_label = QLabel("ヘッダー行番号（0始まり、例: 9で10行目）:")
        self.header_input = QLineEdit()
        self.header_input.textChanged.connect(self.update_preview)
        layout.addWidget(self.header_label)
        layout.addWidget(self.header_input)

        self.preview_text = QTextEdit()
        self.preview_text.setReadOnly(True)
        self.preview_text.setMaximumHeight(150)
        layout.addWidget(QLabel("ファイルプレビュー（先頭10行）:"))
        layout.addWidget(self.preview_text)

        layout.addWidget(QLabel("グラフ種類:"))
        self.graph_type_combo = QComboBox()
        self.graph_type_combo.addItems(["折れ線グラフ", "散布図", "棒グラフ"])
        layout.addWidget(self.graph_type_combo)

        self.xaxis_label = QLabel("横軸に使用する列:")
        self.xaxis_combo = QComboBox()
        layout.addWidget(self.xaxis_label)
        layout.addWidget(self.xaxis_combo)

        self.separate_mode_cb = QCheckBox("各列を別々のグラフに描画する")
        layout.addWidget(self.separate_mode_cb)

        self.yaxis_label = QLabel("グラフ化する列（複数選択可）:")
        self.yaxis_list = QListWidget()
        self.yaxis_list.setSelectionMode(QAbstractItemView.MultiSelection)
        layout.addWidget(self.yaxis_label)
        layout.addWidget(self.yaxis_list)

        # self.xlabel_input = QLineEdit()
        # self.ylabel_input = QLineEdit()
        # layout.addWidget(QLabel("横軸ラベル（空欄なら列名）:"))
        # layout.addWidget(self.xlabel_input)
        # layout.addWidget(QLabel("縦軸ラベル（空欄なら Value / N ）:"))
        # layout.addWidget(self.ylabel_input)

        self.legend_cb = QCheckBox("凡例を表示する")
        self.legend_cb.setChecked(True)
        layout.addWidget(self.legend_cb)

        self.legend_names_label = QLabel("凡例名（カンマ区切り、未入力時は列名）:")
        self.legend_names_input = QLineEdit()
        layout.addWidget(self.legend_names_label)
        layout.addWidget(self.legend_names_input)

        self.colors_label = QLabel("色指定（カンマ区切り、例: red,blue,green）:")
        self.colors_input = QLineEdit()
        layout.addWidget(self.colors_label)
        layout.addWidget(self.colors_input)

        self.grid_cb = QCheckBox("補助線を表示")
        layout.addWidget(self.grid_cb)

        self.title_cb = QCheckBox("タイトルを表示")
        layout.addWidget(self.title_cb)
        self.title_input = QLineEdit()
        layout.addWidget(QLabel("タイトル（空欄で自動）:"))
        layout.addWidget(self.title_input)

        self.tight_layout_cb = QCheckBox("横軸を0からにする（無駄なスペースを無くす）")
        self.tight_layout_cb.setChecked(True)
        layout.addWidget(self.tight_layout_cb)

        self.tight_right_cb = QCheckBox("横軸の右端に余白をなくす（無駄なスペースを無くす）")
        self.tight_right_cb.setChecked(True)
        layout.addWidget(self.tight_right_cb)

        layout.addWidget(QLabel("画像の縦横比（幅, 高さ）:"))
        self.figsize_input = QLineEdit("8,6")
        layout.addWidget(self.figsize_input)

        self.save_cb = QCheckBox("画像として保存する")
        self.save_cb.setChecked(True)
        layout.addWidget(self.save_cb)

        self.output_btn = QPushButton("保存先フォルダ選択")
        self.output_btn.clicked.connect(self.select_output_folder)
        self.output_label = QLabel("未選択")
        layout.addWidget(self.output_btn)
        layout.addWidget(self.output_label)

        self.run_btn = QPushButton("グラフ作成")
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
        self.run_btn.clicked.connect(self.generate_graph)
        layout.addWidget(self.run_btn)

        scroll_area.setWidget(inner_widget)
        outer_layout.addWidget(scroll_area)
        self.setLayout(outer_layout)

        self.update_required_highlight()

    def update_required_highlight(self):
        # ファイル・フォルダ未選択で赤
        if not self.file_paths:
            self.select_file_btn.setStyleSheet("background-color: #ff5555;")
            self.select_folder_btn.setStyleSheet("background-color: #ff5555;")
        else:
            self.select_file_btn.setStyleSheet("")
            self.select_folder_btn.setStyleSheet("")
        # 出力先（保存する時のみ）
        if self.save_cb.isChecked():
            if not os.path.isdir(self.output_label.text()):
                self.output_label.setStyleSheet("background-color: #ff5555;")
            else:
                self.output_label.setStyleSheet("")
        else:
            self.output_label.setStyleSheet("")

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
        if folder:
            files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
            self.file_paths = files
            self.update_preview()
            self.update_required_highlight()

    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "CSVファイルを選択", "", "CSV Files (*.csv)")
        if not files:
            folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
            if folder:
                files = [os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".csv")]
        self.file_paths = files
        self.update_preview()
        self.update_required_highlight()

    def clear_files(self):
        self.file_paths = []
        self.preview_text.clear()
        self.xaxis_combo.clear()
        self.yaxis_list.clear()
        self.update_required_highlight()

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "保存先フォルダを選択")
        if folder:
            self.output_label.setText(folder)
        self.update_required_highlight()

    def update_preview(self):
        if not self.file_paths:
            return
        try:
            header = int(self.header_input.text()) if self.header_input.text().isdigit() else 0
            df = pd.read_csv(self.file_paths[0], header=header)
            self.preview_text.setText(df.head(10).to_string(index=False))
            self.xaxis_combo.clear()
            self.xaxis_combo.addItems(df.columns.astype(str))
            self.yaxis_list.clear()
            for col in df.columns:
                self.yaxis_list.addItem(col)
        except Exception as e:
            self.preview_text.setText(f"エラー: {e}")

    def generate_graph(self):
        self.update_required_highlight()
        if not self.file_paths:
            QMessageBox.warning(self, "エラー", "ファイルが選択されていません。")
            return

        if self.save_cb.isChecked() and not os.path.isdir(self.output_label.text()):
            QMessageBox.warning(self, "エラー", "保存先フォルダが選択されていません。")
            return

        header = int(self.header_input.text()) if self.header_input.text().isdigit() else 0
        graph_type = self.graph_type_combo.currentText()
        use_title = self.title_cb.isChecked()
        title_text = self.title_input.text().strip()
        xlabel, _ = QInputDialog.getText(self, "横軸ラベル", "X軸ラベル（空欄で列名）:")
        ylabel, _ = QInputDialog.getText(self, "縦軸ラベル", "Y軸ラベル（空欄でValue / N）:")
        show_grid = self.grid_cb.isChecked()
        show_legend = self.legend_cb.isChecked()
        tight_layout = self.tight_layout_cb.isChecked()
        tight_right = self.tight_right_cb.isChecked()
        figsize_text = self.figsize_input.text().strip()
        try:
            width, height = map(float, figsize_text.split(","))
            figsize = (width, height)
        except:
            figsize = (8, 6)

        custom_legends = [x.strip() for x in self.legend_names_input.text().split(",") if x.strip()]
        custom_colors = [x.strip() for x in self.colors_input.text().split(",") if x.strip()]
        save_folder = self.output_label.text()
        xaxis_col = self.xaxis_combo.currentText()
        selected_items = self.yaxis_list.selectedItems()
        selected_columns = [item.text() for item in selected_items if item.text() != xaxis_col]

        is_separate = self.separate_mode_cb.isChecked()

        for file in self.file_paths:
            df = pd.read_csv(file, header=header)
            if xaxis_col not in df.columns:
                QMessageBox.warning(self, "エラー", f"横軸列 '{xaxis_col}' が見つかりません。")
                continue

            x = df[xaxis_col].values
            cols = selected_columns if selected_columns else [col for col in df.columns if col != xaxis_col]
            legends = custom_legends if len(custom_legends) == len(cols) else cols
            colors = custom_colors if len(custom_colors) == len(cols) else [None] * len(cols)

            if is_separate:
                # CSVファイルごとのサブフォルダ作成
                base = os.path.splitext(os.path.basename(file))[0]
                folder_path = os.path.join(save_folder, base)
                if self.save_cb.isChecked():
                    os.makedirs(folder_path, exist_ok=True)

                for i, col in enumerate(cols):
                    y = df[col].values
                    color = colors[i] if colors[i] else None
                    label = legends[i]

                    plt.figure(figsize=figsize)
                    if graph_type == "折れ線グラフ":
                        plt.plot(x, y, label=label, color=color)
                    elif graph_type == "散布図":
                        plt.scatter(x, y, label=label, color=color)
                    elif graph_type == "棒グラフ":
                        plt.bar(x, y, label=label, color=color)

                    plt.xlabel(xlabel if xlabel else xaxis_col)
                    plt.ylabel(ylabel if ylabel else "Value / N")
                    if use_title:
                        title = f"{title_text}_{col}" if title_text else f"{base}_{col}"
                        plt.title(title)
                    if show_grid:
                        plt.grid(True)
                    if show_legend:
                        plt.legend(frameon=False)
                    if tight_layout:
                        left = np.min(x)
                        right = np.max(x) if tight_right else None
                        plt.xlim(left=left, right=right)

                    if self.save_cb.isChecked():
                        outname = f"{col}_graph.png"
                        outpath = os.path.join(folder_path, outname)
                        plt.savefig(outpath)

                    plt.show()
                    plt.close()



if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = CSVGraphGUI()
    gui.show()
    sys.exit(app.exec_())