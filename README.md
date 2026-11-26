Here is the complete, copy-paste-ready **`README.md`** file with all four sections included (Project Overview, Tech Stack, Quickstart Commands, and the 6-route API Endpoints Table).

### 1. Copy & Paste into `README.md` (or run the PowerShell block below)

```markdown
# PyRisk — Geospatial Fire Risk Intelligence & Prediction System

## Project Overview
PyRisk is an end-to-end geospatial fire-risk intelligence platform that combines NASA VIIRS satellite thermal hotspot detections (NOAA-20, NOAA-21, and Suomi-NPP) with OpenStreetMap industrial facility footprints in a PostgreSQL/PostGIS database. It performs automated spatial enrichment (proximity to industrial sites and 30-day temporal persistence), assigns multi-factor risk scores and categories (`Routine`, `Watch`, `Elevated`, `Critical`), trains explainable machine learning models (XGBoost with Optuna tuning and SHAP attributions) to distinguish industrial flares from wildfires and agricultural burns, and serves real-time insights through a FastAPI backend and an interactive Streamlit GIS dashboard.

## Tech Stack
* **Database & Spatial Engine:** PostgreSQL, PostGIS, SQLAlchemy, GeoAlchemy2
* **Data Ingestion & Geospatial Processing:** Python, Pandas, GeoPandas, Shapely, OSMnx
* **Machine Learning & Experiment Tracking:** XGBoost, Scikit-learn, Optuna, SHAP, MLflow
* **Backend API:** FastAPI, Uvicorn, Pydantic
* **Frontend GIS Dashboard:** Streamlit, Folium (`streamlit-folium`)
* **Infrastructure & Testing:** Docker Compose, Pytest

## Quickstart Commands

1. **Clone & Configure Environment Variables**
   ```powershell
   Copy-Item .env.example .env
   pip install -r requirements.txt

```

2. **Start PostGIS Container & Apply Database Migrations**
```powershell
docker-compose up -d
Get-Content db/migrations/001_init.sql | docker exec -i pyrisk-db psql -U pyrisk -d pyrisk
Get-Content db/migrations/002_ml_columns.sql | docker exec -i pyrisk-db psql -U pyrisk -d pyrisk

```


*(Replace `pyrisk-db` / `-U pyrisk -d pyrisk` if your `docker-compose.yml` or `.env` uses different container or database names.)*
3. **Run Data Ingestion & Spatial Scoring Pipeline**
```powershell
python ingestion/prepare_hotspots.py
python ingestion/load_hotspots.py
python ingestion/load_facilities.py
python pipeline.py

```


4. **Start the FastAPI Backend & Streamlit GIS Dashboard**
* **Terminal 1 (API Server — Docs at `http://127.0.0.1:8000/docs`):**



```powershell
uvicorn api.main:app --reload --port 8000

```

* **Terminal 2 (Interactive Dashboard — Opens at `http://localhost:8501`):**

```powershell
streamlit run dashboard/app.py

```

5. **Run Automated Tests**
```powershell
pytest -v

```



## API Endpoints

| Method | Endpoint | Description | Key Query / Path Parameters |
| --- | --- | --- | --- |
| `GET` | `/health` | Health check confirming the FastAPI service is running. | None |
| `GET` | `/hotspots` | Returns recent spatially enriched hotspots with risk scores, bands, and ML predictions. | `limit` (default `500`), `days` (default `30`), `rule_class`, `risk_band`, `min_score` |
| `GET` | `/facilities` | Lists industrial facilities with coordinates, max recent risk score, and hotspot counts. | `limit` (default `1000`, max `5000`) |
| `GET` | `/facilities/{fid}/risk` | Returns daily aggregated hotspot counts and peak risk scores for a specific facility (last 30 days). | `fid` (required integer facility ID in path) |
| `GET` | `/alerts` | Fetches recent `Critical` and `Elevated` hotspots joined with nearby facility names. | `limit` (default `50`, max `500`) |
| `GET` | `/summary` | Returns overall hotspot counts grouped by `rule_class` and `risk_band`, plus latest timestamp and total count. | None |

