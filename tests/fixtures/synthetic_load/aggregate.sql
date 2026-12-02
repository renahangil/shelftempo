COPY (
    SELECT sku, DATE '2026-12-02' AS sale_date, units
    FROM (VALUES ('A', 2), ('A', 3)) AS sales(sku, units)
) TO '/tmp/shelftempo-smoke.parquet' (FORMAT PARQUET);

SELECT sku, sale_date, sum(units)::bigint AS units
FROM read_parquet('/tmp/shelftempo-smoke.parquet')
GROUP BY sku, sale_date
ORDER BY sku, sale_date;
