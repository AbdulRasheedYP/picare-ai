"""Idempotent CLI seeder creating realistic Pi Next hackathon demo apps and reports."""

import asyncio
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.models import User
from app.modules.incidents.models import Incident, IncidentVote
from app.modules.intelligence.models import AIInvestigation
from app.modules.payments.models import PiPayment
from app.modules.reporting.models import IssueReport, ReportFollowup
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.database import get_session_factory


async def _get_or_create_user(pi_uid: str, pi_username: str, session: AsyncSession) -> User:
    user = (await session.execute(select(User).where(User.pi_uid == pi_uid))).scalar_one_or_none()
    if user is None:
        user = User(pi_uid=pi_uid, pi_username=pi_username, is_active=True)
        session.add(user)
        await session.flush()
    return user


async def _seed_unclaimed_community_apps(session: AsyncSession, pioneer: User) -> None:
    existing_comm = (
        await session.execute(
            select(Application).where(Application.reporting_slug == "pinet-explorer")
        )
    ).scalar_one_or_none()
    if existing_comm is not None:
        return

    app_pinet = Application(
        organization_id=None,
        name="PiNet App Explorer",
        description="Official PiNet web directory and decentralized Pi app gateway.",
        app_identifier="comm_pinet01",
        reporting_slug="pinet-explorer",
        pi_app_url="https://explorer.pinet.com",
        is_active=True,
        is_claimed=False,
        nominated_by_user_id=pioneer.id,
        settings={"allowed_categories": ["auth", "performance", "ui_ux", "other"]},
    )
    app_fireside = Application(
        organization_id=None,
        name="Fireside Social Forum",
        description="Web3 Pi community forum powered by Pi Fire tokens.",
        app_identifier="comm_fireside02",
        reporting_slug="fireside-forum",
        pi_app_url="https://fireside.pinet.com",
        is_active=True,
        is_claimed=False,
        nominated_by_user_id=pioneer.id,
        settings={"allowed_categories": ["payment", "crash", "ui_ux", "other"]},
    )
    session.add(app_pinet)
    session.add(app_fireside)
    await session.flush()

    inc_pinet = Incident(
        application_id=app_pinet.id,
        title="Deep-link redirects stall when returning from Pi Browser",
        summary="Some Pioneers see a blank screen when switching back to PiNet gateway.",
        category="auth",
        severity="high",
        severity_overridden=False,
        status="reported",
        report_count=1,
        estimated_affected_users=4,
    )
    session.add(inc_pinet)
    await session.flush()

    rep_pinet = IssueReport(
        application_id=app_pinet.id,
        incident_id=inc_pinet.id,
        reporter_user_id=pioneer.id,
        tracking_ref="PIC-2026-900010",
        title="PiNet blank tab on Android Pi Browser resume",
        description="Returning from Pi auth callback occasionally leaves gateway white.",
        category="auth",
        ai_status="completed",
        duplicate_review_status="none",
        status="reported",
    )
    session.add(rep_pinet)
    await session.flush()
    session.add(
        IncidentVote(
            application_id=app_pinet.id,
            incident_id=inc_pinet.id,
            user_id=pioneer.id,
        )
    )


