# 上肢動作関節角度解析ツール — README

### 概要
光学式モーションキャプチャで計測したマーカーデータ（`.trc`）から，
手先軌跡・速度・加速度・躍度および肩／肘／手首の関節角（オイラー角）を算出し，
CSV・PNG・アニメーション（GIF/MP4）として一括出力する **PyQt5 GUI** ツールです。  
単一ファイル処理とフォルダ一括処理の双方に対応します。

---

## 動作環境
- OS : Windows 11（他OSでも Python と依存関係が整っていれば動作可）
- 言語 : Python 3.12.4
- 追加ソフト : **FFmpeg**（MP4 出力に使用。PATH設定が必要）

## 依存ライブラリ
- numpy 2.0.1
- pandas 2.2.3
- scipy (signal, spatial.transform)
- PyQt5
- matplotlib

> 例：`requirements.txt`（必要に応じてプロジェクト直下に用意）
> ```txt
> numpy==2.0.1
> pandas==2.2.3
> scipy==1.13.*
> PyQt5==5.15.*
> matplotlib==3.9.*
> ```

### セットアップ（推奨）
```bash
# 仮想環境の作成（任意）
python -m venv .venv
# 有効化（Windows PowerShell）
. .venv\Scripts\Activate.ps1

# 依存のインストール
pip install -r requirements.txt
# もしくは個別に
pip install numpy==2.0.1 pandas==2.2.3 scipy PyQt5 matplotlib
```

---

## フォルダ構成（例）
```text
project_root/
├─ main.py                 # 本ツール本体（このREADMEのプログラム）
├─ import/                 # 入力 .trc を置く任意フォルダ（GUIで別場所も選択可）
├─ 01_output_shoulder/     # 肩の出力（自動生成）
├─ 02_output_elbow/        # 肘の出力（自動生成）
├─ 03_output_wrist/        # 手首の出力（自動生成）
└─ 04_output_hand/         # 手先の出力（自動生成）
```
> 出力フォルダは GUI の「出力先選択」で指定したディレクトリ直下に自動生成されます。

---

## .trc 入力について
- 本ツールのローダは，.trc の **4行目のヘッダ**（タブ区切り）からマーカ名を取得し，
  それ以降の数値行を `Time`, `Frame` などを含む形で読み込みます。
- マーカ名は GUI の「解剖学的特徴点マーカ名」に入力した名称と一致している必要があります。
  既定値は以下です（右側）：`C7, SN, SS, Senkotsu, chokotsuryo_R, chokotsuryo_L, kennpo_R, kennpo_L, DH_R, VH_R, LH_R, MH_R, RL_R, UL_R, M2_R, M5_R, yubi_R`。
- 欠損値（NaN）を含む時刻は自動的に除外されます。

---

## 使い方
1. **起動**
   ```bash
   cd "C:\path\to\project_root"
   python main.py
   ```
2. **入力を選択**
   - 「**trcファイル選択**」で単一ファイルを指定 **または**
   - 「**trcフォルダ選択**」でフォルダ内の `.trc` を一括処理  
     （どちらか一方を選択。切り替える場合は「解除」でリセット）
3. **出力先を選択**
   - 「**出力先選択**」で保存先フォルダを指定（必須）
4. **マーカ名を確認／編集**
   - 既定のマッピングを実験のマーカ名に合わせて調整
5. **出力オプションを選ぶ**
   - すべて既定で ON（任意に OFF 可能）
6. **［解析実行］**
   - 進行メッセージが下部プレビューに表示され，「完了」ダイアログが出ます。

---

## 出力（代表例）
### CSV
- `01_output_shoulder/joint_and_hand_all.csv`
  - `Time / s`, `Hand_X / mm`, `Hand_Y / mm`, `Hand_Z / mm`, `Hand_Speed / mm/s`, `Hand_Accel / mm/s2`, `Hand_Jerk / mm/s3`
  - `Shoulder_Flexion / deg`, `Shoulder_Abduction / deg`, `Shoulder_Rotation / deg`, `Shoulder_Horizontal / deg`
  - 角速度 `*_vel / deg/s`，角加速度 `*_acc / deg/s2`
- `02_output_elbow/elbow_all.csv`
  - 肘3軸（屈曲/外転/回旋）＋ `Forearm_Rotation / deg` と各微分量
- `03_output_wrist/wrist_all.csv`
  - 手関節3軸（屈曲/橈屈/回旋）と各微分量
- `*_all_lp.csv`
  - 上記の **7 Hz ローパス**（Butterworth 4次，filtfilt）後の系列

### 図（PNG）
- 手先軌道：`hand_xy_水平面_trajectory.png`，`hand_xz_矢状面_trajectory.png`，`hand_yz_前額面_trajectory.png`
- 速度・加速度・躍度（成分別／重ね合わせ／ローパスのみ など一式）
- 肩・肘・手首の角度まとめ図と各軸の個別図（raw / lp / overlay）
- ピーク指標：`hand_speed_with_peak*.png`，`hand_jerk_with_peak*.png`

### アニメーション
- `04_output_hand/hand_3d_trajectory.mp4`（FFmpeg）
- `04_output_hand/hand_3d_trajectory.gif`（PillowWriter）

---

## 解析の要点（実装に基づく仕様）
- **座標系定義**
  - 体幹：`X=右，Y=前，Z=上` を保持する直交基底（Senkotsu，腸骨稜，肩峰などから構成）
  - 上腕・前腕・手：各セグメントで局所座標系を定義し，**相対回転**から関節角を算出
- **関節角**：`scipy.spatial.transform.Rotation.as_euler('xyz', degrees=True)` を用いたオイラー角
- **前腕回旋**：前腕X軸と手X軸のなす角を別途算出
- **ローパス**：サンプリング周波数は `time` から推定，7 Hz / 4次の Butterworth を `filtfilt` で無位相化
- **欠損処理**：すべての必須マーカが **同一時刻に有効** なサンプルのみを採用

---

## トラブルシューティング
- **MP4が出力されない**：FFmpeg がインストールされていないか PATH が通っていません。`ffmpeg -version` で確認してください。
- **「カラムが存在しません」エラー**：GUI で設定したマーカ名と .trc 内の名称が一致していない可能性があります。
- **値が飛ぶ／ギザギザ**：マーカドロップの補間が未実装です。必要に応じて前処理で補完し，ローパス設定（fc=7.0）を調整してください。

---

## 使い方（クイック）
```bash
cd "C:\path\to\project_root"
python main.py
# GUIで trc（単一またはフォルダ）と 出力先 を選択 → 解析実行
```

---

## Author
- 鈴木雅哉（B4）  
- @2025.03.01
