# PiCare AI – System Architecture (Modular Monolith)

**Version:** 2.0 (Production Engineering Spec)  
**Product Spec:** [PI](./PI)  
**Architecture Style:** Modular Monolith (Backend) + Feature-Modular SPA (Frontend)

---

## 1. Documentation Suite Index

| Document | Purpose |
|---|---|
| [README.md](../README.md) | Project overview, quick start, environment & documentation map |
| [PI](./PI) | Updated MVP Product Requirements Document |
| [ARCHITECTURE.md](./ARCHITECTURE.md) | Modular Monolith architecture, module boundaries, tech stack & data flow |
| [CONTRIBUTING.md](./CONTRIBUTING.md) | Granular Git branching workflow & commit conventions |
| [01-database-design.md](./01-database-design.md) | ERD, full PostgreSQL + `pgvector` DDL, indexes, tenant isolation & migrations |
| [02-api-specification.md](./02-api-specification.md) | Complete `/api/v1` REST contracts, schemas, error format & RBAC matrix |
| [03-ai-pipeline-and-prompts.md](./03-ai-pipeline-and-prompts.md) | Gemini multimodal analysis, `pgvector` duplicate detection, guardrails & prompts |
| [04-security-privacy-compliance.md](./04-security-privacy-compliance.md) | Pi Auth verification, security controls, PII redaction & Pi Mainnet compliance |
| [05-frontend-ux-spec.md](./05-frontend-ux-spec.md) | React + Tailwind route map, component hierarchy, UX states & Pi Browser rules |
| [06-sprint-and-engineering-plan.md](./06-sprint-and-engineering-plan.md) | Ticket-by-ticket dev plan (Sprints 0–4), P0 traceability & acceptance tests |
| [07-quality-testing-and-devops-plan.md](./07-quality-testing-and-devops-plan.md) | `pytest`, `ruff`, `mypy`, `bandit`, `eslint`, `pre-commit` & CI security gates |

---

## 2. Confirmed Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend** | **React (JavaScript) + Vite + Tailwind CSS** | Lightweight, mobile/Pi Browser-friendly SPA with clear feature modules. |
| **Pi Integration** | **Official Pi Browser JS SDK + Pi Platform API** | Official Pi authentication (`Pi.authenticate`) verified server-side via `/v2/me`. |
| **Backend** | **Python 3.11+ + FastAPI** | Async performance, strict Pydantic v2 contracts, OpenAPI generation. |
| **Database & Vectors** | **PostgreSQL 16 + `pgvector`** | ACID multi-tenant relational storage + HNSW vector similarity in one database. |
| **ORM & Migrations** | **SQLAlchemy 2.0 (Async) + Alembic** | Clean async persistence and deterministic schema versioning. |
| **AI & Embeddings** | **Google Gemini (`google-genai` SDK)** | Multimodal analysis (text + screenshot vision), structured JSON, and embeddings. |
| **File Storage** | **Abstract `StorageService` (Local / S3-compatible)** | Zero lock-in; local disk for dev, S3/R2/GCS pluggable for deployment. |
| **Async Processing** | **In-process Task Dispatcher (FastAPI `BackgroundTasks`)** | Non-blocking AI processing behind a clean interface (upgradable to ARQ/Celery). |

---

## 3. Why Modular Monolith?

For an MVP with high engineering standards, a **Modular Monolith** delivers the operational simplicity of a single deployable unit while preserving the clean domain boundaries of microservices:

- **Single deployment & local dev experience:** One FastAPI service, one PostgreSQL + `pgvector` database, ACID transactions across modules when needed.
- **Strict Domain Boundaries:** Code is organized by business capability (`modules/`), not by technical layer alone. Each module owns its models, schemas, services, and routers.
- **Controlled Cross-Module Communication:** Module A never imports Module B's ORM models directly to run ad-hoc queries; it calls Module B's **public service interface** (`contracts.py` / `service.py`) or emits an internal **domain event**.
- **Future Extraction Ready:** If `intelligence` (AI pipeline) or `reporting` needs independent scaling post-MVP, its module boundary is already clean.

---

## 4. Backend Module Architecture

```text
backend/app/
├── main.py                      # App factory, lifespan, middleware, router registration
├── shared/                      # Cross-cutting kernel (NO business logic)
│   ├── config.py                # Environment settings (Pydantic Settings)
│   ├── database.py              # Async engine, session dependency, Base
│   ├── errors.py                # Domain exceptions & standard HTTP error handlers
│   ├── events.py                # Lightweight in-process domain event bus
│   ├── rate_limit.py            # Rate-limiting dependency
│   └── storage.py               # StorageService protocol + Local/S3 implementations
└── modules/
    ├── identity/                # Pi Auth verification, users, session tokens/cookies
    ├── tenancy/                 # Organizations, members, RBAC, Applications, reporting_slug
    ├── reporting/               # Reporting Portal submission, attachments, tracking, followups
    ├── incidents/               # Incident lifecycle, dashboard queries, resolution, duplicate review
    ├── intelligence/            # Redaction, Gemini multimodal analysis, pgvector duplicate detection
    └── audit/                   # Append-only audit logging for sensitive actions
```

