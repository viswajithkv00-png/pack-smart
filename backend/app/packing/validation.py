"""Input expansion and independent result validation for the pure engine."""

from __future__ import annotations

from decimal import Decimal

from app.packing.geometry import AABB, contains, dimensions_volume, fits, overlaps
from app.packing.models import (
    ContainerInstance,
    ContainerSpec,
    PackageInstance,
    PackageSpec,
    PackingRequest,
    PackingResult,
    UnplacedReason,
    ValidationReport,
)
from app.packing.orientation import allowed_orientations

MAX_PACKAGE_INSTANCES = 1000
MAX_CONTAINER_INSTANCES = 50
STRATEGIES = frozenset(
    {"first_fit_decreasing", "best_fit_decreasing", "largest_volume_first", "space_aware"}
)
MAX_NUMERIC_12_3 = Decimal("999999999.999")


class InputValidationError(ValueError):
    """Raised when an engine request is malformed or exceeds supported bounds."""


def _validate_decimal(value: Decimal, field: str, *, positive: bool = False) -> None:
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InputValidationError(f"{field} must be a finite decimal value.")
    if positive and value <= 0:
        raise InputValidationError(f"{field} must be greater than zero.")
    if value > MAX_NUMERIC_12_3 or value < -MAX_NUMERIC_12_3:
        raise InputValidationError(f"{field} exceeds the supported numeric range.")
    if value.quantize(Decimal("0.001")) != value:
        raise InputValidationError(f"{field} may have at most three fractional decimal places.")


def _validate_dimensions(dimensions, label: str) -> None:
    for name in ("length", "width", "height"):
        _validate_decimal(getattr(dimensions, name), f"{label} {name}", positive=True)


def expand_instances(
    container_specs: tuple[ContainerSpec, ...], package_specs: tuple[PackageSpec, ...]
) -> tuple[tuple[ContainerInstance, ...], tuple[PackageInstance, ...]]:
    if not container_specs:
        raise InputValidationError("At least one container definition is required.")
    if not package_specs:
        raise InputValidationError("At least one package definition is required.")
    if len({item.source_id for item in container_specs}) != len(container_specs):
        raise InputValidationError("Container source IDs must be unique.")
    if len({item.source_id for item in package_specs}) != len(package_specs):
        raise InputValidationError("Package source IDs must be unique.")
    for item in container_specs:
        quantity = item.quantity_available
        if quantity is not None and (isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1):
            raise InputValidationError(f"Container {item.source_id} availability must be a positive integer or null.")
    for item in package_specs:
        if isinstance(item.quantity, bool) or not isinstance(item.quantity, int) or item.quantity < 1:
            raise InputValidationError(f"Package {item.source_id} quantity must be a positive integer.")
    container_count = sum(1 if item.quantity_available is None else item.quantity_available for item in container_specs)
    package_count = sum(item.quantity for item in package_specs)
    if container_count > MAX_CONTAINER_INSTANCES:
        raise InputValidationError(f"At most {MAX_CONTAINER_INSTANCES} physical containers are allowed.")
    if package_count > MAX_PACKAGE_INSTANCES:
        raise InputValidationError(f"At most {MAX_PACKAGE_INSTANCES} physical package instances are allowed.")
    if container_count < 1 or package_count < 1:
        raise InputValidationError("At least one physical container and package are required.")

    containers: list[ContainerInstance] = []
    for spec in sorted(container_specs, key=lambda item: item.source_id):
        _validate_dimensions(spec.dimensions_mm, f"Container {spec.source_id}")
        if not spec.source_id or not spec.name.strip():
            raise InputValidationError("Container source ID and name are required.")
        if spec.max_weight_kg is not None:
            _validate_decimal(spec.max_weight_kg, f"Container {spec.source_id} weight limit", positive=True)
        quantity = 1 if spec.quantity_available is None else spec.quantity_available
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
            raise InputValidationError(f"Container {spec.source_id} availability must be a positive integer or null.")
        for index in range(quantity):
            containers.append(
                ContainerInstance(
                    f"{spec.source_id}:{index}", spec.source_id, index, len(containers), spec.name,
                    spec.dimensions_mm, spec.max_weight_kg,
                )
            )

    packages: list[PackageInstance] = []
    for spec in sorted(package_specs, key=lambda item: item.source_id):
        _validate_dimensions(spec.dimensions_mm, f"Package {spec.source_id}")
        if not spec.source_id or not spec.name.strip():
            raise InputValidationError("Package source ID and name are required.")
        if isinstance(spec.quantity, bool) or not isinstance(spec.quantity, int) or spec.quantity < 1:
            raise InputValidationError(f"Package {spec.source_id} quantity must be a positive integer.")
        if spec.weight_kg is not None:
            _validate_decimal(spec.weight_kg, f"Package {spec.source_id} weight", positive=True)
        if spec.priority is not None and (isinstance(spec.priority, bool) or not isinstance(spec.priority, int) or spec.priority < 0):
            raise InputValidationError(f"Package {spec.source_id} priority must be a nonnegative integer or null.")
        if not isinstance(spec.rotation_allowed, bool):
            raise InputValidationError(f"Package {spec.source_id} rotation flag must be boolean.")
        for index in range(spec.quantity):
            packages.append(
                PackageInstance(
                    f"{spec.source_id}:{index}", spec.source_id, index, len(packages), spec.name,
                    spec.dimensions_mm, spec.weight_kg, spec.priority, spec.rotation_allowed,
                )
            )
    return tuple(containers), tuple(packages)


