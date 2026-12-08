"""Support unclaimed community-nominated Pi apps and developer claim flow.

Revision ID: 0004_community_unclaimed_apps
Revises: 0003_incident_votes_and_pulse
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0004_community_unclaimed_apps"
down_revision: str | None = "0003_incident_votes_and_pulse"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "applications",
        "organization_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    op.add_column(
        "applications",
        sa.Column("is_claimed", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.add_column(
        "applications",
        sa.Column("nominated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_applications_nominated_by_user",
        "applications",
        "users",
        ["nominated_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_applications_nominated_by_user", "applications", type_="foreignkey")
    op.drop_column("applications", "nominated_by_user_id")
    op.drop_column("applications", "is_claimed")
    op.alter_column(
        "applications",
        "organization_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
