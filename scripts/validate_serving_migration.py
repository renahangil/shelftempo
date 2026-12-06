"""Validate serving migrations and repeat a synthetic load on disposable PostgreSQL."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from publish_local_serving import Release, active_release, publish

from validate_synthetic_load import (
    COMPOSE,
    EXPECTED,
    PSQL,
    aggregate_parquet,
    expect,
    run,
    sql_file,
)


def validate_repeat_load(csv):
    load = sql_file("serving_load.sql").replace("{{ csv }}", csv)
    rows = """
        SELECT release_version, stock_code, sale_date, units_sold,
               units_returned, is_covered
        FROM serving.daily_sales;
    """
    totals = "SELECT count(*), sum(units_sold) FROM serving.daily_sales;"
    expect(run(PSQL, totals), "0|")
    for attempt in (1, 2):
        run(PSQL + ["--single-transaction", "-f", "-"], load)
        expect(run(PSQL, rows), f"synthetic|{EXPECTED}|0|t")
        expect(run(PSQL, totals), "1|5")
        print(
            f"Serving load {attempt}: one row, five units (synthetic|{EXPECTED})",
            flush=True,
        )


def validate_transactional_publish():
    run(
        PSQL,
        "UPDATE serving.dataset_release SET is_active = true WHERE version = 'synthetic';",
    )
    candidate = Release("synthetic-publisher", "b" * 64, "fixture", 2, 1, 5, 0, 1)
    counts = """
        SELECT count(*), sum(units_sold), count(*) FILTER (WHERE NOT is_covered)
        FROM serving.daily_sales WHERE release_version = 'synthetic-publisher';
    """
    with TemporaryDirectory() as temporary:
        products = Path(temporary) / "products.csv"
        daily = Path(temporary) / "daily.csv"
        products.write_bytes(b"A,Synthetic item\n")
        daily.write_bytes(b"A,2026-12-02,5,0,1\nA,2026-12-03,0,0,0\n")
        publish(PSQL, candidate, products, daily, interrupt=True)
        expect(active_release(PSQL), "synthetic")
        expect(run(PSQL, counts), "0||0")
        expect(
            run(
                PSQL,
                "SELECT COUNT(*) FROM serving.dataset_release WHERE version = 'synthetic-publisher';",
            ),
            "0",
        )
        print(
            "Interrupted publication rolled back and preserved the previous active release",
            flush=True,
        )
        for attempt in (1, 2):
            publish(PSQL, candidate, products, daily)
            expect(active_release(PSQL), candidate.version)
            expect(run(PSQL, counts), "2|5|1")
            print(
                f"Transactional publication {attempt}: two rows, five units, one unavailable",
                flush=True,
            )


def main():
    alembic = [sys.executable, "-m", "alembic"]
    upgrade = run(alembic + ["upgrade", "head", "--sql"])
    downgrade = run(alembic + ["downgrade", "head:base", "--sql"])
    csv = aggregate_parquet()
    schema_exists = "SELECT to_regnamespace('serving') IS NOT NULL;"
    revision = "SELECT version_num FROM alembic_version;"
    if run(COMPOSE + ["ps", "--all", "--quiet"]):
        raise RuntimeError("The disposable Compose project already has containers")

    try:
        run(
            COMPOSE
            + ["up", "--detach", "--wait", "--wait-timeout", "45", "--pull", "never"]
        )
        expect(run(PSQL, "SELECT current_database();"), "shelftempo_test")
        expect(run(PSQL, schema_exists), "f")
        for attempt in (1, 2):
            run(PSQL, upgrade)
            expect(run(PSQL, revision), "0001_create_serving")
            expect(run(PSQL, sql_file("serving_checks.sql")), EXPECTED)
            print(
                f"Upgrade {attempt}: Alembic revision and six rejected writes verified",
                flush=True,
            )
            if attempt == 2:
                validate_repeat_load(csv)
                validate_transactional_publish()
            run(PSQL, downgrade)
            expect(run(PSQL, schema_exists), "f")
            expect(run(PSQL, revision), "")
            print(
                f"Downgrade {attempt}: serving schema removed and revision cleared",
                flush=True,
            )
            # A base-to-head offline script expects an uninitialized version table.
            run(PSQL, "DROP TABLE alembic_version;")
    finally:
        run(COMPOSE + ["down"])
    expect(run(COMPOSE + ["ps", "--all", "--quiet"]), "")
    print("Disposable Compose project removed")


if __name__ == "__main__":
    main()
