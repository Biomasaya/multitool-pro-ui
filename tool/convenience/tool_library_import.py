import sys, os, subprocess, platform, shutil
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPushButton, QComboBox, QTextEdit, QMessageBox, QScrollArea
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QStyle

# --- pip診断と修復 ---
def ensure_pip_available():
    try:
        subprocess.run([sys.executable, "-m", "pip", "--version"], check=True, stdout=subprocess.PIPE)
        return True
    except Exception:
        try:
            subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])
            subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])
            return True
        except Exception as e:
            QMessageBox.critical(None, "pip修復失敗", f"pipを修復できませんでした: {e}")
            return False

# --- 権限の検出 ---
def is_admin():
    if os.name == "nt":
        import ctypes
        return ctypes.windll.shell32.IsUserAnAdmin()
    else:
        return os.getuid() == 0

def admin_help_text():
    if os.name == "nt":
        return "管理者権限で実行してください（右クリック→管理者として実行）。"
    else:
        return "sudoで実行してください（例: sudo python3 ファイル名.py）。"

# --- ネットワークチェック ---
def check_internet():
    import requests
    try:
        requests.get("https://pypi.org", timeout=3)
        return True
    except Exception:
        return False

# --- モジュール一覧（例: 主要100件、用途セットも用意） ---
pip_modules = [
    # --- 科学計算/データ処理 ---
    ("numpy", ""),
    ("scipy", ""),
    ("pandas", ""),
    ("matplotlib", ""),
    ("seaborn", ""),
    ("openpyxl", ""),
    ("xlrd", ""),
    ("xlwt", ""),
    ("tabulate", ""),
    ("pyreadstat", ""),
    ("pingouin", ""),
    ("statsmodels", ""),

    # --- 機械学習/ディープラーニング ---
    ("scikit-learn", ""),
    ("xgboost", ""),
    ("lightgbm", ""),
    ("joblib", ""),
    ("optuna", ""),
    ("tensorflow", ""),
    ("keras", ""),
    ("torch", ""),
    ("torchvision", ""),

    # --- 画像処理/画像認識 ---
    ("opencv-python", ""),
    ("opencv-contrib-python", ""),
    ("pillow", ""),
    ("imageio", ""),
    ("scikit-image", ""),
    ("pyzbar", ""),
    ("tqdm", ""),
    ("imutils", ""),
    ("cvlib", ""),
    ("face-recognition", ""),
    ("dlib", ""),
    ("easyocr", ""),
    ("pytesseract", ""),
    ("mediapipe", ""),
    ("rembg", ""),
    ("pyvips", ""),
    ("wand", ""),
    ("tifffile", ""),
    ("colormath", ""),

    # --- Webアプリ/通信 ---
    ("flask", ""),
    ("fastapi", ""),
    ("uvicorn", ""),
    ("jinja2", ""),
    ("requests", ""),
    ("httpx", ""),
    ("starlette", ""),
    ("python-dotenv", ""),
    ("sqlalchemy", ""),
    ("aiofiles", ""),
    ("pydantic", ""),
    ("passlib", ""),
    ("bcrypt", ""),

    # --- UI/アプリ ---
    ("PyQt5", ""),
    ("tkinterdnd2", ""),
    ("PySimpleGUI", ""),

    # --- Jupyter/ノートブック ---
    ("jupyter", ""),
    ("notebook", ""),
    ("jupyterlab", ""),

    # --- テスト/品質管理 ---
    ("pytest", ""),
    ("coverage", ""),
    ("tox", ""),
    ("black", ""),
    ("flake8", ""),

    # --- 便利・ユーティリティ ---
    ("pyyaml", ""),
    ("python-dateutil", ""),
    ("typing_extensions", ""),
    ("packaging", ""),
    ("setuptools", ""),
    ("wheel", ""),
    ("pip", ""),

    # --- BeautifulSoup/クローリング ---
    ("beautifulsoup4", ""),
    ("lxml", ""),
    ("html5lib", ""),

    # --- データベース ---
    ("pymysql", ""),
    ("psycopg2-binary", ""),
    ("redis", ""),

    # --- その他 ---
    ("networkx", ""),
    ("sympy", ""),
    ("pytest-cov", ""),
    ("requests-oauthlib", ""),
    ("oauthlib", ""),
    ("tweepy", ""),
    ("openai", ""),
]


