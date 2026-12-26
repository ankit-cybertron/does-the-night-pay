"""Single entry point for every frozen definition in this project.

What this module is for
-----------------------
``definitions.yaml`` (repo root) is the single source of truth for the
night window, launch date, hour bands, costs, city spellings and the
settled definitions behind the 12 questions. This module loads that file
once and re-exports its values as plain Python constants and small helper
functions, so the pipeline, margin code, dashboard and tests all read the
*same* numbers instead of hard-coding their own copies.

Walkthrough in one breath: if a number looks like a definition (0-4am,
28 Sep, Rs 58, "Bombay" -> Mumbai), it comes from definitions.yaml via
this module. To change a definition, edit the YAML and re-run; do not
patch a constant in a downstream module.

Deliberately dependency-light: only the standard library plus PyYAML.
Importing config must stay cheap and safe for the Streamlit app and for
the SQL-constant checker, so pandas/duckdb are *not* imported here.
"""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
# Repo root is the parent of the zippto/ package directory. Deriving it
# from __file__ (instead of the current working directory) means imports
# work the same from the repo root, from app/ under Streamlit, and in tests.
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFINITIONS_PATH = REPO_ROOT / "definitions.yaml"
OUTPUTS_DIR = REPO_ROOT / "outputs"

# Committed / generated artefacts (see docs/architecture.md). Row-level
# parquet outputs are gitignored; metrics.json is the single source for
# headline *values*, definitions.yaml for headline *definitions*.
CLEANED_ORDERS_PATH = OUTPUTS_DIR / "cleaned_orders.parquet"
REFUNDS_PATH = OUTPUTS_DIR / "refunds.parquet"
METRICS_PATH = OUTPUTS_DIR / "metrics.json"
ANSWER_TABLE_CSV_PATH = OUTPUTS_DIR / "answer_table.csv"
ANSWER_TABLE_MD_PATH = OUTPUTS_DIR / "answer_table.md"
DASHBOARD_DATA_PATH = OUTPUTS_DIR / "dashboard_data.json"
TABLES_DIR = OUTPUTS_DIR / "tables"
CHARTS_DIR = OUTPUTS_DIR / "charts"


def _has_orders(directory: Path) -> bool:
    """True only if `directory` actually contains the raw orders file.

    Checking for orders.csv (rather than mere directory existence) matters:
    the repo ships an empty data/raw/ placeholder, and treating that empty
    directory as "the data" would break every local run.
    """
    return (directory / "orders.csv").is_file()


def resolve_data_dir() -> Path:
    """Resolve the raw-data directory, in the frozen interface order.

    1. ``$ZIPpto_DATA_DIR`` if set (exact spelling from BUILD_INTERFACE.md;
       ``ZIPTO_DATA_DIR`` is also honoured as a convenience alias).
    2. ``data/raw/`` inside the repo, if it contains orders.csv.
    3. ``../../dataset/extracted/`` relative to the repo root, per the
       build interface, if it contains orders.csv.
    4. ``../dataset/extracted/`` -- the actual local layout on Ankit's
       machine (dataset/ sits beside the repo, not two levels up).
       Kept as a fallback so local runs work without an env var; the
       interface path above still wins if it ever exists.

    If none exist, the interface path (3) is returned so the downstream
    file-not-found error names the expected location.
    Raw data is never committed to the repo.
    """
    for env_var in ("ZIPpto_DATA_DIR", "ZIPTO_DATA_DIR"):
        value = os.environ.get(env_var)
        if value:
            return Path(value).expanduser()

    candidates = [
        REPO_ROOT / "data" / "raw",
        REPO_ROOT / ".." / ".." / "dataset" / "extracted",
        REPO_ROOT / ".." / "dataset" / "extracted",
    ]
    for candidate in candidates:
        if _has_orders(candidate):
            return candidate.resolve()
    return (REPO_ROOT / ".." / ".." / "dataset" / "extracted").resolve()


DATA_DIR = resolve_data_dir()

