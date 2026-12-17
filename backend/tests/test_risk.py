from app.engine.risk import (
    cold_score,
    drivers,
    fog_score,
    ice_score,
    level,
    overall,
    road_score,
    visibility_factor,
)


def test_saturated_calm_night_with_low_visibility_is_severe():
    s = fog_score(temp_c=7.1, dew_c=6.9, rh=99, wind_kmh=3, vis_m=100, local_hour=5, cloud_pct=10)
    assert s >= 85


def test_dry_windy_afternoon_is_low():
    s = fog_score(temp_c=24, dew_c=14, rh=40, wind_kmh=25, vis_m=20000, local_hour=15, cloud_pct=20)
    assert s <= 10


def test_fog_handles_missing_inputs():
    assert fog_score(None, None, None, None, None, 6, None) == 0
    # visibility alone still drives the score when the physics inputs are missing
    assert fog_score(None, None, None, None, 100, 6, None) >= 85


def test_unknown_visibility_is_not_zero_visibility():
    assert visibility_factor(None) == 0.0
    assert visibility_factor(0) == 1.0


def test_ice_score():
    assert ice_score(5, 0, 90) == 0
    assert ice_score(0, 0, 80) == round(100 * 0.5 * 0.5)  # dry-ish: half weight
    assert ice_score(-2, 1.0, 90) == 100


def test_road_two_wheeler_multiplier():
    assert road_score(40, 0, 12, "car") == 40
    assert road_score(40, 0, 12, "two_wheeler") == 46  # 40 × 1.15


def test_road_night_bonus_and_cap():
    assert road_score(50, 0, 3, "car") == 60  # +10 at night when fog ≥ 40
    assert road_score(30, 0, 3, "car") == 30  # no bonus below 40
    assert road_score(95, 0, 3, "truck") == 100  # capped


def test_cold_score():
    assert cold_score(10) == 0
    assert cold_score(-4) == 100
    assert cold_score(3) == round(100 * 7 / 14)
    assert cold_score(None) == 0


def test_levels():
    assert [level(x) for x in (0, 24, 25, 49, 50, 74, 75, 100)] == [
        "low", "low", "moderate", "moderate", "high", "high", "severe", "severe"]


def test_overall_picks_dominant():
    assert overall(fog=10, road=30, air=88, cold=20) == (88, "air")


def test_drivers_only_above_threshold():
    quiet = {"fog": 5, "road": 5, "air": 10, "cold": 10, "temp_c": 20, "dew_c": 5}
    assert drivers(quiet) == []
    foggy = {"fog": 86, "road": 96, "air": 88, "cold": 36, "ice": 0, "temp_c": 7.1, "dew_c": 6.6,
             "wind_kmh": 3.2, "visibility_m": 140, "naqi": 351, "aqi_category": "Very Poor",
             "pm25": 188, "apparent_c": 4.9}
    out = drivers(foggy, "06:00")
    assert 1 <= len(out) <= 4
    assert any("dew point" in d for d in out)
    assert any("AQI 351" in d for d in out)
