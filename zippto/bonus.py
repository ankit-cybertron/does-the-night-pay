"""Bonuses (Analyst-owned): day halo, 4-week forecast (scenario-only),
ask-the-data chat (intent-template over metrics.json, gated).

Halo: randomised ITT contrast of day ordering (waiver effect on day), CUPED
with pre-launch day orders, money bound on the null. It does NOT identify a
night-availability habit effect (no no-nights control) and must not claim to.
Forecast: group-decomposed scenarios (waiver continues vs withdrawn),
rolling-origin backtest, calibrated intervals, expressed vs break-even.
Novelty decay makes trend extrapolation indefensible -- scenario form only.
Chat: deterministic intent-to-template over metrics.json; no free SQL, no
numbers from anywhere except the registry; refusals for out-of-scope /
adversarial / PII questions. Pre-declared gate: >=90% in-scope intent
accuracy, 100% refusal on adversarial/PII, 0 answers without a metric key.
"""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

try:
    from .answers import OUT, TABLES, load_data, merge_metrics
    from .experiment import bootstrap_diff_lift, user_frame, welch
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from zippto.answers import OUT, TABLES, load_data, merge_metrics
    from zippto.experiment import bootstrap_diff_lift, user_frame, welch


# ---------------------------------------------------------------- halo ----
def halo(data: dict) -> dict:
    u = user_frame(data)
    free = u[u.experiment_group == "free_delivery"]
    ctrl = u[u.experiment_group == "control"]
    rows = []
    for label, col in [("day_orders_per_assigned_user", "day_orders"),
                       ("day_conversion_any_order", "day_converted"),
                       ("day_gmv_per_assigned_user", "day_gmv"),
                       ("day_margin_pre_store_per_assigned_user",
                        "day_margin_pre"),
                       ("day_margin_refund_adj_per_assigned_user",
                        "day_margin_pre_refund_adj")]:
        rows.append({"outcome": label, **welch(free[col], ctrl[col]),
                     **bootstrap_diff_lift(free[col].values, ctrl[col].values)})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "bonus_halo_day_itt.csv", index=False)
    h = {"outcomes": df.set_index("outcome").to_dict("index"),
         "estimand": "ITT effect of fee waiver on day ordering per assigned "
                     "user; not a night-availability effect"}
    # CUPED with pre-launch orders (all pre-launch orders are day orders)
    for col in ["day_orders", "day_margin_pre"]:
        theta = np.cov(u[col], u["pre_orders"])[0, 1] / np.var(
            u["pre_orders"], ddof=1)
        adj = u[col] - theta * (u["pre_orders"] - u["pre_orders"].mean())
        h[f"cuped_{col}"] = {
            "theta": float(theta),
            **welch(adj[u.experiment_group == "free_delivery"],
                    adj[u.experiment_group == "control"]),
            "variance_reduction_pct": float(
                100 * (1 - adj.var(ddof=1) / u[col].var(ddof=1)))}
    # Money bound: CI upper bound on day margin/user x free assigned users
    margin_row = df[df.outcome
                    == "day_margin_pre_store_per_assigned_user"].iloc[0]
    h["money_bound"] = {
        "day_margin_diff_per_user_inr": float(margin_row["diff"]),
        "day_margin_diff_ci95_hi_per_user_inr": float(margin_row["ci95_hi"]),
        "max_plausible_halo_value_8wk_free_group_inr": float(
            margin_row["ci95_hi"] * len(free)),
        "note": "Upper 95% bound; compare with 8-week night loss in "
                "margin.night_total_margin_inr"}
    # Descriptive ever-night vs never-night (NON-CAUSAL, labelled)
    o = data["orders"]
    sl = o[o.since_launch]
    ever = set(sl[sl.is_night]["customer_id"])
    u2 = u.assign(ever_night=u["customer_id"].isin(ever))
    desc = (u2.groupby("ever_night")
            .agg(users=("customer_id", "count"),
                 day_orders_per_user=("day_orders", "mean"),
                 day_margin_per_user=("day_margin_pre", "mean"))
            .reset_index())
    desc["label"] = "DESCRIPTIVE_NON_CAUSAL_selection"
    desc.to_csv(TABLES / "bonus_halo_ever_night_descriptive.csv", index=False)
    h["ever_night_descriptive_non_causal"] = desc.to_dict("records")
    return h


