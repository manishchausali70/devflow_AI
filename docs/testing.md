# Testing strategy

## Backend

Run `python -m pytest backend/tests -q`. The suite covers auth and session behavior, project/workflow ownership, graph validation, agent/provider behavior, orchestration dependencies and failures, workflow execution/retries/history, document extraction/retrieval/access, and analytics. Tests use isolated database state and fake agent providers; they do not call Gemini.

Run `python -m alembic check` to compare ORM metadata with the migration head. Use a disposable PostgreSQL database for deployment-dialect verification; SQLite tests alone do not prove hosted PostgreSQL behavior.

## Frontend

Run:

```bash
npm run lint
npx tsc --noEmit
npm run build
```

These validate ESLint rules, TypeScript correctness, and production compilation. The repository does not currently include automated browser E2E tests.

## Dependency checks and manual smoke

Run `npm audit --omit=dev` for frontend production dependencies. For a local smoke test, start the API and frontend, verify `/health`, register/sign in, create a project and workflow, run a workflow with a configured provider, and inspect its run record. Without `GEMINI_API_KEY`, verify the UI reports the provider configuration error rather than showing fabricated output.

## Limits

No live Gemini integration test, PostgreSQL service integration test, load test, or cross-browser E2E suite is part of the current automated test run. Run those checks in the target deployment environment before production use.
