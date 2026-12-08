"""Aggregates all module ORM models onto Base.metadata for Alembic and test setup."""

from app.modules.audit.models import AuditLog
from app.modules.identity.models import User
from app.modules.incidents.models import Incident
from app.modules.intelligence.models import AIInvestigation
from app.modules.payments.models import PiPayment
from app.modules.reporting.models import IssueReport, ReportAttachment, ReportFollowup
from app.modules.tenancy.models import Application, Organization, OrganizationMember
from app.shared.database import Base

__all__ = [
    "AIInvestigation",
    "Application",
    "AuditLog",
    "Base",
    "Incident",
    "IssueReport",
    "Organization",
    "OrganizationMember",
    "PiPayment",
    "ReportAttachment",
    "ReportFollowup",
    "User",
]
