import time
from pathlib import Path
import numpy as np
import pandas as pd
import geopandas as gpd
import osmnx as ox

WEST, SOUTH, EAST, NORTH = 68.4, 19.3, 74.9, 24.2
STEP = 1.0
TAGS = {
    "landuse": "industrial",
    "man_made": ["works", "petroleum_well", "chimney", "storage_tank"],
    "power": "plant",
    "industrial": "refinery",
}

ox.settings.overpass_url = "https://overpass-api.de/api"
ox.settings.http_user_agent = "pyrisk-student-project/1.0 (college project)"
ox.settings.requests_timeout = 180
ox.settings.overpass_rate_limit = False
ox.settings.max_query_area_size = 2e10
ox.settings.use_cache = True

tile_dir = Path("data/raw/osm/tiles")
tile_dir.mkdir(parents=True, exist_ok=True)

xs = np.arange(WEST, EAST, STEP)
ys = np.arange(SOUTH, NORTH, STEP)

for x in xs:
    for y in ys:
        w, e = x, min(x + STEP, EAST)
        s, n = y, min(y + STEP, NORTH)
        f = tile_dir / f"tile_{w:.1f}_{s:.1f}.parquet"
        if f.exists():
            continue
        print(f"tile {w:.1f},{s:.1f},{e:.1f},{n:.1f}", flush=True)
        for attempt in range(3):
            try:
                g = ox.features_from_bbox(bbox=(w, s, e, n), tags=TAGS)
                g = g.reset_index()
                keep = [c for c in ["element", "id", "name", "landuse", "man_made", "power", "industrial", "geometry"] if c in g.columns]
                g[keep].to_parquet(f, index=False)
                print("  features:", len(g), flush=True)
                break
            except Exception as ex:
                if type(ex).__name__ == "InsufficientResponseError":
                    pd.DataFrame().to_parquet(f)
                    print("  no features", flush=True)
                    break
                print(f"  attempt {attempt + 1} failed: {type(ex).__name__}", flush=True)
                time.sleep(10)

print("download pass finished. Now run: python ingestion/load_facilities.py")