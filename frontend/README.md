# Caesura Core frontend

Angular 19 (standalone components, signals) + Tailwind CSS. Requires Node 20+.

```bash
cd frontend
npm install
npm start          # dev server on http://localhost:4200, /api proxied to :8000
npm run build     # production build
```

In Docker, `docker-compose.yml` builds this into an nginx image serving the
production bundle and proxying `/api/` to the backend service.

Verified: `npm install && npm run build` produces a clean production bundle.
A `package-lock.json` is now committed, so Docker and CI can switch from
`npm install` to `npm ci` at any point (see `frontend/Dockerfile` and
`.github/workflows/ci.yml`).
