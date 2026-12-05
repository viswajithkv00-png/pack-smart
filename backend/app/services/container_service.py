from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ContainerDefinition, Project
from app.schemas.container import ContainerCreate, ContainerPatch


def list_containers(session: Session, *, owner_id: UUID, project_id: UUID) -> list[ContainerDefinition]:
    statement = (
        select(ContainerDefinition)
        .join(Project, ContainerDefinition.project_id == Project.id)
        .where(ContainerDefinition.project_id == project_id, Project.user_id == owner_id)
        .order_by(ContainerDefinition.created_at, ContainerDefinition.id)
    )
    return list(session.scalars(statement).all())


def get_container(
    session: Session, *, owner_id: UUID, project_id: UUID, container_id: UUID
) -> ContainerDefinition | None:
    statement = (
        select(ContainerDefinition)
        .join(Project, ContainerDefinition.project_id == Project.id)
        .where(
            ContainerDefinition.id == container_id,
            ContainerDefinition.project_id == project_id,
            Project.user_id == owner_id,
        )
    )
    return session.scalar(statement)


def create_container(
    session: Session, *, project_id: UUID, data: ContainerCreate
) -> ContainerDefinition:
    container = ContainerDefinition(project_id=project_id, **data.model_dump())
    session.add(container)
    session.flush()
    return container


def update_container(
    session: Session, *, container: ContainerDefinition, data: ContainerPatch
) -> ContainerDefinition:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(container, field, value)
    session.flush()
    return container


def delete_container(session: Session, *, container: ContainerDefinition) -> None:
    session.delete(container)
    session.flush()
