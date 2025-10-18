# -*- coding: utf-8 -*-
"""
MultiTool Pro UI (PyQt5)
- プロっぽい見た目（Fusion + カスタムスタイルシート）
- 左サイドは検索付きのツリー（ジャンル > ツール）
- ツールは“遅延ロード”（選択されたときに import / 生成）
- お気に入り機能（⭐ ボタン / QSettings に保存）
- ステータスバー、コマンドパレット（Ctrl+K）
- 背景は白（ライトテーマ固定）
- 既存ツールが無い／import 失敗時はダミー画面を自動表示
- 起動時＆メニューから、pip と対象モジュールのアップデート可否を GUI で確認
- 互換優先プロファイル（主要ライブラリは互換性重視でバージョン固定）

依存: PyQt5
既存ツール群は "tool.*" パッケージにある想定（レポ構成に合わせてください）。
"""

import sys
import os
import traceback
import importlib
import ensurepip
import subprocess
from typing import Dict, Optional, List

from PyQt5.QtCore import Qt, QSettings, QSize
from PyQt5.QtGui import QIcon, QFont, QKeySequence
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTreeWidget, QTreeWidgetItem,
    QLineEdit, QLabel, QStackedWidget, QToolBar, QAction, QMenu, QStyle, QMessageBox, QDialog, QListWidget,
    QListWidgetItem, QPushButton, QStatusBar
)

# ---------------------------
# pip 更新・インポート管理（起動時に確認）
# ---------------------------
# 対象パッケージ: ユーザー指定の“統合からアクセスする”モジュール群に対応
#   - 標準ライブラリやプロジェクト内モジュール（board.*, pieces.*, player.* など）は pip 対象外
# 互換優先プロファイル（NumPy 1.26 系ベース）に固定
PIP_SPEC: Dict[str, List[List[str]]] = {
    # pip指定文字列: [(import_path, alias), ...]
    "PyQt5==5.15.11": [["PyQt5", "PyQt5"], ["PyQt5.QtWidgets", "QtWidgets"], ["PyQt5.QtCore", "QtCore"], ["PyQt5.QtGui", "QtGui"]],
    "numpy==1.26.4": [["numpy", "np"]],
    "pandas==2.2.3": [["pandas", "pd"]],
    "matplotlib==3.10.1": [["matplotlib.pyplot", "plt"], ["matplotlib.animation", "mpl_animation"]],
    "scipy==1.16.2": [["scipy.signal", "signal"], ["scipy.spatial.transform", "spatial_transform"], ["scipy.optimize", "optimize"]],
    "pycwt==0.4.0b0": [["pycwt", "wavelet"]],
    "pygame==2.6.1": [["pygame", "pygame"]],
    "pillow==11.2.1": [["PIL.Image", "Image"]],
    "opencv-python==4.11.0.86": [["cv2", "cv2"]],
    "vtk==9.5.2": [["vtk", "vtk"], ["vtk.qt.QVTKRenderWindowInteractor", "QVTKRenderWindowInteractor"]],
    "statsmodels==0.14.5": [["statsmodels.api", "sm"], ["statsmodels.formula.api", "smf"], ["statsmodels.stats.multicomp", "multicomp"]],
    "scikit-posthocs==0.11.4": [["scikit_posthocs", "sp"]],
}


def _ask_yes_no(parent, title: str, text: str) -> bool:
    btn = QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    return btn == QMessageBox.Yes


def _ensure_pip(parent=None) -> bool:
    try:
        import pip  # noqa: F401
        return True
    except Exception:
        try:
            ensurepip.bootstrap()
            QMessageBox.information(parent, "pip セットアップ", "pip をインストールしました。")
            return True
        except Exception as e:
            QMessageBox.warning(parent, "pip セットアップ失敗", str(e))
            return False


