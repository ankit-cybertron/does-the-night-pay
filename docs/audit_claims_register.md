# Audit claims register — Zippto Night Owl

**Status at writing (27 Dec 2026, pre-integration):** No build outputs existed when this
register was written — `outputs/` contained only empty `charts/` and `tables/`, no
`metrics.json`, `answer_table.*`, `dashboard_data.json`, or cleaned parquet. Every value
below is therefore **preliminary, from the v4 prerequisite spec (§§1A, 2, 4, 7–9, 12, 13, 16),
labelled `verify-in-build`**. None may enter the report, memo, dashboard, README, or
3-line summary until the coordinator re-derives it in the pipeline and this register is
updated to `verified-in-build` with the `metrics.json` key that carries it.
**Pending integration audit** (see `audit_review.md` §6).

Frozen definitions (BUILD_INTERFACE.md, v4): Night = [00,04) IST; since launch =
≥2026-09-28 00:00 IST; day comparisons since launch; net GMV = GMV − refunds only;
Q8 = 2+ **night** orders since launch; hour bands Night[00,04) Early[04,06)
Morning[06,12) Afternoon[12,17) Evening[17,22) Late[22,24); on-time ≤ promised
(headline); margin dual track (cost-sheet-literal headline, refund-adjusted decision);
Q10 headline 3,702 reconciled to waterfall 3,685; refund attribution to original
order; per-city store allocation; store-night grid 16 stores × 56 nights.
Costs: net revenue = 0.22×(GMV − discount) + delivery_fee; packaging ₹7;
rider by placed hour IST (0–3: ₹58, 4–5: ₹42, 6–21: ₹34, 22–23: ₹42);
night store ₹2,300/store/night, night-enabled stores only.

Type key: **Census** = population quantity for the observed window (no sampling
uncertainty language); **Inference** = randomised-experiment estimand (CI/MDE required);
**Scenario/Forecast** = assumption-driven (assumptions must travel with the number).

## How to use this register (coordinator gate)

1. Every headline number in any artefact must map to exactly one row ID below and one
   `metrics.json` key. A number with no row is an unregistered claim — remove or register.
2. Cross-artefact equivalence: report = memo = dashboard default view = answer table =
   README = 3-line summary, to the paisa / exact count. Ratios recomputed from
   unrounded numerator/denominator, never from rounded means (Q12 trap, row E-01).
3. `Alternative` is the losing fork; it belongs in a labelled sensitivity, never as a
   second headline. Sensitivity tables support M2/M4/M6 judgement; they do **not**
   rescue M3 answer-key points — the headline fork choice carries the stakes.
4. Estimand boundary (§8): the fee waiver was randomised, night availability was not.
   Any causal sentence must name its estimand; waiver effects ≠ night-programme effects.

## A. Cleaning / M1 claims

