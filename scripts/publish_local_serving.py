"""Load, verify, and activate a daily Parquet in the dedicated local PostgreSQL."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile


ROOT = Path(__file__).resolve().parents[1]
PUBLISH_SQL = ROOT / "scripts/sql/publish_local_serving.sql"
OUTPUT_ROOT = ROOT / "data/processed/serving"
DAILY_VERSION = (
    "online-retail-ii-bcbe73b35f5b-6d919559d38e-daily-288c4cdb5091-e870f8ef5b96"
)
MIGRATION_REVISION = "0001_create_serving"
CONTAINER = "shelftempo-serving"
DATABASE = "shelftempo_serving"
PSQL = [
    "docker",
    "exec",
    "-i",
    CONTAINER,
    "psql",
    "-X",
    "-qAt",
    "-v",
    "ON_ERROR_STOP=1",
    "-U",
    DATABASE,
    "-d",
    DATABASE,
]
DAILY_SELECT = """
    stock_code, sale_date, units_sold, units_returned, is_covered::int AS is_covered
"""
READBACK = f"""
COPY (
    SELECT {DAILY_SELECT}
    FROM serving.daily_sales WHERE release_version = :'release_version'
    ORDER BY stock_code COLLATE "C", sale_date
) TO STDOUT WITH (FORMAT csv);
"""
LOOKUP = """
    SELECT sale_date, units_sold, units_returned, is_covered::int
    FROM serving.daily_sales
    WHERE release_version = :'release_version' AND stock_code = :'stock_code'
      AND sale_date BETWEEN :'first_day' AND :'last_day'
    ORDER BY sale_date
"""


@dataclass(frozen=True)
class Release:
    version: str
    checksum: str
    pipeline_revision: str
    daily_rows: int
    products: int
    units_sold: int
    units_returned: int
    unavailable_rows: int

    def psql_variables(self):
        return variables(**vars(self), release_version=self.version)


def variables(**values):
    return [
        part for name, value in values.items() for part in ("-v", f"{name}={value}")
    ]


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def local_psql(command, statement):
    return (
        subprocess.run(
            command,
            input=statement.encode("utf-8"),
            stdout=subprocess.PIPE,
            check=True,
            cwd=ROOT,
            timeout=120,
        )
        .stdout.decode("utf-8")
        .strip()
    )


def verify_target():
    policy = (
        '{{.HostConfig.NetworkMode}}|{{index .Config.Labels "org.shelftempo.role"}}|'
        "{{range .Mounts}}{{.Name}}:{{.Destination}}{{end}}"
    )
    actual = subprocess.check_output(
        ["docker", "inspect", "--format", policy, CONTAINER], text=True, timeout=15
    ).strip()
    if actual != "none|local-serving|shelftempo-serving-data:/var/lib/postgresql":
        raise ValueError(
            "Docker target does not match the isolated local serving container"
        )
    row = local_psql(
        PSQL,
        "SELECT current_database(), current_user, inet_server_addr() IS NULL, version();",
    )
    database, user, socket, server_version = row.split("|", 3)
    if (database, user, socket) != (DATABASE, DATABASE, "t"):
        raise ValueError(
            "PostgreSQL session does not match the local serving database and socket"
        )
    return server_version.split(" on ")[0]


def ensure_migration():
    objects = local_psql(
        PSQL,
        """
SELECT to_regnamespace('serving') IS NOT NULL,
       to_regclass('public.alembic_version') IS NOT NULL;
""",
    )
    if objects == "f|f":
        migration = subprocess.check_output(
            [sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
            cwd=ROOT,
            timeout=60,
        )
        local_psql(PSQL, migration.decode("utf-8"))
    elif objects != "t|t":
        raise ValueError("Serving schema and Alembic metadata are inconsistent")
    if (
        local_psql(PSQL, "SELECT version_num FROM alembic_version;")
        != MIGRATION_REVISION
    ):
        raise ValueError("Unexpected local PostgreSQL serving migration revision")


def append_copy(stream, statement, csv):
    stream.write(statement.encode("utf-8") + b"\n")
    with csv.open("rb") as rows:
        shutil.copyfileobj(rows, stream)
    stream.write(b"\\.\n")


def publish(command, release, products, daily, *, interrupt=False):
    with TemporaryFile(dir=daily.parent) as input_sql:
        input_sql.write(
            b"""