# --- メインGUI ---
class LIGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Python pip ライブラリ一括インストール")
        self.setMinimumSize(650, 500)
        self.layout = QVBoxLayout(self)

        # --- 一括操作ボタン ---
        btn_layout = QHBoxLayout()
        style = QApplication.style()

        # 名前と関数ペア
        btn_info = [
            ("すべて選択", self.select_all),
            ("すべて解除", self.deselect_all),
            ("画像処理セット", self.select_img_set),
            ("機械学習セット", self.select_ml_set),
            ("Web開発セット", self.select_web_set),
            ("統計・データ処理セット", self.select_stats_set),
        ]

        # アイコン割り当て辞書
        genre_icons = {
            "すべて選択":    style.standardIcon(QStyle.SP_DialogYesButton),
            "すべて解除":    style.standardIcon(QStyle.SP_DialogNoButton),
            "画像処理セット": style.standardIcon(QStyle.SP_FileDialogContentsView),
            "機械学習セット": style.standardIcon(QStyle.SP_ComputerIcon),
            "Web開発セット":  style.standardIcon(QStyle.SP_DriveNetIcon),
            "統計・データ処理セット": style.standardIcon(QStyle.SP_DialogOpenButton),
        }

        for label, func in btn_info:
            btn = QPushButton(label)
            if label in genre_icons:
                btn.setIcon(genre_icons[label])
            btn.clicked.connect(func)
            btn_layout.addWidget(btn)
        self.layout.addLayout(btn_layout)

        # バージョン/OS警告
        ver = f"{sys.version_info.major}.{sys.version_info.minor}"
        if sys.version_info < (3, 7):
            QMessageBox.warning(self, "警告", f"Python {ver} はサポート終了です")
        if not ensure_pip_available():
            sys.exit()

        # 権限確認
        if not is_admin():
            QMessageBox.warning(self, "権限", f"ライブラリインポートにおいて、インストール失敗時は {admin_help_text()}")

        # ネット
        if not check_internet():
            QMessageBox.critical(self, "ネットワーク", "PyPIにアクセスできません。ネット接続を確認してください")
            sys.exit()

        self.checkboxes = {}
        mod_area = QScrollArea()
        mod_widget = QWidget()
        mod_layout = QVBoxLayout(mod_widget)
        for name, ver in pip_modules:
            row = QHBoxLayout()
            cb = QCheckBox(name)
            row.addWidget(cb)
            version_input = QComboBox()
            version_input.setEditable(True)
            version_input.addItem(ver)
            row.addWidget(version_input)
            self.checkboxes[name] = (cb, version_input)
            mod_layout.addLayout(row)
        mod_area.setWidgetResizable(True)
        mod_area.setWidget(mod_widget)
        self.layout.addWidget(mod_area)

        # 追加パッケージ入力欄（1度だけ追加！）
        self.additional = QTextEdit()
        self.additional.setPlaceholderText("追加でインストールしたいパッケージ（カンマ区切り, バージョン指定可）")
        self.layout.addWidget(self.additional)

        # 実行ログ（1度だけ追加！）
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.layout.addWidget(self.log)

        # インストールボタン（1度だけ追加！）
        btn = QPushButton("インストール実行")
        btn.setStyleSheet("""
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
        btn.clicked.connect(self.install_packages)
        self.layout.addWidget(btn)

    # --- 一括操作 ---
    def select_all(self):
        for cb, _ in self.checkboxes.values():
            cb.setChecked(True)
    def deselect_all(self):
        for cb, _ in self.checkboxes.values():
            cb.setChecked(False)
    def select_img_set(self):
        self.select_set([
            "opencv-python", "opencv-contrib-python", "pillow", "imageio", "scikit-image",
            "matplotlib", "numpy", "pyzbar", "tqdm", "imutils", "cvlib", "face-recognition",
            "dlib", "easyocr", "pytesseract", "mediapipe", "rembg", "pyvips", "wand", "tifffile", "colormath"
        ], "画像処理セット")
    def select_ml_set(self):
        self.select_set([
            "numpy", "pandas", "scikit-learn", "matplotlib", "seaborn",
            "tensorflow", "keras", "torch", "torchvision", "xgboost",
            "lightgbm", "joblib", "tqdm", "optuna"
        ], "機械学習セット")
    def select_web_set(self):
        self.select_set([
            "flask", "fastapi", "uvicorn", "jinja2", "requests",
            "httpx", "starlette", "python-dotenv", "sqlalchemy",
            "aiofiles", "pydantic", "passlib", "bcrypt"
        ], "Web開発セット")
    def select_stats_set(self):
        self.select_set([
            "numpy", "pandas", "scipy", "matplotlib", "seaborn",
            "statsmodels", "openpyxl", "xlrd", "xlwt", "tabulate",
            "pyreadstat", "pingouin"
        ], "統計・データ処理セット")
    def select_set(self, module_names, msg):
        cnt = 0
        for m in module_names:
            # 無ければ自動で追加
            if m not in self.checkboxes:
                cb = QCheckBox(m)
                version_input = QComboBox()
                version_input.setEditable(True)
                version_input.addItem("")
                self.checkboxes[m] = (cb, version_input)
                # 追加位置は適宜。ここでは一番下に追加
                layout = self.layout.itemAt(1).widget().layout()
                row = QHBoxLayout()
                row.addWidget(cb)
                row.addWidget(version_input)
                layout.addLayout(row)
            cb, _ = self.checkboxes[m]
            cb.setChecked(True)
            cnt += 1
        QMessageBox.information(self, msg, f"{cnt} 個のモジュールを選択しました。")

    def install_packages(self):
        selected = []
        for name, (cb, vbox) in self.checkboxes.items():
            if cb.isChecked():
                v = vbox.currentText().strip()
                if v and v != name:
                    selected.append(f"{name}=={v}")
                else:
                    selected.append(name)
        additional = self.additional.toPlainText().strip()
        if additional:
            selected += [x.strip() for x in additional.split(",") if x.strip()]
        if not selected:
            QMessageBox.warning(self, "注意", "インストール対象が選択されていません")
            return
        self.log.append(f"【pip install {' '.join(selected)}】")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install"] + selected,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8"
            )
            self.log.append(result.stdout)
            if result.returncode == 0:
                self.log.append("✅ インストール完了")
                # pip freezeで確認
                freeze = subprocess.run([sys.executable, "-m", "pip", "freeze"], stdout=subprocess.PIPE, encoding="utf-8")
                self.log.append("【インストール済みパッケージ一覧】\n" + freeze.stdout)
            else:
                self.log.append("❌ エラー発生")
                self.log.append("【トラブル時のFAQ】\n" +
                    "・管理者権限で再実行\n" +
                    "・pipやsetuptools, wheelのアップグレード\n" +
                    "・--use-deprecated=legacy-resolver を使う\n" +
                    "・PyPIの障害確認 https://status.python.org/\n" +
                    "・エラーメッセージを検索/共有\n"
                )
        except Exception as e:
            self.log.append(f"インストール時例外: {e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = LIGUI()
    win.show()
    sys.exit(app.exec_())
