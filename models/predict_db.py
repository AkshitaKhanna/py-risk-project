import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import joblib
import numpy as np
import pandas as pd
import shap
from sqlalchemy import text
from configs.db import get_engine

ARTIFACT_DIR = Path("artifacts")
model = joblib.load(ARTIFACT_DIR / "best_model.joblib")
le = joblib.load(ARTIFACT_DIR / "label_encoder.joblib")
with open(ARTIFACT_DIR / "feature_cols.json") as f:
    feature_cols = json.load(f)

engine = get_engine()

print("Loading hotspots from PostGIS...")
query = """
    SELECT h.id, h.latitude, h.longitude, h.acq_ts, h.frp, h.brightness_k,
           h.confidence, h.dist_facility_m, h.days_30d,
           f.name AS facility, f.ftype
    FROM hotspots h
    LEFT JOIN facilities f ON h.facility_id = f.id
"""
df = pd.read_sql(query, engine)
print(f"Loaded {len(df):,} rows. Building features...")

# Build the exact same features used in models/train.py
X = pd.DataFrame(index=df.index)
X["frp"] = pd.to_numeric(df["frp"], errors="coerce").fillna(0.0)
X["log_frp"] = np.log1p(X["frp"].clip(lower=0))
X["brightness_k"] = pd.to_numeric(df["brightness_k"], errors="coerce").fillna(300.0)
X["confidence"] = pd.to_numeric(df["confidence"], errors="coerce").fillna(0.0)
X["days_30d"] = pd.to_numeric(df["days_30d"], errors="coerce").fillna(1.0)

dist = pd.to_numeric(df["dist_facility_m"], errors="coerce")
X["dist_facility_m"] = dist.fillna(50000.0)
X["log_dist_m"] = np.log1p(X["dist_facility_m"].clip(lower=0))
X["has_nearby_facility"] = (X["dist_facility_m"] < 2000.0).astype(int)

X["latitude"] = pd.to_numeric(df["latitude"], errors="coerce").fillna(0.0)
X["longitude"] = pd.to_numeric(df["longitude"], errors="coerce").fillna(0.0)
X["frp_per_day"] = X["frp"] / (X["days_30d"] + 1.0)
X["is_persistent"] = (X["days_30d"] >= 5).astype(int)

ts = pd.to_datetime(df["acq_ts"], errors="coerce")
X["hour"] = ts.dt.hour.fillna(12).astype(int)
X["is_night"] = ((X["hour"] >= 13) | (X["hour"] <= 1)).astype(int)
X["month"] = ts.dt.month.fillna(0).astype(int)

fac = df["facility"].fillna("").str.lower()
X["is_solar"] = fac.str.contains("solar|pv|photovoltaic", regex=True).astype(int)
X["is_industrial_kw"] = fac.str.contains(
    "refin|steel|cement|kiln|plant|coal|port|terminal|factory|chem", regex=True
).astype(int)

ftype_dummies = pd.get_dummies(df["ftype"].fillna("none"), prefix="ftype").astype(int)
X = pd.concat([X, ftype_dummies], axis=1)

# Align strictly to training feature columns
X = X.reindex(columns=feature_cols, fill_value=0)

print("Running XGBoost predictions & SHAP explanations...")
pred_idx = model.predict(X)
probs = model.predict_proba(X)
pred_labels = le.inverse_transform(pred_idx)

# Risk probability = 1 - P(false_positive)
classes = list(le.classes_)
if "false_positive" in classes:
    fp_idx = classes.index("false_positive")
    risk_probs = np.round(1.0 - probs[:, fp_idx], 4)
else:
    risk_probs = np.round(probs.max(axis=1), 4)

# Compute top SHAP feature per row in chunks
explainer = shap.TreeExplainer(model)
top_features = []
chunk_size = 10000
for start in range(0, len(X), chunk_size):
    end = min(start + chunk_size, len(X))
    sv = explainer.shap_values(X.iloc[start:end])
    if isinstance(sv, list):
        sv_arr = np.stack(sv, axis=-1)
    else:
        sv_arr = sv

    if sv_arr.ndim == 3:
        row_idx = np.arange(end - start)
        pred_sv = sv_arr[row_idx, :, pred_idx[start:end]]
    else:
        pred_sv = sv_arr

    top_idx = np.argmax(np.abs(pred_sv), axis=1)
    top_features.extend([feature_cols[j] for j in top_idx])
    print(f"  Explained {end:,} / {len(X):,} rows")

out = pd.DataFrame({
    "id": df["id"].values,
    "ml_pred_label": pred_labels,
    "ml_risk_prob": risk_probs,
    "shap_top_feature": top_features,
})

print("Bulk-updating PostGIS hotspots table...")
out.to_sql("_ml_preds_tmp", engine, if_exists="replace", index=False, method="multi", chunksize=5000)
with engine.begin() as conn:
    conn.execute(text("""
        UPDATE hotspots h
        SET ml_pred_label = t.ml_pred_label,
            ml_risk_prob = t.ml_risk_prob,
            shap_top_feature = t.shap_top_feature
        FROM _ml_preds_tmp t
        WHERE h.id = t.id
    """))
    conn.execute(text("DROP TABLE _ml_preds_tmp"))

print("\nDone! Class breakdown across all hotspots:")
print(out["ml_pred_label"].value_counts())