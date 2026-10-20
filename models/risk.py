import numpy as np

W = {"heat": 0.30, "proximity": 0.20, "confidence": 0.20, "persistence": 0.15, "landuse": 0.15}
LAND_RISK = {10: 0.9, 20: 0.8, 30: 0.7, 40: 0.5, 50: 1.0, 60: 0.3, 80: 0.1, 90: 0.4, 95: 0.6}


def heat_score(frp, brightness_k):
    f = np.clip(np.log1p(frp) / np.log1p(100), 0, 1)
    b = np.clip((brightness_k - 300) / 67, 0, 1)
    return 0.6 * f + 0.4 * b


def proximity_score(dist_m):
    if dist_m is None or np.isnan(dist_m):
        return 0.0
    return float(np.clip(1 - (dist_m - 250) / 4750, 0, 1))


def persistence_score(days_30d):
    return float(np.clip(days_30d / 15, 0, 1))


def landuse_score(land_class):
    if land_class is None or np.isnan(land_class):
        return 0.5
    return LAND_RISK.get(int(land_class), 0.5)


def risk_score(frp, brightness_k, dist_m, confidence, days_30d, land_class):
    parts = {
        "heat": heat_score(frp, brightness_k),
        "proximity": proximity_score(dist_m),
        "confidence": confidence / 2,
        "persistence": persistence_score(days_30d),
        "landuse": landuse_score(land_class),
    }
    score = 100 * sum(W[k] * parts[k] for k in W)
    return round(float(score), 1), {k: round(float(v), 2) for k, v in parts.items()}


def band(score):
    if score <= 25:
        return "Routine"
    if score <= 50:
        return "Watch"
    if score <= 75:
        return "Elevated"
    return "Critical"