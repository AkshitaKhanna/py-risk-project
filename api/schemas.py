from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict


class HotspotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    latitude: float
    longitude: float
    acq_ts: datetime
    satellite: Optional[str] = None
    frp: float
    brightness_k: Optional[float] = None
    confidence: Optional[int] = None
    dist_facility_m: Optional[float] = None
    facility_id: Optional[int] = None
    days_30d: Optional[int] = None
    rule_class: Optional[str] = None
    risk_score: Optional[float] = None
    risk_band: Optional[str] = None
    ml_pred_label: Optional[str] = None
    ml_risk_prob: Optional[float] = None
    shap_top_feature: Optional[str] = None


class CountItem(BaseModel):
    name: Optional[str] = None
    n: int


class SummaryOut(BaseModel):
    by_class: list[CountItem]
    by_band: list[CountItem]
    latest: dict[str, Any]