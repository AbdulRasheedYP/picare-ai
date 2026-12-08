"""reporting.models: SQLAlchemy ORM models owned exclusively by the reporting module."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class IssueReport(Base):
    """Individual customer-submitted issue report via an app's Reporting Portal."""

    __tablename__ = "issue_reports"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("gen_random_uuid()"),
    )
    application_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    incident_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="SET NULL"),
        nullable=True,
    )
    reporter_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    tracking_ref: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    steps_to_reproduce: Mapped[str | None] = mapped_column(Text, nullable=True)
    device_browser_info: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    device_info_consented: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    ai_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", server_default="pending"
    )
    ai_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    duplicate_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    duplicate_review_status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="none", server_default="none"
    )
    embedding: Mapped[Any] = mapped_column(Vector(768), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default="reported", server_default="reported"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "category IN ('crash', 'payment', 'auth', 'performance', "
            "'ui_ux', 'integration', 'other')",
            name="ck_reports_category",
        ),
        CheckConstraint(
            "ai_status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_reports_ai_status",
        ),
        CheckConstraint(
            "duplicate_confidence IS NULL OR "
            "(duplicate_confidence >= 0.0 AND duplicate_confidence <= 1.0)",
            name="ck_reports_dup_confidence",
        ),
        CheckConstraint(
            "duplicate_review_status IN "
            "('none', 'auto_linked', 'needs_review', 'confirmed', 'split')",
            name="ck_reports_dup_review_status",
        ),
        CheckConstraint(
            "status IN ('reported', 'analysing', 'under_review', "
            "'in_progress', 'resolved', 'verified', 'closed')",
            name="ck_reports_status",
        ),
        Index("idx_reports_app_created", "application_id", "created_at"),
        Index("idx_reports_incident", "incident_id"),
        Index("idx_reports_reporter", "reporter_user_id", "created_at"),
        Index("idx_reports_app_dup_review", "application_id", "duplicate_review_status"),
    )


class ReportAttachment(Base):
    """Sanitized screenshot attachment belonging to an issue report."""

    __tablename__ = "report_attachments"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("gen_random_uuid()"),
    )
    report_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("issue_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    application_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    exif_stripped: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "mime_type IN ('image/png', 'image/jpeg', 'image/webp')",
            name="ck_attachments_mime_type",
        ),
        CheckConstraint(
            "file_size_bytes > 0 AND file_size_bytes <= 5242880",
            name="ck_attachments_file_size",
        ),
        Index("idx_attachments_report", "report_id"),
    )


class ReportFollowup(Base):
    """Public updates or internal technical notes attached to an issue report."""

    __tablename__ = "report_followups"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("gen_random_uuid()"),
    )
    report_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("issue_reports.id", ondelete="CASCADE"),
        nullable=False,
    )
    application_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    author_role: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_public: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "author_role IN ('reporter', 'developer')",
            name="ck_followups_author_role",
        ),
        Index("idx_followups_report_created", "report_id", "created_at"),
    )
