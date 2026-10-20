WITH n AS (
  SELECT h.id AS hid, f.id AS fid, ST_Distance(h.geom_utm, f.geom_utm) AS d
  FROM hotspots h
  CROSS JOIN LATERAL (
    SELECT id, geom_utm FROM facilities ORDER BY geom_utm <-> h.geom_utm LIMIT 1
  ) f
)
UPDATE hotspots h
SET facility_id = CASE WHEN n.d <= 5000 THEN n.fid END,
    dist_facility_m = CASE WHEN n.d <= 5000 THEN n.d END
FROM n WHERE h.id = n.hid;

WITH d AS (
  SELECT a.id, count(b.id) - 1 AS c
  FROM hotspots a
  JOIN hotspots b
    ON ST_DWithin(a.geom_utm, b.geom_utm, 1000)
   AND b.acq_ts BETWEEN a.acq_ts - interval '1 day' AND a.acq_ts + interval '1 day'
  GROUP BY a.id
)
UPDATE hotspots h SET density_1km = d.c FROM d WHERE h.id = d.id;

SELECT count(*) AS total,
       count(dist_facility_m) AS near_a_facility,
       round(avg(density_1km)::numeric, 2) AS avg_density
FROM hotspots;