"""
DPC手術別・病院別ダッシュボード
疾患と手術区分を選ぶと、7病院の件数割合をドーナツグラフで確認できる。
最大3グラフを縦に並べて比較できる。
"""

from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="DPC手術別病院ダッシュボード",
    page_icon="🏥",
    layout="wide",
)

BASE_DIR = Path(__file__).parent

HOSPITAL_SHORT = {
    "長野赤十字病院":                                              "赤十字",
    "長野市民病院":                                                "市民病院",
    "長野県厚生農業協同組合連合会　長野松代総合病院":                "松代総合",
    "長野県厚生農業協同組合連合会　南長野医療センター篠ノ井総合病院": "篠ノ井総合",
    "長野医療生活協同組合長野中央病院":                             "中央病院",
    "長野県立信州医療センター":                                     "信州医療C",
    "長野県厚生農業協同組合連合会　北信総合病院":                   "北信総合",
}

CHART_COLORS = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2",
    "#59A14F", "#EDC948", "#B07AA1",
]

NUM_CHARTS = 3


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_parquet(BASE_DIR / "output" / "mdc_long.parquet")
    df["病院短縮名"] = df["病院名"].map(HOSPITAL_SHORT).fillna(df["病院名"])
    return df


@st.cache_data
def load_surgery_names() -> dict:
    path = BASE_DIR / "surgery_table_long.csv"
    df = pd.read_csv(path, dtype={"手術コード": str, "疾患コード": str})
    return {(r["疾患コード"], r["手術コード"]): r["手術名"] for _, r in df.iterrows()}


df_all = load_data()
surgery_names = load_surgery_names()

mdc_list = df_all[["mdc", "mdc名"]].drop_duplicates().sort_values("mdc")
MDC_LABELS = [f"MDC{r['mdc']}：{r['mdc名']}" for _, r in mdc_list.iterrows()]


def get_surgery_label(disease_code: str, code: str) -> str:
    if code == "99":
        return "99：手術なし"
    if code == "97":
        return "97：その他の手術あり"
    name = surgery_names.get((disease_code, code), "")
    return f"{code}：{name}" if name else code


def build_surgery_options(df_disease: pd.DataFrame, disease_code: str) -> dict:
    avail = sorted(df_disease["手術コード"].unique())
    non99 = [c for c in avail if c != "99"]
    opts: dict[str, list[str] | None] = {}
    opts["全体（手術の有無を問わない）"] = None
    if "99" in avail:
        opts["手術なし（99）"] = ["99"]
    if non99:
        parts = (["97"] if "97" in non99 else []) + sorted(c for c in non99 if c != "97")
        label = f"手術あり合計（{'＋'.join(parts)}）"
        opts[label] = non99
        for code in sorted(non99):
            opts[get_surgery_label(disease_code, code)] = [code]
    return opts


def aggregate(df: pd.DataFrame) -> pd.DataFrame:
    result = []
    for (h_name, h_short), grp in df.groupby(["病院名", "病院短縮名"]):
        total = grp["件数"].sum(min_count=1)
        if pd.isna(total) or total == 0:
            continue
        valid = grp.dropna(subset=["件数", "在院日数"]).query("件数 > 0")
        w_los = (
            round((valid["件数"] * valid["在院日数"]).sum() / valid["件数"].sum(), 1)
            if len(valid) > 0 else None
        )
        result.append({"病院名": h_name, "病院短縮名": h_short, "件数": total, "在院日数": w_los})
    return (
        pd.DataFrame(result)
        .sort_values("件数", ascending=False)
        .reset_index(drop=True)
    )


