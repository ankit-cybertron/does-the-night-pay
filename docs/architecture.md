# <img src="../assets/owl.svg" alt="Night owl" width="56" align="absmiddle" /> Architecture — does-the-night-pay (Zippto Night Owl)

Are midnight-to-4 AM grocery orders making or losing money? This document
explains how the repo is put together, where each definition lives, and why
the dashboard shows margin the way it does. It is the map Ankit walks
through from: every number in the report, answer table and dashboard should
be traceable back through the layers below to `definitions.yaml` and the
raw files.

**The design in one line:** definitions live once, values live once, and
every answer is computed twice by independent implementations. If you only
read two sections, read "The one-paragraph version" and "Margin semantics"
(the part most likely to be probed).

Frozen definitions are in [`definitions.yaml`](../definitions.yaml) and are
loaded by [`zippto/config.py`](../zippto/config.py). This document describes
structure and decisions; it does not restate definition values as a second
source of truth. Where a value is quoted here for readability, the YAML wins
if the two ever disagree.

## The one-paragraph version

Raw CSVs land outside the repo and are never committed. A pandas pipeline
cleans them under a fixed-order waterfall (test orders out, then dedup on
`order_id + status`, city spellings mapped, UTC/IST timestamps converted to
IST), producing a cleaned delivered-orders table and a linked refunds
table. Margin is computed in two labelled tracks (cost-sheet-literal
headline, refund-adjusted decision) with night store cost charged over a
16-store × 56-night grid. The 12 questions are answered twice — hand-written
DuckDB SQL and an independent pandas implementation — and reconciled.
Headline values land in `outputs/metrics.json`; the report and the Streamlit
dashboard read aggregates from there and from `outputs/dashboard_data.json`,
never row-level data. Definitions live once, in `definitions.yaml`; values
live once, in `metrics.json`. That pair is the anti-drift spine.

## Layers

| Layer | What happens | Artefacts |
|---|---|---|
| L0 Landing | Raw dataset as received; manifest with per-file SHA-256, row counts, schema. Raw data is never committed to the public repo. | data dir (see below), manifest |
| L1 Profile & contracts | Schema/profile checks on raw; Q10 (duplicates) and Q11 (UTC rows) are captured here because they are questions *about the raw file*. | profile outputs, contract tests |
| L2 Clean | Fixed-order waterfall with rule-level ledgers: nothing is silently dropped, every removal is counted at the step that removed it. City alias map, timezone conversion to IST-aware instants, refund linking by stripped `-R` suffix. | `outputs/cleaned_orders.parquet`, `outputs/refunds.parquet` (both gitignored, row-level) |
| L3 Marts | Aggregate tables at the grains below: store-night spine, hour-band/city/week slices, assigned-user experiment facts, repeat-rate combination table. | `outputs/tables/*.csv`, `outputs/dashboard_data.json` |
| L4 Metrics | Each measure defined once in `definitions.yaml`; hand-written SQL and pandas implementations machine-checked against it; values + provenance in the registry. | `outputs/metrics.json`, `outputs/answer_table.csv/.md` |
| L5 Present | Templated PDF report + Streamlit dashboard, both fed by L3/L4 aggregates only. | report PDF, live dashboard link |
| L6 Bonus | Halo, forecast and ask-the-data modules behind a frozen core, so a bonus failure cannot break M1–M7. | bonus tables/sections |

There is deliberately **no metrics compiler / semantic layer generating
SQL**. Generated SQL would destroy the independent-implementation evidence
(SQL vs pandas agreeing is a check precisely because neither is generated
from the other) and cannot express Q8/Q10/Q11/Q12 cleanly. Instead:
`definitions.yaml` holds definitions, hand-written SQL and pandas implement
them, a checker verifies SQL constants match the YAML, and `metrics.json`
holds values with definition, population, numerator/denominator and
provenance per measure.

## Data directory resolution

Implemented in `zippto/config.py:resolve_data_dir()`, in this order:

1. `$ZIPpto_DATA_DIR` if set (exact spelling from the build interface;
   `ZIPTO_DATA_DIR` honoured as an alias).
2. `data/raw/` in the repo, if it contains `orders.csv` — the repo ships an
   empty placeholder directory, so existence of the *file* is checked, not
   just the directory.
3. `../../dataset/extracted/` relative to the repo root, per the build
   interface, if it contains `orders.csv`.
4. `../dataset/extracted/` — the actual local layout (the `dataset/` folder
   sits beside the repo, one level up, not two). This fallback exists so
   local runs work with no env var; the interface path in step 3 still wins
   if it ever exists.

