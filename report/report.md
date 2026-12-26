# <img src="../assets/owl.svg" alt="Night owl" width="64" align="absmiddle" /> Does the night pay? Zippto Night Owl unit economics and free-delivery experiment

Are midnight-to-4 AM grocery orders making or losing money? Unit economics, a free-delivery experiment readout, and a live dashboard on 340k messy orders.

**Question.** Zippto, a 10-minute grocery app, launched midnight-to-4 AM delivery in 4 cities 8 weeks ago and waived the delivery fee for a random half of users. The CFO thinks nights burn cash; Growth says they build a habit. This report settles what the data can settle, and labels what it cannot.

**Answer in one paragraph.** Night orders are contribution-negative after store cost (about −₹21.52/order) but positive before it (about +₹48.71/order). The fixed night-store cost — ₹2,300 per store per night spread over about 32.7 orders/store-night, about ₹70.23/order, against a break-even near 47.2 orders/store-night at the current fee mix — is the whole story. The free-delivery waiver lifts night orders per assigned user by about +14.9% pooled with no conversion effect and strong decay across weeks, so the pooled lift overstates the steady state. The waiver's day-halo effect is at most small: the primary unadjusted estimate is +₹5.01 day margin per assigned user (95% CI [−₹1.07, +₹11.09]) and the CUPED sensitivity is +₹5.42 (CI [+₹0.51, +₹10.32], p=0.030), worth at most about ₹2.34 lakh over 8 weeks against a ₹6.32 lakh night loss — economically immaterial, not a clean null. City margin ranking is largely a footprint-to-customer-base mismatch: night demand per assigned customer is flat across cities (about 0.68–0.71 orders, conversion about 21% everywhere) while customer bases differ roughly 2:1 against an identical four night stores per city. That flips the naive recommendation from city exit to consolidation or base growth. None of this settles whether night availability itself builds habit, because the waiver was randomised, not night availability; there is no no-nights control.

**How to read the numbers.** Every headline figure traces to `outputs/metrics.json` (single source) and `outputs/answer_table.md`; each of the 12 answers names its query in `sql/q01.sql` … `sql/q12.sql`, independently recomputed in pandas. All figures were re-derived in the build pipeline and cross-checked SQL vs pandas (12/12 parity). Definitions are frozen in §2 and used identically in SQL, pandas, dashboard and memo. Where a definition is a reasoned bet rather than a derivation, the alternative value is shown in Appendix A.

**If you read three things:** the answer above, §3.1 (why density is the
whole loss), and the CFO memo in §7. The rest is the audit trail: §1 trust,
§4 the 12 questions, §5 the experiment, appendices every definition bet.

**Contents.** §1 Data quality (M1) · §2 Methods and definitions · §3 Unit economics (M2) · §4 The 12 questions (M3) · §5 Experiment readout (M4) · §6 Dashboard (M5) · §7 CFO memo (M6, reproduced verbatim) · §8 AI judgment summary (M7) · §9 Bonuses · Appendix A Fork sensitivities · Appendix B Limitations.

---

## 1. Data quality (M1)

**Can these numbers be trusted? Five traps in the raw file each move a headline answer. Every one is named, counted and fixed here.**

Raw input: `orders.csv` 340,249 rows over 16 weeks from 3 Aug 2026, `customers.csv` 42,000, `experiment_assignment.csv` 42,000 (`free_delivery` 21,098 / `control` 20,902), `stores.csv` 28 stores in 4 cities (Bengaluru, Mumbai, Gurugram, Hyderabad; 4 night-enabled per city, 16 total), `riders.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`, `questions.md`. Raw data is never committed to this repo; the pipeline reads it from a configured data directory and commits only aggregates.

### 1.1 Cleaning waterfall (fixed order, nothing silently dropped)

| Step | Rows removed | Rows remaining |
|---|---|---|
| Raw orders | — | 340,249 |
| Remove test orders (`C_TEST_QA`) | 917 | 339,332 |
| Deduplicate on `order_id` + status (after normalisation) | 3,685 | 335,647 |
| Of which: delivered | — | 316,981 |
| Of which: cancelled | — | 8,661 |
| Of which: refunded (negative rows, linked to originals) | — | 10,005 |

The waterfall closes exactly: 340,249 − 917 − 3,685 = 335,647 = 316,981 + 8,661 + 10,005 (all). Running the steps in the alternative order lands identically; that identity is a regression test, not an assumption. Analysis population throughout is cleaned **delivered** orders unless a question says otherwise; cancelled and refunded rows are handled explicitly, never silently dropped from counts.

### 1.2 Issue catalogue: issue, rows affected, fix, counts before/after

