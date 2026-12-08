"""payments.router: FastAPI HTTP endpoints for Pi Payments approval, completion & history."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.contracts import IdentityUserDTO, get_app_settings, get_current_user
from app.modules.payments.pi_client import HttpPiPaymentClient, PiPaymentPlatformClient
from app.modules.payments.schemas import (
    DevSimulatePaymentRequest,
    PaymentApproveRequest,
    PaymentCompleteRequest,
    PaymentRecordPublic,
    PlansResponse,
)
from app.modules.payments.service import (
    approve_pi_payment,
    complete_pi_payment,
    get_available_plans,
    list_user_payments,
    simulate_dev_payment,
)
from app.shared.config import Settings
from app.shared.database import get_db_session


def get_pi_payment_client(
    settings: Settings = Depends(get_app_settings),
) -> PiPaymentPlatformClient:
    """Provide configured Pi Platform payment HTTP client (overridable in tests)."""
    return HttpPiPaymentClient(base_url=settings.pi_api_base_url, api_key=settings.pi_api_key)


def build_payments_router(settings: Settings) -> APIRouter:
    """Create the payments router, gating dev-simulate strictly to development."""
    router = APIRouter(prefix="/payments", tags=["payments"])

    @router.get("/plans", response_model=PlansResponse, status_code=status.HTTP_200_OK)
    async def list_plans() -> PlansResponse:
        """List PiCare AI Free and Pro workspace tiers."""
        return get_available_plans()

    @router.post("/approve", response_model=PaymentRecordPublic, status_code=status.HTTP_200_OK)
    async def approve_payment_endpoint(
        payload: PaymentApproveRequest,
        current_user: IdentityUserDTO = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
        client: PiPaymentPlatformClient = Depends(get_pi_payment_client),
    ) -> PaymentRecordPublic:
        """Server-side approval step for Pi SDK createPayment callback."""
        return await approve_pi_payment(session, payload, current_user.id, client)

    @router.post("/complete", response_model=PaymentRecordPublic, status_code=status.HTTP_200_OK)
    async def complete_payment_endpoint(
        payload: PaymentCompleteRequest,
        current_user: IdentityUserDTO = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
        client: PiPaymentPlatformClient = Depends(get_pi_payment_client),
    ) -> PaymentRecordPublic:
        """Server-side completion step for Pi SDK transaction verification."""
        return await complete_pi_payment(session, payload, current_user.id, client)

    @router.get(
        "/history", response_model=list[PaymentRecordPublic], status_code=status.HTTP_200_OK
    )
    async def list_payment_history_endpoint(
        current_user: IdentityUserDTO = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> list[PaymentRecordPublic]:
        """List authenticated Pioneer's Pi payment receipts."""
        return await list_user_payments(session, current_user.id)

    if settings.env == "development" and settings.enable_dev_mock_auth:

        @router.post(
            "/dev-simulate",
            response_model=PaymentRecordPublic,
            status_code=status.HTTP_200_OK,
        )
        async def dev_simulate_payment_endpoint(
            payload: DevSimulatePaymentRequest,
            current_user: IdentityUserDTO = Depends(get_current_user),
            session: AsyncSession = Depends(get_db_session),
        ) -> PaymentRecordPublic:
            """Development-only payment simulator when Pi Browser SDK is unavailable."""
            return await simulate_dev_payment(session, payload, current_user.id)

    return router
