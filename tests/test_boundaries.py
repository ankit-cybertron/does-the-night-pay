"""Timezone / launch / night-window boundary tests (synthetic, hand-computed)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_parity import LAUNCH, hour_band, parse_ts_ist, rider_cost  # noqa: E402


def _one(raw):
    return parse_ts_ist(pd.Series([raw])).iloc[0]


def test_utc_midnight_ist_is_night_and_since_launch():
    # 18:30Z == 00:00 IST next day: first instant of launch night.
    ts = _one("2026-09-27T18:30:00Z")
    assert ts == pd.Timestamp("2026-09-28 00:00:00")
    assert ts.hour < 4 and ts >= LAUNCH


def test_utc_0430_ist_boundary_is_day():
    # 22:30Z == 04:00 IST: half-open night window [00,04) excludes it.
    ts = _one("2026-09-27T22:30:00Z")
    assert ts == pd.Timestamp("2026-09-28 04:00:00")
    assert not (ts.hour < 4)


def test_second_before_launch_and_before_4am():
    ts = _one("2026-09-27T18:29:59Z")  # 23:59:59 IST, 27 Sep
    assert ts == pd.Timestamp("2026-09-27 23:59:59")
    assert ts < LAUNCH and not (ts.hour < 4)
    ts = _one("2026-09-27T22:29:59Z")  # 03:59:59 IST, 28 Sep
    assert ts == pd.Timestamp("2026-09-28 03:59:59")
    assert ts.hour < 4 and ts >= LAUNCH


def test_ist_wall_time_is_not_shifted():
    assert _one("2026-09-28 00:00:00") == pd.Timestamp("2026-09-28 00:00:00")
    assert _one("2026-09-28 04:00:00").hour == 4


def test_hour_bands_partition_24h():
    bands = [hour_band(h) for h in range(24)]
    assert bands == (["Night"] * 4 + ["Early"] * 2 + ["Morning"] * 6
                     + ["Afternoon"] * 5 + ["Evening"] * 5 + ["Late"] * 2)
    # No band straddles the night window or a rider-cost step.
    for h in range(24):
        assert (hour_band(h) == "Night") == (h < 4)


def test_rider_cost_steps():
    assert [rider_cost(h) for h in (0, 3, 4, 5, 6, 21, 22, 23)] == \
        [58, 58, 42, 42, 34, 34, 42, 42]