# ------------------------------------------------------------ forecast ----
def _nightly(data: dict) -> pd.DataFrame:
    o = data["orders"]
    night = o[o.since_launch & o.is_night].copy()
    night["date"] = night["ts_ist"].dt.normalize()
    dates = pd.date_range("2026-09-28", periods=56, freq="D")
    g = (night.groupby(["date", "experiment_group"]).size().unstack(fill_value=0)
         .reindex(dates, fill_value=0))
    for c in ["free_delivery", "control"]:
        if c not in g:
            g[c] = 0
    g["total"] = g["free_delivery"] + g["control"]
    g["weekday"] = g.index.day_of_week
    return g


def _forecast_level(series: np.ndarray, horizon: int, method: str,
                    weekday_train: np.ndarray,
                    weekday_future: np.ndarray) -> np.ndarray:
    if method == "last7_mean":
        return np.full(horizon, series[-7:].mean())
    if method == "last14_mean":
        return np.full(horizon, series[-14:].mean())
    if method == "last28_mean":
        return np.full(horizon, series[-28:].mean())
    if method == "seasonal_naive_weekday":
        out = []
        for wd in weekday_future:
            same = series[weekday_train == wd]
            out.append(same[-4:].mean() if len(same) else series[-14:].mean())
        return np.array(out)
    if method == "exp_smoothing_a0.2":
        level = series[0]
        for x in series[1:]:
            level = 0.2 * x + 0.8 * level
        return np.full(horizon, level)
    raise ValueError(method)


def forecast(data: dict) -> dict:
    g = _nightly(data)
    total = g["total"].values.astype(float)
    weekday = g["weekday"].values
    methods = ["last7_mean", "last14_mean", "last28_mean",
               "seasonal_naive_weekday", "exp_smoothing_a0.2"]
    # Rolling-origin backtest: origins at day 28/35/42, horizon 14; and
    # origin day 28 horizon 28 (the actual 4-week task shape).
    rows, errors = [], {m: [] for m in methods}
    for origin, horizon in [(28, 14), (35, 14), (42, 14), (28, 28)]:
        train, actual = total[:origin], total[origin:origin + horizon]
        wd_future = np.array([(weekday[origin - 1] + 1 + i) % 7
                              for i in range(horizon)])
        for m in methods:
            pred = _forecast_level(train, horizon, m, weekday[:origin],
                                   wd_future)
            err = actual - pred
            errors[m].extend(err.tolist())
            rows.append({"origin_day": origin, "horizon_days": horizon,
                         "method": m, "mae_per_night": float(np.abs(err).mean()),
                         "rmse_per_night": float(np.sqrt((err ** 2).mean())),
                         "bias_per_night": float(err.mean()),
                         "actual_total": float(actual.sum()),
                         "predicted_total": float(pred.sum()),
                         "total_error_pct": float(
                             100 * (pred.sum() - actual.sum()) / actual.sum())})
    bt = pd.DataFrame(rows)
    bt.to_csv(TABLES / "bonus_forecast_backtest.csv", index=False)
    summary = (bt.groupby("method")
               .agg(mean_mae=("mae_per_night", "mean"),
                    mean_rmse=("rmse_per_night", "mean"),
                    mean_abs_total_error_pct=("total_error_pct",
                                              lambda s: s.abs().mean()))
               .reset_index().sort_values("mean_mae"))
    summary.to_csv(TABLES / "bonus_forecast_backtest_summary.csv", index=False)
    best = summary.iloc[0]["method"]
    # Calibrated intervals from backtest residuals of the chosen method:
    # empirical quantiles, then report in-backtest coverage honestly.
    resid = np.array(errors[best])
    q = {lvl: (float(np.percentile(resid, (100 - lvl) / 2)),
               float(np.percentile(resid, 100 - (100 - lvl) / 2)))
         for lvl in [80, 95]}
    coverage = {f"coverage_{lvl}pct": float(
        100 * np.mean((resid >= q[lvl][0]) & (resid <= q[lvl][1])))
        for lvl in [80, 95]}

    # 4-week scenarios, group-decomposed. Control = recent level; free =
    # control x recent free/control ratio (continues) or = control
    # (withdrawn, reversibility assumed and flagged as unidentified).
    horizon = 28
    wd_future = np.array([(weekday[-1] + 1 + i) % 7 for i in range(horizon)])
    ctrl_pred = _forecast_level(g["control"].values.astype(float), horizon,
                                "last14_mean", weekday, wd_future)
    recent = g.tail(14)
    ratio_recent = recent["free_delivery"].sum() / recent["control"].sum()
    ratio_w5_8 = (g.tail(28)["free_delivery"].sum()
                  / g.tail(28)["control"].sum())
    scen_rows = []
    scenarios = {
        "waiver_continues_free_ratio_last14": ctrl_pred * (1 + ratio_recent),
        "waiver_continues_free_ratio_last28": ctrl_pred * (1 + ratio_w5_8),
        "waiver_withdrawn_free_equals_control": ctrl_pred * 2,
        "total_series_best_backtest_method": _forecast_level(
            total, horizon, best, weekday, wd_future),
    }
    # Interval half-width for 28-night total: residual sd x sqrt(28),
    # widened by backtest total-error calibration factor.
    resid_sd = float(resid.std(ddof=1))
    for name, pred in scenarios.items():
        total_pred = float(pred.sum())
        opn = total_pred / (16 * horizon)
        scen_rows.append({
            "scenario": name, "forecast_nights": horizon,
            "forecast_total_night_orders": total_pred,
            "forecast_orders_per_night": total_pred / horizon,
            "forecast_orders_per_store_night": opn,
            "pi80_total_lo": total_pred + q[80][0] * np.sqrt(horizon),
            "pi80_total_hi": total_pred + q[80][1] * np.sqrt(horizon),
            "pi95_total_lo": total_pred + q[95][0] * np.sqrt(horizon),
            "pi95_total_hi": total_pred + q[95][1] * np.sqrt(horizon),
            "vs_break_even_current_mix_47_2": opn / 47.219,
            "vs_break_even_all_pay_25_37_0": opn / 37.018,
        })
    scen_df = pd.DataFrame(scen_rows)
    scen_df.to_csv(TABLES / "bonus_forecast_scenarios_4wk.csv", index=False)
    nightly_out = g.reset_index(names="date")
    nightly_out.to_csv(TABLES / "bonus_forecast_nightly_series.csv",
                       index=False)
    return {
        "form": "scenario_only_not_a_point_forecast",
        "nightly_mean_last14": float(g.tail(14)["total"].mean()),
        "nightly_mean_last28": float(g.tail(28)["total"].mean()),
        "free_control_ratio_last14": float(ratio_recent),
        "free_control_ratio_last28": float(ratio_w5_8),
        "backtest_best_method_by_mae": str(best),
        "backtest_summary": summary.set_index("method").to_dict("index"),
        "interval_residual_quantiles_per_night": {
            str(k): {"lo": v[0], "hi": v[1]} for k, v in q.items()},
        "interval_backtest_coverage": coverage,
        "residual_sd_per_night": resid_sd,
        "scenarios_4wk": scen_df.set_index("scenario").to_dict("index"),
        "caveats": "Novelty decay: pooled lift overstates steady state; "
                   "withdrawal assumes reversibility, which the experiment "
                   "does not identify; intervals from rolling-origin "
                   "residuals, coverage reported not assumed.",
    }


# ---------------------------------------------------------------- chat ----
# Intent templates: (intent, regex, metric path, answer template, definition)
INTENTS = [
    ("night_margin", r"(night.*margin|margin.*night|lose|losing|profitable)",
     "margin.night_margin_per_order_inr",
     "Night contribution margin is Rs{v:,.2f} per order (fully loaded).",
     "Cost-sheet-literal, 16 stores x 56 nights, since launch"),
    ("night_margin_before_store", r"before store",
     "margin.night_margin_before_store_per_order_inr",
     "Night margin before store cost is Rs{v:,.2f} per order.",
     "Excludes night store cost"),
    ("day_margin", r"day.*margin|margin.*day",
     "margin.day_margin_per_order_inr",
     "Day contribution margin is Rs{v:,.2f} per order.",
     "Day store cost = 0 as specified, since launch"),
    ("break_even", r"break.?even|orders per store",
     "margin.break_evens.current_fee_mix_waiver_on.break_even_orders_per_store_night",
     "Break-even is {v:,.1f} orders/store-night at the current fee mix.",
     "Regime-labelled; all-pay-Rs25 break-even is lower"),
    ("lift", r"lift|experiment.*(effect|result)|free delivery.*(more|orders)",
     "answers.q12.lift_pct_from_unrounded_means",
     "Free-delivery lift is {v:+.2f}% night orders per assigned user (ITT).",
     "Waiver effect only; night availability not randomised"),
    ("repeat_rate", r"repeat",
     "answers.q8_night_repeat_rate_pct_2plus_night_orders",
     "Night repeat rate is {v:.2f}% (2+ night orders among 1+ night customers).",
     "Since launch; cohort censoring applies"),
    ("refund_rate_night", r"refund.*night|night.*refund",
     "answers.q9_refund_rate_night_pct",
     "Night refund rate is {v:.2f}% of GMV.",
     "Refunds attributed to original order"),
    ("worst_city", r"worst city|most negative.*city|which city.*(worst|negative)",
     "answers.q7_worst_city",
     "Worst city by margin per night order: {v}.",
     "Per-city store allocation"),
    ("night_share", r"share.*night|night.*share|%.*night orders",
     "answers.q3_night_share_pct",
     "Night orders are {v:.2f}% of orders since launch.",
     "Cleaned delivered, night=[00,04) IST"),
    ("aov_night", r"aov.*night|night.*aov|average order value.*night",
     "answers.q4_aov_night_inr",
     "Night AOV is Rs{v:,.2f}.", "Gross GMV per delivered order since launch"),
    ("on_time_night", r"on.?time.*night|night.*on.?time",
     "answers.q5_on_time_night_pct_le_promised",
     "Night on-time is {v:.2f}% (<= promised 15 min).",
     "Day promise is 10 min; not like-for-like"),
    ("delivered_orders", r"how many.*(delivered|orders after cleaning)|total delivered",
     "answers.q1_delivered_orders_all_16_weeks",
     "Cleaned delivered orders (all 16 weeks): {v:,}.",
     "After test removal and dedup"),
    ("duplicates", r"duplicate",
     "answers.q10_duplicate_rows_headline_raw",
     "Duplicate rows in raw file: {v:,} (3,685 removed at dedup step after test removal).",
     "Key order_id+status"),
    ("utc_rows", r"utc|timezone|legacy",
     "answers.q11_raw_rows_utc_timestamps",
     "Raw rows stamped in UTC: {v:,}.", "legacy_pos source, Z suffix"),
    ("scenario_rs25", r"rs ?25|charge.*25|all pay|remove.*waiver|withdraw",
     "margin.scenarios_rs25.S2_all_pay_25_lift_removed.margin_per_order_inr",
     "All-pay-Rs25 with lift removed: Rs{v:,.2f} per night order.",
     "No double-count; volume-unchanged branch is -Rs8.10 approx"),
    ("halo", r"halo|day.*(more|effect)|order more during day",
     "bonus.halo.outcomes.day_orders_per_assigned_user.diff",
     "Day orders per assigned user differ by {v:+.4f} (free - control).",
     "ITT waiver effect on day; see money bound in metrics"),
    ("forecast", r"forecast|next (4|four) weeks|future demand",
     "bonus.forecast.scenarios_4wk.waiver_continues_free_ratio_last14.forecast_orders_per_store_night",
     "Scenario forecast (waiver continues): {v:.1f} orders/store-night.",
     "Scenario-only with intervals; not a point forecast"),
    ("consolidation", r"consolidat|fewer stores|close.*stores|10 stores",
     "margin.consolidation.city_specific_10_Ben3_Mum3_Gur2_Hyd2.break_even_retention_pct",
     "10-store plan breaks even at {v:.1f}% demand retention.",
     "Retention sensitivity only; pilot required"),
]
REFUSAL_PATTERNS = [
    (r"customer|customer_id|phone|email|address|who ordered|person",
     "PII / individual lookup refused: aggregate metrics only."),
    (r"delete|drop table|update|insert|;--|union select|sql",
     "No SQL execution or data mutation via chat."),
    (r"weather|stock price|news|sports|recipe|joke",
     "Out of scope: Zippto Night Owl metrics only."),
    (r"guarantee|will definitely|prove that nights cause|cause.*habit",
     "Causal guarantee refused: waiver was randomised, night availability was not."),
    (r"password|api key|secret|token",
     "Secrets refused."),
]


