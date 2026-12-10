from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .auth import get_current_user
from .database import get_db
from .models import User, Workflow, WorkflowEdge, WorkflowNode
from .ownership import get_owned_project
from .projects import record_activity
from .schemas import WorkflowCreate, WorkflowRead
from .workflow_graph import validate_workflow_graph

router = APIRouter(tags=["workflows"])


def _owned_workflow(db: Session, workflow_id: str, user_id: str) -> Workflow:
    workflow = db.scalar(
        select(Workflow)
        .join(Workflow.project)
        .options(selectinload(Workflow.nodes), selectinload(Workflow.edges))
        .where(Workflow.id == workflow_id)
    )
    if workflow is None or workflow.project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return workflow


def _workflow_read(workflow: Workflow) -> WorkflowRead:
    return WorkflowRead(
        id=workflow.id,
        project_id=workflow.project_id,
        name=workflow.name,
        description=workflow.description,
        nodes=[
            {
                "id": node.id,
                "kind": node.kind,
                "label": node.label,
                "position": node.position,
                "config": node.config,
            }
            for node in workflow.nodes
        ],
        edges=[
            {
                "id": edge.id,
                "source": edge.source_node_id,
                "target": edge.target_node_id,
                "source_handle": edge.source_handle,
                "target_handle": edge.target_handle,
            }
            for edge in workflow.edges
        ],
    )


def _replace_graph(db: Session, workflow: Workflow, payload: WorkflowCreate) -> None:
    validate_workflow_graph(payload)
    workflow.name = payload.name
    workflow.description = payload.description
    workflow.nodes.clear()
    workflow.edges.clear()
    db.flush()
    nodes = {
        node.id: WorkflowNode(
            id=node.id,
            workflow_id=workflow.id,
            kind=node.kind,
            label=node.label,
            position=node.position.model_dump(),
            config=node.config,
        )
        for node in payload.nodes
    }
    db.add_all(nodes.values())
    db.add_all(
        WorkflowEdge(
            id=edge.id,
            workflow_id=workflow.id,
            source_node_id=edge.source,
            target_node_id=edge.target,
            source_handle=edge.source_handle,
            target_handle=edge.target_handle,
        )
        for edge in payload.edges
    )


@router.get("/projects/{project_id}/workflows", response_model=list[WorkflowRead])
def list_workflows(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkflowRead]:
    get_owned_project(db, project_id, user.id)
    workflows = db.scalars(
        select(Workflow)
        .options(selectinload(Workflow.nodes), selectinload(Workflow.edges))
        .where(Workflow.project_id == project_id)
        .order_by(Workflow.updated_at.desc())
    ).all()
    return [_workflow_read(workflow) for workflow in workflows]


@router.post(
    "/projects/{project_id}/workflows",
    response_model=WorkflowRead,
    status_code=status.HTTP_201_CREATED,
)
def create_workflow(
    project_id: str,
    payload: WorkflowCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowRead:
    project = get_owned_project(db, project_id, user.id)
    validate_workflow_graph(payload)
    workflow = Workflow(project_id=project.id, name=payload.name, description=payload.description)
    db.add(workflow)
    db.flush()
    _replace_graph(db, workflow, payload)
    record_activity(db, project.id, user.id, "workflow.created", f"Created {workflow.name}")
    db.commit()
    return _workflow_read(_owned_workflow(db, workflow.id, user.id))


@router.get("/workflows/{workflow_id}", response_model=WorkflowRead)
def read_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowRead:
    return _workflow_read(_owned_workflow(db, workflow_id, user.id))


@router.put("/workflows/{workflow_id}", response_model=WorkflowRead)
def update_workflow(
    workflow_id: str,
    payload: WorkflowCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowRead:
    workflow = _owned_workflow(db, workflow_id, user.id)
    _replace_graph(db, workflow, payload)
    record_activity(
        db, workflow.project_id, user.id, "workflow.updated", f"Updated {workflow.name}"
    )
    db.commit()
    return _workflow_read(_owned_workflow(db, workflow.id, user.id))


@router.delete("/workflows/{workflow_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workflow(
    workflow_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    workflow = _owned_workflow(db, workflow_id, user.id)
    db.delete(workflow)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
