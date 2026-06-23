"""
mdc-code-full.md から 疾患コード×手術区分（01〜07）の対応表を生成する。

出力:
  surgery_table_wide.xlsx  : 人間向けピボット表（疾患×手術コード列）
  surgery_table_long.csv   : Streamlit向けロング形式
"""

from pathlib import Path
import re
import pandas as pd

SRC = Path(__file__).parent / "mdc-code-full.md"
OUT_XLSX = Path(__file__).parent / "surgery_table_wide.xlsx"
OUT_CSV  = Path(__file__).parent / "surgery_table_long.csv"

# ── 1. パース ─────────────────────────────────────────────
rows = []
with SRC.open(encoding="utf-8") as f:
    for line in f:
        line = line.rstrip("\n")
        # ヘッダー行・空行をスキップ
        if not line or line.startswith("番号"):
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        dpc_code = parts[1].strip()   # 例: 010010xx03x00x
        dpc_name = parts[2].strip()   # 例: 脳腫瘍　頭蓋内腫瘍摘出術等　手術処置等２なし

        if len(dpc_code) < 10:
            continue

        disease_code = dpc_code[0:6]       # 1〜6桁
        surgery_code = dpc_code[8:10]      # 9〜10桁

        # 01〜07 のみ対象
        if not re.match(r"^0[1-7]$", surgery_code):
            continue

        # DPC名称を全角スペースで分割
        name_parts = dpc_name.split("　")  # 全角スペース
        disease_name = name_parts[0].strip() if len(name_parts) > 0 else ""
        surgery_name = name_parts[1].strip() if len(name_parts) > 1 else ""

        rows.append({
            "疾患コード": disease_code,
            "疾患名":   disease_name,
            "手術コード": surgery_code,
            "手術名":   surgery_name,
        })

df_long = pd.DataFrame(rows).drop_duplicates(subset=["疾患コード", "手術コード"])
# 手術コードをゼロ埋め文字列で統一（01〜07）
df_long["手術コード"] = df_long["手術コード"].astype(str).str.zfill(2)
df_long = df_long.sort_values(["疾患コード", "手術コード"]).reset_index(drop=True)

print(f"レコード数（重複除去後）: {len(df_long)}")

# ── 2. Streamlit向け CSV（ロング形式）─────────────────────
df_long.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
print(f"CSV出力: {OUT_CSV}")

# ── 3. 人間向け Excel（ワイド形式）───────────────────────
# pivot: 行=疾患コード+疾患名、列=手術コード01〜07
df_wide = df_long.pivot(
    index=["疾患コード", "疾患名"],
    columns="手術コード",
    values="手術名",
).reset_index()

# 列名を「手術01」形式に整形
df_wide.columns.name = None
rename_map = {c: f"手術{c}" for c in df_wide.columns if re.match(r"^0[1-7]$", str(c))}
df_wide = df_wide.rename(columns=rename_map)

# Excel出力 & 書式
with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
    df_wide.to_excel(writer, index=False, sheet_name="手術区分対応表")
    ws = writer.sheets["手術区分対応表"]

    # 列幅を自動調整
    col_widths = {
        "A": 14,   # 疾患コード
        "B": 30,   # 疾患名
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    # 手術列（C以降）は広め
    from openpyxl.utils import get_column_letter
    for i in range(3, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(i)].width = 45

    # ヘッダー行のスタイル
    from openpyxl.styles import PatternFill, Font, Alignment
    header_fill = PatternFill("solid", fgColor="1F4E79")
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = Font(color="FFFFFF", bold=True)
        cell.alignment = Alignment(horizontal="center", wrap_text=True)

    # 疾患コード列を中央揃え
    for row in ws.iter_rows(min_row=2, min_col=1, max_col=1):
        for cell in row:
            cell.alignment = Alignment(horizontal="center")

    # 偶数行に薄い背景色（視認性）
    stripe_fill = PatternFill("solid", fgColor="D6E4F0")
    for i, row in enumerate(ws.iter_rows(min_row=2), start=2):
        if i % 2 == 0:
            for cell in row:
                cell.fill = stripe_fill

    # 行の高さ（手術名が長いため）
    ws.row_dimensions[1].height = 30
    for i in range(2, ws.max_row + 1):
        ws.row_dimensions[i].height = 40

    # セルの折り返し設定（手術名列）
    for row in ws.iter_rows(min_row=2, min_col=3):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")

print(f"Excel出力: {OUT_XLSX}")
print("完了")
