# ECG R波検出・RRI/HRV解析ツール

### 概要
心電図（ECG）のCSVからR波を検出し，RRI系列・HRV指標（time/frequency domain）と各種図・CSVを自動生成するGUIツールです。

---

## 詳細
- 実行環境 : Windows 11 / macOS (Apple Silicon 含む)
- 言語 : Python 3.12.x 推奨
- 主なライブラリ :  
  `numpy` / `pandas` / `scipy` / `matplotlib` / `PyQt5` / `pygame`

> **フォントについて**  
> 既定は `Hiragino Sans`（macOS）。Windows では `IPAexGothic` に切り替えてください（`plt.rcParams['font.family']` のコメントを入れ替え）。

---

## フォルダ構成（推奨）
```
project_root/
├─ main.py                  # 本ツール本体（GUI）
├─ sound/
│   └─ level_up.mp3         # 解析完了音（必須。無い場合はエラー）
├─ input/                   # 入力CSV（任意。GUIから直接選択も可）
└─ output/                  # 出力先ルート（GUIで指定）
```

> 既存プロジェクトに組み込む場合は，上記に必ずしも一致する必要はありませんが，`sound/level_up.mp3` のパスだけは維持してください。

---

## 使い方
1. Python と依存ライブラリをインストール  
   - 例：`python -m venv .venv && .venv/Scripts/activate`（Windows） / `source .venv/bin/activate`（macOS）  
   - `pip install numpy pandas scipy matplotlib PyQt5 pygame`
2. `python main.py` を実行（GUIが起動）。
3. **ファイル選択**  
   - 「ファイルを選択（複数可）」でCSVを選ぶ **または** 「フォルダを選択（CSV一括処理）」でフォルダ内のCSVを一括処理。  
4. **出力フォルダ** を指定。各CSVごとに `output/<ファイル名>/` が作成されます。  
5. **解析パラメータ** を設定：  
   - サンプリング周波数 `fs [Hz]`（例：500）  
   - ヘッダー行数（データ開始までの行数）  
   - しきい値 `Rピーク検出しきい値 [μV]`（例：800）  
   - 自動設定：`時間列を自動生成`，`列名を自動生成`  
   - 削除列（列名または番号をカンマ区切り）  
   - 時刻列 / 信号列（列名または番号。番号は1始まり）  
   - 軸ラベル（例：`Time / s`，`ECG / μV`）  
   - 図の縦横比（例：`1:1`, `4:3`）とフォントサイズ
6. **ECG解析実行** を押すと処理が始まり，完了時に効果音が鳴ります。

> プレビューは先頭10行を表示します。設定変更後に「反映」ボタンを押すと削除列・列名の反映結果を確認できます。

---

## 入力CSVの前提
- ヘッダー行数（データ開始まで）を `ヘッダー行数` に指定。
- 列名が無い場合は **「列名を自動生成」** をONにし，必要に応じて先頭から `col1, col2, ...` を任意名に上書き指定可能。
- **時間列が無い場合** は **「時間列を自動生成」** をONにし，`fs` に基づいて `Time / s` を自動付与。
- 信号は**R波が正のピーク**になる向きで与えてください（必要なら事前に反転）。

---

## 出力（各ファイルごとに `output/<元ファイル名>/` に保存）
- `raw_signal.csv`：元波形（`Time / s`, `ECG / μV`）
- `raw_signal.png`：元波形の図（凡例枠なし・グリッドなし・タイトルなし）
- `ecg_rpeaks.png`：ECGとR波ピークの図
- `r_peaks.csv`：Rピーク時刻（`R_peak_time / s`）
- `rri.csv`：RRI系列（`RRI_time / s`, `RRI / s`）
- `rri_beat.png`：拍数を横軸にしたRRI散布図
- `rri_time.png` / `rri_time_2.png`：時刻を横軸にしたRRI図（スプライン補間表示あり）
- `rri_equal.csv` / `rri_equal_2.csv`：等間隔化RRI（1 Hz，再サンプル）
- `rri_psd.png`：RRIのPSD（Welch法，`Power / (ms²/Hz)`，LF/HF帯域を塗り分け）
- `hrv_metrics.csv`：HRV指標（以下の列を固定順で出力）  
  - `HR`，`meanNN`，`SDNN`，`RMSSD`，`NN50`，`pNN50`  
  - `LF / ms²`，`HF / ms²`，`LF/HF`，`nLF / `，`nHF / `

> さらに，解析した**全ファイルの要約**を `output/_summary/summary_hrv_metrics.csv` に集約出力します。

---

## 解析ロジック（要点）
- **R波検出**：`scipy.signal.find_peaks`（高さ ≥ しきい値，間隔 ≥ `0.25 s`）
- **RRI**：連続R波ピーク間隔の差分（秒）
- **PSD**：RRI中心化→拍境界時刻に対して 4 Hz 等間隔補間 → Welch（`nperseg<=256`）  
  - 帯域：LF=`0.04–0.15 Hz`，HF=`0.15–0.40 Hz`，TP=`0.04–0.40 Hz`  
  - 面積は台形則で算出（単位は `ms²`）。`LF/HF`, `nLF`, `nHF` を計算。

---

## よくあるエラーと対処
- **`sound/level_up.mp3` が見つからない**：`project_root/sound/level_up.mp3` を配置してください。
- **ピークが検出されない**：しきい値を下げる／信号を反転／前処理（ベースライン除去）を検討。
- **数値変換エラー**：対象列に文字列が混在している可能性。削除列設定やヘッダー行数を見直し。
- **文字化け**：CSVのエンコーディング（Shift-JIS/UTF-8）に注意。必要なら `encoding=` を指定して事前整形。

---

## 図表スタイル（研究メモ）
- グラフ：**タイトルなし**，**凡例枠なし**，**補助線（グリッド）なし**  
- 軸ラベル・出力CSVの列名には **「 / 単位」** 形式を採用（例：`Time / s`，`ECG / μV`）

---

## 開発メモ（列指定のルール）
- 列名 **または** 1始まりの列番号を指定可能（例：`1` は先頭列）。
- 削除列はカンマ区切りで複数指定可（例：`col3, 5, Noise`）。

---

## 動作確認済み例
- `fs = 500`，`ヘッダー行数 = 4`，`しきい値 = 800 μV`，`時間列自動生成 = ON`，`列名自動生成 = ON`

---

## Author
鈴木雅哉（B4）  
@2025.03.01
