import sys
import csv
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QVBoxLayout, QHBoxLayout, QPushButton,
    QComboBox, QSpinBox, QMessageBox, QGroupBox, QScrollArea, QFileDialog, QCheckBox, QDoubleSpinBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap

from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics

# ここを実ファイルパスに修正
pdfmetrics.registerFont(
    TTFont('NotoSansJP', 'Noto_Sans_JP/NotoSansJP-VariableFont_wght.ttf')
)

# --- OCR関係 ---
try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

# PDF保存
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# 主要都道府県・政令市リスト
PREFS = [
    "東京都", "神奈川県", "埼玉県", "千葉県", "茨城県", "栃木県", "群馬県", "山梨県",
    "北海道", "宮城県", "愛知県", "大阪府", "京都府", "兵庫県", "福岡県", "広島県",
    "その他"
]

# 住民税所得割率＋均等割（標準値・2024年度）
JUMIN_TAX = {
    "rate": 0.10,             # 所得割率
    "均等割_都道府県": 1500, # 年額
    "均等割_市町村": 3500,   # 年額
}

KENPO_RATE = {
    '協会けんぽ（標準）': 0.099,  # 9.9%
    '組合健保（例）': 0.08,        # 8%
}
KOUSEI_RATE = 0.183
KOUYOU_RATE = 0.006
KAIGO_RATE = 0.018

def estimate_income(
    base_salary, bonus_month, age, num_dependents, pref, kenpo_type,
    life_ins=0, quake_ins=0, med_exp=0, home_loan=0, furusato=0, 
    spouse_income=0, withheld_tax=0, rent=0, living=0, savings=0,
    reverse_goal_take=None
):
    # 年収（額面）
    annual_salary = base_salary * (12 + bonus_month)
    kenpo = KENPO_RATE[kenpo_type]
    soc_ins = annual_salary * (kenpo + KOUSEI_RATE + KOUYOU_RATE)
    if age >= 40:
        soc_ins += annual_salary * KAIGO_RATE

    # --- 各種控除 ---
    # 基礎控除
    basic_koujo = 480000
    # 扶養控除（シンプル化。16歳以上対象を想定）
    fuyo_koujo = num_dependents * 380000
    # 配偶者控除（年収103万円以下等。今回は収入欄で自動計算）
    sp_koujo = 380000 if 0 < spouse_income < 1030000 else 0
    # 生命保険料控除（シンプル：最大4万円）
    life_koujo = min(40000, float(life_ins) * 0.5)
    # 地震保険料控除（最大5万円）
    quake_koujo = min(50000, float(quake_ins))
    # 医療費控除（10万超のみ）
    med_koujo = max(0, float(med_exp) - 100000)
    # ふるさと納税控除
    furusato_koujo = max(0, float(furusato) - 2000)
    # 住宅ローン控除（年末残高の0.7%、最大40万円/年を仮定）
    home_koujo = min(float(home_loan) * 0.007, 400000)

    total_koujo = sum([
        basic_koujo, fuyo_koujo, sp_koujo, life_koujo, quake_koujo,
        med_koujo, furusato_koujo, home_koujo
    ])

    # --- 課税所得 ---
    taxable = max(0, annual_salary - soc_ins - total_koujo)
    # 所得税
    if taxable < 1950000:
        shotokuzei = taxable * 0.05
    elif taxable < 3300000:
        shotokuzei = taxable * 0.10 - 97500
    elif taxable < 6950000:
        shotokuzei = taxable * 0.20 - 427500
    elif taxable < 9000000:
        shotokuzei = taxable * 0.23 - 636000
    elif taxable < 18000000:
        shotokuzei = taxable * 0.33 - 1536000
    elif taxable < 40000000:
        shotokuzei = taxable * 0.40 - 2796000
    else:
        shotokuzei = taxable * 0.45 - 4796000
    shotokuzei = max(0, shotokuzei)
    # 住民税
    juminzei = max(0, taxable * JUMIN_TAX["rate"]) + JUMIN_TAX["均等割_都道府県"] + JUMIN_TAX["均等割_市町村"]
    # 手取り
    tedori = annual_salary - soc_ins - shotokuzei - juminzei

    # --- 源泉徴収税額の差分シミュレーション ---
    refund, additional_tax = None, None
    if withheld_tax > 0:
        diff = withheld_tax - shotokuzei
        refund = diff if diff > 0 else 0
        additional_tax = -diff if diff < 0 else 0

    # --- 年間キャッシュフロー ---
    months = []
    monthly_salary = annual_salary / 12
    monthly_soc_ins = soc_ins / 12
    monthly_jumin = juminzei / 12
    monthly_shotokuzei = shotokuzei / 12
    monthly_rent = float(rent)
    monthly_living = float(living)
    monthly_savings = float(savings)
    balance = 0
    flows = []
    for m in range(1, 13):
        bal = monthly_salary - monthly_soc_ins - monthly_jumin - monthly_shotokuzei - monthly_rent - monthly_living + monthly_savings
        balance += bal
        flows.append([
            m, monthly_salary, monthly_soc_ins, monthly_jumin,
            monthly_shotokuzei, monthly_rent, monthly_living, monthly_savings, bal, balance
        ])

    # --- 目標手取りから額面逆算（逆関数的計算） ---
    reverse_annual = None
    if reverse_goal_take:
        for ann in range(2_000_000, 100_000_000, 10_000):  # 上限大きく
            # ann = 額面年収
            # ここで ann / (12 + bonus_month) で月給を算出
            test_base_salary = ann / (12 + bonus_month)
            test = estimate_income(
                test_base_salary, bonus_month, age, num_dependents, pref, kenpo_type,
                life_ins, quake_ins, med_exp, home_loan, furusato, spouse_income,
                withheld_tax, rent, living, savings, None
            )
            # 手取り月額
            if test[1] / 12 >= reverse_goal_take:
                reverse_annual = ann
                break
    return (annual_salary, tedori, soc_ins, shotokuzei, juminzei, refund, additional_tax, flows, reverse_annual)

