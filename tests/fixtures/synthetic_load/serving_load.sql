INSERT INTO serving.dataset_release (version, checksum, pipeline_revision, validation_status)
VALUES ('synthetic', repeat('a', 64), 'fixture', 'validated')
ON CONFLICT (version) DO NOTHING;

CREATE TEMP TABLE stage (sku text, sale_date date, units bigint);
\copy stage (sku, sale_date, units) FROM STDIN WITH (FORMAT CSV, HEADER true)
{{ csv }}
\.

INSERT INTO serving.product (release_version, stock_code, label)
SELECT DISTINCT 'synthetic', sku, 'Synthetic item'
FROM stage
ON CONFLICT (release_version, stock_code) DO NOTHING;

INSERT INTO serving.daily_sales (
    release_version, stock_code, sale_date, units_sold, units_returned, is_covered
)
SELECT 'synthetic', sku, sale_date, units, 0, true
FROM stage
ON CONFLICT (release_version, stock_code, sale_date) DO UPDATE
SET units_sold = EXCLUDED.units_sold,
    units_returned = EXCLUDED.units_returned,
    is_covered = EXCLUDED.is_covered;
