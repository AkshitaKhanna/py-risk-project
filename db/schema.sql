CREATE EXTENSION IF NOT EXISTS postgis;

CREATE TABLE IF NOT EXISTS hotspots (
  id BIGSERIAL PRIMARY KEY,
  source TEXT NOT NULL,
  satellite TEXT,
  acq_ts TIMESTAMPTZ NOT NULL,
  latitude DOUBLE PRECISION NOT NULL,
  longitude DOUBLE PRECISION NOT NULL,
  brightness_k DOUBLE PRECISION,
  frp DOUBLE PRECISION,
  confidence SMALLINT,
  daynight SMALLINT,
  scan DOUBLE PRECISION,
  track DOUBLE PRECISION,
  geom GEOMETRY(Point, 4326) NOT NULL,
  geom_utm GEOMETRY(Point, 32643) NOT NULL,
  cell_id TEXT,
  land_class SMALLINT,
  facility_id BIGINT,
  dist_facility_m DOUBLE PRECISION,
  density_1km INTEGER,
  UNIQUE (source, acq_ts, latitude, longitude)
);

CREATE INDEX IF NOT EXISTS idx_hot_geom ON hotspots USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_hot_utm ON hotspots USING GIST (geom_utm);
CREATE INDEX IF NOT EXISTS idx_hot_ts ON hotspots (acq_ts);
CREATE INDEX IF NOT EXISTS idx_hot_cell ON hotspots (cell_id);

CREATE TABLE IF NOT EXISTS facilities (
  id BIGSERIAL PRIMARY KEY,
  osm_key TEXT UNIQUE NOT NULL,
  name TEXT,
  ftype TEXT,
  area_m2 DOUBLE PRECISION,
  geom GEOMETRY(Point, 4326) NOT NULL,
  geom_utm GEOMETRY(Point, 32643) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fac_geom ON facilities USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_fac_utm ON facilities USING GIST (geom_utm);