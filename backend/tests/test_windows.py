from app.engine.windows import clear_air_window, worst_window

T0 = 1_797_465_600  # 2026-12-17T00:00:00Z


def row(i: int, *, hour: int, fog=0, air=50, cold=30, overall=None) -> dict:
    return {
        "t": T0 + 3600 * i, "local_hour": hour, "fog": fog, "air": air, "cold": cold,
        "overall": overall if overall is not None else max(fog, air, cold),
        "naqi": air * 4, "apparent_c": 12.0,
    }


def day(fog_by_hour=None, air_by_hour=None) -> list[dict]:
    fog_by_hour = fog_by_hour or {}
    air_by_hour = air_by_hour or {}
    return [row(i, hour=i % 24, fog=fog_by_hour.get(i % 24, 0), air=air_by_hour.get(i % 24, 60)) for i in range(24)]


def test_clear_air_window_picks_cleanest_daytime_pair():
    rows = day(air_by_hour={13: 20, 14: 20})
    w = clear_air_window(rows)
    assert w is not None
    assert w["start_t"] == T0 + 13 * 3600
    assert w["end_t"] == T0 + 15 * 3600


def test_clear_air_window_null_when_every_daytime_hour_is_foggy():
    rows = day(fog_by_hour={h: 80 for h in range(6, 21)})
    assert clear_air_window(rows) is None


def test_clear_air_window_ignores_night_hours():
    rows = day(air_by_hour={2: 0, 3: 0})  # cleanest air is at night → not eligible
    w = clear_air_window(rows)
    assert w is not None
    assert 6 <= (w["start_t"] - T0) // 3600 <= 19


def test_clear_air_window_skips_gaps():
    rows = [row(0, hour=10), row(2, hour=12)]  # missing hour in between
    assert clear_air_window(rows) is None


def test_worst_window_is_three_hours_with_highest_mean():
    rows = day()
    rows[5]["overall"] = rows[6]["overall"] = rows[7]["overall"] = 95
    w = worst_window(rows)
    assert w is not None
    assert w["start_t"] == T0 + 5 * 3600
    assert w["end_t"] == T0 + 8 * 3600
    assert w["avg_overall"] == 95
