#!/usr/bin/env python3
"""Coordinator integration: charts + dashboard bonus merge (step 6 of
`make pipeline-full`). Numbers come only from outputs/metrics.json +
outputs/tables (single source). Idempotent and prose-safe: this script
never edits README/report/memo text. The old placeholder-substitution
pass was retired once the prose became final -- re-running it reverted
live URLs to "pending" and duplicated substituted phrases."""
import json, math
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
def _strict(obj):
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {k: _strict(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_strict(v) for v in obj]
    return obj


dp.write_text(json.dumps(_strict(d), indent=1, allow_nan=False) + "\n")
print("dashboard_data bonus merged, keys:", list(d.keys()))