def _install_and_import_selected(packages: List[str], upgrade: bool, parent=None) -> Dict[str, str]:
    """
    選択された pip パッケージをインストール/アップグレードし、対応モジュールを import する。
    戻り値: {pkg: "ok" | "fail: ..."}
    """
    results: Dict[str, str] = {}
    for pkg in packages:
        args = [sys.executable, "-m", "pip", "install"]
        if upgrade:
            args.append("--upgrade")
        args.append(pkg)
        try:
            subprocess.check_call(args)
            results[pkg] = "ok"
        except Exception as e:
            results[pkg] = f"fail: {e}"
        # import 試行（失敗しても続行）
        for mod_path, alias in PIP_SPEC.get(pkg, []):
            try:
                module = importlib.import_module(mod_path)
                globals()[alias] = module
            except Exception:
                pass
    return results


def maybe_prompt_package_update(parent=None):
    """起動時に pip/対象モジュールの更新可否を確認し、必要なら実行。"""
    if not _ensure_pip(parent):
        return

    # pip 自体のアップデート
    if _ask_yes_no(parent, "pip アップデート", "pip をアップデートしますか？"):
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])
            QMessageBox.information(parent, "pip", "pip をアップグレードしました。")
        except Exception as e:
            QMessageBox.warning(parent, "pip", f"pip のアップグレードに失敗: {e}")

    # 対象モジュールまとめて更新（互換優先で固定バージョン）
    title = "パッケージ更新"
    body = (
        "対象モジュール（研究ツール群で使用）を\n"
        "互換優先プロファイルでアップデートしますか？\n\n"
        "対象: " + ", ".join(PIP_SPEC.keys())
    )
    if _ask_yes_no(parent, title, body):
        res = _install_and_import_selected(list(PIP_SPEC.keys()), upgrade=True, parent=parent)
        ok = [k for k, v in res.items() if v == "ok"]
        ng = {k: v for k, v in res.items() if v != "ok"}

        msg_lines = []
        msg_lines.append("✅ 成功: " + (", ".join(ok) if ok else "なし"))
        if ng:
            msg_lines.append("❌ 失敗:\n" + "\n".join(f"- {k}: {v}" for k, v in ng.items()))
        QMessageBox.information(parent, "更新結果", "\n".join(msg_lines))


