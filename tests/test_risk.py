from models.risk import risk_score, band
from models.rules import classify_rule


def test_refinery_fire_is_high():
    s, _ = risk_score(frp=80, brightness_k=360, dist_m=100, confidence=2, days_30d=15, land_class=50)
    assert s > 75 and band(s) == "Critical"


def test_remote_weak_fire_is_low():
    s, _ = risk_score(frp=1, brightness_k=300, dist_m=5000, confidence=0, days_30d=1, land_class=40)
    assert s < 25


def test_missing_distance_does_not_crash():
    s, parts = risk_score(5, 330, None, 1, 1, None)
    assert parts["proximity"] == 0.0


def test_rules():
    assert classify_rule(300, 20, 10, 50) == "persistent_source"
    assert classify_rule(300, 2, 40, 50) == "industrial_fire"
    assert classify_rule(None, 1, 3, 40) == "vegetation_fire"