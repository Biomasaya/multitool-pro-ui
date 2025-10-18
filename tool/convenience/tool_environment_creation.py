import sys
import os
import platform
import subprocess
import shutil
import requests
from packaging import version as packaging_version
from packaging import specifiers as packaging_specifiers

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPushButton, QLineEdit,
    QComboBox, QTextEdit, QMessageBox, QScrollArea, QGroupBox, QStyle
)
from PyQt5.QtCore import Qt

# --- インターネット接続チェック ---
def check_internet_connection():
    if requests is None:
        return False
    try:
        requests.get("https://pypi.org", timeout=3)
        return True
    except Exception:
        return False

# --- PyQt5用警告ダイアログ（終了せずネット状態だけ管理） ---
def show_warning(title, message, retry_func=None, parent=None):
    print(f"[警告] {message.replace(chr(10), ' ')}")
    app = QApplication.instance() or QApplication(sys.argv)
    if retry_func:
        while True:
            reply = QMessageBox.warning(parent, title, message, QMessageBox.Retry | QMessageBox.Cancel)
            if reply == QMessageBox.Retry:
                if retry_func():
                    if parent: parent.internet_available = True; parent.update_internet_buttons()
                    break
            else:
                # 終了ではなく、ネット機能だけ無効化
                if parent:
                    parent.internet_available = False
                    parent.update_internet_buttons()
                    QMessageBox.information(parent, "オフライン", "インターネットが必要な操作は無効化されました。")
                break
    else:
        QMessageBox.warning(parent, title, message)

# --- Pythonバージョンチェック（終了しない） ---
MIN_PY_MAJOR, MIN_PY_MINOR = 3, 7
MAX_TESTED_VERSION = (3, 11)
def check_python_version(parent=None):
    ver = sys.version_info
    if (ver.major, ver.minor) < (MIN_PY_MAJOR, MIN_PY_MINOR):
        show_warning(
            "Pythonバージョンが古い",
            f"Pythonのバージョンが古いです（現在: {ver.major}.{ver.minor}）\n"
            f"このツールは Python {MIN_PY_MAJOR}.{MIN_PY_MINOR} 以上を推奨します。",
            parent=parent
        )
    if ver >= (MAX_TESTED_VERSION[0], MAX_TESTED_VERSION[1] + 1):
        show_warning(
            "Pythonバージョンの互換性に注意",
            f"現在のPythonバージョンは {ver.major}.{ver.minor} です。\n"
            "一部のライブラリが 3.12以降で正常に動作しない場合があります。\n"
            "Python 3.11.x での動作を確認済みです。",
            parent=parent
        )

# pip チェックとアップグレード
def ensure_pip(parent=None):
    try:
        subprocess.run([sys.executable, "-m", "pip", "--version"], check=True)
    except subprocess.CalledProcessError:
        show_warning("pip が見つかりません", "pip が見つかりませんでした。ensurepip による復旧を試みます...", parent=parent)
        subprocess.check_call([sys.executable, "-m", "ensurepip", "--upgrade"])
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])

# 必須外部モジュール
required = ["requests", "packaging"]
globals_ = globals()
missing_packages = []
for package in required:
    try:
        globals_[package] = __import__(package)
    except ImportError:
        # ネットがなければインストールせず、missing_packagesに追加
        missing_packages.append(package)
        globals_[package] = None  # ダミー代入

if missing_packages:
    print(f"【警告】次のモジュールがありません: {missing_packages}（ネット機能は全停止します）")

requests = globals()["requests"]

# ---- モジュール一覧例（カテゴリごとに編集可）----
modules = [
    "pip", "setuptools", "wheel", "packaging", "typing_extensions", "python-dateutil",
    "numpy", "scipy", "pandas", "matplotlib", "seaborn",
    "opencv-python", "pillow", "imageio", "scikit-image", "pyzbar", "imutils",
    "cvlib", "face-recognition", "dlib", "easyocr", "pytesseract", "mediapipe",
    "scikit-learn", "tensorflow", "keras", "torch", "torchvision", "xgboost",
    "lightgbm", "joblib", "optuna",
    "flask", "fastapi", "uvicorn", "jinja2", "requests", "httpx", "starlette",
    "python-dotenv", "sqlalchemy", "aiofiles", "pydantic", "passlib", "bcrypt",
    "statsmodels", "openpyxl", "xlrd", "xlwt", "tabulate", "pyreadstat", "pingouin"
]

