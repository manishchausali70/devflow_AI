from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .agents import GeminiProvider, get_optional_provider
from .auth import get_current_user
from .database import get_db
from .execution_engine import run_queued_execution
from .models import Document, Execution, ExecutionStep, Project, User, Workflow
from .ownership import get_owned_project
from .projects import record_activity
from .schemas import AnalyticsRead, ExecutionRead, ExecutionRequest
from .workflows import _owned_workflow

router = APIRouter(tags=["executions"])


def _queue_execution(
    db: Session,
    workflow: Workflow,
    user: User,
    payload: ExecutionRequest,
) -> Execution:
    execution = Execution(
        project_id=workflow.project_id,
        workflow_id=workflow.id,
        status="queued",
        input={"text": payload.input},
    )
    db.add(execution)
    db.flush()
    db.add_all(
        ExecutionStep(
            execution_id=execution.id,
            node_id=node.id,
            node_label=node.label,
            agent_type=str(node.config.get("agent_type", node.kind)),
            status="queued",
            input={},
            attempts=0,
        )
        for node in workflow.nodes
    )
    record_activity(
        db,
        workflow.project_id,
        user.id,
        "execution.queued",
        f"Queued workflow {workflow.name}",
    )
    db.commit()
    return db.scalar(
        select(Execution)
        .options(selectinload(Execution.steps))
        .where(Execution.id == execution.id)
    ) or execution


@router.post(
    "/workflows/{workflow_id}/execute",
    response_model=ExecutionRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def run_workflow(
    workflow_id: str,
    payload: ExecutionRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: Optional[GeminiProvider] = Depends(get_optional_provider),
) -> Execution:
    workflow = _owned_workflow(db, workflow_id, user.id)
    if not workflow.nodes:
        raise HTTPException(status_code=422, detail="Add at least one node before running this workflow")
    execution = _queue_execution(db, workflow, user, payload)
    background_tasks.add_task(
        run_queued_execution, execution.id, user.id, payload.input, provider
    )
    return execution


@router.get("/projects/{project_id}/executions", response_model=list[ExecutionRead])
def list_project_executions(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Execution]:
    get_owned_project(db, project_id, user.id)
    return list(
        db.scalars(
            select(Execution)
            .options(selectinload(Execution.steps))
            .where(Execution.project_id == project_id)
            .order_by(Execution.created_at.desc())
            .limit(50)
        ).all()
    )


@router.get("/executions/recent", response_model=list[ExecutionRead])
def list_recent_executions(
    limit: int = Query(default=10, ge=1, le=50),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Execution]:
    return list(
        db.scalars(
            select(Execution)
            .join(Project, Project.id == Execution.project_id)
            .options(selectinload(Execution.steps))
            .where(Project.owner_id == user.id)
            .order_by(Execution.created_at.desc())
            .limit(limit)
        ).all()
    )


@router.get("/analytics/overview", response_model=AnalyticsRead)
def read_analytics(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> AnalyticsRead:
    owned_projects = select(Project.id).where(Project.owner_id == user.id)
    project_count = db.scalar(select(func.count()).select_from(Project).where(Project.owner_id == user.id)) or 0
    workflow_count = db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.project_id.in_(owned_projects))
    ) or 0
    document_count = db.scalar(
        select(func.count()).select_from(Document).where(Document.project_id.in_(owned_projects))
    ) or 0
    executions = list(
        db.scalars(
            select(Execution)
            .where(Execution.project_id.in_(owned_projects))
            .order_by(Execution.created_at.desc())
        ).all()
    )
    completed = [execution for execution in executions if execution.status == "completed"]
    durations = [
        (execution.completed_at - execution.started_at).total_seconds()
        for execution in completed
        if execution.started_at is not None and execution.completed_at is not None
    ]
    return AnalyticsRead(
        project_count=project_count,
        workflow_count=workflow_count,
        document_count=document_count,
        total_runs=len(executions),
        completed_runs=len(completed),
        failed_runs=sum(execution.status == "failed" for execution in executions),
        queued_runs=sum(execution.status in {"pending", "queued"} for execution in executions),
        running_runs=sum(execution.status == "running" for execution in executions),
        success_rate=(len(completed) / len(executions) * 100) if executions else None,
        average_duration_seconds=sum(durations) / len(durations) if durations else None,
    )


@router.get("/projects/{project_id}/analytics", response_model=AnalyticsRead)
def read_project_analytics(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsRead:
    get_owned_project(db, project_id, user.id)
    workflows = db.scalar(
        select(func.count()).select_from(Workflow).where(Workflow.project_id == project_id)
    ) or 0
    documents = db.scalar(
        select(func.count()).select_from(Document).where(Document.project_id == project_id)
    ) or 0
    executions = list(
        db.scalars(
            select(Execution)
            .where(Execution.project_id == project_id)
            .order_by(Execution.created_at.desc())
        ).all()
    )
    completed = [execution for execution in executions if execution.status == "completed"]
    durations = [
        (execution.completed_at - execution.started_at).total_seconds()
        for execution in completed
        if execution.started_at is not None and execution.completed_at is not None
    ]
    return AnalyticsRead(
        project_count=1,
        workflow_count=workflows,
        document_count=documents,
        total_runs=len(executions),
        completed_runs=len(completed),
        failed_runs=sum(execution.status == "failed" for execution in executions),
        queued_runs=sum(execution.status in {"pending", "queued"} for execution in executions),
        running_runs=sum(execution.status == "running" for execution in executions),
        success_rate=(len(completed) / len(executions) * 100) if executions else None,
        average_duration_seconds=sum(durations) / len(durations) if durations else None,
    )


@router.post(
    "/executions/{execution_id}/retry",
    response_model=ExecutionRead,
    status_code=status.HTTP_202_ACCEPTED,
)
def retry_execution(
    execution_id: str,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: Optional[GeminiProvider] = Depends(get_optional_provider),
) -> ExecutionRead:
    previous = db.scalar(
        select(Execution)
        .join(Project, Project.id == Execution.project_id)
        .where(Execution.id == execution_id, Project.owner_id == user.id)
    )
    if previous is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    workflow = _owned_workflow(db, previous.workflow_id, user.id)
    previous_input = previous.input.get("text", "")
    payload = ExecutionRequest(input=previous_input if isinstance(previous_input, str) else "")
    execution = _queue_execution(db, workflow, user, payload)
    background_tasks.add_task(
        run_queued_execution, execution.id, user.id, payload.input, provider
    )
    return execution


@router.get("/executions/{execution_id}", response_model=ExecutionRead)
def read_execution(
    execution_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Execution:
    execution = db.scalar(
        select(Execution)
        .join(Project, Project.id == Execution.project_id)
        .options(selectinload(Execution.steps))
        .where(Execution.id == execution_id, Project.owner_id == user.id)
    )
    if execution is None:
        raise HTTPException(status_code=404, detail="Execution not found")
    return execution
