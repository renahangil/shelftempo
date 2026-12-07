"""Read the active validated dataset from PostgreSQL."""

import json
import os
import subprocess
from dataclasses import dataclass
from datetime import date, timedelta

import certifi
import psycopg

from shelftempo.local_postgres import PSQL, variables


MAX_WINDOW_DAYS = 366
DATABASE_URL_ENV = "SHELFTEMPO_DATABASE_URL"

CATALOG = """
SELECT json_build_object('version', release.version, 'products', (
    SELECT json_agg(json_build_array(p.stock_code, p.label, bounds.first_day,
                                    bounds.last_day) ORDER BY p.stock_code COLLATE "C")
    FROM serving.product AS p
    CROSS JOIN LATERAL (
        SELECT min(sale_date) AS first_day, max(sale_date) AS last_day
        FROM serving.daily_sales
        WHERE release_version = p.release_version AND stock_code = p.stock_code
    ) AS bounds
    WHERE p.release_version = release.version AND bounds.first_day IS NOT NULL
))
FROM serving.dataset_release AS release
WHERE release.is_active AND release.validation_status = 'validated';
"""

WINDOW = """
SELECT coalesce(json_agg(json_build_array(sale_date, units_sold, is_covered)
                         ORDER BY sale_date) FILTER (WHERE sale_date IS NOT NULL), '[]')
FROM serving.dataset_release AS release
LEFT JOIN serving.daily_sales AS sales
    ON sales.release_version = release.version AND sales.stock_code = :'stock_code'
   AND sales.sale_date BETWEEN :'first_day'::date AND :'last_day'::date
WHERE release.version = :'release_version'
  AND release.is_active AND release.validation_status = 'validated'
GROUP BY release.version;
"""


class ServingUnavailable(Exception):
    """The serving database could not be read."""


@dataclass(frozen=True)
class Product:
    stock_code: str
    label: str
    first_day: date
    last_day: date


@dataclass(frozen=True)
class Catalog:
    version: str
    products: tuple[Product, ...]


@dataclass(frozen=True)
class SalesDay:
    day: date
    units: int | None


def _read_json(statement: str, **values):
    database_url = os.getenv(DATABASE_URL_ENV)
    if database_url:
        return _read_remote_json(database_url, statement, values)

    query = (
        "BEGIN READ ONLY;\nSET LOCAL statement_timeout = '5s';\n"
        f"{statement}\nROLLBACK;\n"
    )
    try:
        result = subprocess.run(
            PSQL + variables(**values),
            input=query.encode("utf-8"),
            capture_output=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ServingUnavailable from error
    return json.loads(result.stdout) if result.stdout.strip() else None


def _read_remote_json(database_url, statement, values):
    for name in values:
        statement = statement.replace(f":'{name}'", f"%({name})s")
    try:
        with psycopg.connect(
            database_url,
            connect_timeout=5,
            sslmode="verify-full",
            sslrootcert=certifi.where(),
            channel_binding="require",
        ) as connection:
            connection.read_only = True
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL statement_timeout = '5s'")
                cursor.execute(statement, values or None)
                row = cursor.fetchone()
    except (psycopg.Error, ValueError):
        raise ServingUnavailable from None
    return row[0] if row is not None else None


def load_catalog() -> Catalog | None:
    """List SKUs and date bounds from the active validated release."""
    payload = _read_json(CATALOG)
    if payload is None:
        return None
    return Catalog(
        payload["version"],
        tuple(
            Product(code, label, date.fromisoformat(first), date.fromisoformat(last))
            for code, label, first, last in payload["products"] or []
        ),
    )


def load_window(
    release_version: str, stock_code: str, first_day: date, last_day: date
) -> tuple[SalesDay, ...] | None:
    """Return one item per day, or None when the selected release is inactive."""
    day_count = (last_day - first_day).days + 1
    if not 1 <= day_count <= MAX_WINDOW_DAYS:
        raise ValueError(f"Choose a range of 1 to {MAX_WINDOW_DAYS} days.")
    rows = _read_json(
        WINDOW,
        release_version=release_version,
        stock_code=stock_code,
        first_day=first_day,
        last_day=last_day,
    )
    if rows is None:
        return None
    covered = {date.fromisoformat(day): units for day, units, valid in rows if valid}
    dates = (first_day + timedelta(days=offset) for offset in range(day_count))
    return tuple(SalesDay(day, covered.get(day)) for day in dates)
