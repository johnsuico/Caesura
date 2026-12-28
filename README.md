# Caesura

**Open source marching band management.** One place for students, rehearsals, games, instruments, uniforms, music, fees, and announcements — built for marching season, with your data always exportable and self-hostable.

> Status: **Phase 1B Slice 5 — Announcements** on top of Slices 1–4 (students/ensembles, events & attendance, fees, music library). In-app feed with audience filters (all/grade/section/ensemble), pinning, and scheduled/expired windows; email deferred. See [`SPEC.md`](SPEC.md) for the full product spec.

## Quick start (Docker)

```bash
docker compose up -d --build
docker compose exec backend python manage.py seed_demo
```

Frontend: http://localhost:4200 · Backend API: http://localhost:8000/api/ · Health: http://localhost:8000/api/health/

Demo accounts (all password: `caesura-demo`):

| Username | Role |
|---|---|
| `director` | Director |
| `assistant` | Assistant / section leader |
| `parent` | Parent / guardian |
| `student` | Student |

One-command clean demo (wipe volumes, rebuild, migrate, seed):

```bash
./scripts/reset-demo.sh        # Linux/macOS
./scripts/reset-demo.ps1       # Windows
```

## Backend-only development

```bash
python -m venv .venv
.venv\Scripts\pip install -r backend/requirements.txt   # Windows; .venv/bin/pip on POSIX
cd backend
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Defaults to SQLite; set `DB_ENGINE=postgres` (see `.env.example`) for PostgreSQL.

## Frontend development

```bash
cd frontend
npm install
npm start    # http://localhost:4200, /api proxied to the backend
```

## Tests

```bash
cd backend && python manage.py test   # 75 tests covering auth, schools, students, ensembles, events, fees, inventory, music, announcements
```

## Project layout

```
backend/     Django 5 + DRF (API-first), PostgreSQL in Docker, SQLite locally
  apps/     accounts, schools, students, inventory, ensembles, events, fees, music, announcements
frontend/    Angular 19 (standalone + signals) + Tailwind CSS (login, inventory checkout, students & ensembles, events & attendance, fees, music library, announcements screens)
scripts/     One-command demo reset (PowerShell + bash)
docs/        DECISIONS.md, API.md
```

## License

MIT — see [`LICENSE`](LICENSE).
