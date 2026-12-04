import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import requests
from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from api.schemas import HotspotOut, SummaryOut
from configs.db import get_engine

app = FastAPI(title="Pyrisk API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
engine = get_engine()

GUJARAT_BBOX = "68.1,20.1,74.5,24.7"


def rows(q, params=None):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(q), params or {}).mappings().all()]


def _confidence_to_smallint(conf_str: str) -> int | None:
    c = (conf_str or "").strip().lower()
    if not c:
        return None
    mapping = {
        "l": 30,
        "low": 30,
        "n": 50,
        "nominal": 50,
        "m": 50,
        "medium": 50,
        "h": 90,
        "high": 90,
    }
    if c in mapping:
        return mapping[c]
    try:
        return int(float(c))
    except ValueError:
        return None


def _simple_risk_and_rule(frp: float, confidence_str: str, dist_m: float | None):
    conf = (confidence_str or "").strip().lower()
    near_facility = dist_m is not None and dist_m <= 5000

    if frp >= 50 or (conf in ("h", "high") and near_facility):
        return "Critical", min(0.99, round(0.75 + frp / 400.0, 4)), "HIGH_FRP_OR_NEAR_FACILITY"
    if frp >= 15 or conf in ("n", "nominal") or near_facility:
        return "Elevated", min(0.85, round(0.50 + frp / 120.0, 4)), "MODERATE_THERMAL_ALERT"
    if frp >= 5:
        return "Watch", 0.40, "LOW_FRP_DETECTION"
    return "Routine", 0.20, "BASELINE_DETECTION"


def _nearest_facility(conn, lat: float, lon: float):
    q = text("""
        SELECT id, ST_Distance(
            geom::geography,
            ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography
        ) AS dist_m
        FROM facilities
        WHERE geom IS NOT NULL
        ORDER BY geom <-> ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)
        LIMIT 1
    """)
    row = conn.execute(q, {"lat": lat, "lon": lon}).mappings().first()
    if not row:
        return None, None
    return row["id"], float(row["dist_m"]) if row["dist_m"] is not None else None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/hotspots", response_model=list[HotspotOut])
def hotspots(
    limit: int = Query(500, le=5000),
    days: int = 30,
    rule_class: str | None = None,
    risk_band: str | None = None,
    min_score: float = 0,
):
    q = """
        SELECT id, latitude, longitude, acq_ts, satellite, frp, brightness_k, confidence,
               dist_facility_m, facility_id, days_30d, rule_class, risk_score, risk_band,
               ml_pred_label, ml_risk_prob, shap_top_feature
        FROM hotspots
        WHERE acq_ts > (SELECT max(acq_ts) FROM hotspots) - make_interval(days => :d)
          AND risk_score >= :m
          AND (CAST(:rc AS TEXT) IS NULL OR rule_class = :rc)
          AND (CAST(:rb AS TEXT) IS NULL OR risk_band = :rb)
        ORDER BY risk_score DESC LIMIT :l
    """
    return rows(q, {"d": days, "l": limit, "m": min_score, "rc": rule_class, "rb": risk_band})


@app.get("/facilities")
def facilities(limit: int = Query(1000, le=5000)):
    q = """
        SELECT f.id, f.name, f.ftype, ST_Y(f.geom) AS latitude, ST_X(f.geom) AS longitude,
               max(h.risk_score) AS max_risk, count(h.id) AS hotspot_count
        FROM facilities f
        LEFT JOIN hotspots h ON h.facility_id = f.id
         AND h.acq_ts > (SELECT max(acq_ts) FROM hotspots) - interval '30 days'
        GROUP BY f.id ORDER BY max_risk DESC NULLS LAST LIMIT :l
    """
    return rows(q, {"l": limit})


@app.get("/facilities/{fid}/risk")
def facility_risk(fid: int):
    q = """
        SELECT date_trunc('day', acq_ts)::date AS day, max(risk_score) AS max_risk, count(*) AS hotspots
        FROM hotspots WHERE facility_id = :f GROUP BY 1 ORDER BY 1 DESC LIMIT 30
    """
    return rows(q, {"f": fid})


@app.get("/alerts")
def alerts(limit: int = Query(50, le=500)):
    q = """
        SELECT h.id, h.acq_ts, h.latitude, h.longitude, h.risk_score, h.risk_band,
               h.rule_class, f.name AS facility
        FROM hotspots h LEFT JOIN facilities f ON f.id = h.facility_id
        WHERE h.risk_band IN ('Critical', 'Elevated')
        ORDER BY h.acq_ts DESC, h.risk_score DESC LIMIT :l
    """
    return rows(q, {"l": limit})


@app.get("/summary", response_model=SummaryOut)
def summary():
    return {
        "by_class": rows("SELECT rule_class AS name, count(*) AS n FROM hotspots GROUP BY 1 ORDER BY 2 DESC"),
        "by_band": rows("SELECT risk_band AS name, count(*) AS n FROM hotspots GROUP BY 1 ORDER BY 2 DESC"),
        "latest": rows("SELECT max(acq_ts) AS latest, count(*) AS total FROM hotspots")[0],
    }