async def seed_demo_data() -> None:
    """Populate showcase Pi apps, duplicate incident clusters, AI plans, and Pi payment."""
    session_factory = get_session_factory()
    now = datetime.now(UTC)

    async with session_factory() as session:
        pioneer_default = await _get_or_create_user("demo_pi_maya", "pioneer_maya", session)
        await _seed_unclaimed_community_apps(session, pioneer_default)

        existing = (
            await session.execute(
                select(Application).where(Application.reporting_slug == "pimart-checkout")
            )
        ).scalar_one_or_none()
        if existing is not None:
            await session.commit()
            print("Demo data synced cleanly (including unclaimed community apps).")
            return

        dev_user = await _get_or_create_user("dev_picare_demo_dev", "picare_demo_dev", session)
        pioneer_1 = pioneer_default
        pioneer_2 = await _get_or_create_user("demo_pi_arjun", "pioneer_arjun", session)

        org_mart = Organization(
            name="PiMart Commerce",
            slug="pimart-commerce",
            owner_user_id=dev_user.id,
            plan="pro",
            pro_expires_at=now + timedelta(days=30),
        )
        org_swap = Organization(
            name="PiSwap Protocol",
            slug="piswap-protocol",
            owner_user_id=dev_user.id,
            plan="free",
        )
        session.add(org_mart)
        session.add(org_swap)
        await session.flush()

        for org in (org_mart, org_swap):
            session.add(
                OrganizationMember(
                    organization_id=org.id,
                    user_id=dev_user.id,
                    role="owner",
                    invited_by_user_id=dev_user.id,
                )
            )

        app_mart = Application(
            organization_id=org_mart.id,
            name="PiMart Checkout",
            description="Peer-to-peer Pi commerce portal with instant Escrow payments.",
            app_identifier="app_demo_pimart",
            reporting_slug="pimart-checkout",
            pi_app_url="https://pimart.pinet.com",
            is_active=True,
            settings={"allowed_categories": ["payment", "auth", "crash", "ui_ux", "other"]},
        )
        app_swap = Application(
            organization_id=org_swap.id,
            name="PiSwap Liquidity Hub",
            description="Decentralized Test-Pi swap & analytics utility.",
            app_identifier="app_demo_piswap",
            reporting_slug="piswap-hub",
            pi_app_url="https://piswap.pinet.com",
            is_active=True,
            settings={"allowed_categories": ["payment", "performance", "ui_ux", "other"]},
        )
        session.add(app_mart)
        session.add(app_swap)
        await session.flush()

        inc_open = Incident(
            application_id=app_mart.id,
            title="Checkout Pi payment confirmation hangs after approval",
            summary="Multiple Pioneers experience an infinite spinner on checkout step 3.",
            category="payment",
            severity="critical",
            severity_overridden=False,
            status="under_review",
            report_count=2,
            estimated_affected_users=2,
            centroid_embedding=[0.036] * 768,
        )
        inc_resolved = Incident(
            application_id=app_mart.id,
            title="Cart badge clipped on 375px Pi Browser view",
            summary="Header cart counter clipped slightly on mobile Pi Browser screens.",
            category="ui_ux",
            severity="low",
            severity_overridden=False,
            status="resolved",
            report_count=1,
            estimated_affected_users=1,
            actual_cause="Fixed width overflow in mobile header container.",
            resolution_notes="Deployed responsive wrap fix in v2.1.4.",
            resolved_at=now - timedelta(hours=3),
            centroid_embedding=[0.01] * 768,
        )
        session.add(inc_open)
        session.add(inc_resolved)
        await session.flush()

        rep_1 = IssueReport(
            application_id=app_mart.id,
            incident_id=inc_open.id,
            reporter_user_id=pioneer_1.id,
            tracking_ref="PIC-2026-900001",
            title="Payment screen spins forever after checkout",
            description="After approving 5 Pi in Pi Browser, loading indicator never stops.",
            category="payment",
            steps_to_reproduce="1. Add item\n2. Tap Pay with Pi\n3. Approve transaction",
            ai_status="completed",
            duplicate_confidence=0.98,
            duplicate_review_status="auto_linked",
            status="under_review",
            embedding=[0.036] * 768,
        )
        rep_2 = IssueReport(
            application_id=app_mart.id,
            incident_id=inc_open.id,
            reporter_user_id=pioneer_2.id,
            tracking_ref="PIC-2026-900002",
            title="Checkout confirmation stalls on mobile",
            description="Spinner stuck right after Pi wallet approval dialog closes.",
            category="payment",
            ai_status="completed",
            duplicate_confidence=0.81,
            duplicate_review_status="needs_review",
            status="under_review",
            embedding=[0.035] * 768,
        )
        rep_3 = IssueReport(
            application_id=app_mart.id,
            incident_id=inc_resolved.id,
            reporter_user_id=pioneer_1.id,
            tracking_ref="PIC-2026-900003",
            title="Cart number cut off on phone",
            description="Header cart counter overflows right edge at 375px width.",
            category="ui_ux",
            ai_status="completed",
            duplicate_confidence=1.0,
            duplicate_review_status="confirmed",
            status="resolved",
            embedding=[0.01] * 768,
        )
        session.add(rep_1)
        session.add(rep_2)
        session.add(rep_3)
        await session.flush()

        session.add(
            IncidentVote(
                application_id=app_mart.id,
                incident_id=inc_open.id,
                user_id=pioneer_1.id,
            )
        )

        session.add(
            ReportFollowup(
                report_id=rep_3.id,
                application_id=app_mart.id,
                author_user_id=dev_user.id,
                author_role="developer",
                message="Deployed responsive wrap fix in v2.1.4.",
                is_public=True,
            )
        )

        session.add(
            AIInvestigation(
                report_id=rep_1.id,
                application_id=app_mart.id,
                structured_summary="Checkout stalls immediately after Pi SDK approval callback.",
                confirmed_facts=[
                    "Pioneer approved a 5 Pi payment inside Pi Browser.",
                    "Loading spinner remained active indefinitely after approval.",
                ],
                missing_information=["Server /v2/payments/complete HTTP status code"],
                ai_hypotheses=[
                    {
                        "title": "Server /complete callback timeout",
                        "likelihood": "high",
                        "reasoning": (
                            "Stalling right after client approval matches backend "
                            "completion failure."
                        ),
                    }
                ],
                recommended_severity="critical",
                severity_reasoning="Directly blocks Pioneers from completing Pi checkout orders.",
                debugging_steps=[
                    "Inspect server /api/v1/payments/complete handler latency & Pi API key",
                    "Verify onReadyForServerCompletion callback awaits server response",
                ],
                potential_solutions=[
                    "Add idempotent retry wrapper around Pi /v2/payments/{id}/complete",
                ],
                verification_checklist=[
                    "Complete an end-to-end Test-Pi payment in Pi Sandbox under 5s",
                ],
                model_name="gemini-2.5-flash",
                prompt_version="v1",
            )
        )

        session.add(
            PiPayment(
                pi_payment_id="demo_pay_pimart_pro",
                payer_user_id=dev_user.id,
                organization_id=org_mart.id,
                payment_type="org_pro_upgrade",
                amount_pi=Decimal("5.0"),
                memo="PiCare Pro Workspace Upgrade (PiMart Commerce)",
                status="completed",
                txid="demo_tx_pimart_pro_8f7a6c",
                metadata_json={"seeded_demo": True},
            )
        )

        await session.commit()
        print("Seeded Pi Next Hackathon demo data: pimart-checkout & piswap-hub.")


if __name__ == "__main__":
    asyncio.run(seed_demo_data())
