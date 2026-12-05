"""Deterministic, database-independent 3D rectangular packing orchestration."""

from __future__ import annotations

from decimal import Decimal

from app.packing.free_space import FreeSpace, update_free_spaces
from app.packing.geometry import AABB, dimensions_volume, fits, overlaps
from app.packing.models import (
    ContainerSummary,
    PackingRequest,
    PackingResult,
    Placement,
    UnplacedPackage,
    UnplacedReason,
    ValidationReport,
)
from app.packing.orientation import allowed_orientations
from app.packing.strategies import best_fit_decreasing, first_fit_decreasing, largest_volume_first, space_aware
from app.packing.strategies.base import Candidate
from app.packing.validation import InputValidationError, validate_request, validate_result


def _package_order(packages):
    # Priority groups first (null last); descending volume and item index are stable tie-breakers.
    return sorted(
        packages,
        key=lambda item: (
            item.priority is None,
            item.priority if item.priority is not None else 0,
            -(item.dimensions_mm.length * item.dimensions_mm.width * item.dimensions_mm.height),
            item.item_index,
            item.instance_id,
        ),
    )


def _select(strategy_id, candidates, remaining, spaces_by_container):
    if strategy_id == "first_fit_decreasing":
        return first_fit_decreasing.choose(candidates)
    if strategy_id == "best_fit_decreasing":
        return best_fit_decreasing.choose(candidates)
    if strategy_id == "largest_volume_first":
        return largest_volume_first.choose(candidates)
    if not candidates:
        return None
    return space_aware.choose(candidates, remaining, spaces_by_container)


def pack(request: PackingRequest) -> PackingResult:
    """Pack physical package instances and independently validate the complete result."""
    validate_request(request)
    spaces = {container.instance_id: list(FreeSpace.initial(container.dimensions_mm)) for container in request.containers}
    placed_boxes: dict[str, list[AABB]] = {container.instance_id: [] for container in request.containers}
    known_weights = {container.instance_id: Decimal(0) for container in request.containers}
    unknown_weights = {container.instance_id: False for container in request.containers}
    placements: list[Placement] = []
    unplaced: list[UnplacedPackage] = []
    occupied_volume = {container.instance_id: Decimal(0) for container in request.containers}
    packages = _package_order(request.packages)

    for position, package in enumerate(packages):
        remaining = tuple(packages[position + 1 :])
        geometric: list[Candidate] = []
        weight_filtered: list[Candidate] = []
        for container in sorted(request.containers, key=lambda item: item.container_index):
            for free_space in spaces[container.instance_id]:
                for orientation in allowed_orientations(package.dimensions_mm, rotation_allowed=package.rotation_allowed):
                    if not fits(orientation.dimensions, free_space.bounds):
                        continue
                    box = AABB(free_space.bounds.x, free_space.bounds.y, free_space.bounds.z,
                               orientation.dimensions.length, orientation.dimensions.width, orientation.dimensions.height)
                    if any(overlaps(box, occupied) for occupied in placed_boxes[container.instance_id]):
                        continue
                    candidate = Candidate(container, free_space, orientation, box.x, box.y, box.z)
                    geometric.append(candidate)
                    if package.weight_kg is not None and container.max_weight_kg is not None and known_weights[container.instance_id] + package.weight_kg > container.max_weight_kg:
                        weight_filtered.append(candidate)

        feasible = [candidate for candidate in geometric if candidate not in weight_filtered]
        candidate = _select(request.strategy_id, feasible, remaining, spaces)
        if candidate is None:
            if geometric and len(weight_filtered) == len(geometric):
                reason = UnplacedReason.WEIGHT_LIMIT_EXCEEDED
            elif not geometric and _capacity_is_proven(
                package, request.containers, occupied_volume
            ):
                reason = UnplacedReason.CAPACITY_EXHAUSTED
            else:
                reason = UnplacedReason.HEURISTIC_PLACEMENT_FAILED
            unplaced.append(UnplacedPackage(package.instance_id, package.item_index, reason))
            continue

        placement = Placement(
            package.instance_id, package.item_index, candidate.container.instance_id,
            candidate.container.container_index, candidate.x, candidate.y, candidate.z,
            candidate.orientation.dimensions, candidate.orientation.identifier,
        )
        placements.append(placement)
        occupied_volume[candidate.container.instance_id] += dimensions_volume(
            candidate.orientation.dimensions
        )
        box = AABB(candidate.x, candidate.y, candidate.z,
                   candidate.orientation.dimensions.length, candidate.orientation.dimensions.width,
                   candidate.orientation.dimensions.height)
        placed_boxes[candidate.container.instance_id].append(box)
        spaces[candidate.container.instance_id] = list(update_free_spaces(tuple(spaces[candidate.container.instance_id]), box))
        if package.weight_kg is None:
            unknown_weights[candidate.container.instance_id] = True
        else:
            known_weights[candidate.container.instance_id] += package.weight_kg

    summaries = tuple(
        ContainerSummary(
            container.instance_id, container.container_index, container.source_id, container.name,
            container.dimensions_mm, container.max_weight_kg, len(placed_boxes[container.instance_id]),
            known_weights[container.instance_id],
            None if unknown_weights[container.instance_id] else known_weights[container.instance_id],
            "unknown" if unknown_weights[container.instance_id] else "passed",
        )
        for container in sorted(request.containers, key=lambda item: item.container_index)
    )
    candidate_result = PackingResult(
        request.run_id, request.strategy_id, tuple(placements), tuple(unplaced), summaries,
        ValidationReport(False, ("Result has not been independently validated.",)),
    )
    report = validate_result(request, candidate_result)
    if not report.valid:
        raise RuntimeError("Packing result failed independent validation: " + "; ".join(report.errors))
    return PackingResult(request.run_id, request.strategy_id, tuple(placements), tuple(unplaced), summaries, report)


def _capacity_is_proven(package, containers, occupied_volume: dict[str, Decimal]) -> bool:
    """Return true only when every physical container that fits the item is full."""
    orientations = allowed_orientations(
        package.dimensions_mm, rotation_allowed=package.rotation_allowed
    )
    compatible = [
        container
        for container in containers
        if any(
            fits(orientation.dimensions, AABB.from_dimensions(container.dimensions_mm))
            for orientation in orientations
        )
    ]
    return bool(compatible) and all(
        occupied_volume[container.instance_id] == dimensions_volume(container.dimensions_mm)
        for container in compatible
    )
