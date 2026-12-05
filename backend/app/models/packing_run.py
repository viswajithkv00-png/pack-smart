from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.json_types import JSON_DOCUMENT
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.advisor_report import AdvisorReport
    from app.models.container_definition import ContainerDefinition
    from app.models.packing_metrics import PackingMetrics
    from app.models.project import Project
    from app.models.run_container import RunContainer
    from app.models.run_item import RunItem
    from app.models.user import User


class PackingRun(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "packing_runs"
    __table_args__ = (
        CheckConstraint("length(trim(project_name_snapshot)) > 0", name="run_project_snapshot_nonempty"),
        CheckConstraint("container_name_snapshot IS NULL OR length(trim(container_name_snapshot)) > 0", name="run_container_snapshot_nonempty"),
        CheckConstraint("length(trim(algorithm_name)) > 0", name="run_algorithm_name_nonempty"),
        CheckConstraint("length(trim(algorithm_version)) > 0", name="run_algorithm_version_nonempty"),
        CheckConstraint("status IN ('queued', 'running', 'completed', 'failed')", name="run_status_valid"),
        CheckConstraint("total_package_instances >= 0", name="run_package_count_nonnegative"),
        CheckConstraint("containers_used >= 0", name="run_containers_used_nonnegative"),
        CheckConstraint("execution_duration_ms IS NULL OR execution_duration_ms >= 0", name="run_duration_nonnegative"),
        Index("ix_packing_runs_project_created", "project_id", "created_at"),
        Index("ix_packing_runs_owner_created", "owner_user_id", "created_at"),
        Index("ix_packing_runs_status_created", "status", "created_at"),
    )

    owner_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    source_container_definition_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey(
            "container_definitions.id", ondelete="SET NULL", name="fk_packing_runs_source_container"
        ), nullable=True
    )
    project_name_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    container_name_snapshot: Mapped[str | None] = mapped_column(String(160), nullable=True)
    algorithm_name: Mapped[str] = mapped_column(String(80), nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(40), nullable=False)
    algorithm_configuration: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", server_default="queued")
    total_package_instances: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    containers_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    execution_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    owner: Mapped[User] = relationship(back_populates="packing_runs")
    project: Mapped[Project | None] = relationship(back_populates="packing_runs")
    source_container_definition: Mapped[ContainerDefinition | None] = relationship(
        back_populates="packing_runs", foreign_keys=[source_container_definition_id]
    )
    run_containers: Mapped[list[RunContainer]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    run_items: Mapped[list[RunItem]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
    metrics: Mapped[PackingMetrics | None] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
    advisor_reports: Mapped[list[AdvisorReport]] = relationship(
        back_populates="run", cascade="all, delete-orphan", passive_deletes=True
    )
