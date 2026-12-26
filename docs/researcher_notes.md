# Researcher notes — Zippto Night Owl

Internal differentiation and framing notes for the report/memo/dashboard. All dataset figures below are preliminary values from prototype re-derivation, each tagged for substitution from `outputs/metrics.json` once the pipeline lands. No figure here is a submission value until substituted and traced.

## Where the differentiation actually is

Correctness is the floor: the 12 questions are answer-key checked and the planted traps (UTC/IST mix, duplicates that are not exact-row duplicates, refund rows with `-R` IDs, test orders, city spellings) are findable by any careful entrant. Judgment is the ceiling. Ranked levers, in the order they should show up in the artefacts:

1. **Transparent fork handling with reasoned headline bets.** Every ambiguous definition gets one headline choice argued from the brief/`questions.md`/cost-sheet wording, plus the alternative value in a sensitivity appendix. Sensitivity tables support judgment points; they do not rescue answer-key points, so the headline bet is the stake and must be defended in writing (see fork table in `report/report.md` Appendix A).
2. **Break-even density economics with a per-capita city view** (below). This is the finding that flips the naive recommendation.
3. **Steady-state experiment reading instead of pooled lift.** Pooled +14.9% is the number a shallow readout headlines; the weekly decay and window table are the senior result.
4. **Sensitivity habits:** regime-labelled break-evens, avoidability/spillover flip thresholds, retention-gated consolidation. Every recommendation carries the condition that would reverse it.
5. **Dashboard exactness under filtering:** numbers that reconcile to the answer table at default and stay semantically honest under filters (before-store vs fully-loaded margin never silently swapping meaning).
6. **AI log with receipts** (M7): contemporaneous, own process only, one reproduced error.
7. **Bonus quality over presence:** a bounded halo null beats a decorative forecast; a gated chat that is withheld with reasons beats a broken demo.

What top submissions likely do: nail the traps, clean dashboard, pooled lift, city ranking read at face value, memo that says "nights lose money, consider closing Hyderabad." What fewer will do: separate waiver from programme estimands, price store-cost avoidability and day spillover, bound a halo null in money, notice the per-capita flatness, or correct the scenario arithmetic that double-counts the waiver lift. Those five are the report's spine. Do not dilute them with architecture theatre (no semantic-layer compiler, no free-SQL chat, no hierarchical forecast on 56 nightly points) — each adds walkthrough exposure without rubric reward.

## Per-capita city economics (the reframing finding)

- Night margin per order by city (per-city store allocation) ranks Hyderabad worst at about −₹52.14. Read naively: exit Hyderabad.
- But night demand **per assigned customer** is flat across cities: about 0.68–0.71 night orders per customer and conversion about 21% everywhere, while customer bases differ roughly 2:1 against an identical four night-enabled stores per city.
- So the city margin ranking is largely arithmetic: the same fixed ₹2,300/store/night × 4 stores divided by very different order volumes, where volume differences track base size, not per-capita appetite. Only about 141/896 store-nights were margin-positive (Bengaluru 98/224, Mumbai 42/224, Hyderabad 1/224, Gurugram 0/224).
- Correct recommendation shape: consolidation or base growth, city by city, retention-gated — not city exit. A city-specific 10-store plan (3/3/2/2) is about +₹4.82/order at 100% retention, break-even retention about 90.1%; 4→3 stores lifts mean load 32.7→43.7 orders/store-night (inside observed range), 4→2 → 65.5 with Bengaluru about 89.9 beyond the observed max 66.
- Caveats that must travel with it: no geography/capacity/rider-shift data exists, so absorption within the 15-minute night promise cannot be proven from this dataset; load–on-time correlation about 0.00 is absence of mechanism, not headroom. Frame consolidation as a retention-% sensitivity plus pilot requirement, never as data-proven.
- Allocation fork warning: pooled (cross-city) store allocation flips the worst city to Gurugram at about −₹22.55. Per-city allocation is the headline because store cost is incurred per store in a city; the pooled variant is a labelled sensitivity. Anyone quoting a city ranking without naming the allocation is quoting an artefact.

## Promo lever (NIGHT15) — the unexamined third lever