BEGIN;
SET LOCAL work_mem = '64MB';
SET LOCAL max_parallel_workers_per_gather = 0;
SELECT pg_advisory_xact_lock(hashtextextended('shelftempo-serving-publish', 0));
CREATE TEMP TABLE stage_product (
    stock_code text PRIMARY KEY, label text NOT NULL
) ON COMMIT DROP;
CREATE TEMP TABLE stage_daily (
    stock_code text NOT NULL REFERENCES stage_product(stock_code),
    sale_date date NOT NULL,
    units_sold bigint NOT NULL CHECK (units_sold >= 0),
    units_returned bigint NOT NULL CHECK (units_returned >= 0),
    is_covered boolean NOT NULL,
    PRIMARY KEY (stock_code, sale_date)
) ON COMMIT DROP;
"""
        )
        append_copy(
            input_sql, "COPY stage_product FROM STDIN WITH (FORMAT csv);", products
        )
        append_copy(input_sql, "COPY stage_daily FROM STDIN WITH (FORMAT csv);", daily)
        input_sql.write(b"ANALYZE stage_product;\nANALYZE stage_daily;\n")
        input_sql.write(PUBLISH_SQL.read_bytes())
        if not interrupt:
            input_sql.write(b"\nCOMMIT;\n")
        input_sql.seek(0)
        result = subprocess.run(
            command + release.psql_variables(),
            stdin=input_sql,
            stdout=subprocess.PIPE,
            check=True,
            cwd=ROOT,
            timeout=480,
        ).stdout.decode("utf-8")
    if "reconciled and activated in transaction" not in result:
        raise ValueError("PostgreSQL did not reach the reconciled activation step")


def active_release(command):
    return local_psql(
        command,
        "SELECT version FROM serving.dataset_release WHERE is_active AND validation_status = 'validated';",
    )


def source_paths():
    daily_root = ROOT / "data/processed/daily" / DAILY_VERSION
    manifest = json.loads((daily_root / "manifest.json").read_text(encoding="utf-8"))
    if (
        manifest["version"] != DAILY_VERSION
        or manifest["parquet"]["file"] != "daily_sales.parquet"
    ):
        raise ValueError("The daily manifest does not identify the approved release")
    daily = daily_root / "daily_sales.parquet"
    source = manifest["source"]
    transactions = (ROOT / source["parquet"]).resolve()
    transaction_root = (ROOT / "data/processed/releases").resolve()
    if (
        not transactions.is_relative_to(transaction_root)
        or transactions.name != "transactions.parquet"
    ):
        raise ValueError(
            "The daily manifest refers to an unexpected transaction source"
        )
    if file_sha256(daily) != manifest["parquet"]["sha256"]:
        raise ValueError("The daily Parquet SHA-256 differs from its manifest")
    if file_sha256(transactions) != source["parquet_sha256"]:
        raise ValueError(
            "The transaction Parquet SHA-256 differs from the daily manifest"
        )
    if (
        file_sha256(transactions.with_name("manifest.json"))
        != source["manifest_sha256"]
    ):
        raise ValueError(
            "The transaction manifest SHA-256 differs from the daily manifest"
        )
    return manifest, daily, transactions


def prepare_csv(database, manifest, directory):
    fields = database.execute("DESCRIBE SELECT * FROM daily").fetchall()
    if [{"name": name, "type": kind} for name, kind, *_ in fields] != manifest[
        "parquet"
    ]["fields"]:
        raise ValueError("The daily Parquet schema differs from its manifest")
    version, versions, rows, products, units, returns, unavailable = database.execute(
        """
        SELECT MIN(release_version), COUNT(DISTINCT release_version), COUNT(*),
               COUNT(DISTINCT stock_code), SUM(units_sold), SUM(units_returned),
               COUNT(*) FILTER (WHERE NOT is_covered)
        FROM daily
        """
    ).fetchall()[0]
    expected = manifest["reconciliation"]
    if (version, versions, rows, products, units, returns, unavailable) != (
        manifest["version"],
        1,
        expected["daily_rows"],
        expected["skus"],
        expected["eligible_units"],
        expected["identified_physical_return_units"],
        expected["unavailable_days"],
    ):
        raise ValueError(
            "The daily Parquet metadata or totals differ from its manifest"
        )
    database.create_function(
        "normalize_label", lambda value: " ".join(value.split()), ["VARCHAR"], "VARCHAR"
    )
    product_csv = directory / "products.csv"
    database.sql(
        """
        WITH labels AS (
            SELECT stock_code, normalize_label(description) AS label
            FROM transactions
            WHERE disposition = 'eligible_sale' AND description IS NOT NULL
        ),
        counts AS (
            SELECT stock_code, label, COUNT(*) AS frequency
            FROM labels
            WHERE label <> ''
            GROUP BY stock_code, label
        ),
        selected AS (
            SELECT stock_code, label
            FROM counts
            QUALIFY ROW_NUMBER() OVER (PARTITION BY stock_code ORDER BY frequency DESC, label) = 1
        )
        SELECT codes.stock_code, COALESCE(selected.label, codes.stock_code) AS label
        FROM (SELECT DISTINCT stock_code FROM daily) AS codes
        LEFT JOIN selected USING (stock_code)
        ORDER BY codes.stock_code
        """
    ).write_csv(str(product_csv), header=False)
    daily_csv = directory / "daily.csv"
    database.sql(
        f"SELECT {DAILY_SELECT} FROM daily ORDER BY stock_code, sale_date"
    ).write_csv(str(daily_csv), header=False)
    release = Release(
        version,
        manifest["parquet"]["sha256"],
        manifest["transformation"]["builder_sha256"],
        rows,
        products,
        units,
        returns,
        unavailable,
    )
    return release, product_csv, daily_csv


def verify_readback(release, daily_csv, expected_hash):
    readback = daily_csv.with_name("postgres-readback.csv")
    command = PSQL + variables(release_version=release.version)
    with readback.open("wb") as output:
        subprocess.run(
            command,
            input=READBACK.encode("utf-8"),
            stdout=output,
            check=True,
            cwd=ROOT,
            timeout=240,
        )
    postgres_hash = file_sha256(readback)
    if postgres_hash != expected_hash or active_release(PSQL) != release.version:
        raise ValueError(
            "The committed PostgreSQL rows or active release differ from the source"
        )
    return postgres_hash


def verify_lookup(database, release):
    stock_code, first_day, last_day = database.execute(
        """
        SELECT stock_code, MIN(sale_date), CAST(MIN(sale_date) + INTERVAL '6 days' AS DATE)
        FROM daily
        GROUP BY stock_code
        ORDER BY COUNT(*) DESC, stock_code
        LIMIT 1
        """
    ).fetchall()[0]
    expected = database.execute(
        """
        SELECT sale_date, units_sold, units_returned, is_covered::int
        FROM daily WHERE stock_code = ? AND sale_date BETWEEN ? AND ?
        ORDER BY sale_date
        """,
        [stock_code, first_day, last_day],
    ).fetchall()
    command = PSQL + variables(
        release_version=release.version,
        stock_code=stock_code,
        first_day=first_day,
        last_day=last_day,
    )
    statement = local_psql(command, LOOKUP + ";")
    comparison = "\n".join("|".join(map(str, row)) for row in expected)
    if statement != comparison:
        raise ValueError(
            "Representative PostgreSQL lookup differs from the daily Parquet"
        )
    plan = json.loads(
        local_psql(command, "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + LOOKUP + ";")
    )
    pending = [plan[0]["Plan"]]
    access_methods = []
    while pending:
        node = pending.pop()
        if node.get("Index Name") == "pk_daily_sales":
            access_methods.append(node["Node Type"])
        pending.extend(node.get("Plans", ()))
    if not access_methods:
        raise ValueError(
            "The representative PostgreSQL lookup did not use pk_daily_sales"
        )
    return {
        "stock_code": stock_code,
        "first_day": first_day.isoformat(),
        "last_day": last_day.isoformat(),
        "rows": len(expected),
        "index": "pk_daily_sales",
        "access_methods": access_methods,
        "plan": plan,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--verify-repeat", action="store_true", help="repeat the load and readback"
    )
    args = parser.parse_args()
    server_version = verify_target()
    manifest, daily_source, transaction_source = source_paths()
    ensure_migration()
    import duckdb

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".serving-load-", dir=OUTPUT_ROOT) as temporary:
        workspace = Path(temporary)
        with duckdb.connect() as database:
            database.read_parquet(str(daily_source)).create_view("daily")
            database.read_parquet(str(transaction_source)).create_view("transactions")
            release, products, daily = prepare_csv(database, manifest, workspace)
            if file_sha256(daily_source) != release.checksum:
                raise ValueError("The daily Parquet changed while preparing the load")
            if file_sha256(transaction_source) != manifest["source"]["parquet_sha256"]:
                raise ValueError(
                    "The transaction Parquet changed while preparing product labels"
                )
            source_hash = file_sha256(daily)
            prior = active_release(PSQL)
            readbacks = []
            for attempt in range(1, 3 if args.verify_repeat else 2):
                publish(PSQL, release, products, daily)
                readbacks.append(verify_readback(release, daily, source_hash))
                print(
                    f"Load {attempt}: {release.daily_rows:,} daily rows, {release.products:,} SKUs, "
                    f"{release.units_sold:,} eligible units; PostgreSQL matches the Parquet.",
                    flush=True,
                )
            local_psql(PSQL, "ANALYZE serving.daily_sales;")
            lookup = verify_lookup(database, release)
        evidence = {
            "release": vars(release),
            "postgresql": server_version,
            "database": DATABASE,
            "migration": MIGRATION_REVISION,
            "previous_active_release": prior or None,
            "active_release": release.version,
            "canonical_daily_sha256": source_hash,
            "readback_sha256": readbacks,
            "indexed_lookup": lookup,
        }
        staged_report = workspace / "verification.json"
        staged_report.write_text(
            json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
        )
        destination = OUTPUT_ROOT / release.version
        destination.mkdir(exist_ok=True)
        staged_report.replace(destination / staged_report.name)
        print(f"Lookup matched {lookup['rows']} rows using {lookup['index']}.")
        print(
            f"Evidence: {(destination / staged_report.name).relative_to(ROOT).as_posix()}"
        )


if __name__ == "__main__":
    main()