def validate_request(request: PackingRequest) -> None:
    if request.strategy_id not in STRATEGIES:
        raise InputValidationError("Unknown packing strategy.")
    if request.configuration:
        raise InputValidationError("No algorithm configuration options are currently supported.")
    if not request.containers or len(request.containers) > MAX_CONTAINER_INSTANCES:
        raise InputValidationError(f"A request must have 1 to {MAX_CONTAINER_INSTANCES} containers.")
    if not request.packages or len(request.packages) > MAX_PACKAGE_INSTANCES:
        raise InputValidationError(f"A request must have 1 to {MAX_PACKAGE_INSTANCES} packages.")
    if len({item.instance_id for item in request.containers}) != len(request.containers):
        raise InputValidationError("Container instance IDs must be unique.")
    if len({item.instance_id for item in request.packages}) != len(request.packages):
        raise InputValidationError("Package instance IDs must be unique.")
    if {item.container_index for item in request.containers} != set(range(len(request.containers))):
        raise InputValidationError("Container indices must be unique and contiguous from zero.")
    if {item.item_index for item in request.packages} != set(range(len(request.packages))):
        raise InputValidationError("Package indices must be unique and contiguous from zero.")
    for container in request.containers:
        _validate_dimensions(container.dimensions_mm, f"Container {container.instance_id}")
        if container.max_weight_kg is not None:
            _validate_decimal(container.max_weight_kg, f"Container {container.instance_id} weight limit", positive=True)
    for package in request.packages:
        _validate_dimensions(package.dimensions_mm, f"Package {package.instance_id}")
        if package.weight_kg is not None:
            _validate_decimal(package.weight_kg, f"Package {package.instance_id} weight", positive=True)


