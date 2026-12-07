# ShelfTempo project summary

ShelfTempo will compare two replenishment policies for one historical SKU.
Using the same daily sales history and delivery assumptions, users will compare
lost units, average inventory, and modeled cost.

## Verified foundation

- The source workbook opened read-only. The preflight recorded its SHA-256,
  both transaction sheets, and their headers.
- A synthetic DuckDB fixture carried two sales of two and three units through
  Parquet and a verified file transfer. The daily CSV contained one row with
  five units.
- Two PostgreSQL loads each produced one row with five units. The preflight
  used session-local temporary tables and rolled back the transaction.
- The owner verified preliminary Neon reads in the SQL Editor and through
  direct and pooled TLS connections.

See [PP-5](https://renahangil.atlassian.net/browse/PP-5) for the preflight
evidence and [PP-3](https://renahangil.atlassian.net/browse/PP-3) for the
foundation work.

The integrated CI checks a clean install, the preview, the serving migration,
and two synthetic loads into a disposable PostgreSQL database. See
[PP-11](https://renahangil.atlassian.net/browse/PP-11) for the CI evidence.

## Next data engineering work

The data engineering phase will profile the workbook, produce versioned
Parquet and daily aggregates, and reconcile the local serving release. The
full data import, simulator, and public release have their own acceptance
checks.

Preflight Neon connectivity covered the existing role and connection routes.
Staging isolation and serving-table access for a dedicated reader will be
verified during staging. See [accessibility](ACCESSIBILITY.md) for the
planned local and staging checks.
