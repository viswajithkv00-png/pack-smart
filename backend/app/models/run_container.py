from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Uuid, UniqueConstraint
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.container_definition import ContainerDefinition
    from app.models.container_metrics import ContainerMetrics
    from app.models.packing_placement import PackingPlacement
    from app.models.packing_run import PackingRun


class RunContainer(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "run_containers"
    __table_args__ = (
        UniqueConstraint("run_id", "container_index", name="uq_run_containers_run_index"),
        UniqueConstraint("run_id", "id", name="uq_run_containers_run_id_id"),
        CheckConstraint("length(trim(container_name_snapshot)) > 0", name="run_container_name_snapshot_nonempty"),
        CheckConstraint("container_index >= 0", name="run_container_index_nonnegative"),
        CheckConstraint("length > 0 AND width > 0 AND height > 0", name="run_container_dimensions_positive"),
        CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="run_container_unit_valid"),
        CheckConstraint("max_weight IS NULL OR max_weight > 0", name="run_container_max_weight_positive"),
        Index("ix_run_containers_run", "run_id"),
    )

    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("packing_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_container_definition_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey(
            "container_definitions.id", ondelete="SET NULL", name="fk_run_containers_source_container"
        ), nullable=True
    )
    container_index: Mapped[int] = mapped_column(Integer, nullable=False)
    container_name_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    length: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    width: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    height: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(2), nullable=False)
    max_weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)

    run: Mapped[PackingRun] = relationship(back_populates="run_containers")
    source_container_definition: Mapped[ContainerDefinition | None] = relationship(
        back_populates="run_containers"
    )
    placements: Mapped[list[PackingPlacement]] = relationship(
        back_populates="run_container",
        primaryjoin="and_(RunContainer.id == foreign(PackingPlacement.run_container_id), RunContainer.run_id == PackingPlacement.run_id)",
        foreign_keys="[PackingPlacement.run_container_id]",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    metrics: Mapped[ContainerMetrics | None] = relationship(
        back_populates="run_container", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
