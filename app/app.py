"""Arizona Water Conservation Platform: Streamlit dashboard (Team Adventurer, FSE570).

Run from the project root:  streamlit run app/app.py
Reads only files written by the three notebooks in data/processed/.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

TEAL, RUST, GRAY, INK = "#1A6E8C", "#B04A12", "#8FA7AE", "#16333D"

st.set_page_config(page_title="Arizona Groundwater Outlook", page_icon="💧", layout="wide")


# ----------------------------------------------------------------------------- data
@st.cache_data
def load():
    needed = ["basin_summary.csv", "basin_history.csv", "eval_by_wells.csv", "basin_eval.csv",
              "model_comparison.csv", "qc_summary.csv", "test_predictions.csv", "basins_dashboard.geojson",
              "model_info.json", "evaluation_summary.json"]
    missing = [f for f in needed if not (PROC / f).exists()]
    if missing:
        return None, missing
    d = {
        "summary": pd.read_csv(PROC / "basin_summary.csv"),
        "hist": pd.read_csv(PROC / "basin_history.csv"),
        "by_wells": pd.read_csv(PROC / "eval_by_wells.csv"),
        "basin_eval": pd.read_csv(PROC / "basin_eval.csv"),
        "compare": pd.read_csv(PROC / "model_comparison.csv"),
        "qc": pd.read_csv(PROC / "qc_summary.csv"),
        "test": pd.read_csv(PROC / "test_predictions.csv"),
        "geo": json.load(open(PROC / "basins_dashboard.geojson")),
        "info": json.load(open(PROC / "model_info.json")),
        "ev": json.load(open(PROC / "evaluation_summary.json")),
    }
    return d, []


D, missing = load()
if D is None:
    st.error("Processed data not found. Run the notebooks in order (01, 02, 03) first. Missing: " + ", ".join(missing))
    st.stop()

S, H, INFO, EV = D["summary"], D["hist"], D["info"], D["ev"]
forecast_years = S.FORECAST_YEAR.dropna().unique()
FY = int(INFO["last_complete_year"]) + 1
if len(forecast_years) and (len(forecast_years) != 1 or int(forecast_years[0]) != FY):
    st.error("Forecast years are inconsistent with model metadata. Re-run notebooks 02 and 03.")
    st.stop()
if not len(forecast_years):
    st.warning("No eligible forecasts were generated. Historical data and evaluation remain available.")
LY = FY - 1
MIN_WELLS = INFO["min_wells"]


def title(b: str) -> str:
    return b.title().replace(" Ama", " AMA").replace(" Ina", " INA")


S["NAME"] = S.BASIN.map(title)


def signed(x, d=1):
    return "n/a" if pd.isna(x) else f"{x:+.{d}f}"


# ----------------------------------------------------------------------------- sidebar
st.sidebar.title("💧 Arizona Groundwater Outlook")
page = st.sidebar.radio("View", ["Map and forecast", "Basin detail", "How good is the model?", "Data and method"])
st.sidebar.markdown("---")
st.sidebar.caption(
    f"Forecast: **median of changes in depth to water among paired monitored wells** in each basin from {LY} to {FY}, in feet. "
    "**Positive = deeper water table**; negative = shallower."
)
st.sidebar.caption("Team Adventurer · FSE570 capstone · Data: ADWR GWSI and ASU Arizona Water Observatory")


# ----------------------------------------------------------------------------- pages
def page_map():
    st.title("Where is Arizona's water table moving?")
    st.markdown(
        f"Forecast of how many feet each basin's typical well depth will change between **{LY} and {FY}**. "
        "For change maps, red means deeper and blue means shallower. Gray means no displayed value."
    )

    c1, c2, c3 = st.columns([2, 1.3, 1.3])
    metric = c1.selectbox("Map shows", [
        f"Forecast change {LY}→{FY} (ft)",
        "Average yearly change, last 10 years (ft/yr)",
        "Latest median depth to water (most recent year with data, ft)",
        "Satellite (GRACE) storage trend: context only",
    ])
    hide_sparse = c2.checkbox(f"Hide basins with fewer than {MIN_WELLS} wells", value=False,
                              help="Few paired wells may make the observed change less representative.")
    ama_only = c3.checkbox("Only Active Management Areas", value=False)

    df = S.copy()
    if ama_only:
        df = df[df.IS_AMA]
    col, diverging, lab = {
        metric.startswith("Forecast"): ("PRED_CHANGE_FT", True, "ft"),
        metric.startswith("Average"): ("RECENT_10YR_CHANGE", True, "ft/yr"),
        metric.startswith("Latest"): ("LATEST_LEVEL_FT", False, "ft"),
        metric.startswith("Satellite"): ("GRACE_GWS_TREND", True, "trend"),
    }[True]
    df = df.assign(VALUE=df[col])
    if hide_sparse:
        df.loc[df.PAIRED_WELLS_LATEST.fillna(0) < MIN_WELLS, "VALUE"] = np.nan

    df["HOVER_RANGE"] = np.where(df.PRED_CHANGE_FT.notna(),
                                 df.PRED_CHANGE_FT.map(lambda v: f"{v:+.1f}") + " ft (nominal 80% range " +
                                 df.LOWER.map(lambda v: f"{v:+.1f}") + " to " + df.UPPER.map(lambda v: f"{v:+.1f}") + ")",
                                 "no forecast")
    has = df.dropna(subset=["VALUE"])
    none = df[df.VALUE.isna()]

    fig = go.Figure()
    if len(none):
        fig.add_trace(go.Choroplethmap(geojson=D["geo"], locations=none.BASIN, featureidkey="properties.BASIN", z=[0] * len(none),
                                       colorscale=[[0, "#D9DEE0"], [1, "#D9DEE0"]], showscale=False, marker_line_color="#FFFFFF", marker_line_width=0.6,
                                       text=none.NAME, hovertemplate="<b>%{text}</b><br>no value shown (too little data)<extra></extra>"))
    kw = dict(zmid=0, colorscale="RdBu_r") if diverging else dict(colorscale="YlOrRd")
    if diverging:
        lim = max(float(np.nanpercentile(np.abs(has.VALUE), 95)), 1e-9) if len(has) else 1.0
        kw.update(zmin=-lim, zmax=lim)
    fig.add_trace(go.Choroplethmap(
        geojson=D["geo"], locations=has.BASIN, featureidkey="properties.BASIN", z=has.VALUE,
        marker_line_color="#FFFFFF", marker_line_width=0.6, colorbar=dict(title=lab, thickness=14),
        text=has.NAME, customdata=np.stack([has.HOVER_RANGE, has.WELL_COVERAGE.fillna("n/a"), has.LATEST_LEVEL_FT.round(0)], axis=-1),
        hovertemplate="<b>%{text}</b><br>Value: %{z:.2f}<br>Forecast: %{customdata[0]}<br>Wells: %{customdata[1]}"
                      "<br>Latest depth: %{customdata[2]} ft<extra></extra>", **kw))
    # "white-bg" draws the polygons with no online tiles, so the map works offline. Use "carto-positron" for a street basemap.
    fig.update_layout(map=dict(style="white-bg", center=dict(lat=34.25, lon=-111.65), zoom=5.8),
                      height=640, margin=dict(l=0, r=0, t=0, b=0))
    st.plotly_chart(fig, width="stretch")

    st.subheader(f"Basins ranked by forecast change, {FY}")
    t = S[S.HAS_FORECAST].copy()
    t["Range (80%)"] = t.LOWER.map(lambda v: f"{v:+.1f}") + " to " + t.UPPER.map(lambda v: f"{v:+.1f}")
    t["Backtest skill"] = t.BACKTEST_SKILL.map(lambda v: "n/a" if pd.isna(v) else f"{v:+.0%}")
    if hide_sparse:
        t = t[t.PAIRED_WELLS_LATEST >= MIN_WELLS]
    if ama_only:
        t = t[t.IS_AMA]
    t = t.sort_values("PRED_CHANGE_FT", ascending=False)
    out = t[["NAME", "PRED_CHANGE_FT", "Range (80%)", "WELL_COVERAGE", "LATEST_LEVEL_FT", "Backtest skill"]].rename(columns={
        "NAME": "Basin", "PRED_CHANGE_FT": "Forecast (ft)", "WELL_COVERAGE": "Well coverage", "LATEST_LEVEL_FT": "Latest depth (ft)"})
    st.dataframe(out.style.format({"Forecast (ft)": "{:+.2f}", "Latest depth (ft)": "{:.0f}"}), width="stretch", hide_index=True, height=360)
    st.caption("Backtest skill = how much smaller the model's past error was than assuming no change, for that basin (blank when the basin has too few "
               "well-measured test years). Negative means the model did worse than no change there.")


def page_detail():
    st.title("Basin detail")
    names = S.sort_values("NAME").NAME.tolist()
    default = names.index("Tucson AMA") if "Tucson AMA" in names else 0
    pick = st.selectbox("Basin", names, index=default)
    r = S[S.NAME == pick].iloc[0]
    h = H[H.BASIN == r.BASIN].sort_values("YEAR")

    if h.empty:
        st.info("No historical measurements are available for this basin.")
        return
    k = st.columns(4)
    k[0].metric(f"Median depth to water, {int(r.LAST_YEAR_WITH_DATA)}", f"{r.LATEST_LEVEL_FT:,.0f} ft" if pd.notna(r.LATEST_LEVEL_FT) else "n/a")
    k[1].metric(f"Forecast change {LY}→{FY}", f"{r.PRED_CHANGE_FT:+.1f} ft" if r.HAS_FORECAST else "no forecast",
                help="Positive = deeper water table.")
    k[2].metric("nominal 80% range", f"{r.LOWER:+.1f} to {r.UPPER:+.1f} ft" if r.HAS_FORECAST else "n/a")
    k[3].metric("Wells behind latest change", f"{r.PAIRED_WELLS_LATEST:.0f}" if pd.notna(r.PAIRED_WELLS_LATEST) else "n/a")

    if not r.HAS_FORECAST:
        st.warning("No forecast: this basin had no wells measured in both of the last two years, so its latest change cannot be computed.")
    elif r.WELL_COVERAGE.startswith("Sparse"):
        st.warning(f"Sparse data: the latest change rests on fewer than {MIN_WELLS} wells, so this forecast is indicative only. "
                   "Backtests show the model is no better than 'no change' for basin-years this thin.")
    elif pd.notna(r.BACKTEST_SKILL) and r.BACKTEST_SKILL < 0:
        st.info(f"Heads-up: in backtests the model did worse than 'no change' for this basin ({r.BACKTEST_SKILL:+.0%}). "
                "Interpret this forecast with caution.")

    first, last = int(h.YEAR.min()), int(h.YEAR.max())
    since = st.slider("Show years", first, last, (min(max(first, 1980), last), last)) if first < last else (first, last)
    hh = h[(h.YEAR >= since[0]) & (h.YEAR <= since[1])]

    left, right = st.columns(2)
    f1 = go.Figure(go.Scatter(x=hh.YEAR, y=hh.LEVEL_FT, mode="lines+markers", line=dict(color=TEAL), marker=dict(size=5),
                              customdata=hh.N_WELLS, hovertemplate="%{x}: %{y:.0f} ft<br>%{customdata:.0f} wells<extra></extra>"))
    f1.update_yaxes(autorange="reversed", title="Median depth to water (ft, deeper is down)")
    f1.update_layout(title="Depth to water over time", height=380, margin=dict(l=10, r=10, t=50, b=10))
    left.plotly_chart(f1, width="stretch")
    left.caption("Levels jump when a different set of wells is measured, so year-to-year steps here can be misleading; the right chart "
                 "compares the same wells across years.")

    ch = hh.dropna(subset=["CHANGE_FT"])
    f2 = go.Figure(go.Bar(x=ch.YEAR, y=ch.CHANGE_FT, marker_color=[RUST if v > 0 else TEAL for v in ch.CHANGE_FT],
                          customdata=ch.N_PAIRED_PREV, hovertemplate="%{x}: %{y:+.1f} ft<br>%{customdata:.0f} wells<extra></extra>", name="Observed"))
    if r.HAS_FORECAST:
        f2.add_trace(go.Scatter(x=[FY], y=[r.PRED_CHANGE_FT], mode="markers", marker=dict(color=INK, size=11, symbol="diamond"),
                                error_y=dict(type="data", symmetric=False, array=[r.UPPER - r.PRED_CHANGE_FT], arrayminus=[r.PRED_CHANGE_FT - r.LOWER], color=INK),
                                name=f"Forecast {FY}", hovertemplate=f"Forecast {FY}: {r.PRED_CHANGE_FT:+.1f} ft<extra></extra>"))
    f2.add_hline(y=0, line_color=GRAY)
    f2.update_yaxes(title="Change vs. previous year, same wells (ft)")
    f2.update_layout(title="Yearly change (red = deeper) and next-year forecast", height=380, margin=dict(l=10, r=10, t=50, b=10), showlegend=False)
    right.plotly_chart(f2, width="stretch")

    c = st.columns(3)
    c[0].metric("Average yearly change, last 10 yrs", f"{r.RECENT_10YR_CHANGE:+.2f} ft/yr" if pd.notna(r.RECENT_10YR_CHANGE) else "n/a")
    c[1].metric("Backtest skill vs. no change", f"{r.BACKTEST_SKILL:+.0%}" if pd.notna(r.BACKTEST_SKILL) else "n/a",
                help="Based on well-measured held-out forecast origins; blank if fewer than 8 such years.")
    c[2].metric("Active Management Area", "Yes" if r.IS_AMA else "No")


def page_model():
    st.title("How good is the model?")
    st.markdown(
        f"Held-out forecast origins: {EV['test_years'][0]}–{EV['test_years'][1]} (target years {EV['test_years'][0]+1}–{EV['test_years'][1]+1}). We compare against **no change**. "
        "Positive skill means lower error than this baseline."
    )
    all_, ok = EV["headline_all_rows"], EV["headline_well_measured"]
    boot = EV["bootstrap"]
    key = [k for k in boot if k.startswith("target on")][0]
    ci = boot[key]["MAE 95% CI"]

    k = st.columns(4)
    k[0].metric("Error cut (≥5-well basin-years)", f"{ok['MAE skill']:.0%}", help="Mean absolute error vs. 'no change'.")
    k[1].metric("95% interval (resampling basins)", f"{ci[0]:.0%} to {ci[1]:.0%}")
    k[2].metric("Error cut (all basin-years)", f"{all_['MAE skill']:.0%}", help="Includes basin-years with very few wells.")
    k[3].metric("nominal 80% ranges that held", f"{EV['interval_coverage_all']:.0%}")

    st.subheader("It works where there is data")
    bw = D["by_wells"].rename(columns={"WELL_GROUP": "Wells"})
    fig = go.Figure()
    fig.add_bar(x=bw.Wells, y=bw["MAE no-change"], name="No change", marker_color=GRAY)
    fig.add_bar(x=bw.Wells, y=bw["MAE model"], name="Model", marker_color=TEAL)
    fig.update_layout(barmode="group", height=340, yaxis_title="Typical error, MAE (ft/yr), lower is better", margin=dict(l=10, r=10, t=10, b=10),
                      xaxis_title="Wells behind the basin-year")
    a, b = st.columns([1.3, 1])
    a.plotly_chart(fig, width="stretch")
    skills = bw.set_index("Wells")["MAE skill"]
    lo_, mid_, hi_ = (skills.get(k, np.nan) for k in ("<5 wells", "5–14 wells", "15+ wells"))
    b.markdown(
        "**Reading this chart**\n\n"
        f"- With 15 or more wells the model's typical error is **{hi_:.0%}** lower than 'no change' ({mid_:.0%} with 5-14 wells).\n"
        f"- With fewer than 5 wells the change is mostly noise: the model has {lo_:+.0%} MAE skill versus 'no change'. "
        "The map lets you hide these basins.\n"
        "- Range widths reflect historical residuals, not just the number of wells."
    )

    st.subheader("Model comparison (well-measured test years)")
    cm = D["compare"]
    cm = cm[cm.subset.str.startswith("target on")].set_index("model")[["MAE", "RMSE", "MAE skill", "RMSE skill"]].sort_values("MAE")
    st.dataframe(cm.style.format({"MAE": "{:.3f}", "RMSE": "{:.3f}", "MAE skill": "{:+.0%}", "RMSE skill": "{:+.0%}"}), width="stretch")

    st.subheader("Basin by basin")
    be = D["basin_eval"].copy()
    be["NAME"] = be.BASIN.map(title)
    be = be.sort_values("skill")
    fig2 = go.Figure(go.Bar(x=be.skill * 100, y=be.NAME, orientation="h", marker_color=[TEAL if v > 0 else RUST for v in be.skill],
                            hovertemplate="%{y}: %{x:+.0f}%<extra></extra>"))
    fig2.update_layout(height=max(420, 22 * len(be)), xaxis_title="Error reduction vs. 'no change' (%)", margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig2, width="stretch")
    st.caption("Only basins with at least 8 well-measured test years are shown. Blue = model beat 'no change'; orange = it did not.")

    st.subheader("Honest limits")
    st.markdown(
        f"- The forecast is the **median of changes among paired monitored wells** in a basin, not total aquifer storage. Monitored wells are not a random sample.\n"
        f"- The GRACE satellite comparison has basin-level (rank correlation {EV['grace_spearman_rho']:.2f}), "
        "and the satellite layer is context only.\n"
        "- No rainfall, pumping or land-use data are in the model yet."
    )


def page_data():
    st.title("Data and method")
    st.markdown(f"""