# Raw input file paths, for code that prefers names over string literals.
ORDERS_CSV = DATA_DIR / "orders.csv"
CUSTOMERS_CSV = DATA_DIR / "customers.csv"
STORES_CSV = DATA_DIR / "stores.csv"
RIDERS_CSV = DATA_DIR / "riders.csv"
EXPERIMENT_ASSIGNMENT_CSV = DATA_DIR / "experiment_assignment.csv"
COST_SHEET_JSON = DATA_DIR / "cost_sheet.json"
COST_RIDER_BY_HOUR_CSV = DATA_DIR / "cost_rider_by_hour.csv"

# ---------------------------------------------------------------------------
# Load definitions.yaml (once, at import)
# ---------------------------------------------------------------------------


def _load_definitions() -> dict:
    with DEFINITIONS_PATH.open(encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict):
        raise ValueError(f"{DEFINITIONS_PATH} did not parse as a mapping")
    return loaded


DEFINITIONS: dict = _load_definitions()

# ---------------------------------------------------------------------------
# Time: timezone, night window, launch, calendar
# ---------------------------------------------------------------------------
TIMEZONE_NAME: str = DEFINITIONS["time"]["timezone"]  # "Asia/Kolkata"
IST = ZoneInfo(TIMEZONE_NAME)

NIGHT_START_HOUR: int = DEFINITIONS["time"]["night"]["start_hour_inclusive"]  # 0
NIGHT_END_HOUR: int = DEFINITIONS["time"]["night"]["end_hour_exclusive"]  # 4

# Since launch = placed at or after 2026-09-28 00:00 IST (timezone-aware,
# so comparisons against IST-aware order timestamps cannot go naive).
LAUNCH_TS = datetime.fromisoformat(DEFINITIONS["time"]["since_launch"])
LAUNCH_DATE = date.fromisoformat(DEFINITIONS["time"]["launch_date"])
DATA_START_DATE = date.fromisoformat(DEFINITIONS["time"]["data_start_date"])
DATA_END_DATE = date.fromisoformat(DEFINITIONS["time"]["data_end_date_inclusive"])
N_WEEKS: int = DEFINITIONS["time"]["n_weeks"]  # 16
LAUNCH_WEEK_INDEX: int = DEFINITIONS["time"]["launch_week_index"]  # 9

# ---------------------------------------------------------------------------
# Hour bands: a frozen partition of the 24 hours.
# HOUR_BANDS keeps the YAML order (Night, Early, ..., Late) for display;
# _BAND_BY_HOUR is the O(1) lookup used by hour_band().
# ---------------------------------------------------------------------------
HOUR_BANDS: tuple[dict, ...] = tuple(DEFINITIONS["hour_bands"])
HOUR_BAND_NAMES: tuple[str, ...] = tuple(band["name"] for band in HOUR_BANDS)


def _build_band_by_hour() -> dict[int, str]:
    """Map each hour 0..23 to its band, validating the partition.

    Validation is the point: if someone edits definitions.yaml and leaves
    a gap (an hour in no band) or an overlap (an hour in two bands), the
    import fails loud here instead of misclassifying orders downstream.
    """
    by_hour: dict[int, str] = {}
    for band in HOUR_BANDS:
        for hour in range(band["start_hour_inclusive"], band["end_hour_exclusive"]):
            if hour in by_hour:
                raise ValueError(
                    f"hour {hour} is in both {by_hour[hour]!r} and {band['name']!r} "
                    "in definitions.yaml hour_bands"
                )
            by_hour[hour] = band["name"]
    if sorted(by_hour) != list(range(24)):
        raise ValueError(
            f"hour_bands must partition hours 0..23 exactly; got {sorted(by_hour)}"
        )
    # The Night band and the night window are two writings of one fact;
    # refuse to run if they ever disagree.
    night_band = next(band for band in HOUR_BANDS if band["name"] == "Night")
    if (night_band["start_hour_inclusive"], night_band["end_hour_exclusive"]) != (
        NIGHT_START_HOUR,
        NIGHT_END_HOUR,
    ):
        raise ValueError("Night hour band disagrees with time.night in definitions.yaml")
    return by_hour


