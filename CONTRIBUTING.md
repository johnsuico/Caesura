# Contributing to Caesura Core

Thanks for your interest! Caesura Core is open source under the MIT License.

## Getting set up

```bash
git clone https://github.com/<your-org>/caesura-core.git
cd caesura-core
docker compose up -d --build
./scripts/reset-demo.sh   # or scripts/reset-demo.ps1 on Windows
```

Backend-only development:

```bash
python -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend && python manage.py migrate && python manage.py runserver
```

## Ground rules

- **Backend tests must pass:** `cd backend && python manage.py test`
- Keep business logic in the API (DRF). The frontend is a thin client over the REST API.
- Synthetic demo data only. Never commit real student names, emails, or phone numbers.
- One feature at a time; small PRs with a clear description of what changed and how you tested it.

## Code style

- Python: ruff (`ruff check backend/`, `ruff format backend/`).
- Frontend: Angular standalone components + signals. No NgRx in the MVP.

## Reporting bugs

Open a GitHub issue with steps to reproduce, expected vs. actual behavior, and your
environment (OS, Docker version, `docker compose ps` output).