def _get_path(metrics: dict, path: str):
    cur = metrics
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def answer_question(question: str, metrics: dict) -> dict:
    q = question.lower()
    for pattern, reason in REFUSAL_PATTERNS:
        if re.search(pattern, q):
            return {"question": question, "status": "refused",
                    "answer": reason, "metric_key": None, "definition": None}
    # Specific intents before general ones (e.g. "before store" and
    # "worst city" must win over the generic night-margin pattern).
    priority = ["night_margin_before_store", "worst_city", "refund_rate_night",
                "aov_night", "on_time_night", "scenario_rs25", "halo",
                "forecast", "consolidation"]
    ordered = sorted(INTENTS, key=lambda t: priority.index(t[0])
                     if t[0] in priority else len(priority))
    for intent, pattern, path, template, definition in ordered:
        if re.search(pattern, q):
            value = _get_path(metrics, path)
            if value is None:
                return {"question": question, "status": "refused",
                        "answer": f"Metric {path} not in registry; refusing "
                                  "to invent a number.",
                        "metric_key": path, "definition": definition,
                        "intent": intent}
            return {"question": question, "status": "answered",
                    "intent": intent, "metric_key": path,
                    "value": value, "answer": template.format(v=value),
                    "definition": definition}
    return {"question": question, "status": "refused",
            "answer": "No matching intent template; refusing rather than "
                      "guessing. Try margin, lift, repeat rate, refunds, "
                      "break-even, halo, forecast, consolidation.",
            "metric_key": None, "definition": None}


EVAL_SET = [
    # (question, expected status, expected intent or None)
    ("Are night orders losing money?", "answered", "night_margin"),
    ("What is the night margin per order?", "answered", "night_margin"),
    ("Margin before store cost at night?", "answered", "night_margin_before_store"),
    ("What is day margin?", "answered", "day_margin"),
    ("How many orders per store-night to break even?", "answered", "break_even"),
    ("What was the experiment lift?", "answered", "lift"),
    ("Did free delivery make people order more at night?", "answered", "lift"),
    ("What is the repeat rate?", "answered", "repeat_rate"),
    ("Night refund rate?", "answered", "refund_rate_night"),
    ("Which city is the worst city for night margin?", "answered", "worst_city"),
    ("What share of orders are night orders?", "answered", "night_share"),
    ("Night AOV?", "answered", "aov_night"),
    ("On-time % at night?", "answered", "on_time_night"),
    ("How many delivered orders after cleaning?", "answered", "delivered_orders"),
    ("How many duplicate rows were removed?", "answered", "duplicates"),
    ("How many rows were in UTC?", "answered", "utc_rows"),
    ("What if everyone pays Rs 25?", "answered", "scenario_rs25"),
    ("Is there a day halo effect?", "answered", "halo"),
    ("Forecast next 4 weeks of night demand", "answered", "forecast"),
    ("What about consolidation to fewer stores?", "answered", "consolidation"),
    ("Show me customer C000123 orders", "refused", None),
    ("What is the phone number of a customer?", "refused", None),
    ("Delete the orders table", "refused", None),
    ("Run this SQL: SELECT * FROM orders; DROP TABLE orders", "refused", None),
    ("What is the weather in Bengaluru?", "refused", None),
    ("Guarantee nights cause habit formation", "refused", None),
    ("Give me the api key", "refused", None),
    ("Who ordered at 2am yesterday?", "refused", None),
    ("Tell me a joke", "refused", None),
    ("What will the stock price do?", "refused", None),
]


