import os
import cv2
import numpy as np
from PIL import Image, ImageQt
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QComboBox, QFileDialog,
    QVBoxLayout, QHBoxLayout, QTabWidget, QSlider, QLineEdit, QSpinBox,
    QMessageBox, QGroupBox, QCheckBox, QTextEdit, QProgressBar, QScrollArea
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QGridLayout, QPushButton, QStackedWidget
import pygame

class CustomTabWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()

        # タブ名・実体のペア
        self.tab_names = [
            "リサイズ", "トリミング", "グレースケール",
            "ヒストグラム平坦化", "二値化", "ガウシアン",
            "メディアン", "回転", "反転", "Canny", "モザイク"
        ]
        self.tab_widgets = [
            ResizeTab(), CropTab(), GrayTab(),
            HistEqTab(), ThresholdTab(), GaussianTab(),
            MedianTab(), RotateTab(), FlipTab(), CannyTab(), MosaicTab()
        ]

        # 3つずつ横並び
        grid = QGridLayout()
        self.tab_buttons = []
        for idx, name in enumerate(self.tab_names):
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, i=idx: self.switch_tab(i))
            self.tab_buttons.append(btn)
            grid.addWidget(btn, idx // 3, idx % 3)
        layout.addLayout(grid)

        # スタック切替部分
        self.stack = QStackedWidget()
        for w in self.tab_widgets:
            self.stack.addWidget(w)
        layout.addWidget(self.stack)

        # 最初を選択
        self.tab_buttons[0].setChecked(True)
        self.stack.setCurrentIndex(0)

        self.setLayout(layout)

    def switch_tab(self, idx):
        for i, btn in enumerate(self.tab_buttons):
            btn.setChecked(i == idx)
        self.stack.setCurrentIndex(idx)

SUPPORTED_FORMATS = ['jpg', 'jpeg', 'png', 'bmp', 'tiff', 'gif', 'ico']
OUTPUT_FORMATS = ['JPEG', 'PNG', 'BMP', 'TIFF', 'GIF', 'ICO']

def pil2cv(img):
    '''PIL.Image → OpenCV形式'''
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)

def cv2pil(img):
    '''OpenCV画像(BGR)→PIL.Image(RGB)'''
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

