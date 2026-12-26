# Twin-parity verification checklist

Streamlit (scored M5) vs Lovable React twin. Same aggregates file, same
defaults (All/All/All/All), same labels/footnotes. **Any numeric or semantic
difference is a defect** — log it, fix the twin that drifted, re-check.
Check at desktop (1440px) and mobile (390px); screenshot pairs into
`frontend/screenshots/` (`streamlit_*.png`, `lovable_*.png`).

## States to verify (each: all 7 KPIs + hero cards + slice label)

- [ ] Default All/All/All/All
- [ ] Night band, All else (fully-loaded defined; repeat = Q8 85.7%)
- [ ] Hyderabad + Night + Week 3 + All groups
- [ ] Night + free_delivery (fully-loaded = "Not defined here", group reason)
- [ ] Morning band (fully-loaded undefined, band reason)
- [ ] Early [04,06) (empty state, KPIs unavailable, no zeros)
- [ ] Bengaluru + Night + All weeks + control
- [ ] Week 8 + Night (lift-decay context; experiment tab unchanged by group)

## Per-tab checks

- [ ] Executive: verdict text identical; hour-band chart values/labels;
      drill-down city/store/store-night tables row-for-row
- [ ] Unit economics: waterfall components/order; city margin order+values
      (Hyderabad worst); density histogram mean/break-even lines; scenarios
- [ ] Operations: on-time ≤ vs < sensitivity, promise asymmetry (15 vs
      10 min), refund rates, mean minutes
- [ ] Experiment: assigned denominators, orders/user, pooled lift from
      unrounded means, weekly decay + CI, steady-state note; group filter
      provably ignored
- [ ] Data quality: waterfall counts, issues table, definitions verbatim
- [ ] Bonus: halo/forecast content or identical labelled placeholder
- [ ] Footer: data label/version/source identical; SAMPLE banner present in
      both or neither (never one twin on sample, other on pipeline)

## Formatting / behaviour

- [ ] Indian grouping, ₹ sign placement, decimals per KPI identical
- [ ] Alt-text caption + data table under every chart, both twins
- [ ] Mobile: 2-up KPI grid, filters reachable, no horizontal scroll/clipping
- [ ] Lovable motion: final values exact, ≤600ms, reduced-motion disables;
      Streamlit numbers static and immediate
- [ ] Keyboard/focus order sane; colour never the only encoding (signs/labels)

## Status log

- 27 Dec 2026: Streamlit side verified headless (health 200, AppTest clean on
  default/Hyderabad-Night-W3/Early-empty/Night-free states) on real pipeline
  aggregates; desktop+mobile screenshots captured. Lovable twin pending
  project creation — parity rows above to be ticked once it renders; until
  then Lovable is spec-only and must not be linked as a dashboard.