| ID | Claim (preliminary, verify-in-build) | Definition | Population | Source | Alternative | Estimand / type | Status |
|---|---|---|---|---|---|---|---|
| A-01 | Raw rows 340,249 | Rows in `orders.csv` as received | Raw file, 16 wks from 3 Aug 2026 | M1 waterfall start; Q10/Q11 queries on raw | — | Census | verify-in-build |
| A-02 | Waterfall: 340,249 −917 test −3,685 dedup = 335,647 = 316,981 delivered + 8,661 cancelled + 10,005 refunded | Fixed-order waterfall; test removal first, then dedup on order_id+status after normalisation | Raw → cleaned, all statuses | Cleaning rule ledgers; alternative order must land identically | Dedup-first order (must reconcile, 17 duplicates sit inside test rows) | Census | verify-in-build |
| A-03 | Q1: 316,981 delivered orders after cleaning | Cleaned, DELIVERED only, duplicates/test/city/timezone fixed | All 16 weeks (explicit exception to since-launch) | `sql/q01.sql` + pandas recomputation | Incl.-test sensitivity (required, value TBD in build) | Census | verify-in-build |
| A-04 | Q10: 3,702 duplicate rows removed (headline) | Duplicate rows in raw file by order_id+status (3,477 delivered + 123 cancelled + 102 refunded) | Raw file | Raw duplicate census, reconciled to waterfall step 3,685 | Exact-row dedup 1,133 (trap — labelled alternative only); waterfall-step-only 3,685 as headline | Census | verify-in-build |
| A-05 | Q11: 102,224 raw rows UTC-stamped | `legacy_pos` / `Z` suffix, perfect 1:1 in spec tests | Raw rows | Raw query + source-system cross-tab | Counting post-cleaning (wrong population) | Census | verify-in-build |
| A-06 | Ignoring timezone flips 17,710 raw night/day classes; 15,602 cleaned delivered; naive night share ≈13.7% vs correct 16.89% | Class under naive local-time read vs IST-aware instant, half-open [00,04) | Name the population every time (raw vs cleaned delivered) | Timezone canaries: pre-launch night orders = 0; hrs 04–05 empty for delivered/cancelled (899 refund rows there — scope canaries by status) | — | Census | verify-in-build |
| A-07 | City spellings 13 variants → 4; 0 mismatches vs store city after mapping | Explicit alias map, unmapped fails loud | Cleaned orders joined to stores dim | M1 table; referential-integrity test | Silent fuzzy match (forbidden) | Census | verify-in-build |
| A-08 | Test orders 917 (`C_TEST_QA`, GMV ₹1) | Test-customer rows removed first in waterfall | Raw | Rule ledger | Range tests unscoped: discount>GMV = 10,299 incl. refunds (scope post-test-drop, delivered only) | Census | verify-in-build |
| A-09 | Refunds: 10,128 raw rows; ID = original + `-R` (literal join 0 matches, strip suffix 100%); partial, fraction ~20–100%, mean ≈60%; refund ts = original +6.00h | Negative rows, status REFUNDED, linked by stripped ID | Raw refund rows; 10,005 after cleaning | Refund linkage test | Literal-ID join (silently drops all refunds) | Census | verify-in-build |
| A-10 | Statuses raw: DELIVERED 321,328 / REFUNDED 10,128 / CANCELLED 8,793 | As-received status counts | Raw | M1 before/after table | Delivered-only counts presented as raw (population slip) | Census | verify-in-build |
| A-11 | Calendar: 112/112 dates have delivered orders, Mon 3 Aug–Sun 22 Nov 2026; launch Mon 28 Sep, launch weeks = calendar weeks; boundary mass ≈0 (00:00:00 one row, 04:00:00 none) | Prove, do not assume; half-open convention unit-tested synthetically | Cleaned delivered | Spine test 16×56 | Assuming week alignment | Census | verify-in-build |

## B. The 12 questions (M3, answer-key checked)

Wording per `questions.md`; each answer table row must carry definition + population
in words, not just a number. SQL and pandas must agree exactly.

