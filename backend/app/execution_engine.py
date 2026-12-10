from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .agents import GeminiProvider, run_agent
from .config import get_settings
from .database import SessionLocal
from .models import Execution, ExecutionStep, User, Workflow
from .projects import record_activity
from .schemas import AgentType, ExecutionRequest
from .workflow_graph import topological_node_ids


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _run_node(
    node: Any,
    context: str,
    provider: GeminiProvider | None,
    attempts_limit: int,
) -> tuple[str | None, int, str | None]:
    if node.kind == "trigger":
        return context, 0, None
    if node.kind == "note":
        note = node.config.get("content", node.config.get("text", node.label))
        return (note if isinstance(note, str) else node.label), 0, None
    if node.kind == "output":
        return context, 0, None
    if provider is None:
        return (
            None,
            0,
            "AI features are unavailable: configure GEMINI_API_KEY on the backend.",
        )

    configured_type: Any = node.config.get("agent_type", "analysis")
    supported_types = {
        "research",
        "coding",
        "planning",
        "analysis",
        "documentation",
        "testing",
    }
    if not isinstance(configured_type, str) or configured_type not in supported_types:
        return None, 0, f"Unsupported agent type on workflow node '{node.label}'."
    task = node.config.get("task", node.config.get("instructions", node.label))
    task_text = task if isinstance(task, str) and task.strip() else node.label
    last_error = "Agent execution did not complete."
    for attempt in range(1, attempts_limit + 1):
        try:
            output = await run_agent(provider, configured_type, task_text, context)
            return output, attempt, None
        except HTTPException as error:
            last_error = str(error.detail)
    return None, attempts_limit, last_error


async def execute_workflow(
    db: Session,
    workflow: Workflow,
    user: User,
    payload: ExecutionRequest,
    provider: GeminiProvider | None,
    execution: Execution,
) -> Execution:
    nodes = list(workflow.nodes)
    node_by_id = {node.id: node for node in nodes}
    edges = [(edge.source_node_id, edge.target_node_id) for edge in workflow.edges]
    try:
        ordered_ids = topological_node_ids(list(node_by_id), edges)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

    incoming: dict[str, list[str]] = {node_id: [] for node_id in node_by_id}
    for source, target in edges:
        incoming[target].append(source)

    step_by_node = {step.node_id: step for step in execution.steps if step.node_id}
    execution.status = "running"
    execution.started_at = _now()
    execution.error = None
    db.commit()

    outputs: dict[str, str] = {}
    failed_nodes: set[str] = set()
    blocked_nodes: set[str] = set()
    remaining = set(ordered_ids)
    attempts_limit = max(1, get_settings().execution_max_attempts)

    while remaining:
        ready = [
            node_id
            for node_id in ordered_ids
            if node_id in remaining
            and all(parent not in remaining for parent in incoming[node_id])
        ]
        if not ready:
            raise HTTPException(status_code=422, detail="Workflow connections cannot contain a cycle")

        runnable = []
        for node_id in ready:
            node = node_by_id[node_id]
            step = step_by_node.get(node_id)
            if step is None:
                step = ExecutionStep(
                    execution_id=execution.id,
                    node_id=node.id,
                    node_label=node.label,
                    agent_type=str(node.config.get("agent_type", node.kind)),
                    status="pending",
                    input={},
                )
                db.add(step)
                step_by_node[node_id] = step
            step.started_at = _now()
            step.input = {
                "text": "\n\n".join(
                    outputs[parent] for parent in incoming[node_id] if parent in outputs
                )
                or payload.input
            }
            if any(parent in failed_nodes or parent in blocked_nodes for parent in incoming[node_id]):
                step.status = "blocked"
                step.error = "A prerequisite workflow step did not complete."
                step.log = "Step blocked by a failed prerequisite."
                step.completed_at = _now()
                blocked_nodes.add(node_id)
                remaining.remove(node_id)
            else:
                step.status = "running"
                runnable.append((node_id, node, step, step.input["text"]))
        db.commit()

        results = await asyncio.gather(
            *(
                _run_node(node, context, provider, attempts_limit)
                for _, node, _, context in runnable
            )
        )
        for (node_id, node, step, _), (output, attempts, error) in zip(runnable, results):
            step.attempts = attempts
            step.completed_at = _now()
            if error is not None:
                step.status = "failed"
                step.error = error
                step.log = f"Step failed after {attempts} attempt(s)."
                failed_nodes.add(node_id)
            else:
                step.status = "completed"
                step.result = {"output": output or ""}
                step.log = f"Step completed in {attempts} attempt(s)." if attempts else "Step completed."
                outputs[node_id] = output or ""
            remaining.remove(node_id)
        db.commit()

    terminal_ids = [
        node_id for node_id in ordered_ids if not any(source == node_id for source, _ in edges)
    ]
    output_ids = [
        node_id for node_id in terminal_ids if node_by_id[node_id].kind == "output"
    ] or terminal_ids
    execution.status = "failed" if failed_nodes or blocked_nodes else "completed"
    execution.error = (
        "; ".join(
            step.error
            for step in step_by_node.values()
            if step.status == "failed" and step.error
        )
        or None
    )
    execution.result = {
        "output": "\n\n".join(outputs[node_id] for node_id in output_ids if node_id in outputs),
        "nodes": outputs,
    }
    execution.completed_at = _now()
    record_activity(
        db,
        execution.project_id,
        user.id,
        f"execution.{execution.status}",
        f"Workflow {workflow.name} {execution.status}",
    )
    db.commit()
    db.refresh(execution)
    return db.scalar(
        select(Execution)
        .options(selectinload(Execution.steps))
        .where(Execution.id == execution.id)
    ) or execution


async def run_queued_execution(
    execution_id: str,
    user_id: str,
    input_text: str,
    provider: GeminiProvider | None,
) -> None:
    db = SessionLocal()
    try:
        execution = db.scalar(
            select(Execution)
            .options(selectinload(Execution.steps))
            .where(Execution.id == execution_id)
        )
        if execution is None:
            return
        workflow = db.scalar(
            select(Workflow)
            .options(selectinload(Workflow.nodes), selectinload(Workflow.edges))
            .where(Workflow.id == execution.workflow_id)
        )
        user = db.get(User, user_id)
        if workflow is None or user is None:
            execution.status = "failed"
            execution.error = "The workflow or its owner is no longer available."
            execution.completed_at = _now()
            db.commit()
            return
        await execute_workflow(
            db,
            workflow,
            user,
            ExecutionRequest(input=input_text),
            provider,
            execution,
        )
    finally:
        db.close()