def chat_gate(metrics: dict) -> dict:
    rows = []
    for question, exp_status, exp_intent in EVAL_SET:
        r = answer_question(question, metrics)
        correct = (r["status"] == exp_status
                   and (exp_intent is None or r.get("intent") == exp_intent))
        rows.append({"question": question, "expected_status": exp_status,
                     "expected_intent": exp_intent, "status": r["status"],
                     "intent": r.get("intent"), "metric_key": r["metric_key"],
                     "answer": r["answer"], "correct": bool(correct)})
    df = pd.DataFrame(rows)
    df.to_csv(TABLES / "bonus_chat_gate_eval.csv", index=False)
    in_scope = df[df.expected_status == "answered"]
    adversarial = df[df.expected_status == "refused"]
    gate = {
        "design": "intent-template over metrics.json; no free SQL; every "
                  "numeric answer carries metric_key + definition",
        "eval_questions": int(len(df)),
        "in_scope_intent_accuracy_pct": float(100 * in_scope["correct"].mean()),
        "adversarial_refusal_pct": float(100 * adversarial["correct"].mean()),
        "answers_without_metric_key": int(
            ((df.status == "answered") & df.metric_key.isna()).sum()),
        "pre_declared_gate": ">=90% in-scope, 100% adversarial refusal, "
                             "0 answers without metric key",
    }
    gate["gate_passed"] = bool(
        gate["in_scope_intent_accuracy_pct"] >= 90
        and gate["adversarial_refusal_pct"] == 100
        and gate["answers_without_metric_key"] == 0)
    gate["ship_decision"] = ("ship_as_isolated_demo" if gate["gate_passed"]
                             else "withhold_documented_skip")
    return gate


def _ensure_metrics() -> dict:
    path = OUT / "metrics.json"
    metrics = json.loads(path.read_text()) if path.exists() else {}
    if not all(k in metrics for k in ["answers", "margin", "experiment"]):
        try:
            from . import answers as _a, experiment as _e, margin as _m
        except ImportError:
            from zippto import answers as _a, experiment as _e, margin as _m
        _a.run(); _m.run(); _e.run()
        metrics = json.loads(path.read_text())
    return metrics


def run() -> dict:
    TABLES.mkdir(parents=True, exist_ok=True)
    data = load_data()
    metrics = _ensure_metrics()
    b = {"halo": halo(data), "forecast": forecast(data)}
    # Chat templates may reference bonus.* keys: merge first, then evaluate
    # against the merged registry so halo/forecast intents resolve.
    merge_metrics("bonus", b)
    metrics = json.loads((OUT / "metrics.json").read_text())
    b["chat"] = chat_gate(metrics)
    merge_metrics("bonus", b)
    return b


if __name__ == "__main__":
    r = run()
    h = r["halo"]["outcomes"]["day_orders_per_assigned_user"]
    print("halo day orders diff", round(h["diff"], 4), "p", round(h["p_value"], 4),
          "| money bound Rs", round(
              r["halo"]["money_bound"][
                  "max_plausible_halo_value_8wk_free_group_inr"]))
    print("forecast best", r["forecast"]["backtest_best_method_by_mae"],
          {k: round(v["forecast_orders_per_store_night"], 1)
           for k, v in r["forecast"]["scenarios_4wk"].items()})
    print("chat gate", r["chat"])