- A `NIGHT15` promo code exists in the data and was not analysed in first passes. Footprint and fee are two levers; promo/discount is a third, and the memo's decision structure should name it explicitly (footprint / fee / promo) even if the recommendation is "untested, test it properly."
- What to measure before claiming anything: promo incidence by hour band/city/experiment group, discount per promo order, margin before store cost for promo vs non-promo night orders, and interaction with the waiver (does promo stack on free delivery, and for whom). Discount enters net revenue as 22% × (GMV − discount) + delivery fee, so a discount rupee costs 22 paise of net revenue, not a rupee — promo economics are cheaper than they look, which is exactly why they need measuring rather than assuming.
- Identification warning: promo use is self-selected, not randomised. Promo-vs-not comparisons are descriptive. The only causal statement available is about the randomised waiver; a promo recommendation must be framed as a proposed randomised test (targeted, steady-state readout), not as an observed effect.
- Also verify the discount-field definition (promo discount vs total discount) before margin is finalised — it is a named margin fork.

## Estimand boundary (apply everywhere, no exceptions)

- **Randomised:** the delivery-fee waiver, assigned per user (`free_delivery` 21,098 / `control` 20,902). The experiment identifies waiver effects: night orders per assigned user, conversion, margin per assigned user, and the waiver's effect on day ordering (halo).
- **Not randomised:** night availability itself. There is no no-nights control city, store or user group. Therefore: whether nights build habit, whether closing nights destroys day orders, and whether the programme (vs no programme) is worth it are **unidentified** by this design. They can be bounded, assumed explicitly, or piloted — not read off the experiment.
- Every causal sentence in report/memo/dashboard must carry its estimand ("the waiver caused…", never "nights cause…"). Descriptive comparisons (night users vs others, promo vs non-promo, converters' frequency/AOV) must be labelled non-causal / post-treatment-selected.
- Novelty language: decay is measured; "novelty wearing off" is the leading interpretation. Both groups share calendar weeks, so common calendar shocks cancel in the contrast (control flat about 0.079–0.085/week, free group falls 0.108→0.084); any calendar story must name a differential channel. Subgroup cuts (city, prior-inactive) are exploratory — prototypes were inspected before cuts were chosen — and must not be dressed as pre-specified.
- Census vs inference: margin arithmetic over the observed 8 weeks is a population quantity; uncertainty language belongs to forward-looking claims (steady state, forecast, pilot retention), not to the waterfall.

## Claims to avoid (overclaim register, researcher cut)

- "Nights lose money, close them" — ignores avoidability (flip at about 69.4%) and day spillover (pool about ₹29.94 lakh/8wk; flips at >21.1% destruction at 100% avoidability, >7.3% at 80%).
- "Free delivery lifts night orders 14.9%, keep it" — pooled lift, decaying, no conversion effect, about −₹129 incremental margin per incremental order, about ₹193 fee forgone per incremental order.
- "Lift has decayed to zero" without a window — weeks 5–8 about +7.5% with CI excluding 0; week 8 alone about −0.03%; weeks 7–8 about +3.7% CI including 0. Show the window table.
- "Hyderabad customers don't want nights" — per-capita demand is flat; footprint/base mismatch (above).
- "Consolidation will hold service levels" — no geography/capacity data; 15-minute night promise untested at consolidated loads.
- "Night users order more by day, so nights build habit" — descriptive, self-selected; the randomised halo contrast is null within a money bound, and even that bounds only the waiver.
- "On-time is better at night" without the promise asymmetry — night 80.31% vs a 15-minute promise, day 66.58% vs 10 minutes; mean delivered minutes worse at night (12.51 vs 9.12).
- "Repeat rate 85.72% proves habit" — cohort censoring: week-1 cohort 95.2% vs week-8 cohort 14.9%; late cohorts have had no time to repeat.
- Any external quick-commerce benchmark as a night-margin norm — secondary sources with definition gaps; not usable as a norm in the submission.
- Any cardinal score prediction, bonus-split assumption (the +30 split is unstated; never assume 10/10/10), or pay/placement claim. Marketing ceilings are not planning inputs.
- The withdrawn scenario: "all-pay-₹25 plus 20% growth → +₹3.61/order" double-counts waiver-inflated volume. Correct chain: −₹21.52 current → −₹8.10 all-pay-₹25 same volume → −₹13.34 lift removed → −₹0.76 then ×1.2 growth on the no-waiver base; break-even 37.02 orders/store-night = 1.215× no-waiver volume.
