# Local databases

The existing development containers were inspected in read-only mode.
PostgreSQL uses the `pgvector/pgvector:pg18` image, version 18.6 at inspection,
and volume `postgresql_data` at `/var/lib/postgresql`. Its database is
`shelftempo`, its development role is `shelftempo_app`, and it publishes port
5432. DuckDB 1.5.6 uses the local `duckdb:1.5.6-ivybridge` image and volume
`duckdb_data` at `/var/lib/duckdb`. The file is `shelftempo.duckdb`, and the
inspection UI maps container port 14213 to loopback port 4213.

Reuse existing containers when available. To reproduce the development storage
on a fresh machine, copy `.env.example` to the ignored `.env`, set a
development-only password, and use distinct container and volume names:

```powershell
docker run -d --name shelftempo-dev-postgres --env-file .env -p 127.0.0.1:5433:5432 --mount type=volume,source=shelftempo-dev-postgresql,target=/var/lib/postgresql pgvector/pgvector:pg18
docker run --rm -it --mount type=volume,source=shelftempo-dev-duckdb,target=/var/lib/duckdb --entrypoint duckdb duckdb/duckdb:1.5.6 /var/lib/duckdb/shelftempo.duckdb
```

The second command provides the DuckDB CLI. The existing inspection UI uses
the separate image described above. Keep development volumes for persistent
work. Use [Alembic](../../migrations/README.md) only after confirming the
target database.

For automated verification, the root Compose file starts PostgreSQL 18 in
`shelftempo-test` with temporary storage and no published port.
`python scripts/validate_serving_migration.py` exercises migrations and
repeat loading, then removes the disposable project. The GitHub Actions run
and the preflight evidence in PP-5 cover the two environments.
