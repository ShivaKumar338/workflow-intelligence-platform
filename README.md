# FlowIntel — AI Workflow Intelligence Platform

Enterprise-style monorepo: **Next.js** (App Router) + **FastAPI** + **PostgreSQL** + **Redis/Celery** + **Gemini** + **Resend**.

## Features (MVP → production path)


| Area          | What ships                                                                                   |
| ------------- | -------------------------------------------------------------------------------------------- |
| **Auth**      | JWT (`/api/v1/auth/`*), roles: `admin`, `manager`, `employee`                                |
| **AI**        | Gemini requirement analysis, task extraction, mini PRD, workflow stages (mock if no API key) |
| **Teams**     | Skill-matrix matching, ranked squads, one-click assign + task routing                        |
| **DAG**       | SQLAlchemy-backed stages + edges, dependency locks, approve / reject / submit APIs           |
| **Real-time** | WebSocket `/ws/projects/{id}?token=JWT` + broadcast on updates                               |
| **Email**     | Celery task + Resend (skipped if no API key; sync `.run` fallback)                           |
| **Analytics** | Manager dashboard + employee self stats                                                      |


## Repo layout

- `frontend/` — Next.js UI (React Flow DAG, Framer Motion, TanStack Query, Zustand).
- `backend/` — FastAPI, SQLAlchemy async, Celery workers.
- `docker-compose.yml` — PostgreSQL + Redis for local dev.

## Quick start

### 1. Database & Redis

From the **repository root**:

```bash
docker compose up -d
```

Postgres is exposed on **host port `5433`** so it does not collide with a separate PostgreSQL install on Windows that often already uses **5432**. `backend/.env` uses **`WI_DB_ASYNC` / `WI_DB_SYNC`** (not `DATABASE_URL`) so a machine-wide **`DATABASE_URL`** pointing at `localhost:5432` cannot override this app.

If you see **`FATAL: role "workflow" does not exist`**, the app reached a Postgres instance that was never seeded with the `workflow` user—almost always **port 5432**. Ensure **`WI_DB_*`** use **`127.0.0.1:5433`**, run **`docker compose up -d`** from the repo root, and remove any old **`DATABASE_URL`** lines from `backend/.env`.

### 2. Backend

```bash
cd backend
cp .env.example .env
# Set GEMINI_API_KEY, RESEND_API_KEY for full AI/email; optional for mock analysis.
pip install -r requirements.txt
python -m scripts.seed   # creates tables (if missing) then inserts demo users
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Celery worker (optional, for async email):

```bash
cd backend
celery -A app.workers.celery_app worker -l info
```

### 3. Frontend

```bash
cd frontend
echo NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 > .env.local
npm install
npm run dev
```

Open `http://localhost:3000` → redirects to `/dashboard` (login if no session).

### Troubleshooting: `relation "users" does not exist`

PostgreSQL has no tables yet. From **`backend/`** run:

```bash
python -m scripts.seed
```

The seed script now runs **`CREATE TABLE`** for all ORM models before inserting rows. You can also create an empty schema only:

```bash
python -c "from app.db.sync_session import create_all_tables_sync; create_all_tables_sync(); print('ok')"
```

Ensure **`WI_DB_ASYNC` / `WI_DB_SYNC`** in `backend/.env` point at the same database the API uses (default Docker: **`127.0.0.1:5433`**).

**Demo logins** (after `python -m scripts.seed`):


| Role     | Email                                             | Password       |
| -------- | ------------------------------------------------- | -------------- |
| Admin    | [admin@example.com](mailto:admin@example.com)     | Admin12345!    |
| Manager  | [manager@example.com](mailto:manager@example.com) | Manager12345!  |
| Employee | Use any `*@workforce.demo` from seed (see `scripts/seed.py`) | Employee12345! |


Workforce seed creates **18** skill-matrix profiles (ML, DL, React, FastAPI, etc.). Re-run is idempotent (skips existing emails).

## Deployment notes

- **Frontend:** Vercel — set `NEXT_PUBLIC_API_URL` to your API origin.
- **Backend:** Railway / Render — set **`WI_DB_ASYNC`** (`postgresql+asyncpg://…`) and **`WI_DB_SYNC`** (`postgresql+psycopg2://…` for Celery). Do not rely on a generic `DATABASE_URL` unless you rename fields again; many PCs already define `DATABASE_URL` for another Postgres on `:5432`.
- **DB:** Neon — paste connection strings into env vars.
- **Secrets:** Never commit `.env`; use platform secret managers.

## API highlights

- `POST /api/v1/projects/from-requirements` — multipart `requirements_notes` + optional `file` (pdf/docx/txt).
- `GET /api/v1/projects/{id}/workflow-graph` — nodes/edges for React Flow.
- `GET /api/v1/projects/{id}/team-suggestions` — AI-ranked teams.
- `POST /api/v1/projects/{id}/teams/select` — body `{ "team_rank": 1 }`.
- `GET /api/v1/employees?search=` — roster + workload + skills (manager/admin).
- `GET /api/v1/search?q=` — global search (projects, tasks, people).
- `GET /api/v1/notifications` — in-app PRD alerts; `GET /api/v1/notifications/unread-count`.
- `POST /api/v1/projects/{id}/tasks` — manual task (JSON body).
- `POST /api/v1/projects/{id}/send-project-clarity` — Resend email with PRD + task list (`user_ids` empty = all team members).
- `POST /api/v1/workflow/projects/{id}/stages/{stageId}/{start|submit|approve|reject}`.

## Roadmap (hardening)

- Alembic migrations (replace `create_all` in prod).
- Stricter RBAC per route + audit log.
- SlowAPI / gateway rate limits on `login`.
- S3-backed uploads + virus scan.
- Richer DAG builder (parallel branches from AI graph, not only linear edges).

## License

Proprietary / your org — replace as needed.