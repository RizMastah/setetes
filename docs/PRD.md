# PRD: Setetes — Community Blood Donor Network (Django)

**Version:** 1.0 (28 November 2026)
**Owner:** Raihan Aditito Bagastama (GitHub: RizMastah)
**Built with:** Claude Code
**Type:** Portfolio project. Not a medical device and not affiliated with PMI or any blood bank.
**Working name:** "Setetes" (rename freely)

---

## 1. Problem

Blood supply at Indonesian blood donation units (UDD) depends on voluntary donors and drops sharply during long holidays and Ramadan. Some regencies report monthly shortfalls of hundreds of bags, forcing patients' families to search in neighboring cities. Units also lack a ready, mapped base of regular donors they can activate quickly; PMI Kota Tangerang Selatan launched a kelurahan-level donor bank (RT/RW-based) for exactly this reason.

Common pain points this project addresses:
- Donors don't know when they are eligible to donate again, or where the next donation event is.
- The public can't easily see which blood types are running low.
- When a specific blood type is urgently needed, staff contact donors one by one by phone or group chat.
- Event registration and attendance are tracked manually.

## 2. Product summary

A web platform with three audiences:
1. **Donors** register, keep a donation history, see when they are eligible again, and book a slot at a donation event.
2. **Blood unit staff** (via Django Admin and a staff API) manage events, record donations, update stock, and broadcast urgent requests to eligible donors nearby.
3. **The public** sees a live stock board per blood type and a list of upcoming donation events.

## 3. Goals and success metrics

| Goal | Metric |
|---|---|
| Show production-grade Django skills | DRF API with JWT, role-based permissions, OpenAPI docs, custom admin, Celery tasks, ≥ 80% test coverage on domain logic |
| Correct domain logic | Eligibility, slot capacity, and urgent-request matching all covered by tests, including edge cases |
| Deployable demo | Public URL for API + frontend, seeded with realistic dummy data |
| Finishable in a few days | MVP scope in section 10 completed in ≤ 5 working days |

## 4. Users and roles

| Role | Can do |
|---|---|
| Public (anonymous) | View stock board, upcoming events, event details |
| Donor | Register/login, manage profile, view eligibility and history, book/cancel slots, respond to urgent requests |
| Staff (per blood unit) | Manage own unit's events, slots, check-in, record donations, update stock, create urgent requests |
| Admin (superuser) | Everything, including managing blood units and staff accounts |

Permissions are enforced at the API level (DRF permission classes) and in Django Admin (per-unit queryset filtering for staff).

## 5. Domain rules

All thresholds live in a `DonationPolicy` settings object (or admin-editable model) so they can be changed without code edits.

**Default values below must be verified against current Indonesian regulation (Permenkes on blood services) before the demo; label them in the UI as configurable.**

- **Age:** 17–60 years.
- **Minimum weight:** 45 kg (configurable per component).
- **Interval between whole-blood donations:** 60 days (configurable).
- **Maximum whole-blood donations per 12 months:** 5 (configurable).
- **Temporary deferral:** staff can set a deferral end date with a reason category (no free-text medical detail stored).

**Eligibility engine** (`donors/eligibility.py`, pure function, fully unit-tested):
- Input: donor profile, donation history, policy, target date.
- Output: `eligible: bool`, `next_eligible_date`, list of `reasons` (e.g. `interval_not_met`, `annual_limit_reached`, `deferred`, `age_out_of_range`).

**Blood types:** ABO (A, B, AB, O) × Rh (+, −). Components: Whole Blood (WB), Packed Red Cells (PRC), Thrombocyte Concentrate (TC), Fresh Frozen Plasma (FFP).

**Compatibility for urgent-request matching (red cells):**
- O− → all; O+ → O+, A+, B+, AB+; A− → A±, AB±; A+ → A+, AB+; B− → B±, AB±; B+ → B+, AB+; AB− → AB±; AB+ → AB+.
- Implement as a lookup table with tests. Matching for an urgent request uses donors whose type can **give to** the requested type.

## 6. Features

### 6.1 MVP (must have)

**Accounts**
- Email + password registration, JWT login (SimpleJWT), refresh, logout.
- Donor profile: name, birth date, sex, blood type (or "unknown"), weight, kelurahan/kecamatan/city, phone (optional, masked in API responses except for staff of a unit the donor booked with), notification consent flag.

**Regions**
- Region hierarchy: City → Kecamatan → Kelurahan. Seed with a small dummy set (e.g. Tangerang Selatan).