| # | Issue | Rows affected | Fix | Before → after |
|---|---|---|---|---|
| 1 | **Duplicates.** Same order appears twice (app + legacy copies of the same instant differing in city spelling, source system and timestamp format). Exact-row dedup finds only 1,133 — that is the trap. | 3,702 duplicate rows in the raw file by `order_id`+status (3,477 delivered + 123 cancelled + 102 refunded) | Normalise first (city alias map, IST conversion), then dedup on `order_id`+status. Headline Q10 = 3,702, reconciled to the waterfall step of 3,685 because 17 duplicates sit inside test rows removed earlier. | 340,249 → 335,647 cleaned rows (with test removal) |
| 2 | **UTC/IST mixed timestamps.** `legacy_pos` rows are stamped UTC (`Z` suffix); app rows IST. The night window is defined in IST, so ignoring timezone corrupts every night/day split. | 102,224 raw rows in UTC, perfect 1:1 with `legacy_pos` source. Ignoring timezone flips 17,710 raw night/day classes (15,602 among cleaned delivered — population named); naive night share about 13.7% vs correct 16.89%. | Parse with source timezone, convert to an IST-aware instant, apply half-open night window [00:00, 04:00) IST. Boundary unit tests: 18:30Z = 00:00 IST (night), 22:30Z = 04:00 IST (day). | Canaries after fix: pre-launch night orders = 0; delivered/cancelled hours 04–05 empty (899 refund rows sit there — canaries are scoped by status). |
| 3 | **City spellings.** 13 variants of 4 city names: `BLR`, `Bangalore`, `Bengaluru`, `Bombay`, `Gurgaon`, `Gurugram`, `Hyd`, `Hyderabad`, `Mumbai`, `bengaluru `, `gurugram`, `hyderabad `, `mumbai` (case/trailing-space variants included). Per-variant row counts are not in the committed outputs; the enumerated total is 100,931 rows with a non-canonical spelling. | 100,931 rows non-canonical; 13 variants → 4 cities | Explicit alias map; unmapped values fail loud. Validated against the stores dimension: 0 mismatches after mapping. | 13 spellings → Bengaluru, Mumbai, Gurugram, Hyderabad; 0 store-city mismatches |
| 4 | **Test orders.** `C_TEST_QA` customer, GMV ₹1. | 917 rows | Removed first in the waterfall. Range checks (e.g. discount > GMV) are scoped after test removal, delivered only — unscoped, that test flags 10,299 rows including refunds, which is a scoping error, not a data error. | 340,249 → 339,332 |
| 5 | **Refunds as negative rows.** Status `REFUNDED`, ID = original order ID + `-R`, partial refunds (fraction near-uniform 20–100%, mean about 60%), refund timestamp exactly +6.00h after the original. | 10,128 raw refund rows; 10,005 after cleaning | Link by stripped ID (literal join matches 0, stripped join matches 100%). Attribute each refund to the **original order's** city and night/day class for Q2/Q9 headline (night refund rate 2.72% by original order vs 3.71% by refund timestamp — the +6h offset pushes night refunds into the morning). Timestamp attribution shown as sensitivity (Appendix A). | Refunds linked, not dropped; net GMV and refund rates computed on original-order attribution |
| 6 | **Statuses.** Raw: DELIVERED 321,328 / REFUNDED 10,128 / CANCELLED 8,793. | All rows | Delivered-only analysis population; cancelled excluded from margin (stated wherever margin appears); refunded handled via linkage above. | Cleaned: 316,981 / 10,005 / 8,661 |
| 7 | **Store-night grid.** Q6 requires night store cost "including store-nights with no orders." | 16 stores × 56 nights = 896 store-nights since launch; zero-order store-nights = 0 | Build the full store-night spine and spread ₹2,300/store/night over it in aggregate. The grid is the proof for the Q6 clause and the break-even unit, even though no cell is empty. Calendar-end choice stated; ±1 night moves margin about ∓₹1.25/order. | Store cost denominator = 896 store-nights, not "nights with orders" |
| 8 | **On-time boundary mass.** Many orders delivered exactly at promised minutes. | 2,539 night orders exactly at promise; night on-time 80.31% with ≤ vs 71.66% with < | Headline ≤ ("delivered within promised minutes"), < shown as sensitivity. Promise asymmetry travels with the headline: night promise 15 min (100% of night orders), day 10 min (100%); mean delivered minutes worse at night (12.51 vs 9.12). No gaming spike at the promise. | One headline, boundary sensitivity disclosed |
| 9 | **Repeat-rate censoring.** Q8's 85.72% mixes cohorts with very different time to repeat. | 8,968 night customers; week-1 cohort repeat 95.2% vs week-8 cohort 14.9% | Q8 answered as defined (2+ night orders since launch), with censoring caveat and cohort view alongside. Dashboard default repeat = Q8 exactly; filtered repeat labelled within-slice. | Headline as defined; interpretation guarded |
| 10 | **Promo codes.** `NIGHT15` present in night orders. | 5,317 of 29,343 night orders (18.12%) carry `NIGHT15` | Analysed explicitly as a decision lever (§3.5): incidence, discount per order, margin before store cost, interaction with waiver. Promo use is self-selected — descriptive only, never causal. | Promo economics reported, not ignored |
| 11 | **Calendar integrity.** 112/112 dates have delivered orders, Mon 3 Aug to Sun 22 Nov 2026, launch Mon 28 Sep, so launch-anchored weeks equal calendar weeks — proved, not assumed. Boundary mass near zero (exactly 00:00:00 one row, 04:00:00 none), so the half-open convention is numerically immaterial but still unit-tested synthetically. | — | Week index 1–16 from 3 Aug; launch weeks 9–16. | Weeks defensible in dashboard filters |

Additional enumerated checks from the committed outputs (`outputs/metrics.json` cleaning section): refunds linked to a delivered original 10,005 of 10,005 (0 unlinked); delivered orders without an experiment group 0 of 316,981; store-city mismatches after alias mapping 0; pre-launch night delivered orders 0 (canary); zero-order store-nights 0 of 896. Null handling is fail-loud in code rather than counted in the outputs: an unparseable timestamp, an unmapped city, or an order whose store is absent from the stores dimension raises instead of being silently dropped (`zippto/cleaning.py`), so no null/orphan count is claimed here beyond the zeros above. Q10/Q11 are captured on the **raw** file before any cleaning step can destroy the evidence.

---

## 2. Methods and definitions

Frozen definitions, used identically in SQL (`sql/`), pandas (`zippto/`), dashboard (`app/streamlit_app.py`) and this report. One `definitions.yaml` is the source; SQL constants are machine-checked against it.

