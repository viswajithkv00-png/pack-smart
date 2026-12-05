from __future__ import annotations

from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.units import to_millimeters
from app.models import (
    ContainerDefinition,
    PackingRun,
    PackageDefinition,
    PackingPlacement,
    Project,
    RunContainer,
    RunItem,
)
from app.packing.engine import pack
from app.packing.models import ContainerSpec, Dimensions3D, PackageSpec, PackingRequest
from app.packing.validation import InputValidationError, expand_instances
from app.schemas.packing import PackingRunCreate


class PackingRequestError(ValueError):
    """A packing request cannot be fulfilled for the supplied project inputs."""


def create_packing_run(
    session: Session, *, owner_id: UUID, project_id: UUID, data: PackingRunCreate
) -> tuple[PackingRun, tuple, tuple, tuple]:
    """Create run snapshots/results in the caller's single transaction."""
    project = session.scalar(
        select(Project).where(Project.id == project_id, Project.user_id == owner_id)
    )
    if project is None:
        raise PackingRequestError("Project not found.")

    containers = list(session.scalars(select(ContainerDefinition).where(
        ContainerDefinition.project_id == project_id,
        ContainerDefinition.id.in_(data.container_definition_ids),
    ).order_by(ContainerDefinition.id)).all())
    packages = list(session.scalars(select(PackageDefinition).where(
        PackageDefinition.project_id == project_id,
        PackageDefinition.id.in_(data.package_definition_ids),
    ).order_by(PackageDefinition.id)).all())
    if len(containers) != len(data.container_definition_ids):
        raise PackingRequestError("One or more container definitions were not found in this project.")
    if len(packages) != len(data.package_definition_ids):
        raise PackingRequestError("One or more package definitions were not found in this project.")

    def canonical_dimensions(row) -> Dimensions3D:
        return Dimensions3D(
            to_millimeters(row.length, row.unit),
            to_millimeters(row.width, row.unit),
            to_millimeters(row.height, row.unit),
        )

    container_specs = tuple(
        ContainerSpec(str(row.id), row.container_name, canonical_dimensions(row), row.max_weight, row.quantity_available)
        for row in containers
    )
    package_specs = tuple(
        PackageSpec(str(row.id), row.package_name, canonical_dimensions(row), row.quantity,
                    row.weight, row.priority, row.rotation_allowed)
        for row in packages
    )
    try:
        expanded_containers, expanded_packages = expand_instances(container_specs, package_specs)
    except InputValidationError as error:
        raise PackingRequestError(str(error)) from error

    input_snapshot = {
        "coordinate_unit": "mm",
        "weight_unit": "kg",
        "containers": [
            {
                "source_id": spec.source_id,
                "name": spec.name,
                "quantity_available": spec.quantity_available,
                "instances": 1 if spec.quantity_available is None else spec.quantity_available,
                "dimensions": {"length": str(next(row.length for row in containers if str(row.id) == spec.source_id)),
                               "width": str(next(row.width for row in containers if str(row.id) == spec.source_id)),
                               "height": str(next(row.height for row in containers if str(row.id) == spec.source_id))},
                "source_unit": next(row.unit for row in containers if str(row.id) == spec.source_id),
                "canonical_dimensions_mm": {"length": str(spec.dimensions_mm.length), "width": str(spec.dimensions_mm.width), "height": str(spec.dimensions_mm.height)},
                "max_weight_kg": None if spec.max_weight_kg is None else str(spec.max_weight_kg),
            }
            for spec in container_specs
        ],
        "packages": [
            {
                "source_id": spec.source_id,
                "name": spec.name,
                "quantity": spec.quantity,
                "dimensions": {"length": str(next(row.length for row in packages if str(row.id) == spec.source_id)),
                               "width": str(next(row.width for row in packages if str(row.id) == spec.source_id)),
                               "height": str(next(row.height for row in packages if str(row.id) == spec.source_id))},
                "source_unit": next(row.unit for row in packages if str(row.id) == spec.source_id),
                "canonical_dimensions_mm": {"length": str(spec.dimensions_mm.length), "width": str(spec.dimensions_mm.width), "height": str(spec.dimensions_mm.height)},
                "weight_kg": None if spec.weight_kg is None else str(spec.weight_kg),
                "priority": spec.priority,
                "rotation_allowed": spec.rotation_allowed,
            }
            for spec in package_specs
        ],
        "strategy": data.strategy,
        "algorithm_configuration": data.configuration,
    }

    selected_container = containers[0] if len(containers) == 1 else None
    run = PackingRun(
        owner_user_id=owner_id,
        project_id=project.id,
        source_container_definition_id=None if selected_container is None else selected_container.id,
        project_name_snapshot=project.project_name,
        container_name_snapshot=None if selected_container is None else selected_container.container_name,
        algorithm_name=data.strategy,
        algorithm_version="1.0.0",
        algorithm_configuration={},
        input_snapshot=input_snapshot,
        status="running",
        total_package_instances=len(expanded_packages),
        containers_used=0,
    )
    session.add(run)
    session.flush()

    request = PackingRequest(expanded_containers, expanded_packages, data.strategy, str(run.id))
    started = perf_counter()
    try:
        result = pack(request)
    except InputValidationError as error:
        raise PackingRequestError(str(error)) from error
    duration_ms = max(0, int((perf_counter() - started) * 1000))

    row_by_id = {str(row.id): row for row in containers}
    persisted_containers: dict[int, RunContainer] = {}
    for physical in expanded_containers:
        source = row_by_id[physical.source_id]
        persisted = RunContainer(
            run_id=run.id,
            source_container_definition_id=source.id,
            container_index=physical.container_index,
            container_name_snapshot=physical.name,
            length=source.length,
            width=source.width,
            height=source.height,
            unit=source.unit,
            max_weight=source.max_weight,
        )
        session.add(persisted)
        persisted_containers[physical.container_index] = persisted

    package_by_id = {str(row.id): row for row in packages}
    persisted_items: dict[int, RunItem] = {}
    for physical in expanded_packages:
        source = package_by_id[physical.source_id]
        persisted = RunItem(
            run_id=run.id,
            source_package_definition_id=source.id,
            item_index=physical.item_index,
            package_name_snapshot=source.package_name,
            source_quantity_snapshot=source.quantity,
            length=source.length,
            width=source.width,
            height=source.height,
            unit=source.unit,
            weight=source.weight,
            priority=source.priority,
            rotation_allowed=source.rotation_allowed,
        )
        persisted_items[physical.item_index] = persisted
        session.add(persisted)
    session.flush()

    for placement in result.placements:
        session.add(PackingPlacement(
            run_id=run.id,
            run_item_id=persisted_items[placement.item_index].id,
            run_container_id=persisted_containers[placement.container_index].id,
            position_x=placement.x,
            position_y=placement.y,
            position_z=placement.z,
            placed_length=placement.oriented_dimensions.length,
            placed_width=placement.oriented_dimensions.width,
            placed_height=placement.oriented_dimensions.height,
            rotation_type=placement.orientation_id,
        ))
    for item in result.unplaced:
        persisted_items[item.item_index].unplaced_reason = item.reason.value

    session.flush()
    used = {placement.container_index for placement in result.placements}
    run.containers_used = len(used)
    run.execution_duration_ms = duration_ms
    run.completed_at = datetime.now(UTC)
    run.status = "completed"
    session.flush()
    return run, result.containers, result.placements, result.unplaced
