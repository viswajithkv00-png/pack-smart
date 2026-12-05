from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Literal


@dataclass(frozen=True, slots=True)
class Dimensions3D:
    length: Decimal
    width: Decimal
    height: Decimal


@dataclass(frozen=True, slots=True)
class ContainerSpec:
    source_id: str
    name: str
    dimensions_mm: Dimensions3D
    max_weight_kg: Decimal | None
    quantity_available: int | None


@dataclass(frozen=True, slots=True)
class PackageSpec:
    source_id: str
    name: str
    dimensions_mm: Dimensions3D
    quantity: int
    weight_kg: Decimal | None
    priority: int | None
    rotation_allowed: bool


@dataclass(frozen=True, slots=True)
class ContainerInstance:
    instance_id: str
    source_id: str
    instance_index: int
    container_index: int
    name: str
    dimensions_mm: Dimensions3D
    max_weight_kg: Decimal | None


@dataclass(frozen=True, slots=True)
class PackageInstance:
    instance_id: str
    source_id: str
    instance_index: int
    item_index: int
    name: str
    dimensions_mm: Dimensions3D
    weight_kg: Decimal | None
    priority: int | None
    rotation_allowed: bool


@dataclass(frozen=True, slots=True)
class PackingRequest:
    containers: tuple[ContainerInstance, ...]
    packages: tuple[PackageInstance, ...]
    strategy_id: str
    run_id: str | None = None
    configuration: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class Orientation:
    identifier: str
    dimensions: Dimensions3D


class UnplacedReason(StrEnum):
    CAPACITY_EXHAUSTED = "CAPACITY_EXHAUSTED"
    WEIGHT_LIMIT_EXCEEDED = "WEIGHT_LIMIT_EXCEEDED"
    HEURISTIC_PLACEMENT_FAILED = "HEURISTIC_PLACEMENT_FAILED"


@dataclass(frozen=True, slots=True)
class Placement:
    item_instance_id: str
    item_index: int
    container_instance_id: str
    container_index: int
    x: Decimal
    y: Decimal
    z: Decimal
    oriented_dimensions: Dimensions3D
    orientation_id: str


@dataclass(frozen=True, slots=True)
class UnplacedPackage:
    item_instance_id: str
    item_index: int
    reason: UnplacedReason


@dataclass(frozen=True, slots=True)
class ContainerSummary:
    container_instance_id: str
    container_index: int
    source_id: str
    name: str
    dimensions_mm: Dimensions3D
    max_weight_kg: Decimal | None
    placed_count: int
    known_weight_total_kg: Decimal
    actual_weight_total_kg: Decimal | None
    weight_validation_status: Literal["passed", "failed", "unknown"]


@dataclass(frozen=True, slots=True)
class ValidationReport:
    valid: bool
    errors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PackingResult:
    run_id: str | None
    strategy_id: str
    placements: tuple[Placement, ...]
    unplaced: tuple[UnplacedPackage, ...]
    containers: tuple[ContainerSummary, ...]
    validation: ValidationReport
