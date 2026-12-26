# Frontend — twin-parity dashboards

Two implementations, one design system, one set of exported aggregates:

| Surface | Role | Where |
|---|---|---|
| **Streamlit** (`app/streamlit_app.py`) | **Scored M5 dashboard** (allowed-tools list). Must work alone. | Streamlit Cloud |
| **Lovable React** | Supplementary front door / presentation twin. **Not** the scored link; never published without Ankit's explicit go. | Lovable project `does-the-night-pay` (see `lovable_spec.md`) |

Brief M5 allowed tools (Power BI, Looker Studio, Metabase, Tableau Public,
Streamlit) exclude Lovable, so Streamlit carries the score and Lovable is
insurance/presentation only. Both read the **same** `dashboard_data.json`
aggregates, same filter semantics/defaults, same KPI labels/footnotes.
Any numeric difference between twins is a defect (`parity_checklist.md`).

## React-in-Streamlit decision (merit)

Options weighed: (a) full React custom components with a Node build
(`streamlit-component-lib` + Vite), (b) static prebuilt component,
(c) Lovable-only React front door embedding Streamlit.

Chosen: **(b) + (c)**.

- `frontend/components/kpi_band/index.html` is a committed, dependency-free
  HTML/JS component registered via `components.declare_component`. It speaks
  the Streamlit component postMessage protocol directly (componentReady /
  render / setFrameHeight), so there is **no Node build, no CDN, no external
  request** — Streamlit Cloud serves it as-is from the repo, identical to the
  local headless test. A Vite build would add a toolchain Ankit must explain
  in the walkthrough and a stale-bundle risk for zero numeric benefit.
- It is **progressive enhancement only**: it renders the hero/KPI band from
  values passed in by Python. Every number it shows is also rendered natively
  in the KPI row below; all filters, KPIs, tabs and drill-down are native.
  If the component fails, M5 is unaffected (try/except → native title).
- No number exists only in React, in either twin.
- Lovable twin adds animation polish (count-ups, chart transitions, hover)
  under the rules in `lovable_spec.md`: final state readable immediately,
  `prefers-reduced-motion` respected, animation never delays a number.

## Shared design system

- Palette: ink `#14213D`, night navy `#1D3557` (hero/sidebar `#0B1526`),
  amber `#E8A33D` (accent, sparing), teal `#0E7C7B` (day/positive series),
  red `#C0392B` (negative margin), green `#1E8449` (positive margin),
  muted `#64748B`, grid `#E2E8F0`. Same constants in `zippto/charts.py`
  (matplotlib report figures), Streamlit CSS/Plotly, component HTML, Lovable.
- Type: system sans stack; tabular numerals for every figure; Indian digit
  grouping (`₹1,39,40,154`); ₹ with sign before symbol (`-₹21.52`).
- Components: hero band (kicker, verdict title, 4 headline cards) → slice
  label → 7 KPI cards → tabs (Executive, Unit economics, Operations,
  Experiment, Data quality, Bonus) → chart + alt-text caption + data-table
  expander for every chart → footer with data version/source.
- KPI cards: label (uppercase), value, one-line definition note; top border
  colour encodes sign; "Not defined here" state for fully-loaded margin
  outside whole store-night unions (grey, reason in note — never blank/zero).
- Empty slice (e.g. Early [04,06)): explanatory info box, KPIs unavailable,
  never fabricated zeros. Loading: skeleton/spinner only, numbers appear
  whole.
- Mobile: KPI grid 2-up ≤640px, sidebar auto-collapsed, tabs scroll.

## Data contract (`outputs/dashboard_data.json`, aggregates only, no PII)

App preference order: `outputs/dashboard_data.json` (pipeline) →
`outputs/tables/kpi_cube.csv` cube override → `frontend/sample_dashboard_data.json`
(SAMPLE banner; preliminary spec numbers, layout only).

Top-level keys: `meta` {is_sample,label,source,data_version,generated_at,
population,definitions}, `dimensions` {cities,hour_bands,weeks,groups},
`headline`, `cube` (384 rows: city×band×week×group with orders, gmv, net_gmv,
discount, delivery_fee, margin_before_store, margin_refund_adj_before_store,
on_time_orders, refund_orders, …), `repeat_cube` (945 rows: every
single-select-or-all combination → customers, repeat_customers),
`stores`, `store_nights` (896), `experiment_weekly`, `experiment_summary`,
`unit_economics` {waterfall_night, city_margin, scenarios}, `operations`,
`data_quality` {waterfall, issues}, `bonus` {halo, forecast}.

## Filter & margin semantics (identical in both twins)

- Single-select-or-all: city, hour band, week (launch weeks 1–8), experiment
  group; URL-encoded in Streamlit (`?city=&band=&week=&group=`).
- **Two margin KPIs, always both visible:** before-store for every slice;
  fully-loaded only for whole store-night unions = Night band **and** group
  All (city/week All-or-single are exact unions). Otherwise "Not defined
  here" + reason. Store cost is never pro-rata allocated as a headline.
- Group filter never applies to the Experiment tab (assigned-user ITT
  denominators).
- Repeat rate from the exact 945-row combination table, never averaged
  ratios; default Night slice = Q8 (2+ night orders since launch), filtered
  slices labelled within-slice.
- Drill-down city → store → store-night aggregates only; no order/customer
  rows are ever loaded.

## Run / verify locally (Streamlit-Cloud-like: no Node)

```bash
.venv/bin/streamlit run app/streamlit_app.py --server.headless true
curl localhost:8501/_stcore/health
```

Verified 27 Dec 2026: headless run + health 200; AppTest clean for default,
Hyderabad/Night/week-3, Early-band empty slice, Night+free-group
(fully-loaded undefined) states; desktop + mobile screenshots in
`frontend/screenshots/` (real pipeline aggregates: 29,343 night orders,
+₹48.71 before store, −₹21.52 fully loaded).
