from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.packing.models import Dimensions3D


@dataclass(frozen=True, slots=True)
class AABB:
    x: Decimal
    y: Decimal
    z: Decimal
    length: Decimal
    width: Decimal
    height: Decimal

    @property
    def max_x(self) -> Decimal:
        return self.x + self.length

    @property
    def max_y(self) -> Decimal:
        return self.y + self.width

    @property
    def max_z(self) -> Decimal:
        return self.z + self.height

    @classmethod
    def from_dimensions(cls, dimensions: Dimensions3D) -> AABB:
        return cls(Decimal(0), Decimal(0), Decimal(0), dimensions.length, dimensions.width, dimensions.height)


def volume(box: AABB) -> Decimal:
    return box.length * box.width * box.height


def dimensions_volume(dimensions: Dimensions3D) -> Decimal:
    return dimensions.length * dimensions.width * dimensions.height


def contains(container: AABB, item: AABB) -> bool:
    return (
        item.x >= container.x
        and item.y >= container.y
        and item.z >= container.z
        and item.max_x <= container.max_x
        and item.max_y <= container.max_y
        and item.max_z <= container.max_z
    )


def overlaps(first: AABB, second: AABB) -> bool:
    """Return true only for positive-volume intersection; touching is allowed."""
    return (
        first.x < second.max_x
        and second.x < first.max_x
        and first.y < second.max_y
        and second.y < first.max_y
        and first.z < second.max_z
        and second.z < first.max_z
    )


def fits(dimensions: Dimensions3D, space: AABB) -> bool:
    return (
        dimensions.length <= space.length
        and dimensions.width <= space.width
        and dimensions.height <= space.height
    )
