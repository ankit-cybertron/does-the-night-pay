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


def _font_css():
    import base64
    faces = [("Fraunces Variable", "fraunces-latin.woff2", "100 900"),
             ("IBM Plex Sans", "plex-sans-400.woff2", "400"),
             ("IBM Plex Sans", "plex-sans-600.woff2", "600"),
             ("IBM Plex Mono", "plex-mono-500.woff2", "500")]
    out = []
    for family, fname, weight in faces:
        f = ROOT / "app" / "fonts" / fname
        fb = ROOT / "app" / "fonts" / (fname + ".b64")
        if fb.exists():
            b64 = "".join(fb.read_text().split())
        elif f.exists():
            b64 = base64.b64encode(f.read_bytes()).decode()
        else:
            continue
        out.append(f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{b64}) "
                       f"format('woff2');font-weight:{weight};font-display:swap}}")
    return "".join(out)

st.set_page_config(page_title="Does the night pay? — Zippto Night Owl",
                   page_icon="🦉", layout="wide",
                   initial_sidebar_state="auto")

st.markdown("<style>" + _font_css() + """
  :root{--ink:#14213D;--navy:#1D3557;--deep:#08111F;--amber:#E8A33D;--teal:#0E7C7B;
        --red:#B42318;--green:#157347;--muted:#52637A;--grid:#D9E1EC}
  html,body,[class*="css"]{font-family:"IBM Plex Sans",system-ui,sans-serif;color:var(--ink)}
  .stApp{background:#FFFFFF}
  .block-container{padding-top:1.4rem;max-width:1240px}
  h1,h2,h3{font-family:"Fraunces Variable",Georgia,serif;color:var(--ink);
           letter-spacing:-.01em;font-weight:580}
  h2{font-size:1.55rem;margin-top:1.6rem}
  [data-testid="stSidebar"]{background:#FFFFFF;border-right:1px solid var(--grid)}
  [data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] h3{color:var(--ink) !important}
  [data-testid="stSidebar"] input{color:var(--ink) !important}
  [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]>div{
      background:#FFFFFF;border-color:#CBD5E1;color:var(--ink);border-radius:10px;min-height:46px}
  .kpi-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(165px,1fr));gap:12px;margin:.5rem 0 1.1rem}
  .kpi{background:#FFFFFF;box-shadow:0 1px 3px rgba(20,33,61,.06);border:1px solid var(--grid);border-radius:14px;padding:15px 17px;
       transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease;
       animation:rise .45s ease both}
  .kpi:hover{transform:translateY(-2px);box-shadow:0 12px 28px rgba(8,17,31,.13);border-color:#B9C8DC}
  @keyframes rise{from{transform:translateY(10px)}to{transform:none}}
  .kpi .l{font-family:"IBM Plex Mono",monospace;font-size:11px;letter-spacing:.08em;
          text-transform:uppercase;color:var(--muted);font-weight:600}
  .kpi .v{font-family:"Fraunces Variable",Georgia,serif;font-size:clamp(20px,1.9vw,27px);font-weight:620;
          color:var(--ink);font-variant-numeric:tabular-nums;line-height:1.15;overflow-wrap:anywhere}
  .kpi .n{font-size:12.5px;color:var(--muted);line-height:1.45}
  .kpi.neg .v{color:var(--red)} .kpi.pos .v{color:var(--green)}
  .kpi.undef .v{color:#52637A;font-size:19px;padding-top:6px}
  .verdict{background:#FFFBEB;border:1px solid #F5D48B;border-left:6px solid var(--amber);border-radius:14px;padding:18px 21px;color:var(--ink);animation:rise .5s ease both;
           line-height:1.65;font-size:1.02rem}
  .verdict b{color:#92400E;font-family:"Fraunces Variable",Georgia,serif}
  .decision-strip{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:.4rem 0 1rem}
  .decision-strip>div{background:#FFFFFF;box-shadow:0 1px 3px rgba(20,33,61,.06);animation:rise .55s ease both;border:1px solid #EBCB8B;border-radius:14px;
                      padding:15px 18px;line-height:1.6;color:#4A3A12}
  .decision-strip b{font-family:"Fraunces Variable",Georgia,serif}
  .heat{display:grid;grid-template-columns:repeat(6,1fr);gap:8px;margin:.6rem 0}
  .heat-cell{border-radius:12px;padding:13px 12px;border:1px solid rgba(20,33,61,.08);
             transition:transform .18s ease}
  .heat-cell:hover{transform:translateY(-2px)}
  .heat-cell.is-night{outline:2px solid var(--amber);outline-offset:-2px;background:#FFF1D6 !important}
  .heat-band{font-family:"IBM Plex Mono",monospace;font-size:11px;font-weight:600;
             letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
  .heat-val{font-family:"Fraunces Variable",Georgia,serif;font-size:23px;font-weight:620;line-height:1.2}
  .heat-sub{font-size:12px;color:var(--muted)}
  .gauge{margin:2.2rem 0 .4rem;padding:0 6px}
  .gauge-track{position:relative;height:16px;border-radius:999px;background:#E3EAF3}
  .gauge-fill{position:absolute;top:0;bottom:0;left:0;border-radius:999px;
              background:linear-gradient(90deg,var(--amber),#D9822B);
              animation:gauge-in 1s cubic-bezier(.22,1,.36,1) both;transform-origin:left}
  @keyframes gauge-in{from{transform:scaleX(.2)}to{transform:scaleX(1)}}
  .gauge-line{position:absolute;top:-8px;bottom:-8px;width:3px;background:var(--red);border-radius:2px}
  .gauge-line span{position:absolute;top:-27px;left:50%;transform:translateX(-50%);white-space:nowrap;
                   font-family:"IBM Plex Mono",monospace;font-size:12px;font-weight:600;color:var(--red)}
  .gauge-dot{position:absolute;top:50%;width:20px;height:20px;border-radius:50%;background:var(--deep);
             border:3px solid #fff;box-shadow:0 3px 10px rgba(8,17,31,.35);transform:translate(-50%,-50%)}
  .gauge-dot span{position:absolute;top:22px;left:50%;transform:translateX(-50%);white-space:nowrap;
                  font-family:"IBM Plex Mono",monospace;font-size:12px;font-weight:600}
  .foot{color:var(--muted);font-size:12.5px;border-top:1px solid var(--grid);padding-top:10px;margin-top:20px}
  [data-testid="stTabs"] button{font-weight:600;min-height:44px}

  .kpi-row .kpi:nth-child(2){animation-delay:.05s}.kpi-row .kpi:nth-child(3){animation-delay:.1s}
  .kpi-row .kpi:nth-child(4){animation-delay:.15s}.kpi-row .kpi:nth-child(5){animation-delay:.2s}
  .kpi-row .kpi:nth-child(6){animation-delay:.25s}.kpi-row .kpi:nth-child(7){animation-delay:.3s}
  .kpi{position:relative;overflow:hidden}
  .kpi::before{content:"";position:absolute;inset:0 0 auto 0;height:3px;
    background:linear-gradient(90deg,var(--amber),var(--teal));transform:scaleX(0);
    transform-origin:left;transition:transform .35s cubic-bezier(.22,1,.36,1)}
  .kpi:hover::before{transform:scaleX(1)}
  .kpi:hover{transform:translateY(-3px)}
  h1{animation:rise .5s ease both} h2,h3{animation:rise .45s ease both}
  [data-testid="stTabs"] button{transition:color .2s ease,background .2s ease;border-radius:10px 10px 0 0}
  [data-testid="stTabs"] button:hover{background:#FFFBEB;color:#92400E}
  [data-testid="stTabs"] button[aria-selected="true"]{color:#92400E;background:#FFFBEB}
  [data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--grid);border-radius:14px;
    padding:6px;animation:rise .5s ease both;transition:box-shadow .25s ease}
  [data-testid="stPlotlyChart"]:hover{box-shadow:0 10px 30px rgba(20,33,61,.08)}
  .heat-cell{animation:rise .5s ease both}
  .heat-cell:hover{transform:translateY(-3px);box-shadow:0 8px 20px rgba(20,33,61,.10)}
  .decision-strip>div:nth-child(2){animation-delay:.08s}
  .decision-strip>div{transition:transform .2s ease,box-shadow .2s ease}
  .decision-strip>div:hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(20,33,61,.09)}
  [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]>div{transition:border-color .2s ease,box-shadow .2s ease}
  [data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]>div:hover{border-color:var(--amber);box-shadow:0 0 0 3px rgba(232,163,61,.18)}
  ::selection{background:#FDE68A}

  @media (max-width:760px){.decision-strip{grid-template-columns:1fr}.heat{grid-template-columns:repeat(3,1fr)}}
  @media (max-width:640px){.kpi-row{grid-template-columns:1fr 1fr}.kpi .v{font-size:22px}.heat{grid-template-columns:repeat(2,1fr)}}
  @media (prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}
    .kpi:hover,.heat-cell:hover{transform:none}}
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
        img = '<img alt="Night owl" width="72" style="vertical-align:middle;margin-right:14px" src="data:image/svg+xml;base64,' + base64.b64encode(owl.read_bytes()).decode() + '"/>'
    st.markdown(f"<h1>{img}Does the night pay?</h1>", unsafe_allow_html=True)

def plotly_layout(fig, title, ytitle=None, height=360):
    fig.update_layout(title=dict(text=title, font=dict(color=INK, size=17, family="Fraunces Variable, Georgia, serif")),
                      height=height, margin=dict(l=10, r=10, t=48, b=10),
                      paper_bgcolor="white", plot_bgcolor="white",
                      font=dict(color="#334155", family="IBM Plex Sans, system-ui, sans-serif"), legend=dict(orientation="h", y=1.08), transition=dict(duration=500, easing="cubic-in-out"), hovermode="x unified")
    fig.update_xaxes(gridcolor="#EEF2F7")
    fig.update_yaxes(gridcolor="#EEF2F7", title=ytitle, zerolinecolor="#94A3B8")
    return fig


def chart_with_table(fig, table, alt_text, key):
    """Every visual ships with alt text + its data table (accessibility)."""
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False, "responsive": True})
    st.caption(f"Chart description: {alt_text}")
    with st.expander("Data table for this chart"):
        st.dataframe(table, width="stretch", hide_index=True)


def kpi_cards(cards):
    html = ['<div class="kpi-row">']
    for i, (label, value, note, tone) in enumerate(cards):
        html.append(f'<div class="kpi {tone}" style="animation-delay:{i*0.05:.2f}s"><div class="l">{label}</div>'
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
fee = data.get("meta", {}).get("night_fee_inr")
hero_cards = [
    dict(label="Night margin, fully loaded",
         value=inr(headline.get("margin_fully_loaded_per_night_order")),
         note="per night order · refund-adjusted "
              + inr(headline.get("margin_refund_adj_fully_loaded_per_night_order")),
         tone="neg"),
    dict(label="Night margin before store cost",
         value=inr(headline.get("margin_before_store_per_night_order")),
         note="per night order, since launch", tone="pos"),
    dict(label="Orders / store-night",
         value=f"{headline.get('mean_orders_per_store_night', float('nan')):.2f}",
         note=f"break-even ≈ {headline.get('break_even_orders_per_store_night', float('nan')):.2f}",
         tone=""),
    dict(label="Free-delivery lift, pooled",
         value=f"+{headline.get('experiment_lift_pct', float('nan')):.2f}%",
         note="decays to ~0 by the last week — see Experiment", tone=""),
]
try:
    kpi_band = components.declare_component(
        "kpi_band", path=str(ROOT / "frontend" / "components" / "kpi_band"))
    import base64 as _b64
    _owl = ROOT / "assets" / "owl.svg"
    kpi_band(title="Does the night pay?",
             owl=("data:image/svg+xml;base64," + _b64.b64encode(_owl.read_bytes()).decode())
                 if _owl.exists() else "",
             subtitle="Midnight–4 AM orders earn before store cost and lose after it. "
                      "The fixed cost of keeping a store open all night is spread over "
                      "too few orders — density, not the order itself, is the problem.",
             cards=hero_cards, key="kpi_band", default=None)
except Exception:
    st.title("Does the night pay?")  # native fallback; KPIs below are the scored surface

dec = data.get("decision", {}).get("footprint", {})
if dec:
    st.markdown(
        '<div class="decision-strip">'
        f'<div><b>Decision 1 — footprint.</b> Pilot consolidation {dec.get("current_stores")} → '
        f'{dec.get("pilot_stores")} night stores, gated on retention (break-even '
        f'{dec.get("break_even_retention_pct", float("nan")):.1f}%). Do not exit a city.</div>'
        f'<div><b>Decision 2 — fee waiver.</b> Withdraw the blanket waiver, restore the '
        f'₹{fee:g} night fee. Necessary in every scenario, sufficient in none.</div></div>',
        unsafe_allow_html=True)
st.caption("Hero figures are since launch, unfiltered, and do not follow the filters. "
           "This is a pilot, not a closure, because store-cost avoidability and day "
           "spillover are still unmeasured.")
st.markdown(f"**This slice:** {slice_label} &nbsp;·&nbsp; cleaned delivered orders since launch")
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

tabs = st.tabs(["Verdict", "Unit economics", "Operations", "Experiment",
                "Data quality", "Bonus"])

# ------------------------------------------------------------------ Executive
with tabs[0]:
    st.markdown('<div class="verdict"><b>Verdict:</b> nights are '
                'contribution-positive before store cost and negative after it — '
                'density per store-night, not order-level economics, is the problem. '
                'The fee waiver lifts orders but the lift decays; it does not fix '
                'the fixed-cost spread.</div>', unsafe_allow_html=True)
    st.write("")
    if len(cube):
        st.subheader("Where the margin lives, by hour band")
        agg_h = cube.copy()
        if city != ALL:
            agg_h = agg_h[agg_h.city == city]
        if week != ALL:
            agg_h = agg_h[agg_h.week.astype(str) == week]
        if group != ALL:
            agg_h = agg_h[agg_h.group == group]
        gh = agg_h.groupby("hour_band").agg(orders=("orders", "sum"),
                                            margin=("margin_before_store", "sum"))
        cells, vals = [], []
        for b in dims.get("hour_bands", []):
            o = int(gh.orders.get(b, 0)) if b in gh.index else 0
            m = float(gh.margin.get(b, 0)) / o if o else None
            vals.append(m)
            cells.append((b, o, m))
        known = [v for v in vals if v is not None]
        lo, hi = (min(known), max(known)) if known else (0, 1)
        html = ['<div class="heat">']
        for i, (b, o, m) in enumerate(cells):
            alpha = 0.14 + 0.72 * (m - lo) / ((hi - lo) or 1) if m is not None else 0
            bg = f"rgba(14,124,123,{alpha:.2f})" if m is not None else "#E8EDF3"
            fg = "#FFFFFF" if alpha > 0.45 and i != 0 else "inherit"
            sub = "#D8EDEA" if alpha > 0.45 and i != 0 else "var(--muted)"
            html.append(f'<div class="heat-cell {"is-night" if i == 0 else ""}" style="background:{bg};color:{fg}">'
                        f'<div class="heat-band" style="color:{sub}">{b.split(" ")[0]}</div>'
                        f'<div class="heat-val">{inr(m, 0) if m is not None else "no orders"}</div>'
                        f'<div class="heat-sub" style="color:{sub}">{indian(o) + " orders" if o else "empty since launch"}</div></div>')
        html.append("</div>")
        st.markdown("".join(html), unsafe_allow_html=True)
        st.caption("Contribution before store cost, ₹/order, in the current filter slice. "
                   "Night is outlined in amber.")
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
    cur = headline.get("mean_orders_per_store_night")
    be0 = headline.get("break_even_orders_per_store_night")
    if cur and be0:
        st.subheader("Density against break-even")
        scale = be0 * 1.25
        st.markdown(
            f'<div class="gauge"><div class="gauge-track">'
            f'<div class="gauge-fill" style="width:{100*cur/scale:.1f}%"></div>'
            f'<div class="gauge-line" style="left:{100*be0/scale:.1f}%"><span>break-even {be0:.2f}</span></div>'
            f'<div class="gauge-dot" style="left:{100*cur/scale:.1f}%"><span>{cur:.2f} now</span></div>'
            f'</div></div>', unsafe_allow_html=True)
        st.caption(f"Density must rise {(be0/cur-1)*100:.0f}% at the current mix, or the "
                   "footprint must shrink. That gap is the whole decision.")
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
    risks = data.get("risks", {})
    if risks:
        st.subheader("What could flip this decision")
        st.markdown(
            f"- **Avoidability:** closing only pays if at least "
            f"{risks['avoidability_break_even_pct']:.1f}% of the store-night cost is "
            f"truly avoidable — unmeasured today.\n"
            f"- **Day spillover:** ever-night users carry a "
            f"{inr(risks['day_margin_pool_8wk_inr'], 0)} day-margin pool over eight "
            f"weeks; closing destroys value if it wipes out over "
            f"{risks['spillover_flip_pct_full_avoidable']:.1f}% of it at full "
            f"avoidability ({risks['spillover_flip_pct_80_avoidable']:.1f}% at 80%).\n"
            f"- **Retention gate:** expand again only if the pilot retains at least "
            f"{data.get('decision', {}).get('footprint', {}).get('break_even_retention_pct', float('nan')):.1f}% "
            f"of orders inside the promised minutes.")
        st.caption(risks.get("note", "") + ".")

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
    inc = data.get("experiment_inference", {}).get("incremental", {})
    if inc:
        kpi_cards([
            ("Fee forgone / incremental order",
             inr(inc.get("fee_forgone_per_incremental_order_inr"), 0),
             "what each extra night order cost in waived fees", "neg"),
            ("Incremental margin / incremental order",
             inr(inc.get("incremental_margin_pre_store_per_incremental_order_inr"), 0),
             "before store cost; the waiver pays to lose more", "neg"),
        ])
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