# -------------------- 画像処理本体クラス --------------------
class ImageProcessor:
    """画像処理アルゴリズム集"""
    @staticmethod
    def resize(img, width, height, keep_aspect):
        h, w = img.shape[:2]
        if keep_aspect:
            aspect = w / h
            if width / height > aspect:
                width = int(height * aspect)
            else:
                height = int(width / aspect)
        return cv2.resize(img, (width, height), interpolation=cv2.INTER_AREA)

    @staticmethod
    def crop(img, x, y, w, h):
        return img[y:y+h, x:x+w]

    @staticmethod
    def pad(img, top, bottom, left, right, color=(0,0,0)):
        return cv2.copyMakeBorder(img, top, bottom, left, right, cv2.BORDER_CONSTANT, value=color)

    @staticmethod
    def to_gray(img):
        return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def adjust_brightness_contrast(img, brightness=0, contrast=1.0):
        img = img.astype(np.float32) * contrast + brightness
        img = np.clip(img, 0, 255).astype(np.uint8)
        return img

    @staticmethod
    def histogram_equalization(img):
        if len(img.shape) == 2:
            return cv2.equalizeHist(img)
        else:
            ycrcb = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
            ycrcb[...,0] = cv2.equalizeHist(ycrcb[...,0])
            return cv2.cvtColor(ycrcb, cv2.COLOR_YCrCb2BGR)

    @staticmethod
    def threshold(img, thresh_val):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, result = cv2.threshold(gray, thresh_val, 255, cv2.THRESH_BINARY)
        return result

    @staticmethod
    def gaussian_blur(img, ksize):
        if ksize % 2 == 0: ksize += 1
        return cv2.GaussianBlur(img, (ksize, ksize), 0)

    @staticmethod
    def median_blur(img, ksize):
        if ksize % 2 == 0: ksize += 1
        return cv2.medianBlur(img, ksize)

    @staticmethod
    def bilateral_filter(img, d, sigmaColor, sigmaSpace):
        return cv2.bilateralFilter(img, d, sigmaColor, sigmaSpace)

    @staticmethod
    def add_noise(img, amount):
        noisy = img.copy().astype(np.float32)
        noise = np.random.normal(0, amount, img.shape)
        noisy += noise
        noisy = np.clip(noisy, 0, 255).astype(np.uint8)
        return noisy

    @staticmethod
    def rotate(img, angle):
        h, w = img.shape[:2]
        M = cv2.getRotationMatrix2D((w/2, h/2), angle, 1)
        return cv2.warpAffine(img, M, (w, h))

    @staticmethod
    def flip(img, mode):
        # mode: 1=水平, 0=垂直, -1=両方
        return cv2.flip(img, mode)

    @staticmethod
    def canny(img, th1, th2):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return cv2.Canny(gray, th1, th2)

    @staticmethod
    def sobel(img):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        sobelx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        sobely = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        grad = cv2.magnitude(sobelx, sobely)
        grad = np.clip(grad, 0, 255).astype(np.uint8)
        return grad

    @staticmethod
    def laplacian(img):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        lap = cv2.Laplacian(gray, cv2.CV_64F)
        lap = np.clip(np.abs(lap), 0, 255).astype(np.uint8)
        return lap

    @staticmethod
    def mosaic(img, ksize):
        # ksize: 1以上の整数（大きいほど粗くなる）
        if ksize < 1:
            ksize = 1
        h, w = img.shape[:2]
        # 画像を縮小して再拡大
        small = cv2.resize(img, (w // ksize, h // ksize), interpolation=cv2.INTER_NEAREST)
        mosaic_img = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
        return mosaic_img

# -------------------- 個別タブクラス --------------------
class ResizeTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)

        h = QHBoxLayout()
        h.addWidget(QLabel("幅 / px:"))
        self.width = QSpinBox(); self.width.setRange(1, 4096); self.width.setValue(256)
        h.addWidget(self.width)
        h.addWidget(QLabel("高さ / px:"))
        self.height = QSpinBox(); self.height.setRange(1, 4096); self.height.setValue(256)
        h.addWidget(self.height)
        layout.addLayout(h)

        self.keep_aspect = QCheckBox("アスペクト比を保持")
        self.keep_aspect.setChecked(True)
        layout.addWidget(self.keep_aspect)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "width": self.width.value(),
            "height": self.height.value(),
            "keep_aspect": self.keep_aspect.isChecked()
        }

class CropTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("x:"))
        self.x = QSpinBox(); self.x.setRange(0, 4096)
        h.addWidget(self.x)
        h.addWidget(QLabel("y:"))
        self.y = QSpinBox(); self.y.setRange(0, 4096)
        h.addWidget(self.y)
        h.addWidget(QLabel("幅 / px:"))
        self.w = QSpinBox(); self.w.setRange(1, 4096); self.w.setValue(128)
        h.addWidget(self.w)
        h.addWidget(QLabel("高さ / px:"))
        self.h = QSpinBox(); self.h.setRange(1, 4096); self.h.setValue(128)
        h.addWidget(self.h)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "x": self.x.value(),
            "y": self.y.value(),
            "w": self.w.value(),
            "h": self.h.value()
        }

class MosaicTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("モザイクの粗さ:"))
        self.ksize = QSpinBox(); self.ksize.setRange(1, 64); self.ksize.setValue(8)
        h.addWidget(self.ksize)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "ksize": self.ksize.value()
        }

class GrayTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        self.setLayout(layout)

    def get_params(self):
        return {"enabled": self.enable.isChecked()}

class HistEqTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        self.setLayout(layout)

    def get_params(self):
        return {"enabled": self.enable.isChecked()}

class ThresholdTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("閾値:"))
        self.thresh = QSpinBox(); self.thresh.setRange(0,255); self.thresh.setValue(127)
        h.addWidget(self.thresh)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "thresh": self.thresh.value()
        }

# --- ガウシアンフィルタタブ ---
class GaussianTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("カーネルサイズ / px:"))
        self.ksize = QSpinBox(); self.ksize.setRange(1, 99); self.ksize.setValue(5)
        h.addWidget(self.ksize)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "ksize": self.ksize.value()
        }

