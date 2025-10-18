# Minimum Jerk 3D 体幹基準モデル生成ツール

### 概要
光学式モーションキャプチャで計測したマーカデータ（`.trc`）を読み込み、**体幹基準**で最小躍度（minimum jerk）に従う**手先（Hand）到達軌道**を生成します。生成軌道に対して、**肩・肘の関節角度**、**速度・加速度・躍度**等を計算し、CSVとPNG群、さらに**3Dアニメーション（mp4 / gif）**として出力します。GUI（PyQt5）で操作でき、マーカ名や肩関節ROM（可動域）を変更可能です。

---

## 詳細

- **実行環境** : Windows 11 / macOS（Pythonが動作する環境）  
- **言語** : Python 3.12.4 以上推奨  
- **ライブラリ** :  
  - `pandas` 2.2.3  
  - `numpy` 2.0.1  
  - `matplotlib` 3.x  
  - `scipy` 1.13+（`scipy.spatial.transform.Rotation` を使用）  
  - `PyQt5` 5.x  
  - `Pillow`（gif 書き出し）  
  - `ffmpeg`（**mp4 書き出しに必須**。インストールされていない場合は gif のみ書き出されます）

> **補足**: `ffmpeg` は OS のパッケージマネージャ（Windows: 公式ビルド / winget、macOS: Homebrew など）で導入してください。

---

## フォルダ構成（推奨）
参考リードミーの構成を踏襲しつつ、本ツールは**GUIで入出力先を選択**できます。固定フォルダは不要ですが、再現性のため以下を推奨します。

```
00_marker_reaching/
├─ import/         # 光学式モーションキャプチャで計測したマーカデータ（.trc）を置く
├─ result/         # 出力（CSV / PNG / mp4 / gif）が入る
└─ src/
   └─ main.py      # 本プログラム（以下のコード）
```

---

## 使い方

### 1) 依存関係のインストール
仮想環境の作成を推奨します。

```bash
# 例 (Windows PowerShell / macOS bash/zsh)
python -m venv .venv
# Windows
.\\.venv\\Scripts\\activate
# macOS / Linux
source .venv/bin/activate

pip install -U pip
pip install pandas==2.2.3 numpy==2.0.1 matplotlib scipy PyQt5 Pillow
# mp4 出力を行う場合は、別途 ffmpeg を OS にインストール
```

### 2) 実行
リポジトリのルート（例: `00_marker_reaching/`）で以下を実行します。

```bash
cd path/to/00_marker_reaching/src
python main.py
```

GUI が起動します。

1. **trcファイル選択** … `import/` 内の `.trc` を指定  
2. **出力先選択** … `result/` フォルダを指定（任意のフォルダでOK）  
3. **マーカ名** … `.trc` の列名に合わせて必要に応じて修正  
4. **肩可動域設定(°)** … 屈曲/外転/回旋の上下限を設定（デフォルトは広域）  
5. **実行** … 計算・出力を開始  

> **注意**: `.trc` は Visual3D/Cortex 系の一般的なレイアウト（4行目: ヘッダにマーカ名、7行目以降: データ行、区切りはタブまたはスペース）を前提に読み込みます。カラム不足や名称不一致があるとエラーになります。

---

## 出力

- **CSV**
  - `minimum_jerk_3d_trajectory.csv`  
    - 列例：`Time / s`, `Hand_X / mm`, `Hand_Y / mm`, `Hand_Z / mm`,  
      `Elbow_X / mm`, …, `Shoulder_Flexion / deg`, `Elbow_Flexion / deg` など

- **PNG（グラフ）** — *タイトルなし、凡例枠線なし、補助線なし*  
  - `joint_angles_all.png`（肩・肘の角度 / deg）  
  - `shoulder_flexion_屈曲.png`, `shoulder_abduction_外転.png`, `shoulder_rotation_軸回旋.png`  
  - `elbow_flexion_屈曲伸展.png`  
  - 手先軌道の**各投影面**：`hand_trajectory_XY.png`, `hand_trajectory_XZ.png`, `hand_trajectory_YZ.png`  
  - 時系列：`hand_speed.png`（/ mm/s）, `hand_acceleration.png`（/ mm/s²）, `hand_jerk.png`（/ mm/s³）  
  - 躍度二乗：`hand_jerk_squared.png`（/ (mm/s³)²）  
  - 成分別：`hand_velocity_X|Y|Z.png`, `hand_acceleration_X|Y|Z.png`, `hand_jerk_X|Y|Z.png`

- **アニメーション**
  - `minimum_jerk_3d_arm.mp4`（`ffmpeg` がある場合）  
  - `minimum_jerk_3d_arm.gif`（常に出力）

- **テキスト（GUI 下部のログ）**
  - 上腕長 / mm、前腕長 / mm、肩位置、初期手位置、ゴール位置  
  - 初期姿勢 肩関節角度（屈曲・外転・軸回旋 / deg）  
  - 躍度ノルム二乗の積分値（最小躍度コスト関数）

---

## アルゴリズム概要

- **最小躍度軌道**：区間 `[0, T]` に対し、`f(t) = 10τ^3 - 15τ^4 + 6τ^5`（`τ = t/T`）で補間し、
  初期手位置 `hand0` からゴール `goal`（肩からの到達可能限界方向）へ3D補間。
- **逆運動学（肘位置）**：上腕長/前腕長と手先位置から、肘候補を円上でサンプリング。  
  **肩ROM拘束**（屈曲/外転/回旋の上下限）を満たす候補のみ残し、**連続性最小**（直前フレームに最も近い肘）を採用。
- **関節角度**：ISB準拠の**肩：X→Y→Z（屈曲→外転→軸回旋）**の順でオイラー角を算出。肘は上腕‐前腕ベクトルのなす角で屈曲を定義。

---

## マーカ設定（デフォルト）
GUI には以下のキー（英名）が並びます。`.trc` の列名に合わせて編集してください。

- 体幹系：`Senkotsu`, `kennpo_R`, `kennpo_L`, `chokotsuryo_R`, `chokotsuryo_L`
- 右上腕：`VH_R`, `DH_R`, `LH_R`, `MH_R`
- 右前腕・手：`RL_R`, `UL_R`, `M2_R`, `M5_R`

> 体幹座標系は、仙骨→骨盤中点（Y）、骨盤中点→剣結合中点（Z）、左ASIS→右ASIS（X）を基に直交化しています。

---

## 既知の前提・制限

- 右上肢のみを対象とした実装（左右切替は未実装）。
- `.trc` のヘッダ/列名/並びが想定と異なると読み込みに失敗します。
- `ffmpeg` が無い環境では `mp4` の保存はスキップされ、`gif` のみ保存されます。
- 数値は mm / s / deg を基本単位として出力します（凡例や軸ラベルに `/ 単位` の表記）。

---

## トラブルシュート

- **「カラム XXX が存在しません」エラー**  
  → GUI のマーカ名が `.trc` の列名と一致しているか確認してください。

- **mp4 が出力されない**  
  → `ffmpeg` が OS にインストールされ、PATH が通っているか確認してください。

- **関節角度が不自然**  
  → ROM（可動域）の上下限を見直す / マーカ配置のずれを点検する / ゴール設定の妥当性を確認。

---

## 実行例（Windows）

```powershell
cd C:\path\to\00_marker_reaching\src
python .\main.py
# GUI で import\sample.trc を選択し、出力先に ..\result を選択して実行
```

---

## ライセンス・著者

- **Author** : 鈴木雅哉（B4）  
- **Updated** : 2025-03-01  
- **連絡先** : （必要に応じて記載）

---

## 開発メモ（任意）

- コード主要関数：`load_trc_file`, `get_thorax_frame`, `get_upperarm_frame`, `get_forearm_frame`, `shoulder_angles_bio`, `minimum_jerk_trajectory_3d`, `ik_with_rom_and_best_elbow`  
- GUI クラス：`MinimumJerkSuper3DGUI`  
- 追加改善候補：左右切替、手先終端条件の拡張、サンプル `.trc` の同梱、可視化のカスタムテーマなど
