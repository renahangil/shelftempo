WITH observed AS (
    SELECT stock_code, sale_date, CAST(SUM(quantity) AS BIGINT) AS units_sold
    FROM transactions
    WHERE disposition = 'eligible_sale'
    GROUP BY stock_code, sale_date
),
sku_spans AS (
    SELECT stock_code, MIN(sale_date) AS first_day, MAX(sale_date) AS last_day
    FROM observed
    GROUP BY stock_code
),
calendar AS (
    SELECT spans.stock_code, CAST(days.day AS DATE) AS sale_date
    FROM sku_spans AS spans
    CROSS JOIN LATERAL generate_series(
        spans.first_day, spans.last_day, INTERVAL '1 day'
    ) AS days(day)
),
active_days AS (
    SELECT DISTINCT sale_date
    FROM observed
),
source_span AS (
    SELECT MIN(sale_date) AS first_day, MAX(sale_date) AS last_day
    FROM transactions
)
SELECT
    CAST($release_version AS VARCHAR) AS release_version,
    calendar.stock_code,
    calendar.sale_date,
    COALESCE(observed.units_sold, 0) AS units_sold,
    CAST(0 AS BIGINT) AS units_returned,
    active_days.sale_date IS NOT NULL
        AND calendar.sale_date > source_span.first_day
        AND calendar.sale_date < source_span.last_day AS is_covered
FROM calendar
CROSS JOIN source_span
LEFT JOIN observed USING (stock_code, sale_date)
LEFT JOIN active_days USING (sale_date)
ORDER BY calendar.stock_code, calendar.sale_date
