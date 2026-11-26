import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from configs.db import get_engine

engine = get_engine()
df = pd.read_sql("""
    SELECT h.id, h.acq_ts, h.latitude, h.longitude, h.frp, h.brightness_k, h.confidence,
           h.days_30d, h.dist_facility_m, h.rule_class, h.risk_score, h.firms_type,
           f.name AS facility, f.ftype
    FROM hotspots h LEFT JOIN facilities f ON f.id = h.facility_id
""", engine)

quota = {"industrial_fire": 80, "anomaly": 120, "persistent_source": 100, "vegetation_fire": 120}
parts = []
for cls, n in quota.items():
    d = df[df.rule_class == cls]
    parts.append(d.sample(min(n, len(d)), random_state=42))
gold = pd.concat(parts, ignore_index=True)

gold["acq_date"] = pd.to_datetime(gold["acq_ts"]).dt.date
gold["maps_link"] = ("https://www.google.com/maps/@" + gold.latitude.astype(str) + ","
                     + gold.longitude.astype(str) + ",600m/data=!3m1!1e3")
gold["true_label"] = ""
gold["notes"] = ""

Path("data/gold").mkdir(parents=True, exist_ok=True)
gold = gold.sample(frac=1, random_state=1).reset_index(drop=True)
gold.drop(columns=["rule_class", "risk_score"]).to_csv("data/gold/gold_to_label.csv", index=False)
gold[["id", "rule_class"]].to_csv("data/gold/_hidden_rule_class.csv", index=False)
print(len(gold), "rows saved")
print(gold.rule_class.value_counts())