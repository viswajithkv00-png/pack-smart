from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Text, Uuid, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.packing_placement import PackingPlacement
    from app.models.packing_run import PackingRun
    from app.models.package_definition import PackageDefinition


class RunItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "run_items"
    __table_args__ = (
        UniqueConstraint("run_id", "item_index", name="uq_run_items_run_index"),
        UniqueConstraint("run_id", "id", name="uq_run_items_run_id_id"),
        CheckConstraint("length(trim(package_name_snapshot)) > 0", name="run_item_name_snapshot_nonempty"),
        CheckConstraint("item_index >= 0", name="run_item_index_nonnegative"),
        CheckConstraint("source_quantity_snapshot > 0", name="run_item_source_quantity_positive"),
        CheckConstraint("length > 0 AND width > 0 AND height > 0", name="run_item_dimensions_positive"),
        CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="run_item_unit_valid"),
        CheckConstraint("weight IS NULL OR weight > 0", name="run_item_weight_positive"),
        CheckConstraint("priority IS NULL OR priority >= 0", name="run_item_priority_nonnegative"),
        CheckConstraint("unplaced_reason IS NULL OR length(trim(unplaced_reason)) > 0", name="run_item_unplaced_reason_nonempty"),
        Index("ix_run_items_run", "run_id"),
    )

    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("packing_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_package_definition_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("package_definitions.id", ondelete="SET NULL"), nullable=True
    )
    item_index: Mapped[int] = mapped_column(Integer, nullable=False)
    package_name_snapshot: Mapped[str] = mapped_column(String(160), nullable=False)
    source_quantity_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    length: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    width: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    height: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(2), nullable=False)
    weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rotation_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    unplaced_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped[PackingRun] = relationship(back_populates="run_items")
    source_package_definition: Mapped[PackageDefinition | None] = relationship(
        back_populates="run_items"
    )
    placement: Mapped[PackingPlacement | None] = relationship(
        back_populates="run_item", cascade="all, delete-orphan", passive_deletes=True, uselist=False
    )
