ALTER TABLE hotspots ADD COLUMN IF NOT EXISTS days_30d INTEGER;
ALTER TABLE hotspots ADD COLUMN IF NOT EXISTS days_90d INTEGER;

WITH p AS (
  SELECT a.id,
         count(DISTINCT b.acq_ts::date) FILTER (WHERE b.acq_ts >= a.acq_ts - interval '30 days') AS d30,
         count(DISTINCT b.acq_ts::date) AS d90
  FROM hotspots a
  JOIN hotspots b
    ON ST_DWithin(a.geom_utm, b.geom_utm, 500)
   AND b.acq_ts <= a.acq_ts
   AND b.acq_ts >= a.acq_ts - interval '90 days'
  GROUP BY a.id
)
UPDATE hotspots h SET days_30d = p.d30, days_90d = p.d90 FROM p WHERE h.id = p.id;

SELECT width_bucket(days_30d, 1, 30, 6) AS bucket, count(*) FROM hotspots GROUP BY 1 ORDER BY 1;