_BAND_BY_HOUR = _build_band_by_hour()


def _validate_hour(hour: int) -> int:
    """Return `hour` if it is an int in 0..23, else raise.

    bool is rejected explicitly: True == 1 would otherwise silently
    classify as 01:00. Floats are rejected too -- callers must pass the
    IST hour as an int, which forces the timezone conversion to happen
    before classification, where it belongs.
    """
    if isinstance(hour, bool) or not isinstance(hour, int):
        raise TypeError(f"hour must be an int in 0..23, got {hour!r}")
    if not 0 <= hour <= 23:
        raise ValueError(f"hour must be in 0..23, got {hour}")
    return hour


def hour_band(hour: int) -> str:
    """Band name for an IST placed hour, e.g. hour_band(2) == "Night".

    Bands are half-open: hour_band(4) == "Early", not "Night", because
    night is [00:00, 04:00). The hour must already be in IST.
    """
    return _BAND_BY_HOUR[_validate_hour(hour)]


def is_night_hour(hour: int) -> bool:
    """True if an IST placed hour is in the night window [00, 04)."""
    return NIGHT_START_HOUR <= _validate_hour(hour) < NIGHT_END_HOUR


# ---------------------------------------------------------------------------
# Cities: 13 raw spellings -> 4 canonical cities
# ---------------------------------------------------------------------------
CANONICAL_CITIES: tuple[str, ...] = tuple(DEFINITIONS["cities"]["canonical"])
# Exact raw spelling -> canonical city, as written in definitions.yaml
# (including trailing-space variants such as "bengaluru ").
CITY_ALIASES: dict[str, str] = dict(DEFINITIONS["cities"]["aliases"])

# Normalised lookup (strip + casefold) so "Bengaluru", "bengaluru " and
# " BENGALURU" all land in the same place. Built from CITY_ALIASES, so the
# YAML map remains the only place spellings are listed.
_CITY_ALIASES_NORMALISED: dict[str, str] = {
    raw.strip().casefold(): canonical for raw, canonical in CITY_ALIASES.items()
}
if set(CITY_ALIASES.values()) - set(CANONICAL_CITIES):
    raise ValueError("city alias maps to a non-canonical city in definitions.yaml")


def canonical_city(raw: str) -> str:
    """Canonical city for a raw spelling, e.g. canonical_city("Bombay").

    Raises ValueError on anything unmapped: an unknown spelling must fail
    loud during cleaning, never silently become a fifth city in a chart.
    """
    if not isinstance(raw, str):
        raise TypeError(f"city must be a string, got {raw!r}")
    try:
        return _CITY_ALIASES_NORMALISED[raw.strip().casefold()]
    except KeyError:
        raise ValueError(
            f"unmapped city spelling {raw!r}; add it to cities.aliases "
            "in definitions.yaml if it is a real variant"
        ) from None


# ---------------------------------------------------------------------------
# Costs
# ---------------------------------------------------------------------------
GROSS_MARGIN_RATE: float = DEFINITIONS["costs"]["gross_margin_rate_on_goods"]  # 0.22
PACKAGING_COST_INR: float = DEFINITIONS["costs"]["packaging_cost_per_order_inr"]  # 7
NIGHT_STORE_COST_INR: float = DEFINITIONS["costs"][
    "night_store_cost_per_store_per_night_inr"
]  # 2300 per night-enabled store per night
DAY_STORE_COST_INR: float = DEFINITIONS["costs"]["day_store_cost_per_order_inr"]  # 0

# Rider cost per order by placed hour (IST). YAML keys may parse as ints;
# int() makes that robust either way. Coverage of all 24 hours is checked.
RIDER_COST_BY_HOUR: dict[int, float] = {
    int(hour): float(cost)
    for hour, cost in DEFINITIONS["costs"][
        "rider_cost_per_order_inr_by_placed_hour_ist"
    ].items()
}
if sorted(RIDER_COST_BY_HOUR) != list(range(24)):
    raise ValueError("rider costs must cover every hour 0..23 in definitions.yaml")


