"""Check a reversible fixture migration and a repeated load on local test Docker."""

import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "synthetic_load"
COMPOSE = ["docker", "compose", "--project-name", "shelftempo-test"]
PSQL = COMPOSE + [
    "exec",
    "-T",
    "postgres",
    "psql",
    "-X",
    "-qAt",
    "-v",
    "ON_ERROR_STOP=1",
    "-U",
    "shelftempo_test",
    "-d",
    "shelftempo_test",
]
EXPECTED = "A|2026-12-02|5"


def run(command, sql=None):
    return subprocess.run(
        command,
        cwd=ROOT,
        input=sql,
        text=True,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    ).stdout.strip()


def sql_file(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def expect(result, expected):
    if result != expected:
        raise RuntimeError(f"Expected {expected!r}, got {result!r}")


def aggregate_parquet():
    csv = run(
        [
            "docker",
            "run",
            "--rm",
            "-i",
            "--pull",
            "never",
            "--network",
            "none",
            "--entrypoint",
            "duckdb",
            "duckdb/duckdb:1.5.6",
            "-bail",
            "-csv",
        ],
        sql_file("aggregate.sql"),
    )
    expect(csv, "sku,sale_date,units\nA,2026-12-02,5")
    print("DuckDB Parquet aggregate: A,2026-12-02,5", flush=True)
    return csv


def main():
    csv = aggregate_parquet()

    if run(COMPOSE + ["ps", "--all", "--quiet"]):
        raise RuntimeError("The disposable Compose project already has containers")

    upgrade = sql_file("upgrade.sql")
    downgrade = sql_file("downgrade.sql")
    exists = "SELECT to_regclass('smoke.daily_sales') IS NOT NULL;"
    try:
        run(
            COMPOSE
            + ["up", "--detach", "--wait", "--wait-timeout", "45", "--pull", "never"]
        )
        expect(run(PSQL, "SELECT current_database();"), "shelftempo_test")
        expect(run(PSQL, exists), "f")
        run(PSQL + ["--single-transaction", "-f", "-"], upgrade)
        expect(run(PSQL, exists), "t")
        run(PSQL + ["--single-transaction", "-f", "-"], downgrade)
        expect(run(PSQL, exists), "f")
        run(PSQL + ["--single-transaction", "-f", "-"], upgrade)
        expect(run(PSQL, exists), "t")
        print("Fixture migration: upgrade, downgrade, upgrade passed", flush=True)

        load = rf"""
CREATE TEMP TABLE stage (LIKE smoke.daily_sales);
\copy stage (sku, sale_date, units) FROM STDIN WITH (FORMAT CSV, HEADER true)
{csv}
\.
INSERT INTO smoke.daily_sales (sku, sale_date, units)
SELECT sku, sale_date, units FROM stage
ON CONFLICT (sku, sale_date) DO UPDATE SET units = EXCLUDED.units;
"""
        for attempt in (1, 2):
            run(PSQL + ["--single-transaction", "-f", "-"], load)
            expect(
                run(PSQL, "SELECT sku, sale_date, units FROM smoke.daily_sales;"),
                EXPECTED,
            )
            expect(
                run(PSQL, "SELECT count(*), sum(units) FROM smoke.daily_sales;"), "1|5"
            )
            print(f"Load {attempt}: one row, five units ({EXPECTED})", flush=True)
        run(PSQL + ["--single-transaction", "-f", "-"], downgrade)
        expect(run(PSQL, exists), "f")
    finally:
        run(COMPOSE + ["down"])
    expect(run(COMPOSE + ["ps", "--all", "--quiet"]), "")
    print("Disposable Compose project removed", flush=True)


if __name__ == "__main__":
    main()