| ID | Claim (preliminary, verify-in-build) | Definition | Population | Source | Alternative | Estimand / type | Status |
|---|---|---|---|---|---|---|---|
| B-01 | Q1 = A-03 (316,981) | See A-03 | All 16 weeks | q01 | Since-launch count (wrong window) | Census | verify-in-build |
| B-02 | Q2 net GMV by city since launch, ranked; total ₹95,121,024.41, city-sum diff ₹0.00 | Net GMV = GMV − refunds **only** (Q2 parenthetical is the formula); refunds attributed to original order's city | Cleaned delivered since launch + linked refunds | q02; ranking-robustness check | GMV − refunds − discounts (cuts ₹20.1 lakh / 2.07%, ranking unchanged — sensitivity only); refund-ts city attribution | Census | verify-in-build |
| B-03 | Q3 night share 16.89% | Night delivered / all delivered, IST-aware | Cleaned delivered since launch | q03 + timezone canaries | Naive-tz ≈13.7% (error, shown only as trap magnitude) | Census | verify-in-build |
| B-04 | Q4 AOV night vs day (values TBD in build; day since-launch ₹575.30) | AOV = gross GMV per delivered order; refund handling stated explicitly | Both since launch (settled §1A) | q04 | Day all-16-wk ₹576.04 (Δ tiny, still wrong window); net-of-refund AOV unlabelled | Census | verify-in-build |
| B-05 | Q5 on-time night 80.31%, day 66.58% (since launch) | Delivered ≤ promised minutes; promise asymmetry disclosed: night 100% 15 min, day 100% 10 min; night mean minutes 12.51 vs day 9.12 travel with headline | Cleaned delivered since launch, both arms | q05 | Strict < : night 71.66% (2,539 night orders exactly at promise) — sensitivity; day all-16-wk 66.55% | Census | verify-in-build |
| B-06 | Q6 margin/order night −₹21.52, day ₹97.17 (since launch) | Cost-sheet-literal headline: 0.22×(GMV−discount)+fee − rider(placed hr IST) − ₹7 packaging − night store cost over 16×56 grid incl. zero-order store-nights (prelim. zero-order = 0, grid still required as proof) | Cleaned delivered since launch; cancelled excluded, stated; day store cost = 0 as specified | q06 + margin build-up, residual 0 | Refund-adjusted night ≈ −₹24.36 (= −21.52 −2.84, decision track, row C-02); day all-16-wk ₹97.33; all-28-store scope ≈ −₹74.20 | Census | verify-in-build |
| B-07 | Q7 worst city Hyderabad ≈ −₹52.14/night order | Per-city store allocation (city's own 4 stores × 56 nights ÷ city's night orders) | Night delivered since launch, by city | q07 | Pooled allocation flips worst to Gurugram ≈ −₹22.55 — sensitivity, rank flip must be disclosed | Census | verify-in-build |
| B-08 | Q8 night repeat 85.72% of 8,968 night customers | Of customers with 1+ **night** order since launch, % with 2+ **night** orders; answer table must carry the words "night orders" | Customers, since launch; censoring caveat (wk-1 cohort 95.2% vs wk-8 14.9%) + cohort view | q08 | 2+ any orders since launch 97.97% (largest fork — sensitivity only) | Census (censored cohort — not a habit measure) | verify-in-build |
| B-09 | Q9 refund rate night 2.72%, day 1.810% (since launch) | Refunded GMV as % of GMV; refund attributed to **original order's** night/day | Cleaned delivered since launch + linked refunds | q09 | Refund-timestamp attribution: night 3.71% (larger unflagged fork — sensitivity); day all-16-wk 1.808% | Census | verify-in-build |
| B-10 | Q10 = A-04 (3,702 headline, reconciled to 3,685) | "Did you remove" verb makes reconciliation mandatory in answer table | Raw → waterfall | q10 | 1,133 exact-row; 3,685 unreconciled | Census | verify-in-build |
| B-11 | Q11 = A-05 (102,224) | Raw UTC rows | Raw | q11 | Post-cleaning count | Census | verify-in-build |
| B-12 | Q12 lift +14.85% pooled (means TBD in build) | ITT night orders per **assigned** user, since launch; lift from unrounded means | All 42,000 assigned (free 21,098 / control 20,902) | q12 + experiment module | Lift from 2dp means +15.38% (rounding trap — named reconciliation check); per-converter denominator (post-treatment, forbidden as headline) | Inference (ITT) | verify-in-build |

## C. Margin / unit economics (M2) and scenario claims

| ID | Claim (preliminary, verify-in-build) | Definition | Population | Source | Alternative | Estimand / type | Status |
|---|---|---|---|---|---|---|---|
| C-01 | Night margin +₹48.71 before store cost, −₹21.52 after (store cost ₹70.23/order) | Dual presentation always; sign flip is the story, never quote one without the other nearby | Night delivered since launch | Margin waterfall ₹/order + totals, night/day gap bridge | Before-store quoted as "profitable" (overclaim) | Census | verify-in-build |
| C-02 | Refund-adjusted decision margin ≈ ₹2.84/night order below literal (≈ −₹24.36) | Literal minus linked refunds; memo decision track | Night delivered since launch | `margin_refund_adjusted_before_store` − store allocation | Single-track reporting (hides fork) | Census | verify-in-build |
| C-03 | Density 32.75 orders/store-night actual | Night orders ÷ 896 store-nights (16×56) | Since launch | Store-night grid | Per open-store-night with zero nights dropped (prelim. none, still state) | Census | verify-in-build |
| C-04 | Break-evens, regime-labelled: current mix 47.22 (+44% density); all-pay-₹25 37.02; free-group ≈61.7; refund-adjusted ≈50.1 orders/store-night | Orders/store-night at zero margin, mix/fee held per regime | Since-launch mix per regime | Margin module; tornado over store/rider/GMV/22%/fee | Unlabelled "47-order break-even" applied to all-pay regime (regime slip) | Scenario | verify-in-build |
| C-05 | Scenario table: current −₹21.52 @32.75; all-pay-₹25 unchanged volume −₹8.10; pooled lift removed −₹13.34 @30.47; then ×1.2 −₹0.76 @36.57; break-even 37.02 = 1.215× no-waiver volume; forward run-rate wks 7–8 ≈ −₹10.38 @31.72 | Every base regime + frame (retrospective vs forward) labelled; ₹25 fee on previously waived orders only (fee verified: night control 100% ₹25, free 100% ₹0, day 100% ₹15, zero exceptions); AOV/mix constant (composition sensitivity −₹13.49…−₹13.21); store cost fixed; reversibility unidentified | Night since launch (retrospective) / wks 7–8 (forward) | Scenario module | **Withdrawn:** "+₹3.61 at ×1.2" (growth on waiver-inflated volume; needs 1.29× no-waiver) — must not appear anywhere; naive ÷1.149 lift removal (wrong; correct −13.34 not −13.35) | Scenario | verify-in-build |
| C-06 | Retrospective 8-wk night loss ≈₹6.32 lakh current; ≈₹3.64 lakh no-waiver pooled-lift-removed | Historical totals, frame labelled; never mixed with forward run-rate | 8 wks since launch | Scenario module | Frame-mixed single loss figure | Scenario (retrospective) | verify-in-build |
| C-07 | Waiver removal helps in all branches, fixes nights in none (−8.10 → −10.4 → −13.35 honest range) | Across C-05 branches | — | Memo evidence | "Removing waiver makes nights profitable" (false in every branch) | Scenario | verify-in-build |
| C-08 | Store-cost avoidability flip ≈69.4% (65.3% refund-adjusted) | Share of ₹2,300/store/night that must be avoidable for closing to pay, before spillover | Night programme | Memo decision logic | 100%-avoidable assumed silently | Scenario | verify-in-build |
| C-09 | Closing spillover: ever-night users' day margin pool ≈₹29.94 lakh/8wk; closing flips if it destroys >21.1% (100% avoidable) or >7.3% (80%) | Day margin of ever-night users; randomised waiver→day bound does **not** identify closing effect (no no-nights control) — price as explicit assumption | Ever-night users, since launch | Halo module | Spillover ignored / halo null quoted as closing safety | Scenario | verify-in-build |
| C-10 | Consolidation: 4→3 stores load 32.7→43.7 (inside observed range); 4→2 →65.5 mean, Bengaluru ≈89.9 beyond observed max 66; 10-store plan (3/3/2/2) ≈+₹4.82/order @100% retention, break-even retention ≈90.1% | Retention-% sensitivity + pilot requirement; **not data-proven**: no geography/capacity/shift data; load–on-time corr ≈0.00 is absence of mechanism, not headroom; test vs 15-min night promise | Per-city night demand | Consolidation sensitivity | "Data shows we can consolidate" (overclaim) | Scenario | verify-in-build |
| C-11 | Only ≈141/896 store-nights margin-positive (Bengaluru 98/224, Mumbai 42/224, Hyderabad 1/224, Gurugram 0/224); weekday flat, no weekend rescue | Store-night margin >0 count | 896 store-nights | Grid mart | City means quoted without distribution | Census | verify-in-build |
| C-12 | Hour-band × city margin (M2 grid) | Fully-loaded only for whole-night bands; before-store labelled otherwise; bands frozen §6 | Since launch | M2 tables/charts; identical bands in SQL/pandas/dashboard | Fully-loaded margin on partial bands via silent pro-rata (allocated variant ≈₹5/order swing on group margin — labelled sensitivity only) | Census | verify-in-build |
| C-13 | Promo/NIGHT15 economics (values TBD in build) | Discount/promo lever analysed explicitly alongside footprint and fee | Night delivered since launch | Margin module | Promo ignored (first-pass gap) | Census/Scenario | verify-in-build |
| C-14 | Calendar-end sensitivity: ±1 night moves margin ≈∓₹1.25/order | Spine end choice stated | Grid | Sensitivity table | Unstated spine end | Census sensitivity | verify-in-build |

