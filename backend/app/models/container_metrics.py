from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Numeric, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.run_container import RunContainer


class ContainerMetrics(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "container_metrics"
    __table_args__ = (
        CheckConstraint("container_volume >= 0 AND occupied_volume >= 0 AND unused_volume >= 0", name="container_metrics_volumes_nonnegative"),
        CheckConstraint("occupied_volume <= container_volume AND unused_volume <= container_volume", name="container_metrics_components_bounded"),
        CheckConstraint("occupied_volume + unused_volume = container_volume", name="container_metrics_volume_balances"),
        CheckConstraint("utilization_percentage >= 0 AND utilization_percentage <= 100", name="container_metrics_utilization_bounded"),
        CheckConstraint("packages_placed >= 0", name="container_metrics_count_nonnegative"),
        CheckConstraint("weight_used IS NULL OR weight_used >= 0", name="container_metrics_weight_nonnegative"),
    )

    run_container_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("run_containers.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    container_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    occupied_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    unused_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    utilization_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    packages_placed: Mapped[int] = mapped_column(Integer, nullable=False)
    weight_used: Mapped[Decimal | None] = mapped_column(Numeric(12, 3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    run_container: Mapped[RunContainer] = relationship(back_populates="metrics")
