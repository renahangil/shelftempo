CREATE TEMP TABLE load_request ON COMMIT DROP AS
SELECT
    :'release_version'::text AS version,
    :'checksum'::text AS checksum,
    :'pipeline_revision'::text AS pipeline_revision,
    :'daily_rows'::bigint AS daily_rows,
    :'products'::bigint AS products,
    :'units_sold'::bigint AS units_sold,
    :'units_returned'::bigint AS units_returned,
    :'unavailable_rows'::bigint AS unavailable_rows;

DO $validate_input$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM load_request
        WHERE products <> (SELECT COUNT(*) FROM stage_product)
           OR daily_rows <> (SELECT COUNT(*) FROM stage_daily)
           OR units_sold <> (SELECT COALESCE(SUM(units_sold), 0) FROM stage_daily)
           OR units_returned <> (SELECT COALESCE(SUM(units_returned), 0) FROM stage_daily)
           OR unavailable_rows <> (SELECT COUNT(*) FROM stage_daily WHERE NOT is_covered)
    ) THEN
        RAISE EXCEPTION 'Staged counts or units do not match the daily manifest';
    END IF;
END
$validate_input$;

INSERT INTO serving.dataset_release (version, checksum, pipeline_revision, validation_status)
SELECT version, checksum, pipeline_revision, 'pending'
FROM load_request
ON CONFLICT DO NOTHING;

DO $validate_identity$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM serving.dataset_release AS saved
        JOIN load_request AS requested USING (version, checksum, pipeline_revision)
        WHERE saved.validation_status IN ('pending', 'validated')
    ) THEN
        RAISE EXCEPTION 'Release version already exists with different lineage or failed validation';
    END IF;
END
$validate_identity$;

INSERT INTO serving.product (release_version, stock_code, label)
SELECT requested.version, source.stock_code, source.label
FROM stage_product AS source
CROSS JOIN load_request AS requested
WHERE NOT EXISTS (
    SELECT 1 FROM serving.product AS saved
    WHERE saved.release_version = requested.version AND saved.stock_code = source.stock_code
)
ON CONFLICT DO NOTHING;

INSERT INTO serving.daily_sales (
    release_version, stock_code, sale_date, units_sold, units_returned, is_covered
)
SELECT requested.version, source.stock_code, source.sale_date,
       source.units_sold, source.units_returned, source.is_covered
FROM stage_daily AS source
CROSS JOIN load_request AS requested
WHERE NOT EXISTS (
    SELECT 1 FROM serving.daily_sales AS saved
    WHERE saved.release_version = requested.version
      AND (saved.stock_code, saved.sale_date) = (source.stock_code, source.sale_date)
)
ON CONFLICT DO NOTHING;

DO $reconcile$
DECLARE
    requested load_request%ROWTYPE;
BEGIN
    SELECT * INTO STRICT requested FROM load_request;
    IF (SELECT COUNT(*) FROM serving.product WHERE release_version = requested.version)
            <> requested.products
       OR EXISTS (
           SELECT 1 FROM stage_product AS source
           LEFT JOIN serving.product AS saved
             ON saved.release_version = requested.version AND saved.stock_code = source.stock_code
           WHERE saved.label IS DISTINCT FROM source.label
       ) THEN
        RAISE EXCEPTION 'PostgreSQL product keys or labels differ from the staged input';
    END IF;
    IF (SELECT COUNT(*) FROM serving.daily_sales WHERE release_version = requested.version)
            <> requested.daily_rows
       OR EXISTS (
           SELECT 1 FROM stage_daily AS source
           LEFT JOIN serving.daily_sales AS saved
             ON saved.release_version = requested.version
            AND (saved.stock_code, saved.sale_date) = (source.stock_code, source.sale_date)
           WHERE (saved.units_sold, saved.units_returned, saved.is_covered)
                 IS DISTINCT FROM (source.units_sold, source.units_returned, source.is_covered)
       ) THEN
        RAISE EXCEPTION 'PostgreSQL daily keys or values differ from the staged input';
    END IF;
END
$reconcile$;

UPDATE serving.dataset_release SET is_active = false
WHERE is_active AND version <> (SELECT version FROM load_request);
UPDATE serving.dataset_release SET validation_status = 'validated', is_active = true
WHERE version = (SELECT version FROM load_request)
  AND (validation_status, is_active) IS DISTINCT FROM ('validated', true);

SELECT 'reconciled and activated in transaction';
