"""payments.service: Business logic for Pi payment approval, completion, and plans."""

from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.contracts import AuditEventInput, record_audit_event
from app.modules.payments.models import PiPayment
from app.modules.payments.pi_client import PiPaymentPlatformClient
from app.modules.payments.schemas import (
    PRIORITY_BOOST_MIN_PI,
    PRO_PLAN_PRICE_PI,
    DevSimulatePaymentRequest,
    PaymentApproveRequest,
    PaymentCompleteRequest,
    PaymentRecordPublic,
    PlansResponse,
    PlanTierPublic,
)
from app.modules.tenancy.contracts import (
    activate_org_pro_plan,
    authorize_org_payment_member,
    ensure_application_exists,
)
from app.shared.errors import AppError


def get_available_plans() -> PlansResponse:
    """Return PiCare AI Free and Pro plan definitions priced in Pi."""
    return PlansResponse(
        plans=[
            PlanTierPublic(
                code="free",
                name="Starter (Free)",
                price_pi=Decimal("0.0"),
                duration_days=None,
                features=[
                    "1 Pi Application Reporting Portal",
                    "Automated PII & Secret Redaction",
                    "AI Root-Cause Extraction & Tracking",
                ],
            ),
            PlanTierPublic(
                code="pro",
                name="PiCare Pro Workspace (30 Days)",
                price_pi=PRO_PLAN_PRICE_PI,
                duration_days=30,
                features=[
                    "Unlimited Pi Applications & Team Seats",
                    "Priority Multimodal Gemini Triage & Semantic Grouping",
                    "Verified Pi Blockchain Receipt & Pro Workspace Badge",
                ],
            ),
        ]
    )


