#!/usr/bin/env python3
"""Merge analyst-owned extras from outputs/metrics.json into the dashboard
aggregates, so NO number shown by Streamlit/React is hardcoded in frontend
code. Also re-emits both copies as strict JSON (allow_nan=False): empty
cube cells become null, never the invalid NaN literal.

Run after pipeline + finalise:  python scripts/export_dashboard_extras.py
Writes outputs/dashboard_data.json and cloudflare-twin/public/dashboard_data.json
(identical bytes; the twin must never drift from the scored app).
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def strict(obj):
    if isinstance(obj, float) and not math.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {k: strict(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strict(v) for v in obj]
    return obj


def main():
    metrics = json.loads((ROOT / "outputs/metrics.json").read_text())
    path = ROOT / "outputs/dashboard_data.json"
    data = strict(json.loads(path.read_text()))  # tolerates legacy NaN, emits null
    margin, exp = metrics["margin"], metrics["experiment"]

    fee = margin["fee_structure_check"]["night_control_fee_values"][0]
    scen_labels = {
        "S0_current": ("Current (waiver in place)", "Retrospective, 8 weeks"),
        "S1_all_pay_25_volume_unchanged": ("All pay the night fee, volume unchanged", "Retrospective counterfactual"),
        "S2_all_pay_25_lift_removed": ("All pay the night fee, pooled lift removed", "Retrospective counterfactual"),
        "S3_S2_then_volume_x1.2": ("Above, then volume x1.2", "Hypothetical growth on the no-waiver base"),
        "forward_w7_8_all_pay_25_at_window_volume": ("Forward run-rate at weeks 7-8 volume, all pay", "Forward frame"),
    }
    scenarios = []
    for key, (label, frame) in scen_labels.items():
        s = margin["scenarios_rs25"][key]
        scenarios.append({
            "key": key, "scenario": label, "frame": frame,
            "margin_per_order": round(s["margin_per_order_inr"], 2),
            "orders_per_store_night": round(s["orders_per_store_night"], 2),
        })
    be = margin["break_evens"]
    consol = margin["consolidation"]["city_specific_10_Ben3_Mum3_Gur2_Hyd2"]
    city_density = {
        city: {
            "orders_per_store_night": round(v["orders_per_store_night"], 2),
            "night_stores": v["night_stores"],
            "assigned_customers": v["assigned_customers_in_city"],
            "night_orders_per_assigned_customer": round(v["night_orders_per_assigned_customer"], 4),
            "conversion_pct": round(v["night_conversion_pct_of_assigned"], 2),
        }
        for city, v in margin["city_per_capita"].items()
    }
    for row in data["unit_economics"]["city_margin"]:
        row.update(city_density.get(row["city"], {}))

    data["meta"]["night_fee_inr"] = fee
    data["unit_economics"]["scenarios"] = scenarios
    data["unit_economics"]["break_evens"] = {
        "current_mix": round(be["current_fee_mix_waiver_on"]["break_even_orders_per_store_night"], 2),
        "all_pay_fee": round(be["all_pay_25"]["break_even_orders_per_store_night"], 2),
        "all_pay_fee_actual_volume": round(be["all_pay_25"]["actual_orders_per_store_night"], 2),
        "refund_adjusted_current": round(be["refund_adjusted_current"]["break_even_orders_per_store_night"], 2),
    }
    data["decision"] = {
        "footprint": {
            "current_stores": margin["consolidation"]["current_4_4_4_4"]["stores_total"],
            "pilot_stores": consol["stores_total"],
            "margin_per_order_at_full_retention": round(consol["margin_per_order_at_100pct_retention_inr"], 2),
            "break_even_retention_pct": round(consol["break_even_retention_pct"], 1),
            "total_margin_8wk_current_inr": round(margin["night_total_margin_inr"], 0),
        },
        "fee": {"night_fee_inr": fee},
    }
    closing = margin["closing"]
    data["risks"] = {
        "avoidability_break_even_pct": round(closing["avoidability_break_even_pct"], 1),
        "day_margin_pool_8wk_inr": round(closing["ever_night_day_margin_pool_8wk_inr"], 0),
        "spillover_flip_pct_full_avoidable": round(closing["spillover_flip_pct_at_100pct_avoidable"], 1),
        "spillover_flip_pct_80_avoidable": round(closing["spillover_flip_pct_at_80pct_avoidable"], 1),
        "note": closing["note"],
    }
    data["experiment_inference"] = strict(exp)
    text = json.dumps(data, indent=1, allow_nan=False) + "\n"
    path.write_text(text)
    twin = ROOT / "cloudflare-twin/public/dashboard_data.json"
    twin.parent.mkdir(parents=True, exist_ok=True)
    twin.write_text(text)
    print(f"strict JSON written ({len(text)} bytes) to {path} and {twin}")
    print("scenarios:", [s["key"] for s in scenarios])


if __name__ == "__main__":
    main()
