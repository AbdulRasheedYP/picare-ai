# 04 – Security, Privacy & Pi Network Compliance

**Scope:** Authentication, RBAC, Multi-Tenant Isolation, Attachment Hardening, Privacy & Pi Mainnet Guidelines

---

## 1. Pi Authentication & Session Security

1. **Server-Side Token Verification (`identity` module):**
   - Never trust `pi_uid` or `pi_username` sent directly from the browser.
   - Always verify the Pi SDK `accessToken` by calling `GET https://api.minepi.com/v2/me` with `Authorization: Bearer <accessToken>` over HTTPS with a strict timeout (e.g., 5s).
2. **Session Management:**
   - Issue a signed session cookie (`HttpOnly`, `Secure` in prod, `SameSite=Lax`) or short-lived JWT signed with `HS256` using a rotating server secret (`SESSION_SECRET_KEY`).
3. **Dev/Sandbox Mock Guardrail:**
   - Any mock Pi auth helper for local non-Pi-Browser testing **must** be gated by `ENV == "development"` AND `ENABLE_DEV_MOCK_AUTH == true`. Startup fails if `ENABLE_DEV_MOCK_AUTH` is enabled in `staging` or `production`.
4. **Mainnet Listing Rule:**
   - No email/password or third-party OAuth providers are present in the Mainnet build.

---

## 2. RBAC Permission Matrix

| Action / Resource | Pioneer (Reporter) | Viewer | Developer | Admin | Owner |
|---|---|---|---|---|---|
| Submit report via `/report/:slug` | Yes | Yes | Yes | Yes | Yes |
| View/track own submitted reports | Yes (own only) | Yes (own) | Yes (own) | Yes (own) | Yes (own) |
| View app dashboard & incidents | No | Yes | Yes | Yes | Yes |
| Review/confirm/split duplicates | No | No | Yes | Yes | Yes |
| Update incident status, cause, notes | No | No | Yes | Yes | Yes |
| Register/configure applications | No | No | No | Yes | Yes |
| Invite/manage `developer`/`viewer` | No | No | No | Yes | Yes |
| Invite/remove `admin`, delete org | No | No | No | No | Yes |

---

## 3. Application-Level Data Isolation

- **Zero Cross-Tenant Queries:** Every `incidents`, `reporting`, and `intelligence` service method accepts `application_id` as an explicit required parameter.
- **Attachment Access Control:** Screenshots are never served from a public static directory. They are streamed through authorized endpoints (`/api/v1/reports/track/{tracking_ref}/attachments/{id}` for the reporter, or `/api/v1/apps/{app_id}/attachments/{id}` for authorized app team members).
- **Automated Isolation Tests:** Sprint 1 & Sprint 4 include negative integration tests proving User A (Owner of Org 1 / App 1) receives `403 FORBIDDEN` when requesting App 2's dashboard, incidents, or attachments.

---

## 4. Attachment & Input Security

1. **Screenshot Validation:**
   - Allowed MIME types: `image/png`, `image/jpeg`, `image/webp`.
   - Validate **file magic bytes** (not just file extension or `Content-Type` header).
   - Maximum size: **5 MB per image**, maximum **3 images per report**.
2. **EXIF Metadata Stripping:**
   - Re-encode or strip EXIF/GPS metadata using `Pillow` before persisting to `StorageService` (`exif_stripped = true`).
3. **Filename Neutralization:**
   - Store objects using randomized UUID keys (`apps/{app_id}/reports/{report_id}/{uuid}.{ext}`); never use user-supplied filenames on disk or in URLs.
4. **XSS & Injection Prevention:**
   - React auto-escapes rendered text; never render user-supplied descriptions or AI outputs via `dangerouslySetInnerHTML`.
   - SQLAlchemy parameterized queries prevent SQL injection.

---

## 5. Rate Limiting & Abuse Prevention

| Endpoint | Limit (MVP Default) | Key |
|---|---|---|
| `POST /api/v1/auth/pi` | 20 req / minute | Client IP |
| `POST /api/v1/portal/{slug}/reports` | 10 req / 15 minutes | `pi_uid` + Client IP |
| `POST /api/v1/reports/track/{ref}/followups` | 20 req / 15 minutes | `pi_uid` |
| General API reads | 120 req / minute | `pi_uid` / Client IP |

---

## 6. Audit Logging (`audit` module)

All sensitive/state-changing events write an immutable row to `audit_logs`:
- `org.created`, `member.invited`, `member.role_updated`
- `app.created`, `app.settings_updated`
- `incident.status_updated`, `incident.severity_overridden`, `incident.resolved`
- `duplicate.confirmed`, `duplicate.merged`, `duplicate.split`

---

## 7. Pi Mainnet & PiNet Compliance Checklist

- [ ] **Official Pi Authentication** only (no alternate login methods in Mainnet).
- [ ] **PiNet Integration** configured via Pi Developer Web Console.
- [ ] **Pi Browser Compatibility** verified across mobile viewport sizes.
- [ ] **No External Redirects** breaking the Pi Browser session flow.
- [ ] **Data Minimization & Consent:** Device/browser metadata collected only with explicit opt-in checkbox.
- [ ] **Privacy Policy** accessible at `/privacy` explaining data collection, AI processing, screenshot storage, and deletion rights.
- [ ] **Branding Compliance:** Original PiCare AI logo and English name/description without misusing Pi Network trademarks.
