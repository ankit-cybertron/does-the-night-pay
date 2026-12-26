import Owl from './Owl.jsx';
import { useEffect, useMemo, useState } from 'react';

const ALL = 'All';
const inr = (v, d = 2) => v == null || !isFinite(v) ? '—' : `${v < 0 ? '-₹' : '₹'}${Math.abs(v).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })}`;
const num = (v, d = 0) => v == null || !isFinite(v) ? '—' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (v, d = 2) => v == null || !isFinite(v) ? '—' : `${v.toFixed(d)}%`;
const sum = (rows, k) => rows.reduce((a, r) => a + (r[k] || 0), 0);

function Bars({ data, unit, caption, color = () => '#0E7C7B' }) {
  const vals = data.map(d => d.value).filter(v => v != null && isFinite(v));
  const max = Math.max(...vals, 0), min = Math.min(...vals, 0), range = (max - min) || 1;
  const W = 720, H = 280, pad = 44, bw = (W - pad * 2) / data.length;
  const y = v => pad + (max - v) / range * (H - pad * 2);
  return (<figure className="chart">
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={caption}>
      <line x1={pad} x2={W - pad} y1={y(0)} y2={y(0)} stroke="#94A3B8" strokeWidth="1.5" />
      {data.map((d, i) => d.value == null ? (
        <text key={d.label} x={pad + bw * i + bw / 2} y={y(0) - 8} textAnchor="middle" className="svg-muted">no orders</text>
      ) : (<g key={d.label}>
        <rect className="bar" x={pad + bw * i + bw * 0.18} width={bw * 0.64}
          y={Math.min(y(d.value), y(0))} height={Math.max(Math.abs(y(d.value) - y(0)), 2)}
          rx="5" fill={d.value < 0 ? '#C0392B' : color(d)}><title>{`${d.label}: ${d.display}`}</title></rect>
        <text x={pad + bw * i + bw / 2} y={d.value < 0 ? y(d.value) + 18 : y(d.value) - 8} textAnchor="middle" className="svg-val">{d.display}</text>
      </g>))}
      {data.map((d, i) => <text key={'l' + d.label} x={pad + bw * i + bw / 2} y={H - 12} textAnchor="middle" className="svg-lab">{d.short || d.label}</text>)}
    </svg>
    <figcaption>{caption} ({unit})</figcaption>
    <details><summary>Data table</summary><table><thead><tr><th>Category</th><th>{unit}</th></tr></thead>
      <tbody>{data.map(d => <tr key={d.label}><td>{d.label}</td><td>{d.display}</td></tr>)}</tbody></table></details>
  </figure>);
}

function Kpi({ label, value, note, tone = '' }) {
  return <div className={`kpi ${tone}`}><div className="kpi-label">{label}</div><div className="kpi-value">{value}</div><div className="kpi-note">{note}</div></div>;
}

