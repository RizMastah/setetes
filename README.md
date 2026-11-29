# Setetes — community blood donor network

> **Portfolio project.** Setetes is not a medical device and is not affiliated with PMI or any blood bank.
> All data is generated dummy data. Eligibility thresholds are configurable demo values and must be
> checked against current Indonesian regulation (Permenkes on blood services) before any real use.

**Live demo:** [setetes.vercel.app](https://setetes.vercel.app) · API docs: [setetes-api.onrender.com/api/docs/](https://setetes-api.onrender.com/api/docs/)
(the free API instance sleeps when idle, so the first request can take up to a minute).

Blood stock at Indonesian donation units (UDD) drops sharply during long holidays and Ramadan. Donors
often don't know when they can donate again or where the next event is. The public can't see which
blood types are running low. When a type is urgently needed, staff call donors one by one.

Setetes covers three groups:

- **The public** sees a live stock board per blood type and upcoming donation events.
- **Donors** register, see when they are eligible again, book a slot at an event, and answer urgent requests.
- **Blood unit staff** use Django Admin (and a staff API) to run events, check donors in, record
  donations, update stock, and broadcast urgent requests to eligible, compatible donors nearby.

## Screenshots

| Home on a phone | Events on a phone | Donor dashboard |
|---|---|---|
| ![Home page on a phone: the critical blood types in one sentence and the unit picker](docs/screenshots/home-mobile.png) | ![List of donation events with date, place and seats left](docs/screenshots/events-mobile.png) | ![Donor dashboard: can I donate, next booking, urgent request, history](docs/screenshots/dashboard-mobile.png) |

![Home page on desktop with the blood stock board](docs/screenshots/home-desktop.png)

| Event detail and slot picker | Staff view in Django Admin | Urgent-request email |
|---|---|---|
| ![Event detail with time slots](docs/screenshots/event-detail-desktop.png) | ![Django Admin booking list for one blood unit](docs/screenshots/admin-bookings.png) | ![HTML email asking an eligible donor to come](docs/screenshots/email-urgent.png) |

Screenshots use generated demo data. Regenerate them with [`docs/screenshots/capture.py`](docs/screenshots/capture.py).

## Stack

| | |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework, SimpleJWT, drf-spectacular, django-filter |
| Jobs | Celery + Redis, Celery Beat (reminders, "eligible again" emails, request expiry); on the free deployment a GitHub Actions cron calls a protected endpoint instead |
| Database | PostgreSQL 16 |
| Frontend | Next.js 16 (App Router, Cache Components), TypeScript, Tailwind CSS 4 |
| Quality | pytest-django, factory_boy, Ruff, ESLint, GitHub Actions |

## Architecture

```mermaid
flowchart LR
    Web["Next.js web/"] -- JSON --> API["Django REST API<br/>/api/v1/"]
    Staff["Staff"] --> Admin["Django Admin"]
    API --> DB[(PostgreSQL)]
    Admin --> DB
    API -- on_commit --> Redis[(Redis)]
    Beat["Celery Beat"] --> Redis
    Redis --> Worker["Celery worker"] --> Mail["Email"]
    Worker --> DB
```

More detail, including where each business rule is enforced: [docs/architecture.md](docs/architecture.md).
The full entity-relationship diagram is in [docs/erd.mmd](docs/erd.mmd). A summary:

```mermaid
erDiagram
    User ||--o| DonorProfile : has
    User ||--o| StaffProfile : has
    StaffProfile }o--|| BloodUnit : "works at"
    BloodUnit ||--o{ DonationEvent : organizes
    DonationEvent ||--o{ EventSlot : has
    EventSlot ||--o{ Booking : has
    DonorProfile ||--o{ Booking : makes
    DonorProfile |o--o{ Donation : gives
    BloodUnit ||--o{ StockLevel : stocks
    BloodUnit ||--o{ UrgentRequest : raises
    UrgentRequest ||--o{ RequestResponse : receives
    DonorProfile ||--o{ RequestResponse : sends
    Region ||--o{ Region : parent
```

## Domain rules worth a look

- **Eligibility engine** — [`backend/donations/eligibility.py`](backend/donations/eligibility.py) is a pure
  function: donor snapshot + history + policy + date → `eligible`, `next_eligible_date`, `reasons`.
  It covers age, weight (with per-component overrides), the 60-day interval, the 5-per-12-months limit
  and deferrals, including the edge cases at each boundary.
- **No overbooking** — booking locks the slot row with `select_for_update`, and PostgreSQL enforces
  `CHECK (0 <= booked_count <= capacity)` plus a partial unique index for one active booking per
  donor per event. A threaded test proves a slot never exceeds capacity.
- **Urgent-request matching** — [`backend/requests_app/matching.py`](backend/requests_app/matching.py)
  selects consenting, eligible, compatible donors in the unit's city, widens to neighboring cities only
  when there are too few, and rate-limits urgent emails per donor.
- **Privacy** — phone numbers are masked in API responses, except for staff of a unit the donor booked
  with. Deferrals store a reason category only, with no free-text medical notes. Deleting an account
  keeps donations as anonymized statistics.

## Run it locally

### With Docker

```bash
cp backend/.env.example backend/.env
docker compose up -d                       # Postgres, Redis, Django, Celery worker, Celery Beat
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
cd web && cp .env.example .env.local && npm install && npm run dev
```

- Frontend: http://localhost:3000
- API docs (Swagger UI): http://localhost:8000/api/docs/
- Django Admin: http://localhost:8000/admin/

### Without Docker

You need PostgreSQL 16. Redis is optional if you set `CELERY_TASK_ALWAYS_EAGER=True`, which runs tasks inline.

```bash
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # Windows: .venv\Scripts\pip
cp .env.example .env        # set DATABASE_URL; CELERY_TASK_ALWAYS_EAGER=True if no Redis
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo          # --reset to wipe and reseed
.venv/bin/python manage.py runserver
```

### Checks

```bash
cd backend
TEST_DATABASE_URL=postgres://setetes:setetes@localhost:5432/setetes pytest   # SQLite if unset; the concurrency test needs Postgres
ruff check . && ruff format --check .
cd ../web && npm run lint && npm run build
```

## Demo accounts

Created by `seed_demo`. All passwords are `setetes-demo-2026`.

| Role | Email | What you'll see |
|---|---|---|
| Donor | `donor@setetes.test` | Eligible to donate; booking and urgent requests on the dashboard |
| Donor | `donor.tunggu@setetes.test` | Donated 18 days ago; countdown to the next eligible date |
| Staff | `staf@setetes.test` | Django Admin scoped to *UDD Demo Tangerang Selatan* |
| Admin | `admin@setetes.test` | Everything, including policy, units and staff accounts |

## API overview

All routes are under `/api/v1/` and documented at `/api/docs/`. Errors always look like
`{"error": {"code": "slot_full", "message": "…", "details": {}}}`.

| Area | Endpoints |
|---|---|
| Auth | `auth/register/`, `auth/token/`, `auth/token/refresh/`, `auth/logout/` (rate-limited) |
| Public | `stock/`, `stock/history/`, `events/`, `events/{id}/`, `units/`, `regions/`, `policy/` |
| Donor | `me/`, `me/profile/`, `me/eligibility/`, `me/donations/`, `me/notifications/`, `bookings/`, `bookings/{id}/cancel/`, `urgent-requests/`, `urgent-requests/{id}/respond/` |
| Staff | `staff/events/`, `staff/slots/`, `staff/bookings/` (+ `check-in/`, `no-show/`), `staff/donations/`, `staff/stock/`, `staff/urgent-requests/` (+ `responses/`) |

## Deployment

The repo ships a Render Blueprint ([`render.yaml`](render.yaml)) for the API and database, and the
frontend deploys to Vercel from `web/`.

1. **Render** → *New* → *Blueprint* → pick this repository. It creates `setetes-db` (PostgreSQL 16, free)
   and `setetes-api` (free web service). The first boot runs migrations and `seed_demo --if-empty`.
   Note the URL, e.g. `https://setetes-api.onrender.com`.
2. **Vercel** → *Add New Project* → import this repository, set **Root Directory** to `web`, and add
   `NEXT_PUBLIC_API_URL=https://<render-url>/api/v1` (and optionally `NEXT_PUBLIC_REPO_URL`). Deploy.
3. Back on Render, set `CORS_ALLOWED_ORIGINS` and `FRONTEND_URL` on `setetes-api` to the Vercel URL
   (e.g. `https://setetes.vercel.app`). The service redeploys.

Free Render services sleep when idle, so the first request after a while can take up to a minute.

### Scheduled jobs on the free plan

Celery Beat needs a worker, which is a paid plan on Render. The free setup runs Celery tasks inline
(`CELERY_TASK_ALWAYS_EAGER=True`) and lets GitHub Actions be the clock instead:
[`.github/workflows/scheduled-jobs.yml`](.github/workflows/scheduled-jobs.yml) calls
`POST /api/v1/internal/run-jobs/` every hour (24-hour booking reminders, expiring urgent requests) and every
day at 07:05 WIB ("you're eligible again" emails). Every job is idempotent, so a late or repeated run is safe.

A third run at 05:30 WIB (`demo`) keeps the public demo from going stale. It wakes the sleeping API before
the day starts, then, only when `SEED_DEMO=true` (the demo deployment), it:

- closes events whose date has passed and opens new ones from past events, so each unit always has at least
  three upcoming events within the next 45 days;
- moves every stock level a few bags inside its band and logs it, so the board stays "updated today". The
  Jakarta Selatan board is deliberately kept about 30 hours old to show the old-data notice;
- keeps the two demo donors in their story (one can donate now, one still has to wait) and one open urgent
  request at the home unit.

A real deployment leaves `SEED_DEMO` off, and the job does nothing.

No secret has to be copied anywhere. The workflow requests a short-lived
[GitHub OIDC token](https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
and the API verifies GitHub's signature, the audience `setetes-cron`, and that the token comes from
`CRON_OIDC_REPOSITORY` (`RizMastah/setetes`, set in `render.yaml`) on the `main` branch. Forks and other
branches are rejected. To check it, open *Actions* → *Scheduled jobs* → *Run workflow*.

Other schedulers can use the shared secret instead: send the generated `CRON_SECRET` from the Render
environment as the `X-Cron-Secret` header.

The same jobs can run by hand with `python manage.py run_jobs hourly` (or `daily`, `demo`). With a paid worker,
uncomment the worker and Key Value services in `render.yaml` and Celery Beat takes over.

### Email

Until `EMAIL_HOST` is set, emails are printed to the service log. Setting it switches to SMTP. Render's free
instances block outbound SMTP on ports 25, 465 and 587, so use the provider's alternative port.

| | Mailtrap Email Sandbox | Resend |
|---|---|---|
| What happens | Every message is caught in the Mailtrap inbox; nothing reaches real people | Real delivery. Without your own domain, only to the address of the Resend account owner |
| `EMAIL_HOST` | `sandbox.smtp.mailtrap.io` | `smtp.resend.com` |
| `EMAIL_PORT` | `2525` | `2587` |
| `EMAIL_HOST_USER` | sandbox username | `resend` |
| `EMAIL_HOST_PASSWORD` | sandbox password | an API key with sending access |
| `DEFAULT_FROM_EMAIL` | `Setetes Demo <noreply@setetes.test>` | `Setetes Demo <onboarding@resend.dev>` (or an address on your verified domain) |

The live demo uses Resend so the owner receives real emails; messages to the generated demo addresses
(`@setetes.test`) are rejected by Resend, logged, and never block the request.

Mailtrap setup, if you prefer the sandbox:

1. Create a Mailtrap sandbox inbox and open its SMTP credentials.
2. On Render, set `EMAIL_HOST` (`sandbox.smtp.mailtrap.io`), `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`
   on `setetes-api`. `EMAIL_PORT` is `2525` with STARTTLS: Render's free instances block outbound SMTP on
   ports 25, 465 and 587.
3. Check it from GitHub: *Actions* → *Scheduled jobs* → *Run workflow* with **check**. A test email to
   `smtp-check@setetes.test` appears in the Mailtrap inbox. Booking a slot on the live site works too, and
   locally `python manage.py send_test_email donor@setetes.test` does the same.

Every email has a plain-text and an HTML version with one clear button (see the screenshot above).

## Repository layout

```
backend/   Django project: config/, accounts/, regions/, units/, events/, donations/,
           stock/, requests_app/, notifications/, core/, tests/
web/       Next.js frontend (UI strings in web/lib/i18n/id.ts, API client in web/lib/api/)
docs/      PRD.md, DESIGN.md, architecture.md, erd.mmd
```
