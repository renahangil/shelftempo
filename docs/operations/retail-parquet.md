# Build the Online Retail II Parquet release

Use Python 3.13 from the repository root. Install the batch dependencies into
the project's virtual environment and run the builder:

```powershell
uv pip install --python .venv/Scripts/python.exe -e '.[ingestion]'
& .venv/Scripts/python.exe scripts/build_retail_parquet.py
```

The source must be the verified workbook at
`data/raw/online_retail_II.xlsx`. If the local profiling manifest from PP-15
is available, the builder copies its source verification dates into the new
manifest. An undocumented retrieval date stays blank.

The builder reads both worksheets in order and reconciles the period shared
by the two sheets before making the release visible. It preserves each
source row's sheet, Excel row number, disposition, and original stock code.
Rows retained for the overlap audit are marked `overlap_copy`. Downstream
sales aggregates select only `eligible_sale`. Invoice and customer
identifiers are omitted from the Parquet. See the
[data contract](../architecture/data-contract.md) for the classification and
coverage rules.

Each local release directory under `data/processed/releases/` contains
`transactions.parquet` and `manifest.json`. The version is derived from the
source, contract, and builder SHA-256 values. The manifest records the
source details, per-sheet row counts, Parquet schema and checksum, tool
versions, and reconciliation by disposition and reason. DuckDB checks source
row uniqueness and compares the XLSX and Parquet totals by sheet,
disposition, and reason and by eligible SKU and sale date.

Run the same command twice to verify reproducibility. When a release already
exists, the builder verifies the published file against its manifest and
compares the regenerated file and reconciliation against it. A regenerated
file with equivalent rows and a different encoding can pass a logical
comparison. A difference in records or totals fails the command. A candidate
that fails validation cannot replace an existing release.

## Build the daily sales aggregate

Run the DuckDB aggregation against the approved transaction release after
the source Parquet and its manifest are available locally.

```powershell
& .venv/Scripts/python.exe scripts/build_daily_sales.py
```

The query in `scripts/sql/build_daily_sales.sql` reads the transaction
Parquet and builds a calendar from each SKU's first eligible sale through
its last. A day inside the source boundaries is covered when at least one
SKU has an eligible sale. Days without retailer activity and both source
boundaries are unavailable. Quantities observed on the boundaries remain in
the output. The `is_covered` field distinguishes an unavailable zero from
a covered zero. Cancellation units remain in the input audit and
`units_returned` records only independently identified physical returns.

The builder writes `daily_sales.parquet` and `manifest.json` under a
versioned directory in `data/processed/daily/`. The manifest links the
transaction release and records the SQL revision, checksum, output schema,
coverage counts, and eligible units. Validation compares sales units by SKU
and date with the input Parquet and checks daily key uniqueness, calendar
spans, and coverage flags. Run the same command twice to verify the repeat
against the first validated release.
