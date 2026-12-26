"""Pipeline orchestration (Engineering-owned).

Writes, from raw data:
  outputs/cleaned_orders.parquet   delivered analysis population (gitignored)
  outputs/refunds.parquet          refunds linked to originals (gitignored)
  outputs/tables/store_night_grid.csv   16 night-enabled stores x 56 nights
  outputs/tables/data_quality.csv       M1 issue/fix/before-after table
  outputs/metrics.json             merge-preserving: only the "cleaning" and
                                   "profile" keys are (re)written here; keys
                                   owned by Analyst/others are left untouched.

Store-night grid: the spine is every night-enabled store x every night since
launch (2026-09-28 .. 2026-11-22), left-joined to that store-night's delivered
night orders, so zero-order store-nights appear with orders=0 and still carry
the Rs 2,300 store cost. That grid is the denominator proof for Q6's
"including store-nights with no orders".
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from zippto.cleaning import (IST, REPO_ROOT, Definitions, clean,
                             load_definitions, resolve_data_dir)


def build_store_night_grid(delivered: pd.DataFrame, stores: pd.DataFrame,
                           defs: Definitions) -> tuple[pd.DataFrame, dict]:
    night_stores = stores[stores["night_enabled"].astype(str).str.lower()
                          .isin(["true", "1"])].copy()
    launch_date = pd.Timestamp(defs.launch_ts).normalize()
    nights = pd.date_range(launch_date, periods=defs.n_nights, freq="D")
    spine = pd.MultiIndex.from_product(
        [sorted(night_stores["store_id"]), nights],
        names=["store_id", "night_date"]).to_frame(index=False)
    spine = spine.merge(night_stores[["store_id", "city"]],
                        on="store_id", how="left")

    night_orders = delivered[delivered["is_night"] & delivered["since_launch"]].copy()
    night_orders["night_date"] = (night_orders["ts_ist"].dt.tz_localize(None)
                                  .dt.normalize())
    agg = (night_orders.groupby(["store_id", "night_date"])
           .agg(orders=("order_id", "count"), gmv=("gmv", "sum"),
                net_revenue=("net_revenue", "sum"),
                margin_before_store=("margin_before_store", "sum"),
                refund_amount=("refund_amount", "sum"),
                margin_refund_adjusted_before_store=(
                    "margin_refund_adjusted_before_store", "sum"))
           .reset_index())
    grid = spine.merge(agg, on=["store_id", "night_date"], how="left")
    for col in ("orders", "gmv", "net_revenue", "margin_before_store",
                "refund_amount", "margin_refund_adjusted_before_store"):
        grid[col] = grid[col].fillna(0.0)
    grid["orders"] = grid["orders"].astype(int)
    grid["store_cost"] = float(defs.night_store_cost)
    grid["margin_after_store"] = grid["margin_before_store"] - grid["store_cost"]
    grid["margin_refund_adjusted_after_store"] = (
        grid["margin_refund_adjusted_before_store"] - grid["store_cost"])
    grid["night_date"] = grid["night_date"].dt.date
    grid = grid.sort_values(["city", "store_id", "night_date"]).reset_index(drop=True)

    summary = {
        "night_enabled_stores": int(night_stores["store_id"].nunique()),
        "nights": int(defs.n_nights),
        "store_nights": int(len(grid)),
        "zero_order_store_nights": int((grid["orders"] == 0).sum()),
        "night_orders_since_launch_on_grid": int(grid["orders"].sum()),
        "store_cost_total": round(float(grid["store_cost"].sum()), 2),
        "orders_per_store_night_mean": round(float(grid["orders"].mean()), 4),
    }
    return grid, summary


def _jsonable(obj):
    # Strict JSON: non-finite floats (NaN/Infinity from empty cube cells)
    # become null; json.dumps(..., allow_nan=False) then proves it.
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj) if np.isfinite(obj) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def merge_metrics(path: Path, updates: dict) -> dict:
    """Update only our keys in metrics.json; preserve everyone else's."""
    existing = {}
    if path.exists() and path.read_text().strip():
        existing = json.loads(path.read_text())
    existing.update(_jsonable(updates))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, indent=2, sort_keys=True, allow_nan=False) + "\n")
    return existing


