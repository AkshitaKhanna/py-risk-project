def classify_rule(dist_facility_m, days_30d, frp, land_class=None):
    near = dist_facility_m is not None and dist_facility_m == dist_facility_m and dist_facility_m <= 1000
    persistent = days_30d is not None and days_30d >= 10
    if near and persistent:
        return "persistent_source"
    if persistent and not near:
        return "persistent_source"
    if near and frp >= 20:
        return "industrial_fire"
    vegetation = land_class in (10, 20, 30, 40, 90, 95) or land_class is None
    if vegetation and not near:
        return "vegetation_fire"
    return "anomaly"