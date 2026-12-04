import os
import folium
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium

st.set_page_config(page_title="PyRisk GIS Intelligence", layout="wide")
st.title("PyRisk — Geospatial Fire Risk Intelligence Dashboard")

try:
    API_URL = st.secrets["API_URL"].rstrip("/")
except Exception:
    API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

# Sidebar Filters
st.sidebar.header("Risk Filters")
selected_bands = st.sidebar.multiselect(
    "Risk Category",
    options=["Critical", "Elevated", "Watch", "Routine"],
    default=["Critical", "Elevated", "Watch", "Routine"],
)
max_dist = st.sidebar.slider("Max Distance to Facility (meters)", 500, 10000, 5000, step=500)
show_facilities = st.sidebar.checkbox("Show Industrial Facilities", value=True)

# Fetch Data from FastAPI
try:
    with st.spinner("Loading live hotspot intelligence (first load may take ~45s if API is waking up)..."):
        summary = requests.get(f"{API_URL}/summary", timeout=60).json()
        hotspots = requests.get(f"{API_URL}/hotspots?limit=500", timeout=60).json()
        facilities = requests.get(f"{API_URL}/facilities?limit=300", timeout=60).json()
except Exception as e:
    st.error(f"Could not connect to FastAPI backend at {API_URL}. ({e})")
    st.stop()

# Extract counts from /summary response structure
band_counts = {item["name"]: item["n"] for item in summary.get("by_band", []) if item.get("name")}
total_count = summary.get("latest", {}).get("total", len(hotspots))

# Top KPI Cards
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Hotspots", f"{total_count:,}")
col2.metric("Critical Alerts", f"{band_counts.get('Critical', 0):,}")
col3.metric("Elevated Alerts", f"{band_counts.get('Elevated', 0):,}")
col4.metric("Watch Alerts", f"{band_counts.get('Watch', 0):,}")

df = pd.DataFrame(hotspots)
if not df.empty and "risk_band" in df.columns:
    df = df[df["risk_band"].isin(selected_bands)]
    if "dist_facility_m" in df.columns:
        df = df[(df["dist_facility_m"].isna()) | (df["dist_facility_m"] <= max_dist)]

# Interactive Folium Map with Free OpenStreetMap + Esri Satellite Tiles
center_lat = df["latitude"].mean() if not df.empty else 21.8
center_lon = df["longitude"].mean() if not df.empty else 71.5
m = folium.Map(location=[center_lat, center_lon], zoom_start=7, tiles="OpenStreetMap")

# Add Satellite View toggle layer
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri",
    name="Satellite View",
    overlay=False,
    control=True,
).add_to(m)

# Plot Industrial Facilities first so hotspot circles sit clearly on top
if show_facilities:
    for fac in facilities:
        if "latitude" in fac and "longitude" in fac:
            folium.Marker(
                location=[fac["latitude"], fac["longitude"]],
                icon=folium.Icon(color="black", icon="industry", prefix="fa"),
                popup=f"<b>{fac.get('name') or 'Industrial Facility'}</b><br>Type: {fac.get('ftype', 'N/A')}",
            ).add_to(m)

COLOR_MAP = {"Critical": "red", "Elevated": "orange", "Watch": "blue", "Routine": "green"}

for _, row in df.iterrows():
    color = COLOR_MAP.get(row.get("risk_band", "Routine"), "gray")
    score = row.get("risk_score") or 0
    dist_val = f"{row['dist_facility_m']:.0f} m" if pd.notna(row.get("dist_facility_m")) else "N/A"
    popup_html = (
        f"<b>Risk:</b> {row.get('risk_band')} ({score:.1f})<br>"
        f"<b>FRP:</b> {row.get('frp')} MW<br>"
        f"<b>Nearest Facility:</b> {dist_val}<br>"
        f"<b>Rule Class:</b> {row.get('rule_class', 'N/A')}<br>"
        f"<b>ML Class:</b> {row.get('ml_pred_label') or 'Pending'}<br>"
        f"<b>Top Factor:</b> {row.get('shap_top_feature') or 'N/A'}"
    )
    folium.CircleMarker(
        location=[row["latitude"], row["longitude"]],
        radius=6,
        color=color,
        fill=True,
        fill_color=color,
        fill_opacity=0.85,
        popup=folium.Popup(popup_html, max_width=250),
    ).add_to(m)

folium.LayerControl().add_to(m)
st_folium(m, width=1300, height=550)

st.subheader("Filtered Hotspot Records")
st.dataframe(df, use_container_width=True)