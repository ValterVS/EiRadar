"""Preserve available notice titles without claiming an original language."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("evidence_revisions", sa.Column("localized_titles", JSONB(), nullable=True))
    op.execute("UPDATE sources SET connector_version = '2' WHERE id IN ('ted', 'pncp')")


def downgrade() -> None:
    op.execute("UPDATE sources SET connector_version = '1' WHERE id IN ('ted', 'pncp')")
    op.drop_column("evidence_revisions", "localized_titles")
