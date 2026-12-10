# Deployment guide

## Recommended topology

- **Frontend:** Vercel project rooted at the repository root, using the Next.js framework preset.
- **API:** Docker web service built from the root [Dockerfile](../Dockerfile).
- **Database:** Managed PostgreSQL with backups enabled.
- **Document storage:** Persistent mounted storage at the configured `UPLOAD_DIR`, or replace the current local-file storage with private object storage before using ephemeral/container-scaled hosts.

Use a custom domain with frontend and API on the same registrable domain (for example, `app.example.com` and `api.example.com`). The auth cookie is `SameSite=Lax`; unrelated default hosting domains can be cross-site and prevent browser cookies from being sent. CORS `FRONTEND_ORIGIN` must exactly match the browser origin, including scheme.

## API service configuration

Set these server-side environment variables:

```text
APP_ENV=production
JWT_SECRET=<at least 32 random characters>
DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<database>?sslmode=require
FRONTEND_ORIGIN=https://app.example.com
GEMINI_API_KEY=<provider key, if agent generation is enabled>
GEMINI_MODEL=gemini-2.5-flash
UPLOAD_DIR=/srv/devflow/backend/uploads
```

The backend also normalizes hosted `postgresql://` and `postgres://` URLs to psycopg 3. Keep secrets in the hosting provider's secret manager; never put them in the frontend or commit them. Production startup rejects the development JWT placeholder and secrets shorter than 32 characters.

The container applies Alembic migrations before starting Uvicorn. Ensure the database is reachable and backups are configured before rollout. The health endpoint is `/health`; configure the platform's health check to use it. If deploying without Docker, install `requirements.txt`, run `python -m alembic upgrade head`, then launch `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` from the repository root.

## Frontend configuration

Set the Vercel environment variable:

```text
NEXT_PUBLIC_API_URL=https://api.example.com/api/v1
```

Rebuild/redeploy after setting it. Set the API's `FRONTEND_ORIGIN` to the exact deployed frontend URL. Keep the frontend and API HTTPS in production.

## Storage, reliability, and operations

The API stores uploads on local disk. Attach a persistent volume at `UPLOAD_DIR` and ensure only the API can read/write it. A horizontally scaled or ephemeral deployment needs private object storage and a migration of stored file references before scaling.

Workflow background tasks execute in the API process and can be lost on restart; replicas do not share an execution queue. This MVP is not a durable production workflow service. Before important workloads, use a durable queue/worker and add stale-run recovery, resource limits, rate limiting, structured logs, metrics/alerts, and tested backup/restore procedures.

Use a supported Python runtime (3.11+ recommended), review database migrations before applying them, and run backend tests, migration checks, frontend lint/type/build, and dependency audits before release.
