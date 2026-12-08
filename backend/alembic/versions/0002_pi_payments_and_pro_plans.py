"""Add pi_payments table and organization Pro plan columns.

Revision ID: 0002_pi_payments_and_pro_plans
Revises: 0001_initial_schema
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0002_pi_payments_and_pro_plans"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("plan", sa.String(length=20), nullable=False, server_default="free"),
    )
    op.add_column(
        "organizations",
        sa.Column("pro_expires_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint(
        "ck_organizations_plan",
        "organizations",
        "plan IN ('free', 'pro')",
    )

    op.create_table(
        "pi_payments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("pi_payment_id", sa.String(length=128), nullable=False),
        sa.Column("payer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("organization_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("application_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payment_type", sa.String(length=40), nullable=False),
        sa.Column("amount_pi", sa.Numeric(precision=18, scale=7), nullable=False),
        sa.Column("memo", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="created"),
        sa.Column("txid", sa.String(length=128), nullable=True),
        sa.Column(
            "metadata_json",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["payer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="SET NULL"),
        sa.CheckConstraint(
            "payment_type IN ('org_pro_upgrade', 'priority_bug_boost')",
            name="ck_pi_payments_type",
        ),
        sa.CheckConstraint(
            "status IN ('created', 'approved', 'completed', 'cancelled', 'failed')",
            name="ck_pi_payments_status",
        ),
        sa.CheckConstraint("amount_pi > 0", name="ck_pi_payments_amount_positive"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pi_payment_id"),
    )
    op.create_index("ix_pi_payments_payer", "pi_payments", ["payer_user_id", "created_at"])
    op.create_index("ix_pi_payments_org", "pi_payments", ["organization_id", "created_at"])
    op.execute(
        """
        CREATE TRIGGER trg_pi_payments_updated_at
        BEFORE UPDATE ON pi_payments
        FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_pi_payments_updated_at ON pi_payments;")
    op.drop_index("ix_pi_payments_org", table_name="pi_payments")
    op.drop_index("ix_pi_payments_payer", table_name="pi_payments")
    op.drop_table("pi_payments")
    op.drop_constraint("ck_organizations_plan", "organizations", type_="check")
    op.drop_column("organizations", "pro_expires_at")
    op.drop_column("organizations", "plan")
