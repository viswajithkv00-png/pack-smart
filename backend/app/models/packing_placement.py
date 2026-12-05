from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Numeric, String, Uuid, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.run_container import RunContainer
    from app.models.run_item import RunItem


class PackingPlacement(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "placements"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "run_item_id"],
            ["run_items.run_id", "run_items.id"],
            ondelete="CASCADE",
            name="fk_placements_run_item_same_run",
        ),
        ForeignKeyConstraint(
            ["run_id", "run_container_id"],
            ["run_containers.run_id", "run_containers.id"],
            ondelete="CASCADE",
            name="fk_placements_run_container_same_run",
        ),
        CheckConstraint("position_x >= 0 AND position_y >= 0 AND position_z >= 0", name="placement_coordinates_nonnegative"),
        CheckConstraint("placed_length > 0 AND placed_width > 0 AND placed_height > 0", name="placement_dimensions_positive"),
        CheckConstraint("rotation_type IN ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX')", name="placement_rotation_valid"),
        Index("ix_placements_run_container", "run_container_id"),
        UniqueConstraint("run_item_id", name="uq_placements_run_item_id"),
    )

    run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    run_item_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    run_container_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    position_x: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    position_y: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    position_z: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    placed_length: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    placed_width: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    placed_height: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    rotation_type: Mapped[str] = mapped_column(String(3), nullable=False, default="XYZ", server_default="XYZ")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    run_item: Mapped[RunItem] = relationship(
        back_populates="placement",
        primaryjoin="and_(RunItem.id == foreign(PackingPlacement.run_item_id), RunItem.run_id == foreign(PackingPlacement.run_id))",
        foreign_keys="[PackingPlacement.run_item_id, PackingPlacement.run_id]",
    )
    run_container: Mapped[RunContainer] = relationship(
        back_populates="placements",
        primaryjoin="and_(RunContainer.id == foreign(PackingPlacement.run_container_id), RunContainer.run_id == PackingPlacement.run_id)",
        foreign_keys="[PackingPlacement.run_container_id]",
    )