async def _validate_payment_target(
    session: AsyncSession,
    payment_type: str,
    organization_id: UUID | None,
    application_id: UUID | None,
    amount_pi: Decimal,
    caller_user_id: UUID,
) -> tuple[UUID | None, UUID | None]:
    if payment_type == "org_pro_upgrade":
        if organization_id is None:
            raise AppError(
                code="ORGANIZATION_REQUIRED",
                message="organization_id is required for org_pro_upgrade.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        if amount_pi < PRO_PLAN_PRICE_PI:
            raise AppError(
                code="INSUFFICIENT_PAYMENT_AMOUNT",
                message=f"PiCare Pro requires at least {PRO_PLAN_PRICE_PI} Pi.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            )
        await authorize_org_payment_member(session, organization_id, caller_user_id)
        return organization_id, None

    if application_id is None:
        raise AppError(
            code="APPLICATION_REQUIRED",
            message="application_id is required for priority_bug_boost.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if amount_pi < PRIORITY_BOOST_MIN_PI:
        raise AppError(
            code="INSUFFICIENT_PAYMENT_AMOUNT",
            message=f"Priority issue boost requires at least {PRIORITY_BOOST_MIN_PI} Pi.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    resolved_org_id = await ensure_application_exists(session, application_id)
    return organization_id or resolved_org_id, application_id


async def approve_pi_payment(
    session: AsyncSession,
    payload: PaymentApproveRequest,
    caller_user_id: UUID,
    platform_client: PiPaymentPlatformClient,
) -> PaymentRecordPublic:
    """Validate ownership/pricing, call Pi /approve, and persist pending payment."""
    existing = (
        await session.execute(
            select(PiPayment).where(PiPayment.pi_payment_id == payload.payment_id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.payer_user_id != caller_user_id:
            raise AppError(
                code="FORBIDDEN_PAYMENT_ACCESS",
                message="You cannot approve another Pioneer's payment.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return PaymentRecordPublic.model_validate(existing)

    org_id, app_id = await _validate_payment_target(
        session=session,
        payment_type=payload.payment_type,
        organization_id=payload.organization_id,
        application_id=payload.application_id,
        amount_pi=payload.amount_pi,
        caller_user_id=caller_user_id,
    )

    await platform_client.approve_payment(payload.payment_id)

    record = PiPayment(
        pi_payment_id=payload.payment_id,
        payer_user_id=caller_user_id,
        organization_id=org_id,
        application_id=app_id,
        payment_type=payload.payment_type,
        amount_pi=payload.amount_pi,
        memo=payload.memo.strip(),
        status="approved",
        metadata_json=payload.metadata_json,
    )
    session.add(record)
    await session.flush()

    if org_id is not None:
        await record_audit_event(
            session,
            AuditEventInput(
                organization_id=org_id,
                application_id=app_id,
                actor_user_id=caller_user_id,
                action="payment.approved",
                target_type="pi_payment",
                target_id=record.id,
                metadata={
                    "pi_payment_id": record.pi_payment_id,
                    "amount_pi": str(record.amount_pi),
                },
            ),
        )

    await session.commit()
    await session.refresh(record)
    return PaymentRecordPublic.model_validate(record)


async def complete_pi_payment(
    session: AsyncSession,
    payload: PaymentCompleteRequest,
    caller_user_id: UUID,
    platform_client: PiPaymentPlatformClient,
) -> PaymentRecordPublic:
    """Complete a Pi payment on Pi servers, record txid, and activate entitlements."""
    record = (
        await session.execute(
            select(PiPayment).where(PiPayment.pi_payment_id == payload.payment_id)
        )
    ).scalar_one_or_none()
    if record is None:
        raise AppError(
            code="PAYMENT_NOT_FOUND",
            message="Payment record not found. Approve payment before completing.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if record.payer_user_id != caller_user_id:
        raise AppError(
            code="FORBIDDEN_PAYMENT_ACCESS",
            message="You can only complete your own Pi payment.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if record.status == "completed":
        return PaymentRecordPublic.model_validate(record)

    await platform_client.complete_payment(payload.payment_id, payload.txid)

    record.status = "completed"
    record.txid = payload.txid.strip()

    if record.payment_type == "org_pro_upgrade" and record.organization_id is not None:
        await activate_org_pro_plan(session, record.organization_id, duration_days=30)

    if record.organization_id is not None:
        await record_audit_event(
            session,
            AuditEventInput(
                organization_id=record.organization_id,
                application_id=record.application_id,
                actor_user_id=caller_user_id,
                action="payment.completed",
                target_type="pi_payment",
                target_id=record.id,
                metadata={
                    "pi_payment_id": record.pi_payment_id,
                    "txid": record.txid,
                    "amount_pi": str(record.amount_pi),
                },
            ),
        )

    await session.commit()
    await session.refresh(record)
    return PaymentRecordPublic.model_validate(record)


async def simulate_dev_payment(
    session: AsyncSession,
    payload: DevSimulatePaymentRequest,
    caller_user_id: UUID,
) -> PaymentRecordPublic:
    """Development-only simulator creating a completed payment & upgrading org plan."""
    org_id, app_id = await _validate_payment_target(
        session=session,
        payment_type=payload.payment_type,
        organization_id=payload.organization_id,
        application_id=payload.application_id,
        amount_pi=payload.amount_pi,
        caller_user_id=caller_user_id,
    )
    synthetic_payment_id = f"devpay_{uuid4().hex[:12]}"
    synthetic_txid = f"devtx_{uuid4().hex[:16]}"

    record = PiPayment(
        pi_payment_id=synthetic_payment_id,
        payer_user_id=caller_user_id,
        organization_id=org_id,
        application_id=app_id,
        payment_type=payload.payment_type,
        amount_pi=payload.amount_pi,
        memo=payload.memo.strip(),
        status="completed",
        txid=synthetic_txid,
        metadata_json={"dev_simulated": True},
    )
    session.add(record)
    await session.flush()

    if payload.payment_type == "org_pro_upgrade" and org_id is not None:
        await activate_org_pro_plan(session, org_id, duration_days=30)

    if org_id is not None:
        await record_audit_event(
            session,
            AuditEventInput(
                organization_id=org_id,
                application_id=app_id,
                actor_user_id=caller_user_id,
                action="payment.completed",
                target_type="pi_payment",
                target_id=record.id,
                metadata={
                    "pi_payment_id": record.pi_payment_id,
                    "txid": record.txid,
                    "dev_simulated": True,
                },
            ),
        )

    await session.commit()
    await session.refresh(record)
    return PaymentRecordPublic.model_validate(record)


async def list_user_payments(
    session: AsyncSession,
    caller_user_id: UUID,
) -> list[PaymentRecordPublic]:
    """Return caller's verified Pi payments ordered newest first."""
    stmt = (
        select(PiPayment)
        .where(PiPayment.payer_user_id == caller_user_id)
        .order_by(PiPayment.created_at.desc())
        .limit(50)
    )
    rows = (await session.execute(stmt)).scalars().all()
    return [PaymentRecordPublic.model_validate(row) for row in rows]
