// Pure aggregation over dashboard_data.json. Every number the UI shows is
// computed here (or read from headline/unit_economics) at runtime from the
// exported aggregates — nothing is hardcoded in components. Unit-tested in
// scripts/test_aggregate.mjs with mutated data.
export const ALL = 'All';
export const sum = (rows, k) => rows.reduce((a, r) => a + (r[k] || 0), 0);

export function sliceKpis(data, { city, band, week, group }) {
  const rows = data.cube.filter(r =>
    (city === ALL || r.city === city) &&
    (band === ALL || r.hour_band === band) &&
    (week === ALL || String(r.week) === String(week)) &&
    (group === ALL || r.group === group));
  const orders = sum(rows, 'orders'), gmv = sum(rows, 'gmv'), net = sum(rows, 'net_gmv');
  const nightBand = data.dimensions.hour_bands[0];
  let fully = null, fullyNote;
  if (band === nightBand && group === ALL) {
    const sn = data.store_nights.filter(r =>
      (city === ALL || r.city === city) && (week === ALL || String(r.week) === String(week)));
    if (sum(sn, 'orders')) {
      fully = sum(sn, 'margin_fully_loaded') / sum(sn, 'orders');
      fullyNote = { storeNights: sn.length, perStoreNight: sum(sn, 'orders') / sn.length };
    }
  } else {
    fullyNote = band !== nightBand ? 'night-band-only' : 'shared-across-groups';
  }
  const rep = data.repeat_cube.find(r => r.city === city && r.hour_band === band &&
    String(r.week) === String(week) && r.group === group);
  return {
    rows, orders, gmv, net,
    aov: orders ? gmv / orders : null,
    before: orders ? sum(rows, 'margin_before_store') / orders : null,
    refundAdj: orders ? sum(rows, 'margin_refund_adj_before_store') / orders : null,
    onTime: orders ? 100 * sum(rows, 'on_time_orders') / orders : null,
    fully, fullyNote,
    repeat: rep && rep.customers ? 100 * rep.repeat_customers / rep.customers : null,
    repeatCustomers: rep ? rep.repeat_customers : null,
    repeatDenominator: rep ? rep.customers : null,
    isQ8: city === ALL && band === nightBand && week === ALL && group === ALL,
  };
}

export function bandAggregates(data, { city, week, group }) {
  return data.dimensions.hour_bands.map(b => {
    const rows = data.cube.filter(r => r.hour_band === b &&
      (city === ALL || r.city === city) &&
      (week === ALL || String(r.week) === String(week)) &&
      (group === ALL || r.group === group));
    const o = sum(rows, 'orders');
    return {
      label: b, short: b.split(' ')[0], orders: o,
      margin: o ? sum(rows, 'margin_before_store') / o : null,
      onTime: o ? 100 * sum(rows, 'on_time_orders') / o : null,
      aov: o ? sum(rows, 'gmv') / o : null,
    };
  });
}

export function nightDay(data) {
  const nightBand = data.dimensions.hour_bands[0];
  const night = data.cube.filter(r => r.hour_band === nightBand);
  const day = data.cube.filter(r => r.hour_band !== nightBand);
  const agg = rows => ({
    orders: sum(rows, 'orders'),
    aov: sum(rows, 'gmv') / sum(rows, 'orders'),
    margin: sum(rows, 'margin_before_store') / sum(rows, 'orders'),
  });
  return { night: agg(night), day: agg(day) };
}

export function storeNightHistogram(data, bins = 10) {
  const max = Math.max(...data.store_nights.map(r => r.orders));
  const width = Math.ceil((max + 1) / bins);
  const out = Array.from({ length: bins }, (_, i) => ({
    label: `${i * width}–${i * width + width - 1}`, short: `${i * width}`, value: 0,
  }));
  data.store_nights.forEach(r => { out[Math.min(bins - 1, Math.floor(r.orders / width))].value++; });
  return out;
}
