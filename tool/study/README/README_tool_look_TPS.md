# TPS格子変形ビジュアライザ

### 概要
薄板スプライン（Thin Plate Spline; TPS）により**格子を変形**し，**元の格子**と**変形後の格子**を左右に並べて可視化する PyQt5 + VTK 製のGUIツールです．制御点（赤点）をランダムに変位させることで，TPS変形の挙動を直感的に確認できます．ボタン1つで変形のやり直しやPNG保存が可能です．

---

## 詳細
- **動作環境** : Windows 11 / macOS 13+（Apple Silicon含む）
- **言語** : Python 3.12系
- **主要ライブラリ** :
  - `PyQt5`（GUI）
  - `vtk`（可視化／TPS計算）

> **インストール例（推奨：仮想環境）**
```bash
# 1) プロジェクト用フォルダへ移動
cd path/to/project

# 2) 仮想環境を作成・有効化（Windows）
python -m venv .venv
.venv\Scripts\activate

#    仮想環境を作成・有効化（macOS/Linux）
python3 -m venv .venv
source .venv/bin/activate

# 3) 依存関係をインストール
pip install --upgrade pip
pip install pyqt5 vtk
```

> **補足**
> - macOS で `vtk` のインストールに時間がかかる場合があります（ホイールサイズが大きいため）．> - 企業/大学ネットワーク環境ではプロキシ設定が必要な場合があります．

---

## フォルダ構成（最小）
```
project_root/
├─ main.py          # 本リポジトリのエントリポイント
└─ README.md        # 本ファイル
```
> 出力画像（`tps_grid.png`）はカレントディレクトリに保存されます．

---

## 使い方
1. **ディレクトリまで移動**
   ```bash
   cd "C:\path\to\project_root"        # Windows
   # または
   cd /path/to/project_root               # macOS/Linux
   ```

2. **mainファイルを実行**
   ```bash
   python main.py          # Windows
   # または
   python3 main.py         # macOS/Linux
   ```

3. **GUI操作**
   - **再ランダム変形**：制御点の変位をランダム生成し，TPS変形を再計算します．
   - **PNG保存**：現在の表示を `tps_grid.png` として保存します．
   - **終了**：アプリを終了します．

> 画面構成：左に**元の格子**，右に**TPS変形後の格子**を表示します．赤点はTPSの**制御点**です．

---

## コード設定のカスタマイズ
`main.py` 内の `TPSLookGUI` 初期化引数や関数を変更することで挙動を調整できます．

- **格子サイズと間隔**
  ```python
  gui = TPSLookGUI(nx=10, ny=6, spacing_x=20, spacing_y=20)
  ```
  - `nx, ny`：格子分割数（横×縦）
  - `spacing_x, spacing_y`：格子点間隔（px）

- **制御点の選択**（格子点インデックスのリスト）
  ```python
  self.control_indices = [
      0, nx//2, nx,
      (ny//2)*(nx+1), (ny//2)*(nx+1)+nx//2, (ny//2)*(nx+1)+nx,
      ny*(nx+1), ny*(nx+1)+nx//4, ny*(nx+1)+(3*nx)//4, ny*(nx+1)+nx
  ]
  ```
  任意のインデックスに変更可能です．

- **制御点の乱数変位範囲**
  ```python
  def random_control_points(control_points, dx_range=(-15, 30), dy_range=(-15, 30)):
      ...
  ```
  変位範囲を変更すると変形の強さが変わります．

- **線色・線幅などの描画プロパティ**
  ```python
  actor.GetProperty().SetColor(0, 0, 0)   # 黒
  actor.GetProperty().SetLineWidth(3)
  ```

- **TPSの基底関数**
  ```python
  tps.SetBasisToR2LogR()   # 薄板スプラインの標準設定
  ```

---

## よくあるトラブルシュート
- **`ImportError: No module named 'vtk'`**  
  → `pip install vtk` を実行してください．仮想環境が有効かも確認を．
- **PyQt関連のエラー（X11/Qtプラグインなど）**  
  → まず `pip install pyqt5` を確認．macOS では `python3` と `pip3` の混在に注意．
- **PNGが保存されない**  
  → 実行ディレクトリの書き込み権限を確認．`save_image()` 内のファイル名を絶対パスに変更するのも有効です．

---

## ライセンス
研究用途のサンプルとして提供．必要に応じてご自身のプロジェクト規約に合わせてください．

---

## Author
鈴木雅哉（B4）  
@2025.03.01
