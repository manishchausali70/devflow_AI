# Development roadmap

This roadmap records the implemented MVP and follow-on work; it is not a promise of delivery dates.

## MVP delivery

1. Foundation and responsive application shell
2. Relational data model and migration workflow
3. Account registration, login, and profile endpoints
4. Dashboard, project CRUD, and activity
5. Visual workflow editor and graph persistence
6. Specialist agent definitions and provider interface
7. Dependency-aware orchestration
8. Workflow execution, retries, and run monitoring
9. Document ingestion, lexical retrieval, and grounded Q&A
10. Analytics overview and project analytics
11. Testing and operational visibility foundations
12. Project, API, user, testing, and deployment documentation

The features above are implemented in this repository. Their limitations are described in the architecture and deployment references.

## Recommended next increments

- Durable queue/worker execution, recovery, idempotency, and concurrency controls
- Team accounts, invitations, role-based access, and collaborative projects
- Stronger document retrieval (chunking, semantic search, citations, deletion lifecycle)
- Provider abstraction improvements, streaming, usage/cost budgets, and model selection
- Rate limiting, security headers, structured logging, metrics, and alerting
- Automated browser-level end-to-end testing and continuous integration
- Backup/restore procedures and retention controls
