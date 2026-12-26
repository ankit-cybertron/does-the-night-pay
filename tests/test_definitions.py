"""Definitions coverage: SQL constants must match the frozen definitions.

If a definition changes, this test is supposed to fail until the SQL, the
pandas recomputation and sql/README.md are changed together.
"""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SQL = {f"q{i:02d}": (REPO / "sql" / f"q{i:02d}.sql").read_text()
       for i in range(1, 13)}


def test_all_twelve_queries_exist_and_are_single_statements():
    assert len(SQL) == 12
    for name, sql in SQL.items():
        body = "\n".join(l for l in sql.splitlines()
                         if not l.strip().startswith("--"))
        assert body.strip().upper().startswith(("SELECT", "WITH")), name
        assert body.strip().endswith(";"), name
        assert body.count(";") == 1, name
        assert "SELECT *" not in body.upper(), name


def test_since_launch_constant_everywhere_it_applies():
    for name in ["q02", "q03", "q04", "q05", "q06", "q07", "q08", "q09", "q12"]:
        assert "2026-09-28" in SQL[name], name
    # Q1 is all 16 weeks; Q10/Q11 are raw-profile questions.
    for name in ["q01", "q10", "q11"]:
        assert "2026-09-28" not in SQL[name], name


def test_night_is_hour_lt_4_derived_from_ts():
    for name in ["q03", "q04", "q05", "q06", "q07", "q08", "q12"]:
        assert "EXTRACT(HOUR FROM" in SQL[name] and "< 4" in SQL[name], name


def test_margin_constants():
    for name in ["q06", "q07"]:
        sql = SQL[name]
        assert "0.22 * (gmv - discount) + delivery_fee" in sql, name
        assert "2300" in sql, name            # per store-night
        assert "2026-11-22" in sql, name      # 56th night of the grid
        assert "night_enabled" in sql, name   # grid, incl. zero-order nights
    assert "58.0" in SQL["q06"] and "42.0" in SQL["q06"] \
        and "34.0" in SQL["q06"]             # rider steps
    assert "7.0" in SQL["q06"] and "7.0" in SQL["q07"]  # packaging


def test_question_specific_definitions():
    # Q2/Q9: refunds attributed to the original order.
    assert "orig_ts_ist" in SQL["q02"] and "orig_ts_ist" in SQL["q09"]
    assert "orig_is_night" in SQL["q09"]
    # Q5: headline <=, strict < only as labelled sensitivity.
    assert "delivered_minutes <= promised_minutes" in SQL["q05"]
    assert "on_time_pct_strict_lt_sensitivity" in SQL["q05"]
    # Q8: repeat = 2+ night orders.
    assert "night_orders >= 2" in SQL["q08"]
    # Q10: dedup key is (order_id, status) on raw; Q11: Z suffix on raw.
    assert "(order_id, status)" in SQL["q10"] and "raw_orders" in SQL["q10"]
    assert "LIKE '%Z'" in SQL["q11"] and "raw_orders" in SQL["q11"]
    # Q12: assigned-user denominator, both groups named.
    assert "experiment_assignment" in SQL["q12"]
    assert "'free_delivery'" in SQL["q12"] and "'control'" in SQL["q12"]
    assert "lift_pct" in SQL["q12"]
