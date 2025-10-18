import os
from PyQt5.QtWidgets import (
    QWidget, QLabel, QPushButton, QComboBox, QFileDialog, QVBoxLayout,
    QHBoxLayout, QMessageBox
)
from PyQt5.QtCore import Qt
from PIL import Image
import pygame

SUPPORTED_FORMATS = ['jpg', 'jpeg', 'png', 'bmp', 'tiff', 'gif', 'ico']
OUTPUT_FORMATS = ['JPEG', 'PNG', 'BMP', 'TIFF', 'GIF', 'ICO']

class ImageConverterGUI(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.files = []
        self.output_dir = ""
        self.init_ui()
        self.update_required_highlight()

    def init_ui(self):
        layout = QVBoxLayout()
        # 出力形式
        h_format = QHBoxLayout()
        h_format.addWidget(QLabel("出力形式を選択:"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(OUTPUT_FORMATS)
        h_format.addWidget(self.format_combo)
        layout.addLayout(h_format)

        # ファイル・フォルダ選択（横並びでまとめる）
        file_layout = QHBoxLayout()
        self.file_label = QLabel("選択中の画像: 0 件")
        self.file_label.setMinimumWidth(160)

        file_btn = QPushButton("画像ファイル選択")
        file_btn.clicked.connect(self.select_files)
        folder_btn = QPushButton("フォルダ選択")
        folder_btn.clicked.connect(self.select_folder)
        clear_btn = QPushButton("解除")
        clear_btn.clicked.connect(self.clear_selection)

        file_layout.addWidget(self.file_label)
        file_layout.addWidget(file_btn)
        file_layout.addWidget(folder_btn)
        file_layout.addWidget(clear_btn)
        layout.addLayout(file_layout)

        # 出力先
        output_layout = QHBoxLayout()
        self.output_label = QLabel("保存先: 未設定（デスクトップが使用されます）")
        output_btn = QPushButton("保存先フォルダを選択 / 作成")
        output_btn.clicked.connect(self.select_output_dir)
        output_layout.addWidget(self.output_label)
        output_layout.addWidget(output_btn)
        layout.addLayout(output_layout)

        # 実行ボタン
        self.convert_btn = QPushButton("変換を開始")
        self.convert_btn.setStyleSheet("""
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
        self.convert_btn.clicked.connect(self.convert_images)
        layout.addWidget(self.convert_btn)
        layout.addStretch()
        self.setLayout(layout)

    def update_required_highlight(self):
        # 画像ファイル未選択
        if not self.files:
            self.file_label.setStyleSheet("color:#fff; background:#ff5555;")
        else:
            self.file_label.setStyleSheet("")
        # 出力先未設定
        if not self.output_dir:
            self.output_label.setStyleSheet("color:#fff; background:#ff5555;")
        else:
            self.output_label.setStyleSheet("")

    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "画像ファイルを選択",
            "", "画像ファイル (*.jpg *.jpeg *.png *.bmp *.tiff *.gif *.webp *.ico)"
        )
        if files:
            self.files = files
            self.update_file_label()
        self.update_required_highlight()

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "フォルダを選択")
        if folder:
            files = []
            for filename in os.listdir(folder):
                ext = filename.lower().split('.')[-1]
                if ext in SUPPORTED_FORMATS:
                    files.append(os.path.join(folder, filename))
            self.files = files
            self.update_file_label()
        self.update_required_highlight()

    def clear_selection(self):
        self.files = []
        self.output_dir = ""
        self.file_label.setText("選択中の画像: 0 件")
        self.output_label.setText("保存先: 未設定（デスクトップが使用されます）")
        self.update_required_highlight()

    def select_output_dir(self):
        folder = QFileDialog.getExistingDirectory(self, "出力先フォルダを選択または作成")
        if folder:
            self.output_dir = folder
            self.output_label.setText(f"保存先: {self.output_dir}")
        self.update_required_highlight()

    def update_file_label(self):
        self.file_label.setText(f"選択中の画像: {len(self.files)} 件")
        self.update_required_highlight()

    def convert_images(self):
        self.update_required_highlight()
        if not self.files:
            QMessageBox.critical(self, "エラー", "変換する画像ファイルが選択されていません。")
            return

        if not self.output_dir:
            self.output_dir = os.path.join(os.path.expanduser("~"), "Desktop")
            self.output_label.setText(f"保存先: デスクトップが使用されます（{self.output_dir}）")
            self.update_required_highlight()

        output_format = self.format_combo.currentText()
        output_ext = 'jpg' if output_format == 'JPEG' else output_format.lower()
        count = 0

        for file_path in self.files:
            try:
                with Image.open(file_path) as img:
                    base = os.path.splitext(os.path.basename(file_path))[0]
                    output_path = os.path.join(self.output_dir, f"{base}.{output_ext}")
                    i = 1
                    while os.path.exists(output_path):
                        output_path = os.path.join(self.output_dir, f"{base}_{i}.{output_ext}")
                        i += 1

                    # PIL: jpg/webp/icoはRGB化
                    if output_ext in ['jpg', 'webp', 'ico'] and img.mode != 'RGB':
                        img = img.convert('RGB')
                    if output_ext == 'ico':
                        img = img.resize((256, 256))

                    img.save(output_path, output_format)
                    count += 1
            except Exception as e:
                print(f"変換失敗: {file_path} → {e}")

        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load("sound/level_up.mp3")
        pygame.mixer.music.play()        
        QMessageBox.information(self, "完了", f"{count} 件のファイルを変換しました。")

# （テスト用）直接起動可能
if __name__ == "__main__":
    from PyQt5.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    w = ImageConverterGUI()
    w.show()
    sys.exit(app.exec_())
