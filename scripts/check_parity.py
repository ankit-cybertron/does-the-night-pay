#!/usr/bin/env python3
"""SQL vs pandas parity check for the 12 Zippto Night Owl questions.

Registers the table contract documented in sql/README.md as DuckDB views
(cleaned_orders, refunds, raw_orders, stores, experiment_assignment),
runs sql/q01.sql .. sql/q12.sql, and compares every value against an
independent pandas recomputation in this file.

Data sources, in order:
  1. outputs/cleaned_orders.parquet (+ outputs/refunds.parquet) if present.
     If the parquet is missing and scripts/run_pipeline.py exists, the
     pipeline is run first (once).
  2. Otherwise a documented fallback cleaning of the raw CSVs in this file
     (test-drop -> dedup on order_id+status -> delivered/refunds split,
     UTC->IST, city alias map). The fallback exists so parity can run
     before the pipeline lands; it is NOT the production cleaning path,
     and the report says so when it is used.

raw_orders / stores / experiment_assignment always come from the raw CSVs
(Q10/Q11 are raw-profile questions; Q12 needs assigned users who never
ordered; Q6/Q7 need the store dimension for the store-night grid).

If outputs/metrics.json or outputs/answer_table.csv exist, values whose
keys match exactly (e.g. {"q03": {"night_share_pct": ...}} or a flat
"q03_night_share_pct" key, or answer_table rows with question/column
fields) are additionally compared; unmatched analyst values are reported
as WARN, never silently treated as agreement.

Tolerances: counts exact, money 0.01, percentages 0.01pp,
per-assigned-user rates 1e-6. Exit code 1 if any question FAILs.

Usage: .venv/bin/python scripts/check_parity.py [--no-pipeline]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
LAUNCH = pd.Timestamp("2026-09-28 00:00:00")
GRID_START, GRID_END = pd.Timestamp("2026-09-28"), pd.Timestamp("2026-11-22")
STORE_NIGHT_COST = 2300.0
PACKAGING = 7.0
GROSS_MARGIN = 0.22

CITY_ALIASES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}


# --------------------------------------------------------------------------
# Definitions shared by the fallback cleaning and the pandas recomputation.
# The SQL files restate these constants literally; tests/test_definitions.py
# machine-checks that the literals in the SQL still match.
# --------------------------------------------------------------------------
def hour_band(hour: int) -> str:
    if hour < 4:
        return "Night"
    if hour < 6:
        return "Early"
    if hour < 12:
        return "Morning"
    if hour < 17:
        return "Afternoon"
    if hour < 22:
        return "Evening"
    return "Late"


def rider_cost(hour: int) -> float:
    if hour < 4:
        return 58.0
    if hour < 6:
        return 42.0
    if hour < 22:
        return 34.0
    return 42.0


def parse_ts_ist(series: pd.Series) -> pd.Series:
    """Raw created_at -> naive IST timestamp.

    'Z'-suffixed values are UTC instants (legacy_pos) and are converted
    UTC -> Asia/Kolkata. Everything else is already IST wall time.
    Boundaries: 2026-09-27T18:30:00Z == 2026-09-28 00:00 IST (night,
    since launch); 2026-09-27T22:30:00Z == 2026-09-28 04:00 IST (day).
    """
    s = series.astype(str)
    is_utc = s.str.endswith("Z")
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if is_utc.any():
        utc = pd.to_datetime(s[is_utc], format="mixed", utc=True)
        out.loc[is_utc] = (
            utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None).values
        )
    if (~is_utc).any():
        out.loc[~is_utc] = pd.to_datetime(s[~is_utc], format="mixed").values
    return out


def _as_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def canonical_city(series: pd.Series) -> pd.Series:
    mapped = series.astype(str).str.strip().str.lower().map(CITY_ALIASES)
    if mapped.isna().any():
        bad = sorted(series[mapped.isna()].unique())
        raise ValueError(f"unmapped city values (fail loud): {bad}")
    return mapped


# --------------------------------------------------------------------------
# Fallback cleaning (only when the pipeline parquet is unavailable).
# Waterfall: drop test rows -> dedup (order_id, status) keep first ->
# delivered = cleaned_orders, REFUNDED = refunds linked by stripping '-R'.
# --------------------------------------------------------------------------
def build_fallback_cleaned(raw: pd.DataFrame, assignment: pd.DataFrame):
    df = raw.copy()
    df["is_test"] = _as_bool(df["is_test"])
    df = df[~df["is_test"]]
    df = df.drop_duplicates(subset=["order_id", "status"], keep="first")
    df["ts_ist"] = parse_ts_ist(df["created_at"])
    df["city"] = canonical_city(df["city"])
    for col in ["gmv", "discount", "delivery_fee",
                "promised_minutes", "delivered_minutes"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    delivered = df[df["status"] == "DELIVERED"].copy()
    refund_rows = df[df["status"] == "REFUNDED"].copy()

    refunds = pd.DataFrame({
        "refund_id": refund_rows["order_id"].values,
        # Refund ids are original id + '-R'; strip the suffix to link.
        "orig_order_id": refund_rows["order_id"].str.removesuffix("-R").values,
        "customer_id": refund_rows["customer_id"].values,
        "ts_ist": refund_rows["ts_ist"].values,
        "refund_amount": (-refund_rows["gmv"]).values,
    })
    orig = delivered.set_index("order_id")
    refunds["city"] = refunds["orig_order_id"].map(orig["city"])
    refunds["orig_ts_ist"] = refunds["orig_order_id"].map(orig["ts_ist"])
    refunds["orig_gmv"] = refunds["orig_order_id"].map(orig["gmv"])
    refunds["orig_is_night"] = refunds["orig_ts_ist"].dt.hour < 4
    refunds["orig_since_launch"] = refunds["orig_ts_ist"] >= LAUNCH
    refunds = refunds[["refund_id", "orig_order_id", "customer_id", "city",
                       "ts_ist", "orig_ts_ist", "orig_is_night",
                       "orig_since_launch", "refund_amount", "orig_gmv"]]

    refund_by_order = refunds.groupby("orig_order_id")["refund_amount"].sum()
    c = delivered.copy()
    c["hour"] = c["ts_ist"].dt.hour
    c["hour_band"] = c["hour"].map(hour_band)
    c["is_night"] = c["hour"] < 4
    c["since_launch"] = c["ts_ist"] >= LAUNCH
    c["week_index"] = ((c["ts_ist"].dt.normalize()
                        - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    c["net_revenue"] = GROSS_MARGIN * (c["gmv"] - c["discount"]) + c["delivery_fee"]
    c["margin_before_store"] = (
        c["net_revenue"] - c["hour"].map(rider_cost) - PACKAGING)
    c["refund_amount"] = c["order_id"].map(refund_by_order).fillna(0.0)
    # Decision track only: gross margin reversed on refunded GMV.
    c["margin_refund_adjusted_before_store"] = (
        c["margin_before_store"] - GROSS_MARGIN * c["refund_amount"])
    c = c.merge(assignment, on="customer_id", how="left")
    cols = ["order_id", "customer_id", "store_id", "rider_id", "city",
            "ts_ist", "hour", "hour_band", "is_night", "since_launch",
            "week_index", "status", "gmv", "discount", "delivery_fee",
            "promo_code", "promised_minutes", "delivered_minutes",
            "experiment_group", "net_revenue", "margin_before_store",
            "refund_amount", "margin_refund_adjusted_before_store"]
    return c[cols].reset_index(drop=True), refunds.reset_index(drop=True)


# --------------------------------------------------------------------------
# Independent pandas recomputation of the 12 answers (same shapes as SQL).
# --------------------------------------------------------------------------
def _segment(ts: pd.Series) -> pd.Series:
    return pd.Series(["night" if h < 4 else "day" for h in ts.dt.hour],
                     index=ts.index)


def _store_grid(stores: pd.DataFrame) -> pd.DataFrame:
    nights = pd.date_range(GRID_START, GRID_END, freq="D")
    enabled = stores[_as_bool(stores["night_enabled"])]
    return enabled.assign(key=1).merge(
        pd.DataFrame({"night_date": nights, "key": 1}), on="key").drop(columns="key")


def _margin_parts(orders: pd.DataFrame) -> pd.DataFrame:
    o = orders.copy()
    o["net_revenue_calc"] = GROSS_MARGIN * (o["gmv"] - o["discount"]) + o["delivery_fee"]
    o["rider_cost"] = o["ts_ist"].dt.hour.map(rider_cost)
    return o


def pandas_answers(cleaned, refunds, raw_orders, stores, assignment):
    ans = {}
    since = cleaned[cleaned["ts_ist"] >= LAUNCH].copy()
    since["segment"] = _segment(since["ts_ist"])
    ref_since = refunds[refunds["orig_ts_ist"] >= LAUNCH].copy()

    ans["q01"] = pd.DataFrame({"delivered_orders": [len(cleaned)]})

    g = since.groupby("city").agg(orders=("gmv", "size"), gmv=("gmv", "sum"))
    r = ref_since.groupby("city")["refund_amount"].sum().rename("refunds")
    q2 = g.join(r).fillna({"refunds": 0.0}).reset_index()
    q2["net_gmv"] = q2["gmv"] - q2["refunds"]
    q2["rank"] = q2["net_gmv"].rank(ascending=False, method="min").astype(int)
    ans["q02"] = q2.sort_values("net_gmv", ascending=False).reset_index(drop=True)

    night = since[since["segment"] == "night"]
    ans["q03"] = pd.DataFrame({
        "orders_since_launch": [len(since)],
        "night_orders": [len(night)],
        "night_share_pct": [100.0 * len(night) / len(since)],
    })

    q4 = (since.groupby("segment")
          .agg(orders=("gmv", "size"), gmv=("gmv", "sum"), aov=("gmv", "mean"))
          .reindex(["night", "day"]).reset_index())
    ans["q04"] = q4

    since["on_time"] = since["delivered_minutes"] <= since["promised_minutes"]
    since["on_time_strict"] = since["delivered_minutes"] < since["promised_minutes"]
    q5 = since.groupby("segment").agg(
        orders=("on_time", "size"), on_time_orders=("on_time", "sum"),
        on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
        on_time_pct_strict_lt_sensitivity=(
            "on_time_strict", lambda s: 100.0 * s.mean()),
    ).reindex(["night", "day"]).reset_index()
    ans["q05"] = q5

    grid = _store_grid(stores)
    store_nights, store_cost = len(grid), len(grid) * STORE_NIGHT_COST
    m = _margin_parts(since)
    rows = []
    for seg in ["night", "day"]:
        t = m[m["segment"] == seg]
        sc = store_cost if seg == "night" else 0.0
        sn = store_nights if seg == "night" else 0
        contribution = (t["net_revenue_calc"].sum() - t["rider_cost"].sum()
                        - len(t) * PACKAGING - sc)
        rows.append({
            "segment": seg, "orders": len(t),
            "net_revenue": t["net_revenue_calc"].sum(),
            "rider_cost": t["rider_cost"].sum(),
            "packaging_cost": len(t) * PACKAGING,
            "store_cost": sc, "store_nights": sn,
            "contribution": contribution,
            "margin_per_order": contribution / len(t),
            "margin_per_order_refund_adjusted":
                (contribution - GROSS_MARGIN * t["refund_amount"].sum()) / len(t),
        })
    ans["q06"] = pd.DataFrame(rows)

    cost_by_city = grid.groupby("city").size().rename("store_nights").reset_index()
    cost_by_city["store_cost"] = cost_by_city["store_nights"] * STORE_NIGHT_COST
    nm = _margin_parts(night)
    q7 = nm.groupby("city").agg(
        night_orders=("gmv", "size"), net_revenue=("net_revenue_calc", "sum"),
        rider_cost=("rider_cost", "sum"), refunded_gmv=("refund_amount", "sum"),
    ).reset_index().merge(cost_by_city, on="city", how="left")
    q7["packaging_cost"] = q7["night_orders"] * PACKAGING
    q7["contribution_before_store"] = (
        q7["net_revenue"] - q7["rider_cost"] - q7["packaging_cost"])
    q7["contribution"] = q7["contribution_before_store"] - q7["store_cost"]
    q7["margin_per_night_order"] = q7["contribution"] / q7["night_orders"]
    q7["margin_per_night_order_refund_adjusted"] = (
        q7["contribution"] - GROSS_MARGIN * q7["refunded_gmv"]) / q7["night_orders"]
    q7["rank"] = q7["margin_per_night_order"].rank(method="min").astype(int)
    ans["q07"] = (q7.sort_values("margin_per_night_order")
                  [["city", "night_orders", "store_nights", "store_cost",
                    "contribution_before_store", "contribution",
                    "margin_per_night_order",
                    "margin_per_night_order_refund_adjusted", "rank"]]
                  .reset_index(drop=True))

    per_customer = night.groupby("customer_id").size()
    ans["q08"] = pd.DataFrame({
        "night_customers": [len(per_customer)],
        "repeat_customers": [int((per_customer >= 2).sum())],
        "night_repeat_rate_pct": [100.0 * (per_customer >= 2).mean()],
    })

    ref_since["segment"] = ["night" if v else "day"
                            for v in ref_since["orig_is_night"]]
    q9 = since.groupby("segment").agg(
        orders=("gmv", "size"), gmv=("gmv", "sum")).reindex(["night", "day"])
    q9["refunded_gmv"] = ref_since.groupby("segment")["refund_amount"].sum()
    q9 = q9.fillna({"refunded_gmv": 0.0}).reset_index()
    q9["refund_rate_pct"] = 100.0 * q9["refunded_gmv"] / q9["gmv"]
    ans["q09"] = q9

    raw = raw_orders
    dup_headline = len(raw) - raw.drop_duplicates(["order_id", "status"]).shape[0]
    non_test = raw[~_as_bool(raw["is_test"])]
    dup_waterfall = (len(non_test)
                     - non_test.drop_duplicates(["order_id", "status"]).shape[0])
    ans["q10"] = pd.DataFrame({
        "raw_rows": [len(raw)],
        "duplicate_rows_removed": [dup_headline],
        "test_rows": [int(_as_bool(raw["is_test"]).sum())],
        "waterfall_dedup_after_test_removal": [dup_waterfall],
        "duplicates_inside_test_rows": [dup_headline - dup_waterfall],
    })

    is_utc = raw["created_at_raw"].astype(str).str.endswith("Z")
    ans["q11"] = pd.DataFrame({
        "raw_rows": [len(raw)],
        "utc_timestamp_rows": [int(is_utc.sum())],
        "utc_share_pct": [100.0 * is_utc.mean()],
        "utc_legacy_pos_rows": [int((is_utc & (raw["source_system"] == "legacy_pos")).sum())],
        "utc_non_legacy_rows": [int((is_utc & (raw["source_system"] != "legacy_pos")).sum())],
    })

    assigned = assignment.groupby("experiment_group")["customer_id"].nunique()
    group_of = assignment.drop_duplicates("customer_id").set_index(
        "customer_id")["experiment_group"]
    night_by_group = night["customer_id"].map(group_of).value_counts()
    per_user = {grp: night_by_group.get(grp, 0) / assigned[grp]
                for grp in ["control", "free_delivery"]}
    ans["q12"] = pd.DataFrame({
        "control_assigned_users": [int(assigned["control"])],
        "control_night_orders": [int(night_by_group.get("control", 0))],
        "control_night_orders_per_assigned_user": [per_user["control"]],
        "free_delivery_assigned_users": [int(assigned["free_delivery"])],
        "free_delivery_night_orders": [int(night_by_group.get("free_delivery", 0))],
        "free_delivery_night_orders_per_assigned_user": [per_user["free_delivery"]],
        "lift_pct": [100.0 * (per_user["free_delivery"] / per_user["control"] - 1)],
    })
    return ans


# --------------------------------------------------------------------------
# Loading
# --------------------------------------------------------------------------
def find_data_dir() -> Path | None:
    env = os.environ.get("ZIPpto_DATA_DIR") or os.environ.get("ZIPPPTO_DATA_DIR")
    candidates = [Path(env)] if env else []
    candidates += [REPO / "data" / "raw",
                   REPO.parent / "dataset" / "extracted",
                   REPO.parent.parent / "dataset" / "extracted"]
    for c in candidates:
        if (c / "orders.csv").exists():
            return c
    return None


def load_tables(run_pipeline: bool = True):
    """Return (tables dict, source notes list)."""
    notes = []
    data_dir = find_data_dir()
    cleaned_pq = REPO / "outputs" / "cleaned_orders.parquet"
    refunds_pq = REPO / "outputs" / "refunds.parquet"

    if not cleaned_pq.exists() and run_pipeline:
        script = REPO / "scripts" / "run_pipeline.py"
        if script.exists():
            notes.append("cleaned parquet missing; running scripts/run_pipeline.py")
            proc = subprocess.run([sys.executable, str(script)], cwd=REPO,
                                  capture_output=True, text=True, timeout=1800)
            notes.append(f"pipeline exit={proc.returncode}")
            if proc.returncode != 0:
                notes.append("pipeline failed; tail: "
                             + (proc.stderr or proc.stdout)[-500:])

    raw = stores = assignment = None
    if data_dir is not None:
        raw = pd.read_csv(data_dir / "orders.csv", dtype=str, keep_default_na=False)
        stores = pd.read_csv(data_dir / "stores.csv", dtype=str, keep_default_na=False)
        stores["night_enabled"] = _as_bool(stores["night_enabled"])
        assignment = pd.read_csv(data_dir / "experiment_assignment.csv",
                                 dtype=str, keep_default_na=False)
        notes.append(f"raw CSVs: {data_dir}")
    else:
        notes.append("WARNING: raw CSVs not found (env ZIPpto_DATA_DIR, "
                     "data/raw, ../dataset/extracted, ../../dataset/extracted)")

    if cleaned_pq.exists():
        cleaned = pd.read_parquet(cleaned_pq)
        notes.append(f"cleaned_orders: {cleaned_pq} ({len(cleaned)} rows)")
        if refunds_pq.exists():
            refunds = pd.read_parquet(refunds_pq)
            notes.append(f"refunds: {refunds_pq} ({len(refunds)} rows)")
        elif raw is not None:
            _, refunds = build_fallback_cleaned(raw, assignment)
            notes.append("refunds.parquet missing; refunds derived from raw "
                         "fallback (flagged, not pipeline output)")
        else:
            raise SystemExit("refunds.parquet missing and no raw CSVs to derive it")
    elif raw is not None:
        cleaned, refunds = build_fallback_cleaned(raw, assignment)
        notes.append("ANALYST/PIPELINE OUTPUT NOT READY: no cleaned parquet; "
                     "using fallback cleaning in check_parity.py "
                     f"(cleaned {len(cleaned)} rows, refunds {len(refunds)} rows). "
                     "SQL-vs-pandas parity below does not validate the "
                     "production cleaning path.")
    else:
        raise SystemExit("no cleaned parquet and no raw CSVs; cannot run parity")

    def _ist_wall(series):
        """Timestamp -> naive IST wall time (accepts tz-aware parquet)."""
        s = pd.to_datetime(series)
        if getattr(s.dt, "tz", None) is not None:
            s = s.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        return s

    cleaned["ts_ist"] = _ist_wall(cleaned["ts_ist"])
    refunds["orig_ts_ist"] = _ist_wall(refunds["orig_ts_ist"])
    refunds["ts_ist"] = _ist_wall(refunds["ts_ist"])
    refunds["orig_is_night"] = _as_bool(refunds["orig_is_night"])

    raw_orders = None
    if raw is not None:
        raw_orders = pd.DataFrame({
            "order_id": raw["order_id"], "status": raw["status"],
            "customer_id": raw["customer_id"],
            "created_at_raw": raw["created_at"],
            "source_system": raw["source_system"],
            "is_test": _as_bool(raw["is_test"]),
        })
    tables = {"cleaned_orders": cleaned, "refunds": refunds,
              "raw_orders": raw_orders, "stores": stores,
              "experiment_assignment": assignment}
    return tables, notes


def run_sql_answers(tables) -> dict:
    con = duckdb.connect()
    con.execute("SET TimeZone='Asia/Kolkata'")
    for name, df in tables.items():
        if df is not None:
            con.register(name, df)
    out = {}
    for i in range(1, 13):
        q = f"q{i:02d}"
        sql = (REPO / "sql" / f"{q}.sql").read_text()
        out[q] = con.execute(sql).fetchdf()
    return out


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------
COUNT_HINTS = ("orders", "customers", "users", "rows", "rank", "store_nights")


def tolerance(col: str) -> float:
    if col.endswith("_pct"):
        return 0.01
    if "per_assigned_user" in col:
        return 1e-6
    if any(h in col for h in COUNT_HINTS) and not col.endswith(
            ("_gmv", "_cost", "_revenue", "_order")):
        return 0.0  # counts exact
    return 0.01  # money / per-order rupees


def compare(q: str, sql_df: pd.DataFrame, pd_df: pd.DataFrame):
    """Return (ok, detail). Key columns (city/segment) align row order."""
    problems = []
    if list(sql_df.columns) != list(pd_df.columns):
        problems.append(f"columns sql={list(sql_df.columns)} "
                        f"pandas={list(pd_df.columns)}")
        return False, "; ".join(problems)
    key = next((c for c in ["city", "segment"] if c in sql_df.columns), None)
    a, b = sql_df.copy(), pd_df.copy()
    if key:
        a = a.sort_values(key).reset_index(drop=True)
        b = b.sort_values(key).reset_index(drop=True)
    if len(a) != len(b):
        return False, f"row count sql={len(a)} pandas={len(b)}"
    max_diff = 0.0
    for col in a.columns:
        if col == key:
            if list(a[col].astype(str)) != list(b[col].astype(str)):
                problems.append(f"{col}: {list(a[col])} vs {list(b[col])}")
            continue
        diff = (pd.to_numeric(a[col]) - pd.to_numeric(b[col])).abs()
        max_diff = max(max_diff, float(diff.max()) if len(diff) else 0.0)
        tol = tolerance(col)
        if (diff > tol).any():
            problems.append(
                f"{col}: sql={list(a[col])} pandas={list(b[col])} tol={tol}")
    detail = f"max|diff|={max_diff:.6g}"
    if problems:
        detail += "; " + "; ".join(problems)
    return not problems, detail


def check_analyst_outputs(sql_answers) -> list[str]:
    """Compare exactly-keyed values in metrics.json / answer_table.csv."""
    lines = []
    metrics_path = REPO / "outputs" / "metrics.json"
    table_path = REPO / "outputs" / "answer_table.csv"
    if not metrics_path.exists() and not table_path.exists():
        lines.append("analyst outputs: outputs/metrics.json and "
                     "outputs/answer_table.csv NOT PRESENT -- parity is "
                     "SQL vs independent pandas recomputation only.")
        return lines
    flat = {}
    if metrics_path.exists():
        data = json.loads(metrics_path.read_text())

        def walk(obj, prefix=""):
            if isinstance(obj, dict):
                for k, v in obj.items():
                    walk(v, f"{prefix}_{k}" if prefix else str(k))
            elif isinstance(obj, (int, float)):
                flat[prefix.lower()] = float(obj)
        walk(data)
    if table_path.exists():
        tbl = pd.read_csv(table_path, dtype=str, keep_default_na=False)
        cols = {c.lower(): c for c in tbl.columns}
        if {"question", "column", "value"} <= set(cols):
            for _, row in tbl.iterrows():
                key = f"{row[cols['question']]}_{row[cols['column']]}".lower()
                try:
                    flat[key] = float(str(row[cols["value"]]).replace(",", ""))
                except ValueError:
                    pass
        elif {"question", "answer"} <= set(cols):
            lines.append(f"analyst answer_table.csv present ({len(tbl)} rows, "
                         "prose answers); numeric parity is via metrics.json "
                         "keys above, prose not parsed.")
        else:
            lines.append(f"analyst answer_table.csv present but columns "
                         f"{list(tbl.columns)} have no question/column/value "
                         "shape; values not auto-compared (WARN).")
    # Explicit mapping for the analyst's metrics.json "answers" keys.
    # (metrics path, question, row key value or None, SQL column)
    known = [
        ("answers.q1_delivered_orders_all_16_weeks", "q01", None, "delivered_orders"),
        ("answers.q3_orders_since_launch", "q03", None, "orders_since_launch"),
        ("answers.q3_night_orders_since_launch", "q03", None, "night_orders"),
        ("answers.q3_night_share_pct", "q03", None, "night_share_pct"),
        ("answers.q4_aov_night_inr", "q04", "night", "aov"),
        ("answers.q4_aov_day_inr", "q04", "day", "aov"),
        ("answers.q5_on_time_night_pct_le_promised", "q05", "night", "on_time_pct"),
        ("answers.q5_on_time_day_pct_le_promised", "q05", "day", "on_time_pct"),
        ("answers.q6_night_margin_per_order_inr", "q06", "night", "margin_per_order"),
        ("answers.q6_day_margin_per_order_inr", "q06", "day", "margin_per_order"),
        ("answers.q6_night_margin_refund_adjusted_per_order_inr", "q06", "night",
         "margin_per_order_refund_adjusted"),
        ("answers.q6_day_margin_refund_adjusted_per_order_inr", "q06", "day",
         "margin_per_order_refund_adjusted"),
        ("answers.q6_night_store_cost_total_inr", "q06", "night", "store_cost"),
        ("answers.q7_worst_city_margin_per_night_order_inr", "q07", None,
         "margin_per_night_order"),  # q07 row 0 is the worst city
        ("answers.q8_customers_with_1plus_night_orders", "q08", None, "night_customers"),
        ("answers.q8_customers_with_2plus_night_orders", "q08", None, "repeat_customers"),
        ("answers.q8_night_repeat_rate_pct_2plus_night_orders", "q08", None,
         "night_repeat_rate_pct"),
        ("answers.q9_refund_rate_night_pct", "q09", "night", "refund_rate_pct"),
        ("answers.q9_refund_rate_day_pct", "q09", "day", "refund_rate_pct"),
        ("answers.q9_refunded_gmv_night_inr", "q09", "night", "refunded_gmv"),
        ("answers.q9_refunded_gmv_day_inr", "q09", "day", "refunded_gmv"),
        ("answers.q10_duplicate_rows_headline_raw", "q10", None,
         "duplicate_rows_removed"),
        ("answers.q10_duplicate_rows_waterfall_step_after_test_removal", "q10", None,
         "waterfall_dedup_after_test_removal"),
        ("answers.q10_test_rows_removed_first", "q10", None, "test_rows"),
        ("answers.q11_raw_rows_utc_timestamps", "q11", None, "utc_timestamp_rows"),
        ("answers.q12.control.assigned_users", "q12", None, "control_assigned_users"),
        ("answers.q12.control.night_orders", "q12", None, "control_night_orders"),
        ("answers.q12.control.night_orders_per_assigned_user", "q12", None,
         "control_night_orders_per_assigned_user"),
        ("answers.q12.free_delivery.assigned_users", "q12", None,
         "free_delivery_assigned_users"),
        ("answers.q12.free_delivery.night_orders", "q12", None,
         "free_delivery_night_orders"),
        ("answers.q12.free_delivery.night_orders_per_assigned_user", "q12", None,
         "free_delivery_night_orders_per_assigned_user"),
        ("answers.q12.lift_pct_from_unrounded_means", "q12", None, "lift_pct"),
    ]
    # Per-city dicts: answers.q2_net_gmv_by_city_since_launch_inr.<City> etc.
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        known += [
            (f"answers.q2_net_gmv_by_city_since_launch_inr.{city}", "q02", city, "net_gmv"),
            (f"answers.q2_gross_gmv_by_city_since_launch_inr.{city}", "q02", city, "gmv"),
            (f"answers.q2_refunds_by_city_orig_attribution_inr.{city}", "q02", city, "refunds"),
            (f"answers.q7_night_margin_by_city.{city}.margin_per_night_order_inr",
             "q07", city, "margin_per_night_order"),
            (f"answers.q7_night_margin_by_city.{city}.night_orders",
             "q07", city, "night_orders"),
        ]
    matched = mismatched = 0
    if metrics_path.exists():
        data = json.loads(metrics_path.read_text())
        for path, q, row_key, col in known:
            node = data
            for part in path.split("."):
                if not isinstance(node, dict) or part not in node:
                    node = None
                    break
                node = node[part]
            if not isinstance(node, (int, float)):
                continue
            df = sql_answers[q]
            if row_key is None:
                sql_val = float(df[col].iloc[0])
            else:
                key_col = "city" if "city" in df.columns else "segment"
                sql_val = float(df[df[key_col] == row_key][col].iloc[0])
            matched += 1
            diff = abs(float(node) - sql_val)
            status = "PASS" if diff <= tolerance(col) else "FAIL"
            mismatched += status == "FAIL"
            lines.append(f"analyst {path}: {node} vs sql {sql_val} -> {status}")
    for q, df in sql_answers.items():
        if len(df) != 1:
            continue  # multi-row answers need row keys; not guessed
        for col in df.columns:
            for key in (f"{q}_{col}", f"{q[1:]}_{col}", f"question_{q[1:]}_{col}"):
                if key in flat:
                    matched += 1
                    diff = abs(flat[key] - float(df[col].iloc[0]))
                    status = "PASS" if diff <= tolerance(col) else "FAIL"
                    if status == "FAIL":
                        mismatched += 1
                    lines.append(f"analyst {key}: {flat[key]} vs sql "
                                 f"{float(df[col].iloc[0])} -> {status}")
                    break
    lines.append(f"analyst outputs: {matched} exactly-keyed values compared, "
                 f"{mismatched} mismatched; unkeyed values not guessed.")
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-pipeline", action="store_true",
                    help="do not run scripts/run_pipeline.py if parquet missing")
    args = ap.parse_args(argv)

    tables, notes = load_tables(run_pipeline=not args.no_pipeline)
    for n in notes:
        print(n)
    if tables["raw_orders"] is None or tables["stores"] is None \
            or tables["experiment_assignment"] is None:
        print("FAIL: raw_orders/stores/experiment_assignment unavailable; "
              "Q6/Q7/Q10/Q11/Q12 cannot run.")
        return 1

    sql_answers = run_sql_answers(tables)
    pd_answers = pandas_answers(tables["cleaned_orders"], tables["refunds"],
                                tables["raw_orders"], tables["stores"],
                                tables["experiment_assignment"])
    failures = 0
    for i in range(1, 13):
        q = f"q{i:02d}"
        ok, detail = compare(q, sql_answers[q], pd_answers[q])
        failures += 0 if ok else 1
        print(f"{q.upper()} {'PASS' if ok else 'FAIL'}  {detail}")
        print(sql_answers[q].to_string(index=False))
    for line in check_analyst_outputs(sql_answers):
        print(line)
        if line.endswith("-> FAIL"):
            failures += 1
    print(f"RESULT: {12 - failures if failures <= 12 else 0}/12 questions PASS"
          if failures == 0 else f"RESULT: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
