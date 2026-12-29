# Project Spec — Caesura Core

**Name:** Caesura Core  
**Status:** Approved draft v0.3  
**Last updated:** Tagline change + repo naming + first-feature decision

---

## 1. Overview

**Caesura Core** is an open-source, all-in-one management platform for high school marching band programs.

It replaces the fragmented workflow left behind after Charms Office Assistant was sold to CutTime in 2023 and shut down in September 2024 — where directors now split their work between CutTime, Presto Assistant, BoosterHub, MusicLib, and spreadsheets.

Caesura Core's pitch is simple:

> One place for students, rehearsals, games, instruments, uniforms, music, fees, and announcements — built for marching season, with your data always exportable and self-hostable.

**Tagline:** *"Open source marching band management"*

**Core promise:** Do the daily work of a marching program beautifully, and never lose your data to a platform shutdown again.

---

## 2. Target Users

### Primary buyer / user
High school band director running a marching program of roughly 50–200 students.

### Other roles
| Role | What they do in Caesura Core |
| :--- | :--- |
| **Director** | Full access. Admin, scheduling, inventory, fees, announcements. |
| **Assistant / Section Leader** | View/edit attendance for their section, view inventory, take attendance at rehearsals. |
| **Parent / Guardian** | View their child's schedule, fees, instrument status, and announcements. |
| **Student** | View schedule, call times, uniform/music requirements, and their own instrument status. |

Parents and students are read-mostly in the MVP. The director experience comes first.

---

## 3. Positioning

| Competitor | Their position | Caesura Core's angle against them |
| :--- | :--- | :--- |
| **CutTime** | Official Charms successor, broadest feature set, quote-based pricing, sales-demo driven | Published pricing, modern mobile-first UI, one-click data export, open source |
| **Presto Assistant** | Newer, cleaner all-in-one, ~$325/yr | Open source / self-hostable, marching-band-first workflows |
| **BoosterHub** | Booster clubs, fundraising, volunteers | Not a booster tool — focused on the program itself |
| **MusicLib** | Music library only | Music is one module of a complete program system |
| **Spreadsheets** | Free, flexible, no alerts | Automatic overdue alerts, checkout history, and reporting |

**Caesura Core is not trying to out-feature CutTime on everything.** It wins on simplicity, import ease, transparency, and marching-specific workflows.

---

## 4. Goals

1. Ship a working MVP a real director can use for a preseason or fall season.
2. Make importing from Charms / CutTime CSVs faster than re-entering data by hand.
3. Make instrument and uniform loss visible before it happens (overdue alerts, checkout history).
4. Be demo-ready from day one with realistic synthetic data — directors won't share real data until they see something good.
5. Publish as open source under MIT, with a separate hosted version later.

### Non-goals (explicitly out of MVP scope)
- Drill chart / visual design software
- Double-entry accounting, concession POS, fundraising engine
- Form builder (simple event permission-slip status only)
- SMS/texting (email + in-app announcements only)
- Native iOS/Android apps (responsive web only)
- Multi-school district administration
- Online payments (manual payment recording only)

---

## 5. MVP Feature Scope

### 5.1 Dashboard
- Today's events and call times
- Overdue instruments/uniforms
- Pending repairs
- Fees outstanding
- Recent announcements
- Upcoming games / competitions

### 5.2 Students & Ensembles
- Student roster: name, grade, instrument, section, contact info
- Guardian contacts (multiple per student)
- Ensembles and sections: Woodwinds, Brass, Percussion / Front Ensemble, Colorguard, Drumline, etc.
- Ensemble membership tracked **per school year** — new year doesn't overwrite last year's history
- Filter by grade, section, instrument, fee status, instrument status

### 5.3 Events & Attendance
- Event types: Rehearsal, Game, Competition, Travel, Other
- Fields: date/time, call time, location, uniform requirement, travel notes, notes for students
- Attendance per event: Present, Tardy, Excused, Absent, No Call
- Season attendance summary by student and section

### 5.4 Inventory — Instruments, Uniforms, Props
- Equipment categories: Instrument, Uniform, Prop, Pit Equipment, Other
- Fields: name, type, serial/ID, condition, storage location, value, status
- **Checkouts as a transaction log** (not a "current holder" field): who, when, condition out, due back, condition in
- Overdue detection and alerts
- Repair tickets: reported by, issue, status, cost, return date
- Uniform condition / laundry tracking using the same system

