from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.container_definition import ContainerDefinition
    from app.models.packing_run import PackingRun
    from app.models.package_definition import PackageDefinition
    from app.models.user import User


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("length(trim(project_name)) > 0", name="project_name_nonempty"),
        CheckConstraint("status IN ('active', 'archived')", name="project_status_valid"),
        Index("ix_projects_user_updated", "user_id", "updated_at"),
    )

    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    project_name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", server_default="active")

    user: Mapped[User] = relationship(back_populates="projects")
    container_definitions: Mapped[list[ContainerDefinition]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    package_definitions: Mapped[list[PackageDefinition]] = relationship(
        back_populates="project", cascade="all, delete-orphan", passive_deletes=True
    )
    packing_runs: Mapped[list[PackingRun]] = relationship(
        back_populates="project", passive_deletes=True
    )