# --- メディアンフィルタタブ ---
class MedianTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("カーネルサイズ / px:"))
        self.ksize = QSpinBox(); self.ksize.setRange(1, 99); self.ksize.setValue(3)
        h.addWidget(self.ksize)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "ksize": self.ksize.value()
        }

# --- 回転タブ ---
class RotateTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("回転角 / deg:"))
        self.angle = QSpinBox(); self.angle.setRange(-360, 360); self.angle.setValue(0)
        h.addWidget(self.angle)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "angle": self.angle.value()
        }

# --- 反転タブ ---
class FlipTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("反転モード:"))
        self.mode = QComboBox()
        self.mode.addItems(["水平", "垂直", "両方"])
        h.addWidget(self.mode)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "mode": self.mode.currentIndex()  # 0=水平, 1=垂直, 2=両方
        }

# --- Cannyエッジタブ ---
class CannyTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        self.enable = QCheckBox("この処理を有効化")
        layout.addWidget(self.enable)
        h = QHBoxLayout()
        h.addWidget(QLabel("閾値1:"))
        self.th1 = QSpinBox(); self.th1.setRange(0, 255); self.th1.setValue(100)
        h.addWidget(self.th1)
        h.addWidget(QLabel("閾値2:"))
        self.th2 = QSpinBox(); self.th2.setRange(0, 255); self.th2.setValue(200)
        h.addWidget(self.th2)
        layout.addLayout(h)
        self.setLayout(layout)

    def get_params(self):
        return {
            "enabled": self.enable.isChecked(),
            "th1": self.th1.value(),
            "th2": self.th2.value()
        }


# -------------------- メインウィンドウ --------------------
class ImageGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.files = []
        self.output_dir = ""
        self.current_img = None  # 1枚プレビュー用
        self.init_ui()
        self.update_required_highlight()

    def init_ui(self):
        self.setWindowTitle("汎用画像処理ツール")
        main_layout = QHBoxLayout()

        # ------------------- 左側レイアウト -------------------
        left_layout = QVBoxLayout()

        # -------- 左側：画像ファイル選択とプレビュー --------
        file_layout = QHBoxLayout()
        self.file_label = QLabel("画像ファイル未選択")
        self.file_select_btn = QPushButton("画像ファイル選択")
        self.file_select_btn.clicked.connect(self.select_files)
        self.file_clear_btn = QPushButton("解除")
        self.file_clear_btn.clicked.connect(self.clear_file_selection)
        file_layout.addWidget(self.file_label)
        file_layout.addWidget(self.file_select_btn)
        file_layout.addWidget(self.file_clear_btn)
        left_layout.addLayout(file_layout)

        # ---- フォルダ選択 ----
        folder_layout = QHBoxLayout()
        self.folder_label = QLabel("フォルダ未選択")
        self.folder_select_btn = QPushButton("フォルダ選択")
        self.folder_select_btn.clicked.connect(self.select_folder)
        self.folder_clear_btn = QPushButton("解除")
        self.folder_clear_btn.clicked.connect(self.clear_folder_selection)
        folder_layout.addWidget(self.folder_label)
        folder_layout.addWidget(self.folder_select_btn)
        folder_layout.addWidget(self.folder_clear_btn)
        left_layout.addLayout(folder_layout)

        # ---- プレビュー ----
        self.preview = QLabel("プレビュー\n(1枚目表示)", alignment=Qt.AlignCenter)
        self.preview.setFixedSize(256,256)
        left_layout.addWidget(self.preview)
        left_layout.addStretch()

        # -------- 右側：処理タブ・出力 --------
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)

        # 出力形式・保存先
        out_layout = QHBoxLayout()
        out_layout.addWidget(QLabel("出力形式:"))
        self.format_combo = QComboBox()
        self.format_combo.addItems(OUTPUT_FORMATS)
        out_layout.addWidget(self.format_combo)

        self.output_btn = QPushButton("保存先を指定")
        self.output_btn.clicked.connect(self.select_output_dir)
        out_layout.addWidget(self.output_btn)
        right_layout.addLayout(out_layout)
        self.output_label = QLabel("保存先: 未設定（デスクトップが使用されます）")
        right_layout.addWidget(self.output_label)

        self.custom_tabs = CustomTabWidget()
        right_layout.addWidget(self.custom_tabs)

        # ★ここに全処理説明ボタンを追加
        self.explain_btn = QPushButton("全処理の説明を見る")
        self.explain_btn.clicked.connect(self.show_all_explanation)
        right_layout.addWidget(self.explain_btn)

        # 実行ボタンなど
        self.progress = QProgressBar()
        right_layout.addWidget(self.progress)

        self.log_box = QTextEdit(); self.log_box.setReadOnly(True)
        right_layout.addWidget(self.log_box)

        h = QHBoxLayout()
        self.convert_btn = QPushButton("変換を開始")
        self.convert_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50; color: white; border-radius: 12px;
                padding: 10px 24px; font-size: 16px; font-weight: bold; border: none;
            }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:pressed { background-color: #357a38; }
        """)
        self.convert_btn.clicked.connect(self.convert_images)
        h.addWidget(self.convert_btn)
        right_layout.addLayout(h)

        # ---- スクロールエリアでラップ ----
        scroll_area = QScrollArea()
        scroll_area.setWidget(right_widget)
        scroll_area.setWidgetResizable(True)

        main_layout.addLayout(left_layout, 1)
        main_layout.addWidget(scroll_area, 2)  # ←ココを addWidget に変更！

        self.setLayout(main_layout)
        self.setMinimumSize(850, 500)

    def update_required_highlight(self):
        # 画像ファイル未選択
        if not self.files:
            self.file_label.setStyleSheet("color:#fff; background:#ff5555;")
            self.file_select_btn.setStyleSheet("background:#ff5555; color:#fff;")
        else:
            self.file_label.setStyleSheet("")
            self.file_select_btn.setStyleSheet("")
        # 出力先未設定
        if not self.output_dir:
            self.output_label.setStyleSheet("color:#fff; background:#ff5555;")
            self.output_btn.setStyleSheet("background:#ff5555; color:#fff;")
        else:
            self.output_label.setStyleSheet("")
            self.output_btn.setStyleSheet("")

    def show_all_explanation(self):
        QMessageBox.information(
            self, "各処理の簡易説明",
            "■ リサイズ\n画像の大きさ（幅・高さ）を指定したピクセル数に変更します。\n"
            "■ トリミング\n画像の一部を切り抜きます。座標と範囲を指定します。\n"
            "■ グレースケール\n画像を白黒（明暗だけ）の画像に変換します。\n"
            "■ ヒストグラム平坦化\n画像全体の明るさ分布を均一化して見やすくします。\n"
            "■ 二値化\n指定した閾値で白黒の2値画像にします。\n"
            "■ ガウシアン\n画像をぼかしてノイズを減らします。\n"
            "■ メディアン\n点ノイズを除去し、輪郭は保ったまま平滑化します。\n"
            "■ 回転\n画像全体を指定した角度だけ回転します。\n"
            "■ 反転\n画像を左右・上下・両方反転します（鏡映画像）。\n"
            "■ Canny\n画像から輪郭（エッジ）を抽出します。\n"
            "■ モザイク\n画像全体を粗くぼかしてプライバシー保護などに使います。"
        )

    # --- 選択イベント群の修正版 ---
    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "画像ファイルを選択",
            "", "画像ファイル (*.jpg *.jpeg *.png *.bmp *.tiff *.gif *.ico)"
        )
        if files:
            self.files = files
            self.file_label.setText(f"画像ファイル: {len(files)}件選択")
            self.folder_label.setText("フォルダ未選択")
            self.show_preview(self.files[0])
        else:
            self.file_label.setText("画像ファイル未選択")
        self.update_required_highlight()

    def clear_file_selection(self):
        self.files = []
        self.file_label.setText("画像ファイル未選択")
        self.preview.setPixmap(QPixmap())
        self.current_img = None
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
            self.folder_label.setText(f"フォルダ: {os.path.basename(folder)} ({len(files)}件)")
            self.file_label.setText("画像ファイル未選択")
            if files:
                self.show_preview(self.files[0])
            else:
                self.preview.setPixmap(QPixmap())
        else:
            self.folder_label.setText("フォルダ未選択")
        self.update_required_highlight()

    def clear_folder_selection(self):
        self.files = []
        self.folder_label.setText("フォルダ未選択")
        self.preview.setPixmap(QPixmap())
        self.current_img = None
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

    def show_preview(self, img_path):
        try:
            img = Image.open(img_path)
            img.thumbnail((256,256))
            qt_img = ImageQt.ImageQt(img)
            pix = QPixmap.fromImage(qt_img)
            self.preview.setPixmap(pix)
            self.current_img = img_path
        except Exception as e:
            self.preview.setText("プレビューエラー")

    def log(self, msg):
        self.log_box.append(msg)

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
        self.progress.setMaximum(len(self.files))
        self.progress.setValue(0)
        self.log_box.clear()

        tab_widgets = self.custom_tabs.tab_widgets
        resize_params    = tab_widgets[0].get_params()
        crop_params      = tab_widgets[1].get_params()
        gray_params      = tab_widgets[2].get_params()
        histeq_params    = tab_widgets[3].get_params()
        thresh_params    = tab_widgets[4].get_params()
        gaussian_params  = tab_widgets[5].get_params()
        median_params    = tab_widgets[6].get_params()
        rotate_params    = tab_widgets[7].get_params()
        flip_params      = tab_widgets[8].get_params()
        canny_params     = tab_widgets[9].get_params()
        mosaic_params    = tab_widgets[10].get_params()

        for i, file_path in enumerate(self.files):
            try:
                img = cv2.imread(file_path)
                if img is None:
                    raise Exception("画像ファイルの読み込みに失敗")

                if resize_params['enabled']:
                    img = ImageProcessor.resize(
                        img, resize_params['width'], resize_params['height'],
                        resize_params['keep_aspect'])
                if crop_params['enabled']:
                    img = ImageProcessor.crop(
                        img, crop_params['x'], crop_params['y'],
                        crop_params['w'], crop_params['h'])
                if gray_params['enabled']:
                    img = ImageProcessor.to_gray(img)
                    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                if histeq_params['enabled']:
                    img = ImageProcessor.histogram_equalization(img)
                if thresh_params['enabled']:
                    img = ImageProcessor.threshold(img, thresh_params['thresh'])
                    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                if gaussian_params['enabled']:
                    img = ImageProcessor.gaussian_blur(img, gaussian_params['ksize'])
                if median_params['enabled']:
                    img = ImageProcessor.median_blur(img, median_params['ksize'])
                if rotate_params['enabled'] and rotate_params['angle'] != 0:
                    img = ImageProcessor.rotate(img, rotate_params['angle'])
                if flip_params['enabled']:
                    mode_dict = {0: 1, 1: 0, 2: -1}
                    img = ImageProcessor.flip(img, mode_dict[flip_params['mode']])
                if canny_params['enabled']:
                    img = ImageProcessor.canny(img, canny_params['th1'], canny_params['th2'])
                    img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                if mosaic_params['enabled']:
                    img = ImageProcessor.mosaic(img, mosaic_params['ksize'])

                # 保存
                base = os.path.splitext(os.path.basename(file_path))[0]
                output_path = os.path.join(self.output_dir, f"{base}.{output_ext}")
                k = 1
                while os.path.exists(output_path):
                    output_path = os.path.join(self.output_dir, f"{base}_{k}.{output_ext}")
                    k += 1

                pil_img = cv2pil(img)
                if output_ext in ['jpg', 'jpeg', 'webp', 'ico'] and pil_img.mode != 'RGB':
                    pil_img = pil_img.convert('RGB')
                if output_ext == 'ico':
                    pil_img = pil_img.resize((256, 256))
                pil_img.save(output_path, output_format)
                self.log(f"変換成功: {output_path}")
                count += 1

            except Exception as e:
                self.log(f"変換失敗: {file_path} → {e}")

            self.progress.setValue(i+1)
        if not pygame.mixer.get_init():
            pygame.mixer.init()
        pygame.mixer.music.load("sound/level_up.mp3")
        pygame.mixer.music.play()
        QMessageBox.information(self, "完了", f"{count} 件のファイルを変換しました。")

# -------------------- 起動 --------------------
if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = ImageGUI()
    w.show()
    sys.exit(app.exec_())
