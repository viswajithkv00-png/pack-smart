from __future__ import annotations

from app.packing.models import Dimensions3D, Orientation

_ORIENTATIONS = ("XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX")


def allowed_orientations(
    dimensions: Dimensions3D, *, rotation_allowed: bool
) -> tuple[Orientation, ...]:
    """Return stable, unique axis permutations; XYZ is the original pose."""
    identifiers = _ORIENTATIONS if rotation_allowed else ("XYZ",)
    source = {"X": dimensions.length, "Y": dimensions.width, "Z": dimensions.height}
    result: list[Orientation] = []
    seen: set[tuple[object, object, object]] = set()
    for identifier in identifiers:
        oriented = Dimensions3D(*(source[axis] for axis in identifier))
        key = (oriented.length, oriented.width, oriented.height)
        if key in seen:
            continue
        seen.add(key)
        result.append(Orientation(identifier, oriented))
    return tuple(result)
