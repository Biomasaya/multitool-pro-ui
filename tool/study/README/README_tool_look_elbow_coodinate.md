# 3D 肘位置イメージ可視化ツール — README

### 概要
肩点・手点・上腕/前腕長をもとに、**2球の交線（肘候補円）**と**肘平面**を3Dで可視化する PyQt5 アプリです。  
球の交差から得られる肘候補円、2つの肘解（Elbow1/Elbow2）、および可視化平面をマウス不要でワンクリック描画できます。

---

## 詳細
- 実行環境 : Windows 11 / macOS (Apple Silicon 含む)
- 言語 : Python 3.12 以上推奨
- ライブラリ :
  - PyQt5
  - matplotlib
  - numpy

> **メモ**: 提供スクリプトは `elbow_3d.png` をカレントディレクトリに保存します。

---

## フォルダ構成（推奨）
```
your-project/
├─ src/
│   └─ main.py          # 本READMEのプログラム本文
├─ result/              # 出力PNGを格納（自動生成されません。必要に応じて作成）
└─ README.md
```
※ 既存リポジトリに組み込む場合は、`src/main.py` の配置だけ合わせれば動作します。

---

## セットアップ
### 1) 仮想環境の作成（任意）
Windows:
```powershell
python -m venv .venv
.\.venv\Scriptsctivate
```

macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2) 依存パッケージのインストール
```bash
pip install PyQt5 matplotlib numpy
```

---

## 使い方
### 1) 実行
```bash
python src/main.py
```

### 2) 画面操作
- **再描画**: 3D図を再計算・再描画します（肩=原点、手=既定座標、上腕長/前腕長=既定値）。
- **PNG保存**: 表示中の図を `elbow_3d.png` として保存します。
- **終了**: アプリを閉じます。

> 既定の肩・手座標や上腕長/前腕長は、`plot_figure()` 内のパラメータ（`shoulder`, `hand`, `upper_len`, `fore_len`）を書き換えてください。

---

## 数学メモ（実装の要点）
- 肩中心半径 `upper_len`、手中心半径 `fore_len` の**2球の交線**は円になる。
- 肩→手ベクトル `ex = (hand - shoulder) / d`（`d` は両中心距離）。
- 円中心 `C = shoulder + a * ex`、`a = (upper_len^2 - fore_len^2 + d^2)/(2d)`。
- 円半径 `r = sqrt(upper_len^2 - a^2)`。法線は `ex`。
- 平面は3点（例: 肩・手・円上の一点）から外積で法線を求め、平面方程式を構成。

---

## 動作確認
- Python 3.12.4 / Windows 11, macOS 14 で起動・描画・保存を確認。

---

## よくあるエラー
- **`ModuleNotFoundError: No module named 'PyQt5'`**  
  → `pip install PyQt5` を実行してください。Apple Silicon でビルドが詰まる場合は Python を 3.11〜3.12 に切り替えると安定することがあります。

- **ウィンドウが出ない / すぐ終了する**  
  → ターミナルで実行し、エラー出力を確認してください。仮想環境の有効化も忘れずに。

---

## ライセンス
研究・教育目的での利用を想定。外部公開時は研究室方針/学会・誌面のライセンス指針に従ってください。

---

## Author
鈴木雅哉（B4）  
@2025.03.01