If none exist, step 3's path is returned so the file-not-found error names
the expected location. Raw files expected: `orders.csv`, `customers.csv`,
`stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`,
`cost_rider_by_hour.csv`, `questions.md`. Never commit raw data, `.venv`, or
row-level parquet outputs.

## Data model: grains

Getting the grain right is most of the correctness story. Each table has
exactly one row per thing named in the left column.

| Grain | One row per | Key facts / notes |
|---|---|---|
| Cleaned order | delivered order after cleaning | IST timestamp + hour + hour band + `is_night` + `since_launch` + `week_index` (1–16 from 3 Aug 2026; launch weeks 9–16), city (canonical), GMV/discount/fee, promised/delivered minutes, experiment group, net revenue, margin before store cost, linked refund amount, refund-adjusted margin before store cost. Schema is frozen in the build interface. |
| Refund | refund row, linked to its original order | Original order id (suffix stripped), original city / night class / since-launch flag, refund timestamp and amount. Attribution follows the **original order**, not the refund timestamp (~6h later, which would push night refunds into the morning). |
| Store-night | night-enabled store × night since launch | 16 stores (4 per city) × 56 nights (28 Sep–22 Nov 2026) = 896 rows, built as a spine *before* joining orders, so zero-order store-nights still carry their ₹2,300. This is what makes Q6's "including store-nights with no orders" true by construction, and it is the break-even unit (orders per store-night). Store cost exists **only** at this aggregate grain — it is never a per-order column in the cleaned mart. |
| Assigned user | randomised customer | Experiment denominator by construction (ITT): night orders per *assigned* user, including users who never ordered. User × week facts support the novelty-by-week view. |
| Repeat-rate combination | filter combination | Precomputed exact repeat rates under the frozen single-select-or-all filter algebra (below), so the dashboard never approximates Q8. Dashboard default repeat rate is Q8 exactly; a filtered repeat rate is labelled "within-slice". |

Dimensions (stores, customers, riders) are static snapshots. SCD2 / as-of
joins were considered and cut: defence-expensive, no rubric reward, and the
dimensions do not change over the window in any way the questions ask about.

**Timezone design.** Each order keeps its raw timestamp, its source system
(`app` = IST, `legacy_pos` = UTC) and the converted IST-aware instant.
Classification (night/day, hour band, rider-cost hour, since-launch) happens
only on the IST instant. Boundaries are unit-tested: 18:30Z = 00:00 IST
(night starts), 22:30Z = 04:00 IST (night ends, half-open `[00:00, 04:00)`).
Canaries: pre-launch night orders = 0; delivered/cancelled orders in hours
04–05 since launch = 0 (the Early band is empty and labelled as such).

**Money.** Exact aggregate arithmetic (integer paise sums where exactness
is needed), rounding once at render, no JSON floats for money in the
registry. Ratios are stored and rendered as numerator/denominator pairs.
Never average averages: the mean of per-store-night margins is not the
margin per order.

## Margin semantics (the part most likely to be probed)

Build-up: GMV → minus discount → 22% gross margin on goods → plus delivery
fee actually collected = net revenue → minus rider cost by placed hour
(IST) → minus packaging ₹7 → minus night store cost (aggregate, grid above)
= contribution. Day store cost is ₹0 as specified; that is stated wherever
day margin is shown.

**Dual track.** The cost sheet does not mention refunds, so margin is
reported in two labelled tracks, never one blended number:

- **Headline (Q6/Q7, M2 headline):** cost-sheet-literal — refunds not
  subtracted in the build-up. This is a reasoned bet about the answer key,
  argued from the brief and cost-sheet wording.
- **Decision (CFO memo):** refund-adjusted — linked refunds subtracted,
  because that is the cash actually kept.

Both tracks and the difference between them are shown; neither is quoted
without its label. Store cost is allocated **per city** in the headline
(each city's night orders carry that city's store-night cost); pooled
allocation is a labelled sensitivity, because pooling can flip which city
looks worst (Q7).

## Dashboard semantics (M5)

**Streamlit is the scored M5 dashboard** — live at https://does-the-night-pay.streamlit.app/ (clean white theme; Cloudflare/Lovable twins keep the night theme — theme-only difference, same numbers/components).
**Lovable is supplementary only**: a spec/prototype surface for layout
exploration, fed by the same aggregate data contract
(`outputs/dashboard_data.json`), never published as the submission, never
claimed equivalent to the Streamlit app. If the two ever disagree, Streamlit
is right by definition and the Lovable surface is stale. Keeping one scored
surface is what makes the parity testing below feasible.