class SpinBoxWithButtons(QWidget):
    def __init__(self, spinbox: QSpinBox, label_text: str):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.label = QLabel(label_text)
        self.spinbox = spinbox
        self.minus_btn = QPushButton("－")
        self.plus_btn = QPushButton("＋")
        self.minus_btn.setFixedSize(28, 28)
        self.plus_btn.setFixedSize(28, 28)
        self.minus_btn.setStyleSheet("""
            QPushButton { font-size:18px; font-weight:bold; color:#fff; background:#aaa; border:none; border-radius:8px;}
            QPushButton:hover { background:#888;}
        """)
        self.plus_btn.setStyleSheet("""
            QPushButton { font-size:18px; font-weight:bold; color:#fff; background:#4CAF50; border:none; border-radius:8px;}
            QPushButton:hover { background:#388e3c;}
        """)
        layout.addWidget(self.label)
        layout.addWidget(self.minus_btn)
        layout.addWidget(self.spinbox)
        layout.addWidget(self.plus_btn)
        self.minus_btn.clicked.connect(lambda: self.spinbox.stepDown())
        self.plus_btn.clicked.connect(lambda: self.spinbox.stepUp())

class IncomeCalculator(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("生活・税金・キャッシュフローまるごと計算ツール")
        self.setStyleSheet("""
            QWidget { background: #f9f9f9; font-family: 'Yu Gothic', 'Meiryo', sans-serif; font-size: 15px; }
            QLabel { font-weight: bold; }
            QLineEdit, QSpinBox, QComboBox { padding: 5px; border-radius: 8px; border: 1px solid #bdbdbd; background: #fff; min-width: 70px; }
            QGroupBox { border: 2px solid #4CAF50; border-radius: 12px; margin-top: 10px; padding: 8px 10px; }
            QGroupBox:title { subcontrol-origin: margin; left: 7px; padding: 0 3px 0 3px; background: #4CAF50; color: #fff; border-radius: 5px; }
        """)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        inner = QWidget()
        main_layout = QVBoxLayout(inner)

        input_group = QGroupBox("各種入力（年収・家計・控除）")
        form_layout = QVBoxLayout(input_group)
        # --- 給与・年齢 ---
        self.base_salary = QLineEdit("270000")
        row0 = QHBoxLayout(); row0.addWidget(QLabel("基本給 / 円")); row0.addWidget(self.base_salary)
        form_layout.addLayout(row0)
        self.bonus_month = QDoubleSpinBox()  # QSpinBox → QDoubleSpinBox
        self.bonus_month.setDecimals(2)      # 小数点2桁までOKに
        self.bonus_month.setRange(0, 24)
        self.bonus_month.setSingleStep(0.1)
        self.bonus_month.setValue(6.0)       # 初期値もfloatでOK
        bonus_box = SpinBoxWithButtons(self.bonus_month, "ボーナス（月数）")
        form_layout.addWidget(bonus_box)
        self.age = QSpinBox(); self.age.setRange(18, 80); self.age.setValue(30)
        age_box = SpinBoxWithButtons(self.age, "年齢 / 歳")
        form_layout.addWidget(age_box)
        self.num_dependents = QSpinBox(); self.num_dependents.setRange(0, 10); self.num_dependents.setValue(0)
        dep_box = SpinBoxWithButtons(self.num_dependents, "扶養人数")
        form_layout.addWidget(dep_box)
        self.pref = QComboBox(); self.pref.addItems(PREFS)
        row4 = QHBoxLayout(); row4.addWidget(QLabel("都道府県")); row4.addWidget(self.pref)
        form_layout.addLayout(row4)
        self.kenpo = QComboBox(); self.kenpo.addItems(list(KENPO_RATE.keys()))
        row5 = QHBoxLayout(); row5.addWidget(QLabel("健康保険種類")); row5.addWidget(self.kenpo)
        form_layout.addLayout(row5)
        # --- 配偶者年収（配偶者控除用） ---
        self.spouse_income = QLineEdit("0")
        row6 = QHBoxLayout(); row6.addWidget(QLabel("配偶者年収 / 円")); row6.addWidget(self.spouse_income)
        form_layout.addLayout(row6)
        # --- 控除・シミュ ---
        self.life_insurance = QLineEdit("0")
        row7 = QHBoxLayout(); row7.addWidget(QLabel("生命保険料 / 年間(円)")); row7.addWidget(self.life_insurance)
        form_layout.addLayout(row7)
        self.quake_insurance = QLineEdit("0")
        row8 = QHBoxLayout(); row8.addWidget(QLabel("地震保険料 / 年間(円)")); row8.addWidget(self.quake_insurance)
        form_layout.addLayout(row8)
        self.medical_expense = QLineEdit("0")
        row9 = QHBoxLayout(); row9.addWidget(QLabel("医療費合計 / 年間(円)")); row9.addWidget(self.medical_expense)
        form_layout.addLayout(row9)
        self.home_loan = QLineEdit("0")
        row10 = QHBoxLayout(); row10.addWidget(QLabel("住宅ローン残高 / 年末時点(円)")); row10.addWidget(self.home_loan)
        form_layout.addLayout(row10)
        self.furusato = QLineEdit("0")
        row11 = QHBoxLayout(); row11.addWidget(QLabel("ふるさと納税 / 年間(円)")); row11.addWidget(self.furusato)
        form_layout.addLayout(row11)
        # --- 源泉徴収税額入力 ---
        self.withheld_tax = QLineEdit("0")
        row12 = QHBoxLayout(); row12.addWidget(QLabel("源泉徴収税額 / 円")); row12.addWidget(self.withheld_tax)
        form_layout.addLayout(row12)
        # --- キャッシュフロー ---
        self.rent = QLineEdit("0")
        row13 = QHBoxLayout(); row13.addWidget(QLabel("家賃 / 月額(円)")); row13.addWidget(self.rent)
        form_layout.addLayout(row13)
        self.living = QLineEdit("0")
        row14 = QHBoxLayout(); row14.addWidget(QLabel("生活費 / 月額(円)")); row14.addWidget(self.living)
        form_layout.addLayout(row14)
        self.savings = QLineEdit("0")
        row15 = QHBoxLayout(); row15.addWidget(QLabel("毎月の貯金額 / 月額(円)")); row15.addWidget(self.savings)
        form_layout.addLayout(row15)
        # --- 目標手取り入力 ---
        self.reverse_goal = QLineEdit("0")
        row16 = QHBoxLayout(); row16.addWidget(QLabel("目標手取り / 月額(円)")); row16.addWidget(self.reverse_goal)
        form_layout.addLayout(row16)
        # --- OCR入力 ---
        if OCR_AVAILABLE:
            self.ocr_btn = QPushButton("源泉徴収票OCR取込")
            self.ocr_btn.clicked.connect(self.ocr_input)
            form_layout.addWidget(self.ocr_btn)
        # --- PDF・CSV出力 ---
        self.pdf_btn = QPushButton("PDF保存")
        self.pdf_btn.clicked.connect(self.save_pdf)
        form_layout.addWidget(self.pdf_btn)
        self.csv_btn = QPushButton("CSV保存")
        self.csv_btn.clicked.connect(self.save_csv)
        form_layout.addWidget(self.csv_btn)

        main_layout.addWidget(input_group)
        # --- 計算ボタン ---
        self.calc_btn = QPushButton("計算")
        self.calc_btn.setStyleSheet("""
            QPushButton { background-color: #4CAF50; color: white; border-radius: 12px; padding: 10px 24px; font-size: 16px; font-weight: bold; border: none; transition: background 0.2s; }
            QPushButton:hover { background-color: #45a049; }
            QPushButton:pressed { background-color: #357a38; }
        """)
        self.calc_btn.clicked.connect(self.calculate)
        main_layout.addWidget(self.calc_btn, alignment=Qt.AlignHCenter)
        # --- 結果欄 ---
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setStyleSheet("""
            QLabel { margin-top: 16px; background: #ffffff; border-radius: 10px; border: 2px solid #81c784; padding: 15px; font-size: 18px; }
        """)
        main_layout.addWidget(self.result_label)
        # --- 年間キャッシュフロー欄 ---
        self.flow_label = QLabel("")
        self.flow_label.setWordWrap(True)
        self.flow_label.setStyleSheet("""
            QLabel { margin-top: 8px; background: #e3f2fd; border-radius: 10px; border: 1.5px solid #64b5f6; padding: 12px; font-size: 15px; color: #222; }
            table { border-collapse: collapse; width: 100%; }
            th, td { border: 1px solid #aaa; padding: 4px; text-align: right; }
            th { background: #bbdefb; }
        """)
        main_layout.addWidget(self.flow_label)
        # --- 控除解説 ---
        self.deduction_info_label = QLabel(self.deduction_info_html())
        self.deduction_info_label.setWordWrap(True)
        self.deduction_info_label.setStyleSheet("""
            QLabel { margin-top: 8px; background: #f1f8e9; border-radius: 10px; border: 1.5px solid #a5d6a7; padding: 12px; font-size: 15px; color: #222; }
            ul { margin-top: 0.5em; margin-bottom: 0.5em;}
            b { color: #2e7d32; }
        """)
        main_layout.addWidget(self.deduction_info_label)
        scroll.setWidget(inner)
        layout = QVBoxLayout(self)
        layout.addWidget(scroll)
        self.setLayout(layout)

    def deduction_info_html(self):
        return """
        <b>■ よく使う控除の仕組みとポイント</b><br>
        <ul>
        <li><b>基礎控除</b>：<u>全員</u>に自動適用（48万円）<br></li>
        <li><b>扶養控除</b>：16歳以上の子や親など、扶養している人数分（1人38万円～63万円）<br></li>
        <li><b>配偶者控除・特別控除</b>：配偶者の所得が一定以下なら<br></li>
        <li><b>社会保険料控除</b>：年金・健康保険・雇用保険料など全額<br></li>
        <li><b>生命保険料控除</b>：年間最大12万円までの保険料に応じて<br></li>
        <li><b>地震保険料控除</b>：最大5万円まで<br></li>
        <li><b>医療費控除</b>：年間10万円超の医療費を払ったら<br></li>
        <li><b>ふるさと納税（寄附金控除）</b>：「自己負担2,000円」で上限内なら全額戻る（お得！）<br></li>
        <li><b>住宅ローン控除</b>：住宅ローンでマイホームを買った人（税額そのものから還付）<br></li>
        </ul>
        <b>■ どういう時にどれを使う？</b><br>
        <ul>
        <li>家族が増えた → <b>扶養控除</b><br></li>
        <li>配偶者がパート等で年収103万円以下 → <b>配偶者控除</b><br></li>
        <li>生命保険・地震保険に入ってる → <b>各保険料控除</b><br></li>
        <li>医療費がたくさんかかった → <b>医療費控除</b>（確定申告）<br></li>
        <li>ふるさと納税をやる → <b>寄附金控除</b>（年収別で上限シミュ可能）<br></li>
        <li>マイホーム新築・購入 → <b>住宅ローン控除</b><br></li>
        </ul>
        <b>■ どのくらいまで得？（おおまかな目安）</b><br>
        <ul>
        <li><b>ふるさと納税</b>：年収400万円・独身なら約43,000円、年収600万円なら約77,000円まで自己負担2,000円で返礼品をGET<br></li>
        <li><b>生命保険料控除</b>：年間保険料8万円以上で最大所得控除4万円（住民税2.8万円）<br></li>
        <li><b>住宅ローン控除</b>：年末残高の0.7%分を最大13年間控除（上限あり）<br></li>
        <li><b>医療費控除</b>：10万円超の部分が控除、還付率は所得税率により変動（5～45%）<br></li>
        </ul>
        <span style="color:#777">
        ※詳細条件は国税庁HP等を参照。<br>
        ※「お得ライン」は家族構成・年齢・年収・保険の種類で上下します。
        </span>
        """

    def calculate(self):
        try:
            vals = dict(
                base_salary=int(self.base_salary.text()),
                bonus_month=self.bonus_month.value(),
                age=self.age.value(),
                num_dependents=self.num_dependents.value(),
                pref=self.pref.currentText(),
                kenpo_type=self.kenpo.currentText(),
                life_ins=float(self.life_insurance.text()),
                quake_ins=float(self.quake_insurance.text()),
                med_exp=float(self.medical_expense.text()),
                home_loan=float(self.home_loan.text()),
                furusato=float(self.furusato.text()),
                spouse_income=float(self.spouse_income.text()),
                withheld_tax=float(self.withheld_tax.text()),
                rent=float(self.rent.text()),
                living=float(self.living.text()),
                savings=float(self.savings.text()),
            )
            reverse_goal = float(self.reverse_goal.text())
            vals['reverse_goal_take'] = reverse_goal if reverse_goal > 0 else None

            (
                annual_salary, tedori, soc_ins, shotokuzei, juminzei,
                refund, add_tax, flows, reverse_annual
            ) = estimate_income(**vals)

            txt = (
                f"<b>【計算結果】</b><br>"
                f"<b>年収（額面）:</b> {annual_salary:,.0f} 円<br>"
                f"<b>社会保険料 合計:</b> {soc_ins:,.0f} 円<br>"
                f"<b>所得税:</b> {shotokuzei:,.0f} 円<br>"
                f"<b>住民税:</b> {juminzei:,.0f} 円<br>"
                f"<b>手取り（概算）:</b> <span style='color:#2e7d32'>{tedori:,.0f} 円</span><br>"
            )
            if vals['withheld_tax'] > 0:
                txt += "<b>【還付・追加納税シミュ】</b><br>"
                txt += f"<b>還付予定:</b> <span style='color:#1976d2'>{refund:,.0f} 円</span><br>" if refund else ""
                txt += f"<b>追加納税:</b> <span style='color:#c62828'>{add_tax:,.0f} 円</span><br>" if add_tax else ""
            if reverse_annual:
                txt += f"<b>【目標手取り→必要年収逆算】</b><br>月{reverse_goal:,.0f}円以上の手取りを得るには…<br>"
                txt += f"<b>必要な額面年収:</b> <span style='color:#ff9800'>{reverse_annual:,.0f} 円</span><br>"

            self.result_label.setText(txt)
            # --- キャッシュフロー表をHTML生成 ---
            flow_html = "<b>【年間キャッシュフロー表】</b><br><table><tr><th>月</th><th>給料</th><th>社保</th><th>住民税</th><th>所得税</th><th>家賃</th><th>生活費</th><th>貯金</th><th>月末残</th><th>累積残</th></tr>"
            for row in flows:
                flow_html += "<tr>" + "".join([f"<td>{x:,.0f}</td>" if i else f"<td>{x}</td>" for i, x in enumerate(row)]) + "</tr>"
            flow_html += "</table>"
            self.flow_label.setText(flow_html)

        except Exception as e:
            QMessageBox.warning(self, "エラー", f"計算中にエラーが発生しました: {e}")

    def ocr_input(self):
        if not OCR_AVAILABLE:
            QMessageBox.warning(self, "OCRエラー", "OCRライブラリがインストールされていません。\n\npip install pytesseract pillow")
            return
        file, _ = QFileDialog.getOpenFileName(self, "画像ファイルを選択", "", "画像ファイル (*.png *.jpg *.jpeg *.bmp *.pdf)")
        if not file:
            return
        img = Image.open(file)
        text = pytesseract.image_to_string(img, lang='jpn')
        # 超簡易実装: 源泉徴収票から"支払金額","社会保険料等の金額","源泉徴収税額"を正規表現で探す
        import re
        get = lambda label: next((re.search(rf"{label}[^\d]*([\d,]+)", text)), None)
        pay = get("支払金額"); soc = get("社会保険料"); tax = get("源泉徴収税額")
        if pay: self.base_salary.setText(str(int(pay.group(1).replace(',', '')) // 12))
        if soc: pass  # 必要なら社会保険欄も自動入力可能
        if tax: self.withheld_tax.setText(str(int(tax.group(1).replace(',', ''))))
        QMessageBox.information(self, "OCR結果", f"OCR読取内容：\n{(text[:400])}\n…")

    def save_pdf(self):
        if not PDF_AVAILABLE:
            QMessageBox.warning(self, "PDFエラー", "reportlabライブラリが必要です。\npip install reportlab")
            return
        fname, _ = QFileDialog.getSaveFileName(self, "PDF保存", "", "PDFファイル (*.pdf)")
        if not fname: return
        c = canvas.Canvas(fname, pagesize=A4)
        c.setFont("NotoSansJP", 12)
        y = 800
        c.drawString(30, y, "【生活・税金・キャッシュフロー結果】")
        y -= 30
        lines = self.result_label.text().replace("<br>", "\n").replace("<b>", "").replace("</b>", "").replace("<span style='color:#2e7d32'>", "").replace("</span>", "")
        for line in lines.split("\n"):
            c.drawString(30, y, line)
            y -= 22
        c.save()
        QMessageBox.information(self, "PDF保存", "PDF保存が完了しました。")

    def save_csv(self):
        fname, _ = QFileDialog.getSaveFileName(self, "CSV保存", "", "CSVファイル (*.csv)")
        if not fname: return
        try:
            # ↓ここを修正
            with open(fname, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["月", "給料", "社保", "住民税", "所得税", "家賃", "生活費", "貯金", "月末残", "累積残"])
                html = self.flow_label.text()
                import re
                rows = re.findall(r"<tr>(.*?)</tr>", html)
                for r in rows[1:]:  # 1行目はヘッダ
                    cols = re.findall(r"<td>(.*?)</td>", r)
                    writer.writerow(cols)
            QMessageBox.information(self, "CSV保存", "CSV保存が完了しました。")
        except Exception as e:
            QMessageBox.warning(self, "CSV保存エラー", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = IncomeCalculator()
    w.resize(600, 900)
    w.show()
    sys.exit(app.exec_())
