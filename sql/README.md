# SQL answers — table contract and answer shapes

`q01.sql` … `q12.sql` are hand-written DuckDB queries, one per business
question. They are the SQL implementation of the frozen definitions;
`scripts/check_parity.py` recomputes every answer independently in pandas
and compares (counts exact, money ₹0.01, percentages 0.01pp,
per-assigned-user rates 1e-6). `tests/test_definitions.py` machine-checks
that the constants below still appear literally in the SQL.

## Frozen definitions (restated literally in the SQL)

- **Night** = placed hour IST `< 4`, i.e. `[00:00, 04:00)` IST. Day is
  everything else. Queries derive this from `ts_ist`, not from the
  precomputed `is_night` flag, so SQL independently checks the flag.
- **Since launch** = `ts_ist >= TIMESTAMP '2026-09-28 00:00:00'`.
  Day comparisons are also since launch (Q4/Q5/Q6/Q9); Q1 is all 16 weeks.
- **Net GMV** (Q2) = GMV − refunds **only** (discounts are not subtracted).
- **Refund attribution**: to the original order (city, night/day, launch
  window via `orig_*` fields on `refunds`), not the refund timestamp.
- **Q8 repeat** = 2+ **night** orders since launch.
- **Margin** (Q6/Q7): net revenue `0.22 * (gmv - discount) + delivery_fee`
  − rider cost by placed hour IST (0–3: 58, 4–5: 42, 6–21: 34, 22–23: 42)
  − packaging `7`/order − night store cost. Headline is cost-sheet-literal;
  a refund-adjusted variant (gross margin `0.22` reversed on refunded GMV)
  is returned alongside, clearly named.
- **Store-night grid**: night-enabled stores × 56 nights
  (`2026-09-28` … `2026-11-22`) × `2300`. On the real data that is
  16 × 56 = **896 store-nights**, ₹2,060,800. The grid is built from the
  `stores` table crossed with the date series, so store-nights with zero
  orders still carry their ₹2,300. Q7 allocates per city (each city's own
  night-enabled stores × 56 × 2300); day store cost is 0 as specified.
- **On-time** (Q5) headline is `delivered_minutes <= promised_minutes`;
  strict `<` is a labelled sensitivity column.
- **Q12** denominator is all assigned users (ITT), including users with
  zero night orders; lift is from unrounded per-user means.
- **Hour bands** (dashboard/margin views, one definition everywhere):
  Night `[00,04)`, Early `[04,06)`, Morning `[06,12)`, Afternoon `[12,17)`,
  Evening `[17,22)`, Late `[22,24)` — a partition of 24h, tested in
  `tests/test_boundaries.py`.

## Table contract (views registered by `scripts/check_parity.py`)

| View | Source | Columns the SQL relies on |
|---|---|---|
| `cleaned_orders` | `outputs/cleaned_orders.parquet` (pipeline), else fallback cleaning in `check_parity.py` | `order_id, customer_id, store_id, rider_id, city, ts_ist` (timestamp, IST wall time), `hour, hour_band, is_night, since_launch, week_index, status, gmv, discount, delivery_fee, promo_code, promised_minutes, delivered_minutes, experiment_group, net_revenue, margin_before_store, refund_amount` (linked, ≥ 0), `margin_refund_adjusted_before_store`. **Delivered orders only**, deduplicated, test orders removed, city canonicalised. |
| `refunds` | `outputs/refunds.parquet`, else fallback | `refund_id, orig_order_id` (refund id with `-R` suffix stripped), `customer_id, city` (original order's city), `ts_ist` (refund time), `orig_ts_ist, orig_is_night` (boolean), `orig_since_launch, refund_amount` (≥ 0), `orig_gmv`. |
| `raw_orders` | raw `orders.csv`, profile projection | `order_id, status, customer_id, created_at_raw` (original string, `Z` suffix preserved), `source_system, is_test` (boolean). Q10/Q11 read only this table. |
| `stores` | raw `stores.csv` | `store_id, city, night_enabled` (boolean). Builds the Q6/Q7 store-night grid. |
| `experiment_assignment` | raw `experiment_assignment.csv` | `customer_id, experiment_group` (`control` / `free_delivery`). Q12 denominator. |

Raw CSVs are located via env `ZIPpto_DATA_DIR`, else `data/raw/`, else
`../dataset/extracted/`, else `../../dataset/extracted/`. If
`cleaned_orders.parquet` is missing and `scripts/run_pipeline.py` exists,
`check_parity.py` runs it first (skip with `--no-pipeline`); if the parquet
is still unavailable it falls back to its own documented cleaning and says
so loudly — parity then validates SQL-vs-pandas, not the production
cleaning path. Tz-aware `ts_ist` in parquet is normalised to naive IST
wall time on load. When `outputs/metrics.json` is present, parity also
compares 52 analyst values via an explicit key mapping in
`check_parity.py` (prose in `answer_table.csv` is not parsed).

## Answer shapes

| Query | Rows | Columns (headline first) |
|---|---|---|
| q01 | 1 | `delivered_orders` |
| q02 | 1/city, net GMV desc | `city, orders, gmv, refunds, net_gmv, rank` |
| q03 | 1 | `orders_since_launch, night_orders, night_share_pct` |
| q04 | night, day | `segment, orders, gmv, aov` |
| q05 | night, day | `segment, orders, on_time_orders, on_time_pct, on_time_pct_strict_lt_sensitivity` |
| q06 | night, day | `segment, orders, net_revenue, rider_cost, packaging_cost, store_cost, store_nights, contribution, margin_per_order, margin_per_order_refund_adjusted` |
| q07 | 1/city, worst first | `city, night_orders, store_nights, store_cost, contribution_before_store, contribution, margin_per_night_order, margin_per_night_order_refund_adjusted, rank` (rank 1 = most negative = the answer) |
| q08 | 1 | `night_customers, repeat_customers, night_repeat_rate_pct` |
| q09 | night, day | `segment, orders, gmv, refunded_gmv, refund_rate_pct` |
| q10 | 1 | `raw_rows, duplicate_rows_removed` (headline, raw file), `test_rows, waterfall_dedup_after_test_removal, duplicates_inside_test_rows` (reconciliation) |
| q11 | 1 | `raw_rows, utc_timestamp_rows, utc_share_pct, utc_legacy_pos_rows, utc_non_legacy_rows` |
| q12 | 1 wide | `control_assigned_users, control_night_orders, control_night_orders_per_assigned_user, free_delivery_assigned_users, free_delivery_night_orders, free_delivery_night_orders_per_assigned_user, lift_pct` |

## Running

```bash
.venv/bin/python scripts/check_parity.py          # SQL vs pandas (+ analyst outputs if present)
.venv/bin/python tests/run_tests.py               # synthetic fixture tests (pytest-compatible)
.venv/bin/python -m pytest tests/                 # if pytest is installed
```
