"""payments.schemas: Pydantic v2 request/response contracts for Pi Payments."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

PaymentType = Literal["org_pro_upgrade", "priority_bug_boost"]

PRO_PLAN_PRICE_PI = Decimal("5.0")
PRIORITY_BOOST_MIN_PI = Decimal("1.0")


class PlanTierPublic(BaseModel):
    """Public subscription/payment tier offered inside PiCare AI."""

    code: str
    name: str
    price_pi: Decimal
    duration_days: int | None
    features: list[str]


class PlansResponse(BaseModel):
    """Available PiCare AI plan tiers."""

    plans: list[PlanTierPublic]


class PaymentApproveRequest(BaseModel):
    """Client callback payload when Pi SDK invokes onReadyForServerApproval."""

    payment_id: str = Field(min_length=4, max_length=128)
    payment_type: PaymentType
    organization_id: UUID | None = None
    application_id: UUID | None = None
    amount_pi: Decimal = Field(gt=0)
    memo: str = Field(min_length=2, max_length=255)
    metadata_json: dict[str, Any] = Field(default_factory=dict)


class PaymentCompleteRequest(BaseModel):
    """Client callback payload when Pi SDK invokes onReadyForServerCompletion."""

    payment_id: str = Field(min_length=4, max_length=128)
    txid: str = Field(min_length=4, max_length=128)


class DevSimulatePaymentRequest(BaseModel):
    """Development-only simulation payload when Pi Browser SDK is absent."""

    payment_type: PaymentType = "org_pro_upgrade"
    organization_id: UUID | None = None
    application_id: UUID | None = None
    amount_pi: Decimal = Field(default=PRO_PLAN_PRICE_PI, gt=0)
    memo: str = Field(
        default="PiCare Pro Workspace Upgrade (30 days)",
        min_length=2,
        max_length=255,
    )


class PaymentRecordPublic(BaseModel):
    """Serialized Pi blockchain payment receipt."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    pi_payment_id: str
    payer_user_id: UUID
    organization_id: UUID | None
    application_id: UUID | None
    payment_type: str
    amount_pi: Decimal
    memo: str
    status: str
    txid: str | None
    created_at: datetime
    updated_at: datetime
