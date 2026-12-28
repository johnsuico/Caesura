# Caesura API (Phase 0 + Phase 1A inventory)

Base URL: `http://localhost:8000` locally, or the `backend` service in Docker Compose.
Auth: JWT bearer token from `POST /api/auth/token/`. All endpoints except
`POST /api/auth/register/`, `POST /api/auth/token/`, `POST /api/auth/token/refresh/`,
and `GET /api/health/` require authentication.

## Auth, schools, students (Phase 0)

| Method | Path | Auth / Role | Description |
|--------|------|-------------|-------------|
| GET | `/api/health/` | Public | Health check |
| POST | `/api/auth/register/` | Public* | Create a user (any role, Phase 0 only — see DECISIONS D8) |
| POST | `/api/auth/token/` | Public | Exchange username/password for access + refresh tokens |
| POST | `/api/auth/token/refresh/` | Public | Refresh an access token |
| GET, PATCH | `/api/auth/me/` | Authenticated | Current user profile |
| GET, POST | `/api/schools/` | Read: any authed · Write: director | Schools |
| GET, POST | `/api/school-years/` | Read: any authed · Write: director | School years (`?school=<id>`) |
| GET, POST | `/api/students/` | Read: any authed (students see only themselves) · Write: director/assistant | Students; filter by `grade`, `instrument`, `section`, `school`, `search` |

## Inventory (Phase 1A)

Category-agnostic: instruments, uniforms, props, and pit equipment share
`EquipmentItem`. Availability is derived from open checkouts and open repair
tickets — there is no stored `current_holder`/`status` on the item.

| Method | Path | Auth / Role | Description |
|--------|------|-------------|-------------|
| GET, POST, PATCH, DELETE | `/api/equipment-items/` | Read: any authed · Write: director/assistant | Equipment; filters `school`, `category`, `condition`, `storage_location`, `is_active`, `search`, `status` (`available`/`checked_out`/`overdue`/`in_repair`/`unavailable`). Includes `current_status`, `is_available`, `is_overdue`, and nested `active_checkout`. |
| GET, POST | `/api/checkouts/` | Read: any authed, scoped (see below) · Write: director/assistant | Checkout transaction log. `POST` creates an open checkout; `GET` filters `equipment_item`, `checked_out_to`, `school`, `is_open`, `overdue`. PATCH/DELETE return 405 — history is immutable except via return. |
| POST | `/api/checkouts/{id}/return/` | director/assistant | Close an open checkout with `condition_in` and/or `return_notes`; sets `returned_at` + `checked_in_by`. Returns 400 if already returned. |
| GET, POST, PATCH, DELETE | `/api/repair-tickets/` | Read: any authed · Write: director/assistant | Repair tickets; filters `equipment_item`, `school`, `status`, `priority`, `is_open`. `reported_by` is set from the caller; `resolved_at` is set automatically when status becomes resolved/closed. An open ticket blocks checkout of its item. |

Checkout read scoping: students see only their own checkouts; parents see none
(no guardian→student link exists yet — Phase 1B). Directors and assistants
see all.

Responses are paginated (20/page) except `/api/auth/*` and `/api/health/`.
Demo credentials after `python manage.py seed_demo` (all password `caesura-demo`):
`director`, `assistant`, `parent`, `student` (usernames; emails are
`<username>@demo.caesura`). The demo seed includes 32 equipment items,
13 checkouts (4 overdue), and 3 repair tickets.
