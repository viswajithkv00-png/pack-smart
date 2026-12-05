from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.packing.geometry import AABB, overlaps
from app.packing.models import Dimensions3D


@dataclass(frozen=True, slots=True)
class FreeSpace:
    bounds: AABB

    @classmethod
    def initial(cls, dimensions: Dimensions3D) -> tuple[FreeSpace, ...]:
        return (cls(AABB.from_dimensions(dimensions)),)


def _make_space(
    x: Decimal,
    y: Decimal,
    z: Decimal,
    max_x: Decimal,
    max_y: Decimal,
    max_z: Decimal,
) -> FreeSpace | None:
    length, width, height = max_x - x, max_y - y, max_z - z
    if length <= 0 or width <= 0 or height <= 0:
        return None
    return FreeSpace(AABB(x, y, z, length, width, height))


def split_free_space(space: FreeSpace, placed: AABB) -> tuple[FreeSpace, ...]:
    """Subtract a placed box into up to six overlapping maximal empty boxes."""
    bounds = space.bounds
    if not overlaps(bounds, placed):
        return (space,)
    candidates = (
        _make_space(bounds.x, bounds.y, bounds.z, placed.x, bounds.max_y, bounds.max_z),
        _make_space(placed.max_x, bounds.y, bounds.z, bounds.max_x, bounds.max_y, bounds.max_z),
        _make_space(bounds.x, bounds.y, bounds.z, bounds.max_x, placed.y, bounds.max_z),
        _make_space(bounds.x, placed.max_y, bounds.z, bounds.max_x, bounds.max_y, bounds.max_z),
        _make_space(bounds.x, bounds.y, bounds.z, bounds.max_x, bounds.max_y, placed.z),
        _make_space(bounds.x, bounds.y, placed.max_z, bounds.max_x, bounds.max_y, bounds.max_z),
    )
    return tuple(candidate for candidate in candidates if candidate is not None)


def prune_free_spaces(spaces: tuple[FreeSpace, ...] | list[FreeSpace]) -> tuple[FreeSpace, ...]:
    unique: dict[tuple[Decimal, ...], FreeSpace] = {}
    for space in spaces:
        box = space.bounds
        if box.length <= 0 or box.width <= 0 or box.height <= 0:
            continue
        key = (box.x, box.y, box.z, box.length, box.width, box.height)
        unique[key] = space
    ordered = sorted(
        unique.values(),
        key=lambda space: (
            space.bounds.x,
            space.bounds.y,
            space.bounds.z,
            -space.bounds.length,
            -space.bounds.width,
            -space.bounds.height,
        ),
    )
    kept: list[FreeSpace] = []
    for candidate in ordered:
        box = candidate.bounds
        if any(
            other.bounds != box
            and other.bounds.x <= box.x
            and other.bounds.y <= box.y
            and other.bounds.z <= box.z
            and other.bounds.max_x >= box.max_x
            and other.bounds.max_y >= box.max_y
            and other.bounds.max_z >= box.max_z
            for other in ordered
        ):
            continue
        kept.append(candidate)
    return tuple(kept)


def update_free_spaces(spaces: tuple[FreeSpace, ...], placed: AABB) -> tuple[FreeSpace, ...]:
    result: list[FreeSpace] = []
    for space in spaces:
        result.extend(split_free_space(space, placed))
    return prune_free_spaces(result)
