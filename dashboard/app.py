import os
from datetime import datetime, timezone
import folium
from folium.plugins import MarkerCluster
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(
    page_title="PyRisk | Geospatial Fire Risk Intelligence",
    page_icon=":material/local_fire_department:",
    layout="wide",
    initial_sidebar_state="expanded",
)


def get_api_url() -> str:
    try:
        if "API_URL" in st.secrets:
            return str(st.secrets["API_URL"]).rstrip("/")
    except Exception:
        pass
    return os.getenv("API_URL", "https://pyrisk-api.onrender.com").rstrip("/")


def get_sync_key() -> str:
    try:
        if "SYNC_API_KEY" in st.secrets:
            return str(st.secrets["SYNC_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("SYNC_API_KEY", "").strip()


API_URL = get_api_url()
SYNC_API_KEY = get_sync_key()

RISK_COLORS = {
    "Critical": "#EF4444",
    "Elevated": "#F97316",
    "Watch": "#EAB308",
    "Routine": "#14B8A6",
}
RISK_ORDER = ["Critical", "Elevated", "Watch", "Routine"]

# --- Custom Command-Center Styling ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    .hero-banner {
        background: linear-gradient(135deg, #131C31 0%, #1E293B 100%);
        border: 1px solid #23304A;
        border-left: 5px solid #F97316;
        border-radius: 12px;
        padding: 1.1rem 1.4rem;
        margin-bottom: 1rem;
    }
    .hero-title {
        font-size: 1.65rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0;
        letter-spacing: -0.02em;
    }
    .hero-sub {
        color: #94A3B8;
        font-size: 0.92rem;
        margin-top: 0.25rem;
        margin-bottom: 0;
    }
    .alert-strip {
        background: rgba(239, 68, 68, 0.10);
        border: 1px solid rgba(239, 68, 68, 0.35);
        border-radius: 10px;
        padding: 0.75rem 1rem;
        margin-bottom: 1rem;
        color: #FECACA;
        font-size: 0.9rem;
    }
    .alert-card {
        background: #131C31;
        border: 1px solid #23304A;
        border-radius: 10px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
    }
    .badge {
        display: inline-block;
        padding: 0.15rem 0.55rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .mono {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.82rem;
        color: #CBD5E1;
    }
    [data-testid="stMetric"] {
        background-color: #131C31;
        border: 1px solid #23304A;
        border-radius: 12px;
        padding: 0.85rem 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# --- Cached API Fetchers ---
@st.cache_data(ttl=120, show_spinner=False)
def fetch_summary(base_url: str) -> dict:
    r = requests.get(f"{base_url}/summary", timeout=65)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=120, show_spinner=False)
def fetch_alerts(base_url: str, limit: int = 12) -> list[dict]:
    r = requests.get(f"{base_url}/alerts", params={"limit": limit}, timeout=65)
    r.raise_for_status()
    return r.json()


@st.cache_data(ttl=120, show_spinner=False)
def fetch_hotspots(
    base_url: str,
    limit: int = 2500,
    days: int = 365,
    min_score: float = 0.0,
) -> pd.DataFrame:
    r = requests.get(
        f"{base_url}/hotspots",
        params={"limit": limit, "days": days, "min_score": min_score},
        timeout=65,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if df.empty:
        return df
    df["risk_band"] = df["risk_band"].fillna("Routine").astype(str).str.title()
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce").fillna(0.0)
    return df.dropna(subset=["latitude", "longitude"])


@st.cache_data(ttl=300, show_spinner=False)
def fetch_facilities(base_url: str, limit: int = 500) -> pd.DataFrame:
    r = requests.get(f"{base_url}/facilities", params={"limit": limit}, timeout=65)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if df.empty:
        return df
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    return df.dropna(subset=["latitude", "longitude"])


def build_map(
    df: pd.DataFrame,
    facilities_df: pd.DataFrame,
    show_clusters: bool,
    show_facilities: bool,
) -> folium.Map:
    m = folium.Map(
        location=[22.3094, 71.1924],
        zoom_start=7,
        tiles="CartoDB dark_matter",
        control_scale=True,
    )
    folium.TileLayer("CartoDB positron", name="Light Map").add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri",
        name="Satellite Imagery",
    ).add_to(m)

    if show_facilities and not facilities_df.empty:
        fac_group = folium.FeatureGroup(name="Industrial Facilities")
        for _, f in facilities_df.iterrows():
            fname = f.get("name") or "Industrial Facility"
            ftype = f.get("ftype") or "Facility"
            folium.CircleMarker(
                location=[float(f["latitude"]), float(f["longitude"])],
                radius=5,
                color="#38BDF8",
                weight=1.5,
                fill=True,
                fill_color="#0284C7",
                fill_opacity=0.85,
                tooltip=f"Facility: {fname} ({ftype})",
            ).add_to(fac_group)
        fac_group.add_to(m)

    target_layer = (
        MarkerCluster(name="Thermal Hotspots").add_to(m)
        if show_clusters
        else folium.FeatureGroup(name="Thermal Hotspots").add_to(m)
    )

    for _, row in df.iterrows():
        band = row.get("risk_band", "Routine")
        color = RISK_COLORS.get(band, "#14B8A6")
        score = float(row.get("risk_score", 0.0))
        prob = row.get("ml_risk_prob")
        prob_txt = f"{float(prob):.2f}" if pd.notna(prob) else "N/A"
        top_feat = row.get("shap_top_feature") or "N/A"
        dist_m = row.get("dist_facility_m")
        dist_txt = f"{float(dist_m):,.0f} m" if pd.notna(dist_m) else "N/A"
        acq = str(row.get("acq_ts", ""))[:19].replace("T", " ")

        popup_html = f"""
        <div style="font-family:Inter,sans-serif;min-width:205px;color:#0F172A;">
            <div style="font-weight:700;font-size:13px;margin-bottom:4px;">
                Risk Band: <span style="color:{color};">{band}</span>
            </div>
            <div style="font-size:12px;line-height:1.45;">
                <b>Risk Score:</b> {score:.3f} (ML Prob: {prob_txt})<br>
                <b>SHAP Top Driver:</b> <code>{top_feat}</code><br>
                <b>Nearest Facility:</b> {dist_txt}<br>
                <b>Coords:</b> {row['latitude']:.4f}, {row['longitude']:.4f}<br>
                <b>Timestamp:</b> {acq}
            </div>
        </div>
        """
        folium.CircleMarker(
            location=[float(row["latitude"]), float(row["longitude"])],
            radius=7 if band == "Critical" else (5.5 if band == "Elevated" else 4.5),
            color=color,
            weight=1.5,
            fill=True,
            fill_color=color,
            fill_opacity=0.85,
            popup=folium.Popup(popup_html, max_width=270),
            tooltip=f"{band} | Score {score:.2f} | Driver: {top_feat}",
        ).add_to(target_layer)

    folium.LayerControl(collapsed=True).add_to(m)
    return m


# --- Header Banner ---
h_col1, h_col2 = st.columns([4, 1], vertical_alignment="center")
with h_col1:
    st.markdown(
        """
        <div class="hero-banner">
            <p class="hero-title">PyRisk — Geospatial Fire Risk & Industrial Proximity Intelligence</p>
            <p class="hero-sub">Satellite Thermal Hotspot Triage • PostGIS Spatial Analytics • Explainable ML Risk Scoring (Gujarat Focus)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
with h_col2:
    if st.button("Refresh Live Feed", icon=":material/refresh:", use_container_width=True):
        headers = {"x-sync-key": SYNC_API_KEY} if SYNC_API_KEY else {}
        with st.spinner("Syncing NASA FIRMS detections & refreshing feed..."):
            try:
                sync_resp = requests.post(
                    f"{API_URL}/sync/firms",
                    params={"days": 1, "source": "VIIRS_NOAA20_NRT"},
                    headers=headers,
                    timeout=65,
                )
                if sync_resp.status_code == 200:
                    st.session_state["last_sync_info"] = sync_resp.json()
                else:
                    st.session_state["last_sync_error"] = (
                        f"Live sync returned {sync_resp.status_code}: {sync_resp.text[:160]}"
                    )
            except requests.exceptions.RequestException as exc:
                st.session_state["last_sync_error"] = f"Live sync request failed: {exc}"
        st.cache_data.clear()
        st.rerun()

if "last_sync_info" in st.session_state:
    s_info = st.session_state.pop("last_sync_info")
    st.success(
        f"NASA FIRMS Sync ({s_info.get('source', 'VIIRS_NOAA20_NRT')}): "
        f"Fetched {s_info.get('fetched', 0)} • "
        f"Inserted {s_info.get('inserted', 0)} new • "
        f"Skipped {s_info.get('skipped', 0)} duplicates"
    )
elif "last_sync_error" in st.session_state:
    st.warning(st.session_state.pop("last_sync_error"))

# --- Sidebar Controls ---
with st.sidebar:
    st.header("Triage Controls")
    selected_bands = st.multiselect(
        "Risk Severity Band",
        options=RISK_ORDER,
        default=RISK_ORDER,
    )
    days_window = st.slider(
        "Lookback Window (Days from Latest Detection)",
        min_value=7,
        max_value=3650,
        value=365,
        step=7,
    )
    min_risk_score = st.slider(
        "Minimum Risk Score",
        min_value=0.0,
        max_value=1.0,
        value=0.0,
        step=0.05,
    )
    max_dist_m = st.slider(
        "Max Distance to Facility (meters)",
        min_value=500,
        max_value=50000,
        value=25000,
        step=500,
    )
    sample_limit = st.slider(
        "Max Hotspots Rendered",
        min_value=500,
        max_value=5000,
        value=2500,
        step=500,
    )
    st.divider()
    use_clustering = st.toggle("Cluster Nearby Hotspots", value=True)
    show_facilities = st.toggle("Show Industrial Facilities", value=True)
    st.divider()
    st.caption(f"Connected API: `{API_URL}`")

# --- Load Backend Data ---
try:
    summary_data = fetch_summary(API_URL)
    alerts_data = fetch_alerts(API_URL, limit=10)
    hotspots_df = fetch_hotspots(
        API_URL, limit=sample_limit, days=days_window, min_score=min_risk_score
    )
    facilities_df = fetch_facilities(API_URL, limit=500) if show_facilities else pd.DataFrame()
except requests.exceptions.RequestException as exc:
    st.error(
        f"Could not connect to FastAPI backend at `{API_URL}`. Free-tier Render instances take ~50s to wake up on first load.",
        icon=":material/cloud_off:",
    )
    st.caption(f"Technical details: {exc}")
    st.stop()
except ValueError as exc:
    st.error("Backend returned an unexpected payload.", icon=":material/error:")
    st.caption(f"Technical details: {exc}")
    st.stop()

# --- KPI Metrics from /summary ---
by_band_map = {
    str(item.get("name", "")).title(): int(item.get("n", 0))
    for item in summary_data.get("by_band", [])
}
latest_info = summary_data.get("latest", {})
total_indexed = int(latest_info.get("total", len(hotspots_df)))
latest_ts = str(latest_info.get("latest", "N/A"))[:19].replace("T", " ")

k1, team_col, k2, k3, k4 = st.columns([1, 1.35, 1, 1, 1])

with k1:
    st.metric("Total Indexed Hotspots", f"{total_indexed:,}", help=f"Latest record: {latest_ts}")

with team_col:
    st.markdown(
        """
        <div style="
            background-color: #131C31;
            border: 1px solid #23304A;
            border-radius: 12px;
            padding: 0.72rem 0.9rem;
            min-height: 82px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            gap: 0.25rem;
        ">
            <div style="font-size: 0.72rem; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.04em;">
                Project Team
            </div>
            <div style="font-size: 0.86rem; color: #F8FAFC; font-weight: 600; white-space: nowrap;">
                Akshita Khanna <span style="color: #94A3B8; font-weight: 400;">(2024A6R029)</span>
            </div>
            <div style="font-size: 0.86rem; color: #F8FAFC; font-weight: 600; white-space: nowrap;">
                Rohit Singh <span style="color: #94A3B8; font-weight: 400;">(2024A6R040)</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with k2:
    st.metric("Critical Alerts", f"{by_band_map.get('Critical', 0):,}")
with k3:
    st.metric("Elevated Alerts", f"{by_band_map.get('Elevated', 0):,}")
with k4:
    st.metric("Watch Alerts", f"{by_band_map.get('Watch', 0):,}")
# --- Top Priority Alert Banner ---
if alerts_data:
    top_a = alerts_data[0]
    top_fac = top_a.get("facility") or "Unassigned Industrial Zone"
    top_score = float(top_a.get("risk_score", 0.0))
    top_band = top_a.get("risk_band", "Critical")
    top_time = str(top_a.get("acq_ts", ""))[:19].replace("T", " ")
    st.markdown(
        f"""
        <div class="alert-strip">
            <b>PRIORITY ALERT ({top_band.upper()}):</b> Highest-severity thermal detection near
            <b>{top_fac}</b> • Risk Score <b>{top_score:.3f}</b> •
            Coords <span class="mono">({float(top_a['latitude']):.4f}, {float(top_a['longitude']):.4f})</span> •
            Detected <span class="mono">{top_time}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- Apply Local Sidebar Filters ---
filtered_df = hotspots_df.copy()
if not filtered_df.empty:
    filtered_df = filtered_df[filtered_df["risk_band"].isin(selected_bands)]
    if "dist_facility_m" in filtered_df.columns:
        filtered_df = filtered_df[
            filtered_df["dist_facility_m"].isna() | (filtered_df["dist_facility_m"] <= max_dist_m)
        ]

# --- Main Evaluator Tabs ---
tab_map, tab_ml, tab_data = st.tabs(
    ["Live Risk Map & Alert Triage", "ML & SHAP Explainability", "Hotspot & Facility Explorer"]
)

with tab_map:
    map_col, feed_col = st.columns([2.4, 1], gap="medium")

    with map_col:
        if filtered_df.empty:
            st.info("No hotspots match the current filter settings. Try widening the lookback window or distance slider.")
        else:
            fmap = build_map(
                filtered_df,
                facilities_df,
                show_clusters=use_clustering,
                show_facilities=show_facilities,
            )
            st_folium(
                fmap,
                use_container_width=True,
                height=540,
                returned_objects=[],
            )

    with feed_col:
        st.subheader("Active Priority Alerts")
        st.caption("Top Critical & Elevated detections from `/alerts`")
        if not alerts_data:
            st.info("No Critical or Elevated alerts returned.")
        else:
            for item in alerts_data[:6]:
                band = str(item.get("risk_band", "Critical")).title()
                badge_bg = RISK_COLORS.get(band, "#EF4444")
                fac_name = item.get("facility") or "Proximity Zone"
                r_score = float(item.get("risk_score", 0.0))
                r_rule = item.get("rule_class") or "ML_SCORED"
                ts = str(item.get("acq_ts", ""))[:16].replace("T", " ")
                st.markdown(
                    f"""
                    <div class="alert-card" style="border-left: 4px solid {badge_bg};">
                        <div style="display:flex;justify-content:space-between;align-items:center;">
                            <span class="badge" style="background:{badge_bg}22;color:{badge_bg};border:1px solid {badge_bg}66;">{band}</span>
                            <span class="mono">Score: {r_score:.3f}</span>
                        </div>
                        <div style="font-weight:600;color:#F8FAFC;margin-top:0.45rem;font-size:0.92rem;">{fac_name}</div>
                        <div class="mono" style="margin-top:0.2rem;">{float(item['latitude']):.4f}°N, {float(item['longitude']):.4f}°E</div>
                        <div style="color:#94A3B8;font-size:0.78rem;margin-top:0.25rem;">Rule: {r_rule} • {ts}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

with tab_ml:
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("Dataset Risk Band Distribution")
        st.caption("Full indexed breakdown across Neon PostGIS (`/summary`)")
        band_series = pd.Series(by_band_map).reindex(RISK_ORDER, fill_value=0)
        st.bar_chart(band_series, height=300, color="#F97316")

    with c2:
        st.subheader("Top SHAP Feature Drivers (Filtered)")
        st.caption("Primary feature explaining each hotspot's ML risk prediction")
        if not filtered_df.empty and "shap_top_feature" in filtered_df.columns:
            shap_counts = (
                filtered_df["shap_top_feature"]
                .dropna()
                .astype(str)
                .value_counts()
                .head(8)
            )
            if not shap_counts.empty:
                st.bar_chart(shap_counts, height=300, color="#38BDF8")
            else:
                st.info("No SHAP driver values present in the current slice.")
        else:
            st.info("Filter hotspots to inspect SHAP feature attribution counts.")

    st.divider()
    st.subheader("AI/ML & Geospatial Architecture Summary")
    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(
            "**1. Spatial PostGIS Pipeline**\n"
            "- Stores thermal satellite detections and industrial facility geometries in Neon PostGIS.\n"
            "- Computes spatial proximity (`dist_facility_m`) and 30-day rolling hotspot density (`days_30d`)."
        )
    with m2:
        st.markdown(
            "**2. Hybrid Rule + ML Risk Scoring**\n"
            "- Combines domain thresholds (`rule_class`) with supervised ML probability (`ml_risk_prob`).\n"
            "- Stratifies alerts into `Critical`, `Elevated`, `Watch`, and `Routine` for rapid triage."
        )
    with m3:
        st.markdown(
            "**3. Explainable AI (SHAP)**\n"
            "- Attaches per-hotspot `shap_top_feature` so evaluators and responders see *why* an alert was flagged.\n"
            "- Decoupled FastAPI (Render) + Streamlit Cloud architecture ensures responsive demos."
        )

with tab_data:
    st.subheader("Filtered Hotspot Telemetry & Predictions")
    if filtered_df.empty:
        st.info("No hotspot records match the current filter selection.")
    else:
        display_cols = [
            c
            for c in [
                "id",
                "acq_ts",
                "risk_band",
                "risk_score",
                "ml_pred_label",
                "ml_risk_prob",
                "shap_top_feature",
                "frp",
                "brightness_k",
                "dist_facility_m",
                "latitude",
                "longitude",
            ]
            if c in filtered_df.columns
        ]
        st.dataframe(filtered_df[display_cols], use_container_width=True, height=360)
        st.download_button(
            "Download Filtered Hotspots (CSV)",
            data=filtered_df[display_cols].to_csv(index=False).encode("utf-8"),
            file_name="pyrisk_filtered_hotspots.csv",
            mime="text/csv",
            icon=":material/download:",
        )