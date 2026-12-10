from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .agents import GeminiProvider, get_provider
from .auth import get_current_user
from .database import get_db
from .execution_engine import execute_workflow
from .models import Execution, Project, User
from .ownership import get_owned_project
from .schemas import ExecutionRead, ExecutionRequest
from .workflows import _owned_workflow

router = APIRouter(tags=["executions"])


@router.post("/workflows/{workflow_id}/execute", response_model=ExecutionRead)
async def run_workflow(
    workflow_id: str,
    payload: ExecutionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: GeminiProvider = Depends(get_provider),
) -> ExecutionRead:
    workflow = _owned_workflow(db, workflow_id, user.id)
    if not workflow.nodes:
        raise HTTPException(status_code=422, detail="Add at least one node before running this workflow")
    return await execute_workflow(db, workflow, user, payload, provider)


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
