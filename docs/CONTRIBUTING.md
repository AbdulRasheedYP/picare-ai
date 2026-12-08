# Contributing & Git Branching Workflow

PiCare AI follows a **granular, feature-branch workflow** modeled on production engineering teams: **1 branch = 1 focused module or task**, keeping pull requests small, testable, and easy to review.

---

## 1. Long-Lived Branches

| Branch | Purpose | Protection Rule |
|---|---|---|
| `main` | Release-ready production code | Protected. Merge only verified releases from `develop` (or `hotfix/*`). |
| `develop` | Integration branch | All completed feature/chore branches merge here after CI & tests pass. |

---

## 2. Granular Feature & Task Branch Plan

Every branch below is created from `develop` and merged back into `develop` once its Definition of Done passes:

### Sprint 0 – Foundation, Tooling & CI
- `chore/s0-repo-and-docker` — `.env.example`, `docker-compose.yml`, `.pre-commit-config.yaml`, GitHub Actions CI
- `chore/s0-backend-skeleton` — FastAPI Modular Monolith skeleton + `ruff`, `mypy`, `bandit`, `pytest`, `import-linter`
- `chore/s0-frontend-skeleton` — React (JS) + Vite + Tailwind + `eslint`, `prettier`, `vitest`

### Sprint 1 – Identity & Multi-Tenant Onboarding
- `feat/s1-db-schema-migrations` — SQLAlchemy async models + Alembic `pgvector` initial migration
- `feat/s1-pi-auth` — `identity` module (`/auth/pi`, `/auth/me`, `/auth/logout`, dev mock guard)
- `feat/s1-orgs-and-apps` — `tenancy` & `audit` modules (Org CRUD, RBAC invites, App registration, `reporting_slug`, isolation tests)
- `feat/s1-frontend-auth-onboarding` — `AuthContext` (Pi SDK), `Layout`, `/onboarding`, `/apps/:appId/settings`

### Sprint 2 – Reporting Portal & Customer Tracking
- `feat/s2-storage-and-portal-api` — `StorageService`, `reporting` portal submission, magic-byte & EXIF strip, rate limiting
- `feat/s2-customer-tracking-api` — `/reports/my`, `/reports/track/:ref`, attachment download, follow-ups
- `feat/s2-frontend-portal-tracking` — Mobile-first `/report/:slug`, `/my-reports`, `/track/:ref` UI

### Sprint 3 – Gemini AI Intelligence & `pgvector` Duplicate Engine
- `feat/s3-pii-redaction` — `redaction.py` secret/PII sanitizer + unit tests
- `feat/s3-gemini-analysis` — Gemini multimodal extraction & multi-step investigation synthesis + guardrails
- `feat/s3-pgvector-duplicates` — `pgvector` cosine similarity search, auto-link/`needs_review`/new incident, centroid math

### Sprint 4 – Developer Dashboard, Resolution & Launch QA
- `feat/s4-incidents-dashboard-api` — `incidents` dashboard metrics, filters, status/resolution updates, duplicate merge/split
- `feat/s4-frontend-dashboard-ui` — Developer Dashboard, Incident Workspace (Facts vs Hypotheses), Duplicate Review UI
- `feat/s4-privacy-and-e2e-qa` — `/privacy` page, Pi Browser 375px QA, full 9-step Acceptance Criteria E2E tests

### Supporting Branch Prefixes
- `fix/<scope>` — Bug fixes branched from `develop`
- `test/<scope>` — Additional unit/integration/security tests
- `docs/<scope>` — Documentation updates
- `hotfix/<scope>` — Urgent production fixes branched from `main` (merged back to both `main` and `develop`)

---

## 3. Conventional Commit Format

- `feat(reporting): add screenshot magic-byte validation`
- `fix(incidents): enforce application_id scope in vector query`
- `test(tenancy): add cross-app 403 isolation tests`
- `chore(ci): configure ruff, bandit, and pytest workflow`
- `docs(git): define granular feature branching strategy`

---

## 4. Merge Checklist (Before Merging Any Branch)
- [ ] All `pytest` unit & integration tests pass.
- [ ] `ruff check`, `mypy`, `bandit`, `import-linter`, and `eslint` report zero errors.
- [ ] No `.env` or secrets in diff.
- [ ] Related docs updated if API/DB contracts changed.
