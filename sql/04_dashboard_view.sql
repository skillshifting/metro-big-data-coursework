-- One row per station/line/quarter. Geography is descriptive, not a flow split.
CREATE OR REPLACE VIEW mart.metro_dashboard_flow AS
WITH district_counts AS (
    SELECT station_id, line_id, district, area, COUNT(*) AS n
    FROM core.station_entrances
    WHERE district IS NOT NULL
    GROUP BY station_id, line_id, district, area
), district_ranked AS (
    SELECT *, ROW_NUMBER() OVER (
        PARTITION BY station_id, line_id ORDER BY n DESC, district, area
    ) AS rn FROM district_counts
), coordinates AS (
    SELECT station_id, line_id, AVG(longitude) AS longitude,
           AVG(latitude) AS latitude, COUNT(*) AS entrances_count
    FROM core.station_entrances
    GROUP BY station_id, line_id
), facts AS (
    SELECT *, CASE quarter
        WHEN 'I квартал' THEN 1 WHEN 'II квартал' THEN 2
        WHEN 'III квартал' THEN 3 WHEN 'IV квартал' THEN 4
    END AS quarter_num FROM core.passenger_flow
)
SELECT f.station_id, f.line_id, s.station_name, l.line_name,
       f.year, f.quarter, f.quarter_num,
       make_date(f.year, 3 * f.quarter_num - 2, 1) AS period_start,
       f.year::text || ' · Q' || f.quarter_num::text AS period_label,
       f.incoming_passengers, f.outgoing_passengers,
       f.incoming_passengers + f.outgoing_passengers AS total_passengers,
       f.incoming_passengers - f.outgoing_passengers AS balance,
       COALESCE(g.district, 'Без геопривязки') AS district,
       COALESCE(g.area, 'Без геопривязки') AS area,
       c.longitude, c.latitude, c.entrances_count,
       CASE WHEN g.district IS NULL THEN 1 ELSE 0 END AS missing_geo,
       CASE WHEN f.incoming_passengers = 0 OR f.outgoing_passengers = 0
            THEN 1 ELSE 0 END AS zero_flow,
       y.incoming_passengers AS previous_year_incoming,
       y.outgoing_passengers AS previous_year_outgoing,
       y.incoming_passengers + y.outgoing_passengers AS previous_year_total,
       CASE WHEN y.flow_id IS NOT NULL
            THEN f.incoming_passengers + f.outgoing_passengers END AS comparable_total,
       CASE WHEN q.flow_id IS NOT NULL
            THEN f.incoming_passengers + f.outgoing_passengers END AS comparable_qoq_total,
       q.incoming_passengers + q.outgoing_passengers AS previous_quarter_total,
       CASE l.line_name
           WHEN 'Московская монорельсовая транспортная система' THEN 'Монорельс'
           WHEN 'Московское центральное кольцо' THEN 'МЦК'
           ELSE REPLACE(l.line_name, ' линия', '')
       END AS line_short
FROM facts f
JOIN core.stations s ON s.station_id = f.station_id
JOIN core.lines l ON l.line_id = f.line_id
LEFT JOIN district_ranked g ON g.station_id = f.station_id
    AND g.line_id = f.line_id AND g.rn = 1
LEFT JOIN coordinates c ON c.station_id = f.station_id AND c.line_id = f.line_id
LEFT JOIN facts y ON y.station_id = f.station_id AND y.line_id = f.line_id
    AND y.year = f.year - 1 AND y.quarter_num = f.quarter_num
LEFT JOIN facts q ON q.station_id = f.station_id AND q.line_id = f.line_id
    AND q.year * 4 + q.quarter_num = f.year * 4 + f.quarter_num - 1;
