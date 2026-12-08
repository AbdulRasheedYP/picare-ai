# 06 – Complete Development & Sprint Execution Plan

**Source of Truth:** [PI](../PI) (Sections 1–9) & [ARCHITECTURE.md](../ARCHITECTURE.md)  
**Target:** Production-grade Modular Monolith MVP covering all **17 P0 features**, **4 MVP workflows**, and **9 Acceptance Criteria**.

---

## 1. Release & Sprint Roadmap

| Phase | Focus | Outcome |
|---|---|---|
| **Sprint 0** | Repo Setup, Tooling, Quality & Security Gates | Working local dev skeleton, Docker Postgres+`pgvector`, `pytest`/`ruff`/`mypy`/`bandit`/`eslint`/`pre-commit`/CI ready |
| **Sprint 1** | Identity (`identity`) & Multi-Tenant Onboarding (`tenancy`) | Pi Auth verification, Org & App registration, team invites, unique reporting link, strict app isolation |
| **Sprint 2** | Reporting Portal & Customer Tracking (`reporting`) | Mobile/Pi Browser reporting page, validated screenshot upload, tracking ref, customer status & follow-ups |
| **Sprint 3** | Gemini AI Investigation & Duplicate Engine (`intelligence`) | Redaction, Gemini multimodal extraction, `pgvector` incident grouping, hypotheses, debug steps & checklists |
| **Sprint 4** | Developer Dashboard, Resolution (`incidents`) & Hardening | Dashboard KPIs, incident filters, duplicate merge/split, resolution workflow, customer updates, Pi Browser QA |

---

## 2. Detailed Ticket-by-Ticket Development Backlog

### Sprint 0: Project Setup, Quality & Security Foundation
| ID | Layer | Task | Acceptance Criteria |
|---|---|---|---|
| `S0-01` | Infra | Initialize Git repo, `.gitignore`, `.env.example`, and `docker-compose.yml` (`pgvector/pgvector:pg16`) | `docker compose up -d` starts Postgres with `vector` extension enabled |
| `S0-02` | Backend | Scaffold `backend/` Modular Monolith layout + `pyproject.toml` (`fastapi`, `sqlalchemy`, `alembic`, `google-genai`, `pillow`, `pytest`, `ruff`, `mypy`, `bandit`) | `uvicorn` boots `/api/v1/health`; `ruff`, `mypy`, `bandit`, `pytest` run cleanly |
| `S0-03` | Frontend | Scaffold `frontend/` React (JS) + Vite + Tailwind CSS + ESLint + Prettier + Vitest | `npm run dev`, `npm run lint`, `npm test`, and `npm run build` succeed |
| `S0-04` | DevSecOps | Configure `.pre-commit-config.yaml` and `.github/workflows/ci.yml` | Commits & PRs automatically run lint, typecheck, SAST (`bandit`), secret checks, and tests |

---

### Sprint 1: Pi Authentication, RBAC & Developer Onboarding (P0 #1, #2, #3, #4, #16)
| ID | Module | Task | PRD Mapping | Acceptance Criteria |
|---|---|---|---|---|
| `S1-BE-01` | `shared` | Implement `config.py`, async `database.py`, `errors.py`, `events.py`, and initial Alembic migration (`0001_initial_schema`) | Sec 3, 4 | Migration applies all 10 tables, triggers, `tracking_ref_seq`, and HNSW indexes |
| `S1-BE-02` | `identity` | Implement `POST /auth/pi` (Pi `/v2/me` verification via `httpx`), session cookie/JWT, `GET /auth/me`, `POST /auth/logout`, plus dev-only mock auth guard | Sec 4, P0 #1 | Valid Pi token creates/updates user & sets HTTP-only cookie; prod blocks mock auth |
| `S1-BE-03` | `tenancy` | Implement Org CRUD (`POST /orgs`, `GET /orgs`) & member invite/role management (`POST /orgs/{id}/members`, `PATCH /members/{id}`) | Sec 3.A, P0 #2 | Creator becomes `owner`; `owner`/`admin` can invite existing Pioneers by `pi_username` |
| `S1-BE-04` | `tenancy` | Implement App registration (`POST /orgs/{id}/apps`, `GET /apps/{id}`, `PATCH /apps/{id}`), unique `app_identifier` + `reporting_slug`, and `require_app_role` | Sec 3.A, 3.B, P0 #3, #4, #16 | Unique reporting URL generated; cross-org/app requests return `403` |
| `S1-BE-05` | `audit` | Implement `record_audit_event` service & wire into org/member/app mutations | Sec 6, P0 #17 | Every org/member/app mutation creates an immutable `audit_logs` entry |
| `S1-FE-01` | `frontend` | Build `AuthContext` (official Pi SDK `Pi.authenticate` + dev mock fallback in dev mode), `Layout`, `Landing`, and `/privacy` skeleton | Sec 4, P0 #1 | Pioneer can sign in with Pi and see authenticated state |
| `S1-FE-02` | `frontend` | Build `/onboarding` & `/apps/:appId/settings` (create org, register app, copy reporting URL, manage team members) | Sec 3.A, Workflow 1 | Business registers org + app and copies functional `/report/:slug` link |

---

### Sprint 2: Customer Reporting Portal & Issue Tracking (P0 #4, #5, #6, #14)
| ID | Module | Task | PRD Mapping | Acceptance Criteria |
|---|---|---|---|---|
| `S2-BE-01` | `shared` | Implement `StorageService` protocol + `LocalStorageService` (UUID keys, sanitized paths) | Sec 3.C, P0 #6 | Files save/read cleanly via abstract interface |
| `S2-BE-02` | `reporting` | Implement `GET /portal/{slug}` and `POST /portal/{slug}/reports` (`multipart/form-data`, 0–3 images, Pillow magic-byte check, EXIF strip, `PIC-YYYY-NNNNNN`) | Sec 3.C, P0 #5, #6, #17 | Spoofed/oversized files rejected (`422`); valid submission commits & dispatches `ReportSubmittedEvent` |
| `S2-BE-03` | `reporting` | Implement `GET /reports/my`, `GET /reports/track/{ref}`, authorized attachment endpoint, and `POST /reports/track/{ref}/followups` | Sec 3.I, P0 #14 | Only `reporter_user_id` can view/comment on their report; others get `403` |
| `S2-BE-04` | `shared` | Add rate-limiting middleware/dependency on `/auth/pi`, `/portal/{slug}/reports`, and `/followups` | P0 #17 | Exceeding threshold returns `429 RATE_LIMITED` |
| `S2-FE-01` | `frontend` | Build mobile/Pi Browser-first `/report/:slug` (`ReportForm` with plain-language prompts, category selector, screenshot preview, consent checkbox, `ReportSuccessCard`) | Sec 3.C, Workflow 2 | Non-technical Pioneer can submit issue + screenshot in < 1 minute on mobile viewport |
| `S2-FE-02` | `frontend` | Build `/my-reports` and `/track/:trackingRef` (7-step `StatusTimeline`, public developer updates, follow-up form, "Confirm Resolved") | Sec 3.I, P0 #14 | Pioneer sees live status, AI processing state, and resolution details |

---

### Sprint 3: Gemini AI Intelligence & `pgvector` Duplicate Engine (P0 #7, #8, #9, #10, #11)
| ID | Module | Task | PRD Mapping | Acceptance Criteria |
|---|---|---|---|---|
| `S3-BE-01` | `intelligence` | Implement `redaction.py` (mask tokens, API keys, passphrases, emails, phones) | Sec 3.D, P0 #17 | Unit tests verify sensitive patterns are masked before Gemini calls |
| `S3-BE-02` | `intelligence` | Implement Gemini multimodal extractor (`gemini-2.5-flash` + screenshot vision + Pydantic `ExtractionResult`) | Sec 3.D, 3.F, P0 #7, #8 | Extracts `confirmed_facts`, `missing_information`, category, and severity with reasoning |
| `S3-BE-03` | `intelligence` | Implement Gemini 768-dim embedding + `pgvector` cosine search in `duplicate_service.py` + centroid update + `incidents` auto-link / `needs_review` / new incident creation | Sec 3.E, P0 #9, #10 | Similar reports group into one incident; `needs_review` flagged for 0.72–0.859; zero cross-app leaks |
| `S3-BE-04` | `intelligence` | Implement multi-step `InvestigationPlan` synthesis (`ai_hypotheses`, `debugging_steps`, `potential_solutions`, `verification_checklist`) + guardrail checks + failure fallback | Sec 3.F, P0 #11 | Hypotheses clearly separated from facts; failed AI never drops the user report |

---

### Sprint 4: Developer Dashboard, Resolution Management & Release QA (P0 #12, #13, #15, #16, #17)
| ID | Module | Task | PRD Mapping | Acceptance Criteria |
|---|---|---|---|---|
| `S4-BE-01` | `incidents` | Implement `GET /apps/{id}/dashboard`, `GET /apps/{id}/incidents` (search, filter, sort, pagination), and `GET /apps/{id}/incidents/{inc_id}` | Sec 3.G, P0 #12 | Returns metrics (`total_reports`, `open_incidents`, `critical_high`, `recurring`, `affected_users`) & full incident details |
| `S4-BE-02` | `incidents` | Implement `PATCH /apps/{id}/incidents/{inc_id}` (status lifecycle, severity override, assignment, `actual_cause`, `resolution_notes`, notify reporters) + `POST /notes` + audit logs | Sec 3.H, P0 #13, #15 | Status syncs to linked reports; `notify_reporters=true` publishes update visible on `/track/:ref` |
| `S4-BE-03` | `incidents` | Implement `POST /apps/{id}/reports/{rep_id}/duplicate-decision` (`confirm`, `merge_into`, `split_new`) with count/centroid recalculation | Sec 3.E, P0 #10 | Developer can split false-positive duplicates or merge missed duplicates safely |
| `S4-FE-01` | `frontend` | Build `/apps/:appId/dashboard` (`KpiCards`, category breakdown, filters, `IncidentTable`, duplicate-review badge) | Sec 3.G, P0 #12 | Developer sees prioritized incidents, affected user estimates, and recurring bugs |
| `S4-FE-02` | `frontend` | Build `/apps/:appId/incidents/:incidentId` (`AiInvestigationPanel`, linked reports & screenshot viewer, `DuplicateReviewBanner`, `ResolutionForm`, notes) | Sec 3.G, 3.H, P0 #11, #13, #15 | Developer reviews AI findings, confirms/splits duplicates, and records resolution |
| `S4-QA-01` | Full Stack | Complete `/privacy` content, Pi Browser responsive QA (375px & desktop), run full security/isolation test suite & 9 Acceptance Criteria E2E test | Sec 4, 7, P0 #16, #17 | All 9 PRD Acceptance Criteria pass end-to-end |

---

## 3. P1 Stretch Backlog (Only After All P0 Tickets Pass QA)
- **P1-01:** Developer assignment notifications & "Assigned to Me" dashboard filter (`assigned_to_user_id` column already exists in `incidents`).
- **P1-02:** Time-series reliability analytics chart (reports/day, MTTR — Mean Time to Resolution, response time).
- **P1-03:** Resolution verification prompt where Pioneers explicitly verify whether a deployed fix solved their issue (`verified` status transition).
- **P1-04:** Enhanced AI investigation re-run trigger when a developer or customer adds major new evidence in follow-ups.

---

## 4. PRD Acceptance Criteria Verification Scenarios (Section 7 of [PI](../PI))

Every release candidate must pass this exact 9-step E2E verification flow:
1. **Register App:** Developer signs in via Pi Auth, creates an org, and registers an app.
2. **Generate Link:** Platform generates unique `/report/{reporting_slug}`; developer copies it.
3. **Customer Submits Report:** Pioneer opens `/report/{reporting_slug}`, submits bug + screenshot + consent, receives `PIC-2026-XXXXXX`.
4. **AI Analysis:** Background pipeline redacts secrets, extracts confirmed facts, classifies category, estimates severity, and generates investigation plan.
5. **Duplicate Detection:** A second Pioneer submits a semantically similar report; `pgvector` detects similarity.
6. **Incident Grouping:** Second report links to the existing `Incident`, incrementing `report_count` and `estimated_affected_users`.
7. **Developer Dashboard:** Developer views the incident, confirmed facts vs. AI hypotheses, debugging steps, and screenshots.
8. **Resolution:** Developer updates status to `resolved`, records `actual_cause` + `resolution_notes`, and enables reporter notification.
9. **Customer Tracking:** Pioneer opens `/track/{tracking_ref}` and sees the `resolved` status and developer's resolution update.

---

## 5. Success Metrics Instrumentation (Section 8 of [PI](../PI))

All MVP metrics defined in PRD Section 8 are directly computable from the schema without third-party trackers:
- **Adoption:** `COUNT(organizations)`, `COUNT(applications WHERE is_active)`, `COUNT(issue_reports)`
- **AI & Duplicate Quality:** Ratio of `auto_linked` vs `confirmed` vs `split` in `issue_reports.duplicate_review_status`
- **Resolution Performance:** `AVG(resolved_at - created_at)` and time from report creation to first developer `report_followups` / status update
- **Engagement:** Distinct active `reporter_user_id`s and returning reporters/developers via `last_login_at`
