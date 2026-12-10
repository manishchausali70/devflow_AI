# Software requirements specification

## Product boundary

DevFlow AI is a browser-based application backed by a versioned FastAPI service. The frontend is Next.js/React and the backend persists account, project, workflow, execution, document, and activity data in SQLite or PostgreSQL.

## Functional requirements

1. A visitor can register, sign in/out, and read/update their own profile.
2. An authenticated user can create, read, update, and delete owned projects.
3. A project can contain workflows with positioned/configured nodes and directed edges.
4. The editor can validate and persist workflow graphs and submit a workflow run.
5. A user can invoke specialist agents individually or submit dependent tasks to the orchestrator.
6. Runs expose queued/running/terminal status, step results, logs, errors, and outputs.
7. A user can upload supported project documents, list/read/download them, search extracted content, and request a summary or grounded answer.
8. Analytics report project/workflow/document/run totals, run statuses, success rate, and average duration.
9. All project-scoped data and operations are limited to the owning account.

## Non-functional requirements

- Authentication credentials are stored as password hashes; browser sessions use HttpOnly cookies.
- Production must use a strong JWT secret, HTTPS, a narrowly configured frontend origin, and a managed PostgreSQL database.
- Uploaded files are restricted by type and size and are not served from a public static directory.
- API input/output is validated through Pydantic schemas and documented by OpenAPI.
- Automated checks cover core API behavior and frontend lint/type/build.

## Known limitations and exclusions

There are no organizations, invitations, shared project permissions, billing, provider-independent model routing, durable execution queue, semantic/vector retrieval, or automated deployment pipeline. In-process background tasks can be lost when the API process restarts. These are future work rather than current guarantees.
