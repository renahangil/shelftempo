"""Run migrations with an explicit database URL or emit PostgreSQL SQL."""

import os

from alembic import context
from sqlalchemy import create_engine, pool


if context.is_offline_mode():
    context.configure(dialect_name="postgresql")
    with context.begin_transaction():
        context.run_migrations()
else:
    url = os.environ.get("SHELFTEMPO_MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError(
            "Set SHELFTEMPO_MIGRATION_DATABASE_URL for online migrations"
        )
    engine = create_engine(url, poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()