**Blood units**
- `BloodUnit`: name (fictional, e.g. "UDD Demo Tangerang Selatan"), address, region, contact, opening hours.

**Donation events and slots**
- `DonationEvent`: unit, title, location, region, date, start/end time, status (`draft` → `published` → `completed` / `cancelled`).
- `EventSlot`: event, start time, capacity.
- `Booking`: donor, slot, status (`booked` → `checked_in` → `donated` / `no_show` / `cancelled`).
- Rules:
  - Only eligible donors (on the event date) can book.
  - A donor can hold only one active booking per event.
  - **No overbooking:** enforce with a transaction + `select_for_update` on the slot, and a database check that booked count ≤ capacity. Write a concurrency test.
  - Cancellation allowed until N hours before the slot (configurable).

**Donation records**
- `Donation`: donor, unit, event (optional), date, component, volume (ml), staff who recorded it, outcome (`completed` / `deferred`).
- Recording a completed donation updates the donor's eligibility automatically.
- Deferral stores only `deferral_until` and a reason **category** (e.g. `low_hb`, `blood_pressure`, `recent_illness`, `other`).

**Stock board**
- `StockLevel`: unit, blood type, component, quantity (bags), updated_at, updated_by.
- Status computed from thresholds: `critical` / `low` / `safe` (thresholds per unit, configurable).
- Public endpoint returns latest stock per unit and type. History kept for charts.

**Urgent requests**
- `UrgentRequest`: unit, needed blood type, component, bags needed, deadline, status (`open` → `fulfilled` / `expired` / `cancelled`).
- On creation, a Celery task finds **eligible, consenting donors** with a compatible blood type in the same city (then widen to neighboring regions if fewer than N matches) and creates `Notification` records + sends email.
- Donors can respond "I can come" → creates a `RequestResponse`; staff see the list of responders.
- Rate limit: a donor gets at most one urgent notification per X days (configurable).

**Notifications (Celery + Redis)**
- Booking confirmation email.
- Reminder email 24 hours before a booked slot.
- "You're eligible again" email on the donor's next eligible date (daily scheduled task with Celery Beat).
- Urgent request email.
- All emails go to the console backend in development and a free SMTP/Mailtrap-like service in the demo.

**Django Admin (customized)**
- Staff see only their unit's events, bookings, donations, stock, and requests.
- Bulk actions: check-in bookings, mark no-show, publish/cancel events.
- Inline slots on event pages; inline stock levels on unit pages.
- Filters by date, status, blood type; search by donor name.
- Stock change history visible on the unit page.

**API**
- Django REST Framework, versioned under `/api/v1/`.
- Pagination, filtering (`django-filter`), ordering.
- OpenAPI schema and Swagger UI with `drf-spectacular` at `/api/docs/`.
- Consistent error format.

**Frontend (thin Next.js app, separate folder `web/`)**
- Public: stock board, event list, event detail.
- Donor: register/login, dashboard (eligibility countdown, history, bookings), book a slot, respond to urgent requests.
- No staff UI in the frontend; staff use Django Admin.

### 6.2 Nice to have (only if time remains)

- Stock trend chart per blood type (last 30 days).
- Simple "days of supply" estimate per type from recent usage.
- Export reports (donations per month, no-show rate) to CSV/Excel from admin.
- QR code on a booking for check-in.
- File upload: event poster image to S3-compatible storage via `django-storages` (Cloudflare R2 or MinIO in Docker).
- Indonesian/English UI toggle.

### 6.3 Out of scope

- Real integration with PMI or any official system.
- Storing medical test results, diseases, or any detailed health information.
- Payments, SMS/WhatsApp gateways (email only in v1).
- Native mobile apps.

## 7. Data model (summary)

```
User (Django auth, email login)
 ├─ DonorProfile (1:1)  blood_type, birth_date, sex, weight_kg, region, phone, consent_notifications
 └─ StaffProfile (1:1)  unit

Region (self-FK parent, level: city|kecamatan|kelurahan)
BloodUnit       region
DonationPolicy  singleton or per-unit thresholds
DonationEvent   unit, region, date, status
EventSlot       event, start_time, capacity
Booking         donor, slot, status        UNIQUE(donor, event) where status active
Donation        donor, unit, event?, date, component, volume_ml, outcome, deferral_until?, deferral_reason?
StockLevel      unit, blood_type, component, quantity   (history via StockLevelHistory)
UrgentRequest   unit, blood_type, component, bags_needed, deadline, status
RequestResponse request, donor, status
Notification    user, type, payload, sent_at, read_at
```

