# 下肢アニメーション＋関節角度解析（TRC） — README

### 概要
光学式モーションキャプチャで取得した **.trc** マーカデータから、**骨盤・大腿・下腿・足部**の座標系を推定し、**股関節／膝関節／足関節**のオイラー角（Flexion, Abduction, Rotation）を算出・保存します。さらに、マーカ結線と各部位座標軸を可視化した**3Dアニメーション（GIF/MP4）**を自動生成します。GUI（PyQt5）で操作できます。

---

## 詳細
- **動作OS**: Windows 11（他のOSでもPython環境が整っていれば動作可）
- **言語**: Python 3.12.x
- **主要ライブラリ**
  - numpy 2.x
  - pandas 2.x
  - matplotlib 3.8+（Animation, PillowWriter, FFMpegWriter）
  - scipy 1.13+（`scipy.spatial.transform.Rotation`）
  - PyQt5 5.15+
  - Pillow 10+（GIF出力に使用）  
- **外部ソフト（任意）**: MP4 出力には **FFmpeg** の導入が必要です。

> 参考の元ネタ：  
> 「計測したマーカデータからリーチング動作部分を抜き出す」というREADME体裁に合わせ、下記の**フォルダ構成・使い方**を踏襲しています。

---

## フォルダ構成
研究データの整理を想定した推奨構成です（スクリプト自体はGUIで任意の場所を指定して動作します）。

```
00_marker_reaching/
├─ import/        # 光学式モーションキャプチャのマーカデータ（.trc）を置く
├─ result/        # 解析結果（角度CSV/PNG、アニメGIF/MP4）が出力される推奨フォルダ
├─ src/           # 本スクリプト（main.py など）を置く
└─ README.md
```

---

## 使い方
### 1) 依存関係のインストール
仮想環境の利用を推奨します。

```bash
# 例: Windows (PowerShell)
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip

# 必要パッケージ
pip install numpy pandas matplotlib scipy PyQt5 Pillow
```

MP4出力が必要な場合は **FFmpeg** をインストールし、`ffmpeg` がPATHに通っていることを確認してください。

### 2) TRCを配置
`import/` に **.trc** ファイルを置きます（任意フォルダでも可）。

### 3) ディレクトリへ移動 & 起動
```bash
# 例: Windows
cd "C:\...\00_marker_reaching\src"
python main.py
```

GUIが起動します。以下を順に指定してください。

1. **trcファイル選択** … 計測した `.trc` を選ぶ  
2. **出力先選択** … 例として `..\result` を指定  
3. **マーカ名指定** … TRC列名と一致させてください（デフォルトは以下の英略号）  
4. **オプション** … `GIF出力` / `MP4出力` / `アニメ画面表示` を必要に応じてON/OFF  
5. **［アニメ＋関節角度出力］** を押すと処理が開始されます

---

## マーカ命名（TRC列名の既定）
GUIの各欄には初期値として以下が入っています。実データの列名に合わせて変更可能です。

- 骨盤・股関節周り: `R_IC, L_IC, R_GT, L_GT`
- 大腿遠位: `R_LE, R_ME, L_LE, L_ME`
- 脛骨近位/遠位: `R_LT, R_MT, L_LT, L_MT`
- 果部: `R_LM, R_MM, L_LM, L_MM`
- 前足部: `R_MT1, R_MT5, L_MT1, L_MT5`
- （任意）踵: `R_CAL, L_CAL` があれば足部フレーム可視化が拡張されます

> 列名が見つからない場合はエラーになります（例：`カラム R_GT_X が存在しません！`）。

---

## 出力物
指定した出力先に、**左右 × 関節**でフォルダを自動生成し、**角度CSV/PNG**と**アニメ**を保存します。

```
<out_dir>/
├─ right/
│  ├─ hip/
│  │  ├─ R_hip_angles.csv
│  │  ├─ R_hip_Flexion.png
│  │  ├─ R_hip_Abduction.png
│  │  └─ R_hip_Rotation.png
│  ├─ knee/
│  │  └─ （同様）
│  └─ ankle/
│     └─ （同様）
├─ left/
│  ├─ hip/ …
│  ├─ knee/ …
│  └─ ankle/ …
├─ lower_limb_anim.gif   # チェックON時
└─ lower_limb_anim.mp4   # チェックON時（FFmpeg必須）
```

### 角度CSVの列
- `Time / s`
- `R_hip_Flexion / deg` 等（Flexion, Abduction, Rotation の3軸）  
※ 左右・関節に応じた接頭辞（`R_hip_*, L_knee_*` など）が付きます。

### 図（PNG）
各軸ごとに1枚ずつ保存されます。軸ラベルには単位が `"/ 単位"` 形式で付与されます。

---

## 算出の要点（再現性のためのメモ）
- 各フレームは対応マーカから**正規直交基底**を構成（例：`Y = Z × X`, `Z' = X × Y`）。
- 関節角は親子フレームの相対回転行列から **`Rotation.as_euler('xyz', degrees=True)`** で算出。
- 左右での力学的符号系を揃えるため、いくつかの軸で**符号反転**を実施：
  - 例：`L_hip[:,0/1]`, `L_ankle[:,1/2]`, `R_hip[:,1/2]`, `R_knee[:,0/2]` などコード内に明示。
- 欠損行は**全マーカ同時に有効なフレームのみ**を論理積で抽出。

> これらは `main.py` 内の `get_*_frame` 群・`analyze_and_animate` をご参照ください。

---

## トラブルシューティング
- **MP4が出力されない**: FFmpegが未導入 or PATH未設定の可能性。`ffmpeg -version` で確認してください。
- **列が見つからないエラー**: TRCの列名とGUIの入力が一致しているか確認。
- **真っ白/縮尺がおかしい**: アニメ初期スケールはマーカ座標のmin/maxで等方設定。外れ値があるとスケールが崩れます。前処理で外れ値除去を検討してください。

---

## よく使うコマンド例
```bash
# 解析用仮想環境の作成と起動（Windows PowerShell）
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install numpy pandas matplotlib scipy PyQt5 Pillow

# 起動
cd "C:\...\00_marker_reaching\src"
python main.py
```

---

## 参考：requirements.txt（任意）
研究室内で環境を固定したい場合に利用してください。

```
numpy>=2.0
pandas>=2.2
matplotlib>=3.8
scipy>=1.13
PyQt5>=5.15
Pillow>=10.0
```

---

## Author
- 鈴木 雅哉（B4）  
- @2025.03.01

