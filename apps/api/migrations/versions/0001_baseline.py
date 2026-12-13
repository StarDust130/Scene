"""Establish the Phase 1 migration baseline.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-13

No business tables exist yet. Later phases add revisions on top of this one.
"""

from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the Alembic version table only."""


def downgrade() -> None:
    """Remove the baseline; there are no schema objects to drop."""
