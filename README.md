# 万能データ・ファイル管理ツール README

### 概要
光学式モーションキャプチャで取得した `.trc` や各種データの **変換・前処理・可視化・解析** を、GUIベースで一括操作できるツールです。  
（参考リードミーの体裁に合わせ、最小限の手順で **リーチング動作抽出** 等の処理にも使える構成です）

## 詳細
- **実行環境** : Windows 11 / macOS (Intel/Apple Silicon)  
- **言語** : Python 3.12.4  
- **主要ライブラリ** :  
  - pandas, numpy, matplotlib, PyQt5, scipy, pillow, vtk, opencv-python, statsmodels, scikit-posthocs, pycwt, pygame

> 本ツールは初回起動時に `pip` の存在確認・任意アップグレードと、必要ライブラリの **自動インストール** を行います。

## フォルダ構成（例）
```
project_root/
├─ tool/
│  ├─ file/               # ファイル変換・削除・整形
│  ├─ image/              # 画像変換・基本操作
│  ├─ trc/                # TRC前処理・解析（上肢/下肢/補間/フィルタ等）
│  ├─ csv/                # CSV解析（EMG, FFT, Wavelet, Coherence, ECG 等）
│  ├─ study/              # 研究系（同期化/統計/推定/モデル/可視化）
│  ├─ convenience/        # 便利ツール（年収計算など）
│  └─ hobby/              # 趣味（描画/アニメ/ゲーム）
├─ import/                # 入力データを置く（例: .trc, .csv, 画像 等）
├─ result/                # 解析結果の出力先（ツール側で各自保存）
└─ main.py                # 本ツールのエントリポイント（GUI）
```

> 参考リードミーにある「import / result / src」構成にも対応できます。既存プロジェクトに合わせて `tool/` 配下や `src/` を配置してください。

## インストール・起動方法
### 1) Python 3.12.4 を用意
- Windows 11 / macOS で Python 3.12.4 をインストール。  
- `python -V` または `py -V` でバージョンを確認。

### 2) リポジトリ（本プロジェクト）を配置
- 任意の作業フォルダに `project_root/` を展開。

### 3) データを配置
- `import/` に `.trc`（Cortex/Visual3D 等）や解析対象の `.csv`、画像を置く。

### 4) 起動
- **Windows**
  ```bat
  cd C:\path	o\project_root
  py main.py
  ```
- **macOS**
  ```bash
  cd /path/to/project_root
  python3 main.py
  ```

初回起動時、`pip` の更新可否を確認し、必要ライブラリを自動インストールします（オンライン環境推奨）。

## 使い方（GUIの基本操作）
1. 起動すると左サイドバーに **ジャンル**（ファイル操作 / 画像操作 / TRCデータ処理 / CSVデータ処理 / 研究 / 便利 / 趣味）が表示されます。  
2. 各ジャンルの配下から **ツール名** を選択すると、右側に該当GUIが表示されます。  
3. 画面指示に沿って入力（例：`import/` のファイル選択、各種パラメータ設定）→ 実行。  
4. 出力は原則 `result/` など、各GUIの仕様に従い保存してください。

## 含まれる主なツール（抜粋）
- **ファイル操作**：ファイル変換、削除、データ整形  
- **画像操作**：画像変換、一般的な画像処理  
- **TRCデータ処理**：
  - NaN検査、列削除、OpenSim向け整形、フィルタリング、単一マーカー抽出
  - 3次元スプライン補間（※要検証の印が付いた機能は現在調整中）
  - **上肢/下肢の関節角度解析**、アニメーション表示
  - **躍度二乗最小（Minimum Jerk）モデル**、**関節トルク最小モデル** 等
- **CSVデータ処理**：EMGフィルタ、FFT、Wavelet、積分、MPF/MDF、コヒーレンス、ECG解析、補間・平均 など
- **研究系**：Cortex×sEMG同期化、筋活動度、統計処理、TPS可視化、モンテカルロ等
- **便利/趣味**：年収計算、描画、アニメ、ゲーム ランチャ

> ツール名末尾の「❌」「🔺」は **未検証/試験中** を示します。研究用途では出力の妥当性を都度確認してください。

## 要求ライブラリ（自動インストール対象）
以下は `main.py` 内の `pip_to_imports` に基づく一覧です。バージョン上限は固定していません（既存環境と衝突する場合は仮想環境推奨）。
```
pandas
numpy
matplotlib
PyQt5
scipy
pillow
vtk
opencv-python
statsmodels
scikit-posthocs
pycwt
pygame
```
> 研究の **再現性** を重視する場合は、将来の差分を避けるため `requirements.txt` を固定して運用してください（例：`pandas==2.2.3` など）。

### （任意）requirements.txt 例
```
pandas==2.2.3
numpy==2.0.1
matplotlib==3.9.*
PyQt5==5.15.*
scipy==1.13.*
pillow==10.*
vtk==9.*
opencv-python==4.10.*
statsmodels==0.14.*
scikit-posthocs==0.9.*
pycwt==0.4.*
pygame==2.6.*
```
> 研究PCの長期運用では、**仮想環境（venv/conda）＋固定requirements** を強く推奨します。

## トラブルシューティング
- **pip が見つからない / 権限エラー**：管理者（Windows: PowerShell 管理者、macOS: `sudo` 不要なユーザ環境）で再実行。初回はネット接続が必要です。  
- **PyQt5 の表示が崩れる**：OSの拡大縮小設定を見直し、マルチモニタ環境ではメインディスプレイで起動。  
- **Apple Silicon(macOS)でビルドが必要なパッケージ**：Xcode Command Line Tools を導入（`xcode-select --install`）。  
- **OpenGL/VTK 表示が真っ黒**：GPUドライバ/OSアップデート確認。仮想環境でバージョン組合せを調整。  
- **研究用の統計・信号処理の妥当性**：各メソッドの前提（フィルタ設計、ウィンドウ、正規化）をREADME記載やコードコメントに明記し、論文/手順書への参照を残してください。

## 使い方（最小手順・参考スタイル）
- 入力ファイルを `import/` に置く（例：`.trc` や `.csv`）。  
- ディレクトリへ移動：
  - Windows: `cd "C:--\00_marker_reaching"`（例）
- メインを実行：
  ```bash
  python main.py
  ```

## 開発メモ
- `main.py` はサイドバーの **順序** をもとに `QStackedWidget` の表示を切り替えます。新規ツールを追加する場合は `self.genre_tool_map` に GUI クラスを追加してください。  
- 本体アイコンは Qt 標準アイコンを仮設定。実運用では独自アイコンを推奨。  
- 研究機能は「未検証」印を明示し、出力の確認用プロットやログを併設すると再現性が高まります。

## ライセンス
研究室内利用を前提とした私的/学術目的での利用を想定（必要に応じて明確なライセンス条項を追記してください）。

## Author
鈴木 雅哉（B4）  
@2025.03.01