export default function App() {
  const [data, setData] = useState(null), [err, setErr] = useState('');
  const [city, setCity] = useState(ALL), [band, setBand] = useState(ALL), [week, setWeek] = useState(ALL), [group, setGroup] = useState(ALL);
  const [tab, setTab] = useState('Executive');
  useEffect(() => { fetch('/dashboard_data.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(setData).catch(e => setErr(String(e))); }, []);
  const slice = useMemo(() => {
    if (!data) return null;
    const rows = data.cube.filter(r => (city === ALL || r.city === city) && (band === ALL || r.hour_band === band) && (week === ALL || String(r.week) === week) && (group === ALL || r.group === group));
    const orders = sum(rows, 'orders'), gmv = sum(rows, 'gmv'), net = sum(rows, 'net_gmv');
    let fully = null, fullyNote;
    if (band.startsWith('Night') && group === ALL) {
      const sn = data.store_nights.filter(r => (city === ALL || r.city === city) && (week === ALL || String(r.week) === week));
      if (sum(sn, 'orders')) { fully = sum(sn, 'margin_fully_loaded') / sum(sn, 'orders'); fullyNote = `after ₹2,300/store-night over ${num(sn.length)} store-nights (${(sum(sn, 'orders') / sn.length).toFixed(1)} orders/store-night)`; }
    } else fullyNote = !band.startsWith('Night') ? 'defined only for the Night band (whole store-nights)' : 'store cost is shared across groups — not allocated by group';
    const rep = data.repeat_cube.find(r => r.city === city && r.hour_band === band && String(r.week) === week && r.group === group);
    const isQ8 = city === ALL && band.startsWith('Night') && week === ALL && group === ALL;
    return { rows, orders, gmv, net, aov: orders ? gmv / orders : null,
      before: orders ? sum(rows, 'margin_before_store') / orders : null,
      refundAdj: orders ? sum(rows, 'margin_refund_adj_before_store') / orders : null,
      onTime: orders ? 100 * sum(rows, 'on_time_orders') / orders : null, fully, fullyNote,
      repeat: rep && rep.customers ? 100 * rep.repeat_customers / rep.customers : null,
      repeatNote: rep ? `${num(rep.repeat_customers)} of ${num(rep.customers)} customers, 2+ orders in slice${isQ8 ? ' — this is Q8 exactly' : ''}` : 'within-slice repeat (see Data quality)' };
  }, [data, city, band, week, group]);

  if (err) return <main className="wrap"><div className="hero-title"><Owl size={72} /><h1>Does the night pay?</h1></div><p role="alert">Could not load dashboard aggregates ({err}).</p></main>;
  if (!data || !slice) return <main className="wrap" aria-busy="true"><div className="skeleton" /><p>Loading aggregates…</p></main>;

  const h = data.headline, ops = data.operations, dims = data.dimensions;
  const bandAgg = dims.hour_bands.map(b => {
    const rows = data.cube.filter(r => r.hour_band === b && (city === ALL || r.city === city) && (week === ALL || String(r.week) === week) && (group === ALL || r.group === group));
    const o = sum(rows, 'orders');
    return { label: b, short: b.split(' ')[0], orders: o,
      margin: o ? sum(rows, 'margin_before_store') / o : null,
      onTime: o ? 100 * sum(rows, 'on_time_orders') / o : null, aov: o ? sum(rows, 'gmv') / o : null };
  });
  const nightRows = data.cube.filter(r => r.hour_band.startsWith('Night'));
  const dayRows = data.cube.filter(r => !r.hour_band.startsWith('Night'));
  const dayMargin = sum(dayRows, 'margin_before_store') / sum(dayRows, 'orders');
  const nightAov = sum(nightRows, 'gmv') / sum(nightRows, 'orders');
  const dayAov = sum(dayRows, 'gmv') / sum(dayRows, 'orders');
  const cityMargin = [...data.unit_economics.city_margin].sort((a, b) => a.margin_fully_loaded_per_order - b.margin_fully_loaded_per_order);
  const wf = data.unit_economics.waterfall_night;
  const expWeeks = dims.weeks.map(w => data.experiment_weekly.find(r => r.week === w && r.group === 'free_delivery'));
  const hist = (() => { const bins = Array.from({ length: 10 }, (_, i) => ({ label: `${i * 10}–${i * 10 + 9}`, short: `${i * 10}`, value: 0 }));
    data.store_nights.forEach(r => { bins[Math.min(9, Math.floor(r.orders / 10))].value++; });
    return bins.map(b => ({ ...b, display: num(b.value) })); })();
  const sliceLabel = [city === ALL ? 'All cities' : city, band === ALL ? 'All hour bands' : band, week === ALL ? 'Weeks 1–8' : `Week ${week}`, group === ALL ? 'All groups' : group === 'free_delivery' ? 'Free delivery' : 'Control (pays ₹25)'].join(' · ');
  const tabs = ['Executive', 'Unit economics', 'Operations', 'Experiment', 'Data quality', 'Bonus'];

  return (<>
    <header className="hero"><div className="wrap">
      <p className="kicker">Zippto Night Owl · midnight–4 AM</p>
      <div className="hero-title"><Owl size={72} /><h1>Does the night pay?</h1></div>
      <p className="subtitle">Night orders earn before store cost and lose after it: the fixed ₹2,300 per store-night is spread over too few orders. Every figure below is filterable and traceable to aggregates.</p>
      <div className="hero-cards">
        <Kpi label="Night margin before store cost" value={inr(h.margin_before_store_per_night_order)} note="per night order, since launch" tone="pos" />
        <Kpi label="Night margin fully loaded" value={inr(h.margin_fully_loaded_per_night_order)} note="after ₹2,300/store-night" tone="neg" />
        <Kpi label="Orders / store-night" value={h.mean_orders_per_store_night.toFixed(2)} note={`break-even ≈ ${h.break_even_orders_per_store_night.toFixed(2)}`} />
        <Kpi label="Free-delivery lift (pooled)" value={`+${h.experiment_lift_pct.toFixed(2)}%`} note="decays to ~0 by week 8 — see Experiment" />
      </div>
      <p className="hero-facts">{num(h.night_orders)} night orders · {h.night_share_pct.toFixed(2)}% of {num(h.orders_since_launch)} orders since launch · day margin {inr(dayMargin)}/order · worst city {h.worst_city} {inr(h.worst_city_margin)}/night order</p>
      <p className="hero-links"><a href="/report.pdf">Full report (PDF)</a><a href="/cfo_memo.pdf">CFO memo (PDF)</a><a href="/dashboard_data.json">Aggregates (JSON)</a></p>
    </div></header>

    <main className="wrap">
      <section className="filters" aria-label="Filters">
        {[['City', city, setCity, [ALL, ...dims.cities]], ['Hour band (IST)', band, setBand, [ALL, ...dims.hour_bands]],
          ['Week since launch', week, setWeek, [ALL, ...dims.weeks.map(String)]], ['Experiment group', group, setGroup, [ALL, ...dims.groups]]
        ].map(([label, val, set, opts]) => (
          <label key={label}>{label}<select value={val} onChange={e => set(e.target.value)}>
            {opts.map(o => <option key={o} value={o}>{o === ALL ? (label === 'Week since launch' ? 'All weeks (1–8)' : label === 'Experiment group' ? 'All users' : 'All') : label === 'Week since launch' ? `Week ${o}` : o === 'free_delivery' ? 'Free delivery' : o === 'control' ? 'Control (pays ₹25)' : o}</option>)}
          </select></label>))}
        <p className="filter-note">Group filter does not apply to the Experiment tab (assigned-user denominators). Early [04,06) has no delivered orders since launch — an empty slice is a finding, not a bug.</p>
      </section>

      <p className="slice"><strong>Showing:</strong> {sliceLabel} · cleaned delivered orders since launch</p>
      {slice.orders === 0 && <div className="empty" role="status">No delivered orders in this slice. KPIs are shown as unavailable rather than zero — e.g. Early [04,06) is empty since launch by design of the night window. Change a filter to continue.</div>}
      <section className="kpi-grid" aria-label="Key metrics">
        <Kpi label="Orders" value={slice.orders ? num(slice.orders) : '—'} note="delivered, in slice" />
        <Kpi label="GMV" value={slice.orders ? '₹' + num(Math.round(slice.gmv)) : '—'} note={slice.orders ? `net GMV ₹${num(Math.round(slice.net))} (GMV − refunds)` : ''} />
        <Kpi label="AOV" value={slice.aov ? inr(slice.aov, 0) : '—'} note="gross GMV / order" />
        <Kpi label="Margin / order — before store" value={inr(slice.before)} note={slice.refundAdj != null ? `refund-adjusted ${inr(slice.refundAdj)}` : ''} tone={slice.before >= 0 ? 'pos' : 'neg'} />
        <Kpi label="Margin / order — fully loaded" value={slice.fully != null ? inr(slice.fully) : 'Not defined here'} note={slice.fullyNote} tone={slice.fully != null ? (slice.fully >= 0 ? 'pos' : 'neg') : 'undef'} />
        <Kpi label="Repeat rate" value={pct(slice.repeat)} note={slice.repeatNote} />
        <Kpi label="On-time" value={pct(slice.onTime)} note="delivered ≤ promised minutes" />
      </section>

      <nav className="tabs" aria-label="Sections">{tabs.map(t => <button key={t} aria-pressed={tab === t} className={tab === t ? 'active' : ''} onClick={() => setTab(t)}>{t}</button>)}</nav>

      {tab === 'Executive' && <section className="panel">
        <div className="verdict"><strong>Verdict in one line:</strong> nights are contribution-positive before store cost and negative after it — density per store-night, not order-level economics, is the problem. The fee waiver lifts orders but the lift decays; it does not fix the fixed-cost spread.</div>
        <h2>Contribution before store cost, by hour band (₹/order)</h2>
        <Bars caption="Margin before store cost per delivered order by hour band; night highlighted in amber in the table below. Early band has no delivered orders." unit="₹/order"
          color={d => d.label.startsWith('Night') ? '#E8A33D' : '#0E7C7B'}
          data={bandAgg.map(b => ({ label: b.label, short: b.short, value: b.margin, display: b.margin == null ? 'no orders' : inr(b.margin, 0) }))} />
        <h2>Night vs day at a glance (since launch)</h2>
        <table><thead><tr><th>Measure</th><th>Night [00,04)</th><th>Day (all other bands)</th></tr></thead><tbody>
          <tr><td>AOV</td><td>{inr(nightAov)}</td><td>{inr(dayAov)}</td></tr>
          <tr><td>Margin/order before store</td><td>{inr(h.margin_before_store_per_night_order)}</td><td>{inr(dayMargin)}</td></tr>
          <tr><td>On-time (≤ promised)</td><td>{pct(ops.on_time_le_night_pct)}</td><td>{pct(ops.on_time_le_day_pct)}</td></tr>
          <tr><td>Refund rate (original-order attribution)</td><td>{pct(ops.refund_rate_night_pct)}</td><td>{pct(ops.refund_rate_day_pct)}</td></tr>
          <tr><td>Repeat rate (2+ night orders, Q8)</td><td>{pct(h.repeat_rate_pct)} of {num(h.night_customers)} night customers</td><td>—</td></tr>
        </tbody></table>
        <h2>City drill-down — night margin, fully loaded (₹/night order)</h2>
        <Bars caption="Fully-loaded night margin by city, worst first; Hyderabad is worst because the same four stores serve a smaller customer base." unit="₹/night order"
          data={cityMargin.map(c => ({ label: c.city, value: c.margin_fully_loaded_per_order, display: inr(c.margin_fully_loaded_per_order) }))} />
        <table><thead><tr><th>City</th><th>Night orders</th><th>Before store</th><th>Store cost/order</th><th>Fully loaded</th></tr></thead>
          <tbody>{cityMargin.map(c => <tr key={c.city}><td>{c.city}</td><td>{num(c.orders)}</td><td>{inr(c.margin_before_store_per_order)}</td><td>{inr(c.store_cost_per_order)}</td><td className="neg-text">{inr(c.margin_fully_loaded_per_order)}</td></tr>)}</tbody></table>
      </section>}

      {tab === 'Unit economics' && <section className="panel">
        <h2>Night unit-economics waterfall (₹/night order)</h2>
        <table><thead><tr><th>Component</th><th>₹/order</th></tr></thead><tbody>
          {wf.map(([label, v, kind]) => <tr key={label} className={kind === 'total' ? 'total' : ''}><td>{label}</td><td className={v < 0 ? 'neg-text' : ''}>{inr(v)}</td></tr>)}
        </tbody></table>
        <p>Refund-adjusted fully-loaded margin: {inr(h.margin_refund_adj_fully_loaded_per_night_order)}/order. Store cost is {inr(h.store_cost_per_night_order)}/order at {h.mean_orders_per_store_night.toFixed(2)} orders/store-night vs break-even {h.break_even_orders_per_store_night.toFixed(2)}.</p>
        <h2>Store-night density (orders per store-night, {num(data.store_nights.length)} store-nights)</h2>
        <Bars caption={`Histogram of orders per store-night. Mean ${h.mean_orders_per_store_night.toFixed(2)} sits well below break-even ${h.break_even_orders_per_store_night.toFixed(2)}; only ${num(data.store_nights.filter(r => r.margin_fully_loaded > 0).length)} of ${num(data.store_nights.length)} store-nights were margin-positive.`} unit="store-nights" data={hist} />
        <div className="decision"><h2>CFO decision — two decisions, not one</h2>
          <p><strong>1. Footprint: shrink it, do not close it, do not keep 16 stores as-is.</strong> Pilot consolidation from 16 night stores (4/city) toward 10 (3/3/2/2), gated on measured order retention. Do not exit any city.</p>
          <p><strong>2. Fee waiver: withdraw the blanket free-delivery waiver and restore the ₹25 night fee.</strong> It improves margin in every scenario branch and fixes nights in none: necessary, not sufficient.</p>
          <table><thead><tr><th>Scenario (CFO memo)</th><th>Margin/order</th><th>Frame</th></tr></thead><tbody>
            <tr><td>Current (waiver in place, 32.75 orders/store-night)</td><td>-₹21.52</td><td>Retrospective, 8 weeks</td></tr>
            <tr><td>All pay ₹25, volume unchanged</td><td>-₹8.10</td><td>Retrospective counterfactual</td></tr>
            <tr><td>All pay ₹25, pooled lift removed (30.47 orders/store-night)</td><td>-₹13.34</td><td>Retrospective counterfactual</td></tr>
            <tr><td>Above, then volume ×1.2 (36.57)</td><td>-₹0.76</td><td>Hypothetical growth on the no-waiver base</td></tr>
            <tr><td>Break-even, all-pay-₹25 regime</td><td>37.02 orders/store-night</td><td>Threshold</td></tr>
          </tbody></table>
          <p><a href="/cfo_memo.pdf">Read the CFO memo (PDF)</a> · <a href="/report.pdf">Full report (PDF)</a></p></div>
      </section>}

      {tab === 'Operations' && <section className="panel">
        <h2>On-time % by hour band (≤ promised minutes)</h2>
        <Bars caption={`On-time percentage by hour band. Night promise is ${ops.promised_night} minutes, day promise is ${ops.promised_day} minutes — the night looks better partly because its promise is looser.`} unit="% on-time"
          color={d => d.label.startsWith('Night') ? '#E8A33D' : '#0E7C7B'}
          data={bandAgg.map(b => ({ label: b.label, short: b.short, value: b.onTime, display: b.onTime == null ? 'no orders' : pct(b.onTime, 1) }))} />
        <table><thead><tr><th>Measure</th><th>Night</th><th>Day</th></tr></thead><tbody>
          <tr><td>On-time ≤ promised</td><td>{pct(ops.on_time_le_night_pct)}</td><td>{pct(ops.on_time_le_day_pct)}</td></tr>
          <tr><td>On-time &lt; promised (sensitivity)</td><td>{pct(ops.on_time_lt_night_pct)}</td><td>—</td></tr>
          <tr><td>Mean delivered minutes</td><td>{ops.mean_minutes_night.toFixed(2)}</td><td>{ops.mean_minutes_day.toFixed(2)}</td></tr>
          <tr><td>Promised minutes (mode)</td><td>{ops.promised_night}</td><td>{ops.promised_day}</td></tr>
          <tr><td>Refund rate</td><td>{pct(ops.refund_rate_night_pct)}</td><td>{pct(ops.refund_rate_day_pct)}</td></tr>
        </tbody></table>
        <p className="note">Promise asymmetry: night deliveries take longer on average ({ops.mean_minutes_night.toFixed(2)} vs {ops.mean_minutes_day.toFixed(2)} minutes) yet score higher on-time because the night promise is {ops.promised_night} minutes vs {ops.promised_day} by day.</p>
      </section>}

      {tab === 'Experiment' && <section className="panel">
        <h2>Free-delivery experiment — assigned-user (ITT) readout</h2>
        <p>Group filter does not apply here; denominators are all assigned users.</p>
        <table><thead><tr><th>Group</th><th>Assigned users</th><th>Night orders</th><th>Orders / assigned user</th></tr></thead><tbody>
          <tr><td>Free delivery</td><td>{num(data.experiment_summary.assigned.free_delivery)}</td><td>{num(data.experiment_summary.night_orders.free_delivery)}</td><td>{data.experiment_summary.orders_per_assigned_user.free_delivery.toFixed(6)}</td></tr>
          <tr><td>Control (pays ₹25)</td><td>{num(data.experiment_summary.assigned.control)}</td><td>{num(data.experiment_summary.night_orders.control)}</td><td>{data.experiment_summary.orders_per_assigned_user.control.toFixed(6)}</td></tr>
        </tbody></table>
        <p><strong>Pooled lift: +{data.experiment_summary.lift_pct.toFixed(2)}%</strong> in night orders per assigned user — but it decays week by week, so the pooled figure overstates the steady state.</p>
        <h2>Weekly lift (% vs control, same week)</h2>
        <Bars caption="Weekly free-delivery lift decays from week 1 to about zero by week 8: novelty, not a durable habit effect at this horizon." unit="% lift"
          color={() => '#E8A33D'} data={expWeeks.map(r => ({ label: `Week ${r.week}`, short: `W${r.week}`, value: r.lift_pct, display: `${r.lift_pct >= 0 ? '+' : ''}${r.lift_pct.toFixed(2)}%` }))} />
        <table><thead><tr><th>Week</th><th>Free: orders/user</th><th>Control: orders/user</th><th>Lift</th></tr></thead><tbody>
          {dims.weeks.map(w => { const f = data.experiment_weekly.find(r => r.week === w && r.group === 'free_delivery'); const c = data.experiment_weekly.find(r => r.week === w && r.group === 'control');
            return <tr key={w}><td>{w}</td><td>{f.orders_per_assigned_user.toFixed(6)}</td><td>{c.orders_per_assigned_user.toFixed(6)}</td><td>{f.lift_pct >= 0 ? '+' : ''}{f.lift_pct.toFixed(2)}%</td></tr>; })}
        </tbody></table>
      </section>}

      {tab === 'Data quality' && <section className="panel">
        <h2>Cleaning waterfall</h2>
        <table><thead><tr><th>Step</th><th>Rows</th></tr></thead><tbody>
          {data.data_quality.waterfall.map(r => <tr key={r.step}><td>{r.step}</td><td>{num(r.rows)}</td></tr>)}
        </tbody></table>
        <h2>Issues found and fixed</h2>
        <table><thead><tr><th>Issue</th><th>Rows</th><th>Fix</th><th>Before → after</th></tr></thead><tbody>
          {data.data_quality.issues.map(r => <tr key={r.issue}><td>{r.issue}</td><td>{num(r.rows)}</td><td>{r.fix}</td><td>{r.before} → {r.after}</td></tr>)}
        </tbody></table>
        <h2>Definitions</h2>
        <ul>{Object.entries(data.meta.definitions).map(([k, v]) => <li key={k}><strong>{k}:</strong> {v}</li>)}</ul>
        <p className="note">{data.meta.population}. Night = [00:00,04:00) IST; since launch ≥28 Sep 2026; net GMV = GMV − refunds; on-time = delivered ≤ promised; refunds attributed to the original order.</p>
      </section>}

      {tab === 'Bonus' && <section className="panel">
        <h2>Halo and forecast — labelled, bounded, scenario-only</h2>
        <p><strong>Day halo:</strong> {data.bonus.halo.estimand}. Upper 95% money bound for the 8-week free group: {inr(data.bonus.halo.money_bound.max_plausible_halo_value_8wk_free_group_inr, 0)} — compare with the 8-week night loss; no measured day halo pays for it. Night availability itself was never randomised, so a habit effect of nights existing is unidentified, neither confirmed nor refuted.</p>
        <p><strong>Forecast:</strong> {data.bonus.forecast.form.replaceAll('_', ' ')}; best backtest method {data.bonus.forecast.backtest_best_method_by_mae}; interval coverage 80%: {data.bonus.forecast.interval_backtest_coverage.coverage_80pct.toFixed(2)}%, 95%: {data.bonus.forecast.interval_backtest_coverage.coverage_95pct.toFixed(2)}% (reported, not assumed).</p>
        <table><thead><tr><th>4-week scenario</th><th>Orders/night</th><th>Orders/store-night</th></tr></thead><tbody>
          {Object.entries(data.bonus.forecast.scenarios_4wk).map(([k, v]) => <tr key={k}><td>{k.replaceAll('_', ' ')}</td><td>{v.forecast_orders_per_night.toFixed(2)}</td><td>{v.forecast_orders_per_store_night.toFixed(2)}</td></tr>)}
        </tbody></table>
        <p className="note">Every scenario stays below break-even density ({h.break_even_orders_per_store_night.toFixed(2)} orders/store-night at the current mix).</p>
      </section>}

      <footer>
        <p>{data.meta.label} · Source: {data.meta.source} · {data.meta.population}.</p>
        <p><strong>React twin, not the scored dashboard.</strong> This Cloudflare Pages site is the supplementary React front door. The scored M5 dashboard is the Streamlit app (<code>app/streamlit_app.py</code>), which runs on Streamlit hosting — Streamlit (Python) does not run on Cloudflare Pages/Workers, and this URL is not Streamlit. Both twins read the same <code>dashboard_data.json</code> aggregates; any numeric difference is a defect.</p>
        <p><a href="/report.pdf">Full report (PDF)</a> · <a href="/cfo_memo.pdf">CFO memo (PDF)</a> · <a href="/dashboard_data.json">Aggregates (JSON)</a></p>
      </footer>
    </main>
  </>);
}