original_modules = modules[:]
alphabetical_modules = sorted(modules)
by_category_modules = modules

current_py_version = f"{sys.version_info.major}.{sys.version_info.minor}"

themes = {
    "ライト": {"bg": "white", "fg": "black"},
    "ダーク": {"bg": "#2e2e2e", "fg": "white"}
}

# バージョン対応関数
def is_version_compatible(mod_name, mod_version, py_version):
    # requestsモジュールがない（またはグローバルrequestsがNone）ならOK扱い
    if requests is None:
        return True
    # オフラインならOK扱い
    try:
        # 簡易的にpypi.orgにアクセスできるか確認
        requests.get("https://pypi.org", timeout=2)
    except Exception:
        return True
    try:
        url = f"https://pypi.org/pypi/{mod_name}/{mod_version}/json"
        resp = requests.get(url, timeout=3)
        if resp.status_code != 200:
            return True
        data = resp.json()
        requires_python = data["info"].get("requires_python")
        if requires_python:
            spec = packaging_specifiers.SpecifierSet(requires_python)
            return packaging_version.parse(py_version) in spec
        return True
    except Exception as e:
        print(f"[整合性チェック失敗] {mod_name}=={mod_version}: {e}")
        return True

class ECGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Python 仮想環境セットアップツール（仮想環境専用）")
        self.setMinimumSize(900, 900)

        self.internet_available = check_internet_connection()
        self.internet_required_buttons = []

        self.theme = "ライト"
        self.checkboxes = {}
        self.version_boxes = {}
        self.version_labels = {}

        main_layout = QVBoxLayout(self)

        # --- 上部入力エリア ---
        upper = QHBoxLayout()
        left_col = QVBoxLayout()
        right_col = QVBoxLayout()

        # 仮想環境名
        left_col.addWidget(QLabel("仮想環境の名前:"))
        self.venv_name_edit = QLineEdit()
        left_col.addWidget(self.venv_name_edit)

        # Pythonバージョン（今はinfoのみ）
        self.python_version_edit = QLineEdit()
        self.python_version_edit.setPlaceholderText("例: 3.9（現状はこのPythonで作成）")
        left_col.addWidget(QLabel("Python本体バージョン（任意・未対応）:"))
        left_col.addWidget(self.python_version_edit)

        # OS
        left_col.addWidget(QLabel("使用しているOS:"))
        self.os_combo = QComboBox()
        self.os_combo.addItems(["macOS", "Windows"])
        left_col.addWidget(self.os_combo)

        # テーマ
        left_col.addWidget(QLabel("テーマ:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["ライト", "ダーク"])
        self.theme_combo.currentTextChanged.connect(self.change_theme)
        left_col.addWidget(self.theme_combo)

        upper.addLayout(left_col)

        # 並び順
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["分類順", "アルファベット順", "元の順番"])
        self.sort_combo.currentTextChanged.connect(self.refresh_modules)
        right_col.addWidget(self.sort_combo)

        upper.addLayout(right_col)
        main_layout.addLayout(upper)

        # --- モジュール選択エリア（スクロールエリア） ---
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.module_frame = QWidget()
        self.module_layout = QVBoxLayout(self.module_frame)
        self.scroll.setWidget(self.module_frame)
        main_layout.addWidget(self.scroll)

        # --- 一括ボタン ---
        btns = QHBoxLayout()
        style = QApplication.style()
        genre_icons = {
            "すべて選択":    style.standardIcon(QStyle.SP_DialogYesButton),
            "すべて解除":    style.standardIcon(QStyle.SP_DialogNoButton),
            "画像処理セット": style.standardIcon(QStyle.SP_FileDialogContentsView),
            "機械学習セット": style.standardIcon(QStyle.SP_ComputerIcon),
            "Web開発セット":  style.standardIcon(QStyle.SP_DriveNetIcon),
            "統計・データ処理": style.standardIcon(QStyle.SP_DialogOpenButton),
        }

        for text, callback in [
            ("すべて選択", self.select_all),
            ("すべて解除", self.deselect_all),
            ("画像処理セット", self.select_img_set),
            ("機械学習セット", self.select_ml_set),
            ("Web開発セット", self.select_web_set),
            ("統計・データ処理", self.select_stats_set),
        ]:
            btn = QPushButton(text)
            btn.setIcon(genre_icons[text])
            btn.setIconSize(btn.iconSize() * 1.3)
            btn.setStyleSheet("""
                font-weight: bold;
                padding: 6px 16px;
                border-radius: 12px;     /* ← 角丸指定 */
                border: 1px solid #888;
                background: #f2f2f2;
            """)
            btn.clicked.connect(callback)
            btns.addWidget(btn)

        main_layout.addLayout(btns)

        # --- モジュールリスト描画 ---
        self.refresh_modules()

        # --- 追加オプション ---
        self.additional_entry = QTextEdit()
        self.description_entry = QTextEdit()

        options = QVBoxLayout()
        options.addWidget(QLabel("追加モジュール（カンマ区切り）:"))
        options.addWidget(self.additional_entry)
        options.addWidget(QLabel("この仮想環境の用途（説明）:"))
        options.addWidget(self.description_entry)

        self.chk_script = QCheckBox("起動スクリプト（.bat / .sh）を生成する")
        self.chk_script.setChecked(True)
        options.addWidget(self.chk_script)
        self.chk_readme = QCheckBox("README.txt を生成する")
        self.chk_readme.setChecked(True)
        options.addWidget(self.chk_readme)
        self.chk_req = QCheckBox("requirements.txt を生成する")
        self.chk_req.setChecked(True)
        options.addWidget(self.chk_req)
        self.chk_jupyter = QCheckBox("Jupyter に仮想環境を登録する")
        options.addWidget(self.chk_jupyter)
        self.chk_incompat = QCheckBox("バージョンの整合性チェックを無視して強制インストールする")
        options.addWidget(self.chk_incompat)
        self.chk_zip = QCheckBox("作成した仮想環境を zip に圧縮する")
        options.addWidget(self.chk_zip)
        main_layout.addLayout(options)

        # --- セットアップ実行ボタン ---
        setup_btn = QPushButton("仮想環境をセットアップ")
        setup_btn.setStyleSheet("""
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
        setup_btn.clicked.connect(self.setup_env)
        main_layout.addWidget(setup_btn)
        self.internet_required_buttons.append(setup_btn)

        # --- 仮想環境専用の注意書き ---
        self.desc_label = QLabel(
            "このツールはグローバル環境を一切変更せず、プロジェクト専用の仮想環境（venv）のみ作成します。\n"
            "pyenv/conda等は将来対応予定。"
        )
        self.desc_label.setStyleSheet("color: gray; font-size: 12px;")
        main_layout.addWidget(self.desc_label)

        self.update_internet_buttons()

        self.apply_theme()  # デフォルトテーマ

        self.setStyleSheet("""
        QPushButton {
            border-radius: 14px;
            padding: 6px 16px;
            font-weight: bold;
        }
        QPushButton:checked {
            background: #e0eaff;
        }
        QLineEdit, QComboBox, QTextEdit {
            border-radius: 10px;
            padding: 4px 8px;
            border: 1px solid #bbb;
        }
        QComboBox QAbstractItemView {
            border-radius: 10px;
        }
        QGroupBox {
            border-radius: 12px;
            border: 1px solid #aaa;
            margin-top: 8px;
            padding: 6px 10px;
        }
        QCheckBox, QLabel {
            border-radius: 6px;
        }
        QScrollArea {
            border: 2px solid #aaa;
            border-radius: 12px;
            background: #f8f8f8;
            margin: 16px 4px;
        }
        QScrollBar:vertical {
            background: #f0f0f0;
            width: 12px;
            border-radius: 6px;
        }
        QScrollBar::handle:vertical {
            background: #ccc;
            border-radius: 6px;
            min-height: 24px;
        }
        """)

    def update_internet_buttons(self):
        # ネット必須ボタンの有効/無効
        for btn in self.internet_required_buttons:
            btn.setEnabled(self.internet_available)
            # グレーアウトっぽく見せる（色も変更）
            if not self.internet_available:
                btn.setStyleSheet("background: #d3d3d3; color: #888;")
            else:
                btn.setStyleSheet("")  # 元に戻す

    # --- テーマ切替 ---
    def change_theme(self, theme=None):
        self.theme = theme or self.theme_combo.currentText()
        self.apply_theme()

    def apply_theme(self):
        c = themes[self.theme]
        self.setStyleSheet(f"background:{c['bg']}; color:{c['fg']};")

    # --- モジュールリスト描画 ---
    def refresh_modules(self):
        while self.module_layout.count():
            item = self.module_layout.takeAt(0)
            widget = item.widget()
            if widget: widget.deleteLater()
        order = self.sort_combo.currentText()
        if order == "元の順番":
            sorted_mods = original_modules
        elif order == "アルファベット順":
            sorted_mods = alphabetical_modules
        else:
            sorted_mods = by_category_modules
        self.checkboxes.clear()
        self.version_boxes.clear()
        self.version_labels.clear()
        for mod in sorted_mods:
            row = QHBoxLayout()
            cb = QCheckBox(mod)
            self.checkboxes[mod] = cb
            row.addWidget(cb)
            ver_box = QComboBox()
            ver_box.setEditable(True)
            ver_box.setMinimumWidth(90)
            ver_box.setInsertPolicy(QComboBox.NoInsert)
            ver_box.lineEdit().editingFinished.connect(lambda m=mod: self.update_version_label_color(m))
            ver_box.activated.connect(lambda idx, m=mod: self.fetch_versions(m))
            self.version_boxes[mod] = ver_box
            row.addWidget(ver_box)
            ver_label = QLabel("")
            ver_label.setStyleSheet("color:gray; font-size:11px;")
            self.version_labels[mod] = ver_label
            row.addWidget(ver_label)
            container = QWidget()
            container.setLayout(row)
            self.module_layout.addWidget(container)

    def update_version_label_color(self, mod):
        # ネットがなければPyPIアクセスせずラベルだけ更新
        if not self.internet_available:
            self.version_labels[mod].setText("オフライン: PyPI未照会")
            self.version_labels[mod].setStyleSheet("color:gray;")
            return

        combo = self.version_boxes[mod]
        selected_ver = combo.currentText().strip()
        label = self.version_labels[mod]

        if not selected_ver:
            label.setText("")
            label.setStyleSheet("color:gray;")
            return

        try:
            url = f"https://pypi.org/pypi/{mod}/{selected_ver}/json"
            resp = requests.get(url, timeout=3)
            if resp.status_code == 200:
                data = resp.json()
                requires_python = data["info"].get("requires_python", "")
                if requires_python:
                    spec = packaging_specifiers.SpecifierSet(requires_python)
                    py_ok = packaging_version.parse(current_py_version) in spec
                    label.setText(f"対応: Python {requires_python}")
                    label.setStyleSheet("color:gray;" if py_ok else "color:red;")
                else:
                    label.setText("対応: 情報なし")
                    label.setStyleSheet("color:gray;")
            else:
                label.setText("PyPI取得エラー")
                label.setStyleSheet("color:orange;")
        except Exception as e:
            label.setText("PyPI取得エラー")
            label.setStyleSheet("color:orange;")
            print(f"[整合性チェック失敗] {mod}=={selected_ver}: {e}")

    def fetch_versions(self, mod):
        if not self.internet_available:
            self.version_labels[mod].setText("オフライン: PyPI未照会")
            return
        try:
            response = requests.get(f"https://pypi.org/pypi/{mod}/json", timeout=3)
            if response.status_code == 200:
                data = response.json()
                versions = sorted(list(data.get("releases", {}).keys()), reverse=True)
                self.version_boxes[mod].clear()
                self.version_boxes[mod].addItems([""] + versions[:20])
                requires_python = data["info"].get("requires_python", "")
                self.version_labels[mod].setText(
                    f"対応: Python {requires_python}" if requires_python else "対応: 情報なし"
                )
        except Exception as e:
            print(f"[バージョン取得失敗] {mod}: {e}")

    def select_all(self):
        for cb in self.checkboxes.values(): cb.setChecked(True)
    def deselect_all(self):
        for cb in self.checkboxes.values(): cb.setChecked(False)
    def select_img_set(self):
        self.select_set([
            "opencv-python", "opencv-contrib-python", "pillow", "imageio", "scikit-image",
            "matplotlib", "numpy", "pyzbar", "tqdm", "imutils", "cvlib", "face-recognition",
            "dlib", "easyocr", "pytesseract", "mediapipe"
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
        ], "統計・データ処理")
    def select_set(self, module_names, msg):
        cnt = 0
        for m in module_names:
            cb = self.checkboxes.get(m)
            if cb: cb.setChecked(True); cnt += 1
        QMessageBox.information(self, msg, f"{cnt} 個のモジュールを選択しました。")

    # --- 仮想環境セットアップ ---
    def setup_env(self):
        # ネットがなければinstall処理をスキップし、オフラインで出来る部分のみ実行
        venv_name = self.venv_name_edit.text() or "venv"
        os_type = self.os_combo.currentText()
        additional = self.additional_entry.toPlainText().strip()
        selected_modules = []

        for mod, cb in self.checkboxes.items():
            if cb.isChecked():
                ver = self.version_boxes[mod].currentText().strip()
                selected_modules.append(f"{mod}=={ver}" if ver else mod)
        if additional:
            selected_modules += [m.strip() for m in additional.split(",") if m.strip()]

        # 標準ライブラリの除外
        try:
            stdlibs = sys.stdlib_module_names
        except AttributeError:
            stdlibs = set()  # Python3.10未満
        original_count = len(selected_modules)
        selected_modules = [m for m in selected_modules if m.split("==")[0] not in stdlibs]
        removed = original_count - len(selected_modules)
        if removed > 0:
            QMessageBox.information(self, "標準ライブラリの除外",
                f"{removed} 件の標準ライブラリが自動的に除外されました。")

        # 仮想環境の作成
        base_dir = os.path.dirname(os.path.abspath(__file__))
        venv_path = os.path.join(base_dir, venv_name)
        if os_type == "Windows":
            venv_python = os.path.join(venv_path, "Scripts", "python.exe")
            pip_cmd = os.path.join(venv_path, "Scripts", "pip.exe")
        else:
            venv_python = os.path.join(venv_path, "bin", "python")
            pip_cmd = os.path.join(venv_path, "bin", "pip")

        try:
            # 仮想環境の作成（ネット不要）
            if not os.path.exists(venv_python):
                subprocess.check_call([sys.executable, "-m", "venv", venv_path])
                QMessageBox.information(self, "仮想環境", f"{venv_name} を作成しました。")

            # ネットが無い場合はここでinstall系を完全スキップ
            if not self.internet_available:
                # requirements.txtなどの生成だけ行い、「インストールは行わない」旨を警告
                if self.chk_req.isChecked():
                    req_path = os.path.join(venv_path, "requirements.txt")
                    with open(req_path, "w", encoding="utf-8") as f:
                        for m in selected_modules:
                            f.write(m + "\n")
                if self.chk_readme.isChecked():
                    readme_path = os.path.join(venv_path, "README.txt")
                    with open(readme_path, "w", encoding="utf-8") as f:
                        f.write(f"仮想環境名: {venv_name}\n")
                        f.write("用途:\n")
                        f.write(self.description_entry.toPlainText().strip() + "\n\n")
                        f.write("主要パッケージ:\n")
                        for m in selected_modules:
                            f.write(f"  - {m}\n")
                if self.chk_script.isChecked():
                    if os_type == "Windows":
                        bat_path = os.path.join(venv_path, "activate_venv.bat")
                        with open(bat_path, "w", encoding="utf-8") as f:
                            f.write(f"@echo off\n")
                            f.write(f"call \"{venv_path}\\Scripts\\activate\"\n")
                            f.write("cmd\n")
                    else:
                        sh_path = os.path.join(venv_path, "activate_venv.sh")
                        with open(sh_path, "w", encoding="utf-8") as f:
                            f.write(f"#!/bin/bash\n")
                            f.write(f"source \"{venv_path}/bin/activate\"\n")
                            f.write("bash\n")
                if self.chk_zip.isChecked():
                    import zipfile
                    zip_path = os.path.join(base_dir, venv_name + ".zip")
                    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                        for root, dirs, files in os.walk(venv_path):
                            for file in files:
                                abs_file = os.path.join(root, file)
                                rel_file = os.path.relpath(abs_file, base_dir)
                                zf.write(abs_file, rel_file)

                QMessageBox.information(self, "オフラインモード", "インターネット未接続のため\nパッケージのインストールは行われませんでした。\nrequirements.txtやREADME等は生成されました。")
                return

            # （↓ここから先はネット接続時のみ実行！）

            # バージョン整合性チェック
            incompatible = []
            for mod_str in selected_modules:
                if "==" in mod_str:
                    mod, ver = mod_str.split("==")
                    if not is_version_compatible(mod, ver, current_py_version):
                        incompatible.append(f"{mod}=={ver}")
            if incompatible and not self.chk_incompat.isChecked():
                QMessageBox.critical(self, "バージョン不整合",
                    f"以下のモジュールは Python {current_py_version} に対応していない可能性があります:\n" +
                    "\n".join(incompatible) +
                    "\n\n整合性を無視したい場合はチェックを入れてください。"
                )
                return

            # pip, パッケージinstall
            subprocess.check_call([venv_python, "-m", "pip", "install", "--upgrade", "pip"])
            if selected_modules:
                subprocess.check_call([pip_cmd, "install"] + selected_modules)

            # requirements.txt
            if self.chk_req.isChecked():
                req_path = os.path.join(venv_path, "requirements.txt")
                with open(req_path, "w", encoding="utf-8") as f:
                    for m in selected_modules:
                        f.write(m + "\n")
            # README.txt
            if self.chk_readme.isChecked():
                readme_path = os.path.join(venv_path, "README.txt")
                with open(readme_path, "w", encoding="utf-8") as f:
                    f.write(f"仮想環境名: {venv_name}\n")
                    f.write("用途:\n")
                    f.write(self.description_entry.toPlainText().strip() + "\n\n")
                    f.write("主要パッケージ:\n")
                    for m in selected_modules:
                        f.write(f"  - {m}\n")
            # 起動用スクリプト
            if self.chk_script.isChecked():
                if os_type == "Windows":
                    bat_path = os.path.join(venv_path, "activate_venv.bat")
                    with open(bat_path, "w", encoding="utf-8") as f:
                        f.write(f"@echo off\n")
                        f.write(f"call \"{venv_path}\\Scripts\\activate\"\n")
                        f.write("cmd\n")
                else:
                    sh_path = os.path.join(venv_path, "activate_venv.sh")
                    with open(sh_path, "w", encoding="utf-8") as f:
                        f.write(f"#!/bin/bash\n")
                        f.write(f"source \"{venv_path}/bin/activate\"\n")
                        f.write("bash\n")
            # Jupyter登録
            if self.chk_jupyter.isChecked():
                subprocess.check_call([pip_cmd, "install", "ipykernel"])
                env_display = venv_name
                subprocess.check_call([
                    venv_python, "-m", "ipykernel", "install", "--user", "--name", env_display,
                    "--display-name", env_display
                ])
            # zip圧縮
            if self.chk_zip.isChecked():
                import zipfile
                zip_path = os.path.join(base_dir, venv_name + ".zip")
                with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for root, dirs, files in os.walk(venv_path):
                        for file in files:
                            abs_file = os.path.join(root, file)
                            rel_file = os.path.relpath(abs_file, base_dir)
                            zf.write(abs_file, rel_file)
            QMessageBox.information(self, "完了", "仮想環境のセットアップが終了しました！")
        except Exception as e:
            QMessageBox.critical(self, "エラー", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = ECGUI()

    if missing_packages:
        QMessageBox.warning(
            win,
            "外部モジュールが見つかりません",
            f"次のモジュールが見つからないためネット機能は全停止します：\n{', '.join(missing_packages)}\n"
            "→ オフライン/ネットワーク未接続の場合もこのままお使いください。"
        )

    check_python_version(win)  # バージョンチェック

    # ↓↓ここがその部分！↓↓
    # ネット接続があればpipチェック。なければスキップ（アプリ起動を優先）
    if win.internet_available:
        try:
            ensure_pip(win)
        except Exception as e:
            QMessageBox.warning(
                win,
                "pip関連エラー",
                f"pipのアップグレード/確認時にエラーが発生しました。\n\n{e}\n\n"
                "ネット未接続またはpipの破損が考えられます。\nこのままご利用いただけます。"
            )
    else:
        QMessageBox.information(
            win,
            "オフラインモード",
            "PyPIへのアクセスができません。\nオフラインモードで起動します。\n\n"
            "インターネットが必要な操作（モジュールのインストール等）は利用できませんが\n"
            "その他の機能は利用可能です。"
        )
        win.internet_available = False
        win.update_internet_buttons()

    win.show()
    print("アプリを起動しました")
    sys.exit(app.exec_())

