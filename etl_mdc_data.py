"""
mdc-data/ の全17ExcelをLong形式に変換して output/mdc_long.parquet に保存する。

列構成（出力）:
  mdc, mdc名, 疾患コード, 疾患名, 手術コード, 告示番号, 病院名, 件数, 在院日数
"""

from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).parent / "mdc-data"
OUTPUT_DIR = Path(__file__).parent / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

MDC_NAMES = {
    "01": "神経系疾患",
    "02": "眼科系疾患",
    "03": "耳鼻咽喉科系疾患・口腔顎疾患",
    "04": "呼吸器系疾患",
    "05": "循環器系疾患",
    "06": "消化器系疾患・肝臓胆道膵臓",
    "07": "筋骨格系疾患",
    "08": "皮膚・皮下組織の疾患",
    "09": "乳房の疾患",
    "10": "内分泌・栄養・代謝疾患",
    "11": "腎・尿路系・男性生殖器疾患",
    "12": "女性生殖器・産褥期疾患",
    "13": "血液・造血器・免疫臓器疾患",
    "14": "新生児疾患・先天性奇形",
    "15": "小児疾患",
    "16": "外傷・熱傷・中毒",
    "18": "その他",
}

SKIP_SURGERY = {"97（輸血以外の再掲）"}
NULL_VALUES  = {"-", "nan", "", "None"}

all_records = []

for path in sorted(DATA_DIR.glob("疾患別手術別集計_MDC*.xlsx")):
    mdc_num  = path.stem.split("MDC")[-1]
    mdc_name = MDC_NAMES.get(mdc_num, mdc_num)

    df = pd.read_excel(path, header=None, dtype=str)

    # ── ヘッダー行の解析 ───────────────────────────────
    row_dcode    = df.iloc[0].ffill()   # 疾患コード（前方補完）
    row_dname    = df.iloc[1].ffill()   # 疾患名（前方補完）
    row_metric   = df.iloc[2].ffill()   # "件数" or "在院日数"（前方補完）
    row_surgery  = df.iloc[3]           # 手術コード

    # 列マップ: col_idx → (疾患コード, 疾患名, metric, 手術コード)
    col_map = []
    for col in range(3, len(df.columns)):
        d_code  = row_dcode.iloc[col]
        d_name  = row_dname.iloc[col]
        metric  = row_metric.iloc[col]
        s_code  = row_surgery.iloc[col]

        if pd.isna(d_code) or pd.isna(s_code):
            continue
        s_str = str(s_code).strip()
        m_str = str(metric).strip()
        if s_str in SKIP_SURGERY:
            continue
        if m_str not in {"件数", "在院日数"}:
            continue

        col_map.append((col, str(d_code).strip(), str(d_name).strip(), m_str, s_str))

    # ── データ行（ヘッダー4行の後）─────────────────────
    for _, row in df.iloc[4:].iterrows():
        h_code = str(row.iloc[0]).strip()
        h_name = str(row.iloc[2]).strip()

        if h_code in NULL_VALUES or h_name in NULL_VALUES:
            continue

        for col, d_code, d_name, metric, s_code in col_map:
            val_str = str(row.iloc[col]).strip()
            val = None
            if val_str not in NULL_VALUES:
                try:
                    val = float(val_str)
                except ValueError:
                    pass

            all_records.append({
                "mdc":    mdc_num,
                "mdc名":  mdc_name,
                "疾患コード": d_code,
                "疾患名":    d_name,
                "手術コード": s_code,
                "metric":    metric,
                "告示番号":  h_code,
                "病院名":    h_name,
                "value":     val,
            })

print(f"総レコード数: {len(all_records)}")

df_all = pd.DataFrame(all_records)

# ── pivot: metric を列方向に展開（件数・在院日数を別列に）
df_pivot = df_all.pivot_table(
    index=["mdc", "mdc名", "疾患コード", "疾患名", "手術コード", "告示番号", "病院名"],
    columns="metric",
    values="value",
    aggfunc="first",
).reset_index()
df_pivot.columns.name = None

# 列が存在しない場合に備えてデフォルト補完
for col in ["件数", "在院日数"]:
    if col not in df_pivot.columns:
        df_pivot[col] = None

print(f"ピボット後: {len(df_pivot)}行")
print(df_pivot.head(5).to_string())

out_path = OUTPUT_DIR / "mdc_long.parquet"
df_pivot.to_parquet(out_path, index=False)
print(f"\n保存完了: {out_path}")
