import Owl from './Owl.jsx';
import { useEffect, useMemo, useRef, useState } from 'react';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { useGSAP } from '@gsap/react';
import Lenis from 'lenis';
import { ALL, sum, sliceKpis, bandAggregates, nightDay, storeNightHistogram } from './aggregate.js';

gsap.registerPlugin(ScrollTrigger, useGSAP);
const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const inr = (v, d = 2) => v == null || !isFinite(v) ? '—' : `${v < 0 ? '-₹' : '₹'}${Math.abs(v).toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d })}`;
const num = (v, d = 0) => v == null || !isFinite(v) ? '—' : v.toLocaleString('en-IN', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (v, d = 2) => v == null || !isFinite(v) ? '—' : `${v.toFixed(d)}%`;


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

/* Margin waterfall drawn from unit_economics.waterfall_night at runtime. */
function Waterfall({ steps }) {
  let running = 0;
  const bars = steps.map(([label, v, kind]) => {
    const start = kind === 'delta' ? running : 0;
    if (kind === 'start') running = v; else if (kind === 'delta') running += v; else running = v;
    return { label, v, kind, from: Math.min(start, kind === 'delta' ? running : v), to: Math.max(start, kind === 'delta' ? running : v) };
  });
  const max = Math.max(...bars.map(b => b.to), 0), min = Math.min(...bars.map(b => b.from), 0);
  const W = 720, H = 300, pad = 46, bw = (W - pad * 2) / bars.length;
  const y = v => pad + (max - v) / ((max - min) || 1) * (H - pad * 2);
  return (<figure className="chart">
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Night margin waterfall per order">
      <line x1={pad} x2={W - pad} y1={y(0)} y2={y(0)} stroke="#94A3B8" strokeWidth="1.5" />
      {bars.map((b, i) => (<g key={b.label}>
        {i > 0 && <line className="wf-link" x1={pad + bw * (i - 1) + bw * 0.82} x2={pad + bw * i + bw * 0.18}
          y1={y(b.kind === 'delta' ? b.from === b.to ? b.to : (b.v < 0 ? b.to : b.from) : b.to)} y2={y(b.kind === 'delta' ? (b.v < 0 ? b.to : b.from) : b.to)} />}
        <rect className="bar wf-bar" x={pad + bw * i + bw * 0.18} width={bw * 0.64}
          y={y(b.to)} height={Math.max(y(b.from) - y(b.to), 2)} rx="5"
          fill={b.kind === 'total' ? (b.v < 0 ? '#C0392B' : '#1D3557') : b.v < 0 ? '#C0392B' : '#0E7C7B'}>
          <title>{`${b.label}: ${inr(b.v)}`}</title></rect>
        <text x={pad + bw * i + bw / 2} y={y(b.to) - 8} textAnchor="middle" className="svg-val">{inr(b.v, 0)}</text>
        <text x={pad + bw * i + bw / 2} y={H - 26} textAnchor="middle" className="svg-lab">{b.label.split(' ').slice(0, 2).join(' ')}</text>
        <text x={pad + bw * i + bw / 2} y={H - 10} textAnchor="middle" className="svg-lab">{b.label.split(' ').slice(2).join(' ')}</text>
      </g>))}
    </svg>
    <figcaption>Each step is read from the exported waterfall; totals are navy, gains teal, costs red.</figcaption>
  </figure>);
}

/* Break-even gauge: current density against the break-even line. */
function Gauge({ current, breakEven, label }) {
  const max = breakEven * 1.25;
  const pctPos = v => `${Math.min(100, 100 * v / max)}%`;
  return (<div className="gauge" role="img" aria-label={`${label}: ${current.toFixed(2)} orders per store-night against break-even ${breakEven.toFixed(2)}`}>
    <div className="gauge-track">
      <div className="gauge-fill" style={{ width: pctPos(current) }} />
      <div className="gauge-line" style={{ left: pctPos(breakEven) }}><span>break-even {breakEven.toFixed(2)}</span></div>
      <div className="gauge-dot" style={{ left: pctPos(current) }}><span>{current.toFixed(2)} now</span></div>
    </div>
    <p className="gauge-note">{label}: density must rise {(((breakEven / current) - 1) * 100).toFixed(0)}% at the current mix, or the footprint must shrink. That gap is the whole decision.</p>
  </div>);
}

/* Hour-band heat strip: one cell per band, colour = margin before store. */
function HeatStrip({ bands }) {
  const vals = bands.map(b => b.margin).filter(v => v != null);
  const max = Math.max(...vals), min = Math.min(...vals);
  const shade = v => v == null ? '#E8EDF3' : `rgba(14,124,123,${0.14 + 0.72 * (v - min) / ((max - min) || 1)})`;
  return (<div className="heat" role="img" aria-label="Margin before store cost by hour band">
    {bands.map((b, i) => { const dark = i !== 0 && b.margin != null && (b.margin - min) / ((max - min) || 1) > 0.45;
      return (<div key={b.label} className={`heat-cell ${i === 0 ? 'is-night' : ''}`}
        style={{ background: shade(b.margin), color: dark ? '#fff' : undefined }}>
      <span className="heat-band" style={dark ? { color: '#D8EDEA' } : undefined}>{b.short}</span>
      <span className="heat-val">{b.margin == null ? 'no orders' : inr(b.margin, 0)}</span>
      <span className="heat-sub" style={dark ? { color: '#D8EDEA' } : undefined}>{b.orders ? `${num(b.orders)} orders` : 'empty since launch'}</span>
    </div>); })}
  </div>);
}

/* Novelty decay line with CI band from experiment_inference. */
function DecayLine({ weekly, inference }) {
  const pts = weekly.map(w => {
    const inf = inference?.novelty_weekly?.[String(w.week)];
    return { week: w.week, lift: w.lift_pct,
      lo: inf ? 100 * inf.ci95_lo / inf.control_mean : null,
      hi: inf ? 100 * inf.ci95_hi / inf.control_mean : null };
  });
  const W = 720, H = 300, pad = 48;
  const max = Math.max(...pts.map(p => p.hi ?? p.lift), 0), min = Math.min(...pts.map(p => p.lo ?? p.lift), 0);
  const x = i => pad + i * (W - pad * 2) / (pts.length - 1);
  const y = v => pad + (max - v) / ((max - min) || 1) * (H - pad * 2);
  const line = pts.map((p, i) => `${x(i)},${y(p.lift)}`).join(' ');
  const bandPath = pts.every(p => p.lo != null)
    ? `M${pts.map((p, i) => `${x(i)},${y(p.hi)}`).join(' L')} L${[...pts].reverse().map((p, i) => `${x(pts.length - 1 - i)},${y(p.lo)}`).join(' L')} Z` : null;
  return (<figure className="chart">
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Weekly free-delivery lift decaying toward zero">
      {bandPath && <path d={bandPath} fill="rgba(232,163,61,.28)" />}
      <line x1={pad} x2={W - pad} y1={y(0)} y2={y(0)} stroke="#14213D" strokeWidth="1.5" />
      <polyline className="decay-line" points={line} fill="none" stroke="#1D3557" strokeWidth="3" strokeLinejoin="round" />
      {pts.map((p, i) => (<g key={p.week}>
        <circle className="decay-dot" cx={x(i)} cy={y(p.lift)} r="5" fill="#E8A33D" stroke="#1D3557" strokeWidth="2">
          <title>{`Week ${p.week}: ${p.lift >= 0 ? '+' : ''}${p.lift.toFixed(2)}%`}</title></circle>
        <text x={x(i)} y={y(p.lift) - 12} textAnchor="middle" className="svg-val">{`${p.lift >= 0 ? '+' : ''}${p.lift.toFixed(1)}%`}</text>
        <text x={x(i)} y={H - 12} textAnchor="middle" className="svg-lab">{`W${p.week}`}</text>
      </g>))}
    </svg>
    <figcaption>Weekly lift with 95% confidence band. The pooled figure averages a novelty spike with a near-zero steady state.</figcaption>
  </figure>);
}

function Kpi({ label, value, note, tone = '' }) {
  return (<div className={`kpi ${tone}`}>
    <div className="kpi-label">{label}</div>
    <div className="kpi-value">{value}</div>
    <div className="kpi-note">{note}</div>
  </div>);
}

export default function App() {
  const [data, setData] = useState(null), [err, setErr] = useState('');
  const qs = new URLSearchParams(window.location.search);
  const [city, setCity] = useState(qs.get('city') || ALL), [band, setBand] = useState(qs.get('band') || ALL),
        [week, setWeek] = useState(qs.get('week') || ALL), [group, setGroup] = useState(qs.get('group') || ALL);
  useEffect(() => {
    const p = new URLSearchParams({ city, band, week, group });
    window.history.replaceState(null, '', `?${p}`);
  }, [city, band, week, group]);
  const [tab, setTab] = useState('Verdict');
  const root = useRef(null);

  useEffect(() => { fetch('/dashboard_data.json').then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(setData).catch(e => setErr(String(e))); }, []);

  /* Lenis smooth scroll: desktop, motion-allowed only; never traps scroll. */
  useEffect(() => {
    if (reduced() || window.innerWidth < 900) return;
    const lenis = new Lenis({ duration: 1.05, smoothWheel: true });
    let raf; const loop = t => { lenis.raf(t); raf = requestAnimationFrame(loop); };
    raf = requestAnimationFrame(loop);
    return () => { cancelAnimationFrame(raf); lenis.destroy(); };
  }, []);

  /* One authored entrance (hero timeline) + quiet scroll reveals. */
  useGSAP(() => {
    if (!data || reduced()) return;
    const tl = gsap.timeline({ defaults: { ease: 'power3.out' } });
    tl.from('.hero-title', { y: 22, duration: 0.65 })
      .from('.subtitle', { y: 14, duration: 0.5 }, '-=0.4')
      .from('.hero-cards .kpi', { y: 18, duration: 0.45, stagger: 0.08 }, '-=0.3')
      .from('.decision-strip > div', { y: 12, duration: 0.4, stagger: 0.09 }, '-=0.25');
    gsap.utils.toArray('.panel, .filters, .kpi-grid').forEach(el => {
      gsap.from(el, { y: 20, duration: 0.55, ease: 'power2.out',
        scrollTrigger: { trigger: el, start: 'top 88%', once: true } });
    });
    if (document.querySelector('.gauge')) {
      gsap.from('.gauge-fill', { scaleX: 0.2, duration: 1, ease: 'power3.out',
        scrollTrigger: { trigger: '.gauge', start: 'top 90%', once: true } });
    }
  }, { scope: root, dependencies: [data] });

  /* Tab change: panel answers the click with a short settle. */
  useEffect(() => {
    if (reduced() || !root.current) return;
    gsap.fromTo('.panel', { y: 10 }, { y: 0, duration: 0.32, ease: 'power2.out' });
  }, [tab]);

  const slice = useMemo(() => data ? sliceKpis(data, { city, band, week, group }) : null,
    [data, city, band, week, group]);

  if (err) return <main className="wrap"><div className="hero-title"><Owl size={96} /><h1>Does the night pay?</h1></div><p role="alert">Could not load dashboard aggregates ({err}).</p></main>;
  if (!data || !slice) return <main className="wrap" aria-busy="true"><div className="skeleton" /><p>Loading aggregates…</p></main>;

  const h = data.headline, ops = data.operations, dims = data.dimensions;
  const fee = data.meta.night_fee_inr;
  const bandAgg = bandAggregates(data, { city, week, group });
  const nd = nightDay(data);
  const cityMargin = [...data.unit_economics.city_margin].sort((a, b) => a.margin_fully_loaded_per_order - b.margin_fully_loaded_per_order);
  const worst = cityMargin[0];
  const wf = data.unit_economics.waterfall_night;
  const expWeeks = dims.weeks.map(w => data.experiment_weekly.find(r => r.week === w && r.group === 'free_delivery'));
  const hist = storeNightHistogram(data).map(b => ({ ...b, display: num(b.value) }));
  const dec = data.decision, inc = data.experiment_inference?.incremental;
  const fullyNote = slice.fully != null
    ? `after store cost over ${num(slice.fullyNote.storeNights)} store-nights (${slice.fullyNote.perStoreNight.toFixed(1)} orders/store-night)`
    : slice.fullyNote === 'night-band-only' ? 'defined only for the Night band (whole store-nights)'
    : 'store cost is shared across groups — not allocated by group';
  const sliceLabel = [city === ALL ? 'All cities' : city, band === ALL ? 'All hour bands' : band,
    week === ALL ? `Weeks ${dims.weeks[0]}–${dims.weeks[dims.weeks.length - 1]}` : `Week ${week}`,
    group === ALL ? 'All groups' : group === 'free_delivery' ? 'Free delivery' : `Control (pays ₹${fee})`].join(' · ');
  const tabs = ['Verdict', 'Unit economics', 'Operations', 'Experiment', 'Data quality', 'Bonus'];

  return (<div ref={root}>
    <header className="hero"><div className="wrap">
      <div className="hero-title"><Owl size={96} /><h1>Does the night pay?</h1></div>
      <p className="subtitle">Midnight–4 AM orders earn before store cost and lose after it. The fixed cost of keeping a store open all night is spread over too few orders — density, not the order itself, is the problem.</p>
      <div className="hero-cards">
        <Kpi label="Night margin, fully loaded" value={inr(h.margin_fully_loaded_per_night_order)}
          note={`per night order · refund-adjusted ${inr(h.margin_refund_adj_fully_loaded_per_night_order)}`} tone="neg" />
        <Kpi label="Night margin before store cost" value={inr(h.margin_before_store_per_night_order)}
          note={`per night order · day ${inr(nd.day.margin)}`} tone="pos" />
        <Kpi label="Orders / store-night" value={h.mean_orders_per_store_night.toFixed(2)}
          note={`break-even ≈ ${h.break_even_orders_per_store_night.toFixed(2)}`} />
        <Kpi label="Free-delivery lift, pooled" value={`+${h.experiment_lift_pct.toFixed(2)}%`}
          note="decays to ~0 by the last week — see Experiment" />
      </div>
      <div className="decision-strip">
        <div><strong>Decision 1 — footprint.</strong> Pilot consolidation {dec.footprint.current_stores} → {dec.footprint.pilot_stores} night stores, gated on retention (break-even {dec.footprint.break_even_retention_pct.toFixed(1)}%). Do not exit a city.</div>
        <div><strong>Decision 2 — fee waiver.</strong> Withdraw the blanket waiver, restore the ₹{fee} night fee. Necessary in every scenario, sufficient in none.</div>
      </div>
      <p className="hero-scope">Since launch, unfiltered — hero figures do not follow the filters below. This is a pilot, not a closure, because store-cost avoidability and day spillover are still unmeasured.</p>
      <p className="hero-facts">{num(h.night_orders)} night orders · {h.night_share_pct.toFixed(2)}% of {num(h.orders_since_launch)} orders since launch · worst city {worst.city} {inr(worst.margin_fully_loaded_per_order)}/night order</p>
      <p className="hero-links"><a href="/report.pdf">Full report (PDF)</a><a href="/cfo_memo.pdf">CFO memo (PDF)</a><a href="/dashboard_data.json">Aggregates (JSON)</a></p>
    </div></header>

    <main className="wrap">
      <section className="filters" aria-label="Filters">
        {[['City', city, setCity, [ALL, ...dims.cities]], ['Hour band (IST)', band, setBand, [ALL, ...dims.hour_bands]],
          ['Week since launch', week, setWeek, [ALL, ...dims.weeks.map(String)]], ['Experiment group', group, setGroup, [ALL, ...dims.groups]]
        ].map(([label, val, set, opts]) => (
          <label key={label}>{label}<select value={val} onChange={e => set(e.target.value)}>
            {opts.map(o => <option key={o} value={o}>{o === ALL ? (label === 'Week since launch' ? `All weeks (${dims.weeks[0]}–${dims.weeks[dims.weeks.length - 1]})` : label === 'Experiment group' ? 'All users' : 'All') : label === 'Week since launch' ? `Week ${o}` : o === 'free_delivery' ? 'Free delivery' : o === 'control' ? `Control (pays ₹${fee})` : o}</option>)}
          </select></label>))}
        <div className="presets">
          <button type="button" onClick={() => { setCity(ALL); setBand(dims.hour_bands[0]); setWeek(ALL); setGroup(ALL); }}>Night verdict</button>
          <button type="button" onClick={() => { setCity(worst.city); setBand(dims.hour_bands[0]); setWeek(ALL); setGroup(ALL); }}>Worst city at night</button>
          <button type="button" onClick={() => { setCity(ALL); setBand(ALL); setWeek(ALL); setGroup(ALL); }}>Reset all</button>
        </div>
        <p className="filter-note">Every figure below recomputes from the exported aggregates when a filter changes. Group filter does not apply to the Experiment tab (assigned-user denominators). An empty slice is a finding, not a bug.</p>
      </section>

      <p className="slice"><strong>This slice:</strong> {sliceLabel} · cleaned delivered orders since launch</p>
      {slice.orders === 0 && <div className="empty" role="status">No delivered orders in this slice. KPIs are shown as unavailable rather than zero. Change a filter to continue.</div>}
      <section className="kpi-grid" aria-label="Key metrics">
        <Kpi label="Orders" value={slice.orders ? num(slice.orders) : '—'} note="delivered, in slice" />
        <Kpi label="GMV" value={slice.orders ? '₹' + num(Math.round(slice.gmv)) : '—'} note={slice.orders ? `net GMV ₹${num(Math.round(slice.net))} (GMV − refunds)` : ''} />
        <Kpi label="AOV" value={slice.aov ? inr(slice.aov, 0) : '—'} note="gross GMV / order" />
        <Kpi label="Margin / order — before store" value={inr(slice.before)} note={slice.refundAdj != null ? `refund-adjusted ${inr(slice.refundAdj)}` : ''} tone={slice.before >= 0 ? 'pos' : 'neg'} />
        <Kpi label="Margin / order — fully loaded" value={slice.fully != null ? inr(slice.fully) : 'Not defined here'} note={fullyNote} tone={slice.fully != null ? (slice.fully >= 0 ? 'pos' : 'neg') : 'undef'} />
        <Kpi label="Repeat rate" value={pct(slice.repeat)} note={slice.repeatDenominator ? `${num(slice.repeatCustomers)} of ${num(slice.repeatDenominator)} customers, 2+ orders in slice${slice.isQ8 ? ' — this is Q8 exactly' : ''}` : 'within-slice repeat (see Data quality)'} />
        <Kpi label="On-time" value={pct(slice.onTime)} note="delivered ≤ promised minutes" />
      </section>

      <nav className="tabs" aria-label="Sections">{tabs.map(t => <button key={t} aria-pressed={tab === t} className={tab === t ? 'active' : ''} onClick={() => setTab(t)}>{t}</button>)}</nav>

      {tab === 'Verdict' && <section className="panel">
        <div className="verdict"><strong>Verdict:</strong> nights are contribution-positive before store cost and negative after it. Shrink the footprint under a retention-gated pilot, withdraw the blanket waiver, and do not exit a city on this evidence.</div>
        <h2>Where the margin lives, by hour band</h2>
        <HeatStrip bands={bandAgg} />
        <p className="note">Contribution before store cost, ₹/order, in the current filter slice. Night is outlined in amber; the Early band has no delivered orders since launch.</p>
        <h2>Night against day, since launch</h2>
        <table><thead><tr><th>Measure</th><th>Night</th><th>Day</th></tr></thead><tbody>
          <tr><td>AOV</td><td>{inr(nd.night.aov)}</td><td>{inr(nd.day.aov)}</td></tr>
          <tr><td>Margin/order before store</td><td>{inr(nd.night.margin)}</td><td>{inr(nd.day.margin)}</td></tr>
          <tr><td>On-time (≤ promised)</td><td>{pct(ops.on_time_le_night_pct)} at {ops.promised_night} min</td><td>{pct(ops.on_time_le_day_pct)} at {ops.promised_day} min</td></tr>
          <tr><td>Refund rate (original-order attribution)</td><td>{pct(ops.refund_rate_night_pct)}</td><td>{pct(ops.refund_rate_day_pct)}</td></tr>
          <tr><td>Repeat rate (2+ night orders, Q8)</td><td>{pct(h.repeat_rate_pct)} of {num(h.night_customers)} night customers</td><td>—</td></tr>
        </tbody></table>
        <h2>City drill-down — night margin, fully loaded (₹/night order)</h2>
        <Bars caption={`Fully-loaded night margin by city, worst first. ${worst.city} is worst because the same night stores serve a smaller customer base, not because its orders are worse.`} unit="₹/night order"
          data={cityMargin.map(c => ({ label: c.city, value: c.margin_fully_loaded_per_order, display: inr(c.margin_fully_loaded_per_order) }))} />
        <table><thead><tr><th>City</th><th>Night orders</th><th>Orders/store-night</th><th>Before store</th><th>Store cost/order</th><th>Fully loaded</th></tr></thead>
          <tbody>{cityMargin.map(c => <tr key={c.city}><td>{c.city}</td><td>{num(c.orders)}</td><td>{c.orders_per_store_night?.toFixed(2)}</td><td>{inr(c.margin_before_store_per_order)}</td><td>{inr(c.store_cost_per_order)}</td><td className="neg-text">{inr(c.margin_fully_loaded_per_order)}</td></tr>)}</tbody></table>
        <p className="note">Before-store margin is flat across cities while density is not: this is a footprint-to-base mismatch. Demand per assigned customer is broadly flat, so exiting the worst city would punish geography for a store-count decision.</p>
      </section>}

      {tab === 'Unit economics' && <section className="panel">
        <h2>The night ledger, per order</h2>
        <Waterfall steps={wf} />
        <table><thead><tr><th>Component</th><th>₹/order</th></tr></thead><tbody>
          {wf.map(([label, v, kind]) => <tr key={label} className={kind === 'total' ? 'total' : ''}><td>{label}</td><td className={v < 0 ? 'neg-text' : ''}>{inr(v)}</td></tr>)}
        </tbody></table>
        <p>Refund-adjusted fully-loaded margin: {inr(h.margin_refund_adj_fully_loaded_per_night_order)}/order. Store cost is {inr(h.store_cost_per_night_order)}/order at current density.</p>
        <h2>Density against break-even</h2>
        <Gauge current={h.mean_orders_per_store_night} breakEven={h.break_even_orders_per_store_night} label="Orders per store-night" />
        <Bars caption={`Histogram of orders per store-night across ${num(data.store_nights.length)} store-nights. Only ${num(data.store_nights.filter(r => r.margin_fully_loaded > 0).length)} were margin-positive.`} unit="store-nights" data={hist} />
        <div className="decision"><h2>Two decisions, not one</h2>
          <p><strong>Footprint:</strong> pilot {dec.footprint.current_stores} → {dec.footprint.pilot_stores} night stores. At full retention that is {inr(dec.footprint.margin_per_order_at_full_retention)}/order; it breaks even at {dec.footprint.break_even_retention_pct.toFixed(1)}% retention, which is why the pilot is gated on measuring it. No geography or capacity data exists, so consolidation is a test, not a claim.</p>
          <p><strong>Fee:</strong> restore the ₹{fee} night fee. Scenarios below are read from the analyst export, regime-labelled.</p>
          <table><thead><tr><th>Scenario</th><th>Margin/order</th><th>Orders/store-night</th><th>Frame</th></tr></thead><tbody>
            {data.unit_economics.scenarios.map(s => <tr key={s.key}><td>{s.scenario}</td><td className={s.margin_per_order < 0 ? 'neg-text' : ''}>{inr(s.margin_per_order)}</td><td>{s.orders_per_store_night.toFixed(2)}</td><td>{s.frame}</td></tr>)}
            <tr><td>Break-even, all-pay regime</td><td>—</td><td>{data.unit_economics.break_evens.all_pay_fee.toFixed(2)}</td><td>Threshold</td></tr>
          </tbody></table>
          <p><a href="/cfo_memo.pdf">Read the CFO memo (PDF)</a> · <a href="/report.pdf">Full report (PDF)</a></p></div>
        <h2>What could flip this decision</h2>
        <ul className="risks">
          <li><strong>Avoidability:</strong> closing only pays if at least {data.risks.avoidability_break_even_pct.toFixed(1)}% of the store-night cost is truly avoidable — unmeasured today.</li>
          <li><strong>Day spillover:</strong> ever-night users carry a {inr(data.risks.day_margin_pool_8wk_inr, 0)} day-margin pool over eight weeks; closing destroys value if it wipes out over {data.risks.spillover_flip_pct_full_avoidable.toFixed(1)}% of it at full avoidability ({data.risks.spillover_flip_pct_80_avoidable.toFixed(1)}% at 80%).</li>
          <li><strong>Retention gate:</strong> expand again only if the pilot retains at least {dec.footprint.break_even_retention_pct.toFixed(1)}% of orders inside the promised minutes; reconsider a fee incentive only as a targeted randomised test with positive steady-state incremental margin.</li>
        </ul>
        <p className="note">{data.risks.note}.</p>
      </section>}

      {tab === 'Operations' && <section className="panel">
        <h2>On-time % by hour band (≤ promised minutes)</h2>
        <Bars caption={`Night promise is ${ops.promised_night} minutes, day promise is ${ops.promised_day} minutes — the night looks better partly because its promise is looser.`} unit="% on-time"
          color={(d, i) => d.label === dims.hour_bands[0] ? '#E8A33D' : '#0E7C7B'}
          data={bandAgg.map(b => ({ label: b.label, short: b.short, value: b.onTime, display: b.onTime == null ? 'no orders' : pct(b.onTime, 1) }))} />
        <table><thead><tr><th>Measure</th><th>Night</th><th>Day</th></tr></thead><tbody>
          <tr><td>On-time ≤ promised</td><td>{pct(ops.on_time_le_night_pct)}</td><td>{pct(ops.on_time_le_day_pct)}</td></tr>
          <tr><td>On-time &lt; promised (sensitivity)</td><td>{pct(ops.on_time_lt_night_pct)}</td><td>—</td></tr>
          <tr><td>Mean delivered minutes</td><td>{ops.mean_minutes_night.toFixed(2)}</td><td>{ops.mean_minutes_day.toFixed(2)}</td></tr>
          <tr><td>Promised minutes (mode)</td><td>{ops.promised_night}</td><td>{ops.promised_day}</td></tr>
          <tr><td>Refund rate</td><td>{pct(ops.refund_rate_night_pct)}</td><td>{pct(ops.refund_rate_day_pct)}</td></tr>
        </tbody></table>
        <p className="note">Night deliveries take longer on average ({ops.mean_minutes_night.toFixed(2)} vs {ops.mean_minutes_day.toFixed(2)} minutes) yet score higher on-time because the night promise is looser. Operations is not the reason nights lose money; fixed cost is.</p>
      </section>}

      {tab === 'Experiment' && <section className="panel">
        <h2>Free delivery bought novelty, not habit</h2>
        <p className="note">The waiver was randomised; night availability was not. This tab estimates the waiver effect only — it cannot confirm or refute a habit effect of nights existing. Group filter does not apply; denominators are all assigned users.</p>
        <table><thead><tr><th>Group</th><th>Assigned users</th><th>Night orders</th><th>Orders / assigned user</th></tr></thead><tbody>
          {dims.groups.map(g => <tr key={g}><td>{g === 'free_delivery' ? 'Free delivery' : `Control (pays ₹${fee})`}</td>
            <td>{num(data.experiment_summary.assigned[g])}</td><td>{num(data.experiment_summary.night_orders[g])}</td>
            <td>{data.experiment_summary.orders_per_assigned_user[g].toFixed(6)}</td></tr>)}
        </tbody></table>
        <p><strong>Pooled lift: +{data.experiment_summary.lift_pct.toFixed(2)}%</strong> — shown only with its decay attached, because the pooled figure overstates the steady state.</p>
        <DecayLine weekly={expWeeks} inference={data.experiment_inference} />
        {inc && <div className="kpi-grid">
          <Kpi label="Fee forgone / incremental order" value={inr(inc.fee_forgone_per_incremental_order_inr, 0)} note="what each extra night order cost in waived fees" tone="neg" />
          <Kpi label="Incremental margin / incremental order" value={inr(inc.incremental_margin_pre_store_per_incremental_order_inr, 0)} note="before store cost; the waiver pays to lose more" tone="neg" />
        </div>}
        <p><strong>Day halo:</strong> no measured day halo pays for the night loss — upper bound {inr(data.bonus.halo.money_bound.max_plausible_halo_value_8wk_free_group_inr, 0)} against an eight-week night loss of {inr(Math.abs(dec.footprint.total_margin_8wk_current_inr), 0)}. Night availability was never randomised, so the habit claim is unidentified: neither confirmed nor refuted.</p>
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
        <p className="note">{data.meta.population}.</p>
      </section>}

      {tab === 'Bonus' && <section className="panel">
        <h2>Halo and forecast — labelled, bounded, scenario-only</h2>
        <p><strong>Day halo:</strong> {data.bonus.halo.estimand}. Upper 95% money bound for the 8-week free group: {inr(data.bonus.halo.money_bound.max_plausible_halo_value_8wk_free_group_inr, 0)} — compare with the 8-week night loss of {inr(Math.abs(dec.footprint.total_margin_8wk_current_inr), 0)}; no measured day halo pays for it. Night availability itself was never randomised, so a habit effect of nights existing is unidentified, neither confirmed nor refuted.</p>
        <p><strong>Forecast:</strong> {data.bonus.forecast.form.replaceAll('_', ' ')}; best backtest method {data.bonus.forecast.backtest_best_method_by_mae}; interval coverage 80%: {data.bonus.forecast.interval_backtest_coverage.coverage_80pct.toFixed(2)}%, 95%: {data.bonus.forecast.interval_backtest_coverage.coverage_95pct.toFixed(2)}% (reported, not assumed).</p>
        <table><thead><tr><th>4-week scenario</th><th>Orders/night</th><th>Orders/store-night</th></tr></thead><tbody>
          {Object.entries(data.bonus.forecast.scenarios_4wk).map(([k, v]) => <tr key={k}><td>{k.replaceAll('_', ' ')}</td><td>{v.forecast_orders_per_night.toFixed(2)}</td><td>{v.forecast_orders_per_store_night.toFixed(2)}</td></tr>)}
        </tbody></table>
        <p className="note">Every scenario stays below break-even density ({h.break_even_orders_per_store_night.toFixed(2)} orders/store-night at the current mix).</p>
      </section>}

      <footer>
        <p>{data.meta.label} · Source: {data.meta.source} · {data.meta.population}.</p>
        <p><strong>React twin, not the scored dashboard.</strong> This Cloudflare Pages site is the supplementary React front door. The scored M5 dashboard is the Streamlit app (<code>app/streamlit_app.py</code>), which runs on Streamlit hosting — Streamlit (Python) does not run on Cloudflare Pages/Workers, and this URL is not Streamlit. Both twins read the same <code>dashboard_data.json</code> aggregates and recompute every figure at runtime; any numeric difference is a defect.</p>
        <p><a href="/report.pdf">Full report (PDF)</a> · <a href="/cfo_memo.pdf">CFO memo (PDF)</a> · <a href="/dashboard_data.json">Aggregates (JSON)</a></p>
      </footer>
    </main>
  </div>);
}