```

---

### 2. Create `README.md` Directly from PowerShell
If you want to write it straight to `C:\dev\py-risk-project\README.md` from your terminal without manually creating the file, run:

```powershell
@'
# PyRisk — Geospatial Fire Risk Intelligence & Prediction System

## Project Overview
PyRisk is an end-to-end geospatial fire-risk intelligence platform that combines NASA VIIRS satellite thermal hotspot detections (NOAA-20, NOAA-21, and Suomi-NPP) with OpenStreetMap industrial facility footprints in a PostgreSQL/PostGIS database. It performs automated spatial enrichment (proximity to industrial sites and 30-day temporal persistence), assigns multi-factor risk scores and categories (`Routine`, `Watch`, `Elevated`, `Critical`), trains explainable machine learning models (XGBoost with Optuna tuning and SHAP attributions) to distinguish industrial flares from wildfires and agricultural burns, and serves real-time insights through a FastAPI backend and an interactive Streamlit GIS dashboard.

## Tech Stack
* **Database & Spatial Engine:** PostgreSQL, PostGIS, SQLAlchemy, GeoAlchemy2
* **Data Ingestion & Geospatial Processing:** Python, Pandas, GeoPandas, Shapely, OSMnx
* **Machine Learning & Experiment Tracking:** XGBoost, Scikit-learn, Optuna, SHAP, MLflow
* **Backend API:** FastAPI, Uvicorn, Pydantic
* **Frontend GIS Dashboard:** Streamlit, Folium (`streamlit-folium`)
* **Infrastructure & Testing:** Docker Compose, Pytest

## Quickstart Commands

1. **Clone & Configure Environment Variables**
   ```powershell
   Copy-Item .env.example .env
   pip install -r requirements.txt

```

2. **Start PostGIS Container & Apply Database Migrations**
```powershell
docker-compose up -d
Get-Content db/migrations/001_init.sql | docker exec -i pyrisk-db psql -U pyrisk -d pyrisk
Get-Content db/migrations/002_ml_columns.sql | docker exec -i pyrisk-db psql -U pyrisk -d pyrisk

```


3. **Run Data Ingestion & Spatial Scoring Pipeline**
```powershell
python ingestion/prepare_hotspots.py
python ingestion/load_hotspots.py
python ingestion/load_facilities.py
python pipeline.py

```


4. **Start the FastAPI Backend & Streamlit GIS Dashboard**
* **Terminal 1 (API Server — Docs at `http://127.0.0.1:8000/docs`):**



```powershell
uvicorn api.main:app --reload --port 8000

```

* **Terminal 2 (Interactive Dashboard — Opens at `http://localhost:8501`):**

```powershell
streamlit run dashboard/app.py

```

5. **Run Automated Tests**
```powershell
pytest -v

```



## API Endpoints

| Method | Endpoint | Description | Key Query / Path Parameters |
| --- | --- | --- | --- |
| `GET` | `/health` | Health check confirming the FastAPI service is running. | None |
| `GET` | `/hotspots` | Returns recent spatially enriched hotspots with risk scores, bands, and ML predictions. | `limit` (default `500`), `days` (default `30`), `rule_class`, `risk_band`, `min_score` |
| `GET` | `/facilities` | Lists industrial facilities with coordinates, max recent risk score, and hotspot counts. | `limit` (default `1000`, max `5000`) |
| `GET` | `/facilities/{fid}/risk` | Returns daily aggregated hotspot counts and peak risk scores for a specific facility (last 30 days). | `fid` (required integer facility ID in path) |
| `GET` | `/alerts` | Fetches recent `Critical` and `Elevated` hotspots joined with nearby facility names. | `limit` (default `50`, max `500`) |
| `GET` | `/summary` | Returns overall hotspot counts grouped by `rule_class` and `risk_band`, plus latest timestamp and total count. | None |
| '@ | Set-Content -Path README.md -Encoding utf8 |  |  |

```

*(Note: Using single quotes `@' ... '@` in PowerShell ensures the backticks `` ` `` inside your Markdown are written cleanly without PowerShell trying to interpret them as escape characters.)*

```