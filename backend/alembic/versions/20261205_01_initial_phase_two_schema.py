"""Create the PackSmart Phase 2 relational schema.

Revision ID: 20261205_01
Revises:
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261205_01"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_users_user_name_nonempty"),
        sa.CheckConstraint("length(trim(email)) > 0 AND email = lower(email)", name="ck_users_user_email_normalized"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(project_name)) > 0", name="ck_projects_project_name_nonempty"),
        sa.CheckConstraint("status IN ('active', 'archived')", name="ck_projects_project_status_valid"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT", name="fk_projects_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_projects"),
    )
    op.create_index("ix_projects_user_updated", "projects", ["user_id", "updated_at"], unique=False)

    op.create_table(
        "container_definitions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("container_name", sa.String(length=160), nullable=False),
        sa.Column("length", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("width", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("height", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=2), server_default="cm", nullable=False),
        sa.Column("max_weight", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("quantity_available", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(container_name)) > 0", name="ck_container_definitions_container_name_nonempty"),
        sa.CheckConstraint("length > 0 AND width > 0 AND height > 0", name="ck_container_definitions_container_dimensions_positive"),
        sa.CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="ck_container_definitions_container_unit_valid"),
        sa.CheckConstraint("max_weight IS NULL OR max_weight > 0", name="ck_container_definitions_container_max_weight_positive"),
        sa.CheckConstraint("quantity_available IS NULL OR quantity_available > 0", name="ck_container_definitions_container_quantity_positive"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE", name="fk_container_definitions_project_id_projects"),
        sa.PrimaryKeyConstraint("id", name="pk_container_definitions"),
    )
    op.create_index("ix_container_definitions_project", "container_definitions", ["project_id"], unique=False)

    op.create_table(
        "package_definitions",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("package_name", sa.String(length=160), nullable=False),
        sa.Column("length", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("width", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("height", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=2), server_default="cm", nullable=False),
        sa.Column("weight", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column("rotation_allowed", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(package_name)) > 0", name="ck_package_definitions_package_name_nonempty"),
        sa.CheckConstraint("length > 0 AND width > 0 AND height > 0", name="ck_package_definitions_package_dimensions_positive"),
        sa.CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="ck_package_definitions_package_unit_valid"),
        sa.CheckConstraint("weight IS NULL OR weight > 0", name="ck_package_definitions_package_weight_positive"),
        sa.CheckConstraint("quantity > 0", name="ck_package_definitions_package_quantity_positive"),
        sa.CheckConstraint("priority IS NULL OR priority >= 0", name="ck_package_definitions_package_priority_nonnegative"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE", name="fk_package_definitions_project_id_projects"),
        sa.PrimaryKeyConstraint("id", name="pk_package_definitions"),
    )
    op.create_index("ix_package_definitions_project", "package_definitions", ["project_id"], unique=False)

    op.create_table(
        "packing_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("project_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("source_container_definition_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("project_name_snapshot", sa.String(length=160), nullable=False),
        sa.Column("container_name_snapshot", sa.String(length=160), nullable=True),
        sa.Column("algorithm_name", sa.String(length=80), nullable=False),
        sa.Column("algorithm_version", sa.String(length=40), nullable=False),
        sa.Column("algorithm_configuration", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("input_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("total_package_instances", sa.Integer(), server_default="0", nullable=False),
        sa.Column("containers_used", sa.Integer(), server_default="0", nullable=False),
        sa.Column("execution_duration_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("length(trim(project_name_snapshot)) > 0", name="ck_packing_runs_run_project_snapshot_nonempty"),
        sa.CheckConstraint("container_name_snapshot IS NULL OR length(trim(container_name_snapshot)) > 0", name="ck_packing_runs_run_container_snapshot_nonempty"),
        sa.CheckConstraint("length(trim(algorithm_name)) > 0", name="ck_packing_runs_run_algorithm_name_nonempty"),
        sa.CheckConstraint("length(trim(algorithm_version)) > 0", name="ck_packing_runs_run_algorithm_version_nonempty"),
        sa.CheckConstraint("status IN ('queued', 'running', 'completed', 'failed')", name="ck_packing_runs_run_status_valid"),
        sa.CheckConstraint("total_package_instances >= 0", name="ck_packing_runs_run_package_count_nonnegative"),
        sa.CheckConstraint("containers_used >= 0", name="ck_packing_runs_run_containers_used_nonnegative"),
        sa.CheckConstraint("execution_duration_ms IS NULL OR execution_duration_ms >= 0", name="ck_packing_runs_run_duration_nonnegative"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL", name="fk_packing_runs_project_id_projects"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="RESTRICT", name="fk_packing_runs_owner_user_id_users"),
        sa.ForeignKeyConstraint(["source_container_definition_id"], ["container_definitions.id"], ondelete="SET NULL", name="fk_packing_runs_source_container"),
        sa.PrimaryKeyConstraint("id", name="pk_packing_runs"),
    )
    op.create_index("ix_packing_runs_project_created", "packing_runs", ["project_id", "created_at"], unique=False)
    op.create_index("ix_packing_runs_owner_created", "packing_runs", ["owner_user_id", "created_at"], unique=False)
    op.create_index("ix_packing_runs_status_created", "packing_runs", ["status", "created_at"], unique=False)

    op.create_table(
        "run_containers",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_container_definition_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("container_index", sa.Integer(), nullable=False),
        sa.Column("container_name_snapshot", sa.String(length=160), nullable=False),
        sa.Column("length", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("width", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("height", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=2), nullable=False),
        sa.Column("max_weight", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.CheckConstraint("length(trim(container_name_snapshot)) > 0", name="ck_run_containers_run_container_name_snapshot_nonempty"),
        sa.CheckConstraint("container_index >= 0", name="ck_run_containers_run_container_index_nonnegative"),
        sa.CheckConstraint("length > 0 AND width > 0 AND height > 0", name="ck_run_containers_run_container_dimensions_positive"),
        sa.CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="ck_run_containers_run_container_unit_valid"),
        sa.CheckConstraint("max_weight IS NULL OR max_weight > 0", name="ck_run_containers_run_container_max_weight_positive"),
        sa.ForeignKeyConstraint(["run_id"], ["packing_runs.id"], ondelete="CASCADE", name="fk_run_containers_run_id_packing_runs"),
        sa.ForeignKeyConstraint(["source_container_definition_id"], ["container_definitions.id"], ondelete="SET NULL", name="fk_run_containers_source_container"),
        sa.PrimaryKeyConstraint("id", name="pk_run_containers"),
        sa.UniqueConstraint("run_id", "container_index", name="uq_run_containers_run_index"),
    )
    op.create_index("ix_run_containers_run", "run_containers", ["run_id"], unique=False)

    op.create_table(
        "run_items",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("source_package_definition_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("item_index", sa.Integer(), nullable=False),
        sa.Column("package_name_snapshot", sa.String(length=160), nullable=False),
        sa.Column("source_quantity_snapshot", sa.Integer(), nullable=False),
        sa.Column("length", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("width", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("height", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=2), nullable=False),
        sa.Column("weight", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=True),
        sa.Column("rotation_allowed", sa.Boolean(), nullable=False),
        sa.Column("unplaced_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("length(trim(package_name_snapshot)) > 0", name="ck_run_items_run_item_name_snapshot_nonempty"),
        sa.CheckConstraint("item_index >= 0", name="ck_run_items_run_item_index_nonnegative"),
        sa.CheckConstraint("source_quantity_snapshot > 0", name="ck_run_items_run_item_source_quantity_positive"),
        sa.CheckConstraint("length > 0 AND width > 0 AND height > 0", name="ck_run_items_run_item_dimensions_positive"),
        sa.CheckConstraint("unit IN ('mm', 'cm', 'm', 'in')", name="ck_run_items_run_item_unit_valid"),
        sa.CheckConstraint("weight IS NULL OR weight > 0", name="ck_run_items_run_item_weight_positive"),
        sa.CheckConstraint("priority IS NULL OR priority >= 0", name="ck_run_items_run_item_priority_nonnegative"),
        sa.CheckConstraint("unplaced_reason IS NULL OR length(trim(unplaced_reason)) > 0", name="ck_run_items_run_item_unplaced_reason_nonempty"),
        sa.ForeignKeyConstraint(["run_id"], ["packing_runs.id"], ondelete="CASCADE", name="fk_run_items_run_id_packing_runs"),
        sa.ForeignKeyConstraint(["source_package_definition_id"], ["package_definitions.id"], ondelete="SET NULL", name="fk_run_items_source_package_definition_id_package_definitions"),
        sa.PrimaryKeyConstraint("id", name="pk_run_items"),
        sa.UniqueConstraint("run_id", "item_index", name="uq_run_items_run_index"),
    )
    op.create_index("ix_run_items_run", "run_items", ["run_id"], unique=False)

    op.create_table(
        "placements",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_item_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_container_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("position_x", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("position_y", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("position_z", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("placed_length", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("placed_width", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("placed_height", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("rotation_type", sa.String(length=3), server_default="XYZ", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("position_x >= 0 AND position_y >= 0 AND position_z >= 0", name="ck_placements_placement_coordinates_nonnegative"),
        sa.CheckConstraint("placed_length > 0 AND placed_width > 0 AND placed_height > 0", name="ck_placements_placement_dimensions_positive"),
        sa.CheckConstraint("rotation_type IN ('XYZ', 'XZY', 'YXZ', 'YZX', 'ZXY', 'ZYX')", name="ck_placements_placement_rotation_valid"),
        sa.ForeignKeyConstraint(["run_item_id"], ["run_items.id"], ondelete="CASCADE", name="fk_placements_run_item_id_run_items"),
        sa.ForeignKeyConstraint(["run_container_id"], ["run_containers.id"], ondelete="CASCADE", name="fk_placements_run_container_id_run_containers"),
        sa.PrimaryKeyConstraint("id", name="pk_placements"),
        sa.UniqueConstraint("run_item_id", name="uq_placements_run_item_id"),
    )
    op.create_index("ix_placements_run_container", "placements", ["run_container_id"], unique=False)

    op.create_table(
        "packing_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("container_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("occupied_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("unused_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("utilization_percentage", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("packages_placed", sa.Integer(), nullable=False),
        sa.Column("packages_unplaced", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("container_volume >= 0 AND occupied_volume >= 0 AND unused_volume >= 0", name="ck_packing_metrics_packing_metrics_volumes_nonnegative"),
        sa.CheckConstraint("occupied_volume <= container_volume AND unused_volume <= container_volume", name="ck_packing_metrics_packing_metrics_components_bounded"),
        sa.CheckConstraint("occupied_volume + unused_volume = container_volume", name="ck_packing_metrics_packing_metrics_volume_balances"),
        sa.CheckConstraint("utilization_percentage >= 0 AND utilization_percentage <= 100", name="ck_packing_metrics_packing_metrics_utilization_bounded"),
        sa.CheckConstraint("packages_placed >= 0 AND packages_unplaced >= 0", name="ck_packing_metrics_packing_metrics_counts_nonnegative"),
        sa.ForeignKeyConstraint(["run_id"], ["packing_runs.id"], ondelete="CASCADE", name="fk_packing_metrics_run_id_packing_runs"),
        sa.PrimaryKeyConstraint("id", name="pk_packing_metrics"),
        sa.UniqueConstraint("run_id", name="uq_packing_metrics_run_id"),
    )

    op.create_table(
        "container_metrics",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_container_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("container_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("occupied_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("unused_volume", sa.Numeric(precision=20, scale=3), nullable=False),
        sa.Column("utilization_percentage", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("packages_placed", sa.Integer(), nullable=False),
        sa.Column("weight_used", sa.Numeric(precision=12, scale=3), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("container_volume >= 0 AND occupied_volume >= 0 AND unused_volume >= 0", name="ck_container_metrics_container_metrics_volumes_nonnegative"),
        sa.CheckConstraint("occupied_volume <= container_volume AND unused_volume <= container_volume", name="ck_container_metrics_container_metrics_components_bounded"),
        sa.CheckConstraint("occupied_volume + unused_volume = container_volume", name="ck_container_metrics_container_metrics_volume_balances"),
        sa.CheckConstraint("utilization_percentage >= 0 AND utilization_percentage <= 100", name="ck_container_metrics_container_metrics_utilization_bounded"),
        sa.CheckConstraint("packages_placed >= 0", name="ck_container_metrics_container_metrics_count_nonnegative"),
        sa.CheckConstraint("weight_used IS NULL OR weight_used >= 0", name="ck_container_metrics_container_metrics_weight_nonnegative"),
        sa.ForeignKeyConstraint(["run_container_id"], ["run_containers.id"], ondelete="CASCADE", name="fk_container_metrics_run_container_id_run_containers"),
        sa.PrimaryKeyConstraint("id", name="pk_container_metrics"),
        sa.UniqueConstraint("run_container_id", name="uq_container_metrics_run_container_id"),
    )

    op.create_table(
        "advisor_reports",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("recommended_strategy", sa.String(length=80), nullable=True),
        sa.Column("explanation", sa.String(), nullable=False),
        sa.Column("compared_strategies", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(trim(explanation)) > 0", name="ck_advisor_reports_advisor_explanation_nonempty"),
        sa.ForeignKeyConstraint(["run_id"], ["packing_runs.id"], ondelete="CASCADE", name="fk_advisor_reports_run_id_packing_runs"),
        sa.PrimaryKeyConstraint("id", name="pk_advisor_reports"),
    )
    op.create_index("ix_advisor_reports_run_id", "advisor_reports", ["run_id"], unique=False)

    # Protect the input snapshots even from direct SQL updates. Nullable source
    # references remain mutable so ON DELETE SET NULL can preserve run history.
    op.execute("""
        CREATE FUNCTION prevent_packing_run_snapshot_mutation() RETURNS trigger AS $$
        BEGIN
            IF ROW(NEW.owner_user_id, NEW.project_name_snapshot, NEW.container_name_snapshot,
                   NEW.algorithm_name, NEW.algorithm_version, NEW.algorithm_configuration,
                   NEW.input_snapshot)
               IS DISTINCT FROM
               ROW(OLD.owner_user_id, OLD.project_name_snapshot, OLD.container_name_snapshot,
                   OLD.algorithm_name, OLD.algorithm_version, OLD.algorithm_configuration,
                   OLD.input_snapshot) THEN
                RAISE EXCEPTION 'Packing run input snapshots are immutable'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_packing_runs_snapshot_immutable
        BEFORE UPDATE ON packing_runs
        FOR EACH ROW EXECUTE FUNCTION prevent_packing_run_snapshot_mutation()
    """)

    op.execute("""
        CREATE FUNCTION prevent_run_container_snapshot_mutation() RETURNS trigger AS $$
        BEGIN
            IF ROW(NEW.run_id, NEW.container_index, NEW.container_name_snapshot,
                   NEW.length, NEW.width, NEW.height, NEW.unit, NEW.max_weight)
               IS DISTINCT FROM
               ROW(OLD.run_id, OLD.container_index, OLD.container_name_snapshot,
                   OLD.length, OLD.width, OLD.height, OLD.unit, OLD.max_weight) THEN
                RAISE EXCEPTION 'Run container input snapshots are immutable'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_run_containers_snapshot_immutable
        BEFORE UPDATE ON run_containers
        FOR EACH ROW EXECUTE FUNCTION prevent_run_container_snapshot_mutation()
    """)

    op.execute("""
        CREATE FUNCTION prevent_run_item_snapshot_mutation() RETURNS trigger AS $$
        BEGIN
            IF ROW(NEW.run_id, NEW.item_index, NEW.package_name_snapshot,
                   NEW.source_quantity_snapshot, NEW.length, NEW.width, NEW.height,
                   NEW.unit, NEW.weight, NEW.priority, NEW.rotation_allowed)
               IS DISTINCT FROM
               ROW(OLD.run_id, OLD.item_index, OLD.package_name_snapshot,
                   OLD.source_quantity_snapshot, OLD.length, OLD.width, OLD.height,
                   OLD.unit, OLD.weight, OLD.priority, OLD.rotation_allowed) THEN
                RAISE EXCEPTION 'Run item input snapshots are immutable'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_run_items_snapshot_immutable
        BEFORE UPDATE ON run_items
        FOR EACH ROW EXECUTE FUNCTION prevent_run_item_snapshot_mutation()
    """)

    # A physical item can either have a placement or an unplaced reason, never both.
    op.execute("""
        CREATE FUNCTION prevent_placement_for_unplaced_item() RETURNS trigger AS $$
        DECLARE
            current_unplaced_reason text;
        BEGIN
            SELECT unplaced_reason INTO current_unplaced_reason
            FROM run_items WHERE id = NEW.run_item_id FOR UPDATE;
            IF current_unplaced_reason IS NOT NULL THEN
                RAISE EXCEPTION 'An unplaced run item cannot have a placement'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_placements_reject_unplaced_item
        BEFORE INSERT OR UPDATE OF run_item_id ON placements
        FOR EACH ROW EXECUTE FUNCTION prevent_placement_for_unplaced_item()
    """)
    op.execute("""
        CREATE FUNCTION prevent_unplaced_reason_for_placed_item() RETURNS trigger AS $$
        BEGIN
            IF NEW.unplaced_reason IS NOT NULL AND EXISTS (
                SELECT 1 FROM placements WHERE run_item_id = NEW.id
            ) THEN
                RAISE EXCEPTION 'A placed run item cannot have an unplaced reason'
                    USING ERRCODE = 'check_violation';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql
    """)
    op.execute("""
        CREATE TRIGGER trg_run_items_reject_reason_when_placed
        BEFORE UPDATE OF unplaced_reason ON run_items
        FOR EACH ROW EXECUTE FUNCTION prevent_unplaced_reason_for_placed_item()
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_run_items_reject_reason_when_placed ON run_items")
    op.execute("DROP FUNCTION IF EXISTS prevent_unplaced_reason_for_placed_item()")
    op.execute("DROP TRIGGER IF EXISTS trg_placements_reject_unplaced_item ON placements")
    op.execute("DROP FUNCTION IF EXISTS prevent_placement_for_unplaced_item()")
    op.execute("DROP TRIGGER IF EXISTS trg_run_items_snapshot_immutable ON run_items")
    op.execute("DROP FUNCTION IF EXISTS prevent_run_item_snapshot_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_run_containers_snapshot_immutable ON run_containers")
    op.execute("DROP FUNCTION IF EXISTS prevent_run_container_snapshot_mutation()")
    op.execute("DROP TRIGGER IF EXISTS trg_packing_runs_snapshot_immutable ON packing_runs")
    op.execute("DROP FUNCTION IF EXISTS prevent_packing_run_snapshot_mutation()")
    op.drop_index("ix_advisor_reports_run_id", table_name="advisor_reports")
    op.drop_table("advisor_reports")
    op.drop_table("container_metrics")
    op.drop_table("packing_metrics")
    op.drop_index("ix_placements_run_container", table_name="placements")
    op.drop_table("placements")
    op.drop_index("ix_run_items_run", table_name="run_items")
    op.drop_table("run_items")
    op.drop_index("ix_run_containers_run", table_name="run_containers")
    op.drop_table("run_containers")
    op.drop_index("ix_packing_runs_status_created", table_name="packing_runs")
    op.drop_index("ix_packing_runs_owner_created", table_name="packing_runs")
    op.drop_index("ix_packing_runs_project_created", table_name="packing_runs")
    op.drop_table("packing_runs")
    op.drop_index("ix_package_definitions_project", table_name="package_definitions")
    op.drop_table("package_definitions")
    op.drop_index("ix_container_definitions_project", table_name="container_definitions")
    op.drop_table("container_definitions")
    op.drop_index("ix_projects_user_updated", table_name="projects")
    op.drop_table("projects")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
