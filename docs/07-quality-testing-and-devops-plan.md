# 07 – Quality, Testing & DevSecOps Plan

**Purpose:** Ensure enterprise-grade code quality, automated testing, static security analysis, and dependency hygiene throughout development from Sprint 0 onward.

---

## 1. Backend Quality & Security Toolchain (`backend/`)

| Tool | Category | What It Enforces | Command |
|---|---|---|---|
| **`pytest` + `pytest-asyncio`** | Automated Testing | Unit, integration, DB/pgvector, and security isolation tests | `pytest -v` |
| **`pytest-cov`** | Code Coverage | Minimum **80% coverage** across `modules/` (`identity`, `tenancy`, `reporting`, `incidents`, `intelligence`) | `pytest --cov=app --cov-report=term-missing` |
| **`Ruff`** | Linter & Formatter | PEP8, bugbear (`B`), async pitfalls, import sorting, consistent formatting | `ruff check . && ruff format --check .` |
| **`Mypy`** | Static Type Checker | Strict typing across FastAPI routes, services, SQLAlchemy, and Pydantic | `mypy app` |
| **`Bandit`** | Python SAST | Detects hardcoded secrets, SQL string formatting, unsafe deserialization/subprocesses | `bandit -r app -ll` |
| **`pip-audit`** | Dependency Audit | Scans installed Python dependencies for known CVEs | `pip-audit` |
| **`import-linter`** | Architecture Guard | Enforces Modular Monolith boundaries (prevents cross-module private ORM imports) | `lint-imports` |

---

## 2. Frontend Quality & Security Toolchain (`frontend/`)

| Tool | Category | What It Enforces | Command |
|---|---|---|---|
| **`Vitest` + React Testing Library** | Automated Testing | Component behavior, form validation, loading/empty/error UI states | `npm test` |
| **`ESLint`** (`react-hooks`, `jsx-a11y`) | Linter + Accessibility | Hook safety, bug prevention, and accessibility compliance (PRD Sec 8.4) | `npm run lint` |
| **`Prettier`** | Formatter | Consistent JS/JSX/Tailwind formatting | `npm run format:check` |
| **`npm audit`** | Dependency Audit | Flags high/critical JS dependency vulnerabilities | `npm audit --audit-level=high` |
| **`vite build`** | Production Bundle Check | Verifies clean bundle compilation with zero unresolved imports | `npm run build` |

---

## 3. Automated Test Pyramid & Mandatory Security Tests

### 3.1 Unit Tests (`backend/tests/unit/`)
- **Redaction tests:** Verify JWTs, API keys, emails, phones, and passphrase-like sequences are masked before AI calls.
- **Duplicate threshold tests:** Verify similarity `>= 0.86` auto-links, `0.72–0.859` flags `needs_review`, `< 0.72` creates new incident, and centroid normalization math is accurate.
- **AI contract tests:** Mock `google-genai` responses to verify Pydantic validation, fallback handling on malformed/failed AI responses, and guardrail enforcement.
- **Production config guard:** Verify app startup raises an error if `ENABLE_DEV_MOCK_AUTH=true` when `ENV=production`.

### 3.2 Integration & Isolation Tests (`backend/tests/integration/`)
Run against an isolated PostgreSQL + `pgvector` test database:
- **Pi Auth flow:** Mock `https://api.minepi.com/v2/me` and test valid token (`200`), invalid token (`401`), and Pi API timeout (`502`).
- **Multi-Tenant Cross-App Isolation (Critical):**
  - User A (`owner` of Org 1 / App 1) attempts `GET /apps/{app2_id}/dashboard`, `GET /apps/{app2_id}/incidents`, `PATCH /apps/{app2_id}/incidents/{inc2_id}`, and `GET /apps/{app2_id}/attachments/{att2_id}` → **must all return `403`**.
  - Vector similarity query for App 1 **must never** match or return incidents belonging to App 2.
- **Customer Tracking Isolation (Critical):**
  - Pioneer A attempts `GET /reports/track/{pioneer_b_tracking_ref}` or `POST .../followups` → **must return `403`**.
- **Attachment Attack Tests:**
  - Upload `.txt` or executable renamed to `.png` → **rejected (`422`)** by magic-byte inspection.
  - Upload valid JPEG with EXIF GPS tags → persisted file has EXIF stripped.
  - Upload > 5 MB or > 3 files → **rejected (`422` / `413`)**.

---

## 4. Pre-Commit & Secret Leak Prevention

Configured in `.pre-commit-config.yaml` to block bad commits locally before reaching Git:
1. Secret detection (`gitleaks` or `detect-secrets`) — blocks `.env`, `GEMINI_API_KEY`, `PI_API_KEY`, or private keys.
2. `ruff check` & `ruff format --check`
3. `bandit` static security scan
4. `eslint` on staged frontend files
5. Trailing whitespace / YAML / JSON syntax checks

---

## 5. Continuous Integration (CI) Pipeline (`.github/workflows/ci.yml`)

Triggered on every `push` and `pull_request`:
1. **Backend Job** (with `pgvector/pgvector:pg16` service container):
   - Run `ruff check`, `ruff format --check`, `mypy app`, `lint-imports`
   - Run `bandit -r app -ll` and `pip-audit`
   - Run Alembic migrations (`alembic upgrade head`) against test Postgres
   - Run `pytest --cov=app`
2. **Frontend Job:**
   - Run `npm ci`
   - Run `npm run lint`, `npm test`, `npm audit --audit-level=high`, `npm run build`
3. **Secret Scan Job:**
   - Run `gitleaks` across commit diff.

---

## 6. Environment Configuration Contract (`.env.example`)

Never commit `.env`. Every environment uses explicit typed settings:
- `ENV` (`development | staging | production`)
- `DATABASE_URL` (`postgresql+asyncpg://...`)
- `SESSION_SECRET_KEY` (required, minimum 32 chars)
- `PI_API_BASE_URL` (`https://api.minepi.com`)
- `PI_API_KEY` (server-side Pi app key if needed)
- `ENABLE_DEV_MOCK_AUTH` (`false` by default; forbidden outside `development`)
- `GEMINI_API_KEY`
- `GEMINI_ANALYSIS_MODEL` (`gemini-2.5-flash`)
- `GEMINI_EMBEDDING_MODEL` (`gemini-embedding-001`)
- `STORAGE_BACKEND` (`local | s3`)
- `LOCAL_UPLOAD_DIR` (`./uploads`)
- `FRONTEND_ORIGIN` (`http://localhost:5173`)
