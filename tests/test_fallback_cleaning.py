"""Fallback-cleaning fixture: planted mess, hand-computed expectations.

Covers: UTC->IST at the launch boundary, duplicate (order_id, status) with
different city spelling/timestamp format, city alias, test-order drop,
cancelled exclusion, and refund linkage by stripping the '-R' suffix.
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_parity import build_fallback_cleaned  # noqa: E402

COLS = ["order_id", "customer_id", "store_id", "rider_id", "city",
        "created_at", "source_system", "status", "gmv", "discount",
        "delivery_fee", "promo_code", "promised_minutes",
        "delivered_minutes", "is_test"]


def _fixture():
    raw = pd.DataFrame([
        # 18:30Z == 00:00 IST 28 Sep: night, since launch. City alias Bombay.
        ("O100", "C1", "SMUM00", "R1", "Bombay", "2026-09-27T18:30:00Z",
         "legacy_pos", "DELIVERED", "1000", "0", "25", "", "15", "10", "False"),
        # Same (order_id, status), different spelling/format: duplicate.
        ("O100", "C1", "SMUM00", "R1", "Mumbai", "2026-09-28 00:00:00",
         "app", "DELIVERED", "1000", "0", "25", "", "15", "10", "False"),
        # 04:00 IST: day boundary.
        ("O101", "C2", "SMUM00", "R1", "mumbai", "2026-09-28 04:00:00",
         "app", "DELIVERED", "500", "0", "15", "", "10", "9", "False"),
        # Refund: negative row, id = original + '-R', +6h timestamp.
        ("O100-R", "C1", "SMUM00", "R1", "Mumbai", "2026-09-28 06:00:00",
         "app", "REFUNDED", "-250", "0", "0", "", "15", "", "False"),
        ("T1", "C_TEST_QA", "SMUM00", "R1", "Mumbai", "2026-09-28 01:00:00",
         "app", "DELIVERED", "1", "0", "0", "", "15", "1", "True"),
        ("O102", "C2", "SMUM00", "R1", "Mumbai", "2026-09-28 02:00:00",
         "app", "CANCELLED", "700", "0", "15", "", "15", "", "False"),
    ], columns=COLS)
    assignment = pd.DataFrame([("C1", "control"), ("C2", "free_delivery")],
                              columns=["customer_id", "experiment_group"])
    return build_fallback_cleaned(raw, assignment)


def test_waterfall_and_dedup():
    cleaned, refunds = _fixture()
    assert sorted(cleaned["order_id"]) == ["O100", "O101"]  # test/cancelled/dup out
    assert len(refunds) == 1


def test_timezone_city_and_flags():
    cleaned, _ = _fixture()
    o100 = cleaned[cleaned["order_id"] == "O100"].iloc[0]
    assert o100["ts_ist"] == pd.Timestamp("2026-09-28 00:00:00")
    assert o100["city"] == "Mumbai" and o100["hour_band"] == "Night"
    assert bool(o100["is_night"]) and bool(o100["since_launch"])
    o101 = cleaned[cleaned["order_id"] == "O101"].iloc[0]
    assert not bool(o101["is_night"]) and o101["hour_band"] == "Early"


def test_refund_dash_r_linkage():
    cleaned, refunds = _fixture()
    r = refunds.iloc[0]
    assert r["refund_id"] == "O100-R" and r["orig_order_id"] == "O100"
    assert r["refund_amount"] == 250.0 and r["city"] == "Mumbai"
    assert bool(r["orig_is_night"]) and bool(r["orig_since_launch"])
    o100 = cleaned[cleaned["order_id"] == "O100"].iloc[0]
    assert o100["refund_amount"] == 250.0
    # Margin before store: 0.22*1000 + 25 - 58 rider - 7 packaging = 180.
    assert o100["margin_before_store"] == 180.0
    assert abs(o100["margin_refund_adjusted_before_store"]
               - (180.0 - 0.22 * 250)) < 1e-9
