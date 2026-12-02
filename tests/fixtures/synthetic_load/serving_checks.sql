BEGIN;
INSERT INTO serving.dataset_release (version, checksum, pipeline_revision, validation_status, is_active)
VALUES ('fixture', repeat('a', 64), 'test', 'validated', true);
INSERT INTO serving.product VALUES ('fixture', 'A', 'Synthetic item');
INSERT INTO serving.daily_sales VALUES ('fixture', 'A', DATE '2026-12-02', 5, 0, true);

DO $$
BEGIN
    BEGIN
        INSERT INTO serving.daily_sales VALUES ('fixture', 'A', DATE '2026-12-02', 5, 0, true);
        RAISE EXCEPTION 'duplicate daily key was accepted';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO serving.daily_sales VALUES ('fixture', 'missing', DATE '2026-12-02', 5, 0, true);
        RAISE EXCEPTION 'orphan daily sale was accepted';
    EXCEPTION WHEN foreign_key_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO serving.daily_sales VALUES ('fixture', 'A', DATE '2026-12-03', -1, 0, true);
        RAISE EXCEPTION 'negative sold units were accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO serving.daily_sales VALUES ('fixture', 'A', DATE '2026-12-03', 0, -1, true);
        RAISE EXCEPTION 'negative returned units were accepted';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO serving.dataset_release (version, checksum, pipeline_revision, validation_status, is_active)
        VALUES ('unvalidated', repeat('b', 64), 'test', 'pending', true);
        RAISE EXCEPTION 'unvalidated release was activated';
    EXCEPTION WHEN check_violation THEN NULL;
    END;
    BEGIN
        INSERT INTO serving.dataset_release (version, checksum, pipeline_revision, validation_status, is_active)
        VALUES ('other', repeat('b', 64), 'test', 'validated', true);
        RAISE EXCEPTION 'a second active release was accepted';
    EXCEPTION WHEN unique_violation THEN NULL;
    END;
END $$;

SELECT stock_code, sale_date, units_sold
FROM serving.daily_sales
WHERE release_version = 'fixture' AND stock_code = 'A'
  AND sale_date BETWEEN DATE '2026-12-01' AND DATE '2026-12-31';
ROLLBACK;
