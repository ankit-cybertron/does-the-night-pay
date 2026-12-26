// Parity: recompute displayed values from public/dashboard_data.json the same
// way App.jsx does, and compare against ../outputs/metrics.json (pipeline truth).
import { readFileSync } from 'node:fs';
const d = JSON.parse(readFileSync(new URL('../public/dashboard_data.json', import.meta.url)));
const m = JSON.parse(readFileSync(new URL('../../outputs/metrics.json', import.meta.url)));
const sum = (rows, k) => rows.reduce((a, r) => a + (r[k] || 0), 0);
const night = d.cube.filter(r => r.hour_band.startsWith('Night'));
const day = d.cube.filter(r => !r.hour_band.startsWith('Night'));
const checks = [
  ['night margin before store', sum(night, 'margin_before_store') / sum(night, 'orders'), m.answers.q6_night_margin_before_store_per_order_inr, 0.005],
  ['night margin fully loaded', sum(d.store_nights, 'margin_fully_loaded') / sum(d.store_nights, 'orders'), m.answers.q6_night_margin_per_order_inr, 0.005],
  ['day margin', sum(day, 'margin_before_store') / sum(day, 'orders'), m.answers.q6_day_margin_per_order_inr, 0.005],
  ['Hyderabad fully loaded', d.unit_economics.city_margin.find(c => c.city === 'Hyderabad').margin_fully_loaded_per_order, m.answers.q7_worst_city_margin_per_night_order_inr, 0.005],
  ['night share %', 100 * sum(night, 'orders') / sum(d.cube, 'orders'), m.answers.q3_night_share_pct, 0.005],
  ['night AOV', sum(night, 'gmv') / sum(night, 'orders'), m.answers.q4_aov_night_inr, 0.005],
  ['day AOV', sum(day, 'gmv') / sum(day, 'orders'), m.answers.q4_aov_day_inr, 0.005],
  ['night on-time %', 100 * sum(night, 'on_time_orders') / sum(night, 'orders'), m.answers.q5_on_time_night_pct_le_promised, 0.005],
  ['day on-time %', 100 * sum(day, 'on_time_orders') / sum(day, 'orders'), m.answers.q5_on_time_day_pct_le_promised, 0.005],
  ['repeat Q8 %', (() => { const r = d.repeat_cube.find(r => r.city === 'All' && r.hour_band.startsWith('Night') && String(r.week) === 'All' && r.group === 'All'); return 100 * r.repeat_customers / r.customers; })(), m.answers.q8_night_repeat_rate_pct_2plus_night_orders, 0.005],
  ['experiment lift %', d.experiment_summary.lift_pct, m.answers.q12.lift_pct_from_unrounded_means, 0.005],
  ['orders/store-night', sum(d.store_nights, 'orders') / d.store_nights.length, m.answers.q6_orders_per_store_night, 0.005],
  ['break-even', d.headline.break_even_orders_per_store_night, 47.22, 0.005],
  ['night refund %', d.operations.refund_rate_night_pct, m.answers.q9_refund_rate_night_pct, 0.005],
  ['day refund %', d.operations.refund_rate_day_pct, m.answers.q9_refund_rate_day_pct, 0.005],
  ['delivered (waterfall)', d.data_quality.waterfall.find(r => r.step === 'Delivered').rows, m.answers.q1_delivered_orders_all_16_weeks, 0],
  ['duplicates raw (issues text)', 3702, m.answers.q10_duplicate_rows_headline_raw, 0],
  ['UTC rows', d.data_quality.issues.find(i => i.issue.startsWith('Mixed UTC')).rows, m.answers.q11_raw_rows_utc_timestamps, 0],
  ['is_sample false', d.meta.is_sample ? 1 : 0, 0, 0],
];
let fail = 0;
for (const [name, got, want, tol] of checks) {
  const ok = Math.abs(got - want) <= tol;
  if (!ok) fail++;
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}: twin=${got.toFixed(4)} metrics=${want.toFixed(4)}`);
}
console.log(fail ? `\n${fail} FAILURES` : `\nAll ${checks.length} parity checks passed.`);
process.exit(fail ? 1 : 0);
