# does-the-night-pay — Cloudflare Pages React twin

Static Vite + React twin of the Zippto Night Owl dashboard, built for
Cloudflare Pages (project name: `does-the-night-pay`, target
`does-the-night-pay.pages.dev` if available).

## Streamlit caveat (read first)

The **scored M5 dashboard is Streamlit** (`../app/streamlit_app.py`) and runs
on Streamlit hosting. **Streamlit (Python) does not run on Cloudflare
Pages/Workers.** This folder is the supplementary React front door only —
never present the Cloudflare URL as the Streamlit dashboard. Both twins read
the same aggregates (`public/dashboard_data.json`, copied verbatim from
`../outputs/dashboard_data.json`; aggregates only, no PII, `is_sample: false`,
no SAMPLE footer). Any numeric difference between twins is a defect — run `npm run parity`.

Static assets: `public/report.pdf` and `public/cfo_memo.pdf` are copied from
`../report/`; refresh all three copies whenever the pipeline re-runs.
Note: `../outputs/dashboard_data.json` contains Python `NaN` literals
(512, empty Early-band slices) which are invalid JSON in browsers; the
twin's copy is rewritten as strict JSON with `NaN` → `null`, values
otherwise unchanged. Fix upstream in the pipeline exporter when convenient.

## Build / verify locally

```bash
cd cloudflare-twin
npm install
npm run build      # output in dist/
npm run parity     # displayed-value recomputation vs ../outputs/metrics.json
npm run preview    # local preview of dist/
```

Live at https://does-the-night-pay.pages.dev (Git-linked to this repo, production branch `main`, root directory `cloudflare-twin`).
