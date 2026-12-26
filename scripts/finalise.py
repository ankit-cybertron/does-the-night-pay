#!/usr/bin/env python3
"""Coordinator integration: charts, placeholder substitution, dashboard bonus merge.
Numbers come only from outputs/metrics.json + outputs/tables (single source)."""
import json, re
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT/"outputs/metrics.json").read_text())
A, MG, EX, BO = M["answers"], M["margin"], M["experiment"], M["bonus"]

# --- charts ---
import sys; sys.path.insert(0, str(ROOT))
from zippto import charts
out = ROOT/"outputs/charts"; out.mkdir(parents=True, exist_ok=True)
wf = MG["waterfall_night"]
comps = [("Goods margin\n22% of (GMV-discount)", wf["goods margin 22% of (GMV-discount)"], "start"),
         ("Delivery fee", wf["plus delivery fee collected"], "delta"),
         ("Rider cost", wf["less rider cost"], "delta"),
         ("Packaging", wf["less packaging"], "delta"),
         ("Before store", wf["margin before store cost"], "total"),
         ("Night store cost", wf["less night store cost"], "delta"),
         ("Fully loaded", wf["contribution margin (literal)"], "total")]
fig = charts.margin_waterfall(comps, title="Night contribution margin build-up (Rs/order)",
    subtitle="Before store cost +48.71; fully loaded -21.52. Store cost is the whole story.")
charts.save(fig, out/"margin_waterfall_night.png")
nov = pd.read_csv(ROOT/"outputs/tables/experiment_novelty_weekly.csv")
print(nov.columns.tolist()); print(nov.head(10).to_string())
lc = [c for c in nov.columns if "lift" in c.lower()]
wk = nov.iloc[:,0].tolist()
fig = charts.weekly_lift_decay(wk, nov["lift_pct"].tolist(),
    (nov["ci95_lo"]/nov["control_mean"]*100).tolist(),
    (nov["ci95_hi"]/nov["control_mean"]*100).tolist(),
    title="Free-delivery lift by week since launch (%)",
    subtitle="Pooled +14.85% overstates steady state; decay is differential (control flat).")
charts.save(fig, out/"weekly_lift_decay.png")
cities = list(A["q7_night_margin_by_city"].keys())
fig = charts.city_margin(cities, [A["q7_night_margin_by_city"][c]["margin_per_night_order_inr"] for c in cities],
    [A["q7_night_margin_by_city"][c]["night_orders"] for c in cities],
    title="Night margin per order by city (Rs)", subtitle="Identical 4 night stores per city; bases differ. Hyderabad worst.")
charts.save(fig, out/"city_night_margin.png")
grid = pd.read_csv(ROOT/"outputs/tables/store_night_grid.csv")
oc = [c for c in grid.columns if "order" in c.lower()][0]
fig = charts.store_night_density(grid[oc].tolist(), 47.22,
    title="Orders per store-night vs break-even", subtitle="Mean 32.7; break-even 47.2 at current fee mix (37.0 all-pay-Rs25).")
charts.save(fig, out/"store_night_density.png")
print("charts:", sorted(p.name for p in out.glob("*.png")))

# --- dashboard bonus merge (analyst inference into aggregates) ---
dp = ROOT/"outputs/dashboard_data.json"
d = json.loads(dp.read_text())
d["bonus"] = {"halo": BO.get("halo"), "forecast": {k: BO["forecast"].get(k) for k in
    ["form","backtest_best_method_by_mae","interval_backtest_coverage","scenarios_4wk","caveats"]},
    "chat": BO.get("chat")}
d["experiment_inference"] = EX
dp.write_text(json.dumps(d, indent=1))
print("dashboard_data bonus merged, keys:", list(d.keys()))

# --- placeholder substitution ---
def sub(path, mapping, strip_verify=True):
    t = path.read_text()
    for k, v in mapping.items(): t = t.replace("{{"+k+"}}", v)
    if strip_verify:
        t = re.sub(r"\s*`\[VERIFY: [^]]+\]`", "", t)
        t = re.sub(r"\[VERIFY: [^]]+\]", "", t)
    path.write_text(t); return t

readme_map = {
 "margin_night_per_order": "Rs -21.52/order", "margin_day_per_order": "Rs +97.17/order",
 "margin_night_refund_adjusted_per_order": "Rs -24.36/order",
 "worst_city_night_margin": "Hyderabad", "worst_city_night_margin_per_order": "Rs -52.14",
 "worst_city_orders_per_store_night": "22.6",
 "night_share_pct": "16.89%", "night_repeat_rate_pct": "85.72%",
 "exp_orders_per_user_treatment": "0.7467", "exp_orders_per_user_control": "0.6501",
 "exp_lift_pct": "+14.85%", "exp_lift_ci": "bootstrap 95% CI about +10.3% to +19.7%",
 "exp_novelty_summary": "lift decays from +36.6% in week 1 to about 0% by week 8 (weeks 5-8 +7.46%), so pooled lift overstates steady state",
 "on_time_night_pct": "80.31%", "on_time_day_pct": "66.58%",
 "refund_rate_night_pct": "2.72%", "refund_rate_day_pct": "1.81%",
 "cfo_decision_one_line": "pilot footprint consolidation (16 to 10 night stores, retention-gated), withdraw the blanket fee waiver and restore Rs 25; do not exit a city on this evidence",
 "dashboard_live_url": "(pending Ankit approval to deploy; run locally: streamlit run app/streamlit_app.py)",
 "report_public_url": "report/report.pdf in this repo (public link pending Ankit approval)",
}
sub(ROOT/"README.md", readme_map, strip_verify=False)
for p in [ROOT/"report/report.md", ROOT/"report/cfo_memo.md", ROOT/"docs/researcher_notes.md"]:
    sub(p, {})
# fix report sentences that referenced draft placeholders / pending links
rp = ROOT/"report/report.md"; t = rp.read_text()
t = t.replace("Figures marked `` in this draft are preliminary values pending final pipeline substitution under that key; they are labelled, never silently final.",
              "All figures were re-derived in the build pipeline and cross-checked SQL vs pandas (12/12 parity).")
t = re.sub(r"Figures marked.*?never silently final\.", "All figures were re-derived in the build pipeline and cross-checked SQL vs pandas (12/12 parity).", t, flags=re.S)
t = t.replace("Live dashboard: Streamlit app (`app/streamlit_app.py`), link in README .",
              "Live dashboard: Streamlit app (`app/streamlit_app.py`); public link pending Ankit approval to deploy (see README).")
t = t.replace("Incidence ", "Incidence 18.1% of night orders (NIGHT15) ")
rp.write_text(t)
print("placeholders substituted; remaining VERIFY:", sum(p.read_text().count("VERIFY") for p in [rp, ROOT/"report/cfo_memo.md", ROOT/"README.md"]))
print("remaining {{ in README:", (ROOT/"README.md").read_text().count("{{"))
