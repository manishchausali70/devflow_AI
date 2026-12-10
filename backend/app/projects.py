from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import get_current_user
from .database import get_db
from .models import Activity, Document, Execution, Project, User, Workflow
from .ownership import get_owned_project
from .schemas import ActivityRead, ProjectCreate, ProjectRead, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_read(db: Session, project: Project) -> ProjectRead:
    return ProjectRead(
        id=project.id,
        name=project.name,
        description=project.description,
        color=project.color,
        created_at=project.created_at,
        updated_at=project.updated_at,
        workflow_count=db.scalar(
            select(func.count()).select_from(Workflow).where(Workflow.project_id == project.id)
        )
        or 0,
        execution_count=db.scalar(
            select(func.count()).select_from(Execution).where(Execution.project_id == project.id)
        )
        or 0,
        document_count=db.scalar(
            select(func.count()).select_from(Document).where(Document.project_id == project.id)
        )
        or 0,
    )


def record_activity(
    db: Session,
    project_id: str,
    user_id: str | None,
    action: str,
    summary: str,
    details: dict[str, object] | None = None,
) -> None:
    db.add(
        Activity(
            project_id=project_id,
            user_id=user_id,
            action=action,
            summary=summary,
            details=details or {},
        )
    )


@router.get("", response_model=list[ProjectRead])
def list_projects(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[ProjectRead]:
    projects = db.scalars(
        select(Project).where(Project.owner_id == user.id).order_by(Project.updated_at.desc())
    ).all()
    return [_project_read(db, project) for project in projects]


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = Project(owner_id=user.id, **payload.model_dump())
    db.add(project)
    db.flush()
    record_activity(db, project.id, user.id, "project.created", f"Created {project.name}")
    db.commit()
    db.refresh(project)
    return _project_read(db, project)


@router.get("/activity/recent", response_model=list[ActivityRead])
def list_recent_activity(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Activity]:
    return list(
        db.scalars(
            select(Activity)
            .join(Project, Project.id == Activity.project_id)
            .where(Project.owner_id == user.id)
            .order_by(Activity.created_at.desc())
            .limit(50)
        ).all()
    )


@router.get("/{project_id}", response_model=ProjectRead)
def read_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRead:
    return _project_read(db, get_owned_project(db, project_id, user.id))


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = get_owned_project(db, project_id, user.id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(project, field, value)
    if changes:
        record_activity(db, project.id, user.id, "project.updated", f"Updated {project.name}")
    db.commit()
    db.refresh(project)
    return _project_read(db, project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = get_owned_project(db, project_id, user.id)
    document_paths = [Path(document.file_path) for document in project.documents]
    db.delete(project)
    db.commit()
    for path in document_paths:
        if path.is_file():
            path.unlink()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{project_id}/activity", response_model=list[ActivityRead])
@router.get("/{project_id}/activities", response_model=list[ActivityRead], include_in_schema=False)
def list_project_activities(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Activity]:
    get_owned_project(db, project_id, user.id)
    return list(
        db.scalars(
            select(Activity)
            .where(Activity.project_id == project_id)
            .order_by(Activity.created_at.desc())
            .limit(50)
        ).all()
    )
