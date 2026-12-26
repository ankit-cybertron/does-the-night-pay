# <img src="assets/owl.svg" alt="Night owl" width="64" align="absmiddle" /> does-the-night-pay

Are midnight-to-4 AM grocery orders making or losing money? Unit economics, a free-delivery experiment readout, and a live dashboard on 340k messy orders.

## Live links

| What | Link |
|---|---|
| **Scored M5 dashboard — Streamlit (live)** | https://does-the-night-pay.streamlit.app/ |
| Cloudflare React twin (live, supplementary, Git-linked) | https://does-the-night-pay.pages.dev |
| Lovable React twin (live, supplementary; owl parity pending) | https://does-the-night-pay.lovable.app |
| Report PDF | https://does-the-night-pay.pages.dev/report.pdf |
| CFO memo PDF (1 page) | https://does-the-night-pay.pages.dev/cfo_memo.pdf |
| GitHub repo | https://github.com/ankit-cybertron/does-the-night-pay |
| Report (markdown) | [report/report.md](report/report.md) |
| CFO memo (markdown) | [report/cfo_memo.md](report/cfo_memo.md) |

The Streamlit link is the scored M5 dashboard. Cloudflare and Lovable are supplementary twins with the same numbers/components; theme differs (Streamlit clean white, twins night theme) — numbers and filters are the same.