def make_donut(df_agg: pd.DataFrame, title: str) -> go.Figure:
    total = df_agg["件数"].sum()
    fig = go.Figure(
        go.Pie(
            labels=df_agg["病院短縮名"],
            values=df_agg["件数"],
            hole=0.45,
            texttemplate="<b>%{label}</b><br>%{value:.0f}件<br>%{percent}",
            textposition="outside",
            marker=dict(colors=CHART_COLORS[: len(df_agg)]),
            hovertemplate=(
                "<b>%{label}</b><br>件数: %{value:.0f}<br>割合: %{percent}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        title=dict(text=title, font_size=14, x=0.5, xanchor="center"),
        showlegend=False,
        margin=dict(t=50, b=20, l=20, r=20),
        height=400,
        annotations=[
            dict(
                text=f"<b>合計<br>{total:.0f}件</b>",
                x=0.5, y=0.5,
                font_size=14,
                showarrow=False,
            )
        ],
    )
    return fig


def make_table_df(df_agg: pd.DataFrame) -> pd.DataFrame:
    total = df_agg["件数"].sum()
    df_t = df_agg[["病院名", "件数", "在院日数"]].copy()
    df_t["件数（在院日数）"] = df_t.apply(
        lambda r: f"{int(r['件数'])}件（{r['在院日数']}日）" if pd.notna(r["在院日数"]) else f"{int(r['件数'])}件",
        axis=1,
    )
    df_t["割合"] = (df_t["件数"] / total * 100).round(1).astype(str) + "%"
    return df_t[["病院名", "件数（在院日数）", "割合"]]


# ── サイドバー：グラフごとの設定 ───────────────────────────
configs = []  # (disease_code, disease_name, mode_label, selected_codes, df_disease)

with st.sidebar:
    st.header("グラフ設定")
    for i in range(1, NUM_CHARTS + 1):
        with st.expander(f"グラフ {i}", expanded=(i == 1)):
            mdc_sel = st.selectbox("MDC", MDC_LABELS, key=f"mdc_{i}")
            mdc_num = mdc_sel.split("：")[0].replace("MDC", "")

            df_mdc = df_all[df_all["mdc"] == mdc_num]
            diseases = df_mdc[["疾患コード", "疾患名"]].drop_duplicates().sort_values("疾患コード")
            d_labels = [f"{r['疾患コード']}：{r['疾患名']}" for _, r in diseases.iterrows()]
            d_sel = st.selectbox("疾患", d_labels, key=f"disease_{i}")
            d_code = d_sel.split("：")[0]

            df_disease = df_mdc[df_mdc["疾患コード"] == d_code].copy()
            d_name = df_disease["疾患名"].iloc[0]

            s_opts = build_surgery_options(df_disease, d_code)
            mode_sel = st.selectbox("手術区分", list(s_opts.keys()), key=f"surgery_{i}")
            selected_codes = s_opts[mode_sel]

            configs.append((d_code, d_name, mode_sel, selected_codes, df_disease))

# ── メインエリア：縦に3グラフ ────────────────────────────
st.title("🏥 DPC 手術別・病院別ダッシュボード")

for i, (d_code, d_name, mode_label, sel_codes, df_disease) in enumerate(configs, start=1):
    st.markdown(f"---")
    st.markdown(f"#### グラフ {i}　{d_code}：{d_name}　／　{mode_label}")

    df_filtered = df_disease if sel_codes is None else df_disease[df_disease["手術コード"].isin(sel_codes)]
    df_agg = aggregate(df_filtered)

    if df_agg.empty:
        st.warning("該当データがありません（件数0または全病院が未報告）")
        continue

    col_chart, col_table = st.columns([3, 2], gap="large")

    with col_chart:
        fig = make_donut(df_agg, f"{d_name}　{mode_label}")
        st.plotly_chart(fig, use_container_width=True, key=f"donut_{i}")

    with col_table:
        st.dataframe(
            make_table_df(df_agg),
            use_container_width=True,
            hide_index=True,
            height=min(60 + len(df_agg) * 55, 350),
        )
        st.caption("在院日数は件数加重平均。10件未満は非公表。")

        if sel_codes and len(sel_codes) == 1:
            name = surgery_names.get((d_code, sel_codes[0]), "")
            if name:
                st.info(f"**{sel_codes[0]}**：{name}")
