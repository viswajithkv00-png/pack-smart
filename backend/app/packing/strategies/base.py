from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.packing.free_space import FreeSpace
from app.packing.models import ContainerInstance, Orientation


@dataclass(frozen=True, slots=True)
class Candidate:
    container: ContainerInstance
    free_space: FreeSpace
    orientation: Orientation
    x: Decimal
    y: Decimal
    z: Decimal
