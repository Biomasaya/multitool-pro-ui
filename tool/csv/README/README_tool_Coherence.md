# コヒーレンス解析ツール README

### 概要
CSV 形式の時系列データから、任意ペア間のコヒーレンス（`scipy.signal.coherence`）を計算し、周波数レンジを限定したスペクトルと平均コヒーレンス値を出力する GUI ツールです。グラフ（PNG）と数値（CSV）を自動保存します。

---

## 詳細
- 実行環境 : Windows 11（他 OS でも動作可想。PyQt5 と pygame のセットアップが必要）  
- 言語 : Python 3.12.x  
- 主要ライブラリ :  
  - pandas 2.2.x  
  - numpy 2.0.x  
  - scipy 1.14.x 以降（`signal.coherence`）  
  - matplotlib 3.9.x  
  - PyQt5 5.15.x  
  - pygame 2.6.x

> 参考：`pip install -r requirements.txt`（任意。下記「依存関係のインストール」参照）

---

## フォルダ構成（例）
※本ツールは GUI から入出力パスを選択できます。以下は運用の一例です。

```
project_root/
├─ src/
│   └─ main.py                # 本ツール（このスクリプト）
├─ import/                    # 入力 CSV を置く任意フォルダ（任意）
├─ result/                    # 出力先として指定する推奨フォルダ（任意）
├─ sound/
│   └─ level_up.mp3           # 処理完了時の通知音（必須ファイル）
└─ README.md
```

- 出力は、指定した出力先直下に **ファイル名ごとのサブフォルダ** を自動作成して保存します：  
  `result/<元CSV名>/raw_data/` と `result/<元CSV名>/coherence_data/`

---

## 使い方
### 1) 依存関係のインストール
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install pandas==2.2.3 numpy==2.0.1 scipy>=1.14.0 matplotlib>=3.9.0 PyQt5>=5.15.9 pygame>=2.6.0
```

> 任意：`requirements.txt` を用意して一括インストールにしても構いません。

### 2) 実行
```bash
cd path/to/project_root/src
python main.py
```
GUI が起動します。

### 3) GUI の各項目
- **ファイル選択**：個別複数 CSV もしくはフォルダ一括（CSV 拾い上げ）を選べます。  
- **出力フォルダ**：任意の空フォルダ or 既存フォルダを指定。  
- **列名（カンマ区切り）**：空欄なら自動連番。入力数 < 実列数の場合は不足分を自動連番で補完。  
- **削除する列**：列「名」または「番号(1 始まり)」で指定。複数はカンマ区切り。  
- **サンプリング周波数 [Hz]**：`Time` 列を `index/fs` で生成します。  
- **ヘッダー行数**：CSV の先頭でスキップする行数（数値）。  
- **コヒーレンス解析パラメータ**：`nperseg` / `noverlap` などを指定。  
- **解析ペア**：`A-B` 形式を `;` 区切りで複数指定。`all` で全ペア自動生成。  
- **解析周波数レンジ**：`fmin`〜`fmax` [Hz]。グラフ/CSV はこの範囲のみ。  
- **グラフ縦横比**：例 `1:1` / `4:3`。  
- **フォントサイズ**：軸ラベル・目盛・凡例の文字サイズ。

### 4) 実行後の出力
各入力ファイルごとに以下を生成します：

- `raw_data/cleaned_signal_raw.csv`  
  - `Time` 列（`index/fs`）を付与し、削除列反映後の信号を保存。
- `coherence_data/coherence_<ch1>_<ch2>.csv`  
  - 列：`Frequency / Hz`, `Coherence`
- `coherence_data/coherence_<ch1>_<ch2>.png`  
  - Y 軸：`Coherence`（[0,1]）。凡例枠線なし、タイトルなし。  
  - X 軸：`Frequency / Hz`
- `coherence_data/coherence_all_pairs.csv`  
  - 各ペアの平均コヒーレンス（指定レンジ内の単純平均）。列：`Pair`, `Coherence_mean`

---

## 入力 CSV の想定と前処理
- GUI で指定した **ヘッダー行数** だけ読み飛ばしてから、**ヘッダーなし**として読み込みます。  
- **列名**：
  - 未指定の場合 → `['Time', '1', '2', ...]` を自動生成（Time は後付け）。
  - 指定した場合 → 不足分は自動連番で補完し、総列数に丸め込みます。
- **削除列**：列名一致 or 1 始まりの番号指定で削除します。  
- **Time 列**：`index / fs` を先頭列として挿入します（CSV からの Time 列は使用しません）。

---

## 解析の仕様
- コヒーレンス：`scipy.signal.coherence(sig1, sig2, fs, nperseg, noverlap)` を使用。  
- 周波数レンジ：`fmin <= f <= fmax` の区間を抽出して出力・平均化。  
- 平均コヒーレンス：抽出区間の単純平均（`np.mean`）。

> **注意**：NaN/非数値は `to_numeric(..., errors='coerce').fillna(0)` により 0 で補完します。事前のフィルタリングは必要に応じて別途行ってください。

---

## よくあるエラーと対処
- **「パラメータが不正です」**：数値欄に文字列が入っていないか確認。  
- **「このフォルダにCSVがありません」**：拡張子が `.csv` であるか、サブフォルダではなく直下にあるか確認。  
- **完了音が鳴らない**：`sound/level_up.mp3` が存在するか、`pygame.mixer` が初期化できているか確認。  
- **フォントが大きすぎる/はみ出す**：フォントサイズを下げる or 縦横比を変更。

---

## ライセンス / 著者
- Author: 鈴木雅哉（B4）  
- Updated: 2025-03-01

---

## 付録：コマンドライン運用（任意）
GUI 前提の設計ですが、フォルダ運用を固定したい場合は以下の運用が便利です：

```
project_root/
├─ import/      # 入力 CSV を集約
└─ result/      # 出力先を固定
```

起動後、**import** と **result** をそれぞれ選択するだけでバッチ処理できます。
