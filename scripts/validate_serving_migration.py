"""Apply generated Alembic SQL to the disposable PostgreSQL test service."""

import sys

from validate_synthetic_load import COMPOSE, EXPECTED, PSQL, expect, run, sql_file


def main():
    alembic = [sys.executable, "-m", "alembic"]
    upgrade = run(alembic + ["upgrade", "head", "--sql"])
    downgrade = run(alembic + ["downgrade", "head:base", "--sql"])
    schema_exists = "SELECT to_regnamespace('serving') IS NOT NULL;"
    revision = "SELECT version_num FROM alembic_version;"
    if run(COMPOSE + ["ps", "--all", "--quiet"]):
        raise RuntimeError("The disposable Compose project already has containers")

    try:
        run(COMPOSE + ["up", "--detach", "--wait", "--wait-timeout", "45",
                       "--pull", "never"])
        expect(run(PSQL, "SELECT current_database();"), "shelftempo_test")
        expect(run(PSQL, schema_exists), "f")
        for attempt in (1, 2):
            run(PSQL, upgrade)
            expect(run(PSQL, revision), "0001_create_serving")
            expect(run(PSQL, sql_file("serving_checks.sql")), EXPECTED)
            print(f"Upgrade {attempt}: Alembic revision and six rejected writes verified", flush=True)
            run(PSQL, downgrade)
            expect(run(PSQL, schema_exists), "f")
            expect(run(PSQL, revision), "")
            print(f"Downgrade {attempt}: serving schema removed and revision cleared", flush=True)
            # A base-to-head offline script expects an uninitialized version table.
            run(PSQL, "DROP TABLE alembic_version;")
    finally:
        run(COMPOSE + ["down"])
    expect(run(COMPOSE + ["ps", "--all", "--quiet"]), "")
    print("Disposable Compose project removed")


if __name__ == "__main__":
    main()