**Filter algebra: single-select-or-all.** City, hour band, week and
experiment group are each either one value or "All" — no multi-select.
Reasons: (a) multi-select subsets are generally not whole store-night
unions, so fully-loaded margin and exact repeat rate stop being well-defined;
(b) the state space explodes from 945 states
(5 city options × 7 band options × 9 week options × 3 group options) to
roughly 172k, which cannot be parity-tested. Comparison across values is
served by drill-down tables instead. Dashboard weeks are the 8 launch weeks
(9–16) plus All. The experiment-group filter never applies to the Experiment
page, where group is the contrast itself.

**Two-KPI filtered margin.** The dashboard always shows two margin KPIs side
by side, so a KPI never silently changes meaning when a filter changes:

1. **Contribution before store cost, per order** — defined for every slice.
2. **Fully-loaded contribution, per order** — shown only when the slice is
   a whole union of store-nights (e.g. All/Night, one city at Night, one
   launch week at Night); otherwise shown as unavailable **with the
   reason**, never as a pro-rata allocation. An allocated variant may appear
   only as a clearly labelled sensitivity.

**Drill-down stops at store-night aggregates** (city → store →
store-night). No order- or customer-grain rows are published: hashed IDs are
enumerable and quasi-identifying, and store cost only exists at store-night
grain anyway. The dashboard consumes aggregates only
(`outputs/dashboard_data.json`, no PII), shows data version / git SHA in the
footer so staleness is visible, and carries a wake note (see stewardship).

## Repo map and ownership

Flat `zippto/` package at the repo root, not `src/` — Streamlit imports it
directly and a `src/` layout is a known Streamlit Cloud import trap. One
owner per file; do not edit another team's files.

```
definitions.yaml            Architect — single source of definitions
zippto/
  __init__.py               Architect — package docstring, no imports
  config.py                 Architect — loads definitions.yaml; paths,
                            constants, hour_band(), canonical_city(), …
  cleaning.py               Engineering — raw -> cleaned orders + refunds
  pipeline.py               Engineering — end-to-end run
  margin.py                 Analyst — dual-track margin, store-night grid
  experiment.py             Analyst — ITT readout, novelty, CIs
  answers.py                Analyst — pandas implementation of Q1–Q12
  bonus.py                  Analyst — halo / forecast / chat support
  charts.py                 Frontend — shared chart style
scripts/run_pipeline.py     Engineering
scripts/check_parity.py     Testing — SQL vs pandas vs definitions parity
sql/q01.sql … q12.sql       Testing — hand-written DuckDB SQL, one per question
sql/README.md               Testing — SQL table contract
tests/                      Testing
app/streamlit_app.py        Frontend — scored M5 dashboard
frontend/                   Frontend — Lovable spec + data contract (supplementary)
report/                     Researcher — report draft / PDF build inputs
docs/
  BUILD_INTERFACE.md        Coordinator — frozen interface, schemas, ownership
  architecture.md           Architect — this file
  researcher_notes.md       Researcher
  walkthrough_defence.md    Manager
  ai_judgment.md            Manager (M7, Ankit's own process only)
  audit_*.md, fork_*.md     Audit
outputs/
  metrics.json              committed — headline values, single source
  answer_table.csv/.md      committed — Q1–Q12 answers with queries
  tables/*.csv, charts/*.png  committed aggregates
  dashboard_data.json       committed aggregates for Streamlit/Lovable, no PII
  cleaned_orders.parquet    gitignored — row-level, never committed
  refunds.parquet           gitignored — row-level, never committed
```

Pipeline entry points (Makefile stages, Engineering-owned):
`data / profile / clean / margin / answers / experiment / marts / metrics /
charts / report / reproduce`. A committed synthetic fixture with planted
mess (including a zero-order store-night) lets CI run end-to-end without the
raw dataset, because Q6/Q8/Q10/Q11/Q12 cannot be re-run from committed
aggregates alone.

**Changing a definition:** edit `definitions.yaml`, re-run the pipeline,
let parity checks confirm SQL constants, pandas answers, `metrics.json`,
answer table and dashboard aggregates all moved together. If a change
requires editing a constant in a downstream module, that constant was in the
wrong place — move it into the YAML.

## Live-link stewardship (until 31 Jan)

Mandatory items count only if they work on the live link, and companies may
open it until 31 Jan. Plan, in order of preference:

- The designated submitted link is the Streamlit app; it is recorded in the
  README and report exactly as submitted. A static snapshot of the dashboard
  in the PDF is the third layer if the link is ever unreachable.