def rider_cost_inr(hour: int) -> float:
    """Rider cost per order for an IST placed hour (58 at night, etc.)."""
    return RIDER_COST_BY_HOUR[_validate_hour(hour)]


# ---------------------------------------------------------------------------
# Store-night grid parameters
# ---------------------------------------------------------------------------
_GRID = DEFINITIONS["store_night_grid"]
NIGHT_ENABLED_STORES: int = _GRID["night_enabled_stores"]  # 16
NIGHT_ENABLED_STORES_PER_CITY: int = _GRID["night_enabled_stores_per_city"]  # 4
GRID_FIRST_NIGHT = date.fromisoformat(_GRID["first_night_date"])  # 2026-09-28
GRID_LAST_NIGHT = date.fromisoformat(_GRID["last_night_date_inclusive"])  # 2026-11-22
GRID_NIGHTS: int = _GRID["nights"]  # 56
GRID_STORE_NIGHTS: int = _GRID["store_nights"]  # 896 = 16 x 56

# The grid cost mirrors the cost-sheet value in two places in the YAML for
# readability; refuse to run if the two writings ever disagree, and check
# the grid arithmetic (nights x stores, and the date span) the same way.
if _GRID["cost_per_store_night_inr"] != NIGHT_STORE_COST_INR:
    raise ValueError("store_night_grid cost disagrees with costs in definitions.yaml")
if GRID_STORE_NIGHTS != NIGHT_ENABLED_STORES * GRID_NIGHTS:
    raise ValueError("store_nights != night_enabled_stores x nights in definitions.yaml")
if (GRID_LAST_NIGHT - GRID_FIRST_NIGHT).days + 1 != GRID_NIGHTS:
    raise ValueError("grid first/last night dates do not span `nights` nights")


def grid_night_dates() -> list[date]:
    """The 56 night dates of the store-night grid, launch night first.

    A "night" is dated by its IST calendar date: the night of 28 Sep is
    00:00-04:00 IST on 28 Sep (the launch instant itself).
    """
    return [GRID_FIRST_NIGHT + timedelta(days=offset) for offset in range(GRID_NIGHTS)]


# ---------------------------------------------------------------------------
# Settled question definitions (Q8 / Q10 / net GMV / on-time / experiment)
# Exposed as constants so answer code and tests share one writing. The
# Q10/Q11 "expected" values are reconciliation targets to check computed
# results against -- never values to copy into the answer table.
# ---------------------------------------------------------------------------
_SETTLEMENTS = DEFINITIONS["settlements"]
Q8_MIN_NIGHT_ORDERS: int = _SETTLEMENTS["q8_night_repeat"]["min_night_orders"]  # 2
ON_TIME_OPERATOR: str = _SETTLEMENTS["on_time"]["operator"]  # "<="
Q10_EXPECTED_HEADLINE: int = _SETTLEMENTS["q10_duplicates"]["expected_headline"]  # 3702
Q10_EXPECTED_WATERFALL_REMOVED: int = _SETTLEMENTS["q10_duplicates"][
    "expected_waterfall_step_removed"
]  # 3685
Q11_EXPECTED_UTC_ROWS: int = _SETTLEMENTS["q11_utc_rows"]["expected"]  # 102224
EXPERIMENT_GROUPS: tuple[str, ...] = tuple(_SETTLEMENTS["experiment"]["groups"])
REFUND_ID_SUFFIX: str = DEFINITIONS["population"]["refunds"]["id_suffix"]  # "-R"
DEDUP_KEY: tuple[str, ...] = tuple(DEFINITIONS["population"]["duplicates"]["key"])

