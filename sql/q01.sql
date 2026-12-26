-- Q1. How many delivered orders are there after cleaning (all 16 weeks)?
-- Population: cleaned_orders is delivered-only by contract (see sql/README.md),
-- so this is a plain count over all weeks -- no since-launch filter here.
-- Answer shape: 1 row x 1 column.
SELECT
    COUNT(*) AS delivered_orders
FROM cleaned_orders;
