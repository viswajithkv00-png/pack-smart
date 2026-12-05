from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Project
from app.schemas.project import ProjectCreate, ProjectPatch


def create_project(session: Session, *, owner_id: UUID, data: ProjectCreate) -> Project:
    project = Project(
        user_id=owner_id,
        project_name=data.project_name,
        description=data.description,
    )
    session.add(project)
    session.flush()
    return project


def list_projects(session: Session, *, owner_id: UUID) -> list[Project]:
    statement = (
        select(Project)
        .where(Project.user_id == owner_id)
        .order_by(Project.updated_at.desc(), Project.id.desc())
    )
    return list(session.scalars(statement).all())


def get_owned_project(session: Session, *, owner_id: UUID, project_id: UUID) -> Project | None:
    statement = select(Project).where(Project.id == project_id, Project.user_id == owner_id)
    return session.scalar(statement)


def update_project(session: Session, *, project: Project, data: ProjectPatch) -> Project:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(project, field, value)
    session.flush()
    return project


def delete_project(session: Session, *, project: Project) -> None:
    session.delete(project)
    session.flush()
