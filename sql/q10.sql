-- Q10. How many duplicate order rows were removed? (raw profile question)
-- Duplicate = same (order_id, status) appearing again in the RAW file.
-- Headline counts duplicates in the raw file as received; the cleaning
-- waterfall removes test orders first, so its dedup step is smaller by the
-- duplicates sitting inside test rows. Both numbers are returned so the
-- headline reconciles to the waterfall. Exact-row duplicates are a trap
-- (copies differ in city spelling / timestamp format) and are not used.
-- Answer shape: 1 row, from raw_orders (see sql/README.md).
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) - COUNT(DISTINCT (order_id, status))
        AS duplicate_rows_removed,
    CAST(SUM(CASE WHEN is_test THEN 1 ELSE 0 END) AS BIGINT) AS test_rows,
    CAST(SUM(CASE WHEN NOT is_test THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN NOT is_test THEN (order_id, status) END) AS BIGINT)
        AS waterfall_dedup_after_test_removal,
    CAST((COUNT(*) - COUNT(DISTINCT (order_id, status)))
        - (SUM(CASE WHEN NOT is_test THEN 1 ELSE 0 END)
           - COUNT(DISTINCT CASE WHEN NOT is_test THEN (order_id, status) END)) AS BIGINT)
        AS duplicates_inside_test_rows
FROM raw_orders;
