# DevFlow AI

DevFlow AI is a project workspace for building and running AI-assisted workflows. It combines project management, a visual workflow editor, specialist agents, document knowledge, execution monitoring, and analytics.

## Features

- Email/password authentication with hashed passwords and HttpOnly JWT cookies
- Project CRUD, activity history, and per-user data isolation
- Visual workflow canvas with configurable agent nodes, graph validation, save, undo/redo, and execution
- Research, coding, planning, analysis, documentation, and testing agents
- Optional Gemini provider integration (`GEMINI_API_KEY`)
- Parallel agent orchestration with dependency-aware planning
- Workflow execution history, retries, step logs, outputs, and analytics
- Private PDF, TXT, and Markdown upload, search, Q&A, and summaries

## Requirements

- Node.js 20.9 or newer (Node 22 LTS recommended)
- Python 3.11 or newer (the current development environment used Python 3.9; use a supported modern runtime for new installs)
- npm
- SQLite for local development, or PostgreSQL for shared/deployed environments

## Local setup

From the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m alembic upgrade head
```

Set `JWT_SECRET` in `.env` to a random secret of at least 32 characters. To enable Gemini-backed agent calls, set `GEMINI_API_KEY`; without it, agent requests report a clear configuration error. SQLite is the default and stores `devflow.db` in the working directory.

In one terminal, start the API from the repository root:

```bash
source .venv/bin/activate
uvicorn backend.app.main:app --reload --port 8000
```

In another terminal:

```bash
npm ci
npm run dev
```

Open <http://localhost:3000>. API health and interactive API documentation are at <http://localhost:8000/health> and <http://localhost:8000/docs>.

## Environment

| Variable | Purpose | Local default |
| --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Frontend API base URL | `http://localhost:8000/api/v1` |
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./devflow.db` |
| `JWT_SECRET` | JWT signing secret | Development placeholder; replace it |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Login session lifetime | `60` |
| `FRONTEND_ORIGIN` | Exact allowed browser origin | `http://localhost:3000` |
| `GEMINI_API_KEY` | Enables Gemini agent calls | Unset |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `EXECUTION_MAX_ATTEMPTS` | Maximum attempts for a workflow step | `2` |
| `UPLOAD_DIR` | Private document storage directory | `./uploads` |
| `APP_ENV` | Environment mode; production validates the JWT secret | `development` |

Use `postgresql+psycopg://...` or the hosted-provider `postgresql://...`/`postgres://...` URL form for PostgreSQL. The backend normalizes the latter forms to the installed psycopg 3 driver.

## Tests and checks

```bash
# Backend tests
source .venv/bin/activate
python -m pytest backend/tests -q

# Database migration drift check (requires local dependencies)
python -m alembic check

# Frontend
npm run lint
npx tsc --noEmit
npm run build

# Production dependency audit
npm audit --omit=dev
```

See [Testing](docs/testing.md) for what is covered and [Deployment](docs/deployment.md) for production setup and operational limitations.

## Deployment

The frontend is suitable for Vercel. The API can run as a Docker web service with PostgreSQL; [Dockerfile](Dockerfile) runs Alembic migrations before starting the API. Review [Deployment](docs/deployment.md) before deploying, especially the cookie domain, persistent upload storage, secret, and execution durability requirements.

Workflow executions currently run as FastAPI in-process background tasks. This is appropriate for the MVP but not durable across restarts or horizontally scaled workers; use a persistent job queue/worker before relying on production workloads.

## Documentation

- [Proposal](docs/project-proposal.md)
- [Requirements](docs/srs.md)
- [Architecture](docs/system-architecture.md)
- [Database design](docs/database-design.md)
- [API reference](docs/api.md)
- [Agent and orchestration design](docs/agent-architecture.md)
- [Workflow execution design](docs/workflow-execution.md)
- [Roadmap](docs/development-roadmap.md)
- [Testing strategy](docs/testing.md)
- [User manual](docs/user-manual.md)
- [Deployment guide](docs/deployment.md)
