from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import Project


def get_owned_project(db: Session, project_id: str, user_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None or project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
