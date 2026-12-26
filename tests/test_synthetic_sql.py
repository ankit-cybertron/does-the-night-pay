"""Synthetic-fixture tests: all 12 SQL queries + pandas parity, hand-computed.

Fixture (see module data below): 4 night orders + 2 day orders since launch
+ 1 pre-launch order; Alpha has a second night-enabled store (A2) with zero
orders all 56 nights, so Q6/Q7 only pass if the store-night grid really
charges zero-order store-nights. Expectations are computed by hand in the
assertions, never copied from the code under test.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_parity import compare, pandas_answers, run_sql_answers  # noqa: E402


def _tables():
    cleaned = pd.DataFrame([
        # order, cust, store, city, ts, gmv, disc, fee, prom, deliv, refund
        ("O1", "C1", "A1", "Alpha", "2026-09-28 00:00", 1000, 0, 25, 15, 15, 0),
        ("O2", "C1", "A1", "Alpha", "2026-09-28 03:59", 500, 100, 25, 15, 20, 100),
        ("O3", "C3", "B1", "Beta", "2026-10-01 01:00", 2000, 0, 0, 15, 10, 0),
        ("O4", "C4", "B1", "Beta", "2026-10-02 02:00", 1000, 0, 0, 15, 10, 0),
        ("O5", "C2", "A1", "Alpha", "2026-09-28 04:00", 600, 0, 15, 10, 10, 0),
        ("O6", "C2", "B1", "Beta", "2026-09-29 12:00", 400, 0, 15, 10, 11, 40),
        ("O7", "C1", "A1", "Alpha", "2026-09-27 23:00", 999, 0, 15, 10, 9, 0),
    ], columns=["order_id", "customer_id", "store_id", "city", "ts_ist",
                "gmv", "discount", "delivery_fee", "promised_minutes",
                "delivered_minutes", "refund_amount"])
    cleaned["ts_ist"] = pd.to_datetime(cleaned["ts_ist"])
    refunds = pd.DataFrame([
        ("O2-R", "O2", "C1", "Alpha", "2026-09-28 09:59",
         "2026-09-28 03:59", True, True, 100.0, 500.0),
        ("O6-R", "O6", "C2", "Beta", "2026-09-29 18:00",
         "2026-09-29 12:00", False, True, 40.0, 400.0),
    ], columns=["refund_id", "orig_order_id", "customer_id", "city", "ts_ist",
                "orig_ts_ist", "orig_is_night", "orig_since_launch",
                "refund_amount", "orig_gmv"])
    refunds["ts_ist"] = pd.to_datetime(refunds["ts_ist"])
    refunds["orig_ts_ist"] = pd.to_datetime(refunds["orig_ts_ist"])
    raw_orders = pd.DataFrame([
        ("O1", "DELIVERED", "C1", "2026-09-28 00:00:00", "app", False),
        ("O1", "DELIVERED", "C1", "2026-09-27T18:30:00Z", "legacy_pos", False),
        ("O2", "DELIVERED", "C1", "2026-09-28 03:59:00", "app", False),
        ("T1", "DELIVERED", "C_TEST_QA", "2026-09-28 01:00:00", "app", True),
        ("T1", "DELIVERED", "C_TEST_QA", "2026-09-28 01:00:00", "app", True),
        ("O9-R", "REFUNDED", "C3", "2026-10-01T01:00:00Z", "legacy_pos", False),
    ], columns=["order_id", "status", "customer_id", "created_at_raw",
                "source_system", "is_test"])
    stores = pd.DataFrame([
        ("A1", "Alpha", True), ("A2", "Alpha", True),   # A2: zero orders
        ("B1", "Beta", True), ("B2", "Beta", False),
    ], columns=["store_id", "city", "night_enabled"])
    assignment = pd.DataFrame([
        ("C1", "control"), ("C2", "control"),
        ("C3", "free_delivery"), ("C4", "free_delivery"),
    ], columns=["customer_id", "experiment_group"])
    return {"cleaned_orders": cleaned, "refunds": refunds,
            "raw_orders": raw_orders, "stores": stores,
            "experiment_assignment": assignment}


TABLES = _tables()
SQL = run_sql_answers(TABLES)


def _row(df, key_col, key):
    return df[df[key_col] == key].iloc[0]


def test_q01_all_weeks_count():
    assert SQL["q01"].iloc[0]["delivered_orders"] == 7  # incl. pre-launch O7


def test_q02_net_gmv_refunds_only_ranked():
    beta, alpha = _row(SQL["q02"], "city", "Beta"), _row(SQL["q02"], "city", "Alpha")
    assert (beta["orders"], beta["gmv"], beta["refunds"], beta["net_gmv"],
            beta["rank"]) == (3, 3400, 40, 3360, 1)
    # Alpha discount (100 on O2) must NOT reduce net GMV: 2100 - 100 refund.
    assert (alpha["orders"], alpha["net_gmv"], alpha["rank"]) == (3, 2000, 2)


def test_q03_q04_night_share_and_aov():
    q3 = SQL["q03"].iloc[0]
    assert (q3["orders_since_launch"], q3["night_orders"]) == (6, 4)
    assert abs(q3["night_share_pct"] - 100 * 4 / 6) < 1e-9
    night, day = _row(SQL["q04"], "segment", "night"), _row(SQL["q04"], "segment", "day")
    assert (night["aov"], day["aov"]) == (4500 / 4, 1000 / 2)  # O5 at 04:00 is day


def test_q05_on_time_le_headline():
    night, day = _row(SQL["q05"], "segment", "night"), _row(SQL["q05"], "segment", "day")
    assert night["on_time_pct"] == 75.0          # O1 exactly at promise counts
    assert night["on_time_pct_strict_lt_sensitivity"] == 50.0
    assert day["on_time_pct"] == 50.0


def test_q06_margin_with_zero_order_store_nights():
    night, day = _row(SQL["q06"], "segment", "night"), _row(SQL["q06"], "segment", "day")
    # Grid: 3 night-enabled stores x 56 nights (incl. zero-order A2).
    assert night["store_nights"] == 168
    assert night["store_cost"] == 168 * 2300
    # Night: net rev 245+113+440+220=1018, rider 4x58, packaging 4x7.
    assert night["contribution"] == 1018 - 232 - 28 - 168 * 2300
    assert night["margin_per_order"] == night["contribution"] / 4
    assert abs(night["margin_per_order_refund_adjusted"]
               - (night["contribution"] - 0.22 * 100) / 4) < 1e-9
    # Day: net rev 147+103=250, rider 42 (04:00) + 34 (12:00), no store cost.
    assert (day["store_cost"], day["contribution"], day["margin_per_order"]) \
        == (0, 250 - 76 - 14, 80.0)


def test_q07_per_city_allocation_worst_first():
    alpha, beta = _row(SQL["q07"], "city", "Alpha"), _row(SQL["q07"], "city", "Beta")
    assert alpha["store_nights"] == 112 and beta["store_nights"] == 56
    assert alpha["margin_per_night_order"] == (358 - 116 - 14 - 112 * 2300) / 2
    assert beta["margin_per_night_order"] == (660 - 116 - 14 - 56 * 2300) / 2
    assert SQL["q07"].iloc[0]["city"] == "Alpha" and alpha["rank"] == 1


def test_q08_repeat_is_night_orders_only():
    q8 = SQL["q08"].iloc[0]
    # Night customers C1 (2), C3 (1), C4 (1). C2's day orders do not count.
    assert (q8["night_customers"], q8["repeat_customers"]) == (3, 1)
    assert abs(q8["night_repeat_rate_pct"] - 100 / 3) < 1e-9


def test_q09_refund_rate_original_attribution():
    night, day = _row(SQL["q09"], "segment", "night"), _row(SQL["q09"], "segment", "day")
    # O2's refund timestamp is 09:59 (day) but it belongs to the night segment.
    assert abs(night["refund_rate_pct"] - 100 * 100 / 4500) < 1e-9
    assert day["refund_rate_pct"] == 100 * 40 / 1000


def test_q10_dedup_headline_reconciles_to_waterfall():
    q10 = SQL["q10"].iloc[0]
    assert (q10["raw_rows"], q10["duplicate_rows_removed"], q10["test_rows"],
            q10["waterfall_dedup_after_test_removal"],
            q10["duplicates_inside_test_rows"]) == (6, 2, 2, 1, 1)


def test_q11_utc_rows():
    q11 = SQL["q11"].iloc[0]
    assert (q11["utc_timestamp_rows"], q11["utc_legacy_pos_rows"],
            q11["utc_non_legacy_rows"]) == (2, 2, 0)


def test_q12_assigned_denominator():
    q12 = SQL["q12"].iloc[0]
    assert (q12["control_assigned_users"], q12["control_night_orders"]) == (2, 2)
    assert (q12["free_delivery_assigned_users"],
            q12["free_delivery_night_orders"]) == (2, 2)
    assert q12["control_night_orders_per_assigned_user"] == 1.0
    assert q12["lift_pct"] == 0.0


def test_sql_matches_pandas_on_fixture():
    pd_ans = pandas_answers(TABLES["cleaned_orders"], TABLES["refunds"],
                            TABLES["raw_orders"], TABLES["stores"],
                            TABLES["experiment_assignment"])
    for q in sorted(SQL):
        ok, detail = compare(q, SQL[q], pd_ans[q])
        assert ok, f"{q}: {detail}"
