# Workflow execution design

## Graph model

A workflow consists of nodes with an agent type, task/configuration, and canvas position, plus directed edges that express dependencies. The API validates references and graph structure before persistence. The editor provides graph configuration, save, undo/redo, and run controls.

## Run lifecycle

1. An authenticated owner submits an execution request.
2. The API validates workflow ownership and node presence, stores an execution and queued steps, and returns HTTP `202`.
3. FastAPI's in-process background task marks the run active and repeatedly selects steps whose prerequisites succeeded.
4. Independent eligible nodes run concurrently; each step persists its status, attempts, logs, error, and output.
5. Transient step failures are retried up to `EXECUTION_MAX_ATTEMPTS`. Dependents of failed nodes are blocked.
6. The execution reaches a terminal success, partial/failure, or blocked state, and exposes aggregate output.

The dashboard/editor polls the execution endpoint to show progress, logs, errors, and outputs. Analytics aggregate persisted execution records and durations.

## Reliability boundary

The task is not durably queued: a process restart can interrupt a run, and multiple API replicas do not coordinate in-process tasks. For production workloads, move scheduling and execution to a durable worker system (for example Celery with Redis/RabbitMQ or a managed workflow/job platform), add idempotent claims/leases and stale-run recovery, and retain the database as the source of truth. This is not currently implemented.