# ---------------------------
# ツール定義（あなたの実装に合わせて調整）
# module_path:ClassName の形式で指定。必要に応じて追加・修正してください。
# ---------------------------
TOOL_SPEC: Dict[str, List[Dict[str, str]]] = {
    "ファイル操作": [
        {"name": "ファイル変換", "loader": "tool.file.tool_file_converter:FileConverterGUI"},
        {"name": "ファイル削除", "loader": "tool.file.tool_file_deleter:FileDeleterGUI"},
        {"name": "データ整形", "loader": "tool.file.tool_data_cleaning:DataCleaningGUI"},
    ],
    "画像操作": [
        {"name": "画像変換", "loader": "tool.image.tool_image_converter:ImageConverterGUI"},
        {"name": "汎用操作", "loader": "tool.image.tool_image:ImageGUI"},
    ],
    "TRCデータ処理": [
        {"name": "NaN検査", "loader": "tool.trc.tool_trc_nan:TrcNaNCheckerGUI"},
        {"name": "指定列以降削除", "loader": "tool.trc.tool_trc_deleter:TrcDeleterGUI"},
        {"name": "For_Opensim", "loader": "tool.trc.tool_trc_OpenSim:TrcOpenSimGUI"},
        {"name": "フィルタリング", "loader": "tool.trc.tool_trc_filter:TrcFilterGUI"},
        {"name": "one_marker", "loader": "tool.trc.tool_trc_one_marker:OneMarkerGUI"},
        {"name": "3次元スプライン補完", "loader": "tool.trc.tool_trc_spline:TrcSplineGUI"},
        {"name": "3次元スプライン補完（正規化）", "loader": "tool.trc.tool_trc_spline_normalization:TrcSplineNormalizationGUI"},
        {"name": "平均", "loader": "tool.trc.tool_trc_ave:TrcAveGUI"},
        {"name": "上肢動作関節角度解析", "loader": "tool.trc.tool_trc_upper:UpperGUI"},
        {"name": "上肢アニメーション", "loader": "tool.trc.tool_trc_upper_animation:UpperAnimationGUI"},
        {"name": "躍度二乗最小モデル（矢状面）", "loader": "tool.trc.tool_trc_upper_model_jerk:MinimumJerk3DGUI"},
        {"name": "躍度二乗最小モデル（3D）", "loader": "tool.trc.tool_trc_upper_model_jerk_full_static:MinimumJerkSuper3DGUI"},
        {"name": "関節トルク変化最小モデル", "loader": "tool.trc.tool_trc_upper_model_torque:MinimumTorqueChange3DGUI"},
        {"name": "下肢動作関節角度解析", "loader": "tool.trc.tool_trc_lower:LowerGUI"},
        {"name": "下肢アニメーション", "loader": "tool.trc.tool_trc_lower_animation:LowerAnimationGUI"},
        {"name": "足部アニメーション", "loader": "tool.trc.tool_trc_foot_animation:FootAnimationGUI"},
        {"name": "膝関節 / PCT", "loader": "tool.trc.tool_trc_PCT:PCTGUI"},
    ],
    "CSVデータ処理": [
        {"name": "グラフ化", "loader": "tool.csv.tool_csv_graph:CSVGraphGUI"},
        {"name": "EMGフィルタリング", "loader": "tool.csv.tool_EMG_filter:EMGFilterGUI"},
        {"name": "ALLフィルタリング", "loader": "tool.csv.tool_csv_filter:CSVFilterGUI"},
        {"name": "FFT周波数解析", "loader": "tool.csv.tool_csv_FFT:CSVFFTGUI"},
        {"name": "Wavelet周波数解析", "loader": "tool.csv.tool_csv_Wavelet:CSVWaveletGUI"},
        {"name": "積分波形", "loader": "tool.csv.tool_csv_integral:CSVIntegralGUI"},
        {"name": "平均周波数（MPF/MDF）", "loader": "tool.csv.tool_csv_MPF:CSVMPFGUI"},
        {"name": "コヒーレンス解析", "loader": "tool.csv.tool_Coherence:CSVCoherenceGUI"},
        {"name": "ECG解析", "loader": "tool.csv.tool_ECG:ECGGUI"},
        {"name": "3次元スプライン補完", "loader": "tool.csv.tool_csv_spline:CSVSplineGUI"},
        {"name": "3次元スプライン補完（正規化）", "loader": "tool.csv.tool_csv_spline_normalization:CSVSplineNormalizationGUI"},
        {"name": "平均", "loader": "tool.csv.tool_csv_ave:CSVAveGUI"},
    ],
    "研究": [
        {"name": "Cortex&sEMG同期化", "loader": "tool.study.tool_synchronization:SynchronizationGUI"},
        {"name": "筋活動度算出", "loader": "tool.study.tool_activity:ActivityGUI"},
        {"name": "筋活動度 vs 筋張力", "loader": "tool.study.tool_activity_vs_force:ActivityVSForceGUI"},
        {"name": "統計処理", "loader": "tool.study.tool_statistical:StatisticalGUI"},
        {"name": "TPSの視覚化", "loader": "tool.study.tool_look_TPS:TPSLookGUI"},
        {"name": "肘の位置の視覚化", "loader": "tool.study.tool_look_elbow_coodinate:ElbowLookGUI"},
        {"name": "Flashの躍度二乗最小", "loader": "tool.study.tool_flash:FlashGUI"},
        {"name": "各種推定イメージ", "loader": "tool.study.tool_monte:MonteGUI"},
    ],
    "便利": [
        {"name": "年収計算", "loader": "tool.convenience.tool_salary:IncomeCalculator"},
    ],
    "趣味": [
        {"name": "描画", "loader": "tool.hobby.tool_drawing:ShapeGUI"},
        {"name": "アニメーション", "loader": "tool.hobby.tool_anime:AnimeLauncher"},
        {"name": "game", "loader": "tool.hobby.tool_game:GameLauncher"},
    ],
}

