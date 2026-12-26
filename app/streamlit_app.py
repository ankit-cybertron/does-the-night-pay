"""does-the-night-pay — scored M5 Streamlit dashboard.

Are midnight-to-4 AM grocery orders making or losing money?

Data contract (aggregates only, no PII — see frontend/README.md):
  1. outputs/dashboard_data.json   (pipeline output, preferred)
  2. outputs/tables/kpi_cube.csv   (optional cube override, same columns)
  3. frontend/sample_dashboard_data.json (SAMPLE preliminary numbers,
     banner-labelled; only until the pipeline lands)

Filtered-margin semantics (frozen, spec §2.5/§6) — two KPIs, never one
that silently changes meaning:
  * Contribution BEFORE store cost: shown for every filter slice.
  * FULLY-LOADED margin: shown only for whole store-night unions, i.e.
    hour band = Night AND experiment group = All (city and week may be
    All or a single value — a city slice uses that city's store grid, a
    week slice is whole nights). Any other slice shows "not defined for
    this slice" with the reason; store cost is never pro-rata allocated
    as a headline.

Filters are single-select-or-all (city / hour band / week / group) — the
frozen 945-state algebra that keeps repeat-rate and store-cost semantics
exact. The group filter never applies to the Experiment tab (assigned-user
denominators). Drill-down stops at store-night aggregates (no order or
customer rows are ever loaded).

React: frontend/components/kpi_band is a static prebuilt Streamlit custom
component (declare_component, committed HTML/JS, no build step, no CDN).
It is progressive enhancement for the hero/KPI band only: every number it
shows is passed in from Python and also rendered natively below, and all
filters/KPIs work if the component fails to load.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:  # shared formatting/palette with report charts; app must not die without it
    from zippto.charts import indian, inr
except Exception:  # pragma: no cover
    def indian(n, decimals=0):
        return f"{n:,.{decimals}f}" if n is not None else "—"

    def inr(n, decimals=2):
        return ("-₹" if n < 0 else "₹") + indian(abs(n), decimals) if n is not None else "—"

INK, NIGHT, AMBER, TEAL, RED, GREEN, MUTED = (
    "#14213D", "#1D3557", "#E8A33D", "#0E7C7B", "#C0392B", "#1E8449", "#64748B")
ALL = "All"

st.set_page_config(page_title="Does the night pay? — Zippto Night Owl",
                   page_icon="🦉", layout="wide",
                   initial_sidebar_state="auto")

st.markdown("""
<style>
  .block-container{padding-top:1.2rem;max-width:1240px}
  h1,h2,h3{color:#14213D;letter-spacing:-.01em}
  [data-testid="stSidebar"]{background:#0B1526}
  [data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] h3{color:#E2E8F0 !important}
  [data-testid="stSidebar"] input{color:#14213D !important}
  [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]>div{
      background:#16263F;border-color:#2B4566;color:#F8FAFC}
  .kpi-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:10px;margin:.4rem 0 1rem}
  .kpi{background:#fff;border:1px solid #E2E8F0;border-top:3px solid #1D3557;border-radius:12px;
       padding:12px 14px;box-shadow:0 1px 3px rgba(20,33,61,.06)}
  .kpi .l{font-size:11px;letter-spacing:.07em;text-transform:uppercase;color:#64748B;font-weight:700}
  .kpi .v{font-size:25px;font-weight:800;color:#14213D;font-variant-numeric:tabular-nums;line-height:1.25}
  .kpi .n{font-size:12px;color:#64748B}
  .kpi.neg{border-top-color:#C0392B}.kpi.neg .v{color:#C0392B}
  .kpi.pos{border-top-color:#1E8449}.kpi.pos .v{color:#1E8449}
  .kpi.undef{border-top-color:#CBD5E1}.kpi.undef .v{color:#94A3B8;font-size:17px;padding-top:5px}
  .verdict{background:#FFF7E8;border:1px solid #F2D8A7;border-left:5px solid #E8A33D;
           border-radius:10px;padding:12px 16px;color:#14213D}
  .foot{color:#64748B;font-size:12px;border-top:1px solid #E2E8F0;padding-top:8px;margin-top:18px}
  @media (max-width:640px){.kpi-row{grid-template-columns:1fr 1fr}.kpi .v{font-size:20px}}
</style>""", unsafe_allow_html=True)


# ---------------------------------------------------------------- data layer
@st.cache_data(show_spinner=False)
def load_data():
    """Return (data dict, source label). Pipeline JSON wins; sample is last."""
    for path, label in [(ROOT / "outputs" / "dashboard_data.json", "pipeline"),
                        (ROOT / "frontend" / "sample_dashboard_data.json", "sample")]:
        if path.exists():
            try:
                data = json.loads(path.read_text())
                cube_csv = ROOT / "outputs" / "tables" / "kpi_cube.csv"
                if label == "pipeline" and cube_csv.exists():
                    data["cube"] = pd.read_csv(cube_csv).to_dict("records")
                return data, label
            except Exception as exc:  # graceful, never a stack trace for the CFO
                st.error(f"Could not read {path.name}: {exc}")
    return None, "missing"


def df(rows):
    return pd.DataFrame(rows or [])


def fmt_pct(x, decimals=1):
    return "—" if x is None or pd.isna(x) else f"{x:.{decimals}f}%"



def owl_title():
    import base64
    from pathlib import Path
    owl = Path(__file__).resolve().parent.parent / "assets" / "owl.svg"
    img = ""
    if owl.exists():
        img = '<img alt="Night owl" width="52" style="vertical-align:middle;margin-right:10px" src="data:image/svg+xml;base64,' + base64.b64encode(owl.read_bytes()).decode() + '"/>'
    st.markdown(f"<h1>{img}Does the night pay?</h1>", unsafe_allow_html=True)

def plotly_layout(fig, title, ytitle=None, height=360):
    fig.update_layout(title=dict(text=title, font=dict(color=INK, size=15)),
                      height=height, margin=dict(l=10, r=10, t=48, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(color="#334155"), legend=dict(orientation="h", y=1.08))
    fig.update_xaxes(gridcolor="#EEF2F7")
    fig.update_yaxes(gridcolor="#EEF2F7", title=ytitle, zerolinecolor="#94A3B8")
    return fig


def chart_with_table(fig, table, alt_text, key):
    """Every visual ships with alt text + its data table (accessibility)."""
    st.plotly_chart(fig, width="stretch", key=key)
    st.caption(f"Chart description: {alt_text}")
    with st.expander("Data table for this chart"):
        st.dataframe(table, width="stretch", hide_index=True)


def kpi_cards(cards):
    html = ['<div class="kpi-row">']
    for label, value, note, tone in cards:
        html.append(f'<div class="kpi {tone}"><div class="l">{label}</div>'
                    f'<div class="v">{value}</div><div class="n">{note}</div></div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


# ------------------------------------------------------------------- filters
data, source = load_data()
if data is None:
    owl_title()
    st.warning("No dashboard aggregates found yet. Run the pipeline to produce "
               "`outputs/dashboard_data.json` (contract in `frontend/README.md`), "
               "then reload. No numbers are shown rather than invented ones.")
    st.stop()

meta = data.get("meta", {})
dims = data.get("dimensions", {})
cube = df(data.get("cube"))
repeat_cube = df(data.get("repeat_cube"))
store_nights = df(data.get("store_nights"))
headline = data.get("headline", {})

qp = st.query_params
def _pick(param, options, default=ALL):
    v = qp.get(param, default)
    return v if v in options else default

cities = [ALL] + list(dims.get("cities", sorted(cube.city.unique()) if len(cube) else []))
bands = [ALL] + list(dims.get("hour_bands", []))
weeks = [ALL] + [str(w) for w in dims.get("weeks", [])]
groups = [ALL] + list(dims.get("groups", []))

with st.sidebar:
    st.markdown("### 🦉 Night Owl")
    st.caption("Midnight–4 AM unit economics, since launch 28 Sep 2026. "
               "Single-select filters keep every KPI exact.")
    city = st.selectbox("City", cities, index=cities.index(_pick("city", cities)))
    band = st.selectbox("Hour band (IST)", bands, index=bands.index(_pick("band", bands)))
    week = st.selectbox("Week since launch", weeks, index=weeks.index(_pick("week", weeks)),
                        format_func=lambda w: "All weeks (1–8)" if w == ALL else f"Week {w}")
    group = st.selectbox("Experiment group", groups,
                         index=groups.index(_pick("group", groups)),
                         format_func=lambda g: {"All": "All users",
                                                "free_delivery": "Free delivery",
                                                "control": "Control (pays ₹25)"}.get(g, g))
    st.caption("Group filter does not apply to the Experiment tab "
               "(assigned-user denominators). Early [04,06) has no delivered "
               "orders since launch — an empty slice is a finding, not a bug.")
st.query_params.update(city=city, band=band, week=week, group=group)

if source == "sample" or meta.get("is_sample"):
    st.warning("**SAMPLE DATA** — preliminary spec numbers for layout/integration only. "
               "The pipeline's `outputs/dashboard_data.json` replaces this automatically; "
               "do not quote these figures.", icon="⚠️")


def filtered(frame, use_group=True):
    out = frame
    if len(out) == 0:
        return out
    if city != ALL:
        out = out[out.city == city]
    if band != ALL:
        out = out[out.hour_band == band]
    if week != ALL:
        out = out[out.week.astype(str) == week]
    if use_group and group != ALL:
        out = out[out.group == group]
    return out


slice_cube = filtered(cube)
orders = int(slice_cube.orders.sum()) if len(slice_cube) else 0
gmv = float(slice_cube.gmv.sum()) if len(slice_cube) else 0.0
net_gmv = float(slice_cube.net_gmv.sum()) if len(slice_cube) else 0.0
aov = gmv / orders if orders else None
margin_before = (float(slice_cube.margin_before_store.sum()) / orders) if orders else None
margin_refund_adj = (float(slice_cube.margin_refund_adj_before_store.sum()) / orders) if orders else None
on_time = (100 * float(slice_cube.on_time_orders.sum()) / orders) if orders else None

# Fully-loaded: whole store-night unions only (Night band + All groups).
fully_loaded, fully_note = None, ""
if band.startswith("Night") and group == ALL and len(store_nights):
    sn = store_nights
    if city != ALL:
        sn = sn[sn.city == city]
    if week != ALL:
        sn = sn[sn.week.astype(str) == week]
    if len(sn) and sn.orders.sum():
        fully_loaded = float(sn.margin_fully_loaded.sum()) / float(sn.orders.sum())
        fully_note = (f"after ₹2,300/store-night over {indian(len(sn))} store-nights "
                      f"({sn.orders.sum()/len(sn):.1f} orders/store-night)")
elif not band.startswith("Night"):
    fully_note = "defined only for the Night band (whole store-nights)"
else:
    fully_note = "store cost is shared across groups — not allocated by group"

# Repeat rate: exact precomputed combination table, never averaged ratios.
repeat_rate, repeat_note = None, "within-slice repeat (see Data quality)"
if len(repeat_cube):
    r = repeat_cube[(repeat_cube.city == city) & (repeat_cube.hour_band == band)
                    & (repeat_cube.week.astype(str) == week) & (repeat_cube.group == group)]
    if len(r) and int(r.iloc[0].customers) > 0:
        repeat_rate = 100 * int(r.iloc[0].repeat_customers) / int(r.iloc[0].customers)
        repeat_note = (f"{indian(int(r.iloc[0].repeat_customers))} of "
                       f"{indian(int(r.iloc[0].customers))} customers, 2+ orders in slice")
        if (city, band, week, group) == (ALL, bands[1] if len(bands) > 1 else ALL, ALL, ALL):
            repeat_note += " — this is Q8 exactly"

slice_label = " · ".join(x for x in [city if city != ALL else "All cities",
                                     band if band != ALL else "All hour bands",
                                     f"Week {week}" if week != ALL else "Weeks 1–8",
                                     group if group != ALL else "All groups"])

# ------------------------------------------------- React hero (enhancement)
hero_cards = [
    dict(label="Night margin before store cost",
         value=inr(headline.get("margin_before_store_per_night_order")),
         note="per night order, since launch", tone="pos"),
    dict(label="Night margin fully loaded",
         value=inr(headline.get("margin_fully_loaded_per_night_order")),
         note="after ₹2,300/store-night", tone="neg"),
    dict(label="Orders / store-night",
         value=f"{headline.get('mean_orders_per_store_night', float('nan')):.1f}",
         note=f"break-even ≈ {headline.get('break_even_orders_per_store_night', float('nan')):.1f}",
         tone=""),
    dict(label="Free-delivery lift (pooled)",
         value=f"+{headline.get('experiment_lift_pct', float('nan')):.1f}%",
         note="decays to ~0 by week 8 — see Experiment", tone=""),
]
try:
    kpi_band = components.declare_component(
        "kpi_band", path=str(ROOT / "frontend" / "components" / "kpi_band"))
    kpi_band(title="Does the night pay?",
             subtitle="Night orders earn before store cost and lose after it: the fixed "
                      "₹2,300 per store-night is spread over too few orders. "
                      "Every figure below is filterable and traceable to aggregates.",
             cards=hero_cards, key="kpi_band", default=None)
except Exception:
    st.title("Does the night pay?")  # native fallback; KPIs below are the scored surface

st.markdown(f"**Showing:** {slice_label} &nbsp;·&nbsp; cleaned delivered orders since launch")
if orders == 0:
    st.info("No delivered orders in this slice. KPIs are shown as unavailable rather "
            "than zero — e.g. Early [04,06) is empty since launch by design of the "
            "night window. Change a filter to continue.")
kpi_cards([
    ("Orders", indian(orders) if orders else "—", "delivered, in slice", ""),
    ("GMV", "₹" + indian(gmv) if orders else "—",
     f"net GMV ₹{indian(net_gmv)} (GMV − refunds)" if orders else "", ""),
    ("AOV", inr(aov, 0) if aov else "—", "gross GMV / order", ""),
    ("Margin / order — before store", inr(margin_before) if margin_before is not None else "—",
     f"refund-adjusted {inr(margin_refund_adj)}" if margin_refund_adj is not None else "",
     "pos" if (margin_before or 0) >= 0 else "neg"),
    ("Margin / order — fully loaded",
     inr(fully_loaded) if fully_loaded is not None else "Not defined here",
     fully_note, ("pos" if fully_loaded >= 0 else "neg") if fully_loaded is not None else "undef"),
    ("Repeat rate", fmt_pct(repeat_rate), repeat_note, ""),
    ("On-time", fmt_pct(on_time), "delivered ≤ promised minutes", ""),
])

tabs = st.tabs(["Executive", "Unit economics", "Operations", "Experiment",
                "Data quality", "Bonus"])

# ------------------------------------------------------------------ Executive
with tabs[0]:
    st.markdown('<div class="verdict"><b>Verdict in one line:</b> nights are '
                'contribution-positive before store cost and negative after it — '
                'density per store-night, not order-level economics, is the problem. '
                'The fee waiver lifts orders but the lift decays; it does not fix '
                'the fixed-cost spread.</div>', unsafe_allow_html=True)
    st.write("")
    if len(cube):
        by_band = (filtered(cube.assign(hour_band=cube.hour_band), use_group=True)
                   if band == ALL else cube)
        agg = cube.copy()
        if city != ALL:
            agg = agg[agg.city == city]
        if week != ALL:
            agg = agg[agg.week.astype(str) == week]
        if group != ALL:
            agg = agg[agg.group == group]
        g = agg.groupby("hour_band", as_index=False).agg(
            orders=("orders", "sum"), gmv=("gmv", "sum"),
            margin=("margin_before_store", "sum"))
        g["margin_per_order"] = g.margin / g.orders.replace(0, pd.NA)
        g["aov"] = g.gmv / g.orders.replace(0, pd.NA)
        order_idx = {b: i for i, b in enumerate(dims.get("hour_bands", []))}
        g = g.sort_values("hour_band", key=lambda s: s.map(order_idx))
        fig = go.Figure(go.Bar(x=g.hour_band, y=g.margin_per_order,
                               marker_color=[NIGHT if str(b).startswith("Night") else TEAL
                                             for b in g.hour_band],
                               text=[inr(v, 0) if pd.notna(v) else "no orders"
                                     for v in g.margin_per_order], textposition="outside"))
        chart_with_table(plotly_layout(fig, "Contribution before store cost, by hour band (₹/order)",
                                       "₹/order"),
                         g.round(2),
                         "Bar chart of before-store margin per order by IST hour band; "
                         "night highlighted. Early band has no delivered orders.",
                         "exec_band")
    st.subheader("Drill-down: city → store → store-night (aggregates only)")
    if len(store_nights):
        sn = store_nights if city == ALL else store_nights[store_nights.city == city]
        if week != ALL:
            sn = sn[sn.week.astype(str) == week]
        city_agg = sn.groupby("city", as_index=False).agg(
            store_nights=("store_id", "size"), orders=("orders", "sum"),
            margin_fully_loaded=("margin_fully_loaded", "sum"))
        city_agg["orders_per_store_night"] = city_agg.orders / city_agg.store_nights
        city_agg["margin_per_order"] = city_agg.margin_fully_loaded / city_agg.orders
        st.dataframe(city_agg.round(2), width="stretch", hide_index=True)
        pick_city = st.selectbox("Drill into city", sorted(sn.city.unique()), key="drill_city")
        store_agg = (sn[sn.city == pick_city].groupby("store_id", as_index=False)
                     .agg(nights=("date", "size"), orders=("orders", "sum"),
                          margin_fully_loaded=("margin_fully_loaded", "sum")))
        store_agg["orders_per_night"] = store_agg.orders / store_agg.nights
        store_agg["margin_per_order"] = store_agg.margin_fully_loaded / store_agg.orders
        st.dataframe(store_agg.round(2), width="stretch", hide_index=True)
        pick_store = st.selectbox("Drill into store", sorted(store_agg.store_id), key="drill_store")
        nights = sn[(sn.city == pick_city) & (sn.store_id == pick_store)].sort_values("date")
        st.dataframe(nights[["date", "week", "orders", "gmv", "margin_before_store",
                             "store_cost", "margin_fully_loaded"]].round(2),
                     width="stretch", hide_index=True)
        st.caption("Store-night is the deepest grain shown. Order/customer rows are "
                   "never loaded into the dashboard.")
    else:
        st.info("Store-night aggregates not in this data file yet.")

# ------------------------------------------------------------- Unit economics
with tabs[1]:
    ue = data.get("unit_economics", {})
    wf = ue.get("waterfall_night", [])
    if wf:
        fig = go.Figure(go.Waterfall(
            x=[r[0] for r in wf], y=[r[1] for r in wf],
            measure=["absolute" if r[2] in ("start", "total") else "relative" for r in wf],
            connector=dict(line=dict(color=MUTED)),
            increasing=dict(marker_color=TEAL), decreasing=dict(marker_color=RED),
            totals=dict(marker_color=NIGHT),
            text=[f"{r[1]:+,.2f}" if r[2] == "delta" else f"{r[1]:,.2f}" for r in wf],
            textposition="outside"))
        chart_with_table(plotly_layout(fig, "Night margin build-up (₹/order, since launch)",
                                       "₹/order"),
                         pd.DataFrame(wf, columns=["Component", "₹/order", "Kind"]),
                         "Waterfall from goods margin through fee, rider and packaging to "
                         "before-store margin, then store cost to fully-loaded margin.",
                         "ue_waterfall")
    cm = df(ue.get("city_margin"))
    if len(cm):
        cm = cm.sort_values("margin_fully_loaded_per_order")
        fig = go.Figure(go.Bar(x=cm.margin_fully_loaded_per_order, y=cm.city,
                               orientation="h",
                               marker_color=[GREEN if v >= 0 else RED
                                             for v in cm.margin_fully_loaded_per_order],
                               text=[inr(v) for v in cm.margin_fully_loaded_per_order],
                               textposition="outside"))
        chart_with_table(plotly_layout(fig, "Fully-loaded night margin by city (₹/night order)",
                                       None, height=300),
                         cm.round(2),
                         "Horizontal bars per city, per-city store allocation; worst city "
                         "is the most negative bar.", "ue_city")
    if len(store_nights):
        be = headline.get("break_even_orders_per_store_night")
        fig = go.Figure(go.Histogram(x=store_nights.orders, nbinsx=28, marker_color=NIGHT))
        if be:
            fig.add_vline(x=be, line_color=RED, line_dash="dash",
                          annotation_text=f"break-even ≈ {be:.1f}")
        fig.add_vline(x=float(store_nights.orders.mean()), line_color=AMBER,
                      annotation_text=f"mean {store_nights.orders.mean():.1f}")
        chart_with_table(plotly_layout(fig, "Orders per store-night vs break-even",
                                       "Store-nights"),
                         store_nights.orders.describe().rename("orders_per_store_night")
                         .to_frame().round(2),
                         "Histogram of delivered night orders per store-night with "
                         "break-even and mean lines; most mass sits left of break-even.",
                         "ue_density")
    scen = df(ue.get("scenarios"))
    if len(scen):
        st.subheader("Scenarios (regime-labelled; assumptions in report)")
        st.dataframe(scen, width="stretch", hide_index=True)
        st.caption("Fee and density are substitutes. Removing the waiver helps in "
                   "every branch and fixes nights in none, at current footprint.")

# ----------------------------------------------------------------- Operations
with tabs[2]:
    ops = data.get("operations", {})
    kpi_cards([
        ("On-time, night", fmt_pct(ops.get("on_time_le_night_pct"), 2),
         f"≤ promised ({ops.get('promised_night', 15)} min); strict < gives "
         f"{fmt_pct(ops.get('on_time_lt_night_pct'), 2)}", ""),
        ("On-time, day", fmt_pct(headline.get("day_on_time_pct"), 2),
         f"≤ promised ({ops.get('promised_day', 10)} min) — promise differs, compare with care", ""),
        ("Mean minutes, night", f"{ops.get('mean_minutes_night', float('nan')):.2f}", "delivered minutes", ""),
        ("Mean minutes, day", f"{ops.get('mean_minutes_day', float('nan')):.2f}", "delivered minutes", ""),
        ("Refund rate, night", fmt_pct(ops.get("refund_rate_night_pct"), 2),
         "attributed to original order", ""),
        ("Refund rate, day", fmt_pct(ops.get("refund_rate_day_pct"), 2),
         "attributed to original order", ""),
    ])
    if len(cube):
        agg = cube.copy()
        if city != ALL:
            agg = agg[agg.city == city]
        g = agg.groupby("hour_band", as_index=False).agg(
            orders=("orders", "sum"), on_time=("on_time_orders", "sum"),
            refunds=("refund_orders", "sum"))
        g["on_time_pct"] = 100 * g.on_time / g.orders.replace(0, pd.NA)
        g["refund_pct"] = 100 * g.refunds / g.orders.replace(0, pd.NA)
        fig = go.Figure(go.Bar(x=g.hour_band, y=g.on_time_pct, marker_color=TEAL,
                               text=[fmt_pct(v) for v in g.on_time_pct],
                               textposition="outside"))
        chart_with_table(plotly_layout(fig, "On-time % by hour band (≤ promised minutes)",
                                       "% on time"),
                         g.round(2),
                         "On-time percentage by hour band. Night promise is 15 minutes, "
                         "day 10 — the gap is partly promise, not only performance.",
                         "ops_ontime")

# ----------------------------------------------------------------- Experiment
with tabs[3]:
    st.caption("Group filter is ignored here by design: denominators are assigned "
               "users (ITT), not orders. The waiver was randomised; night "
               "availability was not — this tab estimates waiver effects only.")
    exp = df(data.get("experiment_weekly"))
    summ = data.get("experiment_summary", {})
    if summ:
        opu = summ.get("orders_per_assigned_user", {})
        kpi_cards([
            ("Assigned, free delivery", indian(summ.get("assigned", {}).get("free_delivery", 0)), "users", ""),
            ("Assigned, control", indian(summ.get("assigned", {}).get("control", 0)), "users", ""),
            ("Night orders / assigned user, free", f"{opu.get('free_delivery', float('nan')):.3f}", "since launch, ITT", ""),
            ("Night orders / assigned user, control", f"{opu.get('control', float('nan')):.3f}", "since launch, ITT", ""),
            ("Pooled lift", f"+{summ.get('lift_pct', float('nan')):.2f}%",
             "from unrounded means; decays — see below", ""),
        ])
        if summ.get("steady_state_note"):
            st.markdown(f'<div class="verdict">{summ["steady_state_note"]}</div>',
                        unsafe_allow_html=True)
            st.write("")
    if len(exp):
        free = exp[exp.group == "free_delivery"].sort_values("week")
        fig = go.Figure()
        if free.ci_low.notna().any():
            fig.add_trace(go.Scatter(x=list(free.week) + list(free.week[::-1]),
                                     y=list(free.ci_high) + list(free.ci_low[::-1]),
                                     fill="toself", fillcolor="rgba(232,163,61,.25)",
                                     line=dict(color="rgba(0,0,0,0)"), name="95% CI"))
        fig.add_trace(go.Scatter(x=free.week, y=free.lift_pct, mode="lines+markers",
                                 line=dict(color=NIGHT, width=3),
                                 marker=dict(color=AMBER, size=8, line=dict(color=NIGHT)),
                                 name="Weekly lift"))
        fig.add_hline(y=0, line_color=INK)
        chart_with_table(plotly_layout(fig, "Weekly lift decay: night orders per assigned user",
                                       "Lift vs control (%)"),
                         exp.round(3),
                         "Line chart of weekly free-delivery lift falling from week 1 "
                         "toward zero by week 8, with confidence band where available.",
                         "exp_lift")
        st.dataframe(exp.round(3), width="stretch", hide_index=True)
    else:
        st.info("Experiment aggregates not in this data file yet.")

# --------------------------------------------------------------- Data quality
with tabs[4]:
    dq = data.get("data_quality", {})
    wf = df(dq.get("waterfall"))
    if len(wf):
        st.subheader("Cleaning waterfall")
        wf2 = wf.copy()
        wf2["rows"] = wf2["rows"].map(lambda v: indian(int(v)))
        st.dataframe(wf2, width="stretch", hide_index=True)
    issues = df(dq.get("issues"))
    if len(issues):
        st.subheader("Issues found and fixes (M1 summary)")
        st.dataframe(issues, width="stretch", hide_index=True)
    st.markdown("""
**Definitions that move numbers** — Night = [00:00, 04:00) IST · Since launch =
on/after 28 Sep 2026 00:00 IST (day comparisons also since launch) · Net GMV =
GMV − refunds only · On-time = delivered ≤ promised minutes (strict < shown as
sensitivity) · Refunds attributed to the original order · Repeat (Q8) = 2+
**night** orders since launch at the default slice; filtered repeat is
within-slice and labelled as such · Fully-loaded margin only for whole
store-night unions (Night band, all groups); before-store margin everywhere.
""")

# ---------------------------------------------------------------------- Bonus
with tabs[5]:
    bonus = data.get("bonus", {})
    st.subheader("Day halo")
    st.write(bonus.get("halo", {}).get("note", "Not in this data file yet."))
    st.subheader("4-week night demand forecast")
    st.write(bonus.get("forecast", {}).get("note", "Not in this data file yet."))
    st.caption("Bonus modules sit behind the frozen core: if they are absent or "
               "fail their gates, M1–M7 are unaffected.")

st.markdown(
    f'<div class="foot">Data: {meta.get("label", source)} · version '
    f'{meta.get("data_version", "—")} · generated {meta.get("generated_at", "—")} · '
    f'source <code>{meta.get("source", source)}</code> · aggregates only, no '
    f'customer/order rows · definitions in Data quality tab. If this page was '
    f'asleep, it has now woken — figures are precomputed aggregates, not live queries.</div>',
    unsafe_allow_html=True)