Use database constraints (`CheckConstraint`, `UniqueConstraint` with conditions) wherever a rule can be expressed in the database, not only in Python.

## 8. Non-functional requirements

- **Stack:** Python 3.12+, Django 5.x, Django REST Framework, SimpleJWT, drf-spectacular, django-filter, Celery + Redis, PostgreSQL 16. Frontend: Next.js + TypeScript + Tailwind.
- **Privacy:** dummy data only (generated with Faker, Indonesian locale). Phone numbers masked in API output. No free-text medical notes. Donor can delete their account (cascades personal data, keeps anonymized donation counts).
- **Security:** environment variables via `django-environ`, no secrets in the repo, `.env.example` provided, DEBUG off in production, CORS restricted to the frontend origin, rate limiting on auth endpoints.
- **Quality:**
  - `pytest-django` + `factory_boy`; tests for eligibility, compatibility, booking capacity (including a concurrency test), urgent-request matching, and permissions.
  - Ruff (lint + format), mypy optional.
  - GitHub Actions: run lint and tests on every push.
- **Dev experience:** `docker compose up` starts Postgres, Redis, Django, Celery worker, Celery Beat. `make seed` (or a management command `seed_demo`) creates units, regions, ~200 donors, events, stock, and history.
- **Docs:** README with problem statement, architecture diagram (Mermaid), ERD, how to run, demo accounts (donor + staff), API docs link, screenshots, and a clear "portfolio project, not a medical device" note.

## 9. Repository structure

```
setetes/
  backend/
    config/            settings (base/dev/prod), urls, celery.py
    accounts/          user, donor/staff profiles, auth
    regions/
    units/             BloodUnit, DonationPolicy
    events/            DonationEvent, EventSlot, Booking
    donations/         Donation, eligibility.py
    stock/             StockLevel, history, thresholds
    requests_app/      UrgentRequest, RequestResponse, matching.py
    notifications/     Notification, tasks.py, email templates
    core/              permissions, pagination, error handling
    tests/
    manage.py
  web/                 Next.js frontend
  docker-compose.yml
  .github/workflows/ci.yml
  README.md
  docs/
    architecture.md
    erd.png or erd.mmd
```

## 10. Build plan (about 5 days with Claude Code)

| Day | Work |
|---|---|
| 1 | Project setup, Docker Compose, settings, accounts + JWT, regions, units, policy, eligibility engine + tests |
| 2 | Events, slots, bookings with capacity constraint + concurrency test, donations, admin customization |
| 3 | Stock + thresholds + public board API, urgent requests + matching + tests, Celery tasks + Beat schedule |
| 4 | OpenAPI docs, seed command, Next.js frontend (public pages + donor dashboard + booking) |
| 5 | CI, deployment, README with diagrams and screenshots, final QA |

## 11. Deployment

- **Backend:** Render or Railway (web service + worker + beat), managed PostgreSQL (Neon or the platform's own), managed Redis (Upstash or the platform's own).
- **Frontend:** Vercel, with `NEXT_PUBLIC_API_URL` pointing to the backend.
- Seed the demo database with `seed_demo`. Publish demo credentials for one donor and one staff account in the README.

## 12. Definition of Done

- [x] All MVP features in 6.1 work end to end on the deployed demo.
- [x] Booking can never exceed slot capacity, proven by a test.
- [x] Eligibility, compatibility, and matching logic covered by unit tests; CI is green.
- [x] Staff in Django Admin only see their own unit's data.
- [x] `/api/docs/` shows complete, accurate OpenAPI documentation.
- [x] Only dummy data is used; no real personal or health data anywhere.
- [x] README explains the problem, architecture, ERD, setup, demo accounts, and the "not a medical device / not affiliated with PMI" note.
- [x] All commits authored as `RizMastah <raihanaditito@gmail.com>`, with no Claude co-author trailer.

## 13. Interview talking points (for the owner)

- Why `select_for_update` + a database constraint for slot capacity, instead of only checking in Python.
- How the eligibility engine is a pure, tested function separated from Django models.
- How urgent-request matching widens the search area and rate-limits notifications to avoid spamming donors.
- Privacy decisions: no free-text medical data, masked phone numbers, account deletion with anonymized statistics.
