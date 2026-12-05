"""Reject non-finite source dimensions and optional weights.

Revision ID: 20261205_03
Revises: 20261205_02
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20261205_03"
down_revision: str | None = "20261205_02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_check_constraint(
        "container_dimensions_finite",
        "container_definitions",
        "length < 'Infinity'::numeric AND width < 'Infinity'::numeric AND height < 'Infinity'::numeric",
    )
    op.create_check_constraint(
        "container_max_weight_finite",
        "container_definitions",
        "max_weight IS NULL OR max_weight < 'Infinity'::numeric",
    )
    op.create_check_constraint(
        "package_dimensions_finite",
        "package_definitions",
        "length < 'Infinity'::numeric AND width < 'Infinity'::numeric AND height < 'Infinity'::numeric",
    )
    op.create_check_constraint(
        "package_weight_finite",
        "package_definitions",
        "weight IS NULL OR weight < 'Infinity'::numeric",
    )


def downgrade() -> None:
    op.drop_constraint("package_weight_finite", "package_definitions", type_="check")
    op.drop_constraint("package_dimensions_finite", "package_definitions", type_="check")
    op.drop_constraint("container_max_weight_finite", "container_definitions", type_="check")
    op.drop_constraint("container_dimensions_finite", "container_definitions", type_="check")