### 5.5 Music Library
- Selections: title, composer/arranger, grade level, duration, publisher, storage location
- Parts by instrument with copy counts
- Assigned to events / setlists
- PDF attachment support (cataloging first, attachments second)

### 5.6 Fees (Simple)
- Fee categories: e.g., Instrument rental, Uniform, Competition fees, Misc.
- Per-student fee balances: Paid / Partial / Unpaid
- Manual payment recording: cash, check, etc. with date and amount

### 5.7 Announcements
- In-app announcement feed + email
- Audience filters: all students, by grade, by section, by ensemble
- Pin urgent / game-day announcements

### 5.8 Import & Export
- CSV import wizard for students, inventory, and music
- Header auto-detection for common Charms / CutTime exports
- Preview and error reporting before committing data
- One-click export of students, inventory, music, attendance, and fees as CSV

---

## 6. Tech Stack

**Backend**
- Django 5.x + Django REST Framework
- PostgreSQL
- JWT authentication (Simple JWT)
- API-first — all business logic in the API

**Frontend**
- Angular (latest stable)
- Standalone components, signals, TypeScript
- Tailwind CSS (responsive, mobile-first)

**Dev / Infra**
- Docker Compose: backend + frontend + PostgreSQL
- `seed_demo` management command for demo data
- One-command Docker reset for a clean demo state (see §7)
- GitHub Actions CI (backend tests + frontend build)
- Hosted production version kept in a **separate private repo** — the open-source repo contains the core only

---

## 7. Repository Structure (Monorepo)

A single monorepo, with backend and frontend as independent sub-projects talking only via the REST API:

```
caesura-core/
├── backend/                # Django 5 + DRF + PostgreSQL
│   ├── caesura_core_backend/    # Django project package (settings, urls)
│   ├── apps/               # students, ensembles, events, inventory, music, fees, announcements
│   └── manage.py
├── frontend/               # Angular (standalone components, signals) + Tailwind
├── docs/                   # DECISIONS.md, API notes, import/export format
├── scripts/
│   ├── reset-demo.ps1      # Windows: wipe volumes, rebuild, migrate, seed
│   └── reset-demo.sh       # Linux/macOS: same, for bash/zsh
├── docker-compose.yml
├── .github/
│   ├── workflows/ci.yml
│   └── FUNDING.yml
├── README.md
├── LICENSE                 # MIT
└── CONTRIBUTING.md
```

**On the `backend` vs `caesura_core_backend` question:** `backend/` as the top-level folder is perfectly fine and clearest for a monorepo. Inside it, use `caesura_core_backend/` for the Django project package — it's more self-documenting than a generic `config/`, and avoids import confusion if you ever have another app named `config`. So: `backend/` for humans navigating the repo, `caesura_core_backend/` for the Python/Django code.

**Why monorepo:** One README, one demo, one GitHub profile link. Atomic commits (API + UI together). Demo seed data and frontend stay in sync. One Docker Compose and one CI workflow. If an open-core paid module is added later, it can be split into a separate private repo — the core monorepo stays public.

**Demo seeding — both approaches:**
1. Django command: `python manage.py seed_demo` — for when the stack is already running.
2. One-command Docker reset: `./scripts/reset-demo.ps1` (Windows) / `./scripts/reset-demo.sh` (Linux/macOS) — tears down volumes, rebuilds, migrates, and seeds. This is the "show a director a clean demo in 60 seconds" path.

---

## 8. Data Model Sketch

```
School
  └─ SchoolYear

User (role: director | assistant | parent | student)
  └─ Student ── GuardianContact (many-to-many)
        └─ StudentEnsemble (student + ensemble + school year)
              └─ Ensemble ── Section

Event (rehearsal | performance | competition | travel)
  └─ AttendanceRecord (student + event + status)
  └─ Setlist ── MusicSelection ── MusicPart (instrument, copies, location)

EquipmentItem (instrument | uniform | prop | pit)
  └─ Checkout (transaction log: out / in, condition, due date)
  └─ RepairTicket

FeeCategory ── StudentFee ── Payment

Announcement (audience filters)
```

