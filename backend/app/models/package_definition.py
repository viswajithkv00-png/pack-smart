from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.run_item import RunItem


class PackageDefinition(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "package_definitions"
    __table_args__ = (
        CheckConstraint("length(trim(package_name)) > 0", name="package_name_nonempty"),
        CheckConstraint("length > 0 AND width > 0 AND height > 0", name="package_dimensions_positive"),
        CheckConstraint(
            "length < 'Infinity'::numeric AND width < 'Infinity'::numeric AND height < 'Infinity'::numeric",
            name="package_dimensions_finite",
        ),
        CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="package_unit_valid"),
        CheckConstraint("weight IS NULL OR weight > 0", name="package_weight_positive"),
        CheckConstraint(
            "weight IS NULL OR weight < 'Infinity'::numeric",
            name="package_weight_finite",
        ),
        CheckConstraint("quantity > 0", name="package_quantity_positive"),
        CheckConstraint("priority IS NULL OR priority >= 0", name="package_priority_nonnegative"),
        Index("ix_package_definitions_project", "project_id"),
    )

    project_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    package_name: Mapped[str] = mapped_column(String(160), nullable=False)
    length: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    width: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    height: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(2), nullable=False, default="cm", server_default="cm")
    weight: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rotation_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

    project: Mapped[Project] = relationship(back_populates="package_definitions")
    run_items: Mapped[list[RunItem]] = relationship(
        back_populates="source_package_definition", passive_deletes=True
    )
