from app.engine.aqi_india import air_score, naqi


def test_pm25_breakpoints():
    assert naqi(30, None)["naqi"] == 50
    assert naqi(60, None)["naqi"] == 100
    assert naqi(250, None)["naqi"] == 400


def test_pm10_dominates_when_larger():
    r = naqi(30, 250)  # PM2.5 → 50, PM10 250 → 200
    assert r["naqi"] == 200
    assert r["dominant"] == "pm10"
    assert r["category"] == "Moderate"


def test_pm25_dominates_when_larger():
    r = naqi(200, 100)  # PM2.5 → ~351, PM10 100 → 100
    assert r["dominant"] == "pm2_5"
    assert r["category"] == "Very Poor"


def test_cap_at_500():
    assert naqi(900, 2000)["naqi"] == 500
    assert naqi(900, None)["category"] == "Severe"


def test_missing_values():
    assert naqi(None, None) == {"naqi": None, "category": None, "dominant": None}
    assert naqi(None, 100)["naqi"] == 100


def test_air_score_scale():
    assert air_score(None) == 0
    assert air_score(200) == 50
    assert air_score(500) == 100
