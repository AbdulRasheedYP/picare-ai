# PiCare AI — Pi Next Hackathon Submission Kit

**Submission Deadline:** Tuesday, January 5, 2027 (11:59 PM PST / Jan 6, 2027 07:59 AM UTC)  
**Console URL:** `https://developers.minepi.com/hackathon/register`

---

## 1. Developer Web Console App Listing Copy

- **App Name:** `PiCare AI`
- **Tagline (Short):** AI Issue Intelligence, Semantic Bug Triage & Reliability Directory for Pi Ecosystem Apps.
- **Full Description (English):**
  PiCare AI helps Pi developers and 60M+ Pioneers keep Pi apps reliable. Developers create an isolated Reporting Portal link in a 4-step wizard; Pioneers report bugs with screenshots directly inside Pi Browser; Gemini AI automatically redacts secrets, extracts verified facts vs. unverified hypotheses, and clusters duplicate complaints via `pgvector`. Includes a live Pi Ecosystem Reliability Directory, Pioneer Bug-Hunter leaderboard, and official Pi Payments for Pro Workspaces and Priority Bug Boosts.
- **Logo File:** [`frontend/public/picare-logo.svg`](../frontend/public/picare-logo.svg) (export as `512x512` PNG when uploading to Console; uses original shield geometry adhering to Pi trademark rules).
- **Privacy Policy Route:** `/privacy`

---

## 2. 3-Minute YouTube Demo Video Script (All 5 Required Elements)

| Timestamp | Visual on Screen | Spoken Narrative |
|---|---|---|
| `0:00 – 0:30` | Landing Hero + `/directory` | Introduce **PiCare AI**: Pioneers struggle to report bugs cleanly, and Pi devs get spammed with duplicate DMs. Show live Pi App Reliability Directory. |
| `0:30 – 1:10` | **Pi Sign-In + 4-Step Onboarding Wizard** | Show official **Pi Authentication** (`Pi.authenticate`), walk smoothly through Org -> App Registration -> generated `/report/pimart-checkout` link. |
| `1:10 – 1:55` | **Mobile Reporting Portal (`/report/:slug`) + Priority Boost** | Show a non-technical Pioneer reporting a checkout spinner bug with screenshot in 375px Pi Browser view, receiving `PIC-2026-XXXXXX`, plus **1 Pi Priority Boost**. |
| `1:55 – 2:35` | **Developer Dashboard & AI Workspace** | Show 2 duplicate Pioneer reports grouped into 1 critical incident, **Confirmed Facts vs. AI Hypotheses** separation, screenshot inspection, and `PATCH` resolution + `5 Pi` Pro Upgrade receipt. |
| `2:35 – 3:00` | **Customer Tracking (`/track/:ref`) + Close** | Pioneer sees live `Resolved` status + developer fix notes & clicks **Confirm Resolved** (`Verified`). Summarize impact for 60M+ Pi users. |

---

## 3. Pre-Submission Operational Checklist

- [ ] Register **all team members** individually in `https://developers.minepi.com/` under the **Hackathon** tab.
- [ ] Submit the **Midpoint Submission** when the hackathon email arrives for extra judge feedback & visibility.
- [ ] Deploy backend (FastAPI + PostgreSQL 16 + `pgvector`) & frontend over **HTTPS**.
- [ ] Set production environment variables (`ENV=production`, `ENABLE_DEV_MOCK_AUTH=false`, strong 32+ char `SESSION_SECRET_KEY`, `PI_API_KEY`, `GEMINI_API_KEY`, `FRONTEND_ORIGIN`, `PUBLIC_PORTAL_BASE_URL`).
- [ ] Run `alembic upgrade head` (applies `0001_initial_schema` and `0002_pi_payments_and_pro_plans`) and optionally `python -m app.scripts.seed_hackathon_demo` to populate initial showcase apps.
- [ ] Configure **PiNet** in Pi Developer Web Console and capture real **Pi Browser mobile screenshots** for preview images.
- [ ] Upload public **<= 3 min YouTube Demo Video** link and submit form before **Jan 5, 2027 11:59 PM PST**.