# Dashboard filter algebra: single-select-or-all (see definitions.yaml).
FILTER_ALGEBRA: str = DEFINITIONS["dashboard"]["filter_algebra"]
ALL_LABEL: str = DEFINITIONS["dashboard"]["all_label"]  # "All"
DASHBOARD_STATE_COUNT: int = DEFINITIONS["dashboard"]["state_count"]  # 945


# ---------------------------------------------------------------------------
# Small calendar helpers (single writing of week / since-launch logic)
# ---------------------------------------------------------------------------
def week_index(day: date) -> int:
    """Week index 1..16 for an IST calendar date (week 1 starts 3 Aug 2026).

    Launch weeks are 9..16. Dates outside the 16-week window raise, so a
    timezone slip that pushes an order outside the data window is caught
    here rather than bucketed into a phantom week.
    """
    if isinstance(day, datetime):
        day = day.date()
    index = (day - DATA_START_DATE).days // 7 + 1
    if not 1 <= index <= N_WEEKS:
        raise ValueError(f"date {day} is outside the {N_WEEKS}-week data window")
    return index


def is_since_launch(ts: datetime) -> bool:
    """True if an IST-aware timestamp is at/after launch (28 Sep 00:00 IST).

    Naive timestamps raise: comparing a naive timestamp against launch is
    exactly how UTC rows get misclassified as night/day, so the caller
    must convert to IST-aware first.
    """
    if ts.tzinfo is None:
        raise ValueError("is_since_launch needs a timezone-aware timestamp (IST)")
    return ts >= LAUNCH_TS


__all__ = [
    "REPO_ROOT",
    "DEFINITIONS_PATH",
    "DEFINITIONS",
    "DATA_DIR",
    "resolve_data_dir",
    "OUTPUTS_DIR",
    "CLEANED_ORDERS_PATH",
    "REFUNDS_PATH",
    "METRICS_PATH",
    "ANSWER_TABLE_CSV_PATH",
    "ANSWER_TABLE_MD_PATH",
    "DASHBOARD_DATA_PATH",
    "TABLES_DIR",
    "CHARTS_DIR",
    "ORDERS_CSV",
    "CUSTOMERS_CSV",
    "STORES_CSV",
    "RIDERS_CSV",
    "EXPERIMENT_ASSIGNMENT_CSV",
    "COST_SHEET_JSON",
    "COST_RIDER_BY_HOUR_CSV",
    "TIMEZONE_NAME",
    "IST",
    "NIGHT_START_HOUR",
    "NIGHT_END_HOUR",
    "LAUNCH_TS",
    "LAUNCH_DATE",
    "DATA_START_DATE",
    "DATA_END_DATE",
    "N_WEEKS",
    "LAUNCH_WEEK_INDEX",
    "HOUR_BANDS",
    "HOUR_BAND_NAMES",
    "hour_band",
    "is_night_hour",
    "CANONICAL_CITIES",
    "CITY_ALIASES",
    "canonical_city",
    "GROSS_MARGIN_RATE",
    "PACKAGING_COST_INR",
    "NIGHT_STORE_COST_INR",
    "DAY_STORE_COST_INR",
    "RIDER_COST_BY_HOUR",
    "rider_cost_inr",
    "NIGHT_ENABLED_STORES",
    "NIGHT_ENABLED_STORES_PER_CITY",
    "GRID_FIRST_NIGHT",
    "GRID_LAST_NIGHT",
    "GRID_NIGHTS",
    "GRID_STORE_NIGHTS",
    "grid_night_dates",
    "Q8_MIN_NIGHT_ORDERS",
    "ON_TIME_OPERATOR",
    "Q10_EXPECTED_HEADLINE",
    "Q10_EXPECTED_WATERFALL_REMOVED",
    "Q11_EXPECTED_UTC_ROWS",
    "EXPERIMENT_GROUPS",
    "REFUND_ID_SUFFIX",
    "DEDUP_KEY",
    "FILTER_ALGEBRA",
    "ALL_LABEL",
    "DASHBOARD_STATE_COUNT",
    "week_index",
    "is_since_launch",
]
