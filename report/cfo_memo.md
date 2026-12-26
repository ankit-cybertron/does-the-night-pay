# <img src="../assets/owl.svg" alt="Night owl" width="56" align="absmiddle" /> CFO memo — Zippto Night Owl: two decisions, not one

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
