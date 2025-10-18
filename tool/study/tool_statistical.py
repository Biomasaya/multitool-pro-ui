import sys
import os
import traceback
import pandas as pd
import numpy as np
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QLineEdit,
    QTextEdit, QFileDialog, QComboBox, QRadioButton, QButtonGroup, QMessageBox,
    QTabWidget, QCheckBox, QListWidget, QListWidgetItem, QGroupBox, QSpinBox
)
from PyQt5.QtCore import Qt
import matplotlib.pyplot as plt
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.multicomp import MultiComparison
import scikit_posthocs as sp

# ========== ▼ メインGUIクラス ▼ ==========
class StatisticalGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("最強統計検定ツール（PyQt5版）")
        self.resize(900, 700)
        self.groups = {}  # {グループ名: DataFrame}
        self.categorical_data = None  # 名義尺度用

        self.init_ui()
        self.reset_state()

    def init_ui(self):
        main_layout = QVBoxLayout(self)

        # ===== ファイル・グループエリア =====
        file_group = QGroupBox("【ファイル・グループ管理】")
        fg_layout = QVBoxLayout(file_group)
        self.file_list = QListWidget()
        fg_layout.addWidget(self.file_list)

        file_btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("グループ追加（CSV選択）")
        self.add_btn.clicked.connect(self.add_group)
        self.del_btn = QPushButton("選択グループ削除")
        self.del_btn.clicked.connect(self.del_group)
        self.clear_btn = QPushButton("すべてクリア")
        self.clear_btn.clicked.connect(self.clear_groups)
        file_btn_layout.addWidget(self.add_btn)
        file_btn_layout.addWidget(self.del_btn)
        file_btn_layout.addWidget(self.clear_btn)
        fg_layout.addLayout(file_btn_layout)
        main_layout.addWidget(file_group)

        # ===== パラメータ選択エリア =====
        param_group = QGroupBox("【パラメータ設定】")
        p_layout = QHBoxLayout(param_group)

        # データ種別
        self.sample_type_cb = QComboBox()
        self.sample_type_cb.addItems([
            "1標本", "2標本", "3標本以上", "名義尺度"
        ])
        self.sample_type_cb.currentIndexChanged.connect(self.on_sample_type_changed)
        p_layout.addWidget(QLabel("データの種類:"))
        p_layout.addWidget(self.sample_type_cb)

        # 比較種別
        self.comparison_cb = QComboBox()
        self.comparison_cb.addItems([
            "対照群 vs 処理群", "すべての群の比較"
        ])
        p_layout.addWidget(QLabel("比較種別:"))
        p_layout.addWidget(self.comparison_cb)

        # 順序性
        self.order_cb = QComboBox()
        self.order_cb.addItems(["順序あり", "順序なし"])
        p_layout.addWidget(QLabel("群の順序性:"))
        p_layout.addWidget(self.order_cb)

        # グループ数
        self.n_group_spin = QSpinBox()
        self.n_group_spin.setRange(2, 10)
        self.n_group_spin.setValue(3)
        self.n_group_spin.valueChanged.connect(self.on_group_spin_changed)
        p_layout.addWidget(QLabel("グループ数:"))
        p_layout.addWidget(self.n_group_spin)

        main_layout.addWidget(param_group)

        # ===== 実行ボタン・グラフ種別 =====
        exec_layout = QHBoxLayout()
        self.run_btn = QPushButton("検定実行")
        self.run_btn.clicked.connect(self.run_analysis)
        self.runall_btn = QPushButton("検定+グラフ保存")
        self.runall_btn.clicked.connect(lambda: self.run_analysis(save_results=True))
        exec_layout.addWidget(self.run_btn)
        exec_layout.addWidget(self.runall_btn)

        self.plot_type_cb = QComboBox()
        self.plot_type_cb.addItems(["箱ひげ図", "平均+SE"])
        exec_layout.addWidget(QLabel("グラフ種類:"))
        exec_layout.addWidget(self.plot_type_cb)
        main_layout.addLayout(exec_layout)

        # ===== タブ切り替え（結果・グラフ） =====
        self.tabs = QTabWidget()
        self.result_edit = QTextEdit()
        self.result_edit.setReadOnly(True)
        self.interpret_edit = QTextEdit()
        self.interpret_edit.setReadOnly(True)
        self.graph_label = QLabel()
        self.graph_label.setAlignment(Qt.AlignCenter)
        self.tabs.addTab(self.result_edit, "検定詳細")
        self.tabs.addTab(self.interpret_edit, "日本語解釈")
        self.tabs.addTab(self.graph_label, "グラフ")
        main_layout.addWidget(self.tabs)

        # ===== 保存ボタン =====
        save_layout = QHBoxLayout()
        self.save_txt_btn = QPushButton("結果TXT保存")
        self.save_txt_btn.clicked.connect(self.save_txt)
        self.save_csv_btn = QPushButton("結果CSV保存")
        self.save_csv_btn.clicked.connect(self.save_csv)
        self.save_png_btn = QPushButton("グラフPNG保存")
        self.save_png_btn.clicked.connect(self.save_png)
        save_layout.addWidget(self.save_txt_btn)
        save_layout.addWidget(self.save_csv_btn)
        save_layout.addWidget(self.save_png_btn)
        main_layout.addLayout(save_layout)

        # ===== 初期UI調整 =====
        self.on_sample_type_changed()

    # ===== 状態初期化 =====
    def reset_state(self):
        self.groups.clear()
        self.categorical_data = None
        self.file_list.clear()
        self.result_edit.setPlainText("")
        self.interpret_edit.setPlainText("")
        self.graph_label.clear()

    # ===== グループ追加 =====
    def add_group(self):
        sample_type = self.sample_type_cb.currentText()
        if sample_type == "名義尺度":
            file, _ = QFileDialog.getOpenFileName(self, "名義尺度CSV選択", "", "CSV Files (*.csv)")
            if file:
                df = pd.read_csv(file)
                if not set(['group', 'category']).issubset(df.columns):
                    QMessageBox.warning(self, "エラー", "名義尺度データは group, category 列が必要です。")
                    return
                self.categorical_data = df
                self.file_list.clear()
                self.file_list.addItem(file)
        else:
            file, _ = QFileDialog.getOpenFileName(self, "データCSV選択", "", "CSV Files (*.csv)")
            if file:
                try:
                    df = pd.read_csv(file)
                except Exception as e:
                    QMessageBox.warning(self, "エラー", f"ファイル読込エラー:\n{e}")
                    return
                if not set(['value']).issubset(df.columns):
                    QMessageBox.warning(self, "エラー", "CSVに value 列が必要です。")
                    return
                group_name = os.path.splitext(os.path.basename(file))[0]
                idx = 1
                while group_name in self.groups:
                    group_name = f"{group_name}_{idx}"
                    idx += 1
                self.groups[group_name] = df
                self.file_list.addItem(group_name)
                self.n_group_spin.setValue(len(self.groups))

    # ===== グループ削除 =====
    def del_group(self):
        item = self.file_list.currentItem()
        if item:
            group_name = item.text()
            if group_name in self.groups:
                del self.groups[group_name]
            self.file_list.takeItem(self.file_list.row(item))
            self.n_group_spin.setValue(len(self.groups))

    # ===== すべてクリア =====
    def clear_groups(self):
        self.reset_state()

    # ===== データ種類切替 =====
    def on_sample_type_changed(self):
        sample_type = self.sample_type_cb.currentText()
        self.file_list.clear()
        self.groups.clear()
        self.categorical_data = None
        if sample_type == "名義尺度":
            self.n_group_spin.setEnabled(False)
            self.comparison_cb.setEnabled(False)
            self.order_cb.setEnabled(False)
        elif sample_type == "1標本":
            self.n_group_spin.setValue(2)
            self.n_group_spin.setEnabled(False)
            self.comparison_cb.setEnabled(False)
            self.order_cb.setEnabled(False)
        elif sample_type == "2標本":
            self.n_group_spin.setValue(2)
            self.n_group_spin.setEnabled(False)
            self.comparison_cb.setEnabled(True)
            self.order_cb.setEnabled(True)
        else:  # 3群以上
            self.n_group_spin.setEnabled(True)
            self.comparison_cb.setEnabled(True)
            self.order_cb.setEnabled(True)

    def on_group_spin_changed(self, n):
        # n_group_spinが変化したとき、グループ数に合わせる（減らす時のみ自動調整）
        if len(self.groups) > n:
            keys = list(self.groups.keys())
            for k in keys[n:]:
                del self.groups[k]
            while self.file_list.count() > n:
                self.file_list.takeItem(self.file_list.count() - 1)

    # ===== メイン解析関数 =====
    def run_analysis(self, save_results=False):
        try:
            sample_type = self.sample_type_cb.currentText()
            self.result_edit.clear()
            self.interpret_edit.clear()
            self.graph_label.clear()
            plt.close("all")
            explanation = ""
            interp_text = ""

            # --- 名義尺度 ---
            if sample_type == "名義尺度":
                df = self.categorical_data
                if df is None:
                    QMessageBox.warning(self, "エラー", "名義尺度データCSVをアップロードしてください。")
                    return
                tbl = pd.crosstab(df['group'], df['category'])
                test = stats.chi2_contingency(tbl)
                explanation += "【カイ二乗検定の結果】\n"
                explanation += f"カイ二乗値 = {test[0]:.3f}, 自由度 = {test[2]}, p値 = {test[1]:.3f}\n"
                if test[1] < 0.05:
                    explanation += "→ 群とカテゴリの間に有意な関係があります。\n"
                    interp_text = "カテゴリと群の間に有意な関連が認められました。"
                else:
                    explanation += "→ 群とカテゴリの間に有意な関係はありません。\n"
                    interp_text = "カテゴリと群の間に有意な関連は認められませんでした。"
                # グラフ描画
                tbl.plot(kind='bar', stacked=True)
                plt.xlabel("group")
                plt.ylabel("件数")
                plt.tight_layout()
                self.display_graph(plt)
                if save_results:
                    self.save_figure(plt)

            # --- 1標本・2標本 ---
            elif sample_type in ["1標本", "2標本"]:
                if len(self.groups) < 2:
                    QMessageBox.warning(self, "エラー", "2つのグループデータCSVをアップロードしてください。")
                    return
                names = list(self.groups.keys())[:2]
                df1, df2 = self.groups[names[0]], self.groups[names[1]]
                v1, v2 = df1['value'].dropna(), df2['value'].dropna()
                data_all = pd.DataFrame({
                    "value": pd.concat([v1, v2], ignore_index=True),
                    "group": [names[0]]*len(v1) + [names[1]]*len(v2)
                })
                # 正規性判定
                p1 = stats.shapiro(v1)[1] if len(v1) >= 3 and len(v1) <= 5000 else np.nan
                p2 = stats.shapiro(v2)[1] if len(v2) >= 3 and len(v2) <= 5000 else np.nan
                explanation += f"【シャピロウィルク検定】\n- {names[0]}: p = {p1:.3f}\n- {names[1]}: p = {p2:.3f}\n"
                norm = (p1 >= 0.05) and (p2 >= 0.05)
                # 等分散性
                p_levene = stats.levene(v1, v2)[1]
                explanation += f"【Levene検定（等分散性）】 p = {p_levene:.3f}\n"
                # 検定分岐
                if sample_type == "1標本":
                    if norm:
                        result = stats.ttest_rel(v1, v2)
                        test_name = "対応のある t 検定"
                    else:
                        result = stats.wilcoxon(v1, v2)
                        test_name = "Wilcoxon符号付順位検定"
                else:
                    if norm:
                        if p_levene >= 0.05:
                            result = stats.ttest_ind(v1, v2, equal_var=True)
                            test_name = "対応のない t 検定（等分散）"
                        else:
                            result = stats.ttest_ind(v1, v2, equal_var=False)
                            test_name = "Welchの t 検定（分散不等）"
                    else:
                        result = stats.mannwhitneyu(v1, v2, alternative='two-sided')
                        test_name = "Mann-Whitney U 検定"
                pval = result.pvalue if hasattr(result, 'pvalue') else result[1]
                explanation += f"\n【検定方法】{test_name}\n"
                explanation += f"【p値】 {pval:.3f}\n"
                interp_text = self.interpret_p(pval, [names[0], names[1]])
                self.plot_box_meanse(data_all)
                if save_results:
                    self.save_figure(plt)
            # --- 3標本以上 ---
            elif sample_type == "3標本以上":
                n = self.n_group_spin.value()
                if len(self.groups) < n:
                    QMessageBox.warning(self, "エラー", f"{n}つのグループデータCSVをアップロードしてください。")
                    return
                values, groups = [], []
                for name, df in self.groups.items():
                    v = df['value'].dropna().values
                    values.extend(v)
                    groups.extend([name]*len(v))
                data_all = pd.DataFrame({'value': values, 'group': groups})

                # 正規性判定
                p_norms = data_all.groupby('group')['value'].apply(
                    lambda v: stats.shapiro(v)[1] if 3 <= len(v) <= 5000 else np.nan)
                explanation += f"【各群シャピロウィルク検定p値】\n"
                for k, pv in p_norms.items():
                    explanation += f"- {k}: p = {pv:.3f}\n"
                norm = (p_norms.dropna() >= 0.05).all()

                # 等分散性
                arrays = [data_all[data_all['group'] == k]['value'] for k in data_all['group'].unique()]
                if all(len(arr) > 0 for arr in arrays):
                    p_levene = stats.levene(*arrays)[1]
                    explanation += f"【Levene検定（等分散性）】 p = {p_levene:.3f}\n"
                else:
                    p_levene = np.nan

                # 検定法自動選択
                comp = self.comparison_cb.currentText()
                order = self.order_cb.currentText() == "順序あり"
                # Rロジック再現
                if comp == "対照群 vs 処理群":
                    if order and norm:
                        test_name = "Williams法（未実装）"
                        explanation += "Williams法（有意差検定）\n→未実装\n"
                        interp_text = "※Williams法はPython未実装です。"
                    elif order and not norm:
                        result = stats.kruskal(*arrays)
                        test_name = "Kruskal-Wallis法"
                        explanation += f"Kruskal-Wallis H={result.statistic:.3f}, p={result.pvalue:.3f}\n"
                        if result.pvalue < 0.05:
                            post = sp.posthoc_dunn(data_all, val_col='value', group_col='group', p_adjust='bonferroni')
                            explanation += f"\nDunn法多重比較（Bonferroni補正）:\n{post}\n"
                        interp_text = self.interpret_p(result.pvalue, list(self.groups.keys()))
                    elif not order and norm:
                        # Dunnett法未実装→Tukey代用
                        aov = smf.ols('value ~ group', data=data_all).fit()
                        anova_table = sm.stats.anova_lm(aov, typ=2)
                        explanation += f"ANOVA F={anova_table['F'][0]:.3f}, p={anova_table['PR(>F)'][0]:.3f}\n"
                        if anova_table['PR(>F)'][0] < 0.05:
                            mc = MultiComparison(data_all['value'], data_all['group'])
                            tukey = mc.tukeyhsd()
                            explanation += f"\nTukey多重比較:\n{tukey.summary()}\n"
                        interp_text = self.interpret_p(anova_table['PR(>F)'][0], list(self.groups.keys()))
                    else:
                        result = stats.kruskal(*arrays)
                        test_name = "Dunn法"
                        explanation += f"Kruskal-Wallis H={result.statistic:.3f}, p={result.pvalue:.3f}\n"
                        if result.pvalue < 0.05:
                            post = sp.posthoc_dunn(data_all, val_col='value', group_col='group', p_adjust='bonferroni')
                            explanation += f"\nDunn法多重比較:\n{post}\n"
                        interp_text = self.interpret_p(result.pvalue, list(self.groups.keys()))
                else:  # すべての群
                    if norm:
                        aov = smf.ols('value ~ group', data=data_all).fit()
                        anova_table = sm.stats.anova_lm(aov, typ=2)
                        explanation += f"ANOVA F={anova_table['F'][0]:.3f}, p={anova_table['PR(>F)'][0]:.3f}\n"
                        if anova_table['PR(>F)'][0] < 0.05:
                            mc = MultiComparison(data_all['value'], data_all['group'])
                            tukey = mc.tukeyhsd()
                            explanation += f"\nTukey多重比較:\n{tukey.summary()}\n"
                        interp_text = self.interpret_p(anova_table['PR(>F)'][0], list(self.groups.keys()))
                    else:
                        result = stats.kruskal(*arrays)
                        test_name = "Steel-Dwass法（Dunnで代用）"
                        explanation += f"Kruskal-Wallis H={result.statistic:.3f}, p={result.pvalue:.3f}\n"
                        if result.pvalue < 0.05:
                            post = sp.posthoc_dunn(data_all, val_col='value', group_col='group', p_adjust='bonferroni')
                            explanation += f"\nDunn法多重比較:\n{post}\n"
                        interp_text = self.interpret_p(result.pvalue, list(self.groups.keys()))

                self.plot_box_meanse(data_all)
                if save_results:
                    self.save_figure(plt)

            else:
                explanation += "エラー：未対応のデータ種別です。\n"
            # ======= 結果表示 =======
            self.result_edit.setPlainText(explanation)
            self.interpret_edit.setPlainText(interp_text)
        except Exception as e:
            tb = traceback.format_exc()
            self.result_edit.setPlainText(f"エラー発生:\n{e}\n\n{tb}")
            self.interpret_edit.setPlainText("")

    # ===== p値解釈文生成 =====
    def interpret_p(self, p, groups):
        # groups: ["A", "B"], or [g1, g2, ...]
        if isinstance(groups, (list, tuple)) and len(groups) == 2:
            comp = f"{groups[0]}と{groups[1]}"
        else:
            comp = "各群間"
        if np.isnan(p):
            return f"{comp} のp値は計算できませんでした。"
        elif p < 0.001:
            return f"{comp} の間に有意差があります（p < 0.001）"
        elif p < 0.01:
            return f"{comp} の間に有意差があります（p < 0.01）"
        elif p < 0.05:
            return f"{comp} の間に有意差があります（p = {p:.3f}）"
        else:
            return f"{comp} の間に有意差はありません（p = {p:.3f}）"

    # ===== 箱ひげ図・平均SEグラフ =====
    def plot_box_meanse(self, df):
        plt.close("all")
        plt.figure(figsize=(6,4))
        gtype = self.plot_type_cb.currentText()
        if gtype == "箱ひげ図":
            ax = plt.subplot(111)
            df.boxplot(column="value", by="group", ax=ax)
            plt.xlabel("group")
            plt.ylabel("value")
            plt.title("")
            plt.suptitle("")
        else:
            means = df.groupby('group')['value'].mean()
            ses = df.groupby('group')['value'].sem()
            x = np.arange(len(means))
            plt.bar(x, means, yerr=ses, capsize=5, tick_label=means.index)
            plt.xlabel("group")
            plt.ylabel("value")
            plt.title("")
        plt.tight_layout()
        self.display_graph(plt)

    def display_graph(self, pltobj):
        from io import BytesIO
        buf = BytesIO()
        pltobj.savefig(buf, format="png")
        buf.seek(0)
        from PyQt5.QtGui import QPixmap
        from PyQt5.QtCore import QByteArray
        pixmap = QPixmap()
        pixmap.loadFromData(QByteArray(buf.read()))
        self.graph_label.setPixmap(pixmap)
        buf.close()

    def save_figure(self, pltobj):
        save_path, _ = QFileDialog.getSaveFileName(self, "グラフPNG保存", "result.png", "PNG Files (*.png)")
        if save_path:
            pltobj.savefig(save_path)
            QMessageBox.information(self, "保存完了", f"グラフを保存しました：\n{save_path}")

    # ===== 結果保存 =====
    def save_txt(self):
        save_path, _ = QFileDialog.getSaveFileName(self, "結果TXT保存", "result.txt", "Text Files (*.txt)")
        if save_path:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(self.result_edit.toPlainText())
            QMessageBox.information(self, "保存完了", f"TXTとして保存しました：\n{save_path}")

    def save_csv(self):
        save_path, _ = QFileDialog.getSaveFileName(self, "結果CSV保存", "result.csv", "CSV Files (*.csv)")
        if save_path:
            text = self.result_edit.toPlainText().replace("\r\n", "\n")
            lines = [l for l in text.split("\n") if l.strip()]
            df = pd.DataFrame({"結果": lines})
            df.to_csv(save_path, index=False, encoding="utf-8")
            QMessageBox.information(self, "保存完了", f"CSVとして保存しました：\n{save_path}")

    def save_png(self):
        # グラフラベルのpixmapを直接保存
        pixmap = self.graph_label.pixmap()
        if pixmap:
            save_path, _ = QFileDialog.getSaveFileName(self, "グラフPNG保存", "result.png", "PNG Files (*.png)")
            if save_path:
                pixmap.save(save_path, "PNG")
                QMessageBox.information(self, "保存完了", f"グラフを保存しました：\n{save_path}")
        else:
            QMessageBox.warning(self, "エラー", "グラフが表示されていません。")


# ========== ▼ メイン実行 ▼ ==========
if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = StatisticalGUI()
    gui.show()
    sys.exit(app.exec_())