- Streamlit apps can hibernate after idle time. Sleeping is not dead —
  anyone can wake the app — so the dashboard carries a visible wake note,
  and hibernation behaviour is observed on a dummy deploy rather than
  hard-coded from policy pages.
- **No keep-alive pinging**, no undocumented resume endpoints, no empty
  commits to defeat hibernation: terms risk, and plain GETs may not count
  as traffic anyway.
- Instead: manual visits by Ankit (named owner, logged checks), plus a
  sparse daily detection-only health check that alerts on 404/5xx/private.
  Detection, not prevention.
- Incident playbook: if the link is down, check the deploy branch (Streamlit
  deploys a branch, not a tag — the deploy branch is frozen at submission,
  alongside the `v1.0-submitted` tag), redeploy the frozen branch, and only
  then consider pointing the submission at a fallback. Lovable is not that
  fallback unless it has been verified equivalent, which is not claimed.

## Decisions

| Decision | Chosen | Alternative rejected | Why |
|---|---|---|---|
| Definitions | One `definitions.yaml`, loaded via `zippto/config.py` | Constants per module; metrics compiler generating SQL | Drift is the main correctness risk; generated SQL destroys independent-implementation evidence |
| Values | One `outputs/metrics.json` registry | Numbers typed into report/dashboard | Report, answer table and dashboard must move together or not at all |
| Dashboard | Streamlit primary and scored (M5); Lovable supplementary, unpublished, never claimed equivalent | Power BI / Metabase / Tableau primary; two scored surfaces | Exact metric logic defensible in code; one surface keeps 945-state parity testing feasible |
| SQL | DuckDB, hand-written portable SQL; SQLite parity as portability check | SQLite only; generated SQL | Timezone/decimal correctness; correctness comes from independent pandas recomputation |
| Cleaning | pandas package, fixed-order waterfall, rule ledgers | Notebook-only; Polars | Defence fluency; nothing silently dropped |
| Filters | Single-select-or-all (945 states) | Multi-select (~172k states) | Exact repeat-rate and store-cost semantics; testable state space |
| Filtered margin | Before-store always; fully-loaded only for whole store-night unions | Pro-rata allocation as headline; one KPI that changes meaning | Allocation rule swings results; meaning must not change silently |
| Drill-down | Store-night aggregates | Hashed order grain | Enumerable IDs, quasi-identifiers, aggregate cost semantics |
| Margin headline | Cost-sheet-literal Q6/Q7 + refund-adjusted decision margin | Single blended margin | Answer-key bet separated from decision economics |
| Store-cost allocation | Per city headline; pooled as sensitivity | Pooled headline | Pooling lets dense cities subsidise sparse ones and can flip Q7 |
| Q10 | 3,702 raw-duplicate headline reconciled to 3,685 waterfall step (+17 inside test rows) | Exact-row 1,133; unreconciled headline | Planted definition; the question's verb "removed" is honoured by the reconciliation |
| Q8 | 2+ night orders since launch, denominator 1+ | Later-week repeat; all-16-weeks | Settled reading of the question; censoring caveat travels with it |
| Net GMV (Q2) | GMV − refunds only, original-order attribution | Also subtracting discount; refund-timestamp attribution | Discount already enters net revenue; refund timestamp pushes night refunds into the morning |
| On-time (Q5) | `delivered <= promised` headline, `<` sensitivity | `<` headline | "Within the promised minutes" includes exactly-on-promise; boundary mass is large at night |
| Experiment | ITT per assigned user, user-level inference, one primary method per estimand | Per-orderer denominator; order-level inference; method shopping | Assignment unit; conditioning on ordering is post-treatment bias |
| Money | Exact aggregate arithmetic, rounding at render, ratios as num/den | Floats mid-pipeline; averaging ratios | Zero-tolerance reconciliation at near-zero cost |
| Chat (bonus) | Intent-to-template over the registry, gated, isolated deployment | Free NL→SQL | Correctness and injection surface; chat failure must not break M5 |
| Forecast (bonus) | Group-decomposed scenarios, backtest-selected | Trend extrapolation / GBM on 56 points | Novelty decay makes trend indefensible; too few points for hierarchy |

## What was deliberately deleted from earlier designs

SCD2/as-of joins, content-addressed DAG cache, row-level quarantine ledgers,
lineage graph, Google Doc mirror, matching-based halo stack, byte-identity
determinism claims, keep-alive pinging. Kept: contracts, rule-level
waterfall ledgers, reconciliation gates, tag-frozen submission, semantic
reproducibility. Each deletion is a defence-surface reduction: Ankit must be
able to explain every line shipped, in a 20-minute walkthrough, so anything
that does not earn rubric points or correctness is a liability.
