# Contributing & Git Branching Workflow

PiCare AI follows a strict **branch-wise development workflow** so `main` always stays stable, tested, and deployable.

---

## 1. Branch Structure

| Branch | Purpose | Rules |
|---|---|---|
| `main` | Production / release-ready code | Never commit directly during feature work. Merge only verified releases from `develop`. |
| `develop` | Active integration branch | All completed Sprint / feature branches merge here after tests & lint pass. |
| `chore/s0-*` | Sprint 0 setup & tooling branches | Branched from `develop`, merged back via PR / clean merge. |
| `feat/s1-*` … `feat/s4-*` | Sprint feature branches (or per-ticket `feat/<ticket>-<slug>`) | Branched from `develop`. Must pass `ruff`, `mypy`, `bandit`, `pytest`, `eslint`, and `npm run build` before merge. |
| `fix/<issue-slug>` | Bug fixes | Branched from `develop` (or `main` for hotfixes). |
| `docs/<topic>` | Documentation updates | Branched from `develop`. |

---

## 2. Sprint Branch Plan

1. `chore/s0-repo-scaffolding` — Repo skeleton, `docker-compose.yml`, quality/security tools, CI.
2. `feat/s1-identity-tenancy` — Pi Auth, Organizations, Apps, Reporting Links, RBAC & Isolation.
3. `feat/s2-reporting-portal` — Reporting Portal, Screenshot Upload + EXIF strip, Tracking.
4. `feat/s3-gemini-ai-pipeline` — Redaction, Gemini Multimodal Extraction, `pgvector` Duplicate Grouping.
5. `feat/s4-developer-dashboard` — Developer Dashboard, Incident Resolution, Notifications, Pi Browser QA.

---

## 3. Conventional Commit Format

Use clear, scoped commit messages:
- `feat(reporting): add screenshot magic-byte validation`
- `fix(incidents): enforce application_id filter on vector query`
- `test(tenancy): add cross-app 403 isolation integration tests`
- `chore(ci): configure ruff, bandit, and pytest workflow`
- `docs(git): add branch-wise contribution workflow`

---

## 4. Merge Checklist (Before Merging Any Branch)
- [ ] All `pytest` unit & integration tests pass.
- [ ] `ruff check`, `mypy`, `bandit`, and `eslint` report zero errors.
- [ ] No `.env` or secrets in diff.
- [ ] Related docs updated if API/DB contracts changed.
