# Architecture

```mermaid
flowchart LR
    subgraph Browser
        Web["Next.js (web/)<br/>public pages: SSR + streaming<br/>donor pages: client, JWT"]
    end
    subgraph Backend
        API["Django + DRF<br/>/api/v1/ · /api/docs/"]
        Admin["Django Admin<br/>staff, scoped per unit"]
        Worker["Celery worker"]
        Beat["Celery Beat<br/>hourly reminders, daily eligible-again, expiry"]
    end
    DB[(PostgreSQL 16)]
    Redis[(Redis)]
    Mail["SMTP / console"]

    Web -- "JSON over HTTPS" --> API
    API --> DB
    Admin --> DB
    API -- "on_commit: enqueue" --> Redis
    Admin -- "on_commit: enqueue" --> Redis
    Beat --> Redis
    Redis --> Worker
    GHA["GitHub Actions cron<br/>(free plan)"] -- "POST /internal/run-jobs/" --> API
    Worker --> DB
    Worker --> Mail
```

## Where the rules live

| Rule | Pure logic | Enforced in the database |
|---|---|---|
| Donor eligibility (age, weight, interval, 12-month limit, deferral) | `donations/eligibility.py` | — (policy values in `DonationPolicy`, singleton `CHECK id = 1`) |
| Red-cell compatibility | `core/blood.py` (`CAN_GIVE_TO`) | — |
| Urgent-request matching, widening, rate limit | `requests_app/matching.py` (`select_with_widening`, `is_rate_limited`) | — |
| Stock status | `stock/thresholds.py` | `CHECK critical < low` on `BloodUnit` |
| No overbooking | `events/services.py` (`select_for_update` on the slot) | `CHECK 0 <= booked_count <= capacity` |
| One active booking per donor per event | `events/services.py` | partial `UNIQUE (donor, event) WHERE status IN (booked, checked_in)` |
| Deferral stores a category only | serializer validation | `CHECK` that completed rows have volume and no deferral, deferred rows have date + reason |

Views and serializers only translate HTTP into calls to these functions.

## Booking flow

1. `POST /api/v1/bookings/ {slot_id}`.
2. In one transaction: `SELECT … FOR UPDATE` on the slot, check the event is published and in the future, run the eligibility engine **on the event date**, reject a second active booking, compare `booked_count` with `capacity`.
3. Increment `booked_count` with an `F()` expression and insert the booking. If two transactions still race, the `CHECK` constraint fails and the API returns `slot_full`.
4. `transaction.on_commit` queues the confirmation email.

`tests/test_booking.py::test_concurrent_bookings_never_exceed_capacity` runs 12 threads against a slot of capacity 3 on PostgreSQL and asserts exactly 3 succeed.

## Urgent requests

Staff create a request (API or admin) → `notify_urgent_request` task:

1. Candidates: consenting, active donors whose blood type can give to the requested type, who have not responded and have not had an urgent notification within `urgent_cooldown_days`.
2. Tier 1: donors in the unit's city. Tier 2 (only if tier 1 has fewer than `urgent_min_matches` eligible donors): donors in neighboring cities (`Region.neighbors`).
3. Each candidate is checked with the eligibility engine for today.
4. A `Notification` row is stored and an email is sent; `matched_count` and `widened` are saved on the request.

## Privacy

- Phone numbers are write-only for donors and masked (`0812******90`) in every response, except staff views of donors who booked with that staff member's unit.
- Deferrals store `deferral_until` and a reason category; there is no free-text medical field anywhere.
- `DELETE /api/v1/me/` frees active booking seats, deletes the user and profile, and keeps `Donation` rows with `donor = NULL` and a blood-type snapshot for anonymized statistics.
- All seed data is generated: Faker `id_ID` names, phone numbers in an obviously fake `08990…` range, units named "UDD Demo …".
