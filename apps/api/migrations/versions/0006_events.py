"""Create the event catalogue and inventory constraints."""

import sqlalchemy as sa
from alembic import op

revision = "0006_events"
down_revision = "0005_demo_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("venue", sa.String(160), nullable=False),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("category", sa.String(16), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ticket_price", sa.Numeric(10, 2), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("available_seats", sa.Integer(), nullable=False),
        sa.Column("poster_url", sa.String(2048)),
        sa.Column("banner_url", sa.String(2048)),
        sa.Column("is_simulated", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("code", name="uq_events_code"),
        sa.CheckConstraint("code = upper(btrim(code))", name="ck_events_code"),
        sa.CheckConstraint("ticket_price BETWEEN 0 AND 99999999.99", name="ck_events_price"),
        sa.CheckConstraint("capacity BETWEEN 1 AND 1000000", name="ck_events_capacity"),
        sa.CheckConstraint("available_seats BETWEEN 0 AND capacity", name="ck_events_inventory"),
        sa.CheckConstraint(
            "category IN ('movie', 'concert', 'comedy', 'sports', 'conference', 'theatre')",
            name="ck_events_category",
        ),
    )
    op.create_index("ix_events_start_code", "events", ["starts_at", "code"])
    op.create_index("ix_events_category_start", "events", ["category", "starts_at"])


def downgrade() -> None:
    op.drop_table("events")
