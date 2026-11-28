# CLAUDE.md — Setetes

Instructions for Claude Code working in this repository. Read this file, `docs/PRD.md`, and `docs/DESIGN.md` before starting any task.

## Project

Setetes is a portfolio project: a community blood donor network built with Django (backend) and Next.js (frontend). It is not a medical device and is not affiliated with PMI or any blood bank.

- `docs/PRD.md` — product requirements, domain rules, data model, build plan, Definition of Done. Source of truth for **what** to build.
- `docs/DESIGN.md` — visual and UX direction for the `web/` frontend. Source of truth for **how it looks and feels**.

If the PRD and DESIGN disagree, follow the PRD for behavior and DESIGN for presentation. If something is unclear or missing, ask the owner instead of guessing.

## Skills to use

- For any work in `web/` (pages, components, styling, layout, motion), use the **frontend-design** skill. Follow its design process, but the constraints in `docs/DESIGN.md` take priority over its defaults.
- For backend work, no special skill is needed; follow the conventions below.

## Repository layout

```
backend/   Django project (config/, accounts/, regions/, units/, events/, donations/, stock/, requests_app/, notifications/, core/)
web/       Next.js + TypeScript + Tailwind frontend
docs/      PRD.md, DESIGN.md, architecture.md, ERD
```

## Commands

Fill these in as the project is set up, and keep them accurate.

```bash
docker compose up -d                 # Postgres, Redis, Django, Celery worker, Celery Beat
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py seed_demo
docker compose exec backend pytest  # uses TEST_DATABASE_URL (Postgres); SQLite if unset, concurrency test skipped
docker compose exec backend ruff check . && ruff format --check .
cd web && npm run dev                # frontend
cd web && npm run lint && npm run build
```

## Backend conventions

- Python 3.12+, Django 5.x, Django REST Framework, SimpleJWT, drf-spectacular, django-filter, Celery + Redis, PostgreSQL.
- Settings split into `base.py`, `dev.py`, `prod.py`; secrets from environment variables via `django-environ`. Keep `.env.example` updated; never commit `.env`.
- Domain logic lives in plain modules (`donations/eligibility.py`, `requests_app/matching.py`), not in views or serializers. These are pure functions with unit tests.
- Enforce rules in the database too: `CheckConstraint`, conditional `UniqueConstraint`, and `select_for_update` for slot booking.
- All API routes under `/api/v1/`. Every endpoint appears correctly in `/api/docs/`.
- Tests with `pytest-django` + `factory_boy`. Add or update tests with every behavior change.

## Frontend conventions

- Next.js App Router + TypeScript + Tailwind. Talk to the backend only through a typed API client in `web/lib/api/`.
- UI text in Bahasa Indonesia (see DESIGN.md). Keep strings in one place so an English version can be added later.
- Respect `prefers-reduced-motion`, WCAG AA contrast, and full keyboard navigation.

## Privacy and safety rules (non-negotiable)

- Use generated dummy data only (Faker, `id_ID` locale). Never add real names, phone numbers, or health data.
- Do not store free-text medical notes. Deferral uses a reason category only.
- Mask phone numbers in API responses except where the PRD allows staff access.
- Never brand the app as PMI or use PMI's logo. Demo units are named like "UDD Demo Tangerang Selatan".
- Eligibility thresholds are configurable and must be labeled as such in the UI.

## Git

- Author every commit as `RizMastah <raihanaditito@gmail.com>`.
- Do **not** add `Co-Authored-By: Claude` or any other AI attribution trailer to commits or PR descriptions.
- Small, focused commits with clear messages (e.g. `feat(events): prevent slot overbooking`).

## Before saying a task is done

1. Backend: `pytest` and `ruff` pass.
2. Frontend: `npm run lint` and `npm run build` pass; check the page at 360 px and 1280 px wide.
3. Tick the relevant boxes in the PRD's Definition of Done and say which ones remain.
