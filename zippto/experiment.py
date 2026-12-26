"""M4 experiment readout (Analyst-owned).

Identification boundary: the delivery-fee waiver was randomised; night
availability was not. Every estimand here is a waiver effect, ITT over all
assigned users, inference at the assigned-user level (never order level).
One primary method per estimand: Welch two-sample for mean differences,
user-level bootstrap for ratios/lifts. AOV and frequency-among-converters
are Tier-2 descriptive (post-treatment selection); AOV inference resamples
all assigned users. All subgroup cuts are EXPLORATORY (prototypes were
inspected before cuts were chosen) and labelled as such.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

try:
    from .answers import (N_NIGHTS, NIGHT_STORE_COST, TABLES, load_data,
                          merge_metrics)
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from zippto.answers import (N_NIGHTS, NIGHT_STORE_COST, TABLES, load_data,
                                merge_metrics)

RNG_SEED = 42
N_BOOT = 2000


def welch(a: np.ndarray, b: np.ndarray) -> dict:
    """Difference a-b (free - control) with Welch SE/CI/p."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ma, mb = a.mean(), b.mean()
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = np.sqrt(va + vb)
    diff = ma - mb
    z = diff / se if se else np.nan
    return {"free_mean": float(ma), "control_mean": float(mb),
            "diff": float(diff), "se": float(se),
            "ci95_lo": float(diff - 1.96 * se), "ci95_hi": float(diff + 1.96 * se),
            "p_value": float(2 * stats.norm.sf(abs(z))) if se else np.nan,
            "lift_pct": float(100 * (ma / mb - 1)) if mb else np.nan,
            "mde_80pct_power": float(2.8 * se)}


