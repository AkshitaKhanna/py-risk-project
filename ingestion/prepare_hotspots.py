import glob
from pathlib import Path
import pandas as pd

SAT = {"N20": "NOAA-20", "N21": "NOAA-21", "SNPP": "S-NPP"}

frames = []
for f in sorted(glob.glob("data/raw/firms/*.csv")):
    d = pd.read_csv(f)
    d["is_nrt"] = "nrt" in Path(f).name
    frames.append(d)
df = pd.concat(frames, ignore_index=True)
print("raw rows:", len(df))

t = df["acq_time"].astype(int)
df["acq_ts"] = (
    pd.to_datetime(df["acq_date"])
    + pd.to_timedelta(t // 100, unit="h")
    + pd.to_timedelta(t % 100, unit="m")
)

df["satellite"] = df["satellite"].map(SAT)
df["confidence"] = df["confidence"].map({"l": 0, "n": 1, "h": 2})
df["is_night"] = (df["daynight"] == "N").astype(int)
df = df.rename(columns={"brightness": "brightness_k", "bright_t31": "brightness_t31", "type": "firms_type"})
df = df.drop(columns=["instrument", "daynight", "acq_time","version"])

df["_clat"] = (df["latitude"] / 0.005).round().astype(int)
df["_clon"] = (df["longitude"] / 0.005).round().astype(int)
df["_hour"] = df["acq_ts"].dt.floor("h")
df = df.sort_values(["confidence", "frp"], ascending=False)
before = len(df)
df = df.drop_duplicates(subset=["_clat", "_clon", "_hour"], keep="first")
print("cross-satellite duplicates removed:", before - len(df))
df = df.drop(columns=["_clat", "_clon", "_hour"]).sort_values("acq_ts").reset_index(drop=True)

Path("data/interim").mkdir(parents=True, exist_ok=True)
df.to_parquet("data/interim/hotspots_clean.parquet", index=False)
print("clean rows:", len(df))
print(df.isna().sum())
print(df.head(3).to_string())