from __future__ import annotations

from decimal import Decimal
from collections.abc import Mapping

from app.packing.free_space import update_free_spaces
from app.packing.geometry import AABB, dimensions_volume, fits, volume
from app.packing.models import PackageInstance
from app.packing.orientation import allowed_orientations
from app.packing.strategies.base import Candidate


def choose(
    candidates: list[Candidate],
    remaining: tuple[PackageInstance, ...],
    spaces_by_container: Mapping[str, tuple[FreeSpace, ...] | list[FreeSpace]],
) -> Candidate | None:
    if not candidates:
        return None

    def score(candidate: Candidate):
        placed = AABB(candidate.x, candidate.y, candidate.z,
                      candidate.orientation.dimensions.length,
                      candidate.orientation.dimensions.width,
                      candidate.orientation.dimensions.height)
        spaces = update_free_spaces(tuple(spaces_by_container[candidate.container.instance_id]), placed)
        usable_volumes: list[Decimal] = []
        for space in spaces:
            if any(
                fits(orientation.dimensions, space.bounds)
                for item in remaining
                for orientation in allowed_orientations(item.dimensions_mm, rotation_allowed=item.rotation_allowed)
            ):
                usable_volumes.append(volume(space.bounds))
        # Minimize fragmented unusable regions, then keep the largest usable region.
        return (
            len(spaces) - len(usable_volumes),
            -max(usable_volumes, default=Decimal(0)),
            len(spaces),
            dimensions_volume(candidate.container.dimensions_mm),
            candidate.container.container_index,
            candidate.x, candidate.y, candidate.z,
            candidate.orientation.identifier,
        )

    return min(candidates, key=score)