FAVORITES_SECTION = "★ お気に入り"
SETTINGS_ORG = "MasayaLab"
SETTINGS_APP = "MultiToolProUI"

# ---------------------------
# ユーティリティ
# ---------------------------
class DummyErrorWidget(QWidget):
    def __init__(self, title: str, error: BaseException, tb: str):
        super().__init__()
        lay = QVBoxLayout(self)
        msg = QLabel(
            f"<b>{title}</b><br>モジュールの読み込みに失敗しました。\n"
            f"<pre style='white-space:pre-wrap'>{str(error)}</pre>"
        )
        msg.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(msg)


def load_widget_from_spec(spec: str) -> QWidget:
    """ 'package.module:ClassName' を import してインスタンス化。失敗したら Dummy を返す。 """
    try:
        module_path, class_name = spec.split(":", 1)
        mod = importlib.import_module(module_path)
        cls = getattr(mod, class_name)
        return cls()
    except Exception as e:
        return DummyErrorWidget(spec, e, traceback.format_exc())


def standard_icon(app: QApplication, name: str) -> QIcon:
    st = app.style()
    mapping = {
        "files": QStyle.SP_DirIcon,
        "image": QStyle.SP_FileDialogDetailedView,
        "trc": QStyle.SP_FileIcon,
        "csv": QStyle.SP_DriveHDIcon,
        "lab": QStyle.SP_ComputerIcon,
        "tool": QStyle.SP_ToolBarHorizontalExtensionButton,
        "fav": QStyle.SP_DialogYesButton,
    }
    return st.standardIcon(mapping.get(name, QStyle.SP_DesktopIcon))


# ---------------------------
# メインウィンドウ
# ---------------------------
class MultiToolMainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.setWindowTitle("万能データ・ファイル管理ツール — Pro")
        self.setMinimumSize(1100, 750)

        self.settings = QSettings(SETTINGS_ORG, SETTINGS_APP)
        self.favorites: List[str] = self.settings.value("favorites", [], type=list)
        self.theme = self.settings.value("theme", "light")  # デフォルト: ライト

        self._init_ui()
        self._apply_theme(self.theme)
        self._restore_state()

    # ---------- UI 構築 ----------
    def _init_ui(self):
        # ツールバー
        self.toolbar = QToolBar("MainToolbar")
        self.toolbar.setObjectName("MainToolbar")  # saveState/restoreState 警告回避
        self.toolbar.setIconSize(QSize(18, 18))
        self.addToolBar(Qt.TopToolBarArea, self.toolbar)

        # 検索ボックス
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("ツールを検索…")
        self.search_box.textChanged.connect(self._filter_tree)
        self.toolbar.addWidget(self.search_box)

        # コマンドパレット
        act_cmd = QAction(QIcon.fromTheme("system-search"), "コマンドパレット", self)
        act_cmd.setShortcut(QKeySequence("Ctrl+K"))
        act_cmd.triggered.connect(self._open_command_palette)
        self.toolbar.addAction(act_cmd)

        # テーマ切替（ライト固定だが項目は残す）
        self.act_toggle_theme = QAction("Light/Dark", self)
        self.act_toggle_theme.triggered.connect(self._toggle_theme)
        self.toolbar.addAction(self.act_toggle_theme)

        # メニュー
        self._init_menu()

        # ステータスバー
        self.status = QStatusBar()
        self.setStatusBar(self.status)
        self.status.showMessage("準備完了")

        # センターレイアウト
        splitter = QSplitter(Qt.Horizontal)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)

        # 左: ツリー
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self._on_tree_selection)
        left_layout.addWidget(self.tree)

        # 右: ヘッダ + スタック
        right = QWidget()
        right_layout = QVBoxLayout(right)

        header = QHBoxLayout()
        self.lbl_current = QLabel("—")
        self.btn_fav = QPushButton("⭐ お気に入り")
        self.btn_fav.clicked.connect(self._toggle_favorite_current)
        self.btn_fav.setCursor(Qt.PointingHandCursor)
        header.addWidget(self.lbl_current)
        header.addStretch(1)
        header.addWidget(self.btn_fav)

        self.stack = QStackedWidget()

        right_layout.addLayout(header)
        right_layout.addWidget(self.stack)

        splitter.addWidget(left_panel)
        splitter.addWidget(right)
        splitter.setSizes([280, 820])

        self.setCentralWidget(splitter)

        # ツリーを構築
        self._populate_tree()

    def _init_menu(self):
        mbar = self.menuBar()

        m_file = mbar.addMenu("ファイル")
        act_quit = QAction("終了", self)
        act_quit.triggered.connect(self.close)
        m_file.addAction(act_quit)

        m_view = mbar.addMenu("表示")
        m_view.addAction(self.act_toggle_theme)

        m_tools = mbar.addMenu("ツール")
        act_reload = QAction("モジュールを再読み込み", self)
        act_reload.triggered.connect(self._reload_current)
        m_tools.addAction(act_reload)

        # いつでもパッケージ更新を起動
        act_pkg = QAction("パッケージの更新…", self)
        act_pkg.triggered.connect(lambda: maybe_prompt_package_update(self))
        m_tools.addAction(act_pkg)

        m_help = mbar.addMenu("ヘルプ")
        act_about = QAction("このアプリについて", self)
        act_about.triggered.connect(self._about)
        m_help.addAction(act_about)

    # ---------- テーマ / スタイル ----------
    def _apply_theme(self, theme: str):
        self.app.setStyle("Fusion")
        # 日本語フォント（環境に応じて自動フォールバック）
        base_font = QFont("Hiragino Sans", 10)
        if sys.platform.startswith("win"):
            base_font = QFont("Yu Gothic UI", 10)
        self.app.setFont(base_font)

        # ライト固定（白背景）
        self.app.setStyleSheet(
            """
            QWidget { background:#ffffff; color:#1f2328; }
            QMenuBar, QMenu { background:#ffffff; }
            QLineEdit { background:#ffffff; border:1px solid #d0d7de; border-radius:8px; padding:6px 8px; }
            QTreeWidget { background:#ffffff; border:1px solid #d0d7de; border-radius:10px; }
            QTreeWidget::item { padding:6px 8px; }
            QTreeWidget::item:selected { background:#b6cffc; }
            QPushButton { background:#ffffff; border:1px solid #d0d7de; border-radius:10px; padding:6px 12px; }
            QPushButton:hover { background:#eef2f6; }
            QStatusBar { background:#ffffff; border-top:1px solid #d0d7de; }
            QToolBar { background:#ffffff; border-bottom:1px solid #d0d7de; }
            QLabel#title { color:#0f1419; font-weight:600; }
            """
        )

    def _toggle_theme(self):
        # 仕様: 常にライトテーマを適用
        self.theme = "light"
        self._apply_theme(self.theme)
        self.settings.setValue("theme", self.theme)

    # ---------- ツリー構築 / お気に入り ----------
    def _populate_tree(self):
        self.tree.clear()
        app = QApplication.instance()

        # お気に入り セクション
        fav_root = QTreeWidgetItem([FAVORITES_SECTION])
        fav_root.setIcon(0, standard_icon(app, "fav"))
        self.tree.addTopLevelItem(fav_root)

        # セクション本体
        for section, tools in TOOL_SPEC.items():
            icon_key = "tool"
            if section.startswith("ファイル"):
                icon_key = "files"
            elif section.startswith("画像"):
                icon_key = "image"
            elif section.startswith("TRC"):
                icon_key = "trc"
            elif section.startswith("CSV"):
                icon_key = "csv"
            elif section == "研究":
                icon_key = "lab"

            root = QTreeWidgetItem([section])
            root.setIcon(0, standard_icon(app, icon_key))
            self.tree.addTopLevelItem(root)

            for item in tools:
                name = item["name"]
                spec = item["loader"]
                twi = QTreeWidgetItem([name])
                twi.setData(0, Qt.UserRole, spec)
                if name in self.favorites:
                    twi.setData(0, Qt.UserRole + 1, True)
                root.addChild(twi)

        self.tree.expandAll()
        # 最初のツールを選択
        self._select_first_tool()

    def _select_first_tool(self):
        first_leaf = self._first_leaf_item()
        if first_leaf:
            self.tree.setCurrentItem(first_leaf)

    def _first_leaf_item(self) -> Optional[QTreeWidgetItem]:
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                return top.child(j)
        return None

    def _toggle_favorite_current(self):
        item = self.tree.currentItem()
        if not item or not item.parent():
            return
        name = item.text(0)
        if name in self.favorites:
            self.favorites.remove(name)
            self.status.showMessage(f"お気に入りから削除: {name}", 3000)
        else:
            self.favorites.insert(0, name)
            self.status.showMessage(f"お気に入りに追加: {name}", 3000)
        self.settings.setValue("favorites", self.favorites)
        self._rebuild_favorites_section()

    def _rebuild_favorites_section(self):
        # 一番上の“お気に入り”を作り直す
        fav_root = self.tree.topLevelItem(0)
        fav_root.takeChildren()
        # 各セクションから一致する名前を探して spec を引く
        for favname in self.favorites:
            spec = self._spec_from_name(favname)
            if not spec:
                continue
            twi = QTreeWidgetItem([favname])
            twi.setData(0, Qt.UserRole, spec)
            fav_root.addChild(twi)
        self.tree.expandItem(fav_root)

    def _spec_from_name(self, tool_name: str) -> Optional[str]:
        for section, tools in TOOL_SPEC.items():
            for item in tools:
                if item["name"] == tool_name:
                    return item["loader"]
        return None

    # ---------- 検索 ----------
    def _filter_tree(self, text: str):
        text = text.strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            # お気に入りセクションは常に表示
            if top.text(0) == FAVORITES_SECTION:
                top.setHidden(False)
                for j in range(top.childCount()):
                    child = top.child(j)
                    child.setHidden(bool(text and text not in child.text(0).lower()))
                continue
            # セクション内の可視判定
            any_visible = False
            for j in range(top.childCount()):
                child = top.child(j)
                visible = (text in child.text(0).lower()) if text else True
                child.setHidden(not visible)
                any_visible = any_visible or visible
            top.setHidden(not any_visible)
        self.tree.expandAll()

    # ---------- 選択処理 ----------
    def _on_tree_selection(self):
        item = self.tree.currentItem()
        if not item or not item.parent():
            self.lbl_current.setText("—")
            return
        name = item.text(0)
        spec = item.data(0, Qt.UserRole)
        self.lbl_current.setText(name)
        self._show_tool(name, spec)

    def _show_tool(self, name: str, spec: str):
        # 既に存在するページがあればそれを表示
        for idx in range(self.stack.count()):
            w = self.stack.widget(idx)
            if w.property("__tool_name__") == name and w.property("__tool_spec__") == spec:
                self.stack.setCurrentIndex(idx)
                return
        # 無ければロード
        w = load_widget_from_spec(spec)
        w.setProperty("__tool_name__", name)
        w.setProperty("__tool_spec__", spec)
        self.stack.addWidget(w)
        self.stack.setCurrentWidget(w)

    # ---------- モジュール再読み込み / コマンドパレット ----------
    def _reload_current(self):
        w = self.stack.currentWidget()
        if not w:
            return
        name = w.property("__tool_name__")
        spec = w.property("__tool_spec__")
        if not (name and spec):
            return
        # 該当モジュールを再 import（開発時に便利）
        try:
            module_path, _cls = spec.split(":", 1)
            if module_path in sys.modules:
                importlib.reload(sys.modules[module_path])
            # 再生成
            neww = load_widget_from_spec(spec)
            neww.setProperty("__tool_name__", name)
            neww.setProperty("__tool_spec__", spec)
            idx = self.stack.indexOf(w)
            self.stack.removeWidget(w)
            w.deleteLater()
            self.stack.insertWidget(idx, neww)
            self.stack.setCurrentIndex(idx)
            self.status.showMessage(f"再読み込み完了: {name}", 3000)
        except Exception as e:
            QMessageBox.warning(self, "再読み込みエラー", str(e))

    def _open_command_palette(self):
        # シンプルなコマンドパレット（QListWidget のダイアログ）
        dlg = QDialog(self)
        dlg.setWindowTitle("コマンドパレット")
        lay = QVBoxLayout(dlg)
        edit = QLineEdit()
        edit.setPlaceholderText("ツール名を入力…")
        lst = QListWidget()
        # 全ツール名リスト
        names = []
        for sec, tools in TOOL_SPEC.items():
            for it in tools:
                names.append(it["name"])
        names = sorted(set(self.favorites) | set(names), key=lambda x: (x not in self.favorites, x))
        for n in names:
            QListWidgetItem(n, lst)

        def on_text(s):
            s = s.strip().lower()
            for i in range(lst.count()):
                it = lst.item(i)
                it.setHidden(False if not s else (s not in it.text().lower()))

        edit.textChanged.connect(on_text)

        def on_accept():
            it = lst.currentItem()
            if not it:
                return
            name = it.text()
            spec = self._spec_from_name(name)
            if spec:
                self._show_tool(name, spec)
            dlg.accept()

        lst.itemActivated.connect(lambda _it: on_accept())
        lay.addWidget(edit)
        lay.addWidget(lst)
        edit.setFocus()
        dlg.resize(420, 520)
        dlg.exec_()

    # ---------- 永続化 ----------
    def _restore_state(self):
        geo = self.settings.value("geometry")
        if geo:
            self.restoreGeometry(geo)
        win = self.settings.value("windowState")
        if win:
            self.restoreState(win)
        # 最後に開いていたツール
        last = self.settings.value("lastTool")
        if last:
            name, spec = last.split("::", 1)
            self._show_tool(name, spec)

    def closeEvent(self, e):
        # 現在のツールを保存
        w = self.stack.currentWidget()
        if w:
            name = w.property("__tool_name__")
            spec = w.property("__tool_spec__")
            if name and spec:
                self.settings.setValue("lastTool", f"{name}::{spec}")
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("windowState", self.saveState())
        super().closeEvent(e)

    # ---------- その他 ----------
    def _about(self):
        QMessageBox.information(
            self,
            "About",
            """
<b>MultiTool Pro UI</b><br>
研究向けデータ処理ツールをまとめて扱うための統合ランチャです。<br>
・検索可能なツリー、遅延ロード、お気に入り、テーマ切替、コマンドパレットを備えます。<br>
・インポートできないツールは自動でダミー画面を表示します。<br>
・ツール > パッケージの更新 から対象モジュールを一括更新可能です（互換優先プロファイル）。<br>
            """,
        )


# ---------------------------
# エントリポイント
# ---------------------------

def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)

    # 起動時に更新可否を確認（GUIダイアログ）
    maybe_prompt_package_update(None)

    win = MultiToolMainWindow(app)
    win.show()

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