### Key modeling decisions
1. **Checkouts as a transaction log** — full history, overdue detection, and repair history come from the same table. A single `current_holder` field would lose all of that.
2. **StudentEnsemble per school year** — attendance and roster history survive into the next year.
3. **Inventory is category-agnostic** — instruments, uniforms, and props share one system, because the workflow (checkout, condition, due back) is identical.

---

## 9. Demo Data Plan

Built into the seed command from the start, because the demo *is* the first sales tool.

- ~140 students, grades 9–12, realistic section sizes (e.g., 22 flutes, 14 trumpets, 10 drumline, 18 guard, 12 pit)
- ~40 instruments checked out, 8 overdue, 5 pending repairs
- A fictional field show with parts, copy counts, and storage locations
- A realistic fall schedule: this Friday's game, Saturday's competition, next week's travel event
- Mixed fee statuses and a few sample announcements

All synthetic. No real student names or contact info anywhere in the repo.

---

## 10. Open Source & Business Model

- **License:** MIT — maximum adoption, easy for schools and contributors to understand
- **Repo:** Public from the first useful milestone, not after "perfection"
- **Includes:** README with screenshots and run instructions, `seed_demo`, LICENSE, CONTRIBUTING, issue templates, `.github/FUNDING.yml`
- **Hosted service (later, separate repo):** We run it, handle backups/updates/security — target $49–79/mo billed annually per school, free tier up to ~30 students
- **Services:** One-time setup/migration help, training, and support contracts for self-hosted schools
- **Paid modules (later, private):** SMS, online payments, booster/fundraising features

Donations via GitHub Sponsors are supported under MIT, but are treated as a bonus, not a funding plan.

---

## 11. Roadmap

### Phase 0 — Foundation
Repo skeleton, Docker Compose, auth, roles, school/school-year setup, `seed_demo` with first realistic dataset.

### Phase 1A — First vertical slice: Inventory checkout
The differentiator, end-to-end: `EquipmentItem`, `Checkout` (transaction log), and `RepairTicket` in Django/DRF, with a working Angular screen to check out, return, and see overdue items. Only the minimal prerequisites are built first — school/school year, auth, and a bare-bones Student record (name, grade, instrument) so a checkout has someone to attach to. Full students/ensembles UI comes after.

### Phase 1B — MVP (the demo that wins directors)
Dashboard, students/ensembles, events & attendance, music library, fees, announcements, import/export.

### Phase 2 — Pilot
Show to 3–5 directors with synthetic demo data. Take feedback. Offer one pilot school to import a real roster (with permission). Fix what breaks in preseason.

### Phase 3 — Hardening & Public Launch
Tests, CI, docs, README polish, hosted demo deployment, publish v1.0.

### Phase 4 — Extensions (post-MVP)
Email notifications for overdue items, payment integration, SMS, form builder, multi-school support.

---

## 12. Success Criteria

- A director can import a sample Charms-style CSV in under 10 minutes.
- A director can see every overdue instrument and pending repair from the dashboard in under 30 seconds.
- The demo loads with realistic data in a single command.
- One real director uses a pilot build for at least two weeks during preseason/fall season.
- Everything can be exported in one click — no lock-in, ever.

---

## 13. Risks & Open Questions

| Risk | Mitigation |
| :--- | :--- |
| Scope creep toward a full Charms clone | Non-goals list above; ship MVP first |
| Angular learning curve | Stick to standalone components + signals; no NgRx in MVP |
| Nobody contributes to the open-source repo | Fine — MIT still works for resume + hosted business |
| Trademark / domain conflicts with the name "Caesura Core" | Check domain/trademark availability before public launch |
| School procurement takes 6–12 months | Free/self-hosted pilot gets usage before anyone signs a contract |

**Decisions locked in:**
- ✅ Name: **Caesura Core** (Caesura is the umbrella; Core is this dashboard)
- ✅ Tagline: *"Open source marching band management"*
- ✅ Logo: deferred — code first
- ✅ Repo layout: **monorepo** — top-level `backend/` + `frontend/`, Django package `caesura_core_backend/`
- ✅ Demo seeding: **both** — `seed_demo` management command + one-command Docker reset scripts
- ✅ First feature after skeleton: **inventory checkout** (with only minimal student/auth prerequisites)