BAND_LABELS = {"Night": "Night [00,04)", "Early": "Early [04,06)",
               "Morning": "Morning [06,12)", "Afternoon": "Afternoon [12,17)",
               "Evening": "Evening [17,22)", "Late": "Late [22,24)"}
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
GROUPS = ["free_delivery", "control"]


def _r2(x) -> float:
    return round(float(x), 2)


def build_dashboard_data(delivered: pd.DataFrame, grid: pd.DataFrame,
                         ledger: dict, dq_rows: list,
                         defs: Definitions) -> dict:
    """Aggregates only (no PII): single source for Streamlit and any
    React/Lovable front door. Shape follows frontend/sample_dashboard_data.json
    (week = launch week 1..8, hour_band labels carry their range), with real
    computed values. Analyst-owned inference (experiment CIs, scenarios,
    bonus) is left null with a note rather than fabricated here; the native
    Streamlit M5 must render correctly from this file alone, no React needed.
    """
    sl = delivered[delivered["since_launch"]].copy()
    sl["week"] = sl["week_index"] - 8  # launch weeks 9..16 -> 1..8
    sl["band_label"] = sl["hour_band"].map(BAND_LABELS)
    sl["on_time"] = sl["delivered_minutes"] <= sl["promised_minutes"]
    night, day = sl[sl["is_night"]], sl[~sl["is_night"]]
    store_total = float(grid["store_cost"].sum())
    n_night = len(night)

    # --- cube: city x hour_band x launch week x group (384 cells, zeros kept)
    agg = (sl.groupby(["city", "band_label", "week", "experiment_group"])
           .agg(orders=("order_id", "count"), gmv=("gmv", "sum"),
                refund_amount=("refund_amount", "sum"),
                discount=("discount", "sum"),
                delivery_fee=("delivery_fee", "sum"),
                net_revenue=("net_revenue", "sum"),
                margin_before_store=("margin_before_store", "sum"),
                margin_refund_adj_before_store=(
                    "margin_refund_adjusted_before_store", "sum"),
                on_time_orders=("on_time", "sum"),
                refund_orders=("refund_amount", lambda s: int((s > 0).sum())),
                promised_minutes=("promised_minutes", "max"),
                mean_delivered_minutes=("delivered_minutes", "mean"))
           .reset_index())
    spine = pd.MultiIndex.from_product(
        [CITIES, list(BAND_LABELS.values()), range(1, 9), GROUPS],
        names=["city", "band_label", "week", "experiment_group"]).to_frame(index=False)
    cube_df = spine.merge(agg, how="left",
                          on=["city", "band_label", "week", "experiment_group"])
    def _num(x):
        return 0.0 if x is None or pd.isna(x) else float(x)

    cube = []
    for row in cube_df.itertuples(index=False):
        orders = 0 if pd.isna(row.orders) else int(row.orders)
        cube.append({
            "city": row.city, "hour_band": row.band_label, "week": int(row.week),
            "group": row.experiment_group, "orders": orders,
            "gmv": _r2(_num(row.gmv)), "net_gmv": _r2(_num(row.gmv) - _num(row.refund_amount)),
            "refund_amount": _r2(_num(row.refund_amount)),
            "discount": _r2(_num(row.discount)),
            "delivery_fee": _r2(_num(row.delivery_fee)),
            "net_revenue": _r2(_num(row.net_revenue)),
            "margin_before_store": _r2(_num(row.margin_before_store)),
            "margin_refund_adj_before_store": _r2(_num(row.margin_refund_adj_before_store)),
            "on_time_orders": 0 if pd.isna(row.on_time_orders) else int(row.on_time_orders),
            "refund_orders": 0 if pd.isna(row.refund_orders) else int(row.refund_orders),
            "promised_minutes": None if pd.isna(row.promised_minutes) else int(row.promised_minutes),
            "mean_delivered_minutes": None if pd.isna(row.mean_delivered_minutes)
            else round(float(row.mean_delivered_minutes), 4),
        })

    # --- repeat_cube: all 945 single-select-or-all states, within-slice repeat
    cust_cube = (sl.groupby(["customer_id", "city", "band_label", "week",
                             "experiment_group"]).size().reset_index(name="n"))
    codes = {
        "city": pd.Categorical(cust_cube["city"], CITIES).codes,
        "band": pd.Categorical(cust_cube["band_label"],
                               list(BAND_LABELS.values())).codes,
        "week": cust_cube["week"].to_numpy() - 1,
        "group": pd.Categorical(cust_cube["experiment_group"], GROUPS).codes,
        "cust": pd.factorize(cust_cube["customer_id"])[0],
        "n": cust_cube["n"].to_numpy(),
    }
    n_cust = int(codes["cust"].max()) + 1
    repeat_cube = []
    for ci, city in enumerate(["All"] + CITIES):
        for bi, band in enumerate(["All"] + list(BAND_LABELS.values())):
            for wi, week in enumerate(["All"] + list(range(1, 9))):
                for gi, group in enumerate(["All"] + GROUPS):
                    mask = np.ones(len(cust_cube), dtype=bool)
                    if ci: mask &= codes["city"] == ci - 1
                    if bi: mask &= codes["band"] == bi - 1
                    if wi: mask &= codes["week"] == wi - 1
                    if gi: mask &= codes["group"] == gi - 1
                    per_cust = np.bincount(codes["cust"][mask],
                                           weights=codes["n"][mask],
                                           minlength=n_cust)
                    repeat_cube.append({
                        "city": city, "hour_band": band, "week": week,
                        "group": group,
                        "customers": int((per_cust >= 1).sum()),
                        "repeat_customers": int((per_cust >= 2).sum()),
                    })

    # --- headline / operations (computed, census quantities)
    night_cust = night.groupby("customer_id").size()
    city_margin = []
    for city in CITIES:
        sub = night[night["city"] == city]
        city_cost = float(grid.loc[grid["city"] == city, "store_cost"].sum())
        city_margin.append({
            "city": city, "orders": int(len(sub)),
            "margin_before_store_per_order": _r2(sub["margin_before_store"].mean()),
            "store_cost_per_order": _r2(city_cost / len(sub)) if len(sub) else None,
            "margin_fully_loaded_per_order": _r2(
                (sub["margin_before_store"].sum() - city_cost) / len(sub)) if len(sub) else None,
        })
    worst = min(city_margin, key=lambda d: d["margin_fully_loaded_per_order"])
    assigned = ledger["experiment"]["group_counts"]
    exp_orders = {g: int((night["experiment_group"] == g).sum()) for g in GROUPS}
    per_user = {g: exp_orders[g] / assigned[g] for g in GROUPS}
    lift = (per_user["free_delivery"] / per_user["control"] - 1) * 100
    headline = {
        "night_orders": int(n_night),
        "orders_since_launch": int(len(sl)),
        "night_share_pct": _r2(100 * n_night / len(sl)),
        "margin_before_store_per_night_order": _r2(night["margin_before_store"].mean()),
        "margin_fully_loaded_per_night_order": _r2(
            (night["margin_before_store"].sum() - store_total) / n_night),
        "margin_refund_adj_fully_loaded_per_night_order": _r2(
            (night["margin_refund_adjusted_before_store"].sum() - store_total) / n_night),
        "store_cost_per_night_order": _r2(store_total / n_night),
        "break_even_orders_per_store_night": _r2(
            defs.night_store_cost / night["margin_before_store"].mean()),
        "mean_orders_per_store_night": _r2(grid["orders"].mean()),
        "experiment_lift_pct": _r2(lift),
        "repeat_rate_pct": _r2(100 * (night_cust >= 2).mean()),
        "night_customers": int(len(night_cust)),
        "night_on_time_pct": _r2(100 * night["on_time"].mean()),
        "day_on_time_pct": _r2(100 * day["on_time"].mean()),
        "worst_city": worst["city"],
        "worst_city_margin": worst["margin_fully_loaded_per_order"],
    }

    experiment_weekly = []
    for week in range(1, 9):
        row_means = {}
        for group in GROUPS:
            sub = night[(night["week"] == week)
                        & (night["experiment_group"] == group)]
            row_means[group] = len(sub) / assigned[group]
            experiment_weekly.append({
                "week": week, "group": group,
                "assigned_users": int(assigned[group]),
                "night_orders": int(len(sub)),
                "orders_per_assigned_user": round(row_means[group], 6),
                "conversion": round(sub["customer_id"].nunique() / assigned[group], 6),
                "aov": _r2(sub["gmv"].mean()) if len(sub) else None,
                "margin_before_store_per_user": _r2(
                    sub["margin_before_store"].sum() / assigned[group]),
                "lift_pct": None, "ci_low": None, "ci_high": None,
            })
        wk_lift = _r2((row_means["free_delivery"] / row_means["control"] - 1) * 100)
        for entry in experiment_weekly[-2:]:
            entry["lift_pct"] = wk_lift

    wf = ledger["waterfall"]
    return {
        "meta": {
            "is_sample": False,
            "label": "Pipeline output: aggregates only, no PII",
            "source": "outputs/dashboard_data.json (zippto.pipeline)",
            "population": "Cleaned delivered orders since launch "
                          "(>=2026-09-28 00:00 IST) unless stated",
            "definitions": {
                "night": "[00:00,04:00) IST",
                "on_time": "delivered_minutes <= promised_minutes",
                "net_gmv": "GMV - refunds only (refunds attributed to original order)",
                "repeat": "2+ orders within the selected slice; Night/All/All/All "
                          "slice is Q8 (2+ night orders since launch)",
                "margin_refund_adj": "margin_before_store - 0.22 * linked refund "
                                     "amount (goods-margin clawback)",
                "week": "launch week 1..8 (calendar week_index 9..16)",
                "fully_loaded": "store cost allocated per city over the "
                                "16x56 store-night grid; only whole store-night "
                                "unions are fully loaded",
            },
        },
        "dimensions": {"cities": CITIES,
                       "hour_bands": list(BAND_LABELS.values()),
                       "weeks": list(range(1, 9)), "groups": GROUPS},
        "headline": headline,
        "cube": cube,
        "repeat_cube": repeat_cube,
        "stores": [{"store_id": s, "city": c, "night_enabled": True}
                   for s, c in sorted(grid[["store_id", "city"]]
                                      .drop_duplicates().itertuples(index=False))],
        "store_nights": [{
            "city": r.city, "store_id": r.store_id, "date": str(r.night_date),
            "week": int((pd.Timestamp(r.night_date)
                         - pd.Timestamp(defs.launch_ts).normalize()).days // 7 + 1),
            "orders": int(r.orders), "gmv": _r2(r.gmv),
            "margin_before_store": _r2(r.margin_before_store),
            "store_cost": _r2(r.store_cost),
            "margin_fully_loaded": _r2(r.margin_after_store),
        } for r in grid.itertuples(index=False)],
        "experiment_weekly": experiment_weekly,
        "experiment_summary": {
            "assigned": {g: int(assigned[g]) for g in GROUPS},
            "night_orders": exp_orders,
            "orders_per_assigned_user": {g: round(per_user[g], 6) for g in GROUPS},
            "lift_pct": _r2(lift),
            "srm_note": "Analyst-owned: SRM/balance/CI readout in metrics.json",
            "steady_state_note": "Analyst-owned: novelty/steady-state readout",
        },
        "unit_economics": {
            "waterfall_night": [
                ["Goods margin 22% x (GMV-discount)",
                 _r2((defs.gross_margin_rate * (night["gmv"] - night["discount"])).mean()), "start"],
                ["Delivery fee", _r2(night["delivery_fee"].mean()), "delta"],
                ["Rider (night)", _r2(-np.mean([defs.rider_cost_by_hour[h]
                                                for h in night["hour"]])), "delta"],
                ["Packaging", _r2(-defs.packaging_cost), "delta"],
                ["Before store cost", headline["margin_before_store_per_night_order"], "total"],
                ["Store cost / order", _r2(-store_total / n_night), "delta"],
                ["Fully loaded", headline["margin_fully_loaded_per_night_order"], "total"],
            ],
            "city_margin": city_margin,
            "scenarios": [{"scenario": "Current mix",
                           "margin_per_order": headline["margin_fully_loaded_per_night_order"],
                           "orders_per_store_night": headline["mean_orders_per_store_night"]}],
        },
        "operations": {
            "refund_rate_night_pct": _r2(100 * night["refund_amount"].sum() / night["gmv"].sum()),
            "refund_rate_day_pct": _r2(100 * day["refund_amount"].sum() / day["gmv"].sum()),
            "mean_minutes_night": _r2(night["delivered_minutes"].mean()),
            "mean_minutes_day": _r2(day["delivered_minutes"].mean()),
            "promised_night": int(night["promised_minutes"].mode().iloc[0]),
            "promised_day": int(day["promised_minutes"].mode().iloc[0]),
            "on_time_le_night_pct": headline["night_on_time_pct"],
            "on_time_lt_night_pct": _r2(100 * (night["delivered_minutes"]
                                               < night["promised_minutes"]).mean()),
            "on_time_le_day_pct": headline["day_on_time_pct"],
        },
        "data_quality": {
            "waterfall": [
                {"step": "Raw rows", "rows": int(wf["raw_rows"])},
                {"step": "Test orders removed", "rows": -int(wf["test_rows_removed"])},
                {"step": "Duplicates removed (after test drop)",
                 "rows": -int(wf["duplicate_rows_removed"])},
                {"step": "Cleaned rows", "rows": int(wf["cleaned_rows"])},
                {"step": "Delivered", "rows": int(wf["cleaned_status_counts"]["DELIVERED"])},
                {"step": "Cancelled", "rows": int(wf["cleaned_status_counts"]["CANCELLED"])},
                {"step": "Refunded", "rows": int(wf["cleaned_status_counts"]["REFUNDED"])},
            ],
            "issues": [{"issue": d["issue"], "rows": int(d["rows_affected"]),
                        "fix": d["fix"], "before": d["before"], "after": d["after"]}
                       for d in dq_rows],
        },
        "bonus": {
            "halo": {"note": "Analyst-owned bonus module fills this", "effect": None},
            "forecast": {"note": "Analyst-owned bonus module fills this", "weeks": []},
        },
    }


def run(data_dir: str | Path | None = None,
        repo_root: Path = REPO_ROOT) -> dict:
    started = time.perf_counter()
    defs = load_definitions(repo_root)
    resolved = resolve_data_dir(data_dir, repo_root)
    result = clean(resolved, defs)
    delivered, refunds = result.delivered, result.refunds
    for col in ("orig_is_night", "orig_since_launch"):
        if refunds[col].notna().all():
            refunds[col] = refunds[col].astype(bool)

    stores = pd.read_csv(resolved / "stores.csv")
    grid, grid_summary = build_store_night_grid(delivered, stores, defs)

    outputs = repo_root / "outputs"
    (outputs / "tables").mkdir(parents=True, exist_ok=True)
    delivered.to_parquet(outputs / "cleaned_orders.parquet", index=False)
    refunds.to_parquet(outputs / "refunds.parquet", index=False)
    grid.to_csv(outputs / "tables" / "store_night_grid.csv", index=False)
    pd.DataFrame(result.dq_rows,
                 columns=["issue", "rows_affected", "fix", "before", "after"]
                 ).to_csv(outputs / "tables" / "data_quality.csv", index=False)

    ledger = result.ledger
    cleaning_metrics = {
        "waterfall": ledger["waterfall"],
        "q10_reconciliation": ledger["q10_reconciliation"],
        "city": ledger["city"],
        "timestamps": ledger["timestamps"],
        "canaries": ledger["canaries"],
        "refunds": ledger["refunds"],
        "experiment_assignment": ledger["experiment"],
        "delivered_rows": ledger["delivered_rows"],
        "refund_rows": ledger["refund_rows"],
        "store_night_grid": grid_summary,
        "definitions_source": ledger["definitions_source"],
    }
    merge_metrics(outputs / "metrics.json",
                  {"profile": ledger["profile"], "cleaning": cleaning_metrics})
    dashboard = build_dashboard_data(delivered, grid, ledger,
                                     result.dq_rows, defs)
    # Merge-preserving: stage 1 must never silently degrade an enriched
    # dashboard_data.json (bonus/decision/experiment extras added by
    # scripts/finalise.py + scripts/export_dashboard_extras.py, steps 6-7
    # of `make pipeline-full`) back to the bare placeholder version.
    dash_path = outputs / "dashboard_data.json"
    if dash_path.exists():
        try:
            existing = json.loads(dash_path.read_text())
        except (ValueError, OSError):
            existing = {}
        for key in ("bonus", "experiment_inference", "decision"):
            if isinstance(existing.get(key), dict) and existing[key]:
                dashboard[key] = existing[key]
        old_ue = existing.get("unit_economics") or {}
        for key in ("scenarios", "break_evens"):
            if old_ue.get(key):
                dashboard["unit_economics"][key] = old_ue[key]
        old_density = {r.get("city"): r for r in old_ue.get("city_margin", [])
                       if isinstance(r, dict)}
        for row in dashboard["unit_economics"].get("city_margin", []):
            for k, v in (old_density.get(row.get("city")) or {}).items():
                row.setdefault(k, v)
        if (existing.get("meta") or {}).get("night_fee_inr") is not None:
            dashboard["meta"]["night_fee_inr"] = existing["meta"]["night_fee_inr"]
    dash_path.write_text(
        json.dumps(_jsonable(dashboard), indent=1, allow_nan=False) + "\n")

    summary = {
        "data_dir": str(resolved),
        "raw_rows": ledger["profile"]["raw_rows"],
        "q10_duplicate_rows_raw": ledger["profile"]["q10_duplicate_rows_raw"],
        "q11_utc_rows_raw": ledger["profile"]["q11_utc_rows_raw"],
        "test_rows_removed": ledger["waterfall"]["test_rows_removed"],
        "duplicate_rows_removed": ledger["waterfall"]["duplicate_rows_removed"],
        "cleaned_rows": ledger["waterfall"]["cleaned_rows"],
        "cleaned_status_counts": ledger["waterfall"]["cleaned_status_counts"],
        "delivered_rows": ledger["delivered_rows"],
        "refund_rows": ledger["refund_rows"],
        "store_night_grid": grid_summary,
        "dashboard_data": {
            "cube_cells": len(dashboard["cube"]),
            "repeat_cube_states": len(dashboard["repeat_cube"]),
            "store_nights": len(dashboard["store_nights"]),
            "headline": dashboard["headline"],
        },
        "runtime_seconds": round(time.perf_counter() - started, 2),
    }
    return summary
