-- Q11. How many raw rows have timestamps stamped in UTC? (raw profile)
-- UTC rows carry a 'Z' suffix on created_at_raw (and come from legacy_pos;
-- the cross-check columns prove the 1:1). Those instants must be converted
-- to IST (+5:30) before any night/day classification.
-- Answer shape: 1 row, from raw_orders (see sql/README.md).
SELECT
    COUNT(*) AS raw_rows,
    CAST(SUM(CASE WHEN created_at_raw LIKE '%Z' THEN 1 ELSE 0 END) AS BIGINT) AS utc_timestamp_rows,
    100.0 * SUM(CASE WHEN created_at_raw LIKE '%Z' THEN 1 ELSE 0 END) / COUNT(*)
        AS utc_share_pct,
    CAST(SUM(CASE WHEN created_at_raw LIKE '%Z' AND source_system = 'legacy_pos'
             THEN 1 ELSE 0 END) AS BIGINT) AS utc_legacy_pos_rows,
    CAST(SUM(CASE WHEN created_at_raw LIKE '%Z' AND source_system <> 'legacy_pos'
             THEN 1 ELSE 0 END) AS BIGINT) AS utc_non_legacy_rows
FROM raw_orders;