## D. Experiment (M4) claims

Identification boundary: waiver randomised, night availability not. Subgroups are
**exploratory** (prototypes inspected first — never "pre-specified/pre-registered").
One primary method per estimand; others sensitivity. Assigned-user denominator always;
never order-level inference for user-level assignment.

| ID | Claim (preliminary, verify-in-build) | Definition | Population | Source | Alternative | Estimand / type | Status |
|---|---|---|---|---|---|---|---|
| D-01 | Assignment 21,098 free / 20,902 control; SRM + balance: signup SMD ≈+0.026, pre-active +1.05pp (SMD ≈0.031), both ≪0.1; adjustment moves estimate ≤0.0003 | SMD-first balance, not p-value fishing; joint significance = independent small draws | 42,000 assigned | Experiment module; placebo suite (pre-launch, fake launch, day negative control); CUPED ≈40% var. reduction day, useless night | "Randomisation failed" from p-values alone | Inference (diagnostic) | verify-in-build |
| D-02 | Co-primary: ITT night orders/assigned user (B-12, +14.85% pooled); conversion (any night order); margin/assigned user pre-store + refund-adjusted (allocated-store spread ≈−₹12.02…−₹19.26/user by rule) | Claim-settling estimands, CIs required | Assigned users since launch | Experiment module | Converter-only frequency/AOV as causal (Tier-2 descriptive, post-treatment selection; AOV inference resamples all assigned) | Inference (ITT) | verify-in-build |
| D-03 | Fee forgone ≈₹193.29/incremental order; incremental margin ≈−₹129/incremental order, bootstrap CI ≈[−₹212, −₹88] | Ratio estimands, bootstrap CIs | Assigned users since launch | Experiment module | Ratio of rounded means; CI omitted | Inference (ratio) | verify-in-build |
| D-04 | Novelty decay: weekly lift +36.6% → ≈0%; wks 7–8 ≈+3.7% (CI incl. 0), wk 8 −0.03%, wks 5–8 +7.46% (CI excl. 0); control flat 0.079–0.085/wk, free falls 0.108→0.084 | Steady-state is its own estimand with window stated; show full window table; common calendar shocks cancel in contrast — decay needs a differential mechanism; decay measured, novelty is interpretation | Assigned users by week since launch | Weekly lift table | "Decayed to zero" unwindowed; calendar-shock story without differential channel; "pre-registered" | Inference | verify-in-build |
| D-05 | Heterogeneity: city n.s.; prior-inactive lift larger but decaying (exploratory interaction) | Multiplicity family declared, no confirmatory language; MDE for every null ("effect smaller than X") | Assigned users | Subgroup cuts | Confirmatory subgroup claims | Inference (exploratory) | verify-in-build |
| D-06 | On-time by group identical — no congestion signal | Capacity/on-time check | Night delivered since launch by group | Experiment validation | Congestion claimed from load alone | Census/Inference | verify-in-build |

