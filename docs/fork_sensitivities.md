# Fork sensitivities — Zippto Night Owl

**Status at writing (27 Dec 2026, pre-integration):** No build outputs existed
(`outputs/` empty, no `metrics.json`). All values are **preliminary from the v4
prerequisite spec (§§1A, 2, 4, 7–9), labelled `verify-in-build`**. The coordinator
must replace each preliminary value with the pipeline value (and `metrics.json` key)
at integration; any value that moves must be explained, not silently overwritten.
**Pending integration audit** (see `audit_review.md` §6).

Reading rule: **Headline** is the single answer-table / memo / dashboard-default
choice, argued from brief / `questions.md` / cost-sheet wording. **Alternative** is
shown only as a labelled sensitivity. Sensitivity tables support M2/M4/M6 judgement;
they do not rescue M3 answer-key points, so headline choices carry the stakes.
"Decision change" = would the CFO decision (programme footprint / fee waiver) flip
under the alternative?

## Master fork table

| # | Fork | Headline + source wording | Alternative | Headline value* | Alternative value* | Delta* | Decision change? |
|---|---|---|---|---|---|---|---|
| F-01 | Q10 duplicates | 3,702 duplicate rows in raw file (order_id+status), reconciled to waterfall step 3,685 (17 duplicates inside test rows). Source: Q10 "How many duplicate order rows did you remove?" — verb makes reconciliation mandatory | (a) Waterfall step only 3,685 as headline; (b) exact-row dedup 1,133 (trap: app/legacy copies differ in city spelling/source/timestamp format) | 3,702 (3,477 delivered + 123 cancelled + 102 refunded) | (a) 3,685; (b) 1,133 | (a) −17; (b) −2,569 | No — answer-key risk only. Note: order_id alone also removes 3,702 here (refund IDs carry `-R`); ship order_id+status as safer semantics, do not claim alternative deletes refunds on this file |
| F-02 | Q9 refund attribution | Attribute refund to **original order's** night/day (and city for Q2). Source: "Refunds are separate negative rows linked by order_id" + refund rate "for night and for day orders" | Attribute by refund timestamp (original +6.00h, pushes night refunds into morning) | Night 2.72% | Night 3.71% | +0.99pp night | No sign flip, but largest unflagged fork: alternative makes nights look ~36% worse on refunds. Day headline 1.810% (since launch); alternative day value TBD in build |
| F-03 | Q5 on-time boundary | ≤ promised minutes. Source: "delivered within the promised minutes" | Strict < promised | Night 80.31%; day 66.58% | Night 71.66% (2,539 night orders exactly at promise); day TBD in build | −8.65pp night | No — but headline must travel with promise asymmetry (night 100% 15 min vs day 100% 10 min) and worse night mean minutes (12.51 vs 9.12), else 80.31% misleads. No gaming spike at promise (state it) |
| F-04 | Margin refund treatment (dual track) | **Headline (Q6/Q7):** cost-sheet-literal (refund treatment as cost sheet implies). **Decision (memo):** refund-adjusted. Both shown everywhere margin is decision-relevant | Single track either way | Night −₹21.52/order literal | ≈−₹24.36 refund-adjusted (−₹2.84/order) | −₹2.84 | No flip (negative both ways); break-even density moves 47.22 → ≈50.1, avoidability flip 69.4% → 65.3%. Fork is a reasoned bet about the answer key, argued in writing — not a derivation |
| F-05 | Store scope | 16 night-enabled stores only (4/city) × 56 nights = 896 store-nights, incl. zero-order nights (prelim. zero-order = 0; grid is the proof for Q6 clause) | All 28 stores charged ₹2,300/night | Night −₹21.52/order (store cost ₹70.23/order; +₹48.71 before store cost) | ≈−₹74.20/order | ≈−₹52.68 | No flip (more negative), but magnitude triples the loss story — scope must be stated wherever −21.52 appears. ±1 spine night ≈∓₹1.25/order |
| F-06 | Store-cost allocation (Q7) | Per-city grid: city's 4 stores × 56 nights ÷ city's night orders | Pooled allocation across all cities | Worst: Hyderabad ≈−₹52.14/night order | Worst flips to Gurugram ≈−₹22.55 | Rank flip | **Yes, for footprint targeting:** pooled allocation points consolidation at the wrong city. Per-city is headline; pooled shown only to disclose rank fragility. Dashboard filtered fully-loaded margin only for whole store-night unions; pro-rata allocated variant (≈₹5/order swing on group margin) labelled sensitivity only, never headline |
| F-07 | Net GMV (Q2) | GMV − refunds **only**. Source: Q2 parenthetical "(GMV minus refunds)" is the formula; Q6 names discounts separately. Settled §1A — not an open gap | GMV − refunds − discounts | Total ₹95,121,024.41 (city sum diff ₹0.00); ranking TBD in build | Cuts ₹20.1 lakh (2.07%), ranking unchanged | −2.07% | No — ranking robust; state formula in answer table so marker need not guess |
| F-08 | Q8 repeat definition | 2+ **night** orders since launch, of customers with 1+ night order. Source: title "night repeat rate" + antecedent + ellipsis. Answer table must carry the words "night orders" | 2+ any orders since launch | 85.72% of 8,968 night customers | 97.97% | +12.25pp | No direct flip, but alternative inflates "habit" story Growth wants. Largest stakes fork. Censoring caveat mandatory either way (wk-1 cohort 95.2% vs wk-8 14.9%); dashboard default repeat = Q8 exactly, filtered = within-slice labelled |
| F-09 | Day window (Q4/Q5/Q6/Q9) | Day = since launch, same window as night. Source: each question ends "…night orders and day orders **since launch**"; Q1 "(all 16 weeks)" marks the exception. Settled §1A | Day = all 16 weeks | Day AOV ₹575.30; on-time 66.58%; margin ₹97.17; refund 1.810% | AOV ₹576.04; on-time 66.55%; margin ₹97.33; refund 1.808% | Tiny (≤₹0.74 AOV, ≤0.16 margin) | No — stakes tiny, but window must be stated per answer; mixing windows is a walkthrough trap |
| F-10 | Scenario regimes (fee waiver) | Regime- and frame-labelled table (below). ₹25 fee verified in data (night control 100% ₹25, free 100% ₹0, day 100% ₹15, zero exceptions); fee applied to previously waived orders only; AOV/mix constant; store cost fixed; reversibility unidentified | Withdrawn v3 headline: all-pay-₹25 × volume ×1.2 → +₹3.61 (growth applied to waiver-inflated volume) | See regime table | +₹3.61 requires 1.29× no-waiver volume | Sign flip vs honest −₹0.76 | **Yes — this is the decision fork.** Honest branches: waiver removal helps in all, fixes nights in none. +3.61 must return zero hits as a headline anywhere |
| F-11 | Hour bands (M2/M5) | Frozen: Night[00,04) Early[04,06) Morning[06,12) Afternoon[12,17) Evening[17,22) Late[22,24), identical in M2/M5/SQL/pandas. Brief does not define bands — consistency requirement, not answer-key item | Any other banding; v3 had two inconsistent state counts (945 vs 405) | Fully-loaded margin only whole-night bands; before-store labelled otherwise | Partial-band fully-loaded via pro-rata | ≈₹5/order group-margin swing (allocated variant) | No flip if labelled; unlabelled band margin is a dashboard-divergence defect |
| F-12 | Dedup key | order_id+status after normalisation | order_id alone; exact-row | 3,702 removed | order_id alone also 3,702 on this file; exact-row 1,133 | 0 / −2,569 | No. Defend honestly: do not claim order_id-alone deletes refunds here (`-R` suffix) |
| F-13 | Q12 lift computation | Lift from unrounded ITT means, assigned-user denominator | Lift from 2dp-rounded means; per-converter denominator | +14.85% pooled | +15.38% from rounded means | +0.53pp | No flip; rounding recomputation is a named reconciliation check. Per-converter is post-treatment selection — Tier-2 descriptive only |
| F-14 | Night window boundary | Half-open [00:00, 04:00) IST; launch ≥2026-09-28 00:00 IST | Closed [00:00, 04:00] | Boundary mass ≈0 (00:00:00 one row, 04:00:00 none) — numerically immaterial | Same values prelim. | ≈0 | No. Still unit-test synthetically (00:00/04:00, launch instant, 18:30Z/22:30Z) — walkthrough probe |
| F-15 | Timezone handling | Parse with source timezone (`legacy_pos` = UTC), convert to IST-aware instant. Q11: 102,224 raw UTC rows | Naive local-time read | Night share 16.89%; flips avoided: 17,710 raw / 15,602 cleaned-delivered classes | Naive night share ≈13.7% | −3.2pp share; corrupts every night definition | **Yes if wrong** — top failure mode. Canaries: pre-launch night = 0; hrs 04–05 empty delivered/cancelled (899 refund rows — scope by status) |
| F-16 | Experiment steady-state window | Window stated, full table shown: pooled +14.85%; wks 5–8 +7.46% (CI excl. 0); wks 7–8 ≈+3.7% (CI incl. 0); wk 8 −0.03%; weekly +36.6% → ≈0% | "Decayed to zero" unwindowed; pooled lift as steady state | Decay measured; novelty = interpretation (control flat 0.079–0.085/wk, free 0.108→0.084; common calendar shocks cancel) | Zero or +14.85% as "the" effect | Window-dependent | **Yes for waiver decision:** pooled overstates forward value; wk-8-only overstates decay certainty. Never "pre-registered" — prototypes inspected first |
| F-17 | Closing / avoidability + spillover | Avoidability-conditional decision: flip at ≈69.4% avoidable (65.3% refund-adjusted) **before** spillover; spillover priced explicitly: day pool ≈₹29.94L/8wk, flips if closing destroys >21.1% (100% avoidable) / >7.3% (80%) | 100% avoidable + zero spillover assumed silently | Conditional recommendation with thresholds | Unconditional "close nights" | — | **Yes.** Waiver→day randomised bound does not identify closing effect (no no-nights control) |
| F-18 | Consolidation | Retention-% sensitivity + pilot: 4→3 load 43.7 (in range), 4→2 65.5 mean / Bengaluru ≈89.9 > observed max 66; 10-store (3/3/2/2) ≈+₹4.82 @100% retention, break-even retention ≈90.1% | "Data proves consolidation works" | Sensitivity only — no geography/capacity/shift data; load–on-time corr ≈0.00 ≠ headroom; test vs 15-min promise | Proven saving | — | **Yes if overclaimed.** Frame as pilot-gated |
| F-19 | Dashboard filter algebra | Single-select-or-all (city/hour band/week/group); two margin KPIs (before-store always; fully-loaded only whole store-night unions, else unavailable + reason) | Multi-select; single KPI silently changing meaning; pro-rata headline | Prelim. prototype 405 combinations, 0 parity failures (recount; reconcile vs 945-state framing in spec) | ≈172k states; repeat/store-cost semantics break | — | No decision flip; divergence from report under filters is a top score-damage mode |
| F-20 | Q1 population | Cleaned delivered, all 16 weeks (explicit exception) | Since-launch delivered; incl. test orders | 316,981 | Incl.-test sensitivity TBD in build | TBD | No. Waterfall must close: 340,249 −917 −3,685 = 335,647 = 316,981 + 8,661 + 10,005 |

