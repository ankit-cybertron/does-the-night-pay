"""M2 unit economics (Analyst-owned).

Margin build-up: net revenue = 0.22*(GMV-discount) + delivery_fee collected;
minus rider cost by placed hour IST, packaging Rs7, and (night only) night
store cost Rs2,300/store/night over the 16x56 store-night grid, allocated
per city for city cuts. Dual track everywhere: cost-sheet-literal headline,
refund-adjusted decision margin (literal - 0.22*linked refund amount).

Scenario discipline (feedback-corrected): the Rs25 all-pay scenario must not
double-count the waiver lift. Three labelled branches: volume unchanged
(-Rs8.10), pooled lift removed (-Rs13.34), then x1.2 growth on the no-waiver
base (-Rs0.76 approx). All recomputed here from data, never hard-coded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

try:
    from .answers import (BANDS, GROSS_MARGIN, N_NIGHTS, NIGHT_STORE_COST,
                          PACKAGING, TABLES, load_data, merge_metrics)
except ImportError:  # direct-file execution
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from zippto.answers import (BANDS, GROSS_MARGIN, N_NIGHTS,
                                NIGHT_STORE_COST, PACKAGING, TABLES,
                                load_data, merge_metrics)

BAND_ORDER = [b[0] for b in BANDS]


def _agg(d: pd.DataFrame) -> dict:
    n = len(d)
    if n == 0:
        return {"orders": 0}
    return {
        "orders": n, "gmv_total_inr": d["gmv"].sum(),
        "aov_inr": d["gmv"].mean(), "discount_per_order_inr": d["discount"].mean(),
        "delivery_fee_per_order_inr": d["delivery_fee"].mean(),
        "net_revenue_per_order_inr": d["net_revenue"].mean(),
        "rider_cost_per_order_inr": d["rider_cost"].mean(),
        "packaging_per_order_inr": PACKAGING,
        "margin_before_store_per_order_inr": d["margin_before_store"].mean(),
        "margin_before_store_total_inr": d["margin_before_store"].sum(),
        "refund_amount_per_order_inr": d["refund_amount"].mean(),
        "margin_refund_adj_before_store_per_order_inr":
            d["margin_refund_adjusted_before_store"].mean(),
        "on_time_pct_le": 100 * (d["delivered_minutes"]
                                 <= d["promised_minutes"]).mean(),
    }


def run() -> dict:
    data = load_data()
    o, stores, assign = data["orders"], data.get("stores"), data["assignment"]
    customers = data.get("customers")
    sl = o[o["since_launch"]].copy()
    night, day = sl[sl["is_night"]], sl[~sl["is_night"]]
    TABLES.mkdir(parents=True, exist_ok=True)
    m: dict = {}
    n_enabled = int(stores["night_enabled"].sum()) if stores is not None else 16
    store_total = n_enabled * N_NIGHTS * NIGHT_STORE_COST
    cities = sorted(sl["city"].unique())
    city_stores = {c: int(((stores["city"] == c)
                           & stores["night_enabled"]).sum())
                   if stores is not None else 4 for c in cities}
    city_store_cost = {c: city_stores[c] * N_NIGHTS * NIGHT_STORE_COST
                       for c in cities}

    # ---- margin by hour band x city (+ ALL) -------------------------------
    rows = []
    for band in BAND_ORDER:
        for city in cities + ["ALL"]:
            d = sl[sl["hour_band"] == band]
            if city != "ALL":
                d = d[d["city"] == city]
            r = {"hour_band": band, "city": city, **_agg(d)}
            if band == "Night" and r["orders"]:
                cost = store_total if city == "ALL" else city_store_cost[city]
                r["store_cost_total_inr"] = cost
                r["store_cost_per_order_inr"] = cost / r["orders"]
                r["margin_fully_loaded_per_order_inr"] = (
                    r["margin_before_store_per_order_inr"]
                    - r["store_cost_per_order_inr"])
                r["margin_refund_adj_fully_loaded_per_order_inr"] = (
                    r["margin_refund_adj_before_store_per_order_inr"]
                    - r["store_cost_per_order_inr"])
                r["margin_basis"] = "fully_loaded_whole_store_night_union"
            else:
                r["store_cost_total_inr"] = np.nan
                r["store_cost_per_order_inr"] = np.nan
                r["margin_fully_loaded_per_order_inr"] = np.nan
                r["margin_refund_adj_fully_loaded_per_order_inr"] = np.nan
                r["margin_basis"] = ("before_store_only_empty_band"
                                     if r["orders"] == 0
                                     else "before_store_only")
            rows.append(r)
    band_city = pd.DataFrame(rows)
    band_city.to_csv(TABLES / "margin_by_hour_band_city.csv", index=False)
    m["night_margin_per_order_inr"] = float(
        night["margin_before_store"].mean() - store_total / len(night))
    m["night_margin_before_store_per_order_inr"] = float(
        night["margin_before_store"].mean())
    m["night_margin_refund_adj_per_order_inr"] = float(
        night["margin_refund_adjusted_before_store"].mean()
        - store_total / len(night))
    m["day_margin_per_order_inr"] = float(day["margin_before_store"].mean())
    m["day_margin_refund_adj_per_order_inr"] = float(
        day["margin_refund_adjusted_before_store"].mean())
    m["night_orders"] = int(len(night))
    m["orders_per_store_night"] = float(len(night) / (n_enabled * N_NIGHTS))
    m["night_total_margin_inr"] = float(
        night["margin_before_store"].sum() - store_total)
    m["night_total_margin_refund_adj_inr"] = float(
        night["margin_refund_adjusted_before_store"].sum() - store_total)
    m["store_cost_total_inr"] = float(store_total)
    m["store_cost_per_night_order_inr"] = float(store_total / len(night))

    # within-night hour detail (before-store)
    hr = (night.groupby("hour").apply(lambda d: pd.Series(_agg(d)),
                                      include_groups=False).reset_index())
    hr.to_csv(TABLES / "margin_by_night_hour.csv", index=False)

    # ---- waterfall (per order + totals), night/day, gap bridge ------------
    def waterfall(label, d, store_per_order):
        goods = GROSS_MARGIN * (d["gmv"] - d["discount"]).mean()
        return [
            (label, "GMV", d["gmv"].mean(), d["gmv"].sum()),
            (label, "less discount (in goods base)", -d["discount"].mean(),
             -d["discount"].sum()),
            (label, "goods margin 22% of (GMV-discount)", goods,
             goods * len(d)),
            (label, "plus delivery fee collected", d["delivery_fee"].mean(),
             d["delivery_fee"].sum()),
            (label, "net revenue", d["net_revenue"].mean(),
             d["net_revenue"].sum()),
            (label, "less rider cost", -d["rider_cost"].mean(),
             -d["rider_cost"].sum()),
            (label, "less packaging", -PACKAGING, -PACKAGING * len(d)),
            (label, "margin before store cost",
             d["margin_before_store"].mean(), d["margin_before_store"].sum()),
            (label, "less night store cost", -store_per_order,
             -store_per_order * len(d)),
            (label, "contribution margin (literal)",
             d["margin_before_store"].mean() - store_per_order,
             d["margin_before_store"].sum() - store_per_order * len(d)),
            (label, "less refund clawback 22% of refunds",
             -GROSS_MARGIN * d["refund_amount"].mean(),
             -GROSS_MARGIN * d["refund_amount"].sum()),
            (label, "contribution margin (refund-adjusted)",
             d["margin_refund_adjusted_before_store"].mean() - store_per_order,
             d["margin_refund_adjusted_before_store"].sum()
             - store_per_order * len(d)),
        ]
    wf = pd.DataFrame(
        waterfall("night", night, store_total / len(night))
        + waterfall("day", day, 0.0),
        columns=["segment", "component", "per_order_inr", "total_inr"])
    wf.to_csv(TABLES / "margin_waterfall.csv", index=False)
    m["waterfall_night"] = {r.component: float(r.per_order_inr)
                            for r in wf[wf.segment == "night"].itertuples()}
    m["waterfall_day"] = {r.component: float(r.per_order_inr)
                          for r in wf[wf.segment == "day"].itertuples()}
    m["night_day_margin_gap_per_order_inr"] = float(
        m["night_margin_per_order_inr"] - m["day_margin_per_order_inr"])

    # ---- Rs25 scenario inputs (recomputed, no double-count) ---------------
    free_night = night[night["experiment_group"] == "free_delivery"]
    ctrl_night = night[night["experiment_group"] == "control"]
    n_free_assigned = int((assign["experiment_group"] == "free_delivery").sum())
    n_ctrl_assigned = int((assign["experiment_group"] == "control").sum())
    ctrl_rate = len(ctrl_night) / n_ctrl_assigned
    # All-pay-Rs25: previously waived (free-group night) orders pay Rs25.
    # Verify fee structure in data rather than assume it.
    m["fee_structure_check"] = {
        "night_control_fee_values": sorted(ctrl_night["delivery_fee"].unique().tolist()),
        "night_free_fee_values": sorted(free_night["delivery_fee"].unique().tolist()),
        "day_fee_values": sorted(day["delivery_fee"].unique().tolist()),
    }
    fee_uplift_total = float((25.0 - free_night["delivery_fee"]).sum())
    m_pre = night["margin_before_store"].mean()
    m_pre_25 = (night["margin_before_store"].sum() + fee_uplift_total) / len(night)
    m_pre_25_refund_adj = m_pre_25 - GROSS_MARGIN * night["refund_amount"].mean()
    n_no_waiver = ctrl_rate * (n_free_assigned + n_ctrl_assigned)
    opn = len(night) / (n_enabled * N_NIGHTS)
    opn_no_waiver = n_no_waiver / (n_enabled * N_NIGHTS)

    def scenario(name, regime, orders, m_pre_po, note):
        opn_s = orders / (n_enabled * N_NIGHTS)
        store_po = store_total / orders
        return {"scenario": name, "base_regime": regime, "orders_8wk": orders,
                "orders_per_store_night": opn_s,
                "margin_before_store_per_order_inr": m_pre_po,
                "store_cost_per_order_inr": store_po,
                "margin_per_order_inr": m_pre_po - store_po,
                "total_margin_8wk_inr": m_pre_po * orders - store_total,
                "note": note}
    scen = [
        scenario("S0_current", "waiver_on_current_fee_mix", len(night), m_pre,
                 "Observed 8 weeks"),
        scenario("S1_all_pay_25_volume_unchanged",
                 "all_pay_25_at_waiver_inflated_volume", len(night), m_pre_25,
                 "Retrospective: fee on waived orders, volume held at observed"),
        scenario("S2_all_pay_25_lift_removed",
                 "all_pay_25_no_waiver_both_groups_at_control_rate",
                 n_no_waiver, m_pre_25,
                 "Pooled lift removed correctly (free half only was lifted)"),
        scenario("S3_S2_then_volume_x1.2",
                 "all_pay_25_no_waiver_then_20pct_growth",
                 n_no_waiver * 1.2, m_pre_25,
                 "Growth applied to no-waiver base, not waiver-inflated base"),
        scenario("S4_REJECTED_double_count",
                 "all_pay_25_growth_on_waiver_inflated_volume",
                 len(night) * 1.2, m_pre_25,
                 "REJECTED: double-counts waiver lift; shown only to retire it"),
    ]
    # Forward run-rate windows (all-pay-25 at that window's volume)
    launch_week = night["week_index"] - 8
    for label, weeks in [("w5_8", [5, 6, 7, 8]), ("w7_8", [7, 8]), ("w8", [8])]:
        d = night[launch_week.isin(weeks)]
        opn_w = len(d) / (n_enabled * 7 * len(weeks))
        orders_8wk_equiv = opn_w * n_enabled * N_NIGHTS
        # Window-specific economics: window margin-before-store plus Rs25 on
        # the window's waived orders (not pooled 8-week economics).
        m_pre_25_w = (d["margin_before_store"].sum()
                      + (25.0 - d.loc[d.experiment_group == "free_delivery",
                                      "delivery_fee"]).sum()) / len(d)
        scen.append(scenario(
            f"forward_{label}_all_pay_25_at_window_volume",
            f"all_pay_25_forward_run_rate_{label}", orders_8wk_equiv,
            m_pre_25_w,
            f"Window volume {opn_w:.2f} orders/store-night annualised to "
            "8wk; window-specific margin economics"))
    # Composition sensitivity for S2: control-order / free-order economics
    for label, d in [("control_order_economics", ctrl_night),
                     ("free_order_economics_plus_25", free_night)]:
        mp = d["margin_before_store"].mean() + (25.0 if "free" in label else 0.0)
        scen.append(scenario(f"S2_sensitivity_{label}",
                             "all_pay_25_no_waiver_composition_sensitivity",
                             n_no_waiver, mp,
                             "AOV/mix held at subgroup economics"))
    scen_df = pd.DataFrame(scen)
    # refund-adjusted twin for every scenario (refund rate held)
    claw = GROSS_MARGIN * night["refund_amount"].mean()
    scen_df["margin_refund_adj_per_order_inr"] = (
        scen_df["margin_per_order_inr"] - claw)
    scen_df.to_csv(TABLES / "margin_scenarios_rs25.csv", index=False)
    m["scenarios_rs25"] = {r.scenario: {
        "orders_per_store_night": float(r.orders_per_store_night),
        "margin_per_order_inr": float(r.margin_per_order_inr),
        "margin_refund_adj_per_order_inr": float(
            r.margin_refund_adj_per_order_inr),
        "total_margin_8wk_inr": float(r.total_margin_8wk_inr)}
        for r in scen_df.itertuples()}
    m["margin_before_store_all_pay_25_per_order_inr"] = float(m_pre_25)
    m["no_waiver_orders_8wk_pooled_lift_removed"] = float(n_no_waiver)
    m["no_waiver_orders_per_store_night"] = float(opn_no_waiver)

    # ---- break-evens, regime-labelled -------------------------------------
    be_rows = []
    def breakeven(regime, m_pre_po, actual_opn, note):
        be = NIGHT_STORE_COST / m_pre_po if m_pre_po > 0 else np.nan
        be_rows.append({"regime": regime,
                        "margin_before_store_per_order_inr": m_pre_po,
                        "break_even_orders_per_store_night": be,
                        "actual_orders_per_store_night": actual_opn,
                        "actual_as_multiple_of_break_even": actual_opn / be,
                        "volume_uplift_needed_pct": 100 * (be / actual_opn - 1),
                        "note": note})
    breakeven("current_fee_mix_waiver_on", m_pre, opn, "Headline regime")
    breakeven("all_pay_25", m_pre_25, opn_no_waiver,
              "vs no-waiver volume; fee and density are substitutes")
    breakeven("all_pay_25_vs_current_volume", m_pre_25, opn,
              "Same break-even, waiver-inflated comparator")
    breakeven("free_group_only", free_night["margin_before_store"].mean(),
              len(free_night) / (n_enabled * N_NIGHTS),
              "Waived orders alone vs full store cost")
    breakeven("control_group_only", ctrl_night["margin_before_store"].mean(),
              len(ctrl_night) / (n_enabled * N_NIGHTS),
              "Paying orders alone vs full store cost")
    breakeven("refund_adjusted_current",
              night["margin_refund_adjusted_before_store"].mean(), opn,
              "Decision track")
    breakeven("refund_adjusted_all_pay_25", m_pre_25_refund_adj,
              opn_no_waiver, "Decision track, no-waiver volume")
    for city in cities:
        d = night[night["city"] == city]
        breakeven(f"city_{city}_current_mix",
                  d["margin_before_store"].mean(),
                  len(d) / (city_stores[city] * N_NIGHTS),
                  "Per-city allocation")
    be_df = pd.DataFrame(be_rows)
    be_df.to_csv(TABLES / "margin_break_evens.csv", index=False)
    m["break_evens"] = {r.regime: {
        "break_even_orders_per_store_night": float(
            r.break_even_orders_per_store_night),
        "actual_orders_per_store_night": float(r.actual_orders_per_store_night),
        "volume_uplift_needed_pct": float(r.volume_uplift_needed_pct)}
        for r in be_df.itertuples()}

    # ---- sensitivities (tornado, one-at-a-time on night margin/order) -----
    base = m["night_margin_per_order_inr"]
    sens = []
    def add(name, value, note=""):
        sens.append({"sensitivity": name, "night_margin_per_order_inr": value,
                     "delta_vs_base_inr": value - base, "note": note})
    add("base_current", base)
    for f in [0.8, 0.9, 1.1, 1.2]:
        add(f"night_store_cost_x{f}", m_pre - f * store_total / len(night))
    for delta in [-10, -5, 5, 10]:
        add(f"rider_cost_{delta:+d}_inr", base - delta)
    for f in [0.9, 0.95, 1.05, 1.1]:
        add(f"gmv_x{f}_discount_held",
            base + GROSS_MARGIN * (f - 1) * night["gmv"].mean())
    for rate in [0.18, 0.20, 0.24, 0.26]:
        add(f"gross_margin_rate_{rate:.0%}",
            base + (rate - GROSS_MARGIN)
            * (night["gmv"] - night["discount"]).mean())
    for fee in [5, 10, 15]:
        add(f"delivery_fee_plus_{fee}_all_night_orders", base + fee)
    add("packaging_zero", base + PACKAGING)
    add("discounts_removed_margin_gain_only",
        base + GROSS_MARGIN * night["discount"].mean(),
        "Volume response unmodelled")
    add("store_scope_all_28_stores",
        m_pre - 28 * N_NIGHTS * NIGHT_STORE_COST / len(night),
        "Rejected scope; headline is 16 night-enabled")
    for n_nights in [55, 57]:
        add(f"grid_{n_nights}_nights",
            m_pre - n_enabled * n_nights * NIGHT_STORE_COST / len(night),
            "Calendar-end sensitivity")
    add("no_store_cost", m_pre, "Sign flip: store cost is the whole story")
    add("refund_adjusted", m["night_margin_refund_adj_per_order_inr"],
        "Decision track")
    sens_df = pd.DataFrame(sens).sort_values("delta_vs_base_inr")
    sens_df.to_csv(TABLES / "margin_sensitivities.csv", index=False)
    m["sensitivities"] = {r.sensitivity: float(r.night_margin_per_order_inr)
                          for r in sens_df.itertuples()}

    # pooled-allocation sensitivity for Q7 (rejected headline)
    pooled = {c: float(night[night.city == c]["margin_before_store"].mean()
                       - store_total / len(night)) for c in cities}
    m["city_margin_pooled_allocation_sensitivity_inr"] = pooled
    m["city_margin_per_city_allocation_inr"] = {
        c: float(night[night.city == c]["margin_before_store"].mean()
                 - city_store_cost[c] / (night.city == c).sum())
        for c in cities}

    # ---- per-capita city economics ----------------------------------------
    cust_city = (customers.set_index("customer_id")["city"]
                 if customers is not None else None)
    rows = []
    for city in cities:
        d_n, d_d = night[night.city == city], day[day.city == city]
        assigned_city = (int((cust_city == city).sum())
                         if cust_city is not None else np.nan)
        night_customers = night[night.customer_id.map(cust_city) == city][
            "customer_id"].nunique() if cust_city is not None else np.nan
        rows.append({
            "city": city, "assigned_customers_in_city": assigned_city,
            "night_stores": city_stores[city],
            "night_orders": len(d_n), "day_orders": len(d_d),
            "night_orders_per_assigned_customer": len(d_n) / assigned_city,
            "night_conversion_pct_of_assigned":
                100 * night_customers / assigned_city,
            "orders_per_store_night": len(d_n) / (city_stores[city] * N_NIGHTS),
            "aov_night_inr": d_n["gmv"].mean(),
            "margin_before_store_per_night_order_inr":
                d_n["margin_before_store"].mean(),
            "margin_per_night_order_inr":
                d_n["margin_before_store"].mean()
                - city_store_cost[city] / len(d_n),
            "margin_refund_adj_per_night_order_inr":
                d_n["margin_refund_adjusted_before_store"].mean()
                - city_store_cost[city] / len(d_n),
            "break_even_orders_per_store_night":
                NIGHT_STORE_COST / d_n["margin_before_store"].mean(),
            "day_margin_per_order_inr": d_d["margin_before_store"].mean(),
            "night_share_of_city_orders_pct":
                100 * len(d_n) / (len(d_n) + len(d_d)),
        })
    per_cap = pd.DataFrame(rows)
    per_cap.to_csv(TABLES / "margin_city_per_capita.csv", index=False)
    m["city_per_capita"] = per_cap.set_index("city").to_dict("index")

    # ---- promo lever --------------------------------------------------------
    rows = []
    for segment, dseg in [("night", night), ("day", day)]:
        for promo, d in dseg.groupby(dseg["promo_code"].fillna("(none)")):
            rows.append({"segment": segment, "promo_code": promo,
                         "orders": len(d),
                         "share_of_segment_pct": 100 * len(d) / len(dseg),
                         "aov_inr": d["gmv"].mean(),
                         "discount_per_order_inr": d["discount"].mean(),
                         "delivery_fee_per_order_inr": d["delivery_fee"].mean(),
                         "margin_before_store_per_order_inr":
                             d["margin_before_store"].mean(),
                         "refund_rate_pct": 100 * d["refund_amount"].sum()
                         / d["gmv"].sum()})
    promo_df = pd.DataFrame(rows)
    promo_df.to_csv(TABLES / "margin_promo_lever.csv", index=False)
    m["promo"] = {f"{r.segment}_{r.promo_code}": {
        "orders": int(r.orders), "share_pct": float(r.share_of_segment_pct),
        "discount_per_order_inr": float(r.discount_per_order_inr),
        "margin_before_store_per_order_inr": float(
            r.margin_before_store_per_order_inr)}
        for r in promo_df.itertuples()}
    # Removing NIGHT15 discount: margin gain 0.22*discount on those orders;
    # break-even volume loss on promo orders that wipes the gain out.
    n15 = night[night["promo_code"] == "NIGHT15"]
    if len(n15):
        gain_po = GROSS_MARGIN * n15["discount"].mean()
        m["promo_night15_removal"] = {
            "orders": int(len(n15)),
            "margin_gain_per_promo_order_inr": float(gain_po),
            "margin_gain_per_all_night_orders_inr": float(
                gain_po * len(n15) / len(night)),
            "break_even_volume_loss_pct_of_promo_orders": float(
                100 * gain_po / (n15["margin_before_store"].mean() + gain_po)),
            "note": "Before-store contribution of a lost promo order is the "
                    "opportunity cost; store cost fixed in short run",
        }

    # ---- store-night grid summary ------------------------------------------
    grid_dates = pd.date_range("2026-09-28", periods=N_NIGHTS, freq="D")
    enabled = stores[stores["night_enabled"]] if stores is not None else None
    sn = (night.assign(night_date=night["ts_ist"].dt.normalize())
          .groupby(["store_id", "city", "night_date"])
          .agg(orders=("order_id", "count"),
               margin_before_store=("margin_before_store", "sum"))
          .reset_index())
    if enabled is not None:
        full = pd.MultiIndex.from_product(
            [enabled["store_id"], grid_dates],
            names=["store_id", "night_date"]).to_frame(index=False)
        full["city"] = full["store_id"].map(enabled.set_index("store_id")["city"])
        sn = full.merge(sn, on=["store_id", "city", "night_date"], how="left")
        sn[["orders", "margin_before_store"]] = sn[
            ["orders", "margin_before_store"]].fillna(0)
    sn["store_night_margin_inr"] = sn["margin_before_store"] - NIGHT_STORE_COST
    sn_summary = (sn.groupby("city")
                  .agg(store_nights=("orders", "size"),
                       zero_order_store_nights=("orders", lambda s: (s == 0).sum()),
                       mean_orders=("orders", "mean"),
                       max_orders=("orders", "max"),
                       positive_margin_store_nights=(
                           "store_night_margin_inr", lambda s: (s > 0).sum()))
                  .reset_index())
    sn_summary.to_csv(TABLES / "margin_store_night_summary.csv", index=False)
    m["store_night_grid"] = {
        "store_nights": int(len(sn)),
        "zero_order_store_nights": int((sn["orders"] == 0).sum()),
        "mean_orders_per_store_night": float(sn["orders"].mean()),
        "max_orders_in_a_store_night": int(sn["orders"].max()),
        "positive_margin_store_nights": int(
            (sn["store_night_margin_inr"] > 0).sum()),
        "by_city": sn_summary.set_index("city").to_dict("index"),
    }
    observed_max = int(sn["orders"].max())

    # ---- consolidation retention sensitivity -------------------------------
    plans = {"current_4_4_4_4": {c: 4 for c in cities},
             "uniform_3_each_12": {c: 3 for c in cities},
             "city_specific_10_Ben3_Mum3_Gur2_Hyd2":
                 {"Bengaluru": 3, "Mumbai": 3, "Gurugram": 2, "Hyderabad": 2},
             "Ben4_Mum3_Gur2_Hyd2_11":
                 {"Bengaluru": 4, "Mumbai": 3, "Gurugram": 2, "Hyderabad": 2},
             "uniform_2_each_8": {c: 2 for c in cities},
             "uniform_1_each_4": {c: 1 for c in cities}}
    city_n = {c: int((night.city == c).sum()) for c in cities}
    city_mpre = {c: float(night[night.city == c]["margin_before_store"].sum())
                 for c in cities}
    rows = []
    for plan, keep in plans.items():
        keep = {c: keep.get(c, 4) for c in cities}
        cost = sum(keep.values()) * N_NIGHTS * NIGHT_STORE_COST
        total_mpre = sum(city_mpre.values())
        be_retention = cost / total_mpre
        max_city_opn = max(city_n[c] / (keep[c] * N_NIGHTS) for c in cities)
        for retention in [1.0, 0.95, 0.90, 0.85, 0.80, 0.70]:
            retained = retention * len(night)
            total = retention * total_mpre - cost
            rows.append({
                "plan": plan, "stores_total": sum(keep.values()),
                "retention_pct": 100 * retention,
                "retained_orders_8wk": retained,
                "orders_per_store_night": retained
                / (sum(keep.values()) * N_NIGHTS),
                "max_city_orders_per_store_night_at_100pct": max_city_opn,
                "exceeds_observed_max_store_night_load":
                    bool(max_city_opn > observed_max),
                "total_margin_8wk_inr": total,
                "margin_per_retained_order_inr": total / retained,
                "break_even_retention_pct": 100 * be_retention,
            })
    consol = pd.DataFrame(rows)
    consol.to_csv(TABLES / "margin_consolidation_retention.csv", index=False)
    m["consolidation"] = {}
    for plan in plans:
        sub = consol[(consol.plan == plan) & (consol.retention_pct == 100)].iloc[0]
        m["consolidation"][plan] = {
            "stores_total": int(sub.stores_total),
            "margin_per_order_at_100pct_retention_inr": float(
                sub.margin_per_retained_order_inr),
            "total_margin_8wk_at_100pct_inr": float(sub.total_margin_8wk_inr),
            "break_even_retention_pct": float(sub.break_even_retention_pct),
            "orders_per_store_night_at_100pct": float(
                sub.orders_per_store_night),
            "max_city_orders_per_store_night_at_100pct": float(
                sub.max_city_orders_per_store_night_at_100pct),
            "exceeds_observed_max_load": bool(
                sub.exceeds_observed_max_store_night_load),
        }
    m["consolidation_caveat"] = (
        "Retention sensitivity only: no geography/capacity/shift data exists "
        "to prove absorption within the 15-min night promise; pilot required. "
        f"Observed max store-night load = {observed_max} orders.")

    # ---- closing: avoidability + spillover flip ----------------------------
    ever_night = set(night["customer_id"])
    day_ever = day[day["customer_id"].isin(ever_night)]
    pool = float(day_ever["margin_before_store"].sum())
    m_pre_total = float(night["margin_before_store"].sum())
    rows = []
    for f in [0.5, 0.65, 0.6936, 0.8, 0.9, 1.0]:
        saving = f * store_total - m_pre_total
        rows.append({"store_cost_avoidable_pct": 100 * f,
                     "closing_saving_before_spillover_8wk_inr": saving,
                     "spillover_flip_pct_of_ever_night_day_margin_pool":
                         100 * saving / pool if pool else np.nan})
    close_df = pd.DataFrame(rows)
    close_df.to_csv(TABLES / "margin_closing_avoidability_spillover.csv",
                    index=False)
    m["closing"] = {
        "avoidability_break_even_pct": float(100 * m_pre_total / store_total),
        "avoidability_break_even_refund_adj_pct": float(
            100 * night["margin_refund_adjusted_before_store"].sum()
            / store_total),
        "ever_night_users": int(len(ever_night)),
        "ever_night_day_margin_pool_8wk_inr": pool,
        "spillover_flip_pct_at_100pct_avoidable": float(
            100 * (store_total - m_pre_total) / pool),
        "spillover_flip_pct_at_80pct_avoidable": float(
            100 * (0.8 * store_total - m_pre_total) / pool),
        "note": "No no-nights control: closing spillover is an assumption "
                "to price, not an identified effect",
    }

    merge_metrics("margin", m)
    return m


if __name__ == "__main__":
    result = run()
    print("night margin/order", round(result["night_margin_per_order_inr"], 2),
          "| before store", round(
              result["night_margin_before_store_per_order_inr"], 2),
          "| refund-adj", round(result["night_margin_refund_adj_per_order_inr"], 2),
          "| day", round(result["day_margin_per_order_inr"], 2))
    for k, v in result["scenarios_rs25"].items():
        print(k, round(v["orders_per_store_night"], 2),
              round(v["margin_per_order_inr"], 2))
