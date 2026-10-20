import pandas as pd, glob

df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob("data/raw/firms/*.csv"))])

print(df.satellite.value_counts(), "\n")
print(df.instrument.value_counts(), "\n")
print(df.confidence.value_counts().head(10), "\n")
print(df.type.value_counts(dropna=False), "\n")
print(df.daynight.value_counts(), "\n")
print(df.groupby(df.acq_date.str[:7]).size(), "\n")
print(df[["latitude", "longitude"]].agg(["min", "max"]), "\n")
print(df.head(3).to_string())