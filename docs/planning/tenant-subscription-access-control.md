# Tenant Subscription Access Control — Draft for Validation

**Status:** Implemented; integration and browser verification passed
**Last updated:** 2026-11-18
**Alembic head:** `e3f4a5b6c7d8`
**Scope:** Platform configuration, tenant subscription lifecycle, login access, download restrictions, payment, receipts, expiry reminders

Implementation is live in the current workspace. Access state is derived from `tenant_subscriptions` plus environment policy, `/auth/authorization` exposes `subscription`, exports are guarded by `require_downloads_allowed`, the tenant UI is at `/subscription`, and platform administration is at `/platform/subscriptions`.

Locked decisions: soft block allows reads and writes but blocks downloads/exports; grace is `SUBSCRIPTION_GRACE_DAYS=7`; reminder offsets come from `SUBSCRIPTION_REMINDER_LEAD_DAYS` (default `7`, comma-separated offsets supported); reminders use configured notification channels; self-service methods are MoMo/Orange while cash/bank are platform-confirmed; upgrade starts a fresh full period with no proration; route is `/subscription`; hard blocks apply on the next API call without forced socket disconnect; support phone is platform setting `support_phone`; support email is `PLATFORM_SUPPORT_EMAIL`.

## 1. Purpose

Define how subscription expiry controls tenant access to the platform.

The requested behaviour has two distinct blocked states:

- **Hard block:** tenant access to the platform is completely denied. The login page shows a clear reason plus a support phone number and email.
- **Soft block:** tenant access remains available for normal work, but download/export operations are prevented. Tenants see a persistent banner saying the account has expired and must resubscribe or upgrade, with a link to a subscription page where the package can be changed.

Subscription expiry reminders must be configurable by **platform administrators only**. Example: if a subscription expires on 17 December and reminders are configured for 7 days before expiry, the reminder must be sent on 10 December.

Resubscription, renewal and upgrade must all use the existing payment module. Successful or failed payment must trigger an email; successful payment must include the invoice/receipt PDF.

## 2. Current State and Gaps

The items below are the pre-implementation assessment, retained for traceability. Current module boundaries and implemented endpoints are described in the sections that follow.

Relevant existing code:

- `backend/app/db/models/identity.py:27-54` — `School` has `status` (`ACTIVE`, `INACTIVE`, `SUSPENDED`, `CLOSED`) but no plan, expiry or grace fields.
- `backend/app/modules/auth/router.py:100-155` — `_ensure_institution_active()` blocks tenant login, refresh and `/me` when `school.status != "ACTIVE"`. It returns `INSTITUTION_INACTIVE` with support details.
- `backend/app/core/tenant.py:79-86` and `backend/app/modules/access/service.py:498-505` — also block inactive schools during tenant-scoped requests and authorization resolution.
- `backend/app/core/exceptions.py:10-34` — structured error envelope supports `error.code`, `error.message` and `error.details`.
- `backend/app/modules/platform_settings/router.py:23-279` — platform-only settings catalogue; `_forbid_non_platform()` at `:282-287` enforces platform SUPER_ADMIN.
- `frontend/app/(auth)/login/page.tsx:17-26,54-113` — already renders support phone/email for `INSTITUTION_INACTIVE`.
- `backend/app/modules/fees/router.py:213-675` — invoice, payment and receipt endpoints.
- `backend/app/modules/notifications/dispatch.py:36-64,145-237,240-306` — notification templates, channel dispatch and receipt-PDF email attachment path.
- `frontend/app/(app)/layout.tsx:16-70` — global app shell; best place for the persistent expiry banner.
- `frontend/lib/store/auth.ts:43-53` — authorization payload has no subscription state today.

Confirmed gaps:

1. There is no subscription/plan/entitlement model anywhere in backend or frontend.
2. There is no scheduler or Celery Beat service. Celery is listed in `backend/requirements.txt:14`, but `app/core/celery_app.py` does not exist.
3. The payment tables cannot yet represent tenant subscription payments cleanly:
   - `backend/app/db/models/fees.py:58-91` — `payments.invoice_id` and `student_id` are required.
   - `backend/app/db/models/fees.py:23` — payment purposes are student-fee purposes only.
4. Receipt generation is incomplete:
   - No `Receipt` rows are created after cash or MoMo payment (`backend/app/modules/fees/router.py:332-373,485-520`).
   - `backend/app/modules/fees/router.py:648-660` reads `confirmed_at`, `student_id`, `amount`, `method` and `status` from `Receipt`, but those fields do not exist in `backend/app/db/models/fees.py:94-113`.
5. Payment notifications omit recipient `email`, `invoice_id`, `receipt_id` and `receipt_number`, so the email-PDF attachment branch in dispatch cannot trigger (`backend/app/modules/fees/router.py:358-371,504-517`).
6. No `payment_failed`, `subscription_expiring`, `subscription_payment_succeeded` or `subscription_payment_failed` templates exist.
7. Download endpoints are not centrally guarded. The known export/file-serving endpoints are:
   - `backend/app/modules/transcripts/router.py:73-88` — transcript PDF.
   - `backend/app/modules/transcripts/router.py:105-122` — result-slip PDF.
   - `backend/app/modules/fees/router.py:617-675` — receipt PDF.
   - `backend/app/modules/parent_portal/router.py:235-268` — parent receipt download URL.
   - `backend/app/modules/reports/router.py:155-259` — fee/attendance/grades/promotion report download URLs.
   - `backend/app/modules/university/router.py:333-422` — personal timetable PDF.
   - `frontend/app/(app)/teacher/marks/page.tsx:300-309` — client-only CSV export; backend cannot block this.
8. `frontend/app/(app)/transcripts/page.tsx:67-86` downloads via direct `fetch`, bypassing the shared API client.
9. The current Alembic head is `d2e3f4a5b6c7`; the initial migration at `backend/alembic/versions/387652a91a5e_initial_schema_with_all_tables.py:20-29` is empty, so schema drift must be checked before relying on migrations alone.

## 3. Proposed Subscription States

Access state is derived from the tenant's current subscription, the current time and platform settings.

| State | Condition | Login | App access | Downloads | Banner / notice |
|---|---|---|---|---|---|
| `ACTIVE` | `now < expires_at` | Allowed | Full | Allowed | None |
| `EXPIRING_SOON` | `expires_at - reminder_lead_days <= now < expires_at` | Allowed | Full | Allowed | Optional "expires soon" reminder |
| `EXPIRED_SOFT` | `expires_at <= now < hard_block_at` | Allowed | Full | Blocked | Persistent expired/upgrade banner |
| `EXPIRED_HARD` | `now >= hard_block_at` | Denied | Denied | Blocked | Login error with support contacts |
| `CANCELLED` | Platform-set cancellation | Denied | Denied | Blocked | Login error with support contacts |

Where:

`hard_block_at = expires_at + subscription_grace_days`

If `subscription_grace_days = 0`, hard block starts immediately at expiry and the soft-block window does not exist.

**Interpretation to validate:** the request says "soft block ... only write operations are permitted". This design assumes normal reads and writes remain available and only downloads/exports are blocked. If literally only writes are allowed and reads are blocked, the state model and UI will need a different rule.

## 4. Proposed Data Model

New tables:

### `subscription_plans` (platform-managed catalog)

- `id`
- `code` unique, e.g. `BASIC_MONTHLY`, `PRO_ANNUAL`
- `name`, `description`
- `price_xaf`
- `billing_period`: `MONTHLY | QUARTERLY | ANNUAL`
- `duration_days`
- `is_active`
- `max_students`, `max_users` nullable
- `sort_order`
- `created_by`, `updated_by`, timestamps

### `tenant_subscriptions`

- `id`
- `school_id` unique
- `plan_id`
- `status`: `ACTIVE | CANCELLED`
- `starts_at`
- `expires_at`
- `cancelled_at` nullable
- `last_payment_id` nullable
- timestamps

The runtime access state is calculated, not stored, so platform configuration changes apply consistently.

### `subscription_reminder_logs`

- `id`
- `school_id`
- `subscription_id`
- `expires_at`
- `lead_days`
- `channel`
- `status`
- `sent_at`
- unique on `(subscription_id, expires_at, lead_days, channel)`

This prevents duplicate reminders.

Additive changes to existing payment tables:

- `invoices`: add `owner_type` (`STUDENT | TENANT_SUBSCRIPTION`), `student_id` becomes nullable, add `subscription_id`, `plan_id`, `period_start`, `period_end`.
- `payments`: add `subscription_id`, `plan_id`, `provider_reference`, `failure_reason`; add purposes `SUBSCRIPTION_NEW`, `SUBSCRIPTION_RENEWAL`, `SUBSCRIPTION_UPGRADE`.
- `Receipt`: add snapshot fields actually used by the PDF code (`student_id` nullable, `amount`, `method`, `status`, `confirmed_at`, `receipt_number`, `pdf_url`).

No existing student-fee endpoint behaviour should change except the additive columns.

## 5. Platform-Only Configuration

Add a new **Subscriptions** section to `frontend/app/(app)/platform/configuration/page.tsx` backed by `backend/app/modules/platform_settings/router.py:23-279`.

Proposed settings:

| Key | Type | Default | Meaning |
|---|---|---|---|
| `SUBSCRIPTION_REMINDERS_ENABLED` | env bool | `true` | Master switch for expiry reminders |
| `SUBSCRIPTION_REMINDER_LEAD_DAYS` | env text | `7` | Comma-separated days before expiry, e.g. `30,14,7,1` |
| `SUBSCRIPTION_GRACE_DAYS` | env int | `7` | Days after expiry before hard block |
| `SUBSCRIPTION_REMINDER_CHECK_HOURS` | env int | `1` | Reminder sweep interval |
| renewal URL | app route | `/subscription` | Link used in banners and reminders |

These runtime policy values are environment variables read by `backend/app/core/config.py`; `GET /api/v1/platform/subscription-policy` exposes them read-only to platform SUPER_ADMIN. Support phone remains the existing platform setting `support_phone`.

Plan catalog CRUD will also be platform-only:

- `GET/POST /api/v1/platform/subscription-plans`
- `GET/PATCH/DELETE /api/v1/platform/subscription-plans/{id}`
- `GET /api/v1/platform/subscriptions`
- `PATCH /api/v1/platform/subscriptions/{id}` for manual support adjustments

Tenant admins must not be able to create, edit, price, activate or deactivate plans, reminder settings, or grace settings.

Support contacts:

- Phone: existing platform setting `support_phone` (added in the current workspace).
- Email: environment variable `PLATFORM_SUPPORT_EMAIL` in `backend/app/core/config.py`.

## 6. Enforcement Design

### 6.1 Shared access-state service

Add `backend/app/modules/subscriptions/access.py` with a function such as:

`get_subscription_access(db, school_id, now) -> SubscriptionAccess`

It returns:

- `state`
- `expires_at`
- `hard_block_at`
- `allow_login`
- `allow_downloads`
- `plan`
- `renewal_url`
- `message` / `details`

This service is used by login, authorization, tenant context and the download guard.

### 6.2 Hard block

Extend the existing login block:

- Keep `INSTITUTION_INACTIVE` for `school.status != ACTIVE`.
- Add `TENANT_SUBSCRIPTION_HARD_BLOCKED` for subscription hard block.
- HTTP status: `403`.
- Error details include `institution_name`, `subscription_state`, `expires_at`, `hard_block_at`, `support_phone`, `support_email`, `renewal_url`.

Enforce beyond login:

- `/api/v1/auth/refresh` and `/api/v1/auth/me` must reject hard-blocked tenants.
- `/api/v1/auth/authorization` must reject hard-blocked tenants.
- Tenant-scoped API requests must be blocked centrally through `backend/app/core/tenant.py:79-86` or a new global tenant-state dependency.
- Existing bearer tokens stop working on the next API call; no forced WebSocket disconnect is proposed for v1.

Frontend:

- `frontend/app/(auth)/login/page.tsx` renders the reason and support contacts for the new code, reusing the existing support block.
- If an API call returns `TENANT_SUBSCRIPTION_HARD_BLOCKED`, clear the session and redirect to login with the reason preserved.

### 6.3 Soft block

Do **not** change `School.status` for expiry; otherwise existing status checks would hard-block the tenant.

Instead:

- Include `subscription` state in `/auth/authorization` and `AuthorizationPayload` (`frontend/lib/store/auth.ts:43-53`).
- Add a backend dependency `require_downloads_allowed` returning `TENANT_DOWNLOADS_DISABLED` with HTTP `403` and details containing expiry date and renewal URL.
- Apply it to the download/export endpoints listed in section 2.
- Also implement a frontend guard for `frontend/app/(app)/teacher/marks/page.tsx:300-309` because that CSV is generated entirely in the browser.
- Update `frontend/app/(app)/transcripts/page.tsx:67-86` to handle `TENANT_DOWNLOADS_DISABLED` from direct blob fetches.

Soft block allows normal page navigation, forms, grade entry, payments and writes. Only file generation/download/export is blocked.

### 6.4 Banner

Add a persistent banner to `frontend/app/(app)/layout.tsx`:

- Shown for `EXPIRED_SOFT` and optionally `EXPIRING_SOON`.
- Text: "Your account has expired. Resubscribe or upgrade to restore downloads."
- Link to `/subscription` (or the configured `subscription_renewal_url`).
- Refresh with `use-authorization.ts` every 5 minutes and on `authorization_changed` socket events.

## 7. Subscription Page and Payment Flow

New tenant page: `/subscription`.

It shows:

- Current plan, expiry date, access state.
- Available platform plans with price and duration.
- Actions: `RESUBSCRIBE`, `RENEW` and `CHANGE PACKAGE / UPGRADE`.
- Payment method selection using the existing payment module methods.
- Payment status polling and receipt links.

Proposed tenant APIs:

- `GET /api/v1/subscriptions/current`
- `GET /api/v1/subscriptions/plans`
- `POST /api/v1/subscriptions/checkout`
- `GET /api/v1/subscriptions/payments/{payment_id}`

Checkout flow:

1. Tenant admin selects plan and action.
2. Backend validates the school/plan and creates a tenant `Invoice` plus a `Payment` with the appropriate subscription purpose.
3. For `MOMO`/`ORANGE`, reuse the existing initiate/callback flow.
4. For `CASH`/`BANK`, platform finance records/confirms payment using the existing cash-payment path; tenant admins should not be able to self-confirm cash.
5. Callback/confirmation is idempotent using `provider_reference`.

On success:

- Mark payment `CONFIRMED`.
- Create a `Receipt` and store/generate the invoice/receipt PDF.
- Extend the subscription:
  - New/renewal: `expires_at = max(expires_at, now) + plan.duration_days`.
  - Upgrade: proration rule must be confirmed (see validation questions).
- Clear soft/hard block automatically through the derived state service.
- Send `subscription_payment_succeeded` and `payment_confirmed` with recipient email and PDF attachment.

On failure:

- Mark payment `FAILED` with `failure_reason`.
- Send `subscription_payment_failed` / `payment_failed` with retry and support details, without an invoice PDF.
- Leave the existing subscription expiry unchanged.

Prerequisites in the payment module:

- Fix `expires_at` vs `expiresAt` mismatch at `backend/app/modules/fees/router.py:437-445`.
- Create `Receipt` rows after confirmation.
- Populate notification recipients with `email`, `invoice_id`, `receipt_id`, `receipt_number`.
- Fix receipt PDF fields in `backend/app/modules/fees/router.py:648-660`.
- Add callback signature/provider verification before production use.

## 8. Expiry Reminder Mechanism

No scheduler exists today. For v1, add a lightweight FastAPI lifespan task in `backend/app/main.py` or a dedicated `backend/app/modules/subscriptions/scheduler.py` using `asyncio`:

- Runs hourly.
- Reads enabled reminder lead days from platform settings.
- For each active subscription, computes `expires_at - lead_days`.
- Sends a reminder when the due date is reached, including a catch-up window for downtime.
- Writes `subscription_reminder_logs` before dispatch to prevent duplicates.
- Uses existing `notify_payload()` so email/SMS/WhatsApp/in-app channels respect tenant notification settings.

New templates:

- `subscription_expiring`
- `subscription_expired_soft`
- `subscription_payment_succeeded`
- `subscription_payment_failed`

Example: expiry `17 December`, `subscription_reminder_lead_days = 7` → reminder due `10 December`.

If multiple lead days are configured, e.g. `30,14,7,1`, each gets its own reminder log row and message.

## 9. Rollout Phases

All phases are implemented in the current workspace:

1. **Schema and models:** plans, subscriptions, reminder logs, additive invoice/payment/receipt fields; migration `e3f4a5b6c7d8`.
2. **Access engine:** state calculator, auth/login/refresh/me/authorization/tenant enforcement, structured error codes.
3. **Soft-block UX:** authorization payload, download guard on all export endpoints, banner, frontend guard for client CSV.
4. **Subscription page and payment:** plan listing, checkout, payment callbacks, receipt creation, subscription extension.
5. **Emails:** templates and PDF attachment wiring for success/failure/reminders.
6. **Scheduler:** reminder loop, dedupe log, catch-up behaviour.
7. **Verification:** unit/integration tests, alert browser test, tenant/platform browser checks, docs update. No real external SMS/WhatsApp/SMTP delivery has been configured.

## 10. Test Plan

- Unit tests for all state boundaries: before reminder, at reminder, at expiry, inside grace, at hard block, cancelled.
- Integration tests:
  - Hard-blocked tenant cannot log in, refresh, call `/me`, `/authorization` or tenant endpoints.
  - Hard-block error includes support phone/email.
  - Soft-blocked tenant can log in and write data but every download endpoint returns `TENANT_DOWNLOADS_DISABLED`.
  - Authorization payload exposes subscription state for the banner.
  - Tenant admin cannot access platform plan CRUD or platform settings.
  - Checkout creates invoice/payment; success extends expiry exactly once; duplicate callback does not extend twice.
  - Failure does not extend expiry and sends failure email.
  - Successful payment email includes invoice/receipt PDF.
  - Reminder sends once per lead day and not twice after restart.
- Browser tests:
  - Hard-block login message with contacts.
  - Soft-block banner and subscribe link.
  - Download buttons blocked/toast shown.
  - Subscribe → pay (fake/mocked provider) → banner disappears.

## 11. Risks and Decisions

1. **Soft-block meaning:** locked as reads and writes allowed; only downloads/exports are blocked.
2. **Grace period:** locked at `7` days via `SUBSCRIPTION_GRACE_DAYS`.
3. **Reminder offsets:** locked as comma-separated offsets via `SUBSCRIPTION_REMINDER_LEAD_DAYS`; default `7`.
4. **Reminder channels:** all channels configured in tenant notification settings.
5. **Payment methods for self-service:** MoMo/Orange self-service; cash/bank confirmed by platform finance.
6. **Upgrade proration:** no proration; payment starts a fresh full period.
7. **Subscribe route:** `/subscription`.
8. **Existing-session behaviour:** hard block applies on the next API call; no forced socket disconnect in v1.
9. **Support contacts:** phone from platform setting `support_phone`; email from `PLATFORM_SUPPORT_EMAIL`.
10. **Plan catalog:** platform admins manage package names, prices and durations at `/platform/subscriptions`.
11. **External delivery:** real SMS/WhatsApp/SMTP credentials are not configured in this workspace; notification tests use local webhooks/fake SMTP.
