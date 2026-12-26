# Dashboard content map — does-the-night-pay

Merged from four lenses (analyst, problem-solver, strategist, dashboard-user),
27 Dec 2026. Streamlit live at https://does-the-night-pay.streamlit.app/ in clean white theme; Cloudflare/Lovable twins night theme (theme-only parity difference, same numbers/components). Both twins (Streamlit scored
M5, Cloudflare React) implement this map with identical numbers, recomputed at
runtime from `dashboard_data.json` aggregates.

## Reader journey

A CFO lands, reads the verdict and the decision strip, and can leave in
30 seconds knowing what to approve. An analyst stays, filters a slice, and
drills to the store-nights behind it. A sceptic opens Data quality and
checks whether the numbers deserve trust. Each tab answers one question,
in the order a decision-maker asks them.

## Governing principle

Two decisions, never blended: (1) night programme footprint, (2) fee waiver.
The dashboard is a CFO decision page with an analytics tool underneath: verdict
first 30 seconds, evidence after, caveat attached to the number it qualifies.

## Hero (unfiltered, fixed)

Order: fully-loaded night margin first (the verdict number), before-store
second, density vs break-even third, pooled lift fourth **with decay attached**.
Decision strip directly under: footprint pilot + retention gate; withdraw
waiver/restore fee. Facts strip demoted to one mono line. No eyebrow kicker.

## Filter KPI band (M5, exact order both twins)

City / hour band / week / experiment group, single-select-or-all (keeps repeat
and store-cost semantics exact). KPIs: Orders → GMV (net as sublabel) → AOV →
margin before store (refund-adjusted sublabel) → margin fully loaded → repeat
→ on-time. Fully-loaded only for Night band + All groups, else "Not defined
here" with reason, never pro-rata. Repeat is Q8 exactly only at the default
night slice; filtered repeat labelled within-slice. Empty Early slice shown as
unavailable, not zero.

## Sections (question-led tabs)

1. **Verdict** — Does the night pay? Verdict box, hour-band heat strip
   (margin before store, night outlined), night-vs-day table (promise minutes
   in the same cell as on-time), city drill-down worst-first with
   orders/store-night beside margin, footprint-mismatch reframing (demand per
   assigned customer flat; do not exit a city). Streamlit adds city → store →
   store-night drill-down tables (aggregates only).
2. **Unit economics** — Where does each rupee go, and what density fixes it?
   Margin waterfall, break-even gauge (current vs break-even density, % rise
   needed), store-night histogram, two-decision box, regime-labelled scenario
   table read from the analyst export.
3. **Operations** — Is service the problem? (No.) On-time by band with promise
   asymmetry in the caption, mean minutes, refund rates. Strict-< sensitivity
   as sublabel only.
4. **Experiment** — Did free delivery buy habit? (Novelty, not habit.)
   Estimand boundary first (waiver randomised, availability not), assigned-user
   table, pooled lift only with decay, weekly decay line with 95% CI band,
   fee-forgone and incremental-margin money KPIs. Group filter ignored here.
5. **Data quality** — Can these numbers be trusted? Cleaning waterfall, issue
   catalogue with rows/fix/before-after, definitions block.
6. **Bonus** — fenced last: halo small-positive (CUPED) but immaterial, money bound vs night loss, forecast
   scenarios only, all below break-even. Never headline.

## Demote / never lead with

GMV/AOV/repeat/on-time in hero; pooled lift alone; refund-adjusted margin as
headline (sublabel/decision track); pooled city allocation; SRM/balance/
placebo/subgroups (appendix); any fully-loaded margin for non-night or
single-group slices; causal language for night availability.

## Design system (night ledger)

- Type: Fraunces Variable (display, self-hosted) + IBM Plex Sans (body/data)
  + IBM Plex Mono (measured labels). Tabular numerals everywhere. Streamlit
  embeds the same woff2 files from `app/fonts/`; React bundles via Fontsource.
- Colour: deep ink `#08111F`, navy `#1D3557`, moon-paper `#FBFCFE` on
  `#EDF1F6`, lamplight amber `#E8A33D`, teal `#0E7C7B`, red `#B42318`,
  green `#157347`. Hero is a night sky (lamplight radial + stars), not a
  gradient wash. One memorable element: the break-even gauge.
- Motion: GSAP hero timeline (transform only — numbers never hidden),
  ScrollTrigger reveals, gauge fill, tab settle, hover lift 2px, underline
  draw; Lenis smooth scroll desktop-only. Numeric count-up deliberately
  removed: mid-tween values can be read/screenshotted as wrong numbers.
  `prefers-reduced-motion` disables all of it; owl animation likewise.
- Accessibility: focus rings, 44px+ targets, chart data tables, aria labels,
  contrast-checked heat strip (white text on dark teal cells).

## Frontend skills applied

- frontend_design: subject-grounded identity, anti-template pass, restraint.
- taste_skill: anti-slop copy/hover/hero-entrance rules; photo/one-section
  landing rules not applied (operate-mode dashboard, no stock imagery).
- ui_ux_pro_max: data-dense dashboard + financial typography search results,
  accessibility/touch/chart checklists.
- impeccable: Operate mode, craft floor (no kicker, no side-bar cards,
  tabular numerals, states, contrast). Launcher script absent in this
  install; context read directly instead.
- GSAP core/timeline/ScrollTrigger/react (`useGSAP` + context scope)/
  performance (transform-only, reduced-motion matchMedia)/utils (stagger,
  easing) applied in React twin. GSAP plugins beyond ScrollTrigger (Flip,
  Draggable, DrawSVG…) and gsap_frameworks (Vue/Nuxt) deliberately not used:
  no interaction needs them; extra weight hurts a data page.
- vanta_lenis_motion: Lenis applied per its rules; Vanta WebGL deliberately
  not applied — heavy three.js background would hurt dashboard readability,
  performance and Streamlit parity. CSS starfield/lamplight instead.

## Data-driven guarantee

Every number/label/series comes from `outputs/dashboard_data.json` (merged
from `metrics.json` by `scripts/export_dashboard_extras.py`) at runtime:
React aggregates client-side (`src/aggregate.js`), Streamlit via pandas.
Grep audit: no headline literals or city lists in frontend code.
`cloudflare-twin/scripts/test_aggregate.mjs` mutates the data and asserts
KPIs change; parity script checks 19 values against `metrics.json`.
Exporter emits strict JSON (`allow_nan=False`); empty cells are `null`.

## Lens reconciliation notes

- Strategist: uncertainty line under decision strip, "what could flip this
  decision" risks/reversal panel in Unit economics (both twins), halo evidence
  also inside Experiment (not only Bonus), operations framed as consolidation
  guardrails. Hero keeps pooled lift fourth with decay attached rather than
  replacing it with the 8-week loss, to preserve M5 headline parity.
- Dashboard-user: hero labelled "since launch, unfiltered", KPI row headed
  "This slice", preset chips (Night verdict / Worst city / Reset) and URL-sync
  filters in React twin, undefined-state contrast darkened. Filter order kept
  city-first for Streamlit sidebar parity; sticky rail and twin store-night
  drill-down deferred (Streamlit drill-down remains the deep surface).
- Problem-solver: decision strip above filters, claim/caveat pairing in same
  viewport, empty/not-defined/sample states kept distinct, scenario table now
  data-driven in both twins (was hardcoded in React).
