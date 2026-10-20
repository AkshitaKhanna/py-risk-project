import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from sqlalchemy import text
from configs.db import get_engine
from models.risk import risk_score, band
from models.rules import classify_rule

engine = get_engine()
df = pd.read_sql(
    "SELECT id, frp, brightness_k, dist_facility_m, confidence, days_30d, land_class FROM hotspots",
    engine,
)
print("scoring", len(df), "hotspots")

scores, bands, classes = [], [], []
for r in df.itertuples(index=False):
    s, _ = risk_score(r.frp, r.brightness_k, r.dist_facility_m, r.confidence, r.days_30d, r.land_class)
    scores.append(s)
    bands.append(band(s))
    classes.append(classify_rule(r.dist_facility_m, r.days_30d, r.frp, r.land_class))

out = pd.DataFrame({"id": df["id"], "risk_score": scores, "risk_band": bands, "rule_class": classes})
out.to_sql("score_stage", engine, if_exists="replace", index=False, chunksize=5000)

with engine.begin() as c:
    c.execute(text("""
        UPDATE hotspots h SET risk_score = s.risk_score, risk_band = s.risk_band, rule_class = s.rule_class
        FROM score_stage s WHERE h.id = s.id
    """))
    c.execute(text("DROP TABLE score_stage"))
    for r in c.execute(text("SELECT rule_class, count(*) FROM hotspots GROUP BY 1 ORDER BY 2 DESC")):
        print(r[0], r[1])
    for r in c.execute(text("SELECT risk_band, count(*) FROM hotspots GROUP BY 1 ORDER BY 2 DESC")):
        print(r[0], r[1])