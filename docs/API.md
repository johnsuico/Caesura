# Caesura Core API (Phase 0 + Phase 1A inventory + Phase 1B Slices 1–7)

Base URL: `http://localhost:8000` locally, or the `backend` service in Docker Compose.
Auth: JWT bearer token from `POST /api/auth/token/`. All endpoints except
`POST /api/auth/register/`, `POST /api/auth/token/`, `POST /api/auth/token/refresh/`,
and `GET /api/health/` require authentication.

## Auth, schools, students (Phase 0)

| Method | Path | Auth / Role | Description |
|--------|------|-------------|-------------|
| GET | `/api/health/` | Public | Health check |
| POST | `/api/auth/register/` | Public* | Create a user; `role` may **not** be `director` (400) — directors are created via seed/admin only (see DECISIONS D31) |
| POST | `/api/auth/token/` | Public | Exchange username/password for access + refresh tokens |
| POST | `/api/auth/token/refresh/` | Public | Refresh an access token |
| GET, PATCH | `/api/auth/me/` | Authenticated | Current user profile |
| GET, POST | `/api/auth/users/` | Director | Staff management (see DECISIONS D32). POST creates a user (any role, **including** `director`); the `school` is forced from the calling director and any `school` in the body is ignored — a director without a school gets 400. GET lists users of the caller's school only. First-director bootstrap: `python manage.py createschool --name ... --username ... --email ... --password ...` |
| GET, POST | `/api/schools/` | Read: any authed · Write: director | Schools |
| GET, POST | `/api/school-years/` | Read: any authed · Write: director | School years (`?school=<id>`) |
| GET, POST | `/api/students/` | Read: scoped (see below) · Write: director/assistant | Students; filter by `grade`, `instrument`, `section`, `school`, `ensemble`, `school_year`, `search`. Includes nested `guardian_contacts` and richer fields (`date_of_birth`, `address`, emergency contact, `notes`). |
| GET, POST, PATCH, DELETE | `/api/guardian-contacts/` | Read: scoped (see below) · Write: director/assistant | Guardian contacts; many per student. `user` is optional; a linked user must have role `parent`. Only one primary contact per student. Filters: `student`, `user`, `is_primary`, `relationship`, `search`. |
| GET, POST, PATCH, DELETE | `/api/sections/` | Read: any authed · Write: director/assistant | Sections (unique per school + name); filter by `school`, `is_active`. |
| GET, POST, PATCH, DELETE | `/api/ensembles/` | Read: any authed · Write: director/assistant | Ensembles (unique per school + name); optional primary `section`. Filter by `school`, `section`, `is_active`. |
| GET, POST, PATCH, DELETE | `/api/student-ensembles/` | Read: scoped (see below) · Write: director/assistant | Membership keyed by `(student, ensemble, school_year)` — a new school year never overwrites history. Optional per-year `section`; role `member`/`section_leader`/`captain`. Filters: `student`, `ensemble`, `school_year`, `section`, `role`. |

Read scoping: staff (director/assistant) see everything; students see only
themselves; parents see only students linked to them through a
`StudentGuardian` row whose `user` is their account (D13/D17).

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

Checkout read scoping: students see only their own checkouts; parents see
only checkouts for students linked to them via `StudentGuardian` (D13/D17).
Directors and assistants see all.

## Events & Attendance (Phase 1B Slice 2)

`AttendanceRecord` is a fact table — one row per `(event, student)` — and
season summaries are aggregated from it on demand, so there is no stored
attendance status or counter to drift (D18). The schedule is readable by any
authenticated user; writes are staff-only. Summary results are scoped by
`visible_student_ids()` (D17), so parents/students only ever see their own
rows.

| Method | Path | Auth / Role | Description |
|--------|------|-------------|-------------|
| GET, POST, PATCH, DELETE | `/api/events/` | Read: any authed · Write: director/assistant | Events; types `rehearsal`/`game`/`competition`/`travel`/`other`. Fields: `starts_at`, `ends_at`, `call_time`, `location`, `requires_uniform`, `travel_notes`, `notes`, optional `ensemble`. Filters: `school`, `school_year`, `ensemble`, `event_type`, `requires_uniform`, plus `from`/`to` (on `starts_at`) and `upcoming=1`. Validation: `call_time` ≤ `starts_at` < `ends_at`. |
| GET, POST, PATCH, DELETE | `/api/attendance/` | Read: scoped (see below) · Write: director/assistant | Attendance records; filters `event`, `student`, `status`, `recorded_by`. Statuses: `present`/`tardy`/`excused`/`absent`/`no_call`. `recorded_by` is stamped from the caller. |
| POST | `/api/attendance/mark/` | director/assistant | Bulk upsert of marks for one event: `{"event": id, "records": [{"student": id, "status": ..., "note": ...}]}`. Returns the saved records. Unknown student ids or cross-school students → 400. |
| GET | `/api/attendance/summary/` | Authenticated (scoped) | Season summary for `?school_year=<id>` (required; 400 without it), optionally narrowed by `section` (Student.section snapshot) or `ensemble` (via `StudentEnsemble` membership for that school year). Returns `by_student` (per-status counts, `total`, `present_pct`) and `by_section` aggregates. Prior-year records are excluded by the `school_year` filter. |

Attendance read scoping: students see only their own records; parents see
only records for students linked via `StudentGuardian`. Directors and
assistants see all.

## Announcements (Phase 1B Slice 5)

In-app feed, plus an email notification when a post is created already
live (D29): recipients are the audience-matched students in the post's
school plus their linked `StudentGuardian` emails (deduped). Scheduled
(`published_at` in the future) and already-expired posts send no email,
there is no scheduled-send worker, and email delivery failures are logged
server-side without affecting the API response. `Announcement` has one
`audience_type` + optional `audience_target` pair: `all` (everyone), `grade`
(target is a grade number, `9`–`12`), `section` (target is a
`Student.section` value), or `ensemble` (target is a real `ensemble` FK).
Visibility is computed per request — staff see everything including
scheduled (`published_at` in the future) and expired posts; parents and
students see only posts matching one of their students (via
`visible_student_ids`, see D17) that are currently live. Ordering is
pinned first, then newest. `author` is stamped from the request and
`audience_label` is a read-only human summary.

| Method | Path | Who | Notes |
|---|---|---|---|
| GET/POST | `/api/announcements/` | Read: any authenticated user (audience-filtered). Write: director/assistant | Filters: `school`, `audience_type`, `is_pinned`, `author`. Search: title, body. Invalid audience/target pairs, cross-school ensembles, and `expires_at` before `published_at` are rejected (400). A live POST also emails the audience (students + guardians); no new endpoints. |

The demo seed includes 6 announcements — pinned all-students and
ensemble posts, grade 12 and Brass section posts, a live
published/expires window, and one expired archive post.

## Dashboard (Phase 1B Slice 6)

Read-only aggregate for the home page — no models and no stored state.
Each section reuses that section's own read scoping and serializers, so a
dashboard row renders exactly like its detail view. `today` is the
caller's local calendar day (server `TIME_ZONE`, UTC by default);
`upcoming_games` are `game`/`competition` events starting after today.
`overdue_checkouts` and `fees_outstanding` are filtered by
`visible_student_ids()` (staff see everything; parents see only linked
children; students see only themselves), `recent_announcements` goes
through the shared audience/live-window visibility (D23), and
`pending_repairs` is equipment-wide, as in `RepairTicketViewSet`.
`fees_outstanding` covers only the caller's current school year, with
balances and Paid/Partial/Unpaid counts derived from payments (D20),
and is `null` when there is no current school year. Item lists are capped
(today 20, upcoming 5, overdue 10, repairs 5, announcements 5,
outstanding fees 5) while `overdue_checkouts.count` and
`pending_repairs.count` report the full totals.

| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/api/dashboard/` | Any authenticated user | `school`/`school_year` (or `null`), `generated_at`, `today` (`date` + `events`), `upcoming_games`, `overdue_checkouts` (`count` + `items`), `pending_repairs` (`count` + `items`), `fees_outstanding` (`totals` + `by_status` + `outstanding`) or `null`, `recent_announcements`. Unauthenticated requests return 401. |

## Import & Export (Phase 1B Slice 7)

Model-less CSV bulk operations for staff (D26). `preview` and `commit` share
one parser/validator; `commit` re-validates server-side and upserts only the
valid rows inside a single transaction. Imports never create
`StudentEnsemble` rows (membership stays per-school-year, D16). All four
endpoints are staff-only: unauthenticated → 401, parent/student → 403.

| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/api/import-export/templates/?kind=<students\|inventory\|music>` | director/assistant | The CSV contract for one kind: `fields` (`name`, `required`, `aliases`, `example`) plus a `sample_csv`. Unknown or missing `kind` → 400. |
| POST | `/api/import-export/preview/` | director/assistant | Multipart `kind`, `file`, optional `school` (school id). Pure dry run — no DB writes. Returns `total_rows`, `valid_rows`, `error_count`, per-row `errors` (`row`, `field`, `message`, `value`; row numbers are 1-based with the header as row 1), and up to 50 normalized valid `preview` rows. Missing file / unknown kind / empty or header-less CSV → 400; upload > 5 MB → 413. |
| POST | `/api/import-export/commit/` | director/assistant | Same fields. Re-validates, then atomically upserts only the valid rows. Returns `total_rows`, `created`, `updated`, `skipped` (unique error row numbers), and `errors`. `created + updated + skipped = total_rows`; a matched existing record counts as `updated` even when nothing changed. |
| GET | `/api/import-export/export/?kind=<students\|inventory\|music\|attendance\|fees>` | director/assistant | `text/csv` attachment (`Content-Disposition: attachment; filename="caesura-<kind>-<date>.csv"`, UTF-8 with BOM). Defaults to the caller's school; `?school=<id>` overrides (400 if unknown). `?school_year=<id>` filters attendance (event's year) and fees (fee's year) exports — the year must belong to the school, else 400. Not paginated. |

Header auto-detection: BOM is stripped, headers are lowercased and stripped of
non-alphanumerics, and per-kind alias maps normalize spellings (`First Name` →
`first_name`, `DOB` → `date_of_birth`, …). Unrecognized columns are ignored;
duplicate normalized headers → 400. Values are lenient where unambiguous
(grades accept `"9"`/`"9th"`/`"Grade 9"`, durations accept plain seconds or
`mm:ss`, booleans accept `true`/`1`/`yes`/…) but every row is validated and
all errors for a row are collected at once.

Upsert keys: students by `(school, email)` when email is non-blank, else
`(school, first_name, last_name, grade)`; inventory by `(school, serial_number)`
when a serial is set, else `(school, name, category)`; music by
`(school, title, composer)` (blank matches blank only) — rows carrying an
instrument are part rows and upsert `MusicPart` by `(selection, instrument)`.

Export columns follow SPEC §5.8; fees reuses the derived
`StudentFee.total_paid()`/`balance`/`fee_status` and `SchoolYear.label`, and
attendance/fees are ordered by `starts_at`/`due_date` then last name, so
exports can never drift from live data.

## Music Library (Phase 1B Slice 4; PDF attachments in Phase 3 slice 2)

`MusicSelection` (title, composer/arranger, grade level, duration,
publisher, storage location) may carry an optional score `pdf_file`
(PDF-only, 25 MB cap — see D28). Responses expose it as writable
`pdf_file` plus read-only `pdf_filename` (basename or null) and
request-relative `pdf_url` (`/media/...` or null). Uploads go through the
existing selection endpoints as multipart POST/PATCH with a `pdf_file`
field — no separate upload route. `MusicPart` rows (instrument, copies,
location) attach to a selection. `Setlist` belongs to an `Event`;
`SetlistItem` links a selection with an explicit performance `order`.
Setlists are shared reference data, so any authenticated user may read;
only staff write (see D21). Selections are unique by title only within a
school (no uniqueness constraint), and a part is unique per
(selection, instrument). `MusicSelection` responses include read-only
nested `parts` and `part_count`; `Setlist` responses include `item_count`
and the event title.

| Method | Path | Who | Notes |
|---|---|---|---|
| GET/POST | `/api/music-selections/` | Read: any authenticated user. Write: director/assistant | Filters: `school`, `grade_level`, `publisher`. Search: title, composer, arranger, publisher. JSON or multipart; multipart `pdf_file` field attaches/replaces a selection's score PDF (PDF-only, ≤ 25 MB) via POST here or PATCH on the detail route. |
| GET/POST | `/api/music-parts/` | Read: any authenticated user. Write: director/assistant | Filters: `selection`, `instrument`. Copies must be ≥ 1; one part per (selection, instrument). |
| GET/POST | `/api/setlists/` | Read: any authenticated user. Write: director/assistant | Event must belong to the same school. Filters: `school`, `event`. Search: title, event title. |
| GET/POST | `/api/setlist-items/` | Read: any authenticated user. Write: director/assistant | Selection must belong to the same school as the setlist; one item per (setlist, selection). Filters: `setlist`, `selection`, `order`. |

The demo seed includes 6 music selections, 22 parts, and 3 setlists
(Halftime Program, Competition Program, Rehearsal Block).

## Fees (Phase 1B Slice 3)

`StudentFee` is an assessment (category + amount + due date for a student in
a school year); `Payment` is the append-only manual recording log (method
`cash` / `check` / `card` / `other`, date, amount, optional check-number
reference). `paid_amount`, `balance`, and `status` (`paid` / `partial` /
`unpaid`) are derived from payments on demand - nothing is stored (see D20).

| Method | Path | Who | Notes |
|---|---|---|---|
| GET/POST | `/api/fee-categories/` | Read: any authenticated user. Write: director/assistant | Unique per school + name. Filters: `school`, `is_active`. |
| GET/POST | `/api/student-fees/` | Read: scoped (see below). Write: director/assistant | Filters: `student`, `category`, `school_year`, `status` (`paid`/`partial`/`unpaid`). Negative amounts rejected. |
| GET | `/api/student-fees/summary/` | Authenticated (scoped) | Per-student assessed/paid/balance and totals for `?school_year=<id>` (required; 400 without it), optionally narrowed by `category`. |
| GET/POST | `/api/payments/` | Read: scoped. Write: director/assistant | `recorded_by` is stamped from the caller. Amount must be > 0. Filters: `student_fee`, `method`, `recorded_by`. |

Read scoping: students see only their own fees and payments; parents see only
those for students linked via `StudentGuardian`; directors and assistants see
all (see `apps.accounts.scoping.visible_student_ids`). The demo seed includes
4 fee categories, 63 student fees, and 42 payments (a mix of paid, partial,
and unpaid).

Responses are paginated (20/page) except `/api/auth/*` and `/api/health/`.
Demo credentials after `python manage.py seed_demo` (all password `caesura-core-demo`):
`director`, `assistant`, `parent`, `student` (usernames; emails are
`<username>@demo.caesura-core`). The demo seed includes 32 equipment items,
13 checkouts (4 overdue), 3 repair tickets, 6 ensembles, 7 sections,
51 per-year memberships, 7 events, 72 attendance records, 6 music
selections, 3 setlists, and 6 announcements. The demo parent is linked to Sam Student and
Maya Rivera, so parent sign-in shows only their students and checkouts.
