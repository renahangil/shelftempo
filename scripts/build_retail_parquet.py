"""Build and reconcile the local Online Retail II transaction release."""

import hashlib
import json
import math
import platform
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import openpyxl
import pyarrow as pa
import pyarrow.parquet as pq


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/raw/online_retail_II.xlsx"
PROFILE = ROOT / "data/processed/profiling/source_manifest.json"
RELEASES = ROOT / "data/processed/releases"
CONTRACT = ROOT / "docs/architecture/data-contract.md"
SOURCE_SHA256 = "bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980"
SOURCE_URL = "https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii"
HEADERS = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)
SHEET_ROWS = {"Year 2009-2010": 525_461, "Year 2010-2011": 541_910}
OVERLAP_START = date(2010, 12, 1)
OVERLAP_END = date(2010, 12, 9)
OVERLAP_ROWS = 22_523
EXPECTED_ELIGIBLE = (1_015_088, 11_221_957, 4_725)
EXPECTED_TOTALS = {
    "adjustment": (70, 8),
    "cancellation": (17_974, -469_882),
    "eligible_sale": EXPECTED_ELIGIBLE[:2],
    "non_merchandise": (5_725, 15_437),
    "overlap_copy": (OVERLAP_ROWS, 166_648),
    "quarantine": (3_409, -569_330),
    "zero_price": (2_582, 243_654),
}
MERCHANDISE_PATTERN = re.compile(r"[0-9]{5}[A-Z]*")
INVOICE_PATTERN = re.compile(r"C?[0-9]{6}")
VOUCHER_PATTERN = re.compile(r"GIFT_0001_[0-9]+")
MERCHANDISE_EXCEPTIONS = frozenset(
    """
    DCGS0003 DCGS0004 DCGS0037 DCGS0041 DCGS0044 DCGS0058
    DCGS0062 DCGS0066N DCGS0068 DCGS0069 DCGS0070 DCGS0072
    DCGS0075 DCGS0076 DCGSSBOY DCGSSGIRL PADS SP1002
    """.split()
)
NON_MERCHANDISE = frozenset(
    {
        "AMAZONFEE",
        "B",
        "BANK CHARGES",
        "C2",
        "D",
        "DOT",
        "M",
        "POST",
        "S",
        "TEST001",
        "TEST002",
    }
)
SCHEMA = pa.schema(
    [
        pa.field("source_sheet", pa.string(), nullable=False),
        pa.field("source_row", pa.int64(), nullable=False),
        pa.field("source_stock_code", pa.string()),
        pa.field("stock_code", pa.string()),
        pa.field("description", pa.string()),
        pa.field("invoice_timestamp", pa.timestamp("us")),
        pa.field("sale_date", pa.date32()),
        pa.field("quantity", pa.int64()),
        pa.field("unit_price", pa.float64()),
        pa.field("disposition", pa.string(), nullable=False),
        pa.field("reason", pa.string()),
        pa.field("duplicate_candidate", pa.bool_(), nullable=False),
    ]
)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def text_revision(path):
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def identifier(value):
    if isinstance(value, str):
        return value.strip().upper() or None
    if type(value) is int or (type(value) is float and value.is_integer()):
        return str(int(value))
    return None


def classify(invoice, stock_code, sale_date, quantity, price):
    for field, value in (
        ("date", sale_date),
        ("stock_code", stock_code),
        ("invoice", invoice),
        ("quantity", quantity),
        ("price", price),
    ):
        if value is None:
            return "quarantine", f"invalid_{field}"
    if stock_code in {"ADJUST", "ADJUST2"}:
        return "adjustment", "explicit_adjustment_code"
    if stock_code in NON_MERCHANDISE or VOUCHER_PATTERN.fullmatch(stock_code):
        return "non_merchandise", "non_sale_code"
    if not (
        MERCHANDISE_PATTERN.fullmatch(stock_code)
        or stock_code in MERCHANDISE_EXCEPTIONS
    ):
        return "quarantine", "unknown_merchandise_code"
    if not INVOICE_PATTERN.fullmatch(invoice):
        return "quarantine", "unsupported_invoice_identifier"
    if invoice.startswith("C"):
        if quantity < 0:
            return "cancellation", "cancellation_invoice"
        return "quarantine", "cancellation_sign_conflict"
    if quantity <= 0:
        reason = "unresolved_negative_quantity" if quantity < 0 else "zero_quantity"
        return "quarantine", reason
    if price > 0:
        return "eligible_sale", None
    if price == 0:
        return "zero_price", "zero_sale_price"
    return "quarantine", "negative_price"


def append_batch(writer, batch):
    writer.write_table(pa.Table.from_pylist(batch, schema=SCHEMA))
    batch.clear()


def read_sheet(sheet, writer, overlap, is_later_sheet, tallies, daily):
    rows = sheet.iter_rows(values_only=True)
    if next(rows, None) != HEADERS:
        raise ValueError(f"Unexpected workbook headers in {sheet.title}")
    count = 0
    first = last = None
    seen = set()
    batch = []
    for row_number, cells in enumerate(rows, start=2):
        invoice, raw_code, description, quantity, timestamp, price, _, _ = cells
        stock_code = identifier(raw_code)
        timestamp = timestamp if isinstance(timestamp, datetime) else None
        sale_date = timestamp.date() if timestamp is not None else None
        quantity = quantity if type(quantity) is int else None
        price = price if type(price) in (int, float) and math.isfinite(price) else None
        fingerprint = hashlib.sha256(repr(cells).encode("utf-8")).digest()
        in_overlap = sale_date is not None and OVERLAP_START <= sale_date <= OVERLAP_END
        is_copy = is_later_sheet and in_overlap
        if in_overlap:
            overlap[fingerprint] += 1
        duplicate = False
        if is_copy:
            disposition, reason = "overlap_copy", "matching_later_sheet_occurrence"
        else:
            duplicate = fingerprint in seen
            seen.add(fingerprint)
            disposition, reason = classify(
                invoice=identifier(invoice),
                stock_code=stock_code,
                sale_date=sale_date,
                quantity=quantity,
                price=price,
            )
        bucket = tallies.setdefault((sheet.title, disposition, reason), [0, 0, 0, 0, 0])
        bucket[0] += 1
        bucket[1] += quantity or 0
        bucket[2] += quantity is None
        bucket[3] += duplicate
        bucket[4] += (quantity or 0) if duplicate else 0
        if disposition == "eligible_sale":
            daily[stock_code, sale_date] += quantity
        if timestamp is not None:
            first = timestamp if first is None else min(first, timestamp)
            last = timestamp if last is None else max(last, timestamp)
        count += 1
        batch.append(
            {
                "source_sheet": sheet.title,
                "source_row": row_number,
                "source_stock_code": None if raw_code is None else str(raw_code),
                "stock_code": stock_code,
                "description": description if isinstance(description, str) else None,
                "invoice_timestamp": timestamp,
                "sale_date": sale_date,
                "quantity": quantity,
                "unit_price": price,
                "disposition": disposition,
                "reason": reason,
                "duplicate_candidate": duplicate,
            }
        )
        if len(batch) == 25_000:
            append_batch(writer, batch)
    if batch:
        append_batch(writer, batch)
    if count != SHEET_ROWS[sheet.title] or first is None:
        raise ValueError(f"Unexpected count or date coverage in {sheet.title}")
    return {
        "name": sheet.title,
        "rows": count,
        "headers": list(HEADERS),
        "first_timestamp": first.isoformat(),
        "last_timestamp": last.isoformat(),
    }


def export_workbook(destination):
    tallies, daily = {}, Counter()
    overlaps = [Counter(), Counter()]
    workbook = openpyxl.load_workbook(SOURCE, read_only=True, data_only=True)
    try:
        if workbook.sheetnames != list(SHEET_ROWS):
            raise ValueError("Unexpected workbook sheets or sheet order")
        sheets = []
        with pq.ParquetWriter(destination, SCHEMA, compression="zstd") as writer:
            for index, sheet in enumerate(workbook.worksheets):
                sheet_info = read_sheet(
                    sheet, writer, overlaps[index], index == 1, tallies, daily
                )
                sheets.append(sheet_info)
                print(
                    f"Read {sheet_info['name']}: {sheet_info['rows']:,} source rows",
                    flush=True,
                )
    finally:
        workbook.close()
    if overlaps[0] != overlaps[1] or overlaps[0].total() != OVERLAP_ROWS:
        raise ValueError("Workbook overlap differs from the approved occurrence counts")
    return sheets, tallies, daily


def validate_parquet(parquet, tallies, daily):
    if not pq.read_schema(parquet).equals(SCHEMA):
        raise ValueError("Parquet schema differs from the transaction contract")
    with duckdb.connect() as database:
        relation = database.read_parquet(str(parquet))
        relation.create_view("transactions")
        unique_rows = database.execute(
            "SELECT COUNT(*), COUNT(DISTINCT (source_sheet, source_row)) FROM transactions"
        ).fetchone()
        if unique_rows != (sum(SHEET_ROWS.values()),) * 2:
            raise ValueError("Parquet has missing or repeated source row identifiers")
        groups = database.execute(
            """
            SELECT source_sheet, disposition, reason, COUNT(*), COALESCE(SUM(quantity), 0),
                   COUNT(*) FILTER (WHERE quantity IS NULL),
                   COUNT(*) FILTER (WHERE duplicate_candidate),
                   COALESCE(SUM(quantity) FILTER (WHERE duplicate_candidate), 0)
            FROM transactions
            GROUP BY source_sheet, disposition, reason
            """
        ).fetchall()
        if {tuple(group[:3]): list(group[3:]) for group in groups} != tallies:
            raise ValueError(
                "Parquet differs from the XLSX by sheet, disposition, or reason"
            )
        rows = database.execute(
            """
            SELECT stock_code, sale_date, SUM(quantity)
            FROM transactions
            WHERE disposition = 'eligible_sale'
            GROUP BY stock_code, sale_date
            """
        ).fetchall()
        if {(code, day): units for code, day, units in rows} != daily:
            raise ValueError(
                "Eligible unit totals differ between XLSX and Parquet by SKU and date"
            )


def reconciliation(tallies, daily):
    rows = Counter()
    units = Counter()
    by_sheet = []
    for (sheet, disposition, reason), counts in sorted(
        tallies.items(), key=lambda item: (item[0][0], item[0][1], item[0][2] or "")
    ):
        count, signed_units, invalid_quantity, duplicates, duplicate_units = counts
        rows[disposition] += count
        units[disposition] += signed_units
        by_sheet.append(
            {
                "sheet": sheet,
                "disposition": disposition,
                "reason": reason,
                "rows": count,
                "signed_units": signed_units,
                "unparseable_quantities": invalid_quantity,
                "duplicate_candidates": duplicates,
                "duplicate_candidate_signed_units": duplicate_units,
            }
        )
    if {kind: (count, units[kind]) for kind, count in rows.items()} != EXPECTED_TOTALS:
        raise ValueError(
            "XLSX dispositions or signed units differ from the PP-16 reference"
        )
    eligible_skus = len({code for code, _ in daily})
    if (rows["eligible_sale"], sum(daily.values()), eligible_skus) != EXPECTED_ELIGIBLE:
        raise ValueError("Eligible XLSX totals differ from the PP-16 reference")
    return {
        "source_rows": rows.total(),
        "source_signed_units": units.total(),
        "overlap_copy_rows": rows["overlap_copy"],
        "retained_rows": rows.total() - rows["overlap_copy"],
        "retained_signed_units": units.total() - units["overlap_copy"],
        "rows_by_disposition": dict(rows),
        "signed_units_by_disposition": dict(units),
        "eligible_skus": eligible_skus,
        "observed_eligible_sku_days": len(daily),
        "identified_physical_return_units": 0,
        "return_note": "Source has no verified indicator of physical returns.",
        "by_sheet_disposition_and_reason": by_sheet,
    }


def source_dates():
    if not PROFILE.is_file():
        return {"original_retrieval_date": None, "local_copy_verified_on": None}
    source = json.loads(PROFILE.read_text(encoding="utf-8"))["source"]
    if source["sha256"].lower() != SOURCE_SHA256:
        raise ValueError("The local profiling manifest describes a different workbook")
    return {
        "original_retrieval_date": source.get("original_retrieval_date"),
        "local_copy_verified_on": source.get("local_copy_verified_on"),
    }


def verify_repeat(existing, candidate, manifest):
    published = json.loads((existing / "manifest.json").read_text(encoding="utf-8"))
    previous_file = existing / "transactions.parquet"
    for field in (
        "version",
        "contract_sha256",
        "pipeline_sha256",
        "sheets",
        "reconciliation",
    ):
        if published[field] != manifest[field]:
            raise ValueError(f"Repeat generation differs in manifest field {field}")
    previous_hash = sha256(previous_file)
    if previous_hash != published["parquet"]["sha256"]:
        raise ValueError("Existing release does not match its recorded Parquet SHA-256")
    if previous_hash == manifest["parquet"]["sha256"]:
        return "byte-identical repeat"
    if not pq.read_schema(previous_file).equals(SCHEMA):
        raise ValueError("Existing release schema differs from the repeated export")
    with duckdb.connect() as database:
        for first, second in ((previous_file, candidate), (candidate, previous_file)):
            difference = database.execute(
                "SELECT * FROM read_parquet(?) EXCEPT ALL SELECT * FROM read_parquet(?) LIMIT 1",
                [str(first), str(second)],
            ).fetchone()
            if difference is not None:
                raise ValueError("Repeated export differs in logical Parquet rows")
    return "logically identical repeat"


def main():
    if sha256(SOURCE) != SOURCE_SHA256:
        raise ValueError("Workbook SHA-256 differs from the approved PP-15 source")
    contract_revision = text_revision(CONTRACT)
    pipeline_revision = text_revision(Path(__file__))
    revision = hashlib.sha256(
        f"{contract_revision}:{pipeline_revision}".encode()
    ).hexdigest()
    version = f"online-retail-ii-{SOURCE_SHA256[:12]}-{revision[:12]}"
    source = {
        "url": SOURCE_URL,
        "doi": "10.24432/C5CG6D",
        "license": "CC BY 4.0",
        "relative_path": SOURCE.relative_to(ROOT).as_posix(),
        "sha256": SOURCE_SHA256,
        "bytes": SOURCE.stat().st_size,
        **source_dates(),
    }
    RELEASES.mkdir(parents=True, exist_ok=True)
    destination = RELEASES / version
    with TemporaryDirectory(prefix=".retail-release-", dir=RELEASES) as staging:
        staged = Path(staging) / version
        staged.mkdir()
        parquet = staged / "transactions.parquet"
        sheets, tallies, daily = export_workbook(parquet)
        if sha256(SOURCE) != SOURCE_SHA256:
            raise ValueError("Workbook changed while being read")
        results = reconciliation(tallies, daily)
        validate_parquet(parquet, tallies, daily)
        manifest = {
            "version": version,
            "contract_sha256": contract_revision,
            "pipeline_sha256": pipeline_revision,
            "source": source,
            "sheets": sheets,
            "software": {
                "python": platform.python_version(),
                "openpyxl": openpyxl.__version__,
                "pyarrow": pa.__version__,
                "duckdb": duckdb.__version__,
            },
            "parquet": {
                "file": parquet.name,
                "sha256": sha256(parquet),
                "bytes": parquet.stat().st_size,
                "fields": [
                    {
                        "name": field.name,
                        "type": str(field.type),
                        "nullable": field.nullable,
                    }
                    for field in SCHEMA
                ],
            },
            "reconciliation": results,
        }
        manifest_text = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        (staged / "manifest.json").write_text(manifest_text, encoding="utf-8")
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
            f"XLSX rows: {results['source_rows']:,}; retained: {results['retained_rows']:,}"
        )
        print(
            f"Eligible units: {results['signed_units_by_disposition']['eligible_sale']:,}; "
            f"SKUs: {results['eligible_skus']:,}; "
            f"observed SKU-days: {results['observed_eligible_sku_days']:,}"
        )


if __name__ == "__main__":
    main()
