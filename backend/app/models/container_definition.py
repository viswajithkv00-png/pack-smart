from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.packing_run import PackingRun
    from app.models.project import Project
    from app.models.run_container import RunContainer


class ContainerDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "container_definitions"
    __table_args__ = (
        CheckConstraint("length(trim(container_name)) > 0", name="container_name_nonempty"),
        CheckConstraint("length > 0 AND width > 0 AND height > 0", name="container_dimensions_positive"),
        CheckConstraint(
            "length < 'Infinity'::numeric AND width < 'Infinity'::numeric AND height < 'Infinity'::numeric",
            name="container_dimensions_finite",
        ),
        CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="container_unit_valid"),
        CheckConstraint("max_weight IS NULL OR max_weight > 0", name="container_max_weight_positive"),
        CheckConstraint(
            "max_weight IS NULL OR max_weight < 'Infinity'::numeric",
            name="container_max_weight_finite",
        ),
        CheckConstraint("quantity_available IS NULL OR quantity_available > 0", name="container_quantity_positive"),
        Index("ix_container_definitions_project", "project_id"),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    container_name: Mapped[str] = mapped_column(String(160), nullable=False)
    length: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    width: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    height: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(2), nullable=False, default="cm", server_default="cm")
    max_weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    quantity_available: Mapped[int | None] = mapped_column(Integer, nullable=True)

    project: Mapped[Project] = relationship(back_populates="container_definitions")
    packing_runs: Mapped[list[PackingRun]] = relationship(
        back_populates="source_container_definition", foreign_keys="PackingRun.source_container_definition_id",
        passive_deletes=True,
    )
    run_containers: Mapped[list[RunContainer]] = relationship(
        back_populates="source_container_definition", passive_deletes=True
    )
