# Lovable twin — spec & build prompt

Project name: `does-the-night-pay` · Status: see bottom (created via connector,
**not deployed/published**, visibility unchanged).
Role: supplementary React front door. The scored M5 dashboard is Streamlit
(`app/streamlit_app.py`); Lovable is outside the brief's allowed-tools list.
Twin-parity rules: `frontend/README.md` (design system + semantics) and
`frontend/parity_checklist.md` (verification). Differences are defects.

## Data contract

Consume exactly the aggregates in `outputs/dashboard_data.json` (schema in
`frontend/README.md`): meta, dimensions, headline, cube (384),
repeat_cube (945), stores, store_nights (896), experiment_weekly,
experiment_summary, unit_economics, operations, data_quality, bonus.
Aggregates only — no customer/order rows, no PII, no invented numbers.
Until the JSON is wired in, embed the headline values verbatim and mark the
build SAMPLE in the footer; never silently present sample as pipeline output.
Link/embed the Streamlit dashboard as "Scored dashboard (Streamlit)".

## Pages / components (mirror Streamlit 1:1)

1. Hero band: kicker "Zippto Night Owl · midnight–4 AM", H1 "Does the night
   pay?", verdict subtitle, 4 headline cards (margin before store, margin
   fully loaded, orders/store-night vs break-even, pooled lift + decay note).
2. Filter bar: single-select-or-all City / Hour band (IST) / Week since
   launch / Experiment group. Defaults All/All/All/All. Group filter does
   not apply to Experiment section.
3. KPI row (7 cards, same labels/notes/order as Streamlit): Orders, GMV
   (+net GMV note), AOV, Margin/order — before store (+refund-adjusted note),
   Margin/order — fully loaded (or "Not defined here" + reason), Repeat rate,
   On-time. Indian digit grouping, tabular numerals, sign colour.
4. Sections/tabs: Executive (verdict box, margin-by-hour-band chart,
   city→store→store-night drill-down tables), Unit economics (waterfall,
   city margin, store-night density vs break-even, scenarios), Operations
   (on-time/refund KPIs + chart, promise asymmetry note), Experiment
   (assigned denominators, weekly lift decay with CI, steady-state note),
   Data quality (waterfall, issues, definitions), Bonus (halo, forecast).
5. Every chart: title with unit+population, value labels, zero line on signed
   charts, alt-text caption, expandable data table.
6. Footer: data label/version/generated/source, "aggregates only", wake note.

## Semantics that must not drift

- Fully-loaded margin only when band=Night AND group=All; else
  "Not defined here" with the same reason strings as Streamlit.
- Repeat rate from repeat_cube exact lookup; Q8 label only at default slice.
- Empty slice (Early [04,06)): explanatory empty state, KPIs unavailable.
- Definitions verbatim: Night [00:00,04:00) IST; since launch ≥28 Sep 2026;
  net GMV = GMV − refunds; on-time ≤ promised; refunds to original order.

## Motion (tasteful, CFO-readable)

Count-ups ≤600ms ending on exact final value (final state readable
immediately, no layout shift), chart enter transitions, hover elevation on
cards, tab transitions. `prefers-reduced-motion: reduce` disables all of it.
Animation never delays, rounds, or obscures a number; no number exists only
in an animated state. Palette/type from `frontend/README.md`.

## Prompt used to create the project

> Build "does-the-night-pay": a CFO-grade analytics dashboard answering
> "Are midnight-to-4 AM grocery orders making or losing money?" for Zippto
> Night Owl. This is the React twin of a Streamlit dashboard; match this spec
> exactly. Design: ink #14213D, night navy #1D3557/#0B1526 hero+sidebar,
> amber #E8A33D accent, teal #0E7C7B, red #C0392B negative, green #1E8449
> positive; system sans, tabular numerals, Indian digit grouping
> (₹1,39,40,154). Layout: dark hero band (kicker "Zippto Night Owl ·
> midnight–4 AM", H1 "Does the night pay?", subtitle "Night orders earn
> before store cost and lose after it: the fixed ₹2,300 per store-night is
> spread over too few orders.", 4 headline cards: Night margin before store
> cost ₹48.71/order; Night margin fully loaded -₹21.52/order; Orders per
> store-night 32.8 vs break-even ≈47.2; Free-delivery lift (pooled) +14.8%,
> decays to ~0 by week 8). Then a filter bar (single-select-or-all: City
> Bengaluru/Mumbai/Gurugram/Hyderabad, Hour band Night [00,04)/Early
> [04,06)/Morning [06,12)/Afternoon [12,17)/Evening [17,22)/Late [22,24),
> Week 1–8 since launch, Experiment group free_delivery/control), a 7-card
> KPI row (Orders, GMV with net-GMV note, AOV, Margin/order before store,
> Margin/order fully loaded, Repeat rate, On-time), and tabs Executive /
> Unit economics / Operations / Experiment / Data quality / Bonus.
> Critical semantics: fully-loaded margin is shown ONLY when hour band=Night
> and group=All, otherwise the card reads "Not defined here" with reason
> "defined only for the Night band (whole store-nights)" or "store cost is
> shared across groups — not allocated by group"; group filter never applies
> to the Experiment tab (assigned-user denominators: free 21,098, control
> 20,902; night orders per assigned user 0.747 vs 0.650, lift +14.85%
> decaying 36.6% week 1 to ~0% week 8); Early [04,06) is an empty slice with
> an explanatory empty state. Data: structure all state around a
> dashboard_data.json aggregates contract (cube, repeat_cube, store_nights,
> experiment_weekly, unit_economics, operations, data_quality) with the
> headline values above embedded as initial data and a SAMPLE footer note
> until real JSON is wired; aggregates only, no PII, invent no other numbers
> — where a section lacks data show a labelled placeholder. Charts: margin
> waterfall, margin by hour band, city fully-loaded margin (Hyderabad worst
> -₹52.14), store-night density vs break-even, weekly lift decay, on-time by
> band; every chart has value labels, unit in title, alt-text caption and a
> data-table toggle. Motion: subtle count-ups ≤600ms to exact values, chart
> transitions, card hover; respect prefers-reduced-motion; numbers readable
> immediately. Mobile: KPI grid 2-up, collapsible filters. Footer: data
> version/source, "aggregates only, no customer/order rows", and a link
> placeholder "Scored dashboard (Streamlit)".

## Status

- Connector: connected, `create_project` scope granted (checked 27 Dec 2026).
- Created 27 Dec 2026 via connector CLI with the prompt above:
  project `4c573e64-28ba-4d35-98b9-194a449f7c0f`, editor
  https://lovable.dev/projects/4c573e64-28ba-4d35-98b9-194a449f7c0f,
  preview https://id-preview--4c573e64-28ba-4d35-98b9-194a449f7c0f.lovable.app,
  message `umsg_01masvbcaefxsb7yjd3d8kbam5`, `is_published: false`,
  visibility `workspace_edit` (unchanged). Initial build was still
  `running` at last poll (~2 min after creation) — re-check get_message /
  get_project and run `parity_checklist.md` before linking it anywhere.
- **No deploy/publish/visibility change** — that needs Ankit's explicit
  approval, and the scored link remains Streamlit.
