import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from configs.db import get_engine
from api.schemas import HotspotOut, SummaryOut

app = FastAPI(title="Pyrisk API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
engine = get_engine()


def rows(q, params=None):
    with engine.connect() as c:
        return [dict(r) for r in c.execute(text(q), params or {}).mappings().all()]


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