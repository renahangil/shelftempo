# Serving migrations

Install the migration tools from the repository root with
`python -m pip install ".[migrations]"`. With the PostgreSQL and DuckDB test
images available locally, run `python scripts/validate_serving_migration.py`.
The validator renders Alembic SQL and applies it through `psql` in the
disposable `shelftempo-test` Compose project. It requires that project to be
stopped before starting. It loads the same DuckDB aggregate twice from a
synthetic Parquet fixture and checks the serving key, row count, and totals.

Generate PostgreSQL SQL without connecting to a database:

```text
python -m alembic upgrade head --sql
python -m alembic downgrade head:base --sql
```

For an authorized online migration, set `SHELFTEMPO_MIGRATION_DATABASE_URL`
through the environment's secret mechanism. Use a SQLAlchemy
`postgresql+psycopg` URL, verify the target, then run
`python -m alembic upgrade head`. The initial downgrade removes all serving
data. Use it only with a disposable database or explicit owner approval.

The serving key is the dataset release, stock code, and sale date. A release
must be validated before activation. To switch releases, deactivate the old
release and activate the new one in the same transaction. Daily sales keep
sold units, returned units, and coverage as separate fields.
