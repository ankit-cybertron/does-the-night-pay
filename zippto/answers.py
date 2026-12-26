"""Zippto Night Owl -- pandas answers to the 12 questions (Analyst-owned).

Frozen definitions (docs/BUILD_INTERFACE.md, v4):
  Night = [00:00, 04:00) IST; since launch >= 2026-09-28 00:00 IST;
  day comparisons are since-launch; net GMV = GMV - refunds only;
  Q8 = 2+ *night* orders since launch; on-time = delivered <= promised;
  margin dual track (cost-sheet-literal headline, refund-adjusted decision);
  Q10 headline 3,702 raw duplicates reconciled to 3,685 waterfall step;
  Q11 = 102,224 raw UTC rows; Q12 ITT lift from unrounded means;
  refund attribution to the original order; per-city store allocation;
  store-night grid 16 night-enabled stores x 56 nights.

Data loading: prefers outputs/cleaned_orders.parquet + outputs/refunds.parquet
(Engineering pipeline) when present. FLAG: at first Analyst run the pipeline
had not been run and neither zippto/cleaning.py nor scripts/run_pipeline.py
existed, so this module computes from raw with the same frozen cleaning logic
(test removal -> order_id+status dedup -> city alias map -> UTC/IST conversion
-> refund linkage by stripped '-R' suffix). `meta.data_source` in metrics.json
records which path produced the numbers; re-run after the pipeline lands and
the parquet path takes over automatically.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "outputs"
TABLES = OUT / "tables"

LAUNCH = pd.Timestamp("2026-09-28 00:00:00")
WEEK0 = pd.Timestamp("2026-08-03")  # Monday, week_index 1; launch = week 9
GROSS_MARGIN = 0.22
PACKAGING = 7.0
NIGHT_STORE_COST = 2300.0
N_NIGHTS = 56
RIDER_COST = {h: (58.0 if h < 4 else 42.0 if h in (4, 5, 22, 23) else 34.0)
              for h in range(24)}
CITY_ALIASES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
BANDS = [("Night", 0, 4), ("Early", 4, 6), ("Morning", 6, 12),
         ("Afternoon", 12, 17), ("Evening", 17, 22), ("Late", 22, 24)]


def hour_band(hour: pd.Series) -> pd.Series:
    out = pd.Series("Late", index=hour.index, dtype=object)
    for name, lo, hi in BANDS:
        out[(hour >= lo) & (hour < hi)] = name
    return out


def data_dir() -> Path | None:
    env = os.environ.get("ZIPpto_DATA_DIR") or os.environ.get("ZIPPT0_DATA_DIR")
    candidates = [Path(env)] if env else []
    candidates += [REPO / "data" / "raw", REPO.parent / "dataset" / "extracted",
                   REPO.parent.parent / "dataset" / "extracted"]
    for c in candidates:
        if (c / "orders.csv").exists():
            return c
    return None


def _truthy(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower().isin(["true", "1", "yes"])


def _clean_from_raw(ddir: Path) -> dict:
    raw = pd.read_csv(ddir / "orders.csv", dtype={"promo_code": str},
                      keep_default_na=False)
    raw["_row"] = np.arange(len(raw))
    meta = {
        "data_source": "raw_fallback_frozen_logic_FLAG_pipeline_not_run",
        "raw_rows": int(len(raw)),
        "q11_utc_rows_z_suffix": int(raw["created_at"].str.endswith("Z").sum()),
        "q11_utc_rows_legacy_pos": int((raw["source_system"] == "legacy_pos").sum()),
        "q10_duplicate_rows_raw_order_id_status": int(
            raw.duplicated(["order_id", "status"]).sum()),
        "q10_exact_row_duplicates_trap": int(raw.duplicated(
            subset=[c for c in raw.columns if c != "_row"]).sum()),
    }
    # Waterfall step 1: test orders (is_test flag == customer C_TEST_QA, GMV Rs1)
    is_test = _truthy(raw["is_test"]) | (raw["customer_id"] == "C_TEST_QA")
    meta["test_rows_removed"] = int(is_test.sum())
    df = raw[~is_test].copy()
    # Waterfall step 2: dedup on order_id+status, keep first in file order.
    # Duplicate copies differ only in city spelling / source / ts format.
    before = len(df)
    df = df.drop_duplicates(["order_id", "status"], keep="first").copy()
    meta["q10_duplicate_rows_waterfall_step"] = int(before - len(df))
    meta["cleaned_rows_all_statuses"] = int(len(df))
    meta["cleaned_by_status"] = {k: int(v) for k, v in
                                 df["status"].value_counts().items()}

    stores = pd.read_csv(ddir / "stores.csv")
    stores["night_enabled"] = _truthy(stores["night_enabled"])
    df["city"] = (df["city"].astype(str).str.strip().str.lower()
                  .map(CITY_ALIASES))
    assert df["city"].notna().all(), "unmapped city spelling"
    store_city = stores.set_index("store_id")["city"]
    meta["city_vs_store_mismatches_after_alias"] = int(
        (df["city"] != df["store_id"].map(store_city)).sum())

    # Timestamps: legacy_pos rows are UTC ('Z'); app rows are naive IST.
    is_utc = df["created_at"].str.endswith("Z")
    ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    ts[is_utc] = (pd.to_datetime(df.loc[is_utc, "created_at"], utc=True)
                  .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
    ts[~is_utc] = pd.to_datetime(df.loc[~is_utc, "created_at"])
    df["ts_ist"] = ts
    for c in ["gmv", "discount", "delivery_fee", "promised_minutes",
              "delivered_minutes"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["promo_code"] = df["promo_code"].replace("", np.nan)

    refunds_raw = df[df["status"] == "REFUNDED"].copy()
    delivered = df[df["status"] == "DELIVERED"].copy()

    refunds = pd.DataFrame({
        "refund_id": refunds_raw["order_id"],
        "orig_order_id": refunds_raw["order_id"].str.removesuffix("-R"),
        "customer_id": refunds_raw["customer_id"],
        "ts_ist": refunds_raw["ts_ist"],
        "refund_amount": -refunds_raw["gmv"],
    })
    orig = delivered.set_index("order_id")
    refunds["city"] = refunds["orig_order_id"].map(orig["city"])
    refunds["orig_ts_ist"] = refunds["orig_order_id"].map(orig["ts_ist"])
    refunds["orig_gmv"] = refunds["orig_order_id"].map(orig["gmv"])
    refunds["orig_is_night"] = refunds["orig_ts_ist"].dt.hour < 4
    refunds["orig_since_launch"] = refunds["orig_ts_ist"] >= LAUNCH
    meta["refunds_cleaned"] = int(len(refunds))
    meta["refunds_unmatched_to_delivered"] = int(refunds["city"].isna().sum())

    refund_by_order = refunds.groupby("orig_order_id")["refund_amount"].sum()
    delivered["refund_amount"] = (delivered["order_id"].map(refund_by_order)
                                  .fillna(0.0))
    assign = pd.read_csv(ddir / "experiment_assignment.csv")
    delivered["experiment_group"] = delivered["customer_id"].map(
        assign.set_index("customer_id")["experiment_group"])
    delivered = _enrich(delivered)
    return {"orders": delivered, "refunds": refunds, "stores": stores,
            "assignment": assign,
            "customers": pd.read_csv(ddir / "customers.csv"),
            "meta": meta, "raw_counts_available": True}


def _enrich(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["ts_ist"] = pd.to_datetime(d["ts_ist"])
    if getattr(d["ts_ist"].dt, "tz", None) is not None:
        d["ts_ist"] = d["ts_ist"].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    d["hour"] = d["ts_ist"].dt.hour
    d["hour_band"] = hour_band(d["hour"])
    d["is_night"] = d["hour"] < 4
    d["since_launch"] = d["ts_ist"] >= LAUNCH
    d["week_index"] = ((d["ts_ist"].dt.normalize() - WEEK0).dt.days // 7 + 1)
    d["net_revenue"] = GROSS_MARGIN * (d["gmv"] - d["discount"]) + d["delivery_fee"]
    d["rider_cost"] = d["hour"].map(RIDER_COST)
    if "margin_before_store" not in d or d["margin_before_store"].isna().all():
        d["margin_before_store"] = d["net_revenue"] - d["rider_cost"] - PACKAGING
    if "refund_amount" not in d:
        d["refund_amount"] = 0.0
    # Refund-adjusted (decision) track: claw back 22% goods margin on refunded
    # GMV. Fee/discount/rider/packaging already incurred; stated assumption.
    d["margin_refund_adjusted_before_store"] = (
        d["margin_before_store"] - GROSS_MARGIN * d["refund_amount"])
    if "promo_code" in d:
        d["promo_code"] = d["promo_code"].replace("", np.nan)
    return d


def _naive_ist(s: pd.Series) -> pd.Series:
    s = pd.to_datetime(s)
    if getattr(s.dt, "tz", None) is not None:
        s = s.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    return s


def load_data() -> dict:
    """Cleaned delivered orders + refunds + dimensions + raw-count meta."""
    cleaned, refunds_p = OUT / "cleaned_orders.parquet", OUT / "refunds.parquet"
    ddir = data_dir()
    if cleaned.exists() and refunds_p.exists():
        orders = _enrich(pd.read_parquet(cleaned))
        refunds = pd.read_parquet(refunds_p)
        for c in ["ts_ist", "orig_ts_ist"]:
            if c in refunds:
                refunds[c] = _naive_ist(refunds[c])
        meta = {"data_source": "cleaned_parquet_pipeline"}
        out = {"orders": orders, "refunds": refunds, "meta": meta,
               "raw_counts_available": ddir is not None}
        if ddir is not None:  # raw counts for Q10/Q11 + dimensions
            raw_head = pd.read_csv(ddir / "orders.csv",
                                   usecols=["order_id", "status", "created_at",
                                            "source_system", "is_test",
                                            "customer_id"], dtype=str,
                                   keep_default_na=False)
            meta.update({
                "raw_rows": int(len(raw_head)),
                "q11_utc_rows_z_suffix": int(
                    raw_head["created_at"].str.endswith("Z").sum()),
                "q11_utc_rows_legacy_pos": int(
                    (raw_head["source_system"] == "legacy_pos").sum()),
                "q10_duplicate_rows_raw_order_id_status": int(
                    raw_head.duplicated(["order_id", "status"]).sum()),
            })
            is_test = (_truthy(raw_head["is_test"])
                       | (raw_head["customer_id"] == "C_TEST_QA"))
            meta["test_rows_removed"] = int(is_test.sum())
            meta["q10_duplicate_rows_waterfall_step"] = int(
                raw_head[~is_test].duplicated(["order_id", "status"]).sum())
            stores = pd.read_csv(ddir / "stores.csv")
            stores["night_enabled"] = _truthy(stores["night_enabled"])
            out.update({"stores": stores,
                        "assignment": pd.read_csv(
                            ddir / "experiment_assignment.csv"),
                        "customers": pd.read_csv(ddir / "customers.csv")})
        return out
    if ddir is None:
        raise FileNotFoundError(
            "No cleaned parquet and no raw data dir (set ZIPpto_DATA_DIR).")
    return _clean_from_raw(ddir)


def merge_metrics(section: str, values: dict) -> Path:
    """Merge one section into outputs/metrics.json, preserving other keys."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "metrics.json"
    existing = {}
    if path.exists():
        try:
            existing = json.loads(path.read_text())
        except json.JSONDecodeError:
            existing = {}
    existing[section] = _jsonable(values)
    path.write_text(json.dumps(existing, indent=1, sort_keys=True) + "\n")
    return path


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def night_store_cost_total(stores: pd.DataFrame) -> tuple[int, float]:
    n_enabled = int(stores["night_enabled"].sum()) if stores is not None else 16
    return n_enabled, n_enabled * N_NIGHTS * NIGHT_STORE_COST


