"""Build and reconcile a versioned daily-sales Parquet with DuckDB."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pyarrow.parquet as pq

from build_retail_parquet import ROOT, SCHEMA, sha256, text_revision


INPUT_VERSION = "online-retail-ii-bcbe73b35f5b-6d919559d38e"
INPUT_RELEASE = ROOT / "data/processed/releases" / INPUT_VERSION
DAILY_RELEASES = ROOT / "data/processed/daily"
CONTRACT = ROOT / "docs/architecture/data-contract.md"
QUERY = ROOT / "scripts/sql/build_daily_sales.sql"
DAILY_FIELDS = [
    ("release_version", "VARCHAR"),
    ("stock_code", "VARCHAR"),
    ("sale_date", "DATE"),
    ("units_sold", "BIGINT"),
    ("units_returned", "BIGINT"),
    ("is_covered", "BOOLEAN"),
]
APPROVED_COVERAGE_COUNTS = (527_495, 1_299_330, 412_263)


def verified_input():
    manifest_path = INPUT_RELEASE / "manifest.json"
    manifest_hash = sha256(manifest_path)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    contract_revision = text_revision(CONTRACT)
    if (
        manifest["version"] != INPUT_VERSION
        or manifest["contract_sha256"] != contract_revision
    ):
        raise ValueError(
            "The transaction manifest does not match the approved release and contract"
        )
    if manifest["parquet"]["file"] != "transactions.parquet":
        raise ValueError("Unexpected transaction Parquet filename in the manifest")
    source = INPUT_RELEASE / "transactions.parquet"
    if sha256(source) != manifest["parquet"]["sha256"]:
        raise ValueError("Transaction Parquet does not match its manifest SHA-256")
    schema = pq.read_schema(source)
    fields = [
        {"name": field.name, "type": str(field.type), "nullable": field.nullable}
        for field in schema
    ]
    if not schema.equals(SCHEMA) or fields != manifest["parquet"]["fields"]:
        raise ValueError("Transaction Parquet does not match the approved schema")
    if manifest["reconciliation"]["identified_physical_return_units"] != 0:
        raise ValueError(
            "The input return count is outside the approved workbook contract"
        )
    return manifest, manifest_hash, source, contract_revision


def input_metrics(database, manifest):
    rows, eligible_rows, invalid_rows, first_day, last_day = database.execute(
        """
        SELECT
            COUNT(*),
            COUNT(*) FILTER (WHERE disposition = 'eligible_sale'),
            COUNT(*) FILTER (
                WHERE disposition = 'eligible_sale'
                    AND (stock_code IS NULL OR stock_code = ''
                         OR sale_date IS NULL OR quantity IS NULL OR quantity <= 0)
            ),
            MIN(sale_date),
            MAX(sale_date)
        FROM transactions
        """
    ).fetchall()[0]
    expected = manifest["reconciliation"]
    if (
        rows != expected["source_rows"]
        or eligible_rows != expected["rows_by_disposition"]["eligible_sale"]
    ):
        raise ValueError("Transaction row counts do not match the input manifest")
    if invalid_rows or first_day is None or last_day is None:
        raise ValueError(
            "The transaction Parquet contains invalid eligible sales or has no date bounds"
        )
    return first_day, last_day


def validate_keys(database, version):
    fields = database.execute("DESCRIBE SELECT * FROM daily_sales").fetchall()
    if [field[:2] for field in fields] != DAILY_FIELDS:
        raise ValueError("The daily Parquet schema differs from the serving data types")
    count, unique, invalid = database.execute(
        """
        SELECT COUNT(*), COUNT(DISTINCT (release_version, stock_code, sale_date)),
               COUNT(*) FILTER (
                   WHERE release_version IS DISTINCT FROM ? OR stock_code IS NULL
                       OR stock_code = '' OR sale_date IS NULL
                       OR units_sold IS NULL OR units_sold < 0
                       OR units_returned IS DISTINCT FROM 0 OR is_covered IS NULL
               )
        FROM daily_sales
        """,
        [version],
    ).fetchall()[0]
    if not count or count != unique or invalid:
        raise ValueError(
            "The daily Parquet contains invalid rows or repeated release/SKU/date keys"
        )


def validate_units(database):
    mismatches = database.execute(
        """
        WITH parquet_sales AS (
            SELECT stock_code, sale_date, SUM(quantity) AS units
            FROM transactions
            WHERE disposition = 'eligible_sale'
            GROUP BY stock_code, sale_date
        )
        SELECT COUNT(*)
        FROM parquet_sales
        FULL OUTER JOIN daily_sales USING (stock_code, sale_date)
        WHERE COALESCE(parquet_sales.units, 0) <> COALESCE(daily_sales.units_sold, 0)
        """
    ).fetchall()[0][0]
    if mismatches:
        raise ValueError(
            f"{mismatches:,} daily unit totals differ from the Parquet by SKU and date"
        )


def validate_coverage(database, first_day, last_day):
    incorrect_spans = database.execute(
        """
        WITH expected_spans AS (
            SELECT stock_code, MIN(sale_date) AS first_day, MAX(sale_date) AS last_day
            FROM transactions
            WHERE disposition = 'eligible_sale'
            GROUP BY stock_code
        ),
        actual_spans AS (
            SELECT stock_code, MIN(sale_date) AS first_day, MAX(sale_date) AS last_day,
                   COUNT(*) AS days
            FROM daily_sales
            GROUP BY stock_code
        )
        SELECT COUNT(*)
        FROM actual_spans
        FULL OUTER JOIN expected_spans USING (stock_code)
        WHERE actual_spans.first_day IS DISTINCT FROM expected_spans.first_day
           OR actual_spans.last_day IS DISTINCT FROM expected_spans.last_day
           OR actual_spans.days IS DISTINCT FROM
               date_diff('day', expected_spans.first_day, expected_spans.last_day) + 1
        """
    ).fetchall()[0][0]
    incorrect_coverage = database.execute(
        """
        SELECT COUNT(*)
        FROM daily_sales AS daily
        WHERE daily.is_covered IS DISTINCT FROM (
            daily.sale_date > ? AND daily.sale_date < ?
            AND EXISTS (
                SELECT 1 FROM transactions AS input
                WHERE input.disposition = 'eligible_sale' AND input.sale_date = daily.sale_date
            )
        )
        """,
        [first_day, last_day],
    ).fetchall()[0][0]
    if incorrect_spans or incorrect_coverage:
        raise ValueError(
            f"Coverage differs for {incorrect_spans:,} SKU spans or {incorrect_coverage:,} daily rows"
        )


def reconciliation(database, manifest, first_day, last_day):
    (
        rows,
        skus,
        observed,
        units,
        returns,
        covered_observed,
        covered_zero,
        unavailable,
        unavailable_observed,
        unavailable_units,
    ) = database.execute(
        """
        SELECT COUNT(*), COUNT(DISTINCT stock_code),
               COUNT(*) FILTER (WHERE units_sold > 0), SUM(units_sold), SUM(units_returned),
               COUNT(*) FILTER (WHERE is_covered AND units_sold > 0),
               COUNT(*) FILTER (WHERE is_covered AND units_sold = 0),
               COUNT(*) FILTER (WHERE NOT is_covered),
               COUNT(*) FILTER (WHERE NOT is_covered AND units_sold > 0),
               COALESCE(SUM(units_sold) FILTER (WHERE NOT is_covered), 0)
        FROM daily_sales
        """
    ).fetchall()[0]
    expected = manifest["reconciliation"]
    if (skus, observed, units) != (
        expected["eligible_skus"],
        expected["observed_eligible_sku_days"],
        expected["signed_units_by_disposition"]["eligible_sale"],
    ):
        raise ValueError(
            "The daily aggregate does not match the eligible totals in the input manifest"
        )
    if (covered_observed, covered_zero, unavailable) != APPROVED_COVERAGE_COUNTS:
        raise ValueError("Daily coverage counts differ from the PP-16 reference")
    return {
        "daily_rows": rows,
        "skus": skus,
        "observed_sku_days": observed,
        "eligible_units": units,
        "identified_physical_return_units": returns,
        "cancellation_units_in_input_audit": -expected["signed_units_by_disposition"][
            "cancellation"
        ],
        "first_source_day": first_day.isoformat(),
        "last_source_day": last_day.isoformat(),
        "covered_observed_days": covered_observed,
        "covered_zero_days": covered_zero,
        "unavailable_days": unavailable,
        "unavailable_observed_days": unavailable_observed,
        "units_preserved_on_unavailable_days": unavailable_units,
        "unit_mismatches_by_sku_and_day": 0,
    }


def build_candidate(input_file, input_manifest, parquet, version):
    with duckdb.connect() as database:
        database.read_parquet(str(input_file)).create_view("transactions")
        first_day, last_day = input_metrics(database, input_manifest)
        database.sql(
            QUERY.read_text(encoding="utf-8"), params={"release_version": version}
        ).write_parquet(str(parquet), compression="zstd")
        database.read_parquet(str(parquet)).create_view("daily_sales")
        validate_keys(database, version)
        validate_units(database)
        validate_coverage(database, first_day, last_day)
        return reconciliation(database, input_manifest, first_day, last_day)


def verify_repeat(destination, candidate, manifest):
    previous = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    existing_file = destination / "daily_sales.parquet"
    for field in ("version", "source", "transformation", "reconciliation"):
        if previous[field] != manifest[field]:
            raise ValueError(
                f"The repeated daily release differs in manifest field {field}"
            )
    existing_hash = sha256(existing_file)
    if existing_hash != previous["parquet"]["sha256"]:
        raise ValueError("Existing daily Parquet does not match its recorded SHA-256")
    if existing_hash == manifest["parquet"]["sha256"]:
        return "byte-identical repeat"
    with duckdb.connect() as database:
        database.read_parquet(str(existing_file)).create_view("daily_sales")
        validate_keys(database, manifest["version"])
        for first, second in ((existing_file, candidate), (candidate, existing_file)):
            difference = database.execute(
                "SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM read_parquet(?) LIMIT 1",
                [str(first), str(second)],
            ).fetchall()
            if difference:
                raise ValueError("The repeated daily release differs in logical rows")
    return "logically identical repeat"


def main():
    input_manifest, input_manifest_hash, input_file, contract_revision = (
        verified_input()
    )
    source_hash = input_manifest["parquet"]["sha256"]
    transformation = {
        "contract_sha256": contract_revision,
        "sql_sha256": text_revision(QUERY),
        "builder_sha256": text_revision(Path(__file__)),
    }
    revision = hashlib.sha256(
        json.dumps(transformation, sort_keys=True).encode()
    ).hexdigest()
    version = f"{INPUT_VERSION}-daily-{source_hash[:12]}-{revision[:12]}"
    DAILY_RELEASES.mkdir(parents=True, exist_ok=True)
    destination = DAILY_RELEASES / version
    with TemporaryDirectory(prefix=".daily-release-", dir=DAILY_RELEASES) as staging:
        staged = Path(staging) / version
        staged.mkdir()
        parquet = staged / "daily_sales.parquet"
        results = build_candidate(input_file, input_manifest, parquet, version)
        if (
            sha256(input_file) != source_hash
            or sha256(INPUT_RELEASE / "manifest.json") != input_manifest_hash
        ):
            raise ValueError(
                "The transaction Parquet or its manifest changed during aggregation"
            )
        manifest = {
            "version": version,
            "source": {
                "version": INPUT_VERSION,
                "parquet": input_file.relative_to(ROOT).as_posix(),
                "parquet_sha256": source_hash,
                "manifest_sha256": input_manifest_hash,
            },
            "transformation": transformation,
            "duckdb_version": duckdb.__version__,
            "parquet": {
                "file": parquet.name,
                "sha256": sha256(parquet),
                "bytes": parquet.stat().st_size,
                "fields": [{"name": name, "type": kind} for name, kind in DAILY_FIELDS],
            },
            "reconciliation": results,
        }
        (staged / "manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        if destination.exists():
            status = verify_repeat(destination, parquet, manifest)
        else:
            try:
                staged.rename(destination)
                status = "first validated export"
            except OSError:
                if not destination.is_dir():
                    raise
                status = verify_repeat(destination, parquet, manifest)
        print(f"{version}: {status}")
        print(
            f"Daily rows: {results['daily_rows']:,}; SKUs: {results['skus']:,}; "
            f"eligible units: {results['eligible_units']:,}; "
            f"SKU/date unit mismatches: {results['unit_mismatches_by_sku_and_day']:,}"
        )
        print(
            f"Covered with sales: {results['covered_observed_days']:,}; "
            f"covered zero: {results['covered_zero_days']:,}; "
            f"unavailable: {results['unavailable_days']:,}"
        )


if __name__ == "__main__":
    main()
