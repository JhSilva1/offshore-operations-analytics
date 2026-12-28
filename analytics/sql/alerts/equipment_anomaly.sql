-- Alert rule EQUIPMENT_ANOMALY: anomaly episodes of one equipment.
-- Flags of the same equipment less than :gap_hours apart form one episode. An episode is
-- listed when its last flag is within :lookback_days before :as_of. It has ended when the
-- equipment has a reading more than :gap_hours after its last flag (by :as_of): until then
-- nothing shows it is over, also when the data simply stops.
-- Parameters: :as_of (timestamptz), :lookback_days (int), :gap_hours (int).
-- Docs: docs/alerts.md
WITH flags AS (
    SELECT a.equipment_id, a.recorded_at, a.kind, a.sensor, a.score,
           lag(a.recorded_at) OVER (PARTITION BY a.equipment_id ORDER BY a.recorded_at) AS prev
    FROM equipment_anomalies a
    WHERE a.recorded_at < CAST(:as_of AS timestamptz)
),
numbered AS (
    SELECT *, sum(CASE WHEN prev IS NULL
                            OR recorded_at - prev > make_interval(hours => CAST(:gap_hours AS int))
                       THEN 1 ELSE 0 END)
                  OVER (PARTITION BY equipment_id ORDER BY recorded_at) AS episode
    FROM flags
),
episodes AS (
    SELECT equipment_id, episode,
           min(recorded_at) AS first_flag,
           max(recorded_at) AS last_flag,
           count(*) AS flags,
           count(*) FILTER (WHERE kind = 'drift') AS drift_flags,
           string_agg(DISTINCT sensor, ',' ORDER BY sensor) AS sensors,
           max(score) AS max_score
    FROM numbered
    GROUP BY equipment_id, episode
)
SELECT e.code AS equipment_code, e.name AS equipment_name, e.criticality,
       e.id AS equipment_id, v.id AS vessel_id, v.code AS vessel_code,
       ep.first_flag, ep.last_flag, ep.flags, ep.drift_flags, ep.sensors, ep.max_score,
       EXISTS (
           SELECT 1 FROM equipment_readings r
           WHERE r.equipment_id = ep.equipment_id
             AND r.recorded_at > ep.last_flag + make_interval(hours => CAST(:gap_hours AS int))
             AND r.recorded_at <= CAST(:as_of AS timestamptz)
       ) AS ended
FROM episodes ep
JOIN equipment e ON e.id = ep.equipment_id
JOIN vessels v ON v.id = e.vessel_id
WHERE ep.last_flag >= CAST(:as_of AS timestamptz)
                      - make_interval(days => CAST(:lookback_days AS int))
ORDER BY ep.first_flag, e.code;
