"""payments.models: SQLAlchemy ORM model for Pi Network payments."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.database import Base


class PiPayment(Base):
    """Server-verified Pi blockchain payment record for Pro upgrades & issue boosts."""

    __tablename__ = "pi_payments"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
        server_default=text("gen_random_uuid()"),
    )
    pi_payment_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    payer_user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    organization_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    application_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
    )
    payment_type: Mapped[str] = mapped_column(String(40), nullable=False)
    amount_pi: Mapped[Decimal] = mapped_column(Numeric(18, 7), nullable=False)
    memo: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="created")
    txid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "payment_type IN ('org_pro_upgrade', 'priority_bug_boost')",
            name="ck_pi_payments_type",
        ),
        CheckConstraint(
            "status IN ('created', 'approved', 'completed', 'cancelled', 'failed')",
            name="ck_pi_payments_status",
        ),
        CheckConstraint("amount_pi > 0", name="ck_pi_payments_amount_positive"),
        Index("ix_pi_payments_payer", "payer_user_id", "created_at"),
        Index("ix_pi_payments_org", "organization_id", "created_at"),
    )
