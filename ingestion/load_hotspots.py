import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
from sqlalchemy import text
from configs.db import get_engine

df = pd.read_parquet("data/interim/hotspots_clean.parquet")
df["acq_ts"] = pd.to_datetime(df["acq_ts"]).dt.tz_localize("UTC")
df["source"] = df["is_nrt"].map({True: "VIIRS_NRT", False: "VIIRS_ARCHIVE"})

cols = ["source", "satellite", "acq_ts", "latitude", "longitude", "brightness_k",
        "frp", "confidence", "is_night", "scan", "track", "firms_type", "is_nrt"]

engine = get_engine()
df[cols].to_sql("hotspots_stage", engine, if_exists="replace", index=False,
                chunksize=5000, method="multi")

sql = """
INSERT INTO hotspots (source, satellite, acq_ts, latitude, longitude, brightness_k,
                      frp, confidence, daynight, scan, track, geom, geom_utm,
                      cell_id, firms_type, is_nrt)
SELECT source, satellite, acq_ts, latitude, longitude, brightness_k, frp,
       confidence::smallint, is_night::smallint, scan, track, g, u,
       floor(ST_X(u) / 2000)::int || '_' || floor(ST_Y(u) / 2000)::int,
       firms_type::smallint, is_nrt
FROM (
  SELECT *,
         ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) AS g,
         ST_Transform(ST_SetSRID(ST_MakePoint(longitude, latitude), 4326), 32643) AS u
  FROM hotspots_stage
) s
ON CONFLICT DO NOTHING;
"""
with engine.begin() as c:
    c.execute(text(sql))
    c.execute(text("DROP TABLE hotspots_stage"))
    print("rows in hotspots:", c.execute(text("SELECT count(*) FROM hotspots")).scalar())