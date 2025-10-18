# EMG–ANC 同期ツール README

### 概要
EMG の CSV と ANC ファイルを同期させ、**ANC 側のトリガ降下**を基準とする時間軸（`Time` 列）を EMG データに付与して保存します。GUI から **複数ファイル一括処理**、**先頭行プレビュー**、**ログ表示**が可能です。

## 詳細
- 実行環境 : Windows 11 / macOS (Apple Silicon / Intel) いずれも可  
- 言語 : Python 3.12 以上推奨（3.10+ で動作想定）

### 主要ライブラリ
- PyQt5
- pandas
- numpy

> 推奨固定例（任意）  
> pandas==2.2.3 / numpy==2.0.1 / PyQt5==5.15.11

---

## フォルダ構成（例）
```
project_root/
├─ emg_trigger_gui.py        # 本ツール（GUI）
├─ input_csv/                # EMG CSV を置く（任意）
├─ input_anc/                # ANC（.anc / .csv）を置く（任意）
├─ output/                   # 処理結果の保存先（任意）
└─ README.md                 # このファイル
```
> フォルダ名は任意です。GUI 上で各ファイル／出力先を指定できます。

---

## 使い方（クイックスタート）
1. **依存関係のインストール**
   ```bash
   # (推奨) 仮想環境を作成して有効化
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS/Linux
   source .venv/bin/activate

   pip install --upgrade pip
   pip install PyQt5 pandas numpy
   ```

2. **起動**
   ```bash
   python emg_trigger_gui.py
   ```

3. **GUI 操作**
   - 「**CSVファイル選択（複数可）**」または「**CSVフォルダ選択**」で EMG の CSV を選ぶ  
   - 「**ANCファイル選択（複数可）**」または「**ANCフォルダ選択**」で ANC ファイル（`.anc` もしくは `.csv`）を選ぶ  
   - 「**出力先フォルダ**」を指定  
   - 必要に応じて **パラメータ**（サンプリング周波数、スキップ行数、列名、削除列、ANC 閾値等）を設定  
   - **処理実行** → `*_trigger_aligned.csv` が出力フォルダに保存されます

---

## 入出力仕様

### 入力
- **EMG**: CSV（データ本体の前にヘッダ行がある場合は「CSV ヘッダー行数」でスキップ）
- **ANC**: `.anc` または `.csv`（データ本体の前にヘッダ行がある場合は「ANC ヘッダー行数」でスキップ）

> **ファイル対応**は「同名ベース」で行います（拡張子を除くファイル名が一致するペアを処理）。  
> 例）`S01_task1.csv`（EMG） ↔ `S01_task1.anc`（ANC）

### 出力
- `out_dir/<元EMG名>_trigger_aligned.csv`
- 先頭列 `Time`（単位: 秒）が追加され、以降に処理済みデータ列が続きます。

---

## アルゴリズム概要（トリガ検出）
- ANC データの **時間列**（指定列）と **同期列**（指定列）を読み込み、  
  しきい値 `threshold` を **上回っている直前サンプル**から**下回った瞬間**（立下り）を検出。
- 最後に検出された立下りの時間 `trigger_time` に `delay`（秒）を加え、EMG 側の `Time`= `trigger_time + n / fs` として付与。

---

## GUI パラメータの意味
- **サンプリング周波数 [Hz] (`fs`)**: `Time` 列生成に使用（例: 1000）
- **CSV ヘッダー行数**: EMG CSV のデータ本体までにあるスキップ行数
- **列名（カンマ区切り）**: EMG CSV の列名を任意指定（空欄可）。指定数 < 実列数のときは自動補完。
- **削除する列**: 列名または 1 始まりの列番号で指定（カンマ区切り）
- **ANC 時間列 / 同期列**: ANC 側で時間とスイッチ（同期信号）の列番号（0 始まり）
- **ANC 閾値**: 立下り検出に使うしきい値（例: 10000）
- **ANC 遅延 [秒] (`delay`)**: 立下り検出時刻に加える遅延（例: 0.5）
- **ANC ヘッダー行数**: ANC ファイルのスキップ行数
- **検出時間を丸める**: `Time` を小数第4位で四捨五入（出力の可読性向上）

---

## よくあるエラーと対処
- **「トリガが見つかりません」**  
  - 同期列が正しいか、しきい値が適切か、ヘッダー行数が正しいかを確認
- **「対応するANCファイルなし」**  
  - EMG/ANC の**拡張子を除くファイル名を一致**させる（例: `S01_task1.csv` と `S01_task1.anc`）
- **「CSV読込エラー / ANC読込エラー」**  
  - 実ファイル先頭数行を GUI プレビューで確認。区切り文字、文字化け、ヘッダー行数の誤りに注意。

---

## コマンドライン（GUI なしでの実行をしたい場合のヒント）
本ツールは GUI 前提ですが、`process_emg_with_trigger()` 関数を別スクリプトから呼び出すことで、
バッチ処理やパイプライン組み込みにも対応しやすい構成になっています。

```python
from emg_trigger_gui import process_emg_with_trigger
trigger_time, out_csv = process_emg_with_trigger(
    emg_path='path/to/emg.csv',
    anc_path='path/to/anc.csv',
    fs=1000, header_rows=10, colname_str='', delcol_str='',
    output_dir='output',
    anc_time_col=0, anc_switch_col=1, anc_thresh=10000, anc_delay=0.5, anc_header=11,
    round_time=True
)
```

---

## 動作確認のポイント
- GUI のプレビュー欄で **スキップ行数**が正しいか確認してから実行
- 出力 CSV の `Time` 列が **単調増加**しているか、また **トリガ時刻が想定位置**かを確認
- 同名ファイルの対応関係が崩れていないかを確認

---

## ライセンス
研究室内ユースを想定（必要に応じて追記してください）。

## Author
鈴木 雅哉（B4）  
@2025.03.01
