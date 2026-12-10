# System architecture

## Runtime components

- **Web:** Next.js App Router, React, TypeScript, Tailwind CSS, React Flow, and Framer Motion. The browser calls the versioned API using `NEXT_PUBLIC_API_URL` and credentialed requests.
- **API:** FastAPI serves `/api/v1` routes, validates input/output with Pydantic, applies ownership checks, and manages SQLAlchemy sessions.
- **Persistence:** SQLAlchemy models and Alembic migrations support local SQLite and deployed PostgreSQL.
- **Agent provider:** specialist agents use a provider protocol; the configured implementation calls Gemini. Automated tests inject fakes.
- **Knowledge:** PDFs and text-like files are validated, extracted, stored under a private upload directory, and searched lexically from persisted extracted text.
- **Execution:** a DAG runner schedules eligible nodes concurrently, persists step state, retries failures up to the configured attempt count, and blocks dependent nodes when prerequisites fail.

## Request/data flow

1. The browser submits a credentialed request to the API.
2. The API verifies the HttpOnly JWT cookie, resolves the user, and checks ownership for project resources.
3. Validated data is read or written through SQLAlchemy; mutations may add project activity.
4. Agent calls pass an explicit task and context to the configured provider.
5. Workflow execution persists a queued record and returns `202`; FastAPI background processing updates execution and step records for subsequent polling.

## Boundaries and trust

User-owned project records and uploaded documents are private. Document excerpts are treated as untrusted content by agent instructions. Provider keys are server-side environment configuration and are never sent to the browser. The API CORS policy accepts only the configured frontend origin.

## Deployment topology

Deploy the Next.js frontend and the API separately, with PostgreSQL and persistent upload storage. Use same-site custom domains for frontend/API cookie interoperability. The API container is defined by the root [Dockerfile](../Dockerfile); it applies migrations at startup. See [Deployment](deployment.md) for configuration and caveats.
