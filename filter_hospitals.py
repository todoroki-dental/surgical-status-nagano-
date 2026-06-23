"""
mdc-data/ 内の全17Excelファイルから、対象7病院のみ残して上書き保存する。

対象病院（hospital-code.md より）:
  告示番号: 20071, 20072, 30678, 30679, 30680, 30694, 30698
"""

from pathlib import Path
import pandas as pd
from openpyxl import load_workbook

DATA_DIR = Path(__file__).parent / "mdc-data"

# hospital-code.md の告示番号
TARGET_CODES = {20071, 20072, 30678, 30679, 30680, 30694, 30698}

xlsx_files = sorted(DATA_DIR.glob("*.xlsx"))
print(f"対象ファイル数: {len(xlsx_files)}")

for path in xlsx_files:
    df = pd.read_excel(path, header=None, dtype={0: object})  # 列0を文字列として読む

    # ヘッダー行（0〜3行目）と データ行（4行目以降）を分離
    header_df = df.iloc[:4]
    data_df   = df.iloc[4:]

    # 告示番号（列0）を数値変換して照合
    def is_target(val):
        try:
            return int(float(val)) in TARGET_CODES
        except (ValueError, TypeError):
            return False

    mask = data_df.iloc[:, 0].apply(is_target)
    filtered_df = data_df[mask]

    # ヘッダー＋絞り込みデータを結合
    result_df = pd.concat([header_df, filtered_df], ignore_index=True)

    total_rows  = len(data_df)
    kept_rows   = len(filtered_df)
    sheet_name  = path.stem.split("_")[-1]  # 例: MDC01

    # 上書き保存
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        result_df.to_excel(writer, index=False, header=False, sheet_name=sheet_name)

    print(f"{path.name}: {total_rows}病院 → {kept_rows}病院に絞り込み")

print("\n完了")