@app.post("/sync/firms")
def sync_firms(
    days: int = Query(1, ge=1, le=5),
    source: str = Query("VIIRS_SNPP_NRT"),
    x_sync_key: str | None = Header(default=None),
):
    expected_sync_key = os.getenv("SYNC_API_KEY")
    if expected_sync_key and x_sync_key != expected_sync_key:
        raise HTTPException(status_code=401, detail="Invalid X-Sync-Key")

    map_key = os.getenv("FIRMS_MAP_KEY")
    if not map_key:
        raise HTTPException(status_code=500, detail="FIRMS_MAP_KEY is not set")

    url = (
        f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/"
        f"{map_key}/{source}/{GUJARAT_BBOX}/{days}"
    )

    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Failed to fetch NASA FIRMS data: {exc}")

    text_body = resp.text.strip()
    if not text_body or text_body.lower().startswith("invalid"):
        return {"status": "ok", "fetched": 0, "inserted": 0, "skipped": 0}

    df = pd.read_csv(io.StringIO(text_body))
    if df.empty or "latitude" not in df.columns or "longitude" not in df.columns:
        return {"status": "ok", "fetched": 0, "inserted": 0, "skipped": 0}

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"])

    df["frp"] = pd.to_numeric(df.get("frp"), errors="coerce").fillna(0.0)
    bright_col = (
        "bright_ti4"
        if "bright_ti4" in df.columns
        else ("brightness" if "brightness" in df.columns else None)
    )
    df["brightness_k"] = pd.to_numeric(df[bright_col], errors="coerce") if bright_col else None

    if "acq_date" in df.columns:
        acq_time_series = (
            df["acq_time"]
            if "acq_time" in df.columns
            else pd.Series(["0000"] * len(df), index=df.index)
        )
        acq_time_str = acq_time_series.fillna("0000").astype(str).str.zfill(4)
        df["acq_ts"] = pd.to_datetime(
            df["acq_date"].astype(str)
            + " "
            + acq_time_str.str[:2]
            + ":"
            + acq_time_str.str[2:4],
            errors="coerce",
        )
    else:
        df["acq_ts"] = pd.NaT

    inserted = 0
    skipped = 0

    insert_q = text("""
        INSERT INTO hotspots (
            source, latitude, longitude, geom, geom_utm, acq_ts, satellite, frp, brightness_k,
            confidence, dist_facility_m, facility_id, days_30d, rule_class, risk_score, risk_band,
            ml_pred_label, ml_risk_prob, shap_top_feature
        )
        SELECT
            :source,
            :latitude,
            :longitude,
            ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326),
            ST_Transform(ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326), 32643),
            CAST(:acq_ts AS timestamp),
            :satellite,
            :frp,
            :brightness_k,
            :confidence,
            :dist_facility_m,
            :facility_id,
            :days_30d,
            :rule_class,
            :risk_score,
            :risk_band,
            :ml_pred_label,
            :ml_risk_prob,
            :shap_top_feature
        WHERE NOT EXISTS (
            SELECT 1
            FROM hotspots h
            WHERE ABS(h.latitude - :latitude) < 0.0001
              AND ABS(h.longitude - :longitude) < 0.0001
              AND (
                  (h.acq_ts IS NULL AND CAST(:acq_ts AS timestamp) IS NULL)
                  OR h.acq_ts = CAST(:acq_ts AS timestamp)
              )
        )
    """)

    with engine.begin() as conn:
        for _, r in df.iterrows():
            lat = float(r["latitude"])
            lon = float(r["longitude"])
            acq_ts = None if pd.isna(r["acq_ts"]) else r["acq_ts"].to_pydatetime()
            frp = float(r["frp"])
            raw_conf = "" if pd.isna(r.get("confidence")) else str(r.get("confidence")).strip()
            conf_db = _confidence_to_smallint(raw_conf)
            sat_val = str(source) if pd.isna(r.get("satellite")) else str(r.get("satellite"))
            bright_val = (
                None
                if bright_col is None or pd.isna(r["brightness_k"])
                else float(r["brightness_k"])
            )

            fac_id, dist_m = _nearest_facility(conn, lat, lon)
            risk_band, risk_score, rule_class = _simple_risk_and_rule(frp, raw_conf, dist_m)

            res = conn.execute(
                insert_q,
                {
                    "source": str(source),
                    "latitude": lat,
                    "longitude": lon,
                    "acq_ts": acq_ts,
                    "satellite": sat_val,
                    "frp": frp,
                    "brightness_k": bright_val,
                    "confidence": conf_db,
                    "dist_facility_m": dist_m,
                    "facility_id": fac_id,
                    "days_30d": int(days),
                    "rule_class": rule_class,
                    "risk_score": float(risk_score),
                    "risk_band": risk_band,
                    "ml_pred_label": risk_band,
                    "ml_risk_prob": float(risk_score),
                    "shap_top_feature": "frp" if frp >= 15 else "dist_facility_m",
                },
            )
            if res.rowcount and res.rowcount > 0:
                inserted += 1
            else:
                skipped += 1

    return {
        "status": "ok",
        "source": source,
        "days": days,
        "fetched": int(len(df)),
        "inserted": inserted,
        "skipped": skipped,
    }