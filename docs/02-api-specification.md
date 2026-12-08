# 02 – REST API Specification (`/api/v1`)

**Protocol:** HTTPS + JSON (`multipart/form-data` for report screenshot uploads)  
**Scope:** MVP (Reporting Portal + Developer Dashboard + Pi Auth — no Developer Ingestion API in MVP per [PI](./PI))

---

## 1. Global Conventions

### 1.1 Base URL & Versioning
- All endpoints are served under `/api/v1`.
- Request ID header `X-Request-ID` is accepted or auto-generated and returned on every response.

### 1.2 Authentication
- Primary auth mechanism: HTTP-only `Secure`, `SameSite=Lax` session cookie (`picare_session`) issued after server-side Pi Platform token verification.
- CSRF protection: `X-CSRF-Token` or strict `Origin` verification for cookie-authenticated state-changing requests (`POST`, `PATCH`, `DELETE`).

### 1.3 Standard Error Envelope
Every non-2xx response returns a uniform JSON structure:

```json
{
  "error": {
    "code": "FORBIDDEN_APP_ACCESS",
    "message": "You do not have permission to access this application.",
    "details": null,
    "request_id": "req_01JEV..."
  }
}
```

### 1.4 Pagination Envelope
List endpoints accept `?page=1&page_size=20` (max `page_size=100`) and return:

```json
{
  "items": [],
  "pagination": {
    "page": 1,
    "page_size": 20,
    "total_items": 42,
    "total_pages": 3
  }
}
```

---

## 2. Module: `identity` (`/api/v1/auth`)

### `POST /api/v1/auth/pi`
Verify Pi SDK access token against Pi Platform API (`/v2/me`) and create an authenticated session.
- **Auth:** Public (Rate-limited)
- **Request:**
```json
{
  "access_token": "pi_sdk_access_token_string"
}
```
- **Response `200 OK`:**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "pi_uid": "pi_uid_12345",
    "pi_username": "pioneer_alex"
  }
}
```
- **Errors:** `401 INVALID_PI_TOKEN`, `429 RATE_LIMITED`, `502 PI_PLATFORM_UNAVAILABLE`

### `GET /api/v1/auth/me`
Get current authenticated user and their organization memberships.
- **Auth:** Authenticated
- **Response `200 OK`:**
```json
{
  "user": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "pi_uid": "pi_uid_12345",
    "pi_username": "pioneer_alex"
  },
  "organizations": [
    {
      "organization_id": "a1b2c3...",
      "name": "PiPay Labs",
      "slug": "pipay-labs",
      "role": "owner"
    }
  ]
}
```

### `POST /api/v1/auth/logout`
Invalidate session cookie.
- **Auth:** Authenticated
- **Response `204 No Content`**

---

## 3. Module: `tenancy` (`/api/v1/orgs`, `/api/v1/apps`)

### `POST /api/v1/orgs`
Create a new developer/business organization. Caller automatically becomes `owner`.
- **Auth:** Authenticated
- **Request:**
```json
{
  "name": "PiPay Labs",
  "slug": "pipay-labs"
}
```
- **Response `201 Created`:** Organization object (`id`, `name`, `slug`, `role: "owner"`, `created_at`).
- **Errors:** `409 ORG_SLUG_TAKEN`, `422 VALIDATION_ERROR`

### `GET /api/v1/orgs`
List organizations the current user belongs to.
- **Auth:** Authenticated

### `GET /api/v1/orgs/{org_id}/members`
List members and roles in an organization.
- **Auth:** Org member (`owner | admin | developer | viewer`)

### `POST /api/v1/orgs/{org_id}/members`
Invite/add an existing PiCare user by `pi_username`.
- **Auth:** Org `owner` or `admin`
- **Request:**
```json
{
  "pi_username": "dev_sara",
  "role": "developer"
}
```
- **Response `201 Created`**
- **Errors:** `404 USER_NOT_FOUND` (user must have signed in with Pi at least once), `409 ALREADY_MEMBER`, `403 FORBIDDEN`

### `PATCH /api/v1/orgs/{org_id}/members/{member_id}`
Update a team member's role (`admin | developer | viewer`). Only `owner` can promote/demote `admin`.
- **Auth:** Org `owner` or `admin`

### `POST /api/v1/orgs/{org_id}/apps`
Register a new Pi application under the organization and generate its unique `app_identifier` and `reporting_slug`.
- **Auth:** Org `owner` or `admin`
- **Request:**
```json
{
  "name": "PiMart Checkout",
  "description": "Marketplace app for Pioneers",
  "pi_app_url": "https://pimart.pinet.com",
  "reporting_slug": "pimart-checkout"
}
```
- **Response `201 Created`:**
```json
{
  "id": "9f8c7d...",
  "organization_id": "a1b2c3...",
  "name": "PiMart Checkout",
  "description": "Marketplace app for Pioneers",
  "app_identifier": "app_9f8c7d12",
  "reporting_slug": "pimart-checkout",
  "reporting_url": "https://picare.example.com/report/pimart-checkout",
  "is_active": true,
  "created_at": "2026-12-08T09:20:00Z"
}
```
- **Errors:** `409 REPORTING_SLUG_TAKEN`

### `GET /api/v1/orgs/{org_id}/apps`
List all applications belonging to an organization.
- **Auth:** Org member

### `GET /api/v1/apps/{app_id}`
Get application metadata, settings, and reporting URL.
- **Auth:** App org member

### `PATCH /api/v1/apps/{app_id}`
Update application name, description, `pi_app_url`, `is_active`, or `settings`.
- **Auth:** Org `owner` or `admin`

---

## 4. Module: `reporting` (`/api/v1/portal`, `/api/v1/reports`)

### `GET /api/v1/portal/directory`
Public Pi Ecosystem Health Directory returning active applications, aggregate resolution rates, and top Pioneer bug-hunter stats (`pi_username`, `total_reports`, `resolved_reports`).
- **Auth:** Public

### `GET /api/v1/portal/{reporting_slug}`
Fetch minimal public metadata required to render an application's Reporting Portal page.
- **Auth:** Public (no sensitive org/user data returned)
- **Response `200 OK`:**
```json
{
  "application_id": "9f8c7d...",
  "name": "PiMart Checkout",
  "description": "Marketplace app for Pioneers",
  "reporting_slug": "pimart-checkout",
  "is_active": true,
  "allowed_categories": ["crash", "payment", "auth", "performance", "ui_ux", "integration", "other"]
}
```
- **Errors:** `404 APP_NOT_FOUND`, `403 PORTAL_DISABLED`

### `GET /api/v1/portal/directory`
Public Ecosystem Health Directory returning active Pi applications (`health_status`, resolution rates), recent `live_pulse` reliability events, and `top_bug_hunters` with Hunter tier badges (`Bronze Scout`, `Silver Sentinel`, `Gold Guardian`).
- **Auth:** Public

### `POST /api/v1/portal/nominate`
Nominate an unclaimed Pi ecosystem application so Pioneers can track its health and submit reports immediately (cold-start community mode).
- **Auth:** Authenticated Pioneer (Rate-limited)
- **Request:** `{ "name": "PiNet Explorer", "pi_app_url": "https://explorer.pinet.com", "description": "..." }`

### `POST /api/v1/apps/{app_id}/claim`
Attach an unclaimed community-tracked Pi application (`is_claimed == false`) to a developer organization (`owner | admin`), writing an `audit_logs` entry.
- **Auth:** Authenticated Org `owner | admin`
- **Errors:** `404 APP_NOT_FOUND`, `409 APP_ALREADY_CLAIMED`, `403 FORBIDDEN_ORG_ACCESS`

### `GET /api/v1/portal/{reporting_slug}/pulse`
Fetch live DownDetector health status (`operational | degraded | critical`) and public-safe known incidents (`viewer_has_voted` populated when signed in) for `/report/:slug`.
- **Auth:** Public / Optional Pi Session

### `POST /api/v1/portal/{reporting_slug}/incidents/{incident_id}/me-too`
Idempotently confirm `"I am affected too (+1)"` on an incident scoped strictly to `{reporting_slug}`'s `application_id`, incrementing `estimated_affected_users`.
- **Auth:** Authenticated Pioneer (Rate-limited)
- **Errors:** `404 APP_NOT_FOUND`, `404 INCIDENT_NOT_FOUND` (including cross-tenant IDs)

### `POST /api/v1/portal/{reporting_slug}/reports`
Submit a new customer issue report with up to 3 screenshots. Triggers asynchronous AI analysis.
- **Auth:** Authenticated Pioneer (Rate-limited)
- **Content-Type:** `multipart/form-data`
- **Form Fields:**
  - `title` (string, 5–200 chars, required)
  - `description` (string, 15–5000 chars, required)
  - `category` (enum, required)
  - `steps_to_reproduce` (string, optional, max 3000 chars)
  - `device_info_consented` (boolean, default `false`)
  - `device_browser_info` (JSON string, accepted only if `device_info_consented == true`)
  - `screenshots` (0–3 image files, PNG/JPEG/WebP, max 5 MB each)
- **Response `201 Created`:**
```json
{
  "id": "rep_123...",
  "tracking_ref": "PIC-2026-000142",
  "status": "reported",
  "ai_status": "pending",
  "created_at": "2026-12-08T09:25:00Z"
}
```

### `GET /api/v1/reports/my`
List all reports submitted by the currently authenticated Pioneer across apps.
- **Auth:** Authenticated
- **Query Params:** `page`, `page_size`, `status`

### `GET /api/v1/reports/track/{tracking_ref}`
View full report status, linked incident status, public developer updates, and follow-up thread.
- **Auth:** Authenticated (`issue_reports.reporter_user_id == current_user.id`)
- **Response `200 OK`:**
```json
{
  "tracking_ref": "PIC-2026-000142",
  "application_name": "PiMart Checkout",
  "title": "Payment spins forever on checkout",
  "category": "payment",
  "status": "in_progress",
  "ai_status": "completed",
  "incident_summary": {
    "status": "in_progress",
    "severity": "critical",
    "resolution_notes": null
  },
  "attachments": [
    {
      "id": "att_1",
      "url": "/api/v1/reports/track/PIC-2026-000142/attachments/att_1",
      "mime_type": "image/png"
    }
  ],
  "followups": [
    {
      "id": "fu_1",
      "author_role": "developer",
      "message": "We identified a timeout in the payment approval callback and are deploying a fix.",
      "created_at": "2026-12-08T10:15:00Z"
    }
  ],
  "created_at": "2026-12-08T09:25:00Z",
  "updated_at": "2026-12-08T10:15:00Z"
}
```

### `GET /api/v1/reports/track/{tracking_ref}/attachments/{attachment_id}`
Authorized download/preview of an attachment for the report owner.
- **Auth:** Authenticated (`reporter_user_id == current_user.id`)

### `POST /api/v1/reports/track/{tracking_ref}/followups`
Allow the reporting customer to submit additional details or confirm whether the issue is resolved.
- **Auth:** Authenticated (`reporter_user_id == current_user.id`)
- **Request:**
```json
{
  "message": "Tested again on Pi Browser v1.9 and it still freezes on Step 3.",
  "confirm_resolved": false
}
```
- **Response `201 Created`**

---

## 5. Module: `incidents` & Developer Dashboard (`/api/v1/apps/{app_id}`)

All endpoints below require membership in the organization owning `app_id` and enforce `application_id == app_id`.

### `GET /api/v1/apps/{app_id}/dashboard`
Get application reliability metrics and incident overview.
- **Auth:** App org member (`owner | admin | developer | viewer`)
- **Response `200 OK`:**
```json
{
  "application_id": "9f8c7d...",
  "metrics": {
    "total_reports": 48,
    "open_incidents": 9,
    "critical_high_incidents": 3,
    "recurring_incidents": 5,
    "needs_duplicate_review": 2,
    "total_estimated_affected_users": 37
  },
  "by_category": {
    "payment": 18,
    "auth": 9,
    "ui_ux": 12,
    "crash": 9
  },
  "recent_incidents": []
}
```

### `GET /api/v1/apps/{app_id}/incidents`
List and filter incidents for the application.
- **Auth:** App org member
- **Query Params:**
  - `status` (comma-separated, e.g. `reported,analysing,under_review,in_progress`)
  - `severity` (`critical,high,medium,low`)
  - `category`
  - `needs_review` (`true | false`)
  - `q` (search title/summary)
  - `sort` (`severity | report_count | updated_at | created_at`)
  - `page`, `page_size`

### `GET /api/v1/apps/{app_id}/incidents/{incident_id}`
Fetch full incident details: all linked reports, screenshots, AI investigation analyses (facts, hypotheses, debugging steps, solutions, checklist), and notes/followups.
- **Auth:** App org member

### `GET /api/v1/apps/{app_id}/attachments/{attachment_id}`
Authorized attachment fetch strictly scoped to `application_id == app_id`.
- **Auth:** App org member

### `PATCH /api/v1/apps/{app_id}/incidents/{incident_id}`
Update incident status, assign developer, override severity, or record actual cause & resolution notes. Syncs public status to linked `issue_reports`.
- **Auth:** App `owner | admin | developer`
- **Request:**
```json
{
  "status": "resolved",
  "severity": "high",
  "assigned_to_user_id": "user_uuid",
  "actual_cause": "Missing idempotency check in Pi payment completion callback.",
  "resolution_notes": "Added backend transaction state guard; users can retry safely.",
  "notify_reporters": true
}
```
- **Response `200 OK`:** Updated incident object.
- **Side Effects:** Writes `audit_logs` entry; if `notify_reporters == true` and `resolution_notes` provided, appends a public `report_followups` update for affected reports.

### `POST /api/v1/apps/{app_id}/incidents/{incident_id}/notes`
Add a public status update to all linked reports or an internal developer-only technical note.
- **Auth:** App `owner | admin | developer`
- **Request:**
```json
{
  "message": "Reproduced on iOS Pi Browser. Investigating payment callback logs.",
  "is_public": false
}
```

### `POST /api/v1/apps/{app_id}/reports/{report_id}/duplicate-decision`
Resolve an uncertain duplicate match (`confirm`, `merge_into`, or `split_new`).
- **Auth:** App `owner | admin | developer`
- **Request:**
```json
{
  "decision": "split_new",
  "target_incident_id": null
}
```
- **Side Effects:** Recalculates `report_count`, `estimated_affected_users`, and `centroid_embedding` on affected incident(s), and writes an `audit_logs` entry.

---

## 6. Module: `payments` (`/api/v1/payments`)

### `GET /api/v1/payments/plans`
List Free and Pro workspace tiers priced in Pi.
- **Auth:** Public

### `POST /api/v1/payments/approve`
Server-side approval step called when Pi SDK invokes `onReadyForServerApproval`.
- **Auth:** Authenticated (`owner | admin | developer` for `org_pro_upgrade`; existing app for `priority_bug_boost`)
- **Request:** `{ "payment_id": "...", "payment_type": "org_pro_upgrade", "organization_id": "...", "amount_pi": 5.0, "memo": "..." }`

### `POST /api/v1/payments/complete`
Server-side completion step verifying blockchain `txid` via Pi `/v2/payments/{id}/complete` and activating `plan = 'pro'` (`30` days).
- **Auth:** Authenticated (`payer_user_id == current_user.id`)
- **Request:** `{ "payment_id": "...", "txid": "..." }`

### `GET /api/v1/payments/history`
List the authenticated Pioneer's verified Pi payment receipts.
- **Auth:** Authenticated

---

## 7. System Health (`/api/v1/health`)

### `GET /api/v1/health`
- **Auth:** Public
- **Response `200 OK`:**
```json
{
  "status": "ok",
  "database": "connected",
  "pgvector": "enabled"
}
```
