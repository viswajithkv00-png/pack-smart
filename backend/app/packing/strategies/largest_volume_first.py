from __future__ import annotations

from app.packing.geometry import dimensions_volume
from app.packing.strategies.base import Candidate


def choose(candidates: list[Candidate]) -> Candidate | None:
    """Use the largest container with a feasible placement, then first-fit inside it."""
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda item: (
            -dimensions_volume(item.container.dimensions_mm),
            item.container.container_index,
            item.free_space.bounds.x,
            item.free_space.bounds.y,
            item.free_space.bounds.z,
            item.orientation.identifier,
        ),
    )