I cleaned about 340k messy grocery orders through a reconciled waterfall (duplicates, UTC/IST timestamps, city spellings, test orders and linked refunds) and answered the 12 questions in SQL, each recomputed independently in pandas.
I built contribution margin by city and hour band on a store-night grid, and read the free-delivery experiment per assigned user with randomisation checks, confidence intervals and weekly novelty decay.
I built a live Streamlit dashboard (https://does-the-night-pay.streamlit.app/; Cloudflare and Lovable twins are linked below), a one-page CFO memo that separates the night programme decision from the fee-waiver decision, and an AI-use log including a place where AI was wrong for me to reproduce and own.

> **DRAFT — Ankit to approve the final wording before submission.** The three lines above are byte-identical to `docs/three_line_summary.txt`. The Streamlit dashboard is now live (link below); they still do not claim a reproduced AI-wrong example (M7 markers still open), so update all copies together once that is true.

## The 30-second verdict

> **Nights lose money on density, not on demand.** A night order earns about
> +₹48.71 before night store cost and about −₹21.52 after it. The order
> itself works; spreading ₹2,300 per store-night over about 32.7 orders
> does not. So the fix is a smaller footprint and an end to the blanket
> fee waiver, not closing nights and not exiting a city.

**Read it your way:** CFO in a hurry → [the one-page memo](report/cfo_memo.md).
Judge checking the work → [report](report/report.md) §1, §3, §4, §5, in that
order. Engineer checking reproducibility → "How to run" below, then
[architecture](docs/architecture.md). Every route ends at the same numbers:
they live once, in `outputs/metrics.json`.

## What this is

Zippto, a 10-minute grocery app, launched midnight-to-4 AM delivery in four cities (Bengaluru, Mumbai, Gurugram, Hyderabad) on 28 September 2026, and waived the delivery fee at night for a randomly assigned half of users. This repo settles, with data, whether those night orders make or lose money, and whether the fee waiver earns its keep. Those are two different decisions, and the analysis keeps them separate throughout:

1. **The night programme** — should midnight-to-4 AM delivery exist, and in what footprint?
2. **The fee waiver** — given nights exist, should delivery be free at night?

Frozen definitions used everywhere (report, SQL, pandas, dashboard):

- **Night** = order placed in `[00:00, 04:00)` IST. Everything else is day.
- **Since launch** = placed on or after 2026-09-28 00:00 IST. Day comparisons are also since launch unless stated otherwise.
- **Analysis population** = cleaned, delivered orders. Cancelled and refund rows are counted and handled explicitly, never silently dropped.
- **Net GMV** = GMV minus refunds only (discounts are not subtracted here; they enter margin through net revenue).
- **Hour bands** = Night `[00,04)`, Early `[04,06)`, Morning `[06,12)`, Afternoon `[12,17)`, Evening `[17,22)`, Late `[22,24)`.
- **On-time** = `delivered_minutes <= promised_minutes` (headline), with the strict-`<` sensitivity shown alongside.
- **Margin, dual track** = cost-sheet-literal margin is the headline for the 12 questions; a refund-adjusted margin is the decision track. Both are labelled wherever they appear; they are never blended into one number.

Full definitions live in `definitions.yaml` (single source); every headline number lives in `outputs/metrics.json` (single source for values). If a number in prose disagrees with `outputs/metrics.json`, the prose is wrong.

## Headline findings

- **Night margin per order (since launch, cost-sheet-literal):** Rs -21.52/order vs day Rs +97.17/order. Refund-adjusted decision track: night Rs -24.36/order.
- **Worst city at night:** Hyderabad at Rs -52.14 per night order, on 22.6 orders per store-night.
- **Night share and repeat:** nights are 16.89% of orders since launch; 85.72% of customers with a night order placed 2+ night orders (cohort censoring caveat in the report — recent cohorts have had less time to repeat).
- **Experiment:** night orders per assigned user, free-delivery 0.7467 vs control 0.6501, a lift of +14.85% (95% CI bootstrap 95% CI about +10.3% to +19.7%). Weekly pattern / novelty: lift decays from +36.6% in week 1 to about 0% by week 8 (weeks 5-8 +7.46%), so pooled lift overstates steady state.
- **Operations:** on-time night 80.31% vs day 66.58% (note the promise differs: 15 minutes at night vs 10 by day); refund rate night 2.72% vs day 1.81%.
- **Day halo:** primary unadjusted day-margin effect +Rs 5.01/assigned user (95% CI [-Rs 1.07, +Rs 11.09], p=0.106); CUPED sensitivity small and positive, +Rs 5.42/user (CI [+Rs 0.51, +Rs 10.32], p=0.030). Not a clean null, but economically immaterial: upper bound about Rs 2.34 lakh over 8 weeks vs the Rs 6.32 lakh night loss.
- **Decision (CFO memo):** pilot footprint consolidation (16 to 10 night stores, retention-gated), withdraw the blanket fee waiver and restore Rs 25; do not exit a city on this evidence.

The full answer table for the 12 questions is in `outputs/answer_table.md` (and `.csv`), each answer with its query in `sql/`.

## How to run

Prerequisites: Python 3.12. Dependencies are declared with minimum-version floors in `requirements.txt` / `pyproject.toml` (duckdb, streamlit, pandas, numpy, scipy, matplotlib, plotly, reportlab, pyyaml) — floors, not exact pins.

### 1. Get the data (not redistributed here)

The raw dataset is **not** committed to this repo and must not be redistributed from it. Download it from the source given in the brief:

```
https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip
```

Unzip it so the files (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_sheet.json`, `cost_rider_by_hour.csv`, `questions.md`) sit in one directory, then point the pipeline at it. Resolution order for the data directory:

1. `ZIPpto_DATA_DIR` environment variable, if set;
2. `data/raw/` in this repo, if populated;
3. `../../dataset/extracted/` relative to the repo root (local layout used during the build).

```bash
export ZIPpto_DATA_DIR=/path/to/extracted-dataset
```

### 2. Install and run the pipeline

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
make pipeline-full
```

`make pipeline-full` is the complete, safe re-run chain, in order:

```bash
.venv/bin/python scripts/run_pipeline.py          # 1. clean waterfall, store-night grid, base dashboard aggregates
.venv/bin/python -m zippto.answers                # 2. 12 answers -> metrics.json + answer_table
.venv/bin/python -m zippto.margin                 # 3. unit economics, scenarios, promo
.venv/bin/python -m zippto.experiment             # 4. experiment readout (ITT, novelty, placebo)
.venv/bin/python -m zippto.bonus                  # 5. halo, forecast, chat gate
.venv/bin/python scripts/finalise.py              # 6. charts + bonus/experiment merge into dashboard_data.json
.venv/bin/python scripts/export_dashboard_extras.py  # 7. decision/scenario/break-even extras; strict JSON (no NaN)
.venv/bin/python scripts/build_report_pdf.py      # 8. report/report.pdf + report/cfo_memo.pdf
```

Do not stop after step 1 and call it a re-run: `scripts/run_pipeline.py` alone (`make pipeline`) is only the cleaning stage. It preserves any enriched dashboard extras already present, but margin/experiment/bonus numbers, charts and PDFs are only refreshed by the full chain above. Row-level cleaned data (`outputs/cleaned_orders.parquet`, `outputs/refunds.parquet`) is written locally only and is gitignored — it contains customer-level records and is never committed.

### 3. Run the dashboard

```bash
.venv/bin/streamlit run app/streamlit_app.py
```

The dashboard reads only committed aggregates (`outputs/dashboard_data.json` / `outputs/metrics.json`), so it runs from a clean clone without the raw dataset. Filters: city, hour band, week, experiment group (single-select-or-all, so repeat-rate and store-cost semantics stay exact), with drill-down city → store → store-night aggregates. If the hosted copy has gone to sleep after inactivity, use its wake button; the data does not change while it sleeps.

- **Scored Streamlit dashboard (live, M5):** https://does-the-night-pay.streamlit.app/ — clean white theme. Run locally: `.venv/bin/streamlit run app/streamlit_app.py`.
- **Cloudflare Pages twin (live, supplementary, Git-linked):** https://does-the-night-pay.pages.dev
- **Lovable React twin (live, supplementary):** https://does-the-night-pay.lovable.app — note this twin is a reduced slice (some GMV/weekly/distribution aggregates unavailable); prefer the live Streamlit dashboard or Cloudflare twin for full filters.
- **Report:** [report/report.md](report/report.md) · **CFO memo:** [report/cfo_memo.md](report/cfo_memo.md)

Note on binaries: snapshot pushes are UTF-8 only, so PDFs, fonts and PNGs ship as base64 text (`cloudflare-twin/public/*.pdf.b64`, `app/fonts/*.woff2.b64`, `assets/*.png.b64`) and decode at build/run time (Cloudflare build runs `scripts/decode-pdfs.mjs`; Streamlit reads the font `.b64` files directly). Markdown sources are canonical; PDFs regenerate with `scripts/build_report_pdf.py`.


### 4. Run the tests and parity checks

```bash
.venv/bin/python tests/run_tests.py
.venv/bin/python scripts/check_parity.py --no-pipeline
```

`tests/run_tests.py` is the supported test runner (26 tests, no pytest dependency; pytest is not in `requirements.txt`). `check_parity.py --no-pipeline` checks SQL/pandas parity against the committed aggregates without re-running the cleaning stage.

Tests cover boundary cases (00:00 / 04:00 IST, the launch instant, UTC→IST conversions such as 18:30Z = 00:00 IST), the cleaning waterfall closing exactly, reconciliation identities (counts exact, money to the paisa), and the store-night spine (16 night-enabled stores × 56 nights). `check_parity.py` recomputes the 12 answers in pandas and compares them against the SQL results; any mismatch fails loudly rather than printing a warning.

SQL for the 12 questions is in `sql/q01.sql` … `sql/q12.sql`; see `sql/README.md` for the table contract they run against.

## Repo map

| Path | What it is |
|---|---|
| `definitions.yaml` | Frozen definitions: night window, launch date, hour bands, cost rules. One definition, used everywhere. |
| `zippto/` | Python package: `config.py` (paths/definitions), `cleaning.py` (waterfall + rule ledgers), `margin.py`, `experiment.py`, `answers.py` (pandas recomputation), `bonus.py`, `charts.py`, `pipeline.py` (orchestration). |
| `scripts/run_pipeline.py` | Stage 1 only: cleaning waterfall, store-night grid, base dashboard aggregates. Full re-run is `make pipeline-full` (see How to run). |
| `scripts/finalise.py`, `scripts/export_dashboard_extras.py`, `scripts/build_report_pdf.py` | Charts + dashboard extras merge (strict JSON) and PDF rendering; steps 6–8 of the full chain. |
| `scripts/check_parity.py` | SQL vs pandas vs dashboard parity check for the 12 answers. |
| `sql/` | Hand-written DuckDB SQL, one file per question (`q01.sql`–`q12.sql`), plus `sql/README.md`. |
| `app/streamlit_app.py` | Streamlit dashboard (aggregates only, no row-level data). |
| `frontend/` | Supplementary dashboard spec / data contract / screenshots. Streamlit is the scored dashboard. |
| `report/` | Report source; the one-page CFO memo is reproduced verbatim from its standalone page. |
| `outputs/metrics.json` | Single source for every headline number. |
| `outputs/answer_table.md` / `.csv` | The 12 questions: headline answer + query reference per question. |
| `outputs/tables/`, `outputs/charts/` | Committed aggregate tables and charts. |
| `outputs/dashboard_data.json` | Aggregates feeding the dashboard. No PII, no row-level records. |
| `tests/` | Unit, boundary, waterfall and reconciliation tests. |
| `docs/architecture.md` | System design and data model. |
| `docs/ai_judgment.md` | AI-use disclosure and judgment log (M7): where AI helped, how it was checked, where it was wrong. |
| `docs/walkthrough_defence.md` | Defence preparation: cleaning decision, margin computation, experiment caveats, live-trace drills. |
| `docs/three_line_summary.txt` | The 3-line build summary (identical to the top of this README). |
| `docs/pre_submit_checklist.md` | Pre-submission gates, link stewardship, approval checklist. |
| `docs/commit_plan.md` | Intended commit sequence and history rules. |
| `Makefile`, `requirements.txt`, `pyproject.toml`, `.gitignore` | Build/run shortcuts (`make pipeline-full` for the complete chain), dependency floors, ignore rules (raw data, `.venv`, row-level parquet). |

## Method in one paragraph

Cleaning is a fixed-order waterfall — test orders out first, then deduplication on `order_id + status` after normalisation, city spellings mapped through an explicit alias table validated against the stores dimension, timestamps parsed with their source timezone and converted to IST, refunds linked back to their original order — with a before/after ledger per rule so every removed row is accounted for. Margin is built per order as net revenue `0.22 × (GMV − discount) + delivery_fee`, minus packaging (₹7), minus rider cost by placed hour IST (₹58 for 00–03, ₹42 for 04–05 and 22–23, ₹34 for 06–21), minus night store cost (₹2,300 per night-enabled store per night) allocated over the full 16 × 56 store-night grid, including any store-night with no orders, per city for city-level margin. The experiment is read intention-to-treat: night orders per **assigned** user (denominator from `experiment_assignment.csv`, not from who ordered), with randomisation/balance checks, user-level inference, confidence intervals, and a week-by-week novelty view instead of a single pooled lift.

## AI disclosure

AI tools were used extensively in building this project, including a multi-agent build in which separate AI agents owned separate parts of the repo under a frozen interface, plus an earlier multi-agent evaluation of the brief and an external critique pass. What AI did, how each part was checked, and specific places where AI output was wrong are logged honestly in [`docs/ai_judgment.md`](docs/ai_judgment.md). No number in this repo should be trusted because an AI produced it; every headline number traces to `outputs/metrics.json`, is recomputed by an independent implementation (SQL vs pandas), and is covered by reconciliation tests.

## Data and privacy

Raw data is not in this repo (see download reference above). Committed outputs are aggregates only: no customer-level rows, no order-level records, no identifiers. Drill-down stops at store-night aggregates by design.
