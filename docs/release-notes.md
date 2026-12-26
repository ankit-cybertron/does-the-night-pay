# does-the-night-pay v1.0.0 — Does the night pay?

![Night owl](../assets/owl.svg)

**Verdict: nights lose money on density, not on demand.** A night order earns
about +₹48.71 before night store cost and about −₹21.52 after it. Spreading
₹2,300 per store-night over about 32.75 orders does not work; break-even is
about 47.22 orders per store-night. Decision: pilot footprint consolidation
16 → 10 night stores (retention-gated, 90.1% break-even retention), withdraw
the blanket free-delivery waiver and restore ₹25, do not exit a city.

## Headline numbers

- Cleaned delivered orders: 316,981 (from 340,249 raw rows)
- Night share since launch: 16.89% · AOV night ₹475.08 vs day ₹575.30
- Margin/order: night −₹21.52 vs day +₹97.17; worst city Hyderabad −₹52.14/night order
- On-time: night 80.31% vs day 66.58% (promise 15 min night vs 10 min day)
- Repeat: 85.72% of night customers placed 2+ night orders
- Refund rate: night 2.72% vs day 1.81%
- Duplicates removed: 3,702 · UTC rows converted: 102,224
- Experiment: 0.7467 vs 0.6501 night orders/assigned user, lift +14.85%, decaying from +36.6% in week 1 toward ~0% by week 8

## Live links

- **Scored M5 dashboard — Streamlit (live, clean white theme):** https://does-the-night-pay.streamlit.app/
- Cloudflare React twin (live, supplementary, Git-linked, night theme): https://does-the-night-pay.pages.dev
- Lovable React twin (live, supplementary; owl parity pending): https://does-the-night-pay.lovable.app
- Report PDF: https://does-the-night-pay.pages.dev/report.pdf
- CFO memo PDF (1 page): https://does-the-night-pay.pages.dev/cfo_memo.pdf
- GitHub repo: https://github.com/ankit-cybertron/does-the-night-pay

PDFs are linked from Cloudflare hosting (decoded from base64 in the Git build);
they are not attached as release assets unless listed under Assets below.

## Images

- Architecture: `assets/architecture.png.b64` in repo (base64; decode to PNG)
- Dataset classification: `assets/dataset-classification.png.b64` in repo (base64; decode to PNG)
- Owl: `assets/owl.svg`

## Reproduce

12 answers in `sql/q01.sql` … `sql/q12.sql`, recomputed independently in pandas
(parity 12/12), single-source definitions in `definitions.yaml`, values in
`outputs/metrics.json`. Tests: `.venv/bin/python tests/run_tests.py` (26 tests).
