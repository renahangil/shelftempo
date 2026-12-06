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

## Load the local serving release

The real-data load uses a dedicated `shelftempo-serving` container and
`shelftempo-serving-data` volume. It uses only the Unix socket inside the
container. The container has no network and publishes no ports. Create it
once with the locally available PostgreSQL image.

```powershell
docker run -d --pull never --name shelftempo-serving --label org.shelftempo.role=local-serving --network none --shm-size 256m --mount type=volume,source=shelftempo-serving-data,target=/var/lib/postgresql --env POSTGRES_DB=shelftempo_serving --env POSTGRES_USER=shelftempo_serving --env POSTGRES_HOST_AUTH_METHOD=trust --env 'POSTGRES_INITDB_ARGS=--auth-local=trust --auth-host=reject' pgvector/pgvector:pg18 postgres -c 'listen_addresses='
```

Run the publisher once PostgreSQL is ready and the daily release and its
source transaction Parquet are available. The virtual environment needs
the `ingestion` and `migrations` dependency groups.

```powershell
& .venv/Scripts/python.exe scripts/publish_local_serving.py --verify-repeat
```

The publisher checks the container, socket, database, Alembic revision, and
input manifests. It applies the existing migration to an empty serving
database. Product labels follow the contract using eligible transaction
descriptions. The batch stages products and daily rows and verifies their
values before switching the active release in the same transaction. It
then reads back all committed daily keys and values, and verifies a bounded
SKU/date lookup and its query plan. The repeat option verifies both loads
against the daily Parquet. The report stays under `data/processed/serving/`.

The PostgreSQL integration validator simulates a disconnect before commit
with synthetic rows and verifies that the prior active release remains
available.
