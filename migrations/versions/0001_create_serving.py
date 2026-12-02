"""Create the versioned serving schema."""

import sqlalchemy as sa
from alembic import op


revision = "0001_create_serving"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = "serving"


def upgrade():
    op.execute(sa.schema.CreateSchema(SCHEMA))
    op.create_table(
        "dataset_release",
        sa.Column("version", sa.Text(), primary_key=True),
        sa.Column("checksum", sa.String(64), nullable=False),
        sa.Column("pipeline_revision", sa.Text(), nullable=False),
        sa.Column("validation_status", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint(
            "checksum ~ '^[0-9a-fA-F]{64}$'", name="ck_release_checksum_sha256"
        ),
        sa.CheckConstraint(
            "validation_status IN ('pending', 'validated', 'failed')",
            name="ck_release_validation_status",
        ),
        sa.CheckConstraint(
            "NOT is_active OR validation_status = 'validated'",
            name="ck_release_active_validated",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "uq_dataset_release_active",
        "dataset_release",
        ["is_active"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("is_active"),
    )
    op.create_table(
        "product",
        sa.Column("release_version", sa.Text(), nullable=False),
        sa.Column("stock_code", sa.Text(), nullable=False),
        sa.Column("label", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("release_version", "stock_code", name="pk_product"),
        sa.ForeignKeyConstraint(
            ["release_version"],
            ["serving.dataset_release.version"],
            name="fk_product_release",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "daily_sales",
        sa.Column("release_version", sa.Text(), nullable=False),
        sa.Column("stock_code", sa.Text(), nullable=False),
        sa.Column("sale_date", sa.Date(), nullable=False),
        sa.Column("units_sold", sa.BigInteger(), nullable=False),
        sa.Column("units_returned", sa.BigInteger(), nullable=False),
        sa.Column("is_covered", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint(
            "release_version", "stock_code", "sale_date", name="pk_daily_sales"
        ),
        sa.ForeignKeyConstraint(
            ["release_version", "stock_code"],
            ["serving.product.release_version", "serving.product.stock_code"],
            name="fk_daily_sales_product",
        ),
        sa.CheckConstraint("units_sold >= 0", name="ck_daily_sales_units_sold"),
        sa.CheckConstraint("units_returned >= 0", name="ck_daily_sales_units_returned"),
        schema=SCHEMA,
    )


def downgrade():
    op.drop_table("daily_sales", schema=SCHEMA)
    op.drop_table("product", schema=SCHEMA)
    op.drop_table("dataset_release", schema=SCHEMA)
    op.execute(sa.schema.DropSchema(SCHEMA))
