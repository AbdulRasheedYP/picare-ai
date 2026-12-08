"""Initial schema for PiCare AI PostgreSQL + pgvector database.

Revision ID: 0001_initial_schema
Revises: None
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    op.execute(
        """
        CREATE OR REPLACE FUNCTION set_updated_at()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute("CREATE SEQUENCE IF NOT EXISTS tracking_ref_seq START 1;")

    op.create_table(
        "users",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("pi_uid", sa.String(128), nullable=False, unique=True),
        sa.Column("pi_username", sa.String(128), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "last_login_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_users_pi_username", "users", [sa.text("lower(pi_username)")])

    op.create_table(
        "organizations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column(
            "owner_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.execute(
        """
        CREATE TRIGGER trg_organizations_updated_at
        BEFORE UPDATE ON organizations FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )

    op.create_table(
        "organization_members",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column(
            "invited_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("organization_id", "user_id", name="uq_org_members_org_user"),
        sa.CheckConstraint(
            "role IN ('owner', 'admin', 'developer', 'viewer')",
            name="ck_org_members_role",
        ),
    )
    op.create_index("idx_org_members_user", "organization_members", ["user_id"])

    op.create_table(
        "applications",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("app_identifier", sa.String(64), nullable=False, unique=True),
        sa.Column("reporting_slug", sa.String(100), nullable=False, unique=True),
        sa.Column("pi_app_url", sa.String(500), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "settings",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text(
                """'{
                    "allowed_categories": [
                        "crash", "payment", "auth", "performance",
                        "ui_ux", "integration", "other"
                    ],
                    "collect_device_info_prompt": true
                }'::jsonb"""
            ),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_applications_org", "applications", ["organization_id"])
    op.execute(
        """
        CREATE TRIGGER trg_applications_updated_at
        BEFORE UPDATE ON applications FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )

    op.create_table(
        "incidents",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("severity", sa.String(20), nullable=False),
        sa.Column(
            "severity_overridden",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("status", sa.String(30), nullable=False, server_default="reported"),
        sa.Column("report_count", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "estimated_affected_users",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "assigned_to_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actual_cause", sa.Text(), nullable=True),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("centroid_embedding", Vector(768), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "category IN ('crash', 'payment', 'auth', 'performance', "
            "'ui_ux', 'integration', 'other')",
            name="ck_incidents_category",
        ),
        sa.CheckConstraint(
            "severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_incidents_severity",
        ),
        sa.CheckConstraint(
            "status IN ('reported', 'analysing', 'under_review', "
            "'in_progress', 'resolved', 'verified', 'closed')",
            name="ck_incidents_status",
        ),
        sa.CheckConstraint("report_count >= 0", name="ck_incidents_report_count"),
        sa.CheckConstraint("estimated_affected_users >= 0", name="ck_incidents_affected_users"),
    )
    op.create_index(
        "idx_incidents_app_status_sev",
        "incidents",
        ["application_id", "status", "severity", "created_at"],
    )
    op.execute(
        """
        CREATE INDEX idx_incidents_embedding_hnsw
        ON incidents USING hnsw (centroid_embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_incidents_updated_at
        BEFORE UPDATE ON incidents FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )

    op.create_table(
        "issue_reports",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "incident_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("incidents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "reporter_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("tracking_ref", sa.String(32), nullable=False, unique=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("steps_to_reproduce", sa.Text(), nullable=True),
        sa.Column("device_browser_info", postgresql.JSONB(), nullable=True),
        sa.Column(
            "device_info_consented",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("ai_status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("ai_error_message", sa.Text(), nullable=True),
        sa.Column("duplicate_confidence", sa.Float(), nullable=True),
        sa.Column(
            "duplicate_review_status",
            sa.String(20),
            nullable=False,
            server_default="none",
        ),
        sa.Column("embedding", Vector(768), nullable=True),
        sa.Column("status", sa.String(30), nullable=False, server_default="reported"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "category IN ('crash', 'payment', 'auth', 'performance', "
            "'ui_ux', 'integration', 'other')",
            name="ck_reports_category",
        ),
        sa.CheckConstraint(
            "ai_status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_reports_ai_status",
        ),
        sa.CheckConstraint(
            "duplicate_confidence IS NULL OR "
            "(duplicate_confidence >= 0.0 AND duplicate_confidence <= 1.0)",
            name="ck_reports_dup_confidence",
        ),
        sa.CheckConstraint(
            "duplicate_review_status IN "
            "('none', 'auto_linked', 'needs_review', 'confirmed', 'split')",
            name="ck_reports_dup_review_status",
        ),
        sa.CheckConstraint(
            "status IN ('reported', 'analysing', 'under_review', "
            "'in_progress', 'resolved', 'verified', 'closed')",
            name="ck_reports_status",
        ),
    )
    op.create_index("idx_reports_app_created", "issue_reports", ["application_id", "created_at"])
    op.create_index("idx_reports_incident", "issue_reports", ["incident_id"])
    op.create_index("idx_reports_reporter", "issue_reports", ["reporter_user_id", "created_at"])
    op.create_index(
        "idx_reports_app_dup_review",
        "issue_reports",
        ["application_id", "duplicate_review_status"],
    )
    op.execute(
        """
        CREATE INDEX idx_reports_embedding_hnsw
        ON issue_reports USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64);
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_issue_reports_updated_at
        BEFORE UPDATE ON issue_reports FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """
    )

    op.create_table(
        "report_attachments",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "report_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("issue_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(512), nullable=False, unique=True),
        sa.Column("mime_type", sa.String(50), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("exif_stripped", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "mime_type IN ('image/png', 'image/jpeg', 'image/webp')",
            name="ck_attachments_mime_type",
        ),
        sa.CheckConstraint(
            "file_size_bytes > 0 AND file_size_bytes <= 5242880",
            name="ck_attachments_file_size",
        ),
    )
    op.create_index("idx_attachments_report", "report_attachments", ["report_id"])

    op.create_table(
        "report_followups",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "report_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("issue_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "author_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("author_role", sa.String(20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "author_role IN ('reporter', 'developer')",
            name="ck_followups_author_role",
        ),
    )
    op.create_index("idx_followups_report_created", "report_followups", ["report_id", "created_at"])

    op.create_table(
        "ai_investigations",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "report_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("issue_reports.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("structured_summary", sa.Text(), nullable=False),
        sa.Column(
            "confirmed_facts",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "missing_information",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "ai_hypotheses",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("recommended_severity", sa.String(20), nullable=False),
        sa.Column("severity_reasoning", sa.Text(), nullable=False),
        sa.Column(
            "debugging_steps",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "potential_solutions",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "verification_checklist",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column("model_name", sa.String(64), nullable=False),
        sa.Column("prompt_version", sa.String(32), nullable=False, server_default="v1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "recommended_severity IN ('critical', 'high', 'medium', 'low')",
            name="ck_ai_investigations_severity",
        ),
    )
    op.create_index("idx_ai_investigations_app", "ai_investigations", ["application_id"])

    op.create_table(
        "audit_logs",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "organization_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "application_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("applications.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "actor_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("target_type", sa.String(50), nullable=False),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "metadata",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("idx_audit_org_created", "audit_logs", ["organization_id", "created_at"])
    op.create_index("idx_audit_app_created", "audit_logs", ["application_id", "created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("ai_investigations")
    op.drop_table("report_followups")
    op.drop_table("report_attachments")
    op.drop_table("issue_reports")
    op.drop_table("incidents")
    op.drop_table("applications")
    op.drop_table("organization_members")
    op.drop_table("organizations")
    op.drop_table("users")
    op.execute("DROP SEQUENCE IF EXISTS tracking_ref_seq;")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at();")
