# 05 – Frontend UX & Component Architecture Specification

**Stack:** React (JavaScript) + Vite + React Router + Tailwind CSS  
**Primary Environments:** Pi Browser (Mobile WebView) + Desktop Browsers (Developer Dashboard)

---

## 1. Route Map

| Route | Access | Purpose |
|---|---|---|
| `/` | Public | Landing page introducing PiCare AI, Pi Sign-In CTA, quick entry to My Reports & Developer Console |
| `/report/:reportingSlug` | Public View / Pi Auth on Submit | **Reporting Portal** for a specific Pi application (non-technical friendly form + screenshot upload) |
| `/my-reports` | Pi Authenticated | List of all issues submitted by the current Pioneer with status badges |
| `/track/:trackingRef` | Pi Authenticated (Owner) | Customer issue tracker: status timeline, developer updates, follow-up submission & resolution confirmation |
| `/onboarding` | Pi Authenticated | Create Organization, register Application, copy generated Reporting Portal link |
| `/apps/:appId/dashboard` | Org Member | **Developer Dashboard:** KPIs, incident queue, filters, recurring alerts, duplicate review queue |
| `/apps/:appId/incidents/:incidentId` | Org Member | **Incident Workspace:** AI investigation (facts vs hypotheses), linked customer reports, screenshots, status/cause/resolution editor |
| `/apps/:appId/settings` | Org Admin/Owner | Manage app metadata, reporting link, active toggle, and organization team members |
| `/privacy` | Public | Privacy Policy (required for Pi Mainnet listing) |

---

## 2. Frontend Feature-Modular Folder Structure

```text
frontend/src/
├── api/
│   └── client.js               # Fetch wrapper with credentials, CSRF/headers, error normalization
├── context/
│   └── AuthContext.jsx         # Pi SDK init, login/logout, user & org memberships state
├── components/
│   ├── Layout.jsx              # Responsive nav shell (mobile-first for Pi Browser)
│   ├── StatusBadge.jsx         # Consistent lifecycle badges (reported -> closed)
│   ├── SeverityBadge.jsx       # Critical / High / Medium / Low visual badges
│   ├── EmptyState.jsx          # Reusable empty/error/loading skeleton states
│   └── PiSignInButton.jsx      # Official Pi authentication trigger
├── features/
│   ├── portal/
│   │   ├── ReportForm.jsx      # Simple form, category pills, drag/tap screenshot upload, consent checkbox
│   │   └── ReportSuccessCard.jsx # Displays tracking_ref + copy button + link to /track/:ref
│   ├── tracking/
│   │   ├── StatusTimeline.jsx  # Visual 7-step lifecycle progress
│   │   └── FollowupThread.jsx  # Customer-developer public conversation & "Confirm Resolved" button
│   ├── onboarding/
│   │   ├── OrgSetupForm.jsx
│   │   └── AppSetupCard.jsx    # Displays generated app_identifier & copyable reporting URL
│   └── dashboard/
│       ├── KpiCards.jsx
│       ├── IncidentTable.jsx
│       ├── AiInvestigationPanel.jsx # Distinct tabs/cards: Confirmed Facts vs AI Hypotheses, Debug Steps, Checklist
│       ├── DuplicateReviewBanner.jsx # Confirm / Merge / Split actions
│       └── ResolutionForm.jsx
└── pages/                      # Thin route wrappers composing feature components
```

---

## 3. Critical UX & Visual Rules

1. **Zero Technical Jargon on Reporting Portal:** Plain labels (*"What went wrong?"*, *"What were you trying to do?"*, *"Add screenshot (optional)"*).
2. **Clear Separation of AI Facts vs. Hypotheses:** In `AiInvestigationPanel.jsx`, **Confirmed Facts** (observed in report/screenshot) and **AI Hypotheses (Unverified)** must live in visually distinct sections with a clear disclaimer badge (*"AI suggestion — verify before fixing"*).
3. **All States Handled:** Every page implements explicit **Loading** (skeletons), **Empty** (clear CTA), **AI Analysing** (polling or refresh indicator while `ai_status` is `pending/processing`), and **Error** states.
4. **Pi Browser Mobile-First:** Minimum 44px touch targets, single-column layout on `< 768px`, no horizontal scroll, and no external popup redirects during auth.
5. **Original Branding:** Clean, neutral professional SaaS palette (e.g., Slate + Indigo/Emerald accents) with original PiCare AI logo; never imitate official Pi Network brand marks.
