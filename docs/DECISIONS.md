# Decisions log

## Phase 0 — Foundation

| # | Decision | Why |
|---|----------|-----|
| D1 | Monorepo: `backend/` (Django package `caesura_backend/`) + `frontend/` (Angular) | One README, one demo, atomic API+UI commits. See SPEC.md §7. |
| D2 | Custom `User` model (`apps/accounts.User`, `AUTH_USER_MODEL = "accounts.User"`) with a `role` field (`director` / `assistant` / `parent` / `student`) | Roles drive DRF permission classes from day one; swapping to the default user model later would be painful. |
| D3 | API-first: all business logic in DRF viewsets; Angular is a thin client | Lets the hosted version, self-hosted installs, and future clients share one API. |
| D4 | SQLite by default locally, PostgreSQL when `DB_ENGINE=postgres` (Docker Compose sets it) | Backend is testable with zero setup; production/demo uses Postgres exactly as deployed. |
| D5 | JWT auth via Simple JWT (`/api/auth/token/`, `/api/auth/token/refresh/`) | Stateless, works for both the SPA and future mobile clients. |
| D6 | `Student` is deliberately minimal in Phase 0 (name, grade, instrument, section, school, optional linked `User`) | Phase 1A inventory checkout only needs a person to attach a checkout to. Full roster/guardian/ensemble work lands in Phase 1B. |
| D7 | `seed_demo` is idempotent (`get_or_create`) with a `--reset` flag that wipes only `@demo.caesura` demo data | Safe to re-run; `--reset` gives a clean demo without nuking a real database. |
| D8 | Public registration may pick any role **for Phase 0 only** | Simplifies demo/pilot onboarding. Restrict director creation to an existing director before public launch. |
| D9 | Empty placeholder apps for `ensembles`, `events`, `inventory`, `music`, `fees`, `announcements` | Locks the §7 layout in place; each is filled in as its phase lands. |

## Phase 1A — Inventory checkout

| # | Decision | Why |
|---|----------|-----|
| D10 | `EquipmentItem` is category-agnostic (`instrument`/`uniform`/`prop`/`pit_equipment`/`other`) and carries **no stored status** — `current_status`, `is_available`, and `is_overdue` are derived from open checkouts and open repair tickets | Implements SPEC §8 decision 3 (one system for all equipment) and §8 decision 1 (transaction log as source of truth). A stored `current_holder` would drift from the log. |
| D11 | `Checkout` is an append-only transaction log (open while `returned_at` is NULL); closing is only via `POST /api/checkouts/{id}/return/`, and PATCH/DELETE return 405 | Full history, overdue detection, and repair context come from one table; edits would rewrite history. A DB conditional unique constraint enforces one open checkout per item. |
| D12 | An open `RepairTicket` (`open`/`in_progress`) blocks checkout of its item; `resolved_at` is set/cleared automatically by `RepairTicket.save()` | Directors should not hand out gear mid-repair; manual `resolved_at` bookkeeping is error-prone. |
| D13 | Checkout reads are scoped by role: students see only their own checkouts; parents see none until a guardian→student link exists (Phase 1B) | Mirrors the Phase 0 student-only `/api/students/` precedent. Exposing all checkouts to parents would leak other students' data. |
| D14 | Frontend auth is an `HttpInterceptorFn` (Bearer + one silent refresh-and-retry on 401) plus a functional `authGuard`; the login screen is the first route calling `ApiService.login()` | The Phase 0 `login()` was dead code; the interceptor keeps every service auth-free and survives token expiry without per-component handling. |
| D15 | The inventory screen loads all pages client-side (following DRF `next` links, rewritten to relative URLs for the dev proxy) and filters in the browser | Demo-scale data (32 items) makes server-filter plumbing unnecessary for the first slice; absolute `next` URLs would bypass the ng-serve proxy and fail CORS. |
