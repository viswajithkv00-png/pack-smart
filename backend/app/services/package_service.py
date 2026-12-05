from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PackageDefinition, Project
from app.schemas.package import PackageCreate, PackagePatch


def list_packages(session: Session, *, owner_id: UUID, project_id: UUID) -> list[PackageDefinition]:
    statement = (
        select(PackageDefinition)
        .join(Project, PackageDefinition.project_id == Project.id)
        .where(PackageDefinition.project_id == project_id, Project.user_id == owner_id)
        .order_by(PackageDefinition.created_at, PackageDefinition.id)
    )
    return list(session.scalars(statement).all())


def get_package(
    session: Session, *, owner_id: UUID, project_id: UUID, package_id: UUID
) -> PackageDefinition | None:
    statement = (
        select(PackageDefinition)
        .join(Project, PackageDefinition.project_id == Project.id)
        .where(
            PackageDefinition.id == package_id,
            PackageDefinition.project_id == project_id,
            Project.user_id == owner_id,
        )
    )
    return session.scalar(statement)


def create_package(
    session: Session, *, project_id: UUID, data: PackageCreate
) -> PackageDefinition:
    package = PackageDefinition(project_id=project_id, **data.model_dump())
    session.add(package)
    session.flush()
    return package


def update_package(
    session: Session, *, package: PackageDefinition, data: PackagePatch
) -> PackageDefinition:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(package, field, value)
    session.flush()
    return package


def delete_package(session: Session, *, package: PackageDefinition) -> None:
    session.delete(package)
    session.flush()
