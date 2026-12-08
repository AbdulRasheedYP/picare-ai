"""Unit tests verifying Modular Monolith ORM metadata and Alembic migration script."""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from pgvector.sqlalchemy import Vector

from app.db_metadata import Base

EXPECTED_TABLES = {
    "users",
    "organizations",
    "organization_members",
    "applications",
    "incidents",
    "incident_votes",
    "issue_reports",
    "report_attachments",
    "report_followups",
    "ai_investigations",
    "audit_logs",
    "pi_payments",
}

ISOLATED_TABLES = {
    "incidents",
    "incident_votes",
    "issue_reports",
    "report_attachments",
    "report_followups",
    "ai_investigations",
    "audit_logs",
}


def test_all_expected_tables_registered() -> None:
    """All 12 schema tables must be registered onto Base.metadata."""
    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_tenant_isolated_tables_have_application_id() -> None:
    """Every issue-domain table must carry an application_id isolation column."""
    for table_name in ISOLATED_TABLES:
        table = Base.metadata.tables[table_name]
        assert "application_id" in table.c, f"{table_name} missing application_id"


def test_vector_columns_have_768_dimensions() -> None:
    """Embedding columns on incidents and issue_reports must use Vector(768)."""
    incidents_vec = Base.metadata.tables["incidents"].c["centroid_embedding"].type
    reports_vec = Base.metadata.tables["issue_reports"].c["embedding"].type
    assert isinstance(incidents_vec, Vector)
    assert isinstance(reports_vec, Vector)
    assert incidents_vec.dim == 768
    assert reports_vec.dim == 768


def test_alembic_initial_migration_loads() -> None:
    """Alembic script directory must resolve latest migration head cleanly."""
    backend_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_root / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_root / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    head = script.get_current_head()
    assert head == "0003_incident_votes_and_pulse"