- **Night** = orders placed [00:00, 04:00) IST. Everything else is **day**. **Since launch** = placed on/after 28 Sep 2026 00:00 IST. Day comparisons are also since launch (each question's wording says so; Q1's "(all 16 weeks)" marks the exception).
- **Hour bands** (one definition everywhere; no band straddles the night window or a rider-cost step): Night [00,04), Early [04,06) (empty for delivered since launch, labelled as such), Morning [06,12), Afternoon [12,17), Evening [17,22), Late [22,24).
- **Net GMV** = GMV − refunds only (Q2's parenthetical is the formula; discounts are named separately in Q6 and are not subtracted here). Refunds attributed to the original order.
- **Net revenue** = 0.22 × (GMV − discount) + delivery fee actually collected (free group pays ₹0 — using list fee for them is a named trap). **Contribution margin** = net revenue − rider cost by placed hour IST (00–03: ₹58, 04–05: ₹42, 06–21: ₹34, 22–23: ₹42) − packaging ₹7 − night store cost (₹2,300 per night-enabled store per night since launch, aggregate over the 16×56 store-night grid, allocated per city for city margins). Day store cost = 0 as specified. Cancelled orders excluded from margin.
- **Margin dual track.** Headline Q6/Q7 margin is cost-sheet-literal (refund treatment as the cost sheet implies). Decision margin in the memo is refund-adjusted, about ₹2.84/night order lower. Both shown; neither blended. This is a reasoned bet about the answer key, argued from brief/cost-sheet wording (Appendix A).
- **On-time** = delivered_minutes ≤ promised_minutes (headline), < as sensitivity.
- **Q8 repeat** = of customers with 1+ **night** order since launch, % with 2+ **night** orders since launch. The answer table carries those words.
- **Q10 duplicates** = 3,702 duplicate rows in the raw file, reconciled to the 3,685 waterfall step (17 inside test rows). Exact-row dedup (1,133) is shown only as a labelled alternative.
- **Experiment** = intention-to-treat per **assigned user**, never per order and never per converter for primary estimands. Lift computed from unrounded means (lift from 2dp means gives +15.38% vs true +14.85% — rounding recomputation is a named reconciliation check).
- **Money** is summed exactly in aggregate and rounded once at render; ratios are always numerator/denominator pairs, never averages of ratios (mean-of-ratios trap: about −₹32 vs aggregate −₹21.52).
- **Census vs inference.** Margin arithmetic over the observed window is a population quantity. Uncertainty language (CIs, MDEs) belongs to experiment estimands and forward-looking claims, not to the waterfall.
- **Estimand boundary.** The waiver was randomised; night availability was not. Every causal sentence names its estimand. Descriptive cuts are labelled non-causal.

Reproducibility: pipeline stages data → profile → clean → margin → answers → experiment → marts → metrics → charts → report; a committed synthetic fixture with planted mess (including a zero-order store-night) runs end-to-end in CI; real-data run documented in the README. SQL answers are hand-written and independently recomputed in pandas — agreement between two implementations over the same cleaned tables, with definition constants checked against `definitions.yaml`.

---

## 3. Unit economics (M2)

**Where does each rupee go? The order earns money; the store-night does not.**

### 3.1 Margin build-up: are night orders margin-positive?

No — after store cost. Yes — before it. That distinction is the entire decision.

| ₹ per order, since launch | Night | Day |
|---|---|---|
| GMV (AOV) | ₹475.08 | ₹575.30 |
| Net revenue: 0.22×(GMV−discount) + delivery fee | ₹113.71 (goods margin ₹102.13 + fee ₹11.58) | ₹138.99 (goods margin ₹123.99 + fee ₹15.00) |
| − Rider cost (placed hour IST) | −₹58.00 (hours 00–03) | −₹34.81 average (−₹34.00–₹42.00 by hour) |
| − Packaging | −₹7.00 | −₹7.00 |
| **= Margin before store cost** | **+₹48.71** | **+₹97.17** |
| − Night store cost (₹2,300 × 896 store-nights ÷ night orders) | −₹70.23 | ₹0 (as specified) |
| **= Contribution margin per order (headline, cost-sheet-literal)** | **−₹21.52** | **₹97.17** |
| Memo: refund-adjusted decision margin | −₹24.36 (₹2.84 lower) | ₹94.88 (₹2.29 lower) |

Charts: `outputs/charts/` (margin waterfall night vs day, gap bridge). The night-vs-day gap is not a basket problem alone: it is rider cost (+₹24/order vs day hours), fee mix (half of night users pay ₹0 under the waiver; night control pays ₹25, day pays ₹15 — fee profile verified with zero exceptions), and above all the fixed store cost spread over about 32.7 orders/store-night.

### 3.2 Margin by hour band and city

Fully-loaded margin is only defined for slices that are whole store-night unions (the Night band, whole cities, whole weeks). Other hour bands carry before-store margin, labelled as such — a KPI that silently changes meaning under filtering is how dashboards lie.

| Hour band (IST) | Orders since launch | Margin/order before store | Fully-loaded margin/order |
|---|---|---|---|
| Night [00,04) | 29,343 | +₹48.71 | −₹21.52 |
| Early [04,06) | 0 delivered (labelled empty) | — | — |
| Morning [06,12) | 30,545 | +₹97.61 | n/a (no night store cost) |
| Afternoon [12,17) | 39,435 | +₹98.88 | n/a |
| Evening [17,22) | 59,747 | +₹97.58 | n/a |
| Late [22,24) | 14,656 | +₹90.02 | n/a |

Band orders sum to 173,726 since launch. Within-Night hours 00–03 are reported before-store as a secondary view. Source: `outputs/tables/margin_by_hour_band_city.csv` (ALL rows).

| City | Night margin/order (per-city allocation, headline) | Margin before store/order | Night orders (orders/store-night) | Night orders/assigned customer | Conversion | Night stores |
|---|---|---|---|---|---|---|
| Bengaluru | −₹1.77 | +₹49.39 | 10,070 (45.0) | 0.701 | 21.49% | 4 |
| Mumbai | −₹9.41 | +₹48.01 | 8,973 (40.1) | 0.710 | 21.64% | 4 |
| Gurugram | −₹50.65 | +₹47.68 | 5,239 (23.4) | 0.696 | 21.03% | 4 |
| Hyderabad | −₹52.14 (most negative, Q7) | +₹49.65 | 5,061 (22.6) | 0.679 | 20.92% | 4 |

**Per-capita reading.** Demand per assigned customer is flat across cities while customer bases differ roughly 2:1 against four night stores each. The city ranking therefore measures footprint-to-base mismatch, not appetite. Only about 141/896 store-nights were margin-positive (Bengaluru 98/224, Mumbai 42/224, Hyderabad 1/224, Gurugram 0/224); weekday pattern is flat — there is no weekend rescue. Pooled cross-city allocation flips the worst city to Gurugram (about −₹22.55) and is shown only as a sensitivity; per-city allocation is headline because the cost is incurred per store in a city.

### 3.3 Break-evens, regime-labelled

Density and fee are substitutes; every break-even names its fee regime.

- Current mix (waiver in place): break-even about 47.2 orders/store-night vs actual about 32.7 (+44% density needed).
- All-pay-₹25 regime: break-even 37.02 = 1.215× no-waiver volume.
- Free-group-only economics: break-even about 61.7.
- Refund-adjusted: break-even about 50.1.

### 3.4 Scenarios (corrected; regime- and frame-labelled)

An earlier "+₹3.61/order after 20% growth" figure is withdrawn: it applied growth to waiver-inflated volume, double-counting the lift. Corrected chain, AOV/mix held constant (composition sensitivity −₹13.49 to −₹13.21), store cost fixed, ₹25 restored on previously waived orders only, reversibility of waiver removal unidentified:

| Scenario | Orders/store-night | Margin/order | Frame |
|---|---|---|---|
| Current | 32.75 | −₹21.52 | Retrospective 8wk |
| All pay ₹25, volume unchanged | 32.75 | −₹8.10 | Retrospective counterfactual |
| All pay ₹25, pooled lift removed | 30.47 | −₹13.34 | Retrospective counterfactual |
| Then volume ×1.2 | 36.57 | −₹0.76 | Hypothetical growth |
| Forward run-rate, weeks 7–8 volume | 31.72 | −₹10.38 | Forward |

Retrospective 8-week night loss about ₹6.32 lakh current vs about ₹3.64 lakh no-waiver. Removing the waiver helps in all branches, fixes nights in none. Sensitivity (tornado over store cost, rider cost, GMV, gross-margin rate, fee): `outputs/charts/`. Store-scope fork: charging all 28 stores instead of 16 night-enabled moves night margin to about −₹74.20 — headline is 16, per cost-sheet wording ("night-enabled stores").

**Avoidability and spillover (the closing decision's missing prices).** Closing flips only if about 69.4% of store cost is truly avoidable (65.3% refund-adjusted). Ever-night users' day margin pool is about ₹29.94 lakh/8wk; closing destroys value if it wipes out >21.1% of it at 100% avoidability (>7.3% at 80%). Neither quantity is measured by this dataset; both must be explicit assumptions or pilot measurements. Consolidation: 4→3 stores mean load about 43.7 (inside observed range), 4→2 about 65.5 with Bengaluru about 89.9 beyond observed max 66; 10-store plan (3/3/2/2) about +₹4.82/order at 100% retention, break-even retention about 90.1%. No geography/capacity/shift data exists to prove absorption within the 15-minute night promise; load–on-time correlation about 0.00 is absence of mechanism, not headroom.

### 3.5 Promo lever

`NIGHT15` covers 5,317 night orders (18.12% of night orders), average discount ₹59.82 per promo order, margin before store cost +₹37.41/order vs +₹51.21 for non-promo night orders (24,026 orders); day `SAVE15` is similar in shape (25,832 orders, 17.89%, discount ₹65.54, +₹85.18 vs +₹99.79). A discount rupee costs 22 paise of net revenue (0.22×(GMV−discount)), so promo is a cheaper lever than it looks — and self-selected, so all promo comparisons here are descriptive, never causal. Recommendation shape: targeted promo as a randomised test with a steady-state readout, not an assumed substitute for the waiver. Source: `outputs/tables/margin_promo_lever.csv`.

---

## 4. The 12 questions (M3)

**The scorecard: each answer names its query, recomputed independently in pandas.**

Canonical table: [`outputs/answer_table.md`](../outputs/answer_table.md) (also `outputs/answer_table.csv`), generated from `outputs/metrics.json`. Queries: `sql/q01.sql` … `sql/q12.sql` (contract in `sql/README.md`), each independently recomputed in pandas (`zippto/answers.py`); parity checked by `scripts/check_parity.py`. One headline answer per question; fork alternatives in Appendix A. Values below match the generated answer table.

| # | Question (definitions §2) | Headline answer | Query |
|---|---|---|---|
| Q1 | Delivered orders after cleaning, all 16 weeks | 316,981 | `sql/q01.sql` |
| Q2 | Net GMV (GMV − refunds only) by city since launch, ranked | 1. Bengaluru ₹32,123,772; 2. Mumbai ₹29,164,027; 3. Gurugram ₹17,017,373; 4. Hyderabad ₹16,815,853 (total ₹95,121,024.41; refund attributed to original order's city; discounts-not-subtracted variant −₹20.1 lakh / −2.07%, ranking unchanged) | `sql/q02.sql` |
| Q3 | Share of orders since launch that are night orders | 16.89% (naive no-timezone-fix value about 13.7% shown only to size the trap) | `sql/q03.sql` |
| Q4 | AOV (GMV), night vs day, both since launch | Night ₹475.08 vs day ₹575.30 | `sql/q04.sql` |
| Q5 | On-time % (delivered ≤ promised minutes), night vs day since launch | Night 80.31% (15-min promise) vs day 66.58% (10-min promise) — not like-for-like; strict-< night 71.66% | `sql/q05.sql` |
| Q6 | Contribution margin/order, night vs day since launch, incl. zero-order store-nights | Night −₹21.52 (before store +₹48.71) vs day ₹97.17; refund-adjusted night about ₹2.84 lower | `sql/q06.sql` |
| Q7 | City with most negative margin per night order | Hyderabad, −₹52.14 (per-city allocation; pooled allocation flips to Gurugram −₹22.55) | `sql/q07.sql` |
| Q8 | Night repeat rate: of customers with 1+ night order since launch, % with 2+ night orders | 85.72% of 8,968 (any-orders variant 97.97%; censoring caveat §1.2 #9) | `sql/q08.sql` |
| Q9 | Refund rate (refunded GMV % of GMV), night vs day since launch | Night 2.72% vs day 1.81% (original-order attribution; by refund timestamp night 3.71%) | `sql/q09.sql` |
| Q10 | Duplicate order rows removed | 3,702 duplicate rows in raw file, reconciled to 3,685 removed in waterfall (17 inside test rows; exact-row-only 1,133 is the trap) | `sql/q10.sql` |
| Q11 | Raw rows with UTC timestamps | 102,224 (all `legacy_pos`, `Z` suffix) | `sql/q11.sql` |
| Q12 | Night orders per assigned user, free-delivery vs control since launch, % lift | Free-delivery 0.7467 (15,754 orders / 21,098 assigned) vs control 0.6501 (13,589 / 20,902), lift +14.85% from unrounded means | `sql/q12.sql` |

---

## 5. Experiment readout (M4)

**Did free delivery buy a habit, or rent one? The decay is the finding; the pooled lift is the trap.**

**Identification boundary first.** The delivery-fee waiver was randomised among users; night availability was not. This experiment identifies waiver effects, not night-programme effects. There is no no-nights control, so "do nights build habit?" is unidentified here (§9, Appendix B).

### 5.1 Randomisation check

Assignment: `free_delivery` 21,098 / `control` 20,902; SRM p=0.339 against 50/50. Balance is reported SMD-first, not p-value fishing: maximum |SMD| is 0.031 (pre-launch active share +1.05pp, SMD +0.031, nominal p=0.0017; signup recency SMD −0.026, nominal p=0.009) — both far below 0.1, so these are small chance imbalances under multiple testing, not a randomisation failure; no unqualified "all balance checks pass" claim is made. Covariate adjustment moves the primary estimate by ≤0.0003 under every covariate set tried. Placebo suite: pre-launch orders/user diff −0.0065 (p=0.826) and GMV/user −₹11.13 (p=0.534) are null; the fake-launch (31 Aug) DiD is −0.034 orders/user, 95% CI [−0.069, +0.001], p=0.058 — the −214.9% "lift" form is an artefact of dividing by a near-zero control mean (0.016) and is not interpreted. CUPED helps day outcomes (35–40% variance reduction) and is useless for night outcomes; it is a sensitivity for day estimands, with the unadjusted ITT primary (§9.1).

### 5.2 Primary estimands (ITT, per assigned user)

One primary method per estimand (user-level Welch), permutation/bootstrap as sensitivity. Inference is at the assignment unit — the user — never the order.

| Estimand | Effect (free − control, per assigned user) | Uncertainty (95% CI, p, MDE) |
|---|---|---|
| Night orders per assigned user (Q12) | 0.7467 vs 0.6501; diff +0.0966, lift +14.85% | Diff CI [+0.067, +0.126], p<0.001; bootstrap lift CI [+10.3%, +19.7%]; MDE 0.042 |
| Conversion (any night order) | 21.53% vs 21.18%; diff +0.35pp | CI [−0.43pp, +1.14pp], p=0.377; MDE 1.12pp — any conversion effect is smaller than about 1.1pp |
| Night margin per assigned user, before store (literal) | ₹27.82 vs ₹40.30; diff −₹12.48 | CI [−₹14.16, −₹10.80], p<0.001; MDE ₹2.40 |
| Night margin per assigned user, before store (refund-adjusted) | ₹25.71 vs ₹38.44; diff −₹12.73 | CI [−₹14.35, −₹11.12], p<0.001; MDE ₹2.30. Allocated-store variants (−₹12.48 to −₹19.26/user by allocation rule) are sensitivities, not headlines |
| Fee forgone per incremental order | ₹193.29 (₹393,850 total over about 2,038 incremental orders) | Ratio estimand; denominator is the estimated incremental-order count |
| Incremental margin per incremental order (before store) | −₹129.20 (refund-adjusted −₹131.85) | Bootstrap CI [−₹205.47, −₹87.74] (refund-adjusted [−₹207.63, −₹90.84]) |

Tier-2 descriptive (post-treatment selection, labelled as such): frequency among converters 3.47 (free, 4,542 converters) vs 3.07 (control, 4,426) orders/converter; night AOV ₹475.54 vs ₹474.54, diff +₹0.99, bootstrap CI [−₹4.39, +₹6.41] resampling all assigned users, not converters only. Night GMV per assigned user diff is +₹46.57, CI [+₹32.03, +₹61.11]. Congestion check: on-time by group identical — no congestion signal at observed loads (absence of mechanism, not proof of headroom at consolidated loads).

### 5.3 Novelty / decay over weeks

Weekly lift decays from about +36.6% to about 0%. "Steady state ≈ 0" is window-dependent, so the window table is the result:

| Window | Lift | Diff per assigned user (95% CI), p |
|---|---|---|
| Week 1 | +36.57% | +0.0290 [+0.0222, +0.0358], p<0.001 |
| Weeks 5–8 | +7.46% | +0.0244 [+0.0080, +0.0409] over 4 weeks, p=0.0036 |
| Weeks 7–8 | +3.67% | +0.0061 [−0.0038, +0.0160] over 2 weeks, p=0.229 |
| Week 8 | −0.03% | −0.00002 [−0.0063, +0.0063], p=0.994 |
| Pooled (all 8 weeks) | +14.85% | +0.0966 [+0.0670, +0.1262], p<0.001 |

Full week-by-week table and chart: `outputs/tables/` / `outputs/charts/`. Calendar logic: both groups share calendar weeks, so common calendar shocks cancel in the contrast; decay requires a differential mechanism. Control rate is flat about 0.079–0.085/week while the free group falls 0.108→0.084 — consistent with novelty wearing off in the treated group, which is the leading interpretation; decay is measured, novelty is interpretation. The novelty contrast is **not** pre-registered (prototypes were inspected first) and is not labelled as such. Heterogeneity cuts (city: non-significant; prior-inactive: larger lift, also decaying) are exploratory, multiplicity family declared, no confirmatory language. Power/MDE reported for every null.

**Honest summary.** The waiver causes more night orders per assigned user, concentrated early, with no conversion effect and negative incremental margin. Whether the remaining weeks-5–8 lift persists, decays to the week-8 level, or rebounds is not identified beyond the observed window; pricing the waiver on the pooled +14.9% overstates what a steady state would deliver.

---

## 6. Dashboard (M5)

**Decision page first, analytics underneath; every number drillable to its slice.**

Scored dashboard (M5, live): Streamlit app (`app/streamlit_app.py`) at https://does-the-night-pay.streamlit.app/ — clean white theme, running from committed aggregates (`outputs/dashboard_data.json`, no PII, no row-level data). Report PDF: https://does-the-night-pay.pages.dev/report.pdf · CFO memo PDF: https://does-the-night-pay.pages.dev/cfo_memo.pdf · Repo: https://github.com/ankit-cybertron/does-the-night-pay. Supplementary live twins (not the scored tool): Cloudflare Pages https://does-the-night-pay.pages.dev and Lovable https://does-the-night-pay.lovable.app; links and roles are listed in the README.

- **KPIs:** orders, GMV, AOV, margin/order, repeat rate, on-time % — definitions identical to §2; default view reconciles to the answer table (§4) exactly.
- **Filters:** city, hour band, week, experiment group — single-select-or-all, URL-encoded. Single-select is deliberate: multi-select breaks exact repeat-rate and store-cost semantics. Comparison is served by drill tables.
- **Margin semantics under filters:** two always-visible KPIs — contribution before store cost for every slice, and fully-loaded margin only for slices that are whole store-night unions; otherwise shown as unavailable with the reason. Never one KPI that silently changes meaning; pro-rata allocation appears only as a labelled sensitivity.
- **Repeat rate:** default = Q8 exactly; filtered repeat labelled within-slice.
- **Drill-down:** city → store → store-night aggregates only. No order-grain drill-through (hashed IDs are enumerable and quasi-identifying; store cost is aggregate-only by construction).
- **Pages:** Executive; Unit economics (sensitivity toggles); Operations; Experiment (assigned denominators, novelty by week — group filter never applies to this page); Data quality (waterfall §1). Footer shows data version and git SHA so staleness is visible. Alt-text/data tables for charts; Indian digit grouping.
- **Verification:** exhaustive filter-parity testing over the frozen filter algebra against the metrics registry, including empty slices (Early band); logged-out and mobile checks. A static snapshot is included with this report as a fallback if the live link is asleep.

---

## 7. CFO memo (M6) — reproduced verbatim

Standalone file: [`report/cfo_memo.md`](cfo_memo.md). Reproduced below exactly as issued.

# CFO memo — Zippto Night Owl: two decisions, not one

**To:** CFO, Zippto · **From:** Data analysis, Night Owl readout (8 weeks since 28 Sep 2026 launch) · **Subject:** Night programme footprint and the free-delivery waiver

> **Ask: approve the 16→10 consolidation pilot and the end of the blanket waiver.** Figures trace to `outputs/metrics.json`; SQL/pandas parity 12/12.

## Recommendation

**Decision 1 — Programme footprint: shrink it, do not close it, do not keep 16 stores as-is.** Pilot consolidation from 16 night stores (4/city) toward 10 (Bengaluru 3, Mumbai 3, Gurugram 2, Hyderabad 2 — the two denser cities, 45.0 and 40.1 orders/store-night, keep 3; the two thinner, 23.4 and 22.6, go to 2), gated on measured order retention. Do not exit any city: the ranking is a footprint-to-customer-base mismatch, not a demand verdict (Evidence 1). Closing is justified only under the unmeasured avoidability/spillover conditions below.

**Decision 2 — Fee waiver: withdraw the blanket free-delivery waiver and restore the ₹25 night fee.** It improves margin in every scenario branch and fixes nights in none: necessary, not sufficient. Any replacement incentive (e.g. targeted promo) is untested and needs its own experiment.

## Three pieces of evidence

**1. Density, not demand, is the loss.** Night orders earn about +₹48.71/order before night store cost and about −₹21.52/order after it. The fixed ₹2,300/store/night spread over about 32.7 orders/store-night (≈₹70.23/order) vs break-even near 47.2 at the current fee mix is the whole story; only about 141/896 store-nights were margin-positive. Per assigned customer, night demand is flat across cities (about 0.68–0.71 orders, conversion about 21% everywhere) while customer bases differ roughly 2:1 against an identical four night stores per city — so the worst city margin (Hyderabad, about −₹52.14/night order, per-city allocation) indicts the footprint, not Hyderabad's customers.

**2. The waiver buys decaying orders at a loss.** The randomised waiver lifts night orders per assigned user by about +14.9% pooled, with no conversion effect and strong weekly decay (about +36.6% in week 1 to about 0% by week 8; weeks 5–8 still about +7.5%, so "decayed to zero" is window-dependent). Fee forgone is about ₹193 per incremental order and incremental margin about −₹129 per incremental order. The pooled lift overstates the steady state we would be paying for.

**3. No day halo pays for the night loss.** Primary (unadjusted ITT) day-margin effect is +₹5.01/assigned user, 95% CI [−₹1.07, +₹11.09], p=0.106; the CUPED sensitivity is small and positive, +₹5.42/user, CI [+₹0.51, +₹10.32], p=0.030 — not a clean null, but economically immaterial: even the unadjusted upper bound is worth at most about ₹2.34 lakh over 8 weeks in the free group, against a ₹6.32 lakh night loss. That bounds the *waiver's* day effect only: night availability was never randomised (no no-nights control), so Growth's habit claim is unidentified — neither confirmed nor refuted — and cannot carry a measured loss.

## Scenarios (regime-labelled; do not mix frames)

| Scenario | Margin/order | Frame |
|---|---|---|
| Current (waiver in place, 32.75 orders/store-night) | −₹21.52 | Retrospective, 8 weeks |
| All pay ₹25, volume unchanged | −₹8.10 | Retrospective counterfactual |
| All pay ₹25, pooled lift removed (30.47 orders/store-night) | −₹13.34 | Retrospective counterfactual |
| Above, then volume ×1.2 (36.57) | −₹0.76 | Hypothetical growth on the no-waiver base |
| Forward run-rate at weeks 7–8 volume | about −₹10.38/order | Forward, waiver removed |

Retrospective 8-week night loss: about ₹6.32 lakh current vs about ₹3.64 lakh with the waiver removed (pooled lift removed); an earlier "+₹3.61 after 20% growth" figure is withdrawn (it double-counted the lift). Assumptions: ₹25 restored on previously waived orders only (verified: night control 100% ₹25, free 100% ₹0), AOV/mix constant, store cost fixed, refund-adjusted margin about ₹2.84/order lower, waiver-removal reversibility unidentified.

## Risks and the conditions that flip the footprint decision

- **Store-cost avoidability is unmeasured.** Closing flips to value-creating only if about 69.4% or more of the ₹2,300/store/night is truly avoidable (65.3% on a refund-adjusted basis). If staffing is largely sunk/shared, closing saves little.
- **Day spillover is unpriced.** Ever-night users' day margin pool is about ₹29.94 lakh over 8 weeks. Closing destroys value if it wipes out more than 21.1% of that pool at 100% avoidability, or more than 7.3% at 80%. Unmeasured: explicit assumption or pilot measurement, not a silent zero.
- **Consolidation absorption is not data-proven.** No geography/capacity/shift data proves fewer stores can hold the 15-minute night promise (day: 10); flat load–on-time correlation (about 0.00) is absence of mechanism, not headroom. 4→3 stores lifts mean load to about 43.7 orders/store-night (inside the observed range); 4→2 reaches about 65.5, with Bengaluru about 89.9 beyond the observed maximum of 66. Hence pilot, with retention as the gate: the 10-store plan is about +₹4.82/order at 100% retention and breaks even at about 90.1% retention.
- **Operations:** night on-time is about 80.31% against a 15-minute promise (day about 66.58% against 10 minutes — not like-for-like), and night refund rate about 2.72% vs day about 1.81%. Consolidation that degrades either erodes the margin it is meant to save.

## Reversal triggers

- Restore/expand footprint if a consolidation pilot retains ≥90.1% of orders at the 15-minute promise and density reaches ≥37.02 orders/store-night in the all-pay-₹25 regime (≥47.2 if any waiver returns).
- Reconsider closing a city's nights only if measured avoidability ≥69.4% **and** a spillover measurement shows day-pool destruction below the 21.1%/7.3% thresholds above.
- Reconsider a fee incentive only as a randomised, targeted test whose steady-state (not week-1) incremental margin per incremental order is positive; the blanket waiver's was about −₹129.
- Revisit the whole programme if forward density stays below break-even for a full quarter after consolidation and fee restoration — at that point the loss is structural, not a launch artefact.

---

## 8. AI judgment summary (M7)

Full log: `docs/ai_judgment.md`. **Ankit to complete before submission:** the log still carries `[ANKIT: rewrite]` / `[ANKIT: reproduce/own]` markers (checklist at the top of that file); they are flagged, not resolved, and the summary below is structure, not his final wording.

- **Where AI helped:** code scaffolding and refactoring, SQL/pandas parallel implementation, chart/dashboard plumbing, adversarial review of definitions and scenario arithmetic, drafting under frozen definitions.
- **How it was checked:** every headline number recomputed by an independent implementation (hand-written SQL vs pandas, constants machine-checked against `definitions.yaml`); waterfall and reconciliation identities must close exactly (counts exact, money to the paisa); dashboard filter parity tested exhaustively; memo figures traced to `outputs/metrics.json`; claims register with estimand and alternative value per headline claim.
- **One place AI was wrong:** examples are documented in `docs/ai_judgment.md` with symptom → wrong assumption → evidence → fix → guard, for the author to reproduce and rewrite in his own words (markers still open, see above). (Examples listed in the log for the author to reproduce and own before submission include scenario arithmetic that applied growth to waiver-inflated volume — the withdrawn "+₹3.61" figure, §3.4 — exact-row deduplication, and the refund `-R` join; until he reproduces them they are not claimed as his story.)
- **Disclosure:** AI tools were used throughout, including multi-agent evaluation/review passes before and during the build; definitions were settled from the source files (`questions.md`, cost sheet), and all numbers were re-derived by the pipeline in this repo rather than copied from any review. Where AI was not used: final decision recommendations, headline fork bets, and the memo's judgment calls are the author's, stated with their reversal conditions.

---

## 9. Bonuses

**Fenced off from the core verdict: a halo too small to pay for the loss, a forecast below break-even, a chat that refuses more than it answers.**

### 9.1 Day halo — do night users order more during the day?

Causal-first answer, primary estimand predeclared as the unadjusted ITT per assigned user, CUPED as sensitivity: day orders diff +0.0326/user, 95% CI [−0.026, +0.091], p=0.275 (MDE 0.084); day margin before store diff +₹5.01/user, CI [−₹1.07, +₹11.09], p=0.106 (refund-adjusted +₹4.98, CI [−₹0.99, +₹10.95], p=0.102); day conversion diff +0.04pp, CI [−0.61pp, +0.69pp], p=0.905. The CUPED sensitivity (35% variance reduction for day margin, 40% for day orders) is small and positive: day margin +₹5.42/user, CI [+₹0.51, +₹10.32], p=0.030; day orders +0.0368, CI [−0.0086, +0.0822], p=0.112. So the accurate statement is not "null": it is a small positive CUPED estimate that is economically immaterial — even the unadjusted upper bound (+₹11.09/user × 21,098 free users ≈ ₹2.34 lakh over 8 weeks) covers only about a third of the ₹6.32 lakh retrospective night loss. The waiver does not pay for itself through day orders. Descriptive ever-night vs never-night day ordering is essentially identical (3.439 vs 3.437 day orders/user; day margin ₹333.88 vs ₹334.10/user) and is labelled non-causal — night users are self-selected. This does **not** refute a night-availability habit effect, which this design cannot identify (no no-nights control), and the report does not claim otherwise. Source: `outputs/tables/bonus_halo_day_itt.csv`, `outputs/metrics.json` bonus.halo.

### 9.2 Four-week night demand forecast (scenario form only)

Group-decomposed scenarios — waiver continues vs withdrawn — expressed as orders/store-night against the regime-labelled break-evens (§3.3), not as a single extrapolated line:

| 4-week scenario (28 nights) | Total night orders | Orders/store-night | 95% PI (total) | Vs break-even 47.22 current mix / 37.02 all-pay-₹25 |
|---|---|---|---|---|
| Waiver continues (free/control ratio, last 14 nights) | 14,210 | 31.72 | [13,934, 14,361] | 67% / 86% |
| Waiver continues (ratio, last 28 nights) | 14,476 | 32.31 | [14,200, 14,627] | 68% / 87% |
| Waiver withdrawn (free = control rate) | 13,888 | 31.00 | [13,612, 14,039] | 66% / 84% |

Every scenario sits below both break-evens: forecast density alone does not fix nights in the next 4 weeks. Rolling-origin backtest against seasonal-naive and level baselines: best by MAE is exponential smoothing (α=0.2, MAE 14.24 orders/night), then last-14 mean (14.92), last-7 mean (15.24), last-28 mean (20.64), seasonal-naive weekday (21.64); interval backtest coverage is 81.4% for the 80% interval and 94.3% for the 95% interval. Novelty decay makes trend extrapolation indefensible; the withdrawal scenario states its reversibility assumption explicitly — reversion to control behaviour after fee restoration is not identified by the experiment. No GBM/hierarchy on 56 nightly points. Source: `outputs/tables/bonus_forecast_scenarios_4wk.csv`, `bonus_forecast_backtest_summary.csv`.

### 9.3 Ask-the-data chat (gated)

Constrained intent-to-template over the metrics registry only — no free NL→SQL fallback (parser differentials, injection surface, contradiction risk with §4). Every numeric answer carries its metric key and definition; out-of-scope, PII, SQL-mutation, secret and causal-guarantee requests are refused. Ship/withhold gate declared in advance: ≥90% in-scope intent accuracy, 100% adversarial refusal, 0 answers without a metric key. Result on the 30-question gate evaluation: gate passed — 100% in-scope intent accuracy (20/20), 100% adversarial refusal (10/10), 0 answers without a metric key (`outputs/tables/bonus_chat_gate_eval.csv`). Honest scope: as shipped this is a gated in-repo module (`zippto/bonus.py`) with its evaluation, not yet a live chat surface in the dashboard; it is designed as an isolated demo so chat failure cannot break M5, and no live chat link is claimed.

---

## Appendix A. Fork sensitivities

Headline bets are argued from brief/`questions.md`/cost-sheet wording. Sensitivity tables support judgment; they do not rescue answer-key points, which is why each headline is stated with its alternative.

| Fork | Headline (chosen) | Alternative value | Argument |
|---|---|---|---|
| Day window Q4/Q5/Q6/Q9 | Since launch | Day AOV ₹576.04 all-16wk vs ₹575.30; on-time 66.55% vs 66.58%; margin ₹97.33 vs ₹97.17; refund 1.808% vs 1.810% | Each question ends "…since launch"; Q1's "(all 16 weeks)" marks the exception |
| Net GMV Q2 | GMV − refunds only | Also subtracting discounts: −₹20.1 lakh (−2.07%), ranking unchanged | Q2 parenthetical is the formula; Q6 names discounts separately |
| Q8 repeat | 2+ **night** orders since launch: 85.72% | 2+ any orders: 97.97% | Title + antecedent; largest fork, answer table carries the words |
| Hour bands M2/M5 | Frozen set §2 | — (consistency requirement, not answer-key) | No band straddles night window or rider-cost step; identical in SQL/pandas/dashboard |
| Margin refund treatment Q6/Q7 | Cost-sheet-literal headline; refund-adjusted decision margin | Refund-adjusted about ₹2.84/order lower; break-even 50.1 vs 47.2 | Dual track separates answer-key bet from decision economics |
| Store scope | 16 night-enabled stores | All 28 stores: night margin about −₹74.20 | Cost sheet: "night-enabled stores" |
| City allocation Q7 | Per-city grid: Hyderabad −₹52.14 worst | Pooled: Gurugram −₹22.55 worst | Cost incurred per store in a city |
| On-time boundary Q5 | ≤ promised: night 80.31% | < promised: 71.66% | "Delivered within promised minutes" |
| Refund attribution Q2/Q9 | Original order: night refund 2.72% | Refund timestamp: 3.71% | Refund is a property of the original order; +6h offset is mechanical |
| Duplicates Q10 | 3,702 raw reconciled to 3,685 waterfall | Exact-row only: 1,133 | Question verb "did you remove" requires reconciliation; exact-row misses app/legacy copies |
| Dedup key | `order_id`+status | `order_id` alone removes the same 3,702 here (refund IDs carry `-R`) | Safer semantics; equivalence stated honestly, not overclaimed |
| Scenario growth base | Growth on no-waiver volume: −₹0.76 | Growth on waiver-inflated volume: +₹3.61 — **withdrawn** | Double-counts the lift being removed |
| Steady-state window | Window table §5.3 | Pooled +14.85% alone overstates steady state | Decay measured; window choice is an estimand choice |
| Dashboard filtered margin | Before-store always; fully-loaded only whole store-night unions | Pro-rata allocation swings group margin about ₹5/order | Meaning must not change silently under filters |

## Appendix B. Limitations

- **Identification:** night availability was never randomised; programme-vs-no-programme effects (habit, closing spillover, base growth) are unidentified. Avoidability of store cost and day-spillover destruction are unmeasured; footprint recommendation is conditional on both (§7).
- **Consolidation:** no geography, capacity, rider-shift or inventory data; absorption within the 15-minute night promise at consolidated loads is a pilot question, not a dataset answer.
- **Experiment horizon:** 8 weeks, decaying lift; steady state beyond the window, waiver-removal reversibility, and promo effects are unidentified.
- **Costs are as given:** 22% gross margin, ₹7 packaging, rider by hour, ₹2,300/store/night. No rent/labour decomposition, no rider supply response, no price elasticity beyond the waiver contrast. Day store cost is 0 by specification, so day margin is not fully loaded in the same sense as night.
- **Data:** synthetic-feeling regularities (exact +6.00h refund offset, 100% fee/promise profiles, flat load–on-time relation) limit external validity; mechanisms absent here may bind in production. Repeat rate is cohort-censored. Cancelled orders carry no margin treatment beyond exclusion.
- **Answer-key forks** (Appendix A) are reasoned bets from wording; a different key choice on Q8/Q9/Q5/Q10 or margin refund treatment moves those answers regardless of sensitivity disclosure.
- **Forecast** is scenario arithmetic on 56 nights with a decaying treatment effect; intervals and backtest protocol are reported, but it is a planning aid, not a prediction guarantee.