def bootstrap_diff_lift(a: np.ndarray, b: np.ndarray,
                        n_boot: int = N_BOOT) -> dict:
    rng = np.random.default_rng(RNG_SEED)
    a, b = np.asarray(a, float), np.asarray(b, float)
    diffs, lifts = [], []
    for _ in range(n_boot // 200):
        ia = rng.integers(0, len(a), (200, len(a)))
        ib = rng.integers(0, len(b), (200, len(b)))
        ma, mb = a[ia].mean(1), b[ib].mean(1)
        diffs.append(ma - mb)
        lifts.append(100 * (ma / mb - 1))
    diffs, lifts = np.concatenate(diffs), np.concatenate(lifts)
    return {"boot_diff_ci95_lo": float(np.percentile(diffs, 2.5)),
            "boot_diff_ci95_hi": float(np.percentile(diffs, 97.5)),
            "boot_lift_ci95_lo_pct": float(np.percentile(lifts, 2.5)),
            "boot_lift_ci95_hi_pct": float(np.percentile(lifts, 97.5))}


def smd(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    pooled = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return float((a.mean() - b.mean()) / pooled) if pooled else 0.0


def user_frame(data: dict) -> pd.DataFrame:
    o, assign, customers = data["orders"], data["assignment"], data.get("customers")
    u = assign.copy()
    if customers is not None:
        u = u.merge(customers, on="customer_id", how="left")
        u["signup_days_before_launch"] = (
            pd.Timestamp("2026-09-28") - pd.to_datetime(u["signup_date"])).dt.days
    sl = o[o["since_launch"]]
    pre = o[~o["since_launch"]]

    def agg(d, prefix, cols):
        g = d.groupby("customer_id").agg(**cols)
        g.columns = [f"{prefix}_{c}" for c in g.columns]
        return g
    parts = [
        agg(sl[sl.is_night], "night", {
            "orders": ("order_id", "count"), "gmv": ("gmv", "sum"),
            "fee": ("delivery_fee", "sum"),
            "margin_pre": ("margin_before_store", "sum"),
            "margin_pre_refund_adj": (
                "margin_refund_adjusted_before_store", "sum"),
            "discount": ("discount", "sum")}),
        agg(sl[~sl.is_night], "day", {
            "orders": ("order_id", "count"), "gmv": ("gmv", "sum"),
            "margin_pre": ("margin_before_store", "sum"),
            "margin_pre_refund_adj": (
                "margin_refund_adjusted_before_store", "sum")}),
        agg(pre, "pre", {"orders": ("order_id", "count"),
                         "gmv": ("gmv", "sum"),
                         "margin_pre": ("margin_before_store", "sum")}),
        agg(pre[pre["ts_ist"] < pd.Timestamp("2026-08-31")], "pre_early",
            {"orders": ("order_id", "count")}),
        agg(pre[pre["ts_ist"] >= pd.Timestamp("2026-08-31")], "pre_late",
            {"orders": ("order_id", "count")}),
    ]
    for p in parts:
        u = u.merge(p, left_on="customer_id", right_index=True, how="left")
    num = [c for c in u.columns if c.startswith(
        ("night_", "day_", "pre_"))]
    u[num] = u[num].fillna(0.0)
    u["night_converted"] = (u["night_orders"] > 0).astype(float)
    u["day_converted"] = (u["day_orders"] > 0).astype(float)
    u["pre_active"] = (u["pre_orders"] > 0).astype(float)
    return u


def run() -> dict:
    data = load_data()
    o = data["orders"]
    u = user_frame(data)
    TABLES.mkdir(parents=True, exist_ok=True)
    free = u[u.experiment_group == "free_delivery"]
    ctrl = u[u.experiment_group == "control"]
    e: dict = {"n_assigned": {"free_delivery": int(len(free)),
                              "control": int(len(ctrl))},
               "estimand": "ITT waiver effect per assigned user; night "
                           "availability was not randomised"}

    # SRM vs 50/50
    n, k = len(u), len(free)
    chi2 = (k - n / 2) ** 2 / (n / 2) + (n - k - n / 2) ** 2 / (n / 2)
    e["srm"] = {"free_share_pct": float(100 * k / n), "chi2": float(chi2),
                "p_value": float(stats.chi2.sf(chi2, 1)),
                "note": "Test against 50/50 allocation"}

    # Balance (SMD-first)
    bal = []
    for col, label in [("signup_days_before_launch", "signup recency (days)"),
                       ("pre_orders", "pre-launch orders/user"),
                       ("pre_active", "pre-launch active share"),
                       ("pre_gmv", "pre-launch GMV/user")]:
        if col in u:
            w = welch(free[col], ctrl[col])
            bal.append({"covariate": label, **w,
                        "smd": smd(free[col], ctrl[col])})
    if "city" in u:
        for city in sorted(u["city"].dropna().unique()):
            a = (free["city"] == city).astype(float)
            b = (ctrl["city"] == city).astype(float)
            bal.append({"covariate": f"city share {city}", **welch(a, b),
                        "smd": smd(a, b)})
    bal_df = pd.DataFrame(bal)
    bal_df.to_csv(TABLES / "experiment_balance.csv", index=False)
    e["balance_max_abs_smd"] = float(bal_df["smd"].abs().max())
    e["balance"] = bal_df.set_index("covariate").to_dict("index")

    # Placebo suite
    placebo = []
    for col, label in [("pre_orders", "pre-launch orders/user (placebo)"),
                       ("pre_active", "pre-launch active share (placebo)"),
                       ("pre_gmv", "pre-launch GMV/user (placebo)")]:
        placebo.append({"test": label, **welch(free[col], ctrl[col])})
    # Fake launch 2026-08-31: DiD in day orders (all pre-launch orders are day)
    did_free = free["pre_late_orders"] - free["pre_early_orders"]
    did_ctrl = ctrl["pre_late_orders"] - ctrl["pre_early_orders"]
    placebo.append({"test": "fake-launch 2026-08-31 DiD orders/user",
                    **welch(did_free, did_ctrl)})
    placebo_df = pd.DataFrame(placebo)
    placebo_df.to_csv(TABLES / "experiment_placebo.csv", index=False)
    e["placebo"] = placebo_df.set_index("test").to_dict("index")

    # Primary + secondary outcomes per assigned user
    outcomes = [
        ("night_orders_per_assigned_user", "night_orders", "co-primary Q12"),
        ("night_conversion_any_order", "night_converted", "co-primary"),
        ("night_margin_pre_store_per_assigned_user", "night_margin_pre",
         "co-primary (pre-store, literal)"),
        ("night_margin_pre_store_refund_adj_per_assigned_user",
         "night_margin_pre_refund_adj", "co-primary (pre-store, refund-adj)"),
        ("night_gmv_per_assigned_user", "night_gmv", "secondary"),
        ("night_fee_paid_per_assigned_user", "night_fee", "secondary"),
        ("day_orders_per_assigned_user", "day_orders",
         "halo / negative control (see bonus)"),
    ]
    rows = []
    for label, col, tier in outcomes:
        w = welch(free[col], ctrl[col])
        b = bootstrap_diff_lift(free[col].values, ctrl[col].values)
        rows.append({"outcome": label, "tier": tier, **w, **b})
    out_df = pd.DataFrame(rows)
    out_df.to_csv(TABLES / "experiment_outcomes_per_assigned_user.csv",
                  index=False)
    e["outcomes"] = out_df.set_index("outcome").to_dict("index")

    # Tier-2 descriptive: frequency among converters + AOV (ratio bootstrap
    # over ALL assigned users, not converters only)
    conv_f = free[free.night_orders > 0]["night_orders"]
    conv_c = ctrl[ctrl.night_orders > 0]["night_orders"]
    e["frequency_among_converters_descriptive"] = {
        "free_orders_per_converter": float(conv_f.mean()),
        "control_orders_per_converter": float(conv_c.mean()),
        "free_converters": int(len(conv_f)),
        "control_converters": int(len(conv_c)),
        "note": "Post-treatment selection; descriptive only, no causal claim"}
    rng = np.random.default_rng(RNG_SEED)
    aov_diffs = []
    for _ in range(N_BOOT // 200):
        ia = rng.integers(0, len(free), (200, len(free)))
        ib = rng.integers(0, len(ctrl), (200, len(ctrl)))
        aov_f = (free["night_gmv"].values[ia].sum(1)
                 / free["night_orders"].values[ia].sum(1))
        aov_c = (ctrl["night_gmv"].values[ib].sum(1)
                 / ctrl["night_orders"].values[ib].sum(1))
        aov_diffs.append(aov_f - aov_c)
    aov_diffs = np.concatenate(aov_diffs)
    e["aov_night_descriptive"] = {
        "free_aov_inr": float(free["night_gmv"].sum() / free["night_orders"].sum()),
        "control_aov_inr": float(
            ctrl["night_gmv"].sum() / ctrl["night_orders"].sum()),
        "diff_inr": float(free["night_gmv"].sum() / free["night_orders"].sum()
                          - ctrl["night_gmv"].sum() / ctrl["night_orders"].sum()),
        "boot_diff_ci95_lo": float(np.percentile(aov_diffs, 2.5)),
        "boot_diff_ci95_hi": float(np.percentile(aov_diffs, 97.5)),
        "note": "Ratio estimand; bootstrap resamples all assigned users"}

    # Covariate adjustment sensitivity (OLS) + CUPED
    import numpy.linalg as la
    def ols_adjusted(y_col, cov_cols):
        d = u.dropna(subset=cov_cols).copy()
        d["treat"] = (d.experiment_group == "free_delivery").astype(float)
        X = np.column_stack([np.ones(len(d)), d["treat"]]
                            + [d[c].astype(float) for c in cov_cols])
        beta, *_ = la.lstsq(X, d[y_col].astype(float), rcond=None)
        resid = d[y_col].astype(float) - X @ beta
        cov = la.inv(X.T @ X) * (resid @ resid) / (len(d) - X.shape[1])
        return float(beta[1]), float(np.sqrt(cov[1, 1]))
    adj = {}
    for label, covs in [("pre_orders", ["pre_orders"]),
                        ("pre_orders+pre_active", ["pre_orders", "pre_active"])]:
        if "signup_days_before_launch" in u:
            covs = covs + ["signup_days_before_launch"]
        diff, se = ols_adjusted("night_orders", covs)
        adj[label] = {"adjusted_diff": diff, "se": se}
    # CUPED theta from pooled covariance with pre_orders
    theta = np.cov(u["night_orders"], u["pre_orders"])[0, 1] / np.var(
        u["pre_orders"], ddof=1)
    cuped_y = u["night_orders"] - theta * (u["pre_orders"] - u["pre_orders"].mean())
    adj["cuped_pre_orders"] = {
        "theta": float(theta),
        **welch(cuped_y[u.experiment_group == "free_delivery"],
                cuped_y[u.experiment_group == "control"]),
        "variance_reduction_pct": float(
            100 * (1 - cuped_y.var(ddof=1) / u["night_orders"].var(ddof=1)))}
    e["adjustment_sensitivity"] = adj

    # Novelty: weekly + window table (launch weeks 1-8 = week_index 9-16)
    sl_night = o[o.since_launch & o.is_night].copy()
    sl_night["launch_week"] = sl_night["week_index"] - 8
    weekly_counts = (sl_night.groupby(["customer_id", "launch_week"]).size()
                     .unstack(fill_value=0))
    for w in range(1, 9):
        if w not in weekly_counts:
            weekly_counts[w] = 0
    weekly_counts = weekly_counts.reindex(u["customer_id"]).fillna(0)
    weekly_counts.index = u.index
    is_free = (u.experiment_group == "free_delivery").values
    rows = []
    for w in range(1, 9):
        rows.append({"launch_week": w,
                     "free_orders": int(weekly_counts.loc[is_free, w].sum()),
                     "control_orders": int(weekly_counts.loc[~is_free, w].sum()),
                     **welch(weekly_counts.loc[is_free, w],
                             weekly_counts.loc[~is_free, w])})
    weekly_df = pd.DataFrame(rows)
    weekly_df.to_csv(TABLES / "experiment_novelty_weekly.csv", index=False)
    e["novelty_weekly"] = weekly_df.set_index("launch_week").to_dict("index")
    slope = np.polyfit(weekly_df["launch_week"], weekly_df["lift_pct"], 1)[0]
    e["novelty_lift_slope_pp_per_week"] = float(slope)

    windows = {"w1": [1], "w1_2": [1, 2], "w3_4": [3, 4], "w5_8": [5, 6, 7, 8],
               "w7_8": [7, 8], "w8": [8], "w2_8": list(range(2, 9)),
               "pooled_w1_8": list(range(1, 9))}
    rows = []
    for label, weeks in windows.items():
        tot = weekly_counts[weeks].sum(axis=1)
        w = welch(tot[is_free], tot[~is_free])
        # per-week rate for comparability
        rows.append({"window": label, "weeks": len(weeks),
                     "free_per_user_per_week": w["free_mean"] / len(weeks),
                     "control_per_user_per_week": w["control_mean"] / len(weeks),
                     **w})
    win_df = pd.DataFrame(rows)
    win_df.to_csv(TABLES / "experiment_novelty_windows.csv", index=False)
    e["novelty_windows"] = win_df.set_index("window").to_dict("index")
    e["novelty_note"] = ("Decay is measured; novelty is the interpretation. "
                         "Common calendar shocks cancel in the contrast; "
                         "steady-state lift is window-dependent (see table). "
                         "Not pre-registered: prototypes were inspected first.")

    # Incremental economics (ratio estimands, bootstrap)
    orders_diff = welch(free["night_orders"], ctrl["night_orders"])["diff"]
    margin_diff = welch(free["night_margin_pre"], ctrl["night_margin_pre"])["diff"]
    margin_adj_diff = welch(free["night_margin_pre_refund_adj"],
                            ctrl["night_margin_pre_refund_adj"])["diff"]
    fee_forgone_total = float((25.0 * free["night_orders"]
                               - free["night_fee"]).sum())
    incremental_orders = orders_diff * len(free)
    rng = np.random.default_rng(RNG_SEED)
    ratio_margin, ratio_margin_adj = [], []
    for _ in range(N_BOOT // 200):
        ia = rng.integers(0, len(free), (200, len(free)))
        ib = rng.integers(0, len(ctrl), (200, len(ctrl)))
        d_orders = (free["night_orders"].values[ia].mean(1)
                    - ctrl["night_orders"].values[ib].mean(1))
        ratio_margin.append(
            (free["night_margin_pre"].values[ia].mean(1)
             - ctrl["night_margin_pre"].values[ib].mean(1)) / d_orders)
        ratio_margin_adj.append(
            (free["night_margin_pre_refund_adj"].values[ia].mean(1)
             - ctrl["night_margin_pre_refund_adj"].values[ib].mean(1))
            / d_orders)
    ratio_margin = np.concatenate(ratio_margin)
    ratio_margin_adj = np.concatenate(ratio_margin_adj)
    e["incremental"] = {
        "incremental_night_orders_in_free_group": float(incremental_orders),
        "fee_forgone_total_inr": fee_forgone_total,
        "fee_forgone_per_incremental_order_inr": float(
            fee_forgone_total / incremental_orders),
        "incremental_margin_pre_store_per_incremental_order_inr": float(
            margin_diff / orders_diff),
        "incremental_margin_boot_ci95_lo": float(np.percentile(ratio_margin, 2.5)),
        "incremental_margin_boot_ci95_hi": float(np.percentile(ratio_margin, 97.5)),
        "incremental_margin_refund_adj_per_incremental_order_inr": float(
            margin_adj_diff / orders_diff),
        "incremental_margin_refund_adj_boot_ci95_lo": float(
            np.percentile(ratio_margin_adj, 2.5)),
        "incremental_margin_refund_adj_boot_ci95_hi": float(
            np.percentile(ratio_margin_adj, 97.5)),
    }
    # Allocated-store sensitivity for margin/user diff (rule-dependent)
    stores = data.get("stores")
    n_enabled = int(stores["night_enabled"].sum()) if stores is not None else 16
    store_total = n_enabled * N_NIGHTS * NIGHT_STORE_COST
    night_total_orders = int(u["night_orders"].sum())
    alloc = [
        ("no_store_cost_pre_store", margin_diff),
        ("store_split_equally_per_assigned_user", margin_diff),
        ("store_split_by_night_order_share",
         margin_diff - store_total * (free["night_orders"].sum()
                                      / night_total_orders) / len(free)
         + store_total * (ctrl["night_orders"].sum()
                          / night_total_orders) / len(ctrl)),
        ("incremental_orders_bear_avg_store_cost_per_order",
         margin_diff - orders_diff * store_total / night_total_orders),
    ]
    alloc_df = pd.DataFrame(alloc, columns=[
        "allocation_rule", "margin_diff_per_assigned_user_inr"])
    alloc_df.to_csv(TABLES / "experiment_margin_store_allocation.csv",
                    index=False)
    e["margin_store_allocation_sensitivity"] = {
        r.allocation_rule: float(r.margin_diff_per_assigned_user_inr)
        for r in alloc_df.itertuples()}

    # Exploratory subgroups (labelled; multiplicity family declared)
    rows = []
    def subgroup(family, label, mask):
        f, c = u[mask & (u.experiment_group == "free_delivery")], \
            u[mask & (u.experiment_group == "control")]
        if len(f) < 30 or len(c) < 30:
            return
        rows.append({"family": family, "subgroup": label,
                     "n_free": len(f), "n_control": len(c),
                     "label": "EXPLORATORY",
                     **welch(f["night_orders"], c["night_orders"])})
    if "city" in u:
        for city in sorted(u["city"].dropna().unique()):
            subgroup("city", city, u["city"] == city)
    subgroup("prior_activity", "prior_active_pre_launch", u["pre_active"] == 1)
    subgroup("prior_activity", "prior_inactive_pre_launch", u["pre_active"] == 0)
    if "signup_days_before_launch" in u:
        med = u["signup_days_before_launch"].median()
        subgroup("signup_cohort", "older_signups", u["signup_days_before_launch"] >= med)
        subgroup("signup_cohort", "newer_signups", u["signup_days_before_launch"] < med)
    sub_df = pd.DataFrame(rows)
    sub_df.to_csv(TABLES / "experiment_subgroups_exploratory.csv", index=False)
    e["subgroups_exploratory"] = {
        f"{r.family}:{r.subgroup}": {
            "lift_pct": float(r.lift_pct), "diff": float(r.diff),
            "p_value": float(r.p_value), "n_free": int(r.n_free),
            "n_control": int(r.n_control)}
        for r in sub_df.itertuples()}
    e["subgroups_note"] = ("All EXPLORATORY: cuts chosen after prototype "
                           "inspection; no confirmatory language; families: "
                           "city (4), prior activity (2), signup cohort (2)")

    merge_metrics("experiment", e)
    return e


if __name__ == "__main__":
    r = run()
    o = r["outcomes"]["night_orders_per_assigned_user"]
    print("SRM p", round(r["srm"]["p_value"], 4),
          "| max |SMD|", round(r["balance_max_abs_smd"], 4))
    print("orders/user free", round(o["free_mean"], 4), "ctrl",
          round(o["control_mean"], 4), "lift%", round(o["lift_pct"], 2),
          "p", o["p_value"])
    print("weekly lift%", [round(v["lift_pct"], 1)
                           for v in r["novelty_weekly"].values()])
    print("incremental fee/order",
          round(r["incremental"]["fee_forgone_per_incremental_order_inr"], 2),
          "margin/order", round(r["incremental"][
              "incremental_margin_pre_store_per_incremental_order_inr"], 2))
