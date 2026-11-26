import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import geopandas as gpd
from sqlalchemy import text
from configs.db import get_engine


def ftype(r):
    if r.get("industrial") == "refinery":
        return "refinery"
    if r.get("power") == "plant":
        return "power_plant"
    m = r.get("man_made")
    if m in ("works", "storage_tank", "petroleum_well", "chimney"):
        return m
    return "industrial_zone"


parts = []
for f in sorted(Path("data/raw/osm/tiles").glob("*.parquet")):
    try:
        g = gpd.read_parquet(f)
    except Exception:
        continue
    if len(g):
        parts.append(g)

rows = []
if parts:
    osm = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs="EPSG:4326")
    osm = osm.drop_duplicates(subset=["element", "id"])
    osm["ftype"] = osm.apply(ftype, axis=1)
    if "name" not in osm.columns:
        osm["name"] = None
    osm["osm_key"] = osm["element"].astype(str) + "/" + osm["id"].astype(str)
    proj = osm.to_crs(32643)
    osm["area_m2"] = proj.geometry.area
    osm["geometry"] = proj.geometry.centroid.to_crs(4326)
    rows.append(osm[["osm_key", "name", "ftype", "area_m2", "geometry"]])

seed = gpd.read_file("data/raw/osm/facilities_seed.gpkg")
seed = seed.rename(columns={"osm_id": "osm_key"})
seed = seed[~seed["osm_key"].isin(["seed/0", "seed/2"])]
seed["area_m2"] = None
rows.append(seed[["osm_key", "name", "ftype", "area_m2", "geometry"]])

fac = pd.concat(rows, ignore_index=True)
fac["longitude"] = fac.geometry.x
fac["latitude"] = fac.geometry.y
fac = pd.DataFrame(fac.drop(columns="geometry"))
print("facilities to load:", len(fac))

engine = get_engine()
fac.to_sql("facilities_stage", engine, if_exists="replace", index=False, chunksize=2000)

sql = """
INSERT INTO facilities (osm_key, name, ftype, area_m2, geom, geom_utm)
SELECT osm_key, name, ftype, NULLIF(TRIM(area_m2::text), '')::double precision, g, ST_Transform(g, 32643)
FROM (SELECT *, ST_SetSRID(ST_MakePoint(longitude, latitude), 4326) AS g FROM facilities_stage) s
ON CONFLICT (osm_key) DO NOTHING;
"""
with engine.begin() as c:
    c.execute(text(sql))
    c.execute(text("DROP TABLE facilities_stage"))
    print("rows in facilities:", c.execute(text("SELECT count(*) FROM facilities")).scalar())
    for r in c.execute(text("SELECT ftype, count(*) FROM facilities GROUP BY ftype ORDER BY 2 DESC")):
        print(" ", r[0], r[1])