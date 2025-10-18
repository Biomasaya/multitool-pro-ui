import os
import traceback
import pandas as pd
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QFileDialog,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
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

class TrcNaNCheckerGUI(QWidget):
    def __init__(self):
        super().__init__()
        self.folder = None
        self.results = []

        layout = QVBoxLayout(self)

        # フォルダ名表示
        self.folder_label = QLabel("フォルダ未選択")
        self.folder_label.setStyleSheet("font-weight: bold; color: #1565c0")
        layout.addWidget(self.folder_label)

        # フォルダ選択
        self.select_btn = QPushButton("フォルダ選択")
        self.select_btn.setStyleSheet("background:#81d4fa; color:black")
        self.select_btn.clicked.connect(self.select_folder)
        layout.addWidget(self.select_btn)

        # 結果テーブル
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["ファイル名", "全セル数", "NaN数", "NaN割合(%)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)
        self.table.cellDoubleClicked.connect(self.show_details)

        # ステータス表示
        self.status = QLabel("フォルダを選択してください。")
        self.status.setStyleSheet("color: #555")
        layout.addWidget(self.status)

    def select_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "TRCファイルが入ったフォルダを選択")
        if not folder:
            return
        self.folder = folder
        self.folder_label.setText(f"選択中のフォルダ: {self.folder}")
        self.update_result_table()

    def update_result_table(self):
        self.table.setRowCount(0)
        self.results = []
        files = sorted([f for f in os.listdir(self.folder) if f.lower().endswith('.trc')])
        if not files:
            self.status.setText("trcファイルが見つかりません。")
            return
        for fname in files:
            path = os.path.join(self.folder, fname)
            try:
                df = load_trc_file(path)
                n_total = df.size
                n_nan = df.isna().sum().sum()
                ratio = (n_nan / n_total * 100) if n_total > 0 else 0
                self.results.append((fname, n_total, n_nan, ratio))
                row = self.table.rowCount()
                self.table.insertRow(row)
                self.table.setItem(row, 0, QTableWidgetItem(fname))
                self.table.setItem(row, 1, QTableWidgetItem(str(n_total)))
                self.table.setItem(row, 2, QTableWidgetItem(str(n_nan)))
                self.table.setItem(row, 3, QTableWidgetItem(f"{ratio:.2f}"))
            except Exception as e:
                traceback.print_exc()
                self.results.append((fname, "-", "-", "-"))
                row = self.table.rowCount()
                self.table.insertRow(row)
                for c in range(4):
                    self.table.setItem(row, c, QTableWidgetItem("エラー"))
        self.status.setText("ダブルクリックでNaN詳細表示")

    def show_details(self, row, column):
        if row >= len(self.results):
            return
        fname, n_total, n_nan, ratio = self.results[row]
        if n_total == "-":
            QMessageBox.information(self, "エラー", f"{fname} は読み込めませんでした。")
            return
        path = os.path.join(self.folder, fname)
        df = load_trc_file(path)
        nan_col = df.isna().sum()
        nan_col = nan_col[nan_col > 0]
        if nan_col.empty:
            txt = "このファイルにNaNはありません。"
        else:
            txt = "NaNがあるカラム:\n\n"
            for k, v in nan_col.items():
                txt += f"{k}: {v}\n"
        QMessageBox.information(self, f"{fname} のNaN内訳", txt)

# テスト実行
if __name__ == "__main__":
    from PyQt5.QtWidgets import QApplication
    import sys
    app = QApplication(sys.argv)
    win = TrcNaNCheckerGUI()
    win.setWindowTitle("TRCファイル NaN集計ツール")
    win.resize(700, 520)
    win.show()
    sys.exit(app.exec_())
