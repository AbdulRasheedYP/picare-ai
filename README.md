# PiCare AI

**AI-Powered Application Reliability & Issue Intelligence Platform for the Pi Network Ecosystem**

PiCare AI helps Pi ecosystem application developers and businesses collect customer-reported problems through a simple Reporting Portal, automatically analyze reports and screenshots with Google Gemini, detect duplicate complaints into shared incidents via PostgreSQL `pgvector`, and guide developers through structured root-cause investigation and resolution tracking.

---

## Architecture & Tech Stack

- **Architecture Style:** Modular Monolith (`identity`, `tenancy`, `reporting`, `incidents`, `intelligence`, `audit`)
- **Frontend:** React (JavaScript) + Vite + Tailwind CSS + Official Pi Browser SDK
- **Backend:** Python 3.11+ + FastAPI + SQLAlchemy 2.0 (Async) + Alembic
- **Database:** PostgreSQL 16 + `pgvector`
- **AI Engine:** Google Gemini (`google-genai` SDK — multimodal analysis + 768-dim embeddings)

---

## Project Documentation

| Document | Description |
|---|---|
| [docs/PI](./docs/PI) | Updated MVP Product Requirements Document (PRD) |
| [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) | Modular Monolith architecture, module boundaries & request flow |
| [docs/CONTRIBUTING.md](./docs/CONTRIBUTING.md) | Granular Git branching workflow & commit conventions |
| [docs/01-database-design.md](./docs/01-database-design.md) | ERD, full PostgreSQL + `pgvector` DDL, indexes & multi-tenant isolation |
| [docs/02-api-specification.md](./docs/02-api-specification.md) | Complete `/api/v1` REST contracts, schemas & error codes |
| [docs/03-ai-pipeline-and-prompts.md](./docs/03-ai-pipeline-and-prompts.md) | Gemini investigation pipeline, PII redaction & `pgvector` thresholds |
| [docs/04-security-privacy-compliance.md](./docs/04-security-privacy-compliance.md) | Pi Auth verification, RBAC matrix, upload hardening & Mainnet checklist |
| [docs/05-frontend-ux-spec.md](./docs/05-frontend-ux-spec.md) | React route map, component tree & Pi Browser UX standards |
| [docs/06-sprint-and-engineering-plan.md](./docs/06-sprint-and-engineering-plan.md) | Ticket-by-ticket development plan (Sprints 0–4) & PRD traceability |
| [docs/07-quality-testing-and-devops-plan.md](./docs/07-quality-testing-and-devops-plan.md) | Quality, testing (`pytest`/`Vitest`), SAST (`bandit`), & CI/CD plan |

---

## Current Project Status

- **Phase:** Complete Project Planning & Engineering Design Done
- **Next Milestone:** Sprint 0 — Repo scaffolding (`backend/` + `frontend/`), `docker-compose.yml`, quality/security gates (`ruff`, `mypy`, `bandit`, `pytest`, `eslint`, `pre-commit`), and CI setup.
