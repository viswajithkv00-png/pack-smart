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
    from app.models.packing_run import PackingRun


class PackingMetrics(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "packing_metrics"
    __table_args__ = (
        CheckConstraint("container_volume >= 0 AND occupied_volume >= 0 AND unused_volume >= 0", name="packing_metrics_volumes_nonnegative"),
        CheckConstraint("occupied_volume <= container_volume AND unused_volume <= container_volume", name="packing_metrics_components_bounded"),
        CheckConstraint("occupied_volume + unused_volume = container_volume", name="packing_metrics_volume_balances"),
        CheckConstraint("utilization_percentage >= 0 AND utilization_percentage <= 100", name="packing_metrics_utilization_bounded"),
        CheckConstraint("packages_placed >= 0 AND packages_unplaced >= 0", name="packing_metrics_counts_nonnegative"),
    )

    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("packing_runs.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    container_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    occupied_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    unused_volume: Mapped[Decimal] = mapped_column(Numeric(20, 3), nullable=False)
    utilization_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    packages_placed: Mapped[int] = mapped_column(Integer, nullable=False)
    packages_unplaced: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    run: Mapped[PackingRun] = relationship(back_populates="metrics")