### 4.1 Module Ownership & Dependency Rules

| Module | Owns Tables | Depends On | Exposes Public Interface |
|---|---|---|---|
| `identity` | `users` | `shared` | `get_current_user`, `get_user_by_pi_username` |
| `tenancy` | `organizations`, `organization_members`, `applications` | `shared`, `identity`, `audit` | `get_app_by_slug`, `assert_app_access(user, app_id, min_role)` |
| `reporting` | `issue_reports`, `report_attachments`, `report_followups` | `shared`, `identity`, `tenancy`, `audit` | `get_report_for_ai`, `attach_report_to_incident` |
| `incidents` | `incidents` | `shared`, `tenancy`, `reporting` (read via service), `audit` | `create_or_update_incident_from_ai`, `get_open_incident_candidates` |
| `intelligence` | `ai_investigations` | `shared`, `reporting` (service), `incidents` (service) | `enqueue_report_analysis(report_id)` |
| `audit` | `audit_logs` | `shared` | `record_audit_event(...)` |

**Dependency Rule:** No circular imports. `reporting` triggers `intelligence` asynchronously via an in-process domain event (`ReportSubmittedEvent`) dispatched after database commit.

---

## 5. High-Level System & Data Flow

```mermaid
flowchart TB
    subgraph Client["Client Layer (Pi Browser / Web)"]
        Portal["Reporting Portal (/report/:slug)"]
        Tracker["Customer Tracker (/track/:ref)"]
        Dash["Developer Dashboard (/apps/:id)"]
    end

    subgraph Monolith["FastAPI Modular Monolith (/api/v1)"]
        GW["Middleware: CORS, RequestID, RateLimit, ErrorHandler"]
        IdMod["identity Module"]
        TenMod["tenancy Module"]
        RepMod["reporting Module"]
        IncMod["incidents Module"]
        IntMod["intelligence Module (Async Worker)"]
        AudMod["audit Module"]
    end

    subgraph Infra["Infrastructure & External Services"]
        PG[("PostgreSQL 16 + pgvector")]
        Store["StorageService (Screenshots)"]
        PiAPI["Pi Platform API (/v2/me)"]
        Gemini["Google Gemini API (Vision + JSON + Embeddings)"]
    end

    Portal & Tracker & Dash --> GW
    GW --> IdMod & TenMod & RepMod & IncMod
    IdMod -- "Verify Bearer Token" --> PiAPI
    RepMod -- "Save sanitized images" --> Store
    RepMod -- "After commit: ReportSubmittedEvent" --> IntMod
    IntMod -- "Analyze & Embed" --> Gemini
    IntMod -- "Vector similarity + Incident link" --> IncMod
    IdMod & TenMod & RepMod & IncMod & IntMod & AudMod --> PG
```

---

## 6. End-to-End Request Lifecycle (Report Submission → Resolution)

1. **Onboarding:** Developer authenticates via Pi SDK → `identity` verifies via Pi API → `tenancy` creates Organization & Application → generates unique `app_identifier` and `reporting_slug`.
2. **Submission:** Customer opens `/report/{reporting_slug}` → authenticates via Pi SDK → submits issue + up to 3 screenshots → `reporting` validates MIME/magic bytes, strips EXIF, saves attachment via `StorageService`, creates `issue_reports` row with `tracking_ref` (e.g. `PIC-2026-000142`), commits DB transaction, and returns `201 Created` immediately.
3. **Async AI Pipeline:** `intelligence` worker redacts sensitive patterns → calls Gemini multimodal (`gemini-2.5-flash`) for structured facts, category, severity, and missing info → generates 768-dim embedding → queries `incidents` scoped to `application_id` via `pgvector` cosine similarity → links to existing incident or creates new incident via `incidents` service → synthesizes hypotheses, debugging steps, solutions, and verification checklist → saves `ai_investigations` and marks `ai_status = 'completed'`.
4. **Resolution:** Developer opens dashboard (`tenancy` enforces `application_id` + role) → reviews incident, linked reports, and AI investigation → optionally confirms/splits uncertain duplicate matches → updates status (`resolved` / `verified`), records `actual_cause` & `resolution_notes` → `audit` logs action → Customer views updated status & developer notes at `/track/{tracking_ref}`.

---

## 7. Multi-Tenant Data Isolation Guarantees

- Every application-scoped endpoint uses a FastAPI dependency: `require_app_role(app_id, allowed_roles)`.
- Every SQL query touching `incidents`, `issue_reports`, `report_attachments`, `ai_investigations`, or `audit_logs` includes an explicit `application_id = :app_id` predicate.
- Vector similarity queries **always** filter `WHERE application_id = :app_id` inside the database query — cross-application data leakage is impossible at the AI layer.
- Customer tracking endpoints verify `issue_reports.reporter_user_id == current_user.id`.