## E. Dashboard (M5), memo (M6), bonuses, summary claims

| ID | Claim | Definition | Population | Source | Alternative | Estimand / type | Status |
|---|---|---|---|---|---|---|---|
| E-01 | Dashboard default view = answer table exactly; exhaustive single-select filter parity (prelim. prototype 405 combinations, 0 failures — recount in build; spec also cites 945-state framing, reconcile) | Single-select-or-all for city/hour band/week/group; two always-visible margin KPIs (before-store every slice; fully-loaded only whole store-night unions, else unavailable + reason); repeat default = Q8 exactly, filtered repeat labelled within-slice; drill-down stops at store-night aggregates, no order-grain/PII | Aggregates only (`dashboard_data.json`, no PII) | Streamlit (scored M5); Cloudflare twin supplementary only, never claimed as M5 | Multi-select (≈172k states, breaks repeat/store-cost semantics); one KPI silently changing meaning; Looker mirror claimed identical (demoted fallback w/ support matrix if used at all) | Census (parity) | verify-in-build |
| E-02 | CFO memo: two decisions (programme footprint; fee waiver), 3 traced evidence pieces, risks, quantified reversal triggers | Every memo number traces to a row above + `metrics.json` key; standalone 1 page reproduced verbatim in report | — | Memo | One blurred decision; untraced numbers | Decision (scenario-based) | verify-in-build |
| E-03 | Day-halo bonus: waiver→day effect with money bound (values TBD in build) | Waiver effect on day orders, **not** night-service effect; bound stated in ₹ | Assigned users | Bonus module | Halo null = "closing nights is safe" (unidentified, C-09) | Inference | verify-in-build |
| E-04 | 4-week forecast: scenario form only (waiver continues vs withdrawn), rolling-origin backtest, prediction intervals, tied to break-even density | Withdrawal reversibility assumption stated; reversion not identified; MASE + interval coverage (21/21 = too wide); leakage test | Night demand, 56 nightly points | Bonus module | Point forecast as fact; GBM/hierarchy on 56 points | Forecast | verify-in-build |
| E-05 | Ask-the-data chat: ship only if pre-declared correctness gate passes, else documented reasoned skip | Intent-to-template only, no free-SQL fallback; displayed SQL+definition; refusal behaviour; held-out adversarial eval; separate deployment; budget cap/deterministic fallback | Gold set 60–100 Qs incl. refusal/trap/injection | Bonus gate | Chat contradicting M3 (blocking defect) | Evaluation | verify-in-build |
| E-06 | 3-line summary: byte-identical in portal/README/report p.1, line-count checked, no preliminary numbers, written last in Ankit's words | From registry only | — | README/report/portal | Draft variants (A/B/C in spec) submitted as-is | Claim summary | verify-in-build |
| E-07 | Repo description exactly: "Are midnight-to-4 AM grocery orders making or losing money? Unit economics, a free-delivery experiment readout, and a live dashboard on 340k messy orders." | BUILD_INTERFACE frozen; no contest mention in repo name/description/README title | Public repo | Coordinator | Paraphrased description | Metadata | verify-in-build |

## Unregistered-claim sweep (integration)

Grep report/memo/README/dashboard strings for numerals and ₹/% figures; each hit must
map to a row ID. Known withdrawn figures that must return **zero hits** as headlines:
+₹3.61 scenario, −13.35 (rounding variant; −13.34 is headline), +15.38% Q12,
13.7% night share (except labelled trap), 97.97% Q8 (except labelled alternative),
71.66% on-time (except labelled sensitivity), 3.71% night refund (except labelled
sensitivity), 1,133 duplicates (except labelled alternative), −₹74.20 (except labelled
store-scope sensitivity). See `audit_review.md` §4 for the full grep list.
