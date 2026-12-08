# 01 – Database Design & PostgreSQL + `pgvector` Specification

**Database Engine:** PostgreSQL 16+ with `pgcrypto` and `pgvector` (`vector`) extensions  
**Migrations:** Alembic (async SQLAlchemy 2.0)  
**Architecture Alignment:** Modular Monolith ([ARCHITECTURE.md](./ARCHITECTURE.md))

---

## 1. Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    users ||--o{ organization_members : "belongs_to"
    organizations ||--o{ organization_members : "has_members"
    organizations ||--o{ applications : "owns"
    applications ||--o{ incidents : "isolates"
    applications ||--o{ issue_reports : "isolates"
    incidents ||--o{ issue_reports : "groups"
    users ||--o{ issue_reports : "submits"
    issue_reports ||--o{ report_attachments : "has_screenshots"
    issue_reports ||--o{ report_followups : "has_updates"
    issue_reports ||--o| ai_investigations : "analyzed_by"
    applications ||--o{ audit_logs : "tracks"
```

---

## 2. Design Principles & Conventions

1. **Primary Keys:** UUIDv4 generated via `gen_random_uuid()`.
2. **Timestamps:** Always `TIMESTAMPTZ` in UTC (`NOW()`), with automatic `updated_at` trigger on mutable tables.
3. **Strict Multi-Tenant Isolation:** Every issue-domain table (`incidents`, `issue_reports`, `report_attachments`, `report_followups`, `ai_investigations`, `audit_logs`) carries `application_id` directly so all queries and vector searches can filter by `application_id` without fragile multi-hop joins.
4. **Vector Dimensions:** `vector(768)` using Google Gemini text embeddings (`text-embedding-004` / `gemini-embedding-001` configured to 768 output dimensions) with cosine distance operator `vector_cosine_ops`.
5. **Check Constraints over Rigid PG Enums:** `VARCHAR` + `CHECK` constraints make Alembic schema evolution safe without painful PostgreSQL `ALTER TYPE` locks.

---

## 3. Complete DDL Specification

```sql
-- Extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- Shared updated_at trigger function
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Sequence for human-readable tracking references (PIC-YYYY-NNNNNN)
CREATE SEQUENCE IF NOT EXISTS tracking_ref_seq START 1;

-- ============================================================
-- MODULE: identity
-- ============================================================
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pi_uid          VARCHAR(128) NOT NULL UNIQUE,
    pi_username     VARCHAR(128) NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_pi_username ON users (LOWER(pi_username));

-- ============================================================
-- MODULE: tenancy
-- ============================================================
CREATE TABLE organizations (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(150) NOT NULL,
    slug            VARCHAR(100) NOT NULL UNIQUE,
    owner_user_id   UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_organizations_updated_at
    BEFORE UPDATE ON organizations FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE organization_members (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id     UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    user_id             UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role                VARCHAR(20) NOT NULL
                        CHECK (role IN ('owner', 'admin', 'developer', 'viewer')),
    invited_by_user_id  UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (organization_id, user_id)
);

CREATE INDEX idx_org_members_user ON organization_members (user_id);

CREATE TABLE applications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    name            VARCHAR(150) NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    app_identifier  VARCHAR(64) NOT NULL UNIQUE,
    reporting_slug  VARCHAR(100) NOT NULL UNIQUE,
    pi_app_url      VARCHAR(500),
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    settings        JSONB NOT NULL DEFAULT '{
        "allowed_categories": ["crash", "payment", "auth", "performance", "ui_ux", "integration", "other"],
        "collect_device_info_prompt": true
    }'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_applications_org ON applications (organization_id);

CREATE TRIGGER trg_applications_updated_at
    BEFORE UPDATE ON applications FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- MODULE: incidents
-- ============================================================
CREATE TABLE incidents (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id              UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    title                       VARCHAR(255) NOT NULL,
    summary                     TEXT NOT NULL DEFAULT '',
    category                    VARCHAR(50) NOT NULL
                                CHECK (category IN ('crash', 'payment', 'auth', 'performance', 'ui_ux', 'integration', 'other')),
    severity                    VARCHAR(20) NOT NULL
                                CHECK (severity IN ('critical', 'high', 'medium', 'low')),
    severity_overridden         BOOLEAN NOT NULL DEFAULT FALSE,
    status                      VARCHAR(30) NOT NULL DEFAULT 'reported'
                                CHECK (status IN ('reported', 'analysing', 'under_review', 'in_progress', 'resolved', 'verified', 'closed')),
    report_count                INTEGER NOT NULL DEFAULT 1 CHECK (report_count >= 0),
    estimated_affected_users    INTEGER NOT NULL DEFAULT 1 CHECK (estimated_affected_users >= 0),
    assigned_to_user_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    actual_cause                TEXT,
    resolution_notes            TEXT,
    centroid_embedding          vector(768),
    resolved_at                 TIMESTAMPTZ,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_incidents_app_status_sev
    ON incidents (application_id, status, severity, created_at DESC);
CREATE INDEX idx_incidents_embedding_hnsw
    ON incidents USING hnsw (centroid_embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE TRIGGER trg_incidents_updated_at
    BEFORE UPDATE ON incidents FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ============================================================
-- MODULE: reporting
-- ============================================================
CREATE TABLE issue_reports (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id          UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    incident_id             UUID REFERENCES incidents(id) ON DELETE SET NULL,
    reporter_user_id        UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    tracking_ref            VARCHAR(32) NOT NULL UNIQUE,
    title                   VARCHAR(255) NOT NULL,
    description             TEXT NOT NULL,
    category                VARCHAR(50) NOT NULL
                            CHECK (category IN ('crash', 'payment', 'auth', 'performance', 'ui_ux', 'integration', 'other')),
    steps_to_reproduce      TEXT,
    device_browser_info     JSONB,
    device_info_consented   BOOLEAN NOT NULL DEFAULT FALSE,
    ai_status               VARCHAR(20) NOT NULL DEFAULT 'pending'
                            CHECK (ai_status IN ('pending', 'processing', 'completed', 'failed')),
    ai_error_message        TEXT,
    duplicate_confidence    DOUBLE PRECISION CHECK (duplicate_confidence >= 0.0 AND duplicate_confidence <= 1.0),
    duplicate_review_status VARCHAR(20) NOT NULL DEFAULT 'none'
                            CHECK (duplicate_review_status IN ('none', 'auto_linked', 'needs_review', 'confirmed', 'split')),
    embedding               vector(768),
    status                  VARCHAR(30) NOT NULL DEFAULT 'reported'
                            CHECK (status IN ('reported', 'analysing', 'under_review', 'in_progress', 'resolved', 'verified', 'closed')),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_reports_app_created ON issue_reports (application_id, created_at DESC);
CREATE INDEX idx_reports_incident ON issue_reports (incident_id);
CREATE INDEX idx_reports_reporter ON issue_reports (reporter_user_id, created_at DESC);
CREATE INDEX idx_reports_app_dup_review ON issue_reports (application_id, duplicate_review_status);
CREATE INDEX idx_reports_embedding_hnsw
    ON issue_reports USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

CREATE TRIGGER trg_issue_reports_updated_at
    BEFORE UPDATE ON issue_reports FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE report_attachments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id       UUID NOT NULL REFERENCES issue_reports(id) ON DELETE CASCADE,
    application_id  UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    storage_key     VARCHAR(512) NOT NULL UNIQUE,
    mime_type       VARCHAR(50) NOT NULL CHECK (mime_type IN ('image/png', 'image/jpeg', 'image/webp')),
    file_size_bytes INTEGER NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 5242880),
    exif_stripped   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_attachments_report ON report_attachments (report_id);

CREATE TABLE report_followups (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id       UUID NOT NULL REFERENCES issue_reports(id) ON DELETE CASCADE,
    application_id  UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    author_user_id  UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    author_role     VARCHAR(20) NOT NULL CHECK (author_role IN ('reporter', 'developer')),
    message         TEXT NOT NULL,
    is_public       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_followups_report_created ON report_followups (report_id, created_at ASC);

-- ============================================================
-- MODULE: intelligence
-- ============================================================
CREATE TABLE ai_investigations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_id               UUID NOT NULL UNIQUE REFERENCES issue_reports(id) ON DELETE CASCADE,
    application_id          UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    structured_summary      TEXT NOT NULL,
    confirmed_facts         JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_information     JSONB NOT NULL DEFAULT '[]'::jsonb,
    ai_hypotheses           JSONB NOT NULL DEFAULT '[]'::jsonb,
    recommended_severity    VARCHAR(20) NOT NULL CHECK (recommended_severity IN ('critical', 'high', 'medium', 'low')),
    severity_reasoning      TEXT NOT NULL,
    debugging_steps         JSONB NOT NULL DEFAULT '[]'::jsonb,
    potential_solutions     JSONB NOT NULL DEFAULT '[]'::jsonb,
    verification_checklist  JSONB NOT NULL DEFAULT '[]'::jsonb,
    model_name              VARCHAR(64) NOT NULL,
    prompt_version          VARCHAR(32) NOT NULL DEFAULT 'v1',
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_ai_investigations_app ON ai_investigations (application_id);

-- ============================================================
-- MODULE: audit
-- ============================================================
CREATE TABLE audit_logs (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
    application_id  UUID REFERENCES applications(id) ON DELETE CASCADE,
    actor_user_id   UUID REFERENCES users(id) ON DELETE SET NULL,
    action          VARCHAR(64) NOT NULL,
    target_type     VARCHAR(50) NOT NULL,
    target_id       UUID NOT NULL,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_org_created ON audit_logs (organization_id, created_at DESC);
CREATE INDEX idx_audit_app_created ON audit_logs (application_id, created_at DESC);
```

### 3.8 `pi_payments` (Pi Network Payments & Workspace Upgrades)
```sql
ALTER TABLE organizations
    ADD COLUMN plan VARCHAR(20) NOT NULL DEFAULT 'free' CHECK (plan IN ('free', 'pro')),
    ADD COLUMN pro_expires_at TIMESTAMPTZ;

CREATE TABLE pi_payments (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    pi_payment_id   VARCHAR(128) NOT NULL UNIQUE,
    payer_user_id   UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    organization_id UUID REFERENCES organizations(id) ON DELETE SET NULL,
    application_id  UUID REFERENCES applications(id) ON DELETE SET NULL,
    payment_type    VARCHAR(40) NOT NULL CHECK (payment_type IN ('org_pro_upgrade', 'priority_bug_boost')),
    amount_pi       NUMERIC(18, 7) NOT NULL CHECK (amount_pi > 0),
    memo            VARCHAR(255) NOT NULL,
    status          VARCHAR(30) NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'approved', 'completed', 'cancelled', 'failed')),
    txid            VARCHAR(128),
    metadata_json   JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX ix_pi_payments_payer ON pi_payments (payer_user_id, created_at);
CREATE INDEX ix_pi_payments_org ON pi_payments (organization_id, created_at);
```

### 3.4 `applications`
Supports claimed developer applications (`is_claimed = TRUE`, linked to `organizations.id`) and community-nominated unclaimed Pi apps (`is_claimed = FALSE`, `organization_id IS NULL`, `nominated_by_user_id` set).

### 3.9 `incident_votes` (Pioneer "Me Too" Confirmations)
```sql
CREATE TABLE incident_votes (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id  UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    incident_id     UUID NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_incident_votes_incident_user UNIQUE (incident_id, user_id)
);

CREATE INDEX idx_incident_votes_app_incident ON incident_votes (application_id, incident_id);
```

---

## 4. Key Query Patterns

### 4.1 Semantic Duplicate Search (App-Isolated)
```sql
SELECT
    id,
    title,
    severity,
    status,
    report_count,
    1 - (centroid_embedding <=> :query_embedding) AS similarity
FROM incidents
WHERE application_id = :app_id
  AND status <> 'closed'
  AND centroid_embedding IS NOT NULL
ORDER BY centroid_embedding <=> :query_embedding
LIMIT 5;
```

### 4.2 Updating `centroid_embedding` When Linking a New Report
When a report with embedding $e_{\text{new}}$ is linked to an incident with existing `report_count` $n$ and centroid $c_{\text{old}}$:
$$c_{\text{new}} = \text{normalize}\left(\frac{n \cdot c_{\text{old}} + e_{\text{new}}}{n + 1}\right)$$
Normalized running mean keeps cosine similarity accurate without recomputing over every historical report.

---

## 5. Data Retention & Deletion Policy (Security Requirement)
- Deleting an `Application` cascades to its `incidents`, `issue_reports`, `report_attachments` metadata, `ai_investigations`, and `audit_logs`. A post-delete cleanup hook removes orphaned screenshot blobs from `StorageService`.
- Closed reports/attachments older than the configured retention window (e.g., 180 days) can be purged via a scheduled cleanup job without breaking organization-level metrics.
