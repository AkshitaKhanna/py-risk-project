import json
import os
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import LabelEncoder
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

DATA_PATH = "data/gold/gold_labelled.csv"
ARTIFACT_DIR = "artifacts"
os.makedirs(ARTIFACT_DIR, exist_ok=True)

df = pd.read_csv(DATA_PATH)
df["true_label"] = df["true_label"].str.strip().str.lower()

# 1. Domain Feature Engineering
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

# Spatial features
if "latitude" in df.columns and "longitude" in df.columns:
    X["latitude"] = pd.to_numeric(df["latitude"], errors="coerce").fillna(0.0)
    X["longitude"] = pd.to_numeric(df["longitude"], errors="coerce").fillna(0.0)

# Persistence & intensity interactions
X["frp_per_day"] = X["frp"] / (X["days_30d"] + 1.0)
X["is_persistent"] = (X["days_30d"] >= 5).astype(int)

# Temporal features (Day vs Night & Month)
if "acq_ts" in df.columns:
    ts = pd.to_datetime(df["acq_ts"], errors="coerce")
    X["hour"] = ts.dt.hour.fillna(12).astype(int)
    # India is UTC+5:30; UTC 13:00-01:00 is roughly night/evening in IST
    X["is_night"] = ((X["hour"] >= 13) | (X["hour"] <= 1)).astype(int)
    X["month"] = ts.dt.month.fillna(0).astype(int)
elif "acq_date" in df.columns:
    X["month"] = pd.to_datetime(df["acq_date"], errors="coerce").dt.month.fillna(0).astype(int)

# Facility name signal (crucial for separating Solar Parks from Power Plants)
if "facility" in df.columns:
    fac = df["facility"].fillna("").str.lower()
    X["is_solar"] = fac.str.contains("solar|pv|photovoltaic", regex=True).astype(int)
    X["is_industrial_kw"] = fac.str.contains("refin|steel|cement|kiln|plant|coal|port|terminal|factory|chem", regex=True).astype(int)

# Facility type one-hot
if "ftype" in df.columns:
    ftype_dummies = pd.get_dummies(df["ftype"].fillna("none"), prefix="ftype").astype(int)
    X = pd.concat([X, ftype_dummies], axis=1)

le = LabelEncoder()
y = le.fit_transform(df["true_label"])
class_names = list(le.classes_)

# 2. Compare Regularized Models on 5-Fold Stratified CV
candidates = {
    "XGBoost (Regularized)": lambda: XGBClassifier(
        n_estimators=100,
        max_depth=3,
        learning_rate=0.05,
        min_child_weight=3,
        subsample=0.8,
        colsample_bytree=0.8,
        reg_lambda=3.0,
        random_state=42,
        eval_metric="mlogloss",
    ),
    "RandomForest": lambda: RandomForestClassifier(
        n_estimators=200,
        max_depth=6,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
    ),
    "ExtraTrees": lambda: ExtraTreesClassifier(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=42,
    ),
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
best_name, best_f1, best_oof = None, -1.0, None

print("=== MODEL COMPARISON (5-FOLD STRATIFIED CV) ===")
for name, builder in candidates.items():
    oof = np.zeros_like(y)
    for tr_idx, val_idx in cv.split(X, y):
        model = builder()
        if "XGBoost" in name:
            sw = compute_sample_weight("balanced", y[tr_idx])
            model.fit(X.iloc[tr_idx], y[tr_idx], sample_weight=sw)
        else:
            model.fit(X.iloc[tr_idx], y[tr_idx])
        oof[val_idx] = model.predict(X.iloc[val_idx])

    acc = accuracy_score(y, oof)
    mf1 = f1_score(y, oof, average="macro")
    wf1 = f1_score(y, oof, average="weighted")
    print(f"{name:22s} | Accuracy: {acc:.4f} | Macro F1: {mf1:.4f} | Weighted F1: {wf1:.4f}")
    if mf1 > best_f1:
        best_name, best_f1, best_oof = name, mf1, oof

print(f"\n>>> BEST MODEL: {best_name}")
print(classification_report(y, best_oof, target_names=class_names, digits=4))
print("Confusion Matrix (rows=true, cols=pred):")
print(pd.DataFrame(confusion_matrix(y, best_oof), index=class_names, columns=class_names))

# 3. Fit Best Model on Full Dataset & Save
final_model = candidates[best_name]()
if "XGBoost" in best_name:
    final_model.fit(X, y, sample_weight=compute_sample_weight("balanced", y))
else:
    final_model.fit(X, y)

joblib.dump(final_model, os.path.join(ARTIFACT_DIR, "best_model.joblib"))
joblib.dump(le, os.path.join(ARTIFACT_DIR, "label_encoder.joblib"))
with open(os.path.join(ARTIFACT_DIR, "feature_cols.json"), "w") as f:
    json.dump(list(X.columns), f, indent=2)

metrics = {
    "best_model": best_name,
    "n_samples": int(len(df)),
    "accuracy": round(float(accuracy_score(y, best_oof)), 4),
    "macro_f1": round(float(f1_score(y, best_oof, average="macro")), 4),
    "weighted_f1": round(float(f1_score(y, best_oof, average="weighted")), 4),
    "classes": class_names,
}
with open(os.path.join(ARTIFACT_DIR, "metrics.json"), "w") as f:
    json.dump(metrics, f, indent=2)

# 4. SHAP Feature Importance Chart
explainer = shap.TreeExplainer(final_model)
shap_values = explainer.shap_values(X)
if isinstance(shap_values, list):
    mean_abs_shap = np.mean([np.abs(sv).mean(axis=0) for sv in shap_values], axis=0)
elif shap_values.ndim == 3:
    mean_abs_shap = np.abs(shap_values).mean(axis=(0, 2))
else:
    mean_abs_shap = np.abs(shap_values).mean(axis=0)

shap_imp = pd.Series(mean_abs_shap, index=X.columns).sort_values(ascending=False)
print("\n=== TOP 8 SHAP FEATURES ===")
print(shap_imp.head(8).round(4))

plt.figure(figsize=(8, 5))
shap_imp.head(8).sort_values().plot(kind="barh", color="#1E3A8A")
plt.title(f"PYRISK — Top SHAP Feature Importances ({best_name})")
plt.xlabel("Mean |SHAP value| (impact on model output)")
plt.tight_layout()
plt.savefig(os.path.join(ARTIFACT_DIR, "shap_summary.png"), dpi=200)
plt.close()
print(f"\nSaved best model, metrics, and SHAP chart to '{ARTIFACT_DIR}/'.")