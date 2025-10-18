# モンテカルロ法アニメ集 — README

### 概要
モンテカルロ法やフーリエ解析を題材にした**教育用アニメーション**をGUI（PyQt5）から実行できます。  
以下の4本を収録：  
1. **モンテカルロ円周率推定**  
2. **バッファンの針**（3Dアニメ）  
3. **モンテカルロ積分（f(x)=x²）**  
4. **フーリエ変換アニメ（信号回転・重心可視化）**

> ※ プログラム内で `matplotlib` の日本語フォントを **Hiragino Sans（macOS）** に設定しています。Windows/Linux では各自の日本語フォントに合わせて書き換えてください。


## 詳細
- 実行環境 : Windows 11 / macOS / Linux（Python仮想環境を推奨）  
- 言語 : Python 3.12系  
- 主要ライブラリ :  
  - numpy 2.x  
  - matplotlib 3.x  
  - PyQt5 5.x（GUI）  

> macOS（Apple Silicon）でも動作します。PyQt5 のビルドに時間がかかることがあります。


## フォルダ構成（最小）
```
project_root/
├─ main.py          # ← あなたが提示したプログラム本体
└─ README.md        # ← 本ファイル
```
> 参照テンプレートの `import/ result/ src/` 構成は本プログラムでは必須ではありません。必要に応じて追加してください。


## セットアップ
### 1) 仮想環境の作成（任意）
```bash
# Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1

# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### 2) 依存ライブラリのインストール
```bash
pip install --upgrade pip
pip install numpy matplotlib PyQt5
```

> **フォント設定（任意）**  
> `main.py` 冒頭付近にある  
> ```python
> plt.rcParams['font.family'] = 'Hiragino Sans'
> ```
> を、Windows なら例：  
> ```python
> plt.rcParams['font.family'] = 'Yu Gothic'
> ```
> Linux なら例：
> ```python
> plt.rcParams['font.family'] = 'IPAPGothic'
> ```
> などに変更してください。

## 使い方
1. ターミナル/コマンドプロンプトでプロジェクトのディレクトリへ移動  
   - 例（Windows）:
     ```bash
     cd "C:\path\to\project_root"
     ```
   - 例（macOS/Linux）:
     ```bash
     cd /path/to/project_root
     ```
2. **main.py を実行**
   ```bash
   # Windows
   python main.py
   # macOS / Linux
   python3 main.py
   ```
3. 起動したGUIで目的のアニメーションボタンをクリック

### 各アニメの概要と調整ポイント
- **1: モンテカルロ円周率推定**
  - 乱数点数 `N=2000`。描画色（円・点・背景）や点群サイズは関数内で調整可能。
- **2: バッファンの針（3D）**
  - 針長 `L`、線間隔 `d`、投下数 `N` を関数内で調整可能。`frames_per_drop` を増やすと投下アニメがゆっくりに。
- **3: モンテカルロ積分（f(x)=x²）**
  - サンプル数 `N`、関数 `f` を書き換えることで他関数の面積推定にも流用可能。
- **4: フーリエ変換アニメ**
  - 信号の周波数成分 `freqs = [2, 3]` を変更可能。サンプリング周波数 `fs` や信号長 `T` も調整可。

> **補足**: `matplotlib.animation.FuncAnimation` を用いているため、実行環境のバックエンド設定に依存します。GUIと干渉する場合、バックエンドの切替を検討してください（例: `Qt5Agg`）。


## よくあるエラーと対処
- **PyQt5 のインストールに失敗する**  
  - `pip install --upgrade pip setuptools wheel` を先に実行。  
  - Apple Silicon で問題が出る場合は Xcode Command Line Tools の導入（`xcode-select --install`）や、Homebrew による Python の導入を検討。  
- **日本語が豆腐（□）になる / 文字化け**  
  - `plt.rcParams['font.family']` を環境にある日本語フォント名へ変更。  
- **アニメが真っ黒/表示されない**  
  - `matplotlib` のバックエンドが合っていない可能性。`import matplotlib; matplotlib.use("Qt5Agg")` を `pyplot` を import する前に記述。


## ライセンス
学内教育目的での利用を想定。外部配布する場合は適切なライセンス表記および各依存ライブラリのライセンスを遵守してください。


## Author
鈴木雅哉（B4）  
@2025.03.01
