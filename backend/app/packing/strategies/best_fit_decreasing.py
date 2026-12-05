from __future__ import annotations

from app.packing.geometry import volume
from app.packing.strategies.base import Candidate


def choose(candidates: list[Candidate]) -> Candidate | None:
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda item: (
            volume(item.free_space.bounds) - item.orientation.dimensions.length * item.orientation.dimensions.width * item.orientation.dimensions.height,
            tuple(sorted((
                item.free_space.bounds.length - item.orientation.dimensions.length,
                item.free_space.bounds.width - item.orientation.dimensions.width,
                item.free_space.bounds.height - item.orientation.dimensions.height,
            ))),
            item.container.container_index,
            item.free_space.bounds.x,
            item.free_space.bounds.y,
            item.free_space.bounds.z,
            item.orientation.identifier,
        ),
    )
