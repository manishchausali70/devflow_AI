# API reference

The canonical interactive OpenAPI specification is served at `/docs` (Swagger UI) and `/openapi.json`. The API base path is `/api/v1`, except `/health`. Authenticated endpoints require the HttpOnly session cookie created by login or registration. Requests from the frontend must use credentials.

## Authentication

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register` | Create an account and establish a session |
| `POST` | `/auth/login` | Authenticate and establish a session |
| `POST` | `/auth/logout` | Clear the session cookie |
| `GET` | `/auth/me` | Read the current user |
| `PATCH` | `/auth/me` | Update the current user's profile |

## Projects and activity

| Method | Path | Purpose |
| --- | --- | --- |
| `GET`, `POST` | `/projects` | List or create owned projects |
| `GET`, `PATCH`, `DELETE` | `/projects/{project_id}` | Read, update, or delete an owned project |
| `GET` | `/projects/activity/recent` | Read recent activity across owned projects |
| `GET` | `/projects/{project_id}/activity` | Read activity for an owned project |

## Workflows, agents, and runs

| Method | Path | Purpose |
| --- | --- | --- |
| `GET`, `POST` | `/projects/{project_id}/workflows` | List or create project workflows |
| `GET`, `PUT` | `/workflows/{workflow_id}` | Read or replace a workflow graph |
| `GET` | `/agents` | List available specialist agents |
| `POST` | `/agents/{agent_type}/run` | Run one specialist agent |
| `POST` | `/orchestrator/plan` | Create a dependency-aware plan |
| `POST` | `/orchestrator/run` | Execute a planned set of agent tasks |
| `POST` | `/workflows/{workflow_id}/execute` | Queue a workflow and return `202 Accepted` |
| `GET` | `/executions/recent` | List recent owned runs |
| `GET` | `/executions/{execution_id}` | Read one owned run and its steps |
| `GET` | `/projects/{project_id}/executions` | List project runs |
| `GET` | `/analytics/overview` | Read account-level analytics |
| `GET` | `/projects/{project_id}/analytics` | Read project-level analytics |

## Documents and knowledge

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/projects/{project_id}/documents` | Upload a supported document |
| `GET` | `/projects/{project_id}/documents` | List project documents |
| `GET` | `/documents/{document_id}` | Read extracted document content and metadata |
| `GET` | `/documents/{document_id}/download` | Download the original file |
| `GET` | `/projects/{project_id}/knowledge/search?q=...` | Search extracted text |
| `POST` | `/projects/{project_id}/knowledge/ask` | Ask a question grounded in matching excerpts |
| `POST` | `/documents/{document_id}/summary` | Request a document summary |

Uploaded file limits and accepted formats are documented in the [user manual](user-manual.md). Responses, request fields, status codes, and validation errors are fully described by the generated OpenAPI schema.
