-- Run with psql -v ON_ERROR_STOP=1. Fails on fan-out, lost rows or invalid periods.
DO $$
BEGIN
    ASSERT (SELECT COUNT(*) FROM mart.metro_dashboard_flow) =
           (SELECT COUNT(*) FROM core.passenger_flow), 'Dashboard row count differs from core';
    ASSERT (SELECT COALESCE(SUM(incoming_passengers),0) FROM mart.metro_dashboard_flow) =
           (SELECT COALESCE(SUM(incoming_passengers),0) FROM core.passenger_flow), 'Incoming flow changed';
    ASSERT (SELECT COALESCE(SUM(outgoing_passengers),0) FROM mart.metro_dashboard_flow) =
           (SELECT COALESCE(SUM(outgoing_passengers),0) FROM core.passenger_flow), 'Outgoing flow changed';
    ASSERT NOT EXISTS (
        SELECT station_id, line_id, year, quarter FROM mart.metro_dashboard_flow
        GROUP BY station_id, line_id, year, quarter HAVING COUNT(*) > 1
    ), 'Duplicate station-line-quarter';
    ASSERT NOT EXISTS (
        SELECT 1 FROM mart.metro_dashboard_flow
        WHERE period_start IS NULL OR quarter_num NOT BETWEEN 1 AND 4
           OR district IS NULL OR area IS NULL
    ), 'Invalid calendar or missing geography bucket';
    ASSERT NOT EXISTS (
        SELECT 1 FROM mart.metro_dashboard_flow
        WHERE (previous_year_total IS NULL) <> (comparable_total IS NULL)
           OR (previous_quarter_total IS NULL) <> (comparable_qoq_total IS NULL)
    ), 'Comparison populations do not match';
END $$;
