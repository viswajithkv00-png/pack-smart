from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.json_types import JSON_DOCUMENT
from app.models.mixins import UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.packing_run import PackingRun


class AdvisorReport(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "advisor_reports"
    __table_args__ = (
        CheckConstraint("length(trim(explanation)) > 0", name="advisor_explanation_nonempty"),
    )

    run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("packing_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommended_strategy: Mapped[str | None] = mapped_column(String(80), nullable=True)
    explanation: Mapped[str] = mapped_column(String, nullable=False)
    compared_strategies: Mapped[list[dict[str, Any]]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    run: Mapped[PackingRun] = relationship(back_populates="advisor_reports")
