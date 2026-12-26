// Proof the frontend is not static/hardcoded: mutate the aggregates and
// assert the rendered KPIs (computed by src/aggregate.js, the same code
// App.jsx uses) change accordingly. Run: node scripts/test_aggregate.mjs
import { readFileSync } from 'node:fs';
import { sliceKpis, bandAggregates, nightDay } from '../src/aggregate.js';

const data = JSON.parse(readFileSync(new URL('../public/dashboard_data.json', import.meta.url)));
const all = { city: 'All', band: 'All', week: 'All', group: 'All' };
const base = sliceKpis(data, all);
let fail = 0;
const check = (name, cond) => { console.log(`${cond ? 'PASS' : 'FAIL'} ${name}`); if (!cond) fail++; };

// 1. Double every order count + GMV in the cube -> orders/GMV double, AOV same.
const mutated = structuredClone(data);
mutated.cube.forEach(r => { r.orders *= 2; r.gmv *= 2; r.net_gmv *= 2; });
const m1 = sliceKpis(mutated, all);
check('mutated orders double', m1.orders === base.orders * 2);
check('mutated GMV doubles', Math.abs(m1.gmv - base.gmv * 2) < 0.01);
check('AOV unchanged under proportional mutation', Math.abs(m1.aov - base.aov) < 1e-9);

// 2. Filter recomputes: one city is a strict subset; night band fully-loaded defined.
const city = data.dimensions.cities[0];
const oneCity = sliceKpis(data, { ...all, city });
check(`filter city=${city} narrows orders`, oneCity.orders > 0 && oneCity.orders < base.orders);
const night = sliceKpis(data, { ...all, band: data.dimensions.hour_bands[0] });
check('night slice fully-loaded defined', night.fully != null && night.fully < 0);
check('night slice is Q8 repeat', night.isQ8 && Math.abs(night.repeat - data.headline.repeat_rate_pct) < 0.01);
const day = sliceKpis(data, { ...all, band: data.dimensions.hour_bands[2] });
check('day slice fully-loaded undefined with reason', day.fully == null && day.fullyNote === 'night-band-only');

// 3. Band aggregates + night/day derive from cube, not literals.
const bands = bandAggregates(data, all);
check('band count = dimensions', bands.length === data.dimensions.hour_bands.length);
check('band orders sum to slice orders', bands.reduce((a, b) => a + b.orders, 0) === base.orders);
const nd = nightDay(data);
check('night orders = headline', nd.night.orders === data.headline.night_orders);

// 4. Strict JSON: no NaN/Infinity literals in either copy.
for (const rel of ['../public/dashboard_data.json', '../../outputs/dashboard_data.json']) {
  const text = readFileSync(new URL(rel, import.meta.url), 'utf8');
  check(`strict JSON ${rel}`, !/\bNaN\b|\bInfinity\b/.test(text));
}
console.log(fail ? `\n${fail} FAILURES` : '\nAll data-driven checks passed.');
process.exit(fail ? 1 : 0);
