# Foundation architecture

The batch path starts from a local workbook, writes versioned Parquet, and
uses DuckDB to derive daily product aggregates. PostgreSQL stores releases,
products, and daily sales. The Streamlit simulator will read the serving
schema and run policy comparisons in memory.

The initial Alembic revision defines the serving constraints and permits one
validated active release. Release, product, and sale date form the daily
lookup key. The synthetic test exercises the storage path twice against the
same database. The [data contract](data-contract.md) specifies eligibility,
coverage, and source reconciliation for the real-data import.
The [local Parquet runbook](../operations/retail-parquet.md) describes how to
build and reconcile a versioned transaction release.

GitHub integrates changes in `main`; the existing Streamlit preview tracks
`production`. Promote tested revisions only through the authorized release
flow. Both branches require PRs and prohibit force-push and deletion.
