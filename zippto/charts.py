"""Consistent chart style + report figures for does-the-night-pay.

Single visual language shared by the PDF/report (matplotlib, here) and the
Streamlit dashboard (Plotly, themed from the same constants in
app/streamlit_app.py). CFO-trust rules: numbers first, no decoration that
obscures values, zero lines always drawn on signed charts, every figure
carries its unit and population in the title/subtitle, colour is never the
only encoding (signs and labels repeat the message).

All functions take plain lists/dicts (aggregates only, no PII) and return a
matplotlib Figure; callers save with ``save(fig, path)``.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

# --- palette (mirrored in app/streamlit_app.py and frontend/lovable_spec.md)
INK = "#14213D"        # headings / primary text
BODY = "#334155"       # body text
MUTED = "#64748B"      # axis labels, captions
GRID = "#E2E8F0"
NIGHT = "#1D3557"      # night series
AMBER = "#E8A33D"      # accent (lamp-light), sparing
TEAL = "#0E7C7B"       # positive / day series
RED = "#C0392B"        # negative margin
GREEN = "#1E8449"      # positive margin
BG = "#FFFFFF"

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": BG, "savefig.facecolor": BG,
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": BODY, "text.color": BODY,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.labelsize": 9.5, "xtick.labelsize": 9, "ytick.labelsize": 9,
    "legend.frameon": False, "legend.fontsize": 9,
    "figure.dpi": 150,
})


def indian(n: float, decimals: int = 0) -> str:
    """Indian digit grouping: 1234567 -> 12,34,567."""
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "—"
    sign = "-" if n < 0 else ""
    s = f"{abs(n):.{decimals}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return sign + whole + ("." + frac if frac else "")


def inr(n: float, decimals: int = 2) -> str:
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "—"
    return ("-₹" if n < 0 else "₹") + indian(abs(n), decimals)


def _finish(fig, ax, title, subtitle=None, ylabel=None, xlabel=None):
    ax.set_title(title, loc="left", pad=30 if subtitle else 8)
    if subtitle:
        ax.text(0, 1.03, subtitle, transform=ax.transAxes, fontsize=9, color=MUTED)
    if ylabel:
        ax.set_ylabel(ylabel)
    if xlabel:
        ax.set_xlabel(xlabel)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    fig.tight_layout()
    return fig


def save(fig, path, **kw):
    fig.savefig(path, bbox_inches="tight", **kw)
    plt.close(fig)
    return str(path)


def margin_waterfall(components, title="Contribution margin build-up (₹/order)",
                     subtitle=None):
    """components: [(label, value, kind)] kind in {'start','delta','total'}.

    Deltas float from the running total; totals drawn from zero. Value labels
    on every bar so the chart is readable without the axis.
    """
    labels = [c[0] for c in components]
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    running = 0.0
    for i, (label, value, kind) in enumerate(components):
        if kind in ("start", "total"):
            bottom, height = 0.0, value
            running = value
            colour = NIGHT if kind == "start" else (GREEN if value >= 0 else RED)
        else:
            bottom = min(running, running + value)
            height = abs(value)
            colour = TEAL if value >= 0 else RED
            running += value
        ax.bar(i, height, bottom=bottom, color=colour, width=0.62, zorder=3)
        top = bottom + height
        ax.annotate(f"{value:+,.2f}" if kind == "delta" else f"{value:,.2f}",
                    (i, top), textcoords="offset points", xytext=(0, 4),
                    ha="center", fontsize=8.5, color=INK)
    ax.axhline(0, color=INK, linewidth=0.9)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=18, ha="right")
    return _finish(fig, ax, title, subtitle, ylabel="₹ per order")


def weekly_lift_decay(weeks, lift_pct, ci_low=None, ci_high=None,
                      title="Free-delivery lift by week since launch",
                      subtitle="Night orders per assigned user, free vs control (ITT)"):
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    x = np.arange(len(weeks))
    if ci_low is not None and ci_high is not None:
        ax.fill_between(x, ci_low, ci_high, color=AMBER, alpha=0.25,
                        label="95% CI", zorder=1)
    ax.plot(x, lift_pct, color=NIGHT, marker="o", markersize=5,
            markerfacecolor=AMBER, markeredgecolor=NIGHT, linewidth=2, zorder=3,
            label="Weekly lift")
    for xi, yi in zip(x, lift_pct):
        ax.annotate(f"{yi:+.1f}%", (xi, yi), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=8.5, color=INK)
    ax.axhline(0, color=INK, linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([str(w) for w in weeks])
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    ax.legend(loc="upper right")
    return _finish(fig, ax, title, subtitle, ylabel="Lift vs control",
                   xlabel="Week since launch (28 Sep 2026 = week 1)")


def city_margin(cities, margin_per_order, orders=None,
                title="Fully-loaded night margin by city (₹/night order)",
                subtitle="Per-city store-cost allocation; whole store-night unions only"):
    order = np.argsort(margin_per_order)
    cities = [cities[i] for i in order]
    vals = [margin_per_order[i] for i in order]
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    colours = [GREEN if v >= 0 else RED for v in vals]
    ax.barh(cities, vals, color=colours, height=0.55, zorder=3)
    for i, v in enumerate(vals):
        label = inr(v) + (f"  ({indian(orders[order[i]])} orders)" if orders else "")
        ax.annotate(label, (v, i), textcoords="offset points",
                    xytext=(6 if v >= 0 else -6, 0), va="center",
                    ha="left" if v >= 0 else "right", fontsize=9, color=INK)
    ax.axvline(0, color=INK, linewidth=0.9)
    ax.grid(axis="x", color=GRID, linewidth=0.7)
    ax.grid(axis="y", visible=False)
    return _finish(fig, ax, title, subtitle, xlabel="₹ per night order, after store cost")


def store_night_density(orders_per_store_night, break_even,
                        title="Orders per store-night vs break-even",
                        subtitle="16 night stores × 56 nights since launch"):
    vals = np.asarray(orders_per_store_night, dtype=float)
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    bins = np.arange(0, max(vals.max(), break_even) + 10, 5)
    ax.hist(vals, bins=bins, color=NIGHT, alpha=0.88, zorder=3,
            label="Store-nights")
    ax.axvline(break_even, color=RED, linewidth=2, linestyle="--",
               label=f"Break-even ≈ {break_even:.1f}")
    ax.axvline(vals.mean(), color=AMBER, linewidth=2,
               label=f"Mean {vals.mean():.1f}")
    share = (vals >= break_even).mean() * 100
    ax.annotate(f"{share:.1f}% of store-nights\nat/above break-even",
                xy=(0.98, 0.92), xycoords="axes fraction", ha="right",
                va="top", fontsize=9, color=INK)
    ax.legend(loc="upper left")
    return _finish(fig, ax, title, subtitle, ylabel="Store-nights",
                   xlabel="Delivered night orders in that store-night")


def grouped_bars(categories, series, title, subtitle=None, ylabel=None,
                 fmt="{:,.1f}"):
    """series: [(name, values, colour)] — generic night-vs-day comparisons."""
    fig, ax = plt.subplots(figsize=(8.6, 4.2))
    x = np.arange(len(categories))
    w = 0.8 / max(len(series), 1)
    for j, (name, values, colour) in enumerate(series):
        bars = ax.bar(x + (j - (len(series) - 1) / 2) * w, values, width=w,
                      color=colour, label=name, zorder=3)
        for b, v in zip(bars, values):
            ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, v),
                        textcoords="offset points", xytext=(0, 3),
                        ha="center", fontsize=8.5, color=INK)
    ax.axhline(0, color=INK, linewidth=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels(categories, rotation=12, ha="right")
    ax.legend()
    return _finish(fig, ax, title, subtitle, ylabel=ylabel)


if __name__ == "__main__":  # smoke test with preliminary-spec numbers
    import os
    os.makedirs("/tmp/charts_smoke", exist_ok=True)
    save(margin_waterfall([
        ("Goods margin\n22%×(GMV−disc.)", 101.21, "start"),
        ("Delivery fee", 12.50, "delta"), ("Rider (night)", -58.0, "delta"),
        ("Packaging", -7.0, "delta"), ("Before store", 48.71, "total"),
        ("Store cost/order", -70.23, "delta"), ("Fully loaded", -21.52, "total"),
    ], subtitle="Night, since launch — preliminary sample values"),
        "/tmp/charts_smoke/waterfall.png")
    save(weekly_lift_decay(list(range(1, 9)),
                           [36.6, 28, 21, 15, 10, 6, 3.7, 0.0]),
         "/tmp/charts_smoke/lift.png")
    save(city_margin(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
                     [-2.0, -18.0, -30.0, -52.14]),
         "/tmp/charts_smoke/city.png")
    rng = np.random.default_rng(7)
    save(store_night_density(rng.normal(32.75, 11, 896).clip(2), 47.2),
         "/tmp/charts_smoke/density.png")
    print("charts smoke ok", indian(12345678), inr(-2152.5))
