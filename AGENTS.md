# AGENTS.md – Engineering & AI Development Guidelines

This file defines the mandatory engineering rules, architectural boundaries, security invariants, and verification gates for **PiCare AI** (`picare-ai`). Every contributor and AI coding agent must follow these guidelines strictly.

---

## 1. Source of Truth & Scope Guardrails

1. **Product Scope:** Read [docs/PI](./docs/PI) before implementing features.
   - MVP uses **Method 1 (Reporting Portal)** only. **Do NOT implement a developer issue-ingestion API or SDK in MVP** (deferred to P2).
2. **Reference Docs (Keep in Sync):**
   - Architecture: [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
   - Database DDL: [docs/01-database-design.md](./docs/01-database-design.md)
   - REST API Contracts: [docs/02-api-specification.md](./docs/02-api-specification.md)
   - AI Pipeline: [docs/03-ai-pipeline-and-prompts.md](./docs/03-ai-pipeline-and-prompts.md)
   - Security & Pi Compliance: [docs/04-security-privacy-compliance.md](./docs/04-security-privacy-compliance.md)
   - Frontend UX: [docs/05-frontend-ux-spec.md](./docs/05-frontend-ux-spec.md)
   - Sprint Backlog: [docs/06-sprint-and-engineering-plan.md](./docs/06-sprint-and-engineering-plan.md)
   - Testing & DevSecOps: [docs/07-quality-testing-and-devops-plan.md](./docs/07-quality-testing-and-devops-plan.md)
   - Git Workflow: [docs/CONTRIBUTING.md](./docs/CONTRIBUTING.md)

---

## 2. Git & Branching Discipline

- **Never** commit feature code directly to `main` or `develop`.
- Work strictly inside the granular branch assigned for the task (e.g., `chore/s0-repo-and-docker`, `feat/s1-pi-auth`) branched from `develop`.
- Follow Conventional Commits (`feat(scope): ...`, `fix(scope): ...`, `test(scope): ...`, `chore(scope): ...`, `docs(scope): ...`).
- Never commit `.env`, API keys, credentials, or local `uploads/`.

---

## 3. Repository Layout & Strict Code Placement

- **Strict Separation:**
  - **Backend code (`backend/`):** All Python/FastAPI code, SQLAlchemy models, Alembic migrations, Gemini AI pipeline, and backend tests **must** live strictly inside `backend/`. Never place backend Python files in the repo root or inside `frontend/`.
  - **Frontend code (`frontend/`):** All React/JavaScript/Tailwind UI code, Pi SDK client wrappers, and frontend tests **must** live strictly inside `frontend/`. Never place frontend JS/JSX/CSS files in the repo root or inside `backend/`.
  - **Repo Root:** Reserved strictly for `README.md`, `AGENTS.md`, `docs/`, and shared config (`docker-compose.yml`, `.env.example`, `.gitignore`, `.pre-commit-config.yaml`, `.github/`). All planning/architecture/PRD docs live inside `docs/`.

---

## 4. Modular Monolith & Clean Code Rules (`backend/`)

- **Domain Layout:** Organize domain code under `backend/app/modules/{identity,tenancy,reporting,incidents,intelligence,audit}`.
- **Internal Module Structure:** Inside each module, keep clean single-responsibility files:
  - `router.py` (HTTP transport & Pydantic validation only — **zero business logic**).
  - `service.py` (domain business logic, transaction coordination, audit/event emission).
  - `models.py` (private SQLAlchemy ORM models owned by this module).
  - `schemas.py` (Pydantic v2 request/response/AI schemas).
  - `contracts.py` (public interface/DTOs exposed to other modules, when needed).
- **Zero Cross-Module ORM Imports:** Module A must **never** import Module B's SQLAlchemy models or query Module B's tables directly. Communicate exclusively via Module B's service interface (`contracts.py`/`service.py`) or domain events (`shared/events.py`).
- **Keep `shared/` Pure:** `app/shared/` contains infrastructure primitives only (`config`, `database`, `errors`, `events`, `rate_limit`, `storage`) — never business logic.
- **No Raw Dicts or Raw SQL Concatenation:** Validate all API payloads and Gemini outputs with Pydantic v2 schemas; always use parameterized SQLAlchemy queries.
- **Code Quality:** Small single-purpose functions with shallow nesting, early returns, explicit type annotations, concise docstrings, and zero duplicated logic.

---

## 5. Non-Negotiable Security, Isolation & AI Invariants

1. **Strict `application_id` Isolation:** Every query and `pgvector` similarity search on `incidents`, `issue_reports`, `report_attachments`, `report_followups`, `ai_investigations`, and `audit_logs` **must** include an explicit `application_id` filter.
2. **Authorization Checks:**
   - Developer/dashboard endpoints must verify membership and role via `require_app_role`.
   - Customer tracking endpoints must verify `issue_reports.reporter_user_id == current_user.id`.
3. **Pi Authentication Compliance:**
   - Always verify Pi access tokens server-side via Pi Platform `/v2/me`.
   - Never add alternative (email/OAuth) login methods for Mainnet builds.
   - `ENABLE_DEV_MOCK_AUTH=true` must raise a startup error if `ENV != "development"`.
4. **Upload Hardening:** Validate PNG/JPEG/WebP magic bytes, enforce `<= 5 MB` and `<= 3` files per report, strip EXIF via Pillow, and store with randomized UUID keys.
5. **AI Safety Guardrails:**
   - Run `redaction.py` before sending any report text to Gemini.
   - Always distinguish `confirmed_facts` from `ai_hypotheses`.
   - Never claim access to third-party logs/source code and never auto-execute generated code.
6. **Audit Trail:** Record `audit_logs` for org/member/app mutations, incident status/severity/resolution updates, and duplicate merge/split actions.

---

## 6. Frontend Structure & Standards (`frontend/`)

- **Stack:** React (JavaScript) + Vite + Tailwind CSS + Official Pi Browser SDK.
- **Strict Folder Structure (`frontend/src/`):**
  - `api/` — centralized HTTP/fetch client & endpoint modules (never scatter raw `fetch` calls inside UI components).
  - `context/` — auth and app-wide React contexts (`AuthContext.jsx`).
  - `components/` — shared reusable UI primitives (`Layout`, badges, skeletons, buttons).
  - `features/<domain>/` — domain-specific feature components (`portal/`, `tracking/`, `onboarding/`, `dashboard/`).
  - `pages/` — thin route-level views composing `features/` and `components/`.
- **Clean UI & Safety:** Mobile-first (`375px` Pi Browser viewport) and desktop responsive, no horizontal overflow, minimum 44px touch targets, small reusable components, and never use `dangerouslySetInnerHTML` on user-submitted or AI-generated content.
- **UI States:** Every view must handle **Loading**, **Empty**, **Error**, and (where applicable) **AI Analysing** states cleanly.

---

## 7. Code Quality & Verification Gates

Before considering any task or branch complete, run the applicable checks:

- **Backend:**
  - `ruff check .` and `ruff format --check .`
  - `mypy app`
  - `bandit -r app -ll`
  - `lint-imports`
  - `pytest -v` (including negative cross-tenant isolation tests for any new/modified endpoint)
- **Frontend:**
  - `npm run lint`
  - `npm test`
  - `npm run build`

If any API contract or database schema changes during implementation, update the corresponding file in `docs/` in the same branch.
