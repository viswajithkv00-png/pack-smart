"""Require each placement's item and container to belong to the same run.

Revision ID: 20261205_02
Revises: 20261205_01
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20261205_02"
down_revision: str | None = "20261205_01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Composite FK targets must be unique in PostgreSQL even though id is itself
    # a primary key. These constraints pair each row ID with its owning run.
    op.create_unique_constraint(
        "uq_run_items_run_id_id", "run_items", ["run_id", "id"]
    )
    op.create_unique_constraint(
        "uq_run_containers_run_id_id", "run_containers", ["run_id", "id"]
    )

    op.add_column("placements", sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=True))
    op.execute(
        """
        UPDATE placements AS placement
        SET run_id = run_item.run_id
        FROM run_items AS run_item
        WHERE placement.run_item_id = run_item.id
        """
    )
    op.alter_column("placements", "run_id", existing_type=sa.Uuid(as_uuid=True), nullable=False)

    op.drop_constraint("fk_placements_run_item_id_run_items", "placements", type_="foreignkey")
    op.drop_constraint("fk_placements_run_container_id_run_containers", "placements", type_="foreignkey")
    op.create_foreign_key(
        "fk_placements_run_item_same_run",
        "placements",
        "run_items",
        ["run_id", "run_item_id"],
        ["run_id", "id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_placements_run_container_same_run",
        "placements",
        "run_containers",
        ["run_id", "run_container_id"],
        ["run_id", "id"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_placements_run_container_same_run", "placements", type_="foreignkey")
    op.drop_constraint("fk_placements_run_item_same_run", "placements", type_="foreignkey")
    op.create_foreign_key(
        "fk_placements_run_container_id_run_containers",
        "placements",
        "run_containers",
        ["run_container_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_placements_run_item_id_run_items",
        "placements",
        "run_items",
        ["run_item_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_column("placements", "run_id")
    op.drop_constraint("uq_run_containers_run_id_id", "run_containers", type_="unique")
    op.drop_constraint("uq_run_items_run_id_id", "run_items", type_="unique")