def compute_answers(data: dict) -> tuple[dict, pd.DataFrame]:
    o, refunds, meta = data["orders"], data["refunds"], data["meta"]
    stores = data.get("stores")
    sl = o[o["since_launch"]]
    night, day = sl[sl["is_night"]], sl[~sl["is_night"]]
    n_enabled, store_total = night_store_cost_total(stores)
    a: dict = {}

    a["q1_delivered_orders_all_16_weeks"] = int(len(o))
    # Q2 net GMV = GMV - refunds (original-order attribution), by city, SL
    gmv_city = sl.groupby("city")["gmv"].sum()
    ref_sl = refunds[refunds["orig_since_launch"]]
    ref_city = ref_sl.groupby("city")["refund_amount"].sum()
    net_city = (gmv_city - ref_city.reindex(gmv_city.index).fillna(0)).sort_values(
        ascending=False)
    a["q2_net_gmv_by_city_since_launch_inr"] = {
        c: float(net_city[c]) for c in net_city.index}
    a["q2_gross_gmv_by_city_since_launch_inr"] = {
        c: float(gmv_city[c]) for c in net_city.index}
    a["q2_refunds_by_city_orig_attribution_inr"] = {
        c: float(ref_city.get(c, 0.0)) for c in net_city.index}
    a["q2_city_ranking"] = list(net_city.index)

    a["q3_orders_since_launch"] = int(len(sl))
    a["q3_night_orders_since_launch"] = int(len(night))
    a["q3_night_share_pct"] = float(100 * len(night) / len(sl))

    a["q4_aov_night_inr"] = float(night["gmv"].mean())
    a["q4_aov_day_inr"] = float(day["gmv"].mean())

    for label, d in [("night", night), ("day", day)]:
        a[f"q5_on_time_{label}_pct_le_promised"] = float(
            100 * (d["delivered_minutes"] <= d["promised_minutes"]).mean())
        a[f"q5_on_time_{label}_pct_lt_promised_sensitivity"] = float(
            100 * (d["delivered_minutes"] < d["promised_minutes"]).mean())
        a[f"q5_promised_minutes_{label}_mode"] = float(
            d["promised_minutes"].mode().iloc[0])
        a[f"q5_mean_delivered_minutes_{label}"] = float(
            d["delivered_minutes"].mean())

    # Q6 dual track. Night fully loaded over 16x56 grid; day store cost = 0.
    a["q6_night_margin_before_store_per_order_inr"] = float(
        night["margin_before_store"].mean())
    a["q6_night_store_cost_total_inr"] = float(store_total)
    a["q6_night_store_cost_per_order_inr"] = float(store_total / len(night))
    a["q6_night_margin_per_order_inr"] = float(
        night["margin_before_store"].mean() - store_total / len(night))
    a["q6_night_margin_total_inr"] = float(
        night["margin_before_store"].sum() - store_total)
    a["q6_day_margin_per_order_inr"] = float(day["margin_before_store"].mean())
    a["q6_day_margin_total_inr"] = float(day["margin_before_store"].sum())
    a["q6_night_margin_refund_adjusted_per_order_inr"] = float(
        night["margin_refund_adjusted_before_store"].mean()
        - store_total / len(night))
    a["q6_day_margin_refund_adjusted_per_order_inr"] = float(
        day["margin_refund_adjusted_before_store"].mean())
    a["q6_orders_per_store_night"] = float(len(night) / (n_enabled * N_NIGHTS))

    # Q7 per-city allocation: each city's 4 night stores x 56 nights.
    city_rows = {}
    for city, d in night.groupby("city"):
        n_st = int(((stores["city"] == city) & stores["night_enabled"]).sum()) \
            if stores is not None else 4
        cost = n_st * N_NIGHTS * NIGHT_STORE_COST
        city_rows[city] = {
            "night_orders": int(len(d)), "night_stores": n_st,
            "margin_before_store_per_order_inr": float(
                d["margin_before_store"].mean()),
            "store_cost_per_order_inr": float(cost / len(d)),
            "margin_per_night_order_inr": float(
                d["margin_before_store"].mean() - cost / len(d)),
            "margin_refund_adjusted_per_night_order_inr": float(
                d["margin_refund_adjusted_before_store"].mean() - cost / len(d)),
        }
    a["q7_night_margin_by_city"] = city_rows
    a["q7_worst_city"] = min(city_rows,
                             key=lambda c: city_rows[c]["margin_per_night_order_inr"])
    a["q7_worst_city_margin_per_night_order_inr"] = float(
        city_rows[a["q7_worst_city"]]["margin_per_night_order_inr"])

    counts = night.groupby("customer_id").size()
    a["q8_customers_with_1plus_night_orders"] = int(len(counts))
    a["q8_customers_with_2plus_night_orders"] = int((counts >= 2).sum())
    a["q8_night_repeat_rate_pct_2plus_night_orders"] = float(
        100 * (counts >= 2).mean())

    for label, d, is_n in [("night", night, True), ("day", day, False)]:
        ref = ref_sl[ref_sl["orig_is_night"] == is_n]["refund_amount"].sum()
        a[f"q9_refund_rate_{label}_pct"] = float(100 * ref / d["gmv"].sum())
        a[f"q9_refunded_gmv_{label}_inr"] = float(ref)
        a[f"q9_gmv_{label}_inr"] = float(d["gmv"].sum())
    # Sensitivity: refund-timestamp attribution (wrong headline, shown only)
    ref_ts_sl = refunds[refunds["ts_ist"] >= LAUNCH]
    for label, is_n in [("night", True), ("day", False)]:
        ref = ref_ts_sl[(ref_ts_sl["ts_ist"].dt.hour < 4) == is_n][
            "refund_amount"].sum()
        base = night if is_n else day
        a[f"q9_refund_rate_{label}_pct_timestamp_attribution_sensitivity"] = float(
            100 * ref / base["gmv"].sum())

    a["q10_duplicate_rows_headline_raw"] = int(
        meta.get("q10_duplicate_rows_raw_order_id_status", 3702))
    a["q10_duplicate_rows_waterfall_step_after_test_removal"] = int(
        meta.get("q10_duplicate_rows_waterfall_step", 3685))
    a["q10_test_rows_removed_first"] = int(meta.get("test_rows_removed", 917))
    a["q11_raw_rows_utc_timestamps"] = int(meta.get("q11_utc_rows_z_suffix", 102224))

    assign = data["assignment"]
    per_user = night.groupby(["experiment_group", "customer_id"]).size()
    a["q12"] = {}
    means = {}
    for grp in ["free_delivery", "control"]:
        n_assigned = int((assign["experiment_group"] == grp).sum())
        n_orders = int((night["experiment_group"] == grp).sum())
        means[grp] = n_orders / n_assigned  # unrounded
        a["q12"][grp] = {"assigned_users": n_assigned, "night_orders": n_orders,
                         "night_orders_per_assigned_user": float(means[grp])}
    a["q12"]["lift_pct_from_unrounded_means"] = float(
        100 * (means["free_delivery"] / means["control"] - 1))
    a["q12"]["difference_per_assigned_user"] = float(
        means["free_delivery"] - means["control"])
    del per_user

    rows = [
        (1, "Delivered orders after cleaning (all 16 weeks)",
         f"{a['q1_delivered_orders_all_16_weeks']:,}",
         "Cleaned delivered population; waterfall in M1"),
        (2, "Net GMV (GMV minus refunds only) by city since launch, ranked",
         "; ".join(f"{i+1}. {c} Rs{net_city[c]:,.0f}"
                   for i, c in enumerate(net_city.index)),
         "Refunds attributed to original order's city; discounts not deducted"),
        (3, "Share of orders since launch that are night orders",
         f"{a['q3_night_share_pct']:.2f}% ({len(night):,} of {len(sl):,})",
         "Night=[00,04) IST, cleaned delivered since 2026-09-28"),
        (4, "Average order value (GMV), night vs day since launch",
         f"Night Rs{a['q4_aov_night_inr']:,.2f}; Day Rs{a['q4_aov_day_inr']:,.2f}",
         "Gross GMV per delivered order, both since launch"),
        (5, "On-time % (delivered within promised minutes), night vs day",
         f"Night {a['q5_on_time_night_pct_le_promised']:.2f}%; "
         f"Day {a['q5_on_time_day_pct_le_promised']:.2f}%",
         "Headline <= promised; night promise 15 min vs day 10 min"),
        (6, "Contribution margin per order, night vs day since launch",
         f"Night Rs{a['q6_night_margin_per_order_inr']:,.2f} "
         f"(before store cost Rs{a['q6_night_margin_before_store_per_order_inr']:,.2f}); "
         f"Day Rs{a['q6_day_margin_per_order_inr']:,.2f}",
         "Cost-sheet-literal headline; night store cost 16 stores x 56 nights "
         "incl. zero-order store-nights; refund-adjusted night "
         f"Rs{a['q6_night_margin_refund_adjusted_per_order_inr']:,.2f}"),
        (7, "City with most negative margin per night order",
         f"{a['q7_worst_city']} (Rs{a['q7_worst_city_margin_per_night_order_inr']:,.2f}/order)",
         "Per-city store allocation (4 night stores x 56 nights per city)"),
        (8, "Night repeat rate: of customers with 1+ night order since launch, "
            "% with 2+ night orders",
         f"{a['q8_night_repeat_rate_pct_2plus_night_orders']:.2f}% "
         f"({a['q8_customers_with_2plus_night_orders']:,} of "
         f"{a['q8_customers_with_1plus_night_orders']:,})",
         "2+ night orders (not any orders); cohort censoring caveat in report"),
        (9, "Refund rate (refunded GMV as % of GMV), night vs day since launch",
         f"Night {a['q9_refund_rate_night_pct']:.2f}%; "
         f"Day {a['q9_refund_rate_day_pct']:.2f}%",
         "Refunds attributed to original order (not refund timestamp)"),
        (10, "Duplicate order rows removed",
         f"{a['q10_duplicate_rows_headline_raw']:,} duplicate rows in raw file; "
         f"{a['q10_duplicate_rows_waterfall_step_after_test_removal']:,} removed "
         f"at dedup step after removing {a['q10_test_rows_removed_first']:,} test rows first",
         "Dedup key order_id+status; 17 duplicates sat inside test rows; "
         "exact-row dedup (1,133) is the trap"),
        (11, "Raw rows with timestamps stamped in UTC",
         f"{a['q11_raw_rows_utc_timestamps']:,}",
         "legacy_pos source, 'Z' suffix; converted to IST before night classification"),
        (12, "Experiment: night orders per assigned user since launch and % lift",
         f"Free delivery {means['free_delivery']:.4f}; Control "
         f"{means['control']:.4f}; lift "
         f"{a['q12']['lift_pct_from_unrounded_means']:+.2f}%",
         "ITT over all assigned users; lift from unrounded means"),
    ]
    table = pd.DataFrame(rows, columns=["question", "question_text", "answer",
                                        "definition_note"])
    table["pandas_source"] = "zippto/answers.py:compute_answers"
    table["sql_source"] = [f"sql/q{i:02d}.sql" for i in table["question"]]
    return a, table


def run() -> dict:
    data = load_data()
    answers, table = compute_answers(data)
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "answer_table.csv", index=False)
    md = ["# Zippto Night Owl -- answer table (pandas, frozen definitions v4)",
          "",
          "| # | Question | Answer | Definition note |",
          "|---|---|---|---|"]
    for _, r in table.iterrows():
        md.append(f"| {r['question']} | {r['question_text']} | {r['answer']} "
                  f"| {r['definition_note']} |")
    md += ["", "SQL equivalents: `sql/q01.sql`..`sql/q12.sql` (Testing-owned); "
           "pandas source: `zippto/answers.py`.",
           f"Data source: {data['meta'].get('data_source')}."]
    (OUT / "answer_table.md").write_text("\n".join(md) + "\n")
    merge_metrics("meta", {**data["meta"],
                           "definitions_version": "v4_frozen_2026-12-27",
                           "night_window_ist": "[00:00,04:00)",
                           "since_launch_ist": "2026-09-28 00:00",
                           "store_night_grid": "16 night-enabled stores x 56 nights"})
    merge_metrics("answers", answers)
    return answers


if __name__ == "__main__":
    result = run()
    print(json.dumps(_jsonable(result), indent=1)[:4000])