\* All values preliminary, verify-in-build.

## Scenario regime table (F-10 detail, preliminary, verify-in-build)

Base density: 32.75 orders/store-night current mix; pooled lift +14.85%;
no-waiver density 30.47 (both groups at control rate). Naive ÷1.149 lift removal
is the wrong removal and must not be used.

| Regime | Density (orders/store-night) | Margin/order* | Frame |
|---|---:|---:|---|
| Current (waiver in place) | 32.75 | −₹21.52 | Retrospective 8-wk; total loss ≈₹6.32 lakh |
| All-pay-₹25, volume unchanged | 32.75 | −₹8.10 | Retrospective counterfactual |
| All-pay-₹25, pooled lift removed | 30.47 | −₹13.34 (not −13.35; rounding) | Retrospective; total loss ≈₹3.64 lakh |
| All-pay-₹25, lift removed, then ×1.2 growth | 36.57 | −₹0.76 (not −0.77) | Scenario |
| Break-even, all-pay-₹25 | 37.02 = 1.215× no-waiver volume | ₹0 | Scenario threshold |
| Forward run-rate, weeks 7–8 volume | 31.72 | ≈−₹10.38 | Forward — never mix with retrospective totals |
| ~~All-pay-₹25 ×1.2 on waiver-inflated volume~~ | ~~39.30~~ | ~~+₹3.61~~ **WITHDRAWN** | Double-counts waiver lift; needs 1.29× no-waiver volume |

Assumptions travelling with every scenario figure: ₹25 on previously waived orders
only; AOV/mix held constant (composition sensitivity −₹13.49…−₹13.21 on the
lift-removed branch); store cost fixed at ₹2,300/store/night; reversibility of
waiver removal unidentified by the experiment; refund-adjusted margin ≈₹2.84/order
lower on every branch. Honest range statement: −₹8.10 → −₹10.4 → −₹13.35;
removing the waiver helps in all branches, fixes nights in none.

Break-evens by regime (do not quote unlabelled): current mix 47.22, all-pay-₹25
37.02, free-group ≈61.7, refund-adjusted ≈50.1 orders/store-night. Density and fee
are substitutes; all-pay-₹25 alone still leaves ≈−₹8.10/order at current volume.

## Forks deliberately not opened

- Night = [00,04) IST and since-launch ≥2026-09-28 are brief-fixed, not forks.
- Day store cost = 0 as specified (state it; do not invent a day allocation).
- Cancelled orders excluded from margin population (state it).
- Rider cost by placed hour IST; delivery fee actually collected, not list fee
  (free-group double-count trap).
- Discount = field as defined in cost sheet; promo (NIGHT15) analysed explicitly,
  not netted silently into GMV.
