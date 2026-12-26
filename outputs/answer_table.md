# Zippto Night Owl -- answer table (pandas, frozen definitions v4)

| # | Question | Answer | Definition note |
|---|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | 316,981 | Cleaned delivered population; waterfall in M1 |
| 2 | Net GMV (GMV minus refunds only) by city since launch, ranked | 1. Bengaluru Rs32,123,772; 2. Mumbai Rs29,164,027; 3. Gurugram Rs17,017,373; 4. Hyderabad Rs16,815,853 | Refunds attributed to original order's city; discounts not deducted |
| 3 | Share of orders since launch that are night orders | 16.89% (29,343 of 173,726) | Night=[00,04) IST, cleaned delivered since 2026-09-28 |
| 4 | Average order value (GMV), night vs day since launch | Night Rs475.08; Day Rs575.30 | Gross GMV per delivered order, both since launch |
| 5 | On-time % (delivered within promised minutes), night vs day | Night 80.31%; Day 66.58% | Headline <= promised; night promise 15 min vs day 10 min |
| 6 | Contribution margin per order, night vs day since launch | Night Rs-21.52 (before store cost Rs48.71); Day Rs97.17 | Cost-sheet-literal headline; night store cost 16 stores x 56 nights incl. zero-order store-nights; refund-adjusted night Rs-24.36 |
| 7 | City with most negative margin per night order | Hyderabad (Rs-52.14/order) | Per-city store allocation (4 night stores x 56 nights per city) |
| 8 | Night repeat rate: of customers with 1+ night order since launch, % with 2+ night orders | 85.72% (7,687 of 8,968) | 2+ night orders (not any orders); cohort censoring caveat in report |
| 9 | Refund rate (refunded GMV as % of GMV), night vs day since launch | Night 2.72%; Day 1.81% | Refunds attributed to original order (not refund timestamp) |
| 10 | Duplicate order rows removed | 3,702 duplicate rows in raw file; 3,685 removed at dedup step after removing 917 test rows first | Dedup key order_id+status; 17 duplicates sat inside test rows; exact-row dedup (1,133) is the trap |
| 11 | Raw rows with timestamps stamped in UTC | 102,224 | legacy_pos source, 'Z' suffix; converted to IST before night classification |
| 12 | Experiment: night orders per assigned user since launch and % lift | Free delivery 0.7467; Control 0.6501; lift +14.85% | ITT over all assigned users; lift from unrounded means |

SQL equivalents: `sql/q01.sql`..`sql/q12.sql` (Testing-owned); pandas source: `zippto/answers.py`.
Data source: cleaned_parquet_pipeline.