**Sources.** ADWR Groundwater Site Inventory (GWSI): {int(D['qc'].iloc[0]['count']):,} depth-to-water readings from about 37,600 wells since 1901,
joined to ASU groundwater-basin and Active Management Area boundaries from the Arizona Water Observatory.

**What is predicted.** For each basin and year, the median change in depth to water from that year to the next, measured on the wells that were
measured in *both* years. Pairing reduces jumps due to changing well composition, but does not remove sampling bias.

**Model.** {INFO['selected']} trained on basin-years before {INFO['test_start_year']}, selected with expanding-window time-series cross-validation,
and refit on all years for the {FY} forecast. The nominal 80% ranges are empirical residual-based estimates from out-of-time errors grouped by well count; future coverage is not guaranteed.

**Baselines.** "No change" (next year's change = 0), "repeat last change", and each basin's historical average change.
""")
    st.subheader("Data quality summary")
    qc = D["qc"].rename(columns={"check": "Check", "count": "Readings", "share_pct": "Share (%)"})
    st.dataframe(qc.style.format({"Readings": "{:,}", "Share (%)": "{:.2f}"}), width="stretch", hide_index=True)
    st.caption("Negative depths (water above the surface) can be valid in flowing wells and are kept but flagged. Readings with remark codes P, R, S and J are excluded as a provisional non-static measurement screen; official definitions require verification.")
    st.subheader("Download")
    st.download_button("Basin summary (CSV)", S.drop(columns=["NAME"]).to_csv(index=False), "basin_summary.csv", "text/csv")


{"Map and forecast": page_map, "Basin detail": page_detail, "How good is the model?": page_model, "Data and method": page_data}[page]()
