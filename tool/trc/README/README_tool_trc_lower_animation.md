# 下肢マーカ動作アニメーション生成ツール README

### 概要
光学式モーションキャプチャで計測した **TRC** 形式のマーカデータから、下肢セグメントを線分で結んだ **3Dアニメーション** を生成し、**GIF** および **MP4** として出力します。GUIから単一ファイル／フォルダ一括を選べます。

---

## 詳細
- **実行環境** : Windows 11（macOS / Linux でも Python と依存ライブラリ、FFmpeg があれば動作）  
- **言語** : Python 3.12.4  
- **ライブラリ** :
  - pandas 2.2.3
  - numpy 2.0.1
  - matplotlib 3.9系（FuncAnimation でGIF/MP4生成）
  - pillow（GIF書き出し用）
  - PyQt5（GUI）  
  - FFmpeg（MP4書き出し用・実行環境にインストールが必要）

> **注**: MP4 出力には FFmpeg の実行ファイルが PATH 上にある必要があります。GIF のみであれば FFmpeg なしでも動作します。

---

## TRC 入力仕様（重要）
本ツール内の `load_trc_file()` は、以下の **TRC フォーマット前提** で列名を解釈します。

- 先頭 4 行目（0始まりで `lines[3]`）に **列名**（タブ区切り）がある想定。
- **最初の2列**は `Frame`・`Time` などの **汎用列**（2列分をそのまま採用）。
- 3列目以降は **マーカ名** が並び、各マーカは **X/Y/Z の3列** に展開されます（例：`R_IC` → `R_IC_X`, `R_IC_Y`, `R_IC_Z`）。
- データ本体は 7 行目以降（`lines[6:]`）にある想定。

> 例：列名行に `Frame`, `Time`, `R_IC`, `L_IC`, `R_GT`, ... と並んでいる場合、データフレーム上は  
> `Frame`, `Time`, `R_IC_X`, `R_IC_Y`, `R_IC_Z`, `L_IC_X`, ... の順で読み込まれます。

TRC の列名が GUI 既定のマーカ名と異なる場合は、GUI 上で **列名（英名）を修正** してください。

---

## 結線ルール（描画されるセグメント）
体幹・大腿・下腿・足部の標準的な線分セットを用意しています（存在しないマーカの線分は自動的にスキップ）。
- 体幹（黒）: `R_IC–L_IC`, `R_IC–R_GT`, `R_GT–L_GT`, `L_IC–L_GT`
- 右大腿（赤）: `R_GT–R_LE`, `R_GT–R_ME`, `R_LE–R_ME`
- 右下腿（橙）: `R_LT–R_MT`, `R_LT–R_LM`, `R_MT–R_MM`, `R_LM–R_MM`
- 右足部（オレンジ）: `R_LM–R_MM`, `R_CAL–R_LM`, `R_CAL–R_MM`, `R_CAL–R_MT1`, `R_CAL–R_MT5`, `R_MM–R_MT1`, `R_LM–R_MT5`, `R_MT1–R_MT5`
- 左大腿（藍）: `L_GT–L_LE`, `L_GT–L_ME`, `L_LE–L_ME`
- 左下腿（青）: `L_LT–L_MT`, `L_LT–L_LM`, `L_MT–L_MM`, `L_LM–L_MM`
- 左足部（水色）: `L_LM–L_MM`, `L_CAL–L_LM`, `L_CAL–L_MM`, `L_CAL–L_MT1`, `L_CAL–L_MT5`, `L_MM–L_MT1`, `L_LM–L_MT5`, `L_MT1–L_MT5`

---

## 座標系の基準化
アニメーション生成前に、左腸骨稜（`L_IC`）の **最初のフレーム座標** を `[600, 800, 1200]` に並進させる移動を全マーカに適用します（`relocate_markers()`）。  
相対運動の見やすさを確保するための **平行移動のみ** で、回転やスケーリングは行いません。

---

## 推奨フォルダ構成
本ツールは任意の場所から入出力可能ですが、再現性のため以下を推奨します。

```
project_root/
├─ import/            # TRC 入力（任意）
├─ output/            # 出力ルート（GUIでここを選択）
│  ├─ gif/            # 生成GIF
│  └─ mp4/            # 生成MP4
└─ src/
   └─ main.py         # 本プログラム（任意の名称可）
```

---

## 使い方（GUI）
1. **実行**  
   ```bash
   python main.py
   ```
2. **入力選択**  
   - 「**trcファイル選択**」で単一ファイル、または「**trcフォルダ選択**」でフォルダ一括を指定。  
   - どちらか一方のみ有効です（選択時にもう一方は解除されます）。
3. **マーカ名指定**  
   - 既定の英名（例：`R_IC`, `L_IC`, ...）が TRC の列名と異なる場合、GUI の各テキスト欄を **実データの列名に合わせて修正**。
4. **出力先選択**  
   - 任意のフォルダを選択（推奨：`project_root/output`）。
5. **出力オプション**  
   - **GIF出力** / **MP4出力** / **画面にアニメ表示** から選択（複数可）。
   - **MP4** は FFmpeg 必須。PATH 未設定だと保存に失敗します。
6. **アニメーション生成** をクリック  
   - 進捗・結果は下部ログに表示。フォルダ一括時は各ファイルごとに結果を表示します。
   - 出力ファイル名は `元TRC名_lower_limb.(gif|mp4)`。

---

## コマンドライン（ヘッドレス）
本ツールは GUI 前提ですが、`save_lower_limb_animation()` を直接呼べばスクリプトからも利用可能です。

```python
df = load_trc_file("path/to/data.trc")
marker_dict = {"R_IC":"R_IC", "L_IC":"L_IC", ...}  # 必要に応じて列名を合わせる
out_files, _ = save_lower_limb_animation(
    df, marker_dict, output_dir="output",
    fname_base="sample_lower_limb", save_gif=True, save_mp4=False, show_window=False
)
print(out_files)  # {"gif": "output/gif/sample_lower_limb.gif"}
```

---

## インストール
### 1) 仮想環境（任意）
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
```

### 2) 依存関係
`pip` で必要ライブラリをインストールしてください。

```bash
pip install numpy==2.0.1 pandas==2.2.3 matplotlib pillow PyQt5
```

- **MP4 出力**：別途 **FFmpeg** をOSにインストールして PATH を通してください。

---

## 既知のエラーと対策
- **「マーカ XXX の全データが NaN」**  
  - TRC の列名が GUI 指定と一致していない可能性。GUIで列名を実データに合わせる。  
  - 欠損が多い場合は計測を確認。  
- **「出力オプションを1つ以上選択してください」**  
  - GIF/MP4/画面表示のいずれかを有効にする。  
- **MP4 が保存されない**  
  - FFmpeg が未インストール／PATH 未設定。まず GIF 出力で動作確認し、FFmpeg を導入。  
- **全マーカが NaN で有効データなし**  
  - TRC の数値が全て欠損。計測・書式・区切り文字（タブ）の確認。

---

## ライセンス
研究用途での内部利用を想定（必要に応じて追記してください）。

## Author
鈴木雅哉（B4）  
@2025.03.01
