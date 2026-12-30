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

## Phase 1B Slice 1 — Students & ensembles

| # | Decision | Why |
|---|----------|-----|
| D16 | `StudentEnsemble` membership is keyed by `(student, ensemble, school_year)` (unique constraint), with a per-year `section`; `Student.section` remains only a current snapshot for fast filters | Starting a new school year adds rows and never overwrites history (SPEC §8); a plain many-to-many could not represent who was where last year. |
| D17 | Guardians are a many-to-many through `StudentGuardian` (free-text contact or optional linked parent `User`); one shared `apps.accounts.scoping.visible_student_ids()` helper scopes every student-scoped endpoint (students, guardians, memberships, checkouts) | Completes D13: parents now see their own children's data instead of nothing. One helper keeps scoping identical across apps instead of re-implementing it per viewset. Only one primary guardian per student; a linked user must have role `parent`. |

## Phase 1B Slice 2 — Events & attendance

| # | Decision | Why |
|---|----------|-----|
| D18 | `AttendanceRecord` is a fact table — one row per `(event, student)` (unique constraint), with `recorded_by` stamped from the caller — and season summaries are **aggregated on demand** (`GET /api/attendance/summary/?school_year=...`) instead of stored counters. Section summaries use the `Student.section` snapshot; ensemble summaries filter through `StudentEnsemble` membership for that school year | Same no-stored-status principle as D10/D11: a corrected mark or a new school year never needs a recompute job, and `school_year` is required so prior-year rows are excluded by construction. |
| D19 | Attendance is marked through a bulk-upsert endpoint (`POST /api/attendance/mark/`) that takes a whole roster's marks in one request, while the event schedule is readable by any authenticated user and writable only by staff | Marking a 100-student roster as N single creates is slow and error-prone in a noisy gym; upsert semantics make re-marking safe. The schedule is shared information (call times matter to parents/students), but creating/changing events is a staff job. |

## Phase 1B Slice 3 — Fees

| # | Decision | Why |
|---|----------|-----|
| D20 | `StudentFee` is an assessment; `Payment` is an append-only manual transaction log. `paid_amount`, `balance`, and Paid/Partial/Unpaid `status` are **derived** from payments on demand (`GET /api/student-fees/summary/?school_year=...` aggregates assessed and paid in separate queries so the payments join never multiplies assessed amounts), and `recorded_by` is stamped from the caller | Same no-stored-status principle as D10–D12: a corrected or backdated payment updates every balance immediately, with no recompute job or drifting total. No uniqueness constraint on (student, category, year) keeps legitimate repeat assessments possible. |
| D21 | Music library is cataloging only for Slice 4 (PDF attachments deferred). `MusicPart` is unique per (selection, instrument) and `SetlistItem` is unique per (setlist, selection) with an explicit `order` field; setlist reads are open to any authenticated user, writes are staff-only | Cataloging is the daily need (what do we have, where are the parts, what's playing at the game); attachments can land without model churn. Explicit `order` avoids a stored position counter that drifts on insert/delete. Like the event schedule (D19), the library is shared information — parents and students need to see setlists and parts, but only staff curate them. |
| D22 | `DEFAULT_FILTER_BACKENDS` is set globally (DjangoFilterBackend + SearchFilter + OrderingFilter) and `django-filter` is a declared requirement. Without them every viewset's `filterset_fields` / `search_fields` declarations were silently ignored — caught by the Slice 4 smoke test's composer search, which returned all 6 selections | Declaring filter fields without wiring the backends is a silent no-op that unit tests miss when fixtures are small. Centralizing the backends in settings means new viewsets get filtering for free, and any future missing-backend bug shows up in one place. |
| D23 | Announcements are in-app only (email deferred) and visibility is computed per request from the caller's resolved students, not stored per student or per post. One `audience_type` + optional `audience_target` (or an `ensemble` FK) describes the audience; staff see scheduled/expired posts, everyone else sees only live posts matching their own students | No stored audience flags means a new school year, a changed membership, or a new guardian link changes what a user sees without touching announcement rows. Staff seeing everything is what lets directors manage the feed; the same `published_at`/`expires_at` window that hides posts from the feed keeps them visible for editing. |

## Rename — Caesura → Caesura Core

| # | Decision | Why |
|---|----------|-----|
| D25 | Full internal rename to **Caesura Core** (Caesura is the umbrella; Core is this dashboard): Django package `caesura_core_backend/`, npm package `caesura-core-frontend`, Postgres defaults `caesura-core` / `caesura-core` / `caesura-core_dev`, demo password `caesura-core-demo` and domain `@demo.caesura-core`, `caesura_core_*` localStorage keys, `X-Caesura-Core-Refreshed` header. Supersedes the naming parts of D1 and D7. `seed_demo --reset` still wipes the legacy `@demo.caesura` domain so pre-rename demo users do not survive a reset. GitHub repo and local folder renamed to `Caesura-Core`. | The placeholder name was resolved before public launch; doing the internal rename now, while there are no external installs, is cheaper than renaming after anyone depends on the old package, DB, or demo identity. |

## Phase 1B Slice 6 — Dashboard

| # | Decision | Why |
|---|----------|-----|
| D24 | The dashboard is a read-only aggregate (`GET /api/dashboard/`) with **no models** and no stored state. Each section reuses that section's own read scoping and serializers: events stay the shared schedule (D19), overdue checkouts and current-year fees go through `visible_student_ids()` (D17/D20), announcements go through a shared `announcements.visible_announcements()` helper extracted from `AnnouncementViewSet` (D23), and pending repairs stay equipment-wide as in `RepairTicketViewSet`. `today` is the caller's local calendar day; `upcoming_games` are game/competition events after today; item lists are capped while counts report full totals | A dashboard that re-implemented scoping per section would drift from the sections it summarizes, and a stored snapshot would go stale the moment a payment, return, or post changed. Composing the existing endpoints' rules keeps one source of truth per section; the home page is now a real dashboard for signed-in users instead of the Phase 0 health-check placeholder. |

## Phase 1B Slice 7 — Import & Export

| # | Decision | Why |
|---|----------|-----|
| D26 | CSV import/export is a model-less `apps/import_export` app: one parser/validator services module feeds `templates/`, `preview/`, `commit/`, and `export/` (all staff-only). Preview is a pure dry run; commit re-validates server-side and upserts only the valid rows inside one transaction with per-kind natural keys — students by `(school, email)` else `(school, first_name, last_name, grade)`, inventory by `(school, serial_number)` else `(school, name, category)`, music by `(school, title, composer)` with part rows upserting `MusicPart` by `(selection, instrument)`. Imports never create `StudentEnsemble` rows. Exports are unpaginated CSV attachments (UTF-8 BOM) that reuse the existing derived-value helpers (`StudentFee.total_paid()`/`balance`/`fee_status`, `EquipmentItem.current_status`, `SchoolYear.label`) | Marching-band data lives in spreadsheets between seasons, so the import path has to meet it there: header aliases and lenient value parsing, but strict per-row validation that collects every error at once instead of failing on the first. Re-validating at commit means a previewed file can't change between the two requests, and the atomic upsert keeps a partial failure from leaving half a roster committed. Natural keys (not ids) are the only stable identity a CSV can carry. Exports stay derived-only so they can never drift from the live data they summarize; skipping `StudentEnsemble` keeps per-year membership history (D16) untouched by bulk loads. |

## Phase 3 — Hardening

| # | Decision | Why |
|---|----------|-----|
| D27 | GitHub Actions CI (`.github/workflows/ci.yml`) runs on push/PR to `main`: the backend job installs `backend/requirements.txt` on Python 3.12, runs the full `manage.py test` suite, and fails on pending migrations via `makemigrations --check --dry-run`; the frontend job runs `npm ci` and `npm run build` on Node 22 with the npm cache. Read-only `contents: read` permissions, no secrets, no deploy steps. | CI is the first line of hardening: tests and a migration check catch regressions and forgotten migrations before merge, and the build catches frontend breakage. Python 3.12 is pinned to match `backend/Dockerfile` (`python:3.12-slim`) and Node 22 LTS to Angular 19's supported range (18.19+/20.11+/22.12+), so CI verifies exactly what ships. Keeping the workflow read-only with no secrets keeps the attack surface minimal — deploys stay out of scope for a public repo. |
| D28 | Music selections can carry a score PDF: `MusicSelection.pdf_file` is a nullable `FileField` (`upload_to="music_pdfs/%Y/%m/"`, PDF-only via `FileExtensionValidator`), and the serializer adds a content-type check and a 25 MB cap on top. The API exposes writable `pdf_file` plus read-only `pdf_filename` and request-relative `pdf_url`; uploads ride the existing `/api/music-selections/` endpoints as multipart POST/PATCH (the viewset opts into `MultiPartParser`) — no new endpoints. `MEDIA_URL`/`MEDIA_ROOT` are configured and Django serves `/media/` only under `DEBUG`. This is cataloging only: no PDF parsing, text extraction, or indexing. | Staff already keep scores as PDFs, so attaching them turns the library from a card catalog into something that carries the actual music. The PDF-only + 25 MB rules keep uploads bounded and stop the endpoint becoming a general file store. Reusing the existing viewset with a multipart parser avoids a parallel upload endpoint that would have to re-implement the staff-write permission and pagination rules. DEBUG-only media serving keeps local development zero-config while leaving production file serving to a real web server. Skipping parsing keeps the slice small — extracting reliable text from engraved scores is a much larger, separate problem. |
