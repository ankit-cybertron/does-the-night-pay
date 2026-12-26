"""Cleaning layer for Zippto Night Owl (Engineering-owned).

Fixed-order waterfall contract (do not reorder; Q10/Q11 are captured on raw
before any row is dropped):

    raw -> drop test orders -> dedup on (order_id, status) -> cleaned
    cleaned splits into delivered (analysis population) / cancelled / refunded

Frozen definitions (BUILD_INTERFACE.md v4): night = [00:00, 04:00) IST,
since launch >= 2026-09-28 00:00 IST, week_index 1..16 from 2026-08-03
(launch weeks are 9..16). If definitions.yaml / zippto/config.py appear
(Architect-owned) their values override the defaults below; absent them the
defaults here match the interface exactly.

Money: net_revenue = 0.22 * (gmv - discount) + delivery_fee (fee actually
collected, never a list fee). margin_before_store subtracts rider cost by
placed hour IST and packaging; night store cost is an aggregate on the
store-night grid, never a per-order column. margin_refund_adjusted_before_store
additionally claws back the 22% goods margin on the linked refund amount
(the refund-adjusted decision track; headline margin stays cost-sheet-literal).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
IST = "Asia/Kolkata"

# 13 raw spellings -> 4 canonical cities (keyed on strip+lower).
CITY_ALIASES = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
HOUR_BANDS = [  # (label, start_hour_inclusive, end_hour_exclusive); partitions 24h
    ("Night", 0, 4), ("Early", 4, 6), ("Morning", 6, 12),
    ("Afternoon", 12, 17), ("Evening", 17, 22), ("Late", 22, 24),
]
DELIVERED_COLUMNS = [
    "order_id", "customer_id", "store_id", "rider_id", "city", "ts_ist",
    "hour", "hour_band", "is_night", "since_launch", "week_index", "status",
    "gmv", "discount", "delivery_fee", "promo_code", "promised_minutes",
    "delivered_minutes", "experiment_group", "net_revenue",
    "margin_before_store", "refund_amount", "margin_refund_adjusted_before_store",
]
REFUND_COLUMNS = [
    "refund_id", "orig_order_id", "customer_id", "city", "ts_ist",
    "orig_ts_ist", "orig_is_night", "orig_since_launch", "refund_amount",
    "orig_gmv",
]


@dataclass(frozen=True)
class Definitions:
    launch_ts: str = "2026-09-28 00:00:00"          # IST, inclusive
    week_anchor: str = "2026-08-03"                  # Monday, week_index 1
    night_start_hour: int = 0
    night_end_hour: int = 4                          # exclusive: [00, 04)
    gross_margin_rate: float = 0.22
    packaging_cost: float = 7.0
    night_store_cost: float = 2300.0                 # per night-enabled store-night
    rider_cost_by_hour: tuple = (                    # placed hour IST, hours 0..23
        58, 58, 58, 58, 42, 42, 34, 34, 34, 34, 34, 34,
        34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 42, 42,
    )
    n_nights: int = 56                               # 8 weeks since launch
    source: str = "defaults (BUILD_INTERFACE v4)"


def load_definitions(repo_root: Path = REPO_ROOT) -> Definitions:
    """Defaults, overridden by definitions.yaml / zippto/config.py if present."""
    # Explicit mapping from the Architect-owned config constants (which read
    # definitions.yaml). No generic name matching: e.g. config's
    # RIDER_COST_BY_HOUR is a {hour: cost} dict, and tuple(dict) would
    # silently yield the hours 0..23 instead of the costs.
    try:
        from zippto import config as cfg

        rider = cfg.RIDER_COST_BY_HOUR
        if isinstance(rider, dict):
            rider = tuple(float(rider[h]) for h in range(24))
        else:
            rider = tuple(float(x) for x in rider)
        if len(rider) != 24:
            raise ValueError(f"rider_cost_by_hour has {len(rider)} entries, want 24")
        return Definitions(
            launch_ts=cfg.LAUNCH_TS.strftime("%Y-%m-%d %H:%M:%S"),
            week_anchor=cfg.DATA_START_DATE.isoformat(),
            night_start_hour=int(cfg.NIGHT_START_HOUR),
            night_end_hour=int(cfg.NIGHT_END_HOUR),
            gross_margin_rate=float(cfg.GROSS_MARGIN_RATE),
            packaging_cost=float(cfg.PACKAGING_COST_INR),
            night_store_cost=float(cfg.NIGHT_STORE_COST_INR),
            rider_cost_by_hour=rider,
            n_nights=int(cfg.GRID_NIGHTS),
            source="definitions.yaml via zippto/config.py",
        )
    except Exception:
        return Definitions()  # config absent/broken: interface defaults hold


def resolve_data_dir(explicit: str | Path | None = None,
                     repo_root: Path = REPO_ROOT) -> Path:
    """ZIPpto_DATA_DIR env > data/raw > ../dataset/extracted > ../../dataset/extracted."""
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get("ZIPpto_DATA_DIR"):
        candidates.append(Path(os.environ["ZIPpto_DATA_DIR"]))
    candidates += [repo_root / "data" / "raw",
                   repo_root.parent / "dataset" / "extracted",
                   repo_root.parent.parent / "dataset" / "extracted"]
    for cand in candidates:
        if (cand / "orders.csv").exists():
            return cand
    raise FileNotFoundError(
        "orders.csv not found; tried: " + ", ".join(str(c) for c in candidates))


def hour_band(hour: pd.Series) -> pd.Series:
    band = pd.Series("Late", index=hour.index, dtype=object)
    for label, lo, hi in HOUR_BANDS:
        band[(hour >= lo) & (hour < hi)] = label
    return band


def parse_ts_ist(raw: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """legacy_pos / Z-suffix rows are UTC; app rows are naive IST.

    Returns (tz-aware IST timestamps, is_utc mask). Fails loud if the two
    UTC markers ever disagree, instead of silently picking one.
    """
    is_utc = raw["source_system"].eq("legacy_pos")
    has_z = raw["created_at"].astype(str).str.endswith("Z")
    if not is_utc.equals(has_z):
        raise ValueError(
            f"source_system=legacy_pos vs Z-suffix disagree on "
            f"{int((is_utc != has_z).sum())} rows; refusing to guess timezone")
    ts = pd.Series(pd.NaT, index=raw.index, dtype=f"datetime64[ns, {IST}]")
    if is_utc.any():
        ts.loc[is_utc] = (pd.to_datetime(raw.loc[is_utc, "created_at"], utc=True)
                          .dt.tz_convert(IST))
    if (~is_utc).any():
        ts.loc[~is_utc] = (pd.to_datetime(raw.loc[~is_utc, "created_at"])
                           .dt.tz_localize(IST))
    if ts.isna().any():
        raise ValueError(f"{int(ts.isna().sum())} timestamps failed to parse")
    return ts, is_utc


def profile_raw(raw: pd.DataFrame) -> dict:
    """Raw-file profile. Q10/Q11 live here: they are raw counts, pre-cleaning."""
    dup_mask = raw.duplicated(["order_id", "status"], keep="first")
    return {
        "raw_rows": int(len(raw)),
        "raw_status_counts": {k: int(v) for k, v in
                              raw["status"].value_counts().sort_index().items()},
        "q10_duplicate_rows_raw": int(dup_mask.sum()),
        "q10_duplicates_by_status": {k: int(v) for k, v in
                                     raw.loc[dup_mask, "status"]
                                     .value_counts().sort_index().items()},
        "exact_duplicate_rows_raw": int(raw.duplicated().sum()),
        "q11_utc_rows_raw": int(raw["source_system"].eq("legacy_pos").sum()),
        "utc_z_suffix_rows_raw": int(
            raw["created_at"].astype(str).str.endswith("Z").sum()),
        "source_system_counts": {k: int(v) for k, v in
                                 raw["source_system"].value_counts().items()},
        "city_spellings_raw": sorted(raw["city"].astype(str).unique().tolist()),
        "city_spelling_count_raw": int(raw["city"].nunique()),
        "test_rows_raw": int(_is_test(raw).sum()),
    }


def _is_test(df: pd.DataFrame) -> pd.Series:
    flag = df["is_test"].astype(str).str.strip().str.lower().isin(["true", "1"])
    return flag | df["customer_id"].eq("C_TEST_QA")


@dataclass
class CleanResult:
    delivered: pd.DataFrame
    refunds: pd.DataFrame
    ledger: dict = field(default_factory=dict)      # waterfall + checks
    dq_rows: list = field(default_factory=list)     # data-quality table rows


def clean(data_dir: Path, defs: Definitions | None = None) -> CleanResult:
    defs = defs or load_definitions()
    raw = pd.read_csv(data_dir / "orders.csv", low_memory=False)
    stores = pd.read_csv(data_dir / "stores.csv")
    assignment = pd.read_csv(data_dir / "experiment_assignment.csv")
    # Cost files, when present, must agree with the frozen definitions.
    _check_cost_files(data_dir, defs)

    profile = profile_raw(raw)
    ledger: dict = {"profile": profile, "definitions_source": defs.source}
    dq: list[dict] = []

    def dq_row(issue, affected, fix, before, after):
        dq.append({"issue": issue, "rows_affected": int(affected), "fix": fix,
                   "before": before, "after": after})

    # --- waterfall step 1: test orders out first ---------------------------
    test_mask = _is_test(raw)
    ledger["waterfall"] = {"raw_rows": int(len(raw)),
                           "test_rows_removed": int(test_mask.sum())}
    dq_row("Test orders (is_test flag / QA test account, GMV Rs 1)", test_mask.sum(),
           "Removed first in waterfall", f"{len(raw)} raw rows",
           f"{len(raw) - int(test_mask.sum())} rows")
    df = raw.loc[~test_mask].copy()

    # --- waterfall step 2: dedup on (order_id, status) ---------------------
    # Copies of one order can differ in source/city spelling/timestamp format
    # (app IST vs legacy_pos UTC of the same instant), so exact-row dedup
    # undercounts. Keeper: prefer the app copy, then first occurrence.
    df["_src_rank"] = np.where(df["source_system"].eq("app"), 0, 1)
    df["_orig_order"] = np.arange(len(df))
    df = df.sort_values(["_src_rank", "_orig_order"], kind="mergesort")
    dup_mask = df.duplicated(["order_id", "status"], keep="first")
    ledger["waterfall"]["duplicate_rows_removed"] = int(dup_mask.sum())
    ledger["q10_reconciliation"] = {
        "headline_raw_duplicates": profile["q10_duplicate_rows_raw"],
        "removed_in_waterfall_after_test_drop": int(dup_mask.sum()),
        "duplicates_inside_test_rows": int(
            profile["q10_duplicate_rows_raw"] - int(dup_mask.sum())),
    }
    dq_row("Duplicate order rows (same order id + status; copies differ in "
           "source/city spelling/timestamp format)", dup_mask.sum(),
           "Dedup on (order id, status), app copy kept; exact-row dedup "
           f"would remove only {profile['exact_duplicate_rows_raw']} raw",
           f"{profile['q10_duplicate_rows_raw']} duplicate rows in raw file (Q10)",
           f"{int(dup_mask.sum())} removed after test drop; 0 duplicates remain")
    df = df.loc[~dup_mask].drop(columns=["_src_rank", "_orig_order"]).copy()
    ledger["waterfall"]["cleaned_rows"] = int(len(df))
    ledger["waterfall"]["cleaned_status_counts"] = {
        k: int(v) for k, v in df["status"].value_counts().sort_index().items()}

    # --- city normalisation, validated against the stores dimension --------
    raw_spellings = df["city"].astype(str)
    df["city"] = raw_spellings.str.strip().str.lower().map(CITY_ALIASES)
    if df["city"].isna().any():
        bad = sorted(raw_spellings[df["city"].isna()].unique().tolist())
        raise ValueError(f"unmapped city spellings (fail loud): {bad}")
    store_city = stores.set_index("store_id")["city"]
    expected_city = df["store_id"].map(store_city)
    if expected_city.isna().any():
        raise ValueError("order store_id missing from stores dimension: "
                         f"{sorted(df.loc[expected_city.isna(), 'store_id'].unique())}")
    city_mismatch = int((df["city"] != expected_city).sum())
    ledger["city"] = {
        "spellings_raw": profile["city_spelling_count_raw"],
        "canonical_cities": sorted(df["city"].unique().tolist()),
        "rows_with_noncanonical_spelling": int(
            (raw_spellings != df["city"]).sum()),
        "store_city_mismatches_after_mapping": city_mismatch,
    }
    if city_mismatch:
        raise ValueError(f"{city_mismatch} rows disagree with store city after mapping")
    dq_row("City spellings (13 variants: Bangalore/BLR/Bombay/Gurgaon/Hyd, "
           "case and trailing spaces)", ledger["city"]["rows_with_noncanonical_spelling"],
           "Explicit alias map 13 -> 4, validated against stores dimension",
           "13 spellings", "4 cities; 0 mismatches vs store city")

    # --- timestamps: UTC legacy_pos/Z -> IST -------------------------------
    df["ts_ist"], is_utc = parse_ts_ist(df)
    ledger["timestamps"] = {
        "utc_rows_raw_q11": profile["q11_utc_rows_raw"],
        "utc_rows_cleaned": int(is_utc.sum()),
        "ist_rows_cleaned": int((~is_utc).sum()),
    }
    dq_row("Mixed UTC/IST timestamps (legacy_pos rows carry Z-suffix UTC; "
           "app rows naive IST)", profile["q11_utc_rows_raw"],
           "Parse legacy_pos as UTC, convert to Asia/Kolkata; app as IST",
           f"{profile['q11_utc_rows_raw']} raw rows in UTC (Q11)",
           "All timestamps IST-aware; night window applied in IST")

    # --- derived time fields ------------------------------------------------
    launch = pd.Timestamp(defs.launch_ts, tz=IST)
    anchor = pd.Timestamp(defs.week_anchor, tz=IST)
    df["hour"] = df["ts_ist"].dt.hour.astype(int)
    df["hour_band"] = hour_band(df["hour"])
    df["is_night"] = (df["hour"] >= defs.night_start_hour) & \
                     (df["hour"] < defs.night_end_hour)
    df["since_launch"] = df["ts_ist"] >= launch
    df["week_index"] = ((df["ts_ist"] - anchor).dt.days // 7 + 1).astype(int)
    ledger["canaries"] = {
        "pre_launch_night_delivered": int(
            ((df["status"] == "DELIVERED") & df["is_night"]
             & ~df["since_launch"]).sum()),
        "week_index_min": int(df["week_index"].min()),
        "week_index_max": int(df["week_index"].max()),
    }

    for col in ("gmv", "discount", "delivery_fee", "promised_minutes",
                "delivered_minutes"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["promo_code"] = df["promo_code"].fillna("").astype(str)

    delivered = df[df["status"] == "DELIVERED"].copy()
    refund_rows = df[df["status"] == "REFUNDED"].copy()
    cancelled_n = int((df["status"] == "CANCELLED").sum())
    dq_row("Cancelled orders in file", cancelled_n,
           "Excluded from delivered analysis population; counted in waterfall",
           f"{profile['raw_status_counts'].get('CANCELLED', 0)} raw cancelled",
           f"{cancelled_n} cleaned cancelled, 0 in delivered table")

    # --- refunds: negative -R rows linked to the original order ------------
    refunds, refund_ledger = _build_refunds(refund_rows, delivered)
    ledger["refunds"] = refund_ledger
    dq_row("Refunds as separate negative rows (status REFUNDED, id = "
           "original + '-R', negative GMV)", len(refund_rows),
           "Strip '-R', link to original delivered order; attribute to "
           "original order's city/night/since-launch",
           f"{profile['raw_status_counts'].get('REFUNDED', 0)} raw refund rows; "
           "literal id join matches 0",
           f"{len(refunds)} cleaned refunds, "
           f"{refund_ledger['linked_to_delivered']} linked to a delivered order")

    # --- delivered economics -------------------------------------------------
    group_map = assignment.set_index("customer_id")["experiment_group"]
    delivered["experiment_group"] = delivered["customer_id"].map(group_map)
    ledger["experiment"] = {
        "assigned_users": int(len(assignment)),
        "group_counts": {k: int(v) for k, v in
                         assignment["experiment_group"].value_counts().items()},
        "delivered_orders_without_group": int(
            delivered["experiment_group"].isna().sum()),
    }
    rider_cost = delivered["hour"].map(
        dict(enumerate(defs.rider_cost_by_hour))).astype(float)
    delivered["net_revenue"] = (defs.gross_margin_rate
                                * (delivered["gmv"] - delivered["discount"])
                                + delivered["delivery_fee"])
    delivered["margin_before_store"] = (delivered["net_revenue"] - rider_cost
                                        - defs.packaging_cost)
    linked = refunds.groupby("orig_order_id")["refund_amount"].sum()
    delivered["refund_amount"] = (delivered["order_id"].map(linked)
                                  .fillna(0.0).astype(float))
    delivered["margin_refund_adjusted_before_store"] = (
        delivered["margin_before_store"]
        - defs.gross_margin_rate * delivered["refund_amount"])
    delivered = (delivered.sort_values(["ts_ist", "order_id"], kind="mergesort")
                 .reset_index(drop=True)[DELIVERED_COLUMNS])
    refunds = (refunds.sort_values(["orig_ts_ist", "refund_id"], kind="mergesort")
               .reset_index(drop=True)[REFUND_COLUMNS])
    ledger["delivered_rows"] = int(len(delivered))
    ledger["refund_rows"] = int(len(refunds))
    return CleanResult(delivered=delivered, refunds=refunds,
                       ledger=ledger, dq_rows=dq)


def _build_refunds(refund_rows: pd.DataFrame,
                   delivered: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    orig = delivered.set_index("order_id")
    out = pd.DataFrame({
        "refund_id": refund_rows["order_id"].values,
        "orig_order_id": refund_rows["order_id"].str.removesuffix("-R").values,
        "customer_id": refund_rows["customer_id"].values,
        "ts_ist": refund_rows["ts_ist"].reset_index(drop=True),
        "refund_amount": (-refund_rows["gmv"]).astype(float).values,
    })
    out["city"] = out["orig_order_id"].map(orig["city"])
    out["orig_ts_ist"] = out["orig_order_id"].map(orig["ts_ist"])
    out["orig_is_night"] = out["orig_order_id"].map(orig["is_night"])
    out["orig_since_launch"] = out["orig_order_id"].map(orig["since_launch"])
    out["orig_gmv"] = out["orig_order_id"].map(orig["gmv"])
    linked = int(out["orig_ts_ist"].notna().sum())
    if (out["refund_amount"] < 0).any():
        raise ValueError("refund rows with positive GMV after sign flip")
    ledger = {
        "cleaned_refund_rows": int(len(out)),
        "linked_to_delivered": linked,
        "unlinked": int(len(out) - linked),
        "refund_amount_total": round(float(out["refund_amount"].sum()), 2),
        "attribution": "original order (city/night/since-launch from original)",
    }
    return out, ledger


def _check_cost_files(data_dir: Path, defs: Definitions) -> None:
    sheet = data_dir / "cost_sheet.json"
    if sheet.exists():
        costs = json.loads(sheet.read_text())
        checks = [
            ("gross_margin_on_goods", defs.gross_margin_rate),
            ("packaging_cost_per_order", defs.packaging_cost),
            ("night_store_cost_per_store_per_night_inr", defs.night_store_cost),
        ]
        for key, expected in checks:
            if key in costs and abs(float(costs[key]) - expected) > 1e-9:
                raise ValueError(f"cost_sheet.json {key}={costs[key]} disagrees "
                                 f"with frozen definition {expected}")
    rider = data_dir / "cost_rider_by_hour.csv"
    if rider.exists():
        table = pd.read_csv(rider).sort_values("hour")
        got = tuple(table["rider_cost_per_order"].astype(float))
        if got != tuple(float(x) for x in defs.rider_cost_by_hour):
            raise ValueError("cost_rider_by_hour.csv disagrees with frozen "
                             f"rider costs: {got}")