def validate_result(request: PackingRequest, result: PackingResult):
    errors: list[str] = []
    containers = {item.instance_id: item for item in request.containers}
    packages = {item.instance_id: item for item in request.packages}
    if result.strategy_id != request.strategy_id:
        errors.append("Result strategy does not match request.")
    if result.run_id != request.run_id:
        errors.append("Result run ID does not match request.")
    placements_by_item: dict[str, list] = {}
    by_container: dict[str, list] = {identifier: [] for identifier in containers}
    for placement in result.placements:
        item = packages.get(placement.item_instance_id)
        container = containers.get(placement.container_instance_id)
        if item is None:
            errors.append(f"Placement references unknown package {placement.item_instance_id}.")
            continue
        if container is None:
            errors.append(f"Placement references unknown container {placement.container_instance_id}.")
            continue
        placements_by_item.setdefault(item.instance_id, []).append(placement)
        by_container[container.instance_id].append((item, placement))
        if placement.item_index != item.item_index or placement.container_index != container.container_index:
            errors.append(f"Placement indices do not match package/container {item.instance_id}.")
        oriented = next(
            (entry for entry in allowed_orientations(item.dimensions_mm, rotation_allowed=item.rotation_allowed)
             if entry.identifier == placement.orientation_id and entry.dimensions == placement.oriented_dimensions),
            None,
        )
        if oriented is None:
            errors.append(f"Placement has an invalid orientation for package {item.instance_id}.")
        coordinates_valid = all(
            isinstance(value, Decimal) and value.is_finite() and value >= 0
            for value in (placement.x, placement.y, placement.z)
        )
        if not coordinates_valid:
            errors.append(f"Placement coordinates for {item.instance_id} must be finite and nonnegative.")
            continue
        try:
            dimensions_valid = _validate_placement_dimensions(placement.oriented_dimensions, errors, item.instance_id)
        except (AttributeError, TypeError):
            errors.append(f"Placement dimensions for {item.instance_id} are malformed.")
            continue
        if not dimensions_valid:
            continue
        container_box = AABB.from_dimensions(container.dimensions_mm)
        item_box = AABB(placement.x, placement.y, placement.z, placement.oriented_dimensions.length,
                        placement.oriented_dimensions.width, placement.oriented_dimensions.height)
        if not contains(container_box, item_box):
            errors.append(f"Placement for {item.instance_id} is outside container bounds.")
    unplaced_by_item: dict[str, list] = {}
    for unplaced in result.unplaced:
        package = packages.get(unplaced.item_instance_id)
        if package is None:
            errors.append(f"Unplaced record references unknown package {unplaced.item_instance_id}.")
            continue
        unplaced_by_item.setdefault(unplaced.item_instance_id, []).append(unplaced)
        if unplaced.item_index != package.item_index:
            errors.append(f"Unplaced item index does not match package {unplaced.item_instance_id}.")
        if not isinstance(unplaced.reason, UnplacedReason):
            errors.append(f"Unplaced item {unplaced.item_instance_id} has an invalid reason.")
        elif unplaced.reason == UnplacedReason.CAPACITY_EXHAUSTED:
            orientations = allowed_orientations(
                package.dimensions_mm, rotation_allowed=package.rotation_allowed
            )
            compatible = [
                container
                for container in containers.values()
                if any(
                    fits(orientation.dimensions, AABB.from_dimensions(container.dimensions_mm))
                    for orientation in orientations
                )
            ]
            all_compatible_containers_full = bool(compatible) and all(
                sum(
                    (dimensions_volume(placement.oriented_dimensions) for _item, placement in by_container[container.instance_id]),
                    Decimal(0),
                ) == dimensions_volume(container.dimensions_mm)
                for container in compatible
            )
            if not all_compatible_containers_full:
                errors.append(
                    f"Capacity exhaustion lacks a full-volume proof for every compatible container for {package.instance_id}."
                )
        elif unplaced.reason == UnplacedReason.WEIGHT_LIMIT_EXCEEDED:
            demonstrated = False
            if package.weight_kg is not None:
                for container in containers.values():
                    if container.max_weight_kg is None:
                        continue
                    if not any(
                        fits(orientation.dimensions, AABB.from_dimensions(container.dimensions_mm))
                        for orientation in allowed_orientations(package.dimensions_mm, rotation_allowed=package.rotation_allowed)
                    ):
                        continue
                    placed_known = sum(
                        (item.weight_kg or Decimal(0))
                        for item, _placement in by_container[container.instance_id]
                        if item.weight_kg is not None
                    )
                    if placed_known + package.weight_kg > container.max_weight_kg:
                        demonstrated = True
                        break
            if not demonstrated:
                errors.append(f"Weight-limit reason lacks a demonstrable known-weight violation for {package.instance_id}.")
    for identifier in packages:
        count = len(placements_by_item.get(identifier, ())) + len(unplaced_by_item.get(identifier, ()))
        if count != 1:
            errors.append(f"Package {identifier} must be accounted for exactly once.")
    summary_ids = [entry.container_instance_id for entry in result.containers]
    if len(set(summary_ids)) != len(summary_ids):
        errors.append("Container summaries must not contain duplicate containers.")
    for identifier in containers.keys():
        records = by_container[identifier]
        boxes: list[AABB] = []
        known_weight = Decimal(0)
        unknown_weight = False
        for item, placement in records:
            box = AABB(placement.x, placement.y, placement.z, placement.oriented_dimensions.length,
                       placement.oriented_dimensions.width, placement.oriented_dimensions.height)
            if any(overlaps(box, existing) for existing in boxes):
                errors.append(f"Placements overlap in container {identifier}.")
            boxes.append(box)
            if item.weight_kg is None:
                unknown_weight = True
            else:
                known_weight += item.weight_kg
        container = containers[identifier]
        if container.max_weight_kg is not None and known_weight > container.max_weight_kg:
            errors.append(f"Known package weight exceeds limit for container {identifier}.")
        overweight = container.max_weight_kg is not None and known_weight > container.max_weight_kg
        expected_status = "failed" if overweight else ("unknown" if unknown_weight else "passed")
        summary = next((entry for entry in result.containers if entry.container_instance_id == identifier), None)
        if summary is None:
            errors.append(f"Missing container summary for {identifier}.")
        else:
            if summary.placed_count != len(records):
                errors.append(f"Placed count is inconsistent for container {identifier}.")
            if summary.known_weight_total_kg != known_weight:
                errors.append(f"Known weight total is inconsistent for container {identifier}.")
            actual = None if unknown_weight else known_weight
            if summary.actual_weight_total_kg != actual:
                errors.append(f"Actual weight total is inconsistent for container {identifier}.")
            if summary.weight_validation_status != expected_status:
                errors.append(f"Weight validation status is inconsistent for container {identifier}.")
            if (summary.source_id != container.source_id or summary.container_index != container.container_index
                    or summary.name != container.name or summary.dimensions_mm != container.dimensions_mm
                    or summary.max_weight_kg != container.max_weight_kg):
                errors.append(f"Container summary identity is inconsistent for {identifier}.")
    if len(result.containers) != len(containers):
        errors.append("Container summaries must include each input container exactly once.")
    return ValidationReport(not errors, tuple(errors))


def _validate_placement_dimensions(dimensions, errors: list[str], identifier: str) -> bool:
    try:
        _validate_dimensions(dimensions, f"Placement {identifier}")
    except InputValidationError as error:
        errors.append(str(error))
        return False
    return True
