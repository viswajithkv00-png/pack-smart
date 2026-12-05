from __future__ import annotations

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

PackingStrategy = Literal[
    "first_fit_decreasing", "best_fit_decreasing", "largest_volume_first", "space_aware"
]


class PackingRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    container_definition_ids: list[UUID] = Field(min_length=1, max_length=50)
    package_definition_ids: list[UUID] = Field(min_length=1)
    strategy: PackingStrategy
    configuration: dict[str, object] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_request_shape(self) -> PackingRunCreate:
        if len(self.container_definition_ids) != len(set(self.container_definition_ids)):
            raise ValueError("Container definition IDs must be unique.")
        if len(self.package_definition_ids) != len(set(self.package_definition_ids)):
            raise ValueError("Package definition IDs must be unique.")
        if self.configuration:
            raise ValueError("No algorithm configuration options are currently supported.")
        return self


class DimensionsPublic(BaseModel):
    length: Decimal
    width: Decimal
    height: Decimal


class PackingPlacementPublic(BaseModel):
    item_index: int
    package_name: str
    container_index: int
    container_name: str
    x_mm: Decimal
    y_mm: Decimal
    z_mm: Decimal
    oriented_dimensions_mm: DimensionsPublic
    orientation: Literal["XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"]


class UnplacedPackagePublic(BaseModel):
    item_index: int
    package_name: str
    reason: Literal["CAPACITY_EXHAUSTED", "WEIGHT_LIMIT_EXCEEDED", "HEURISTIC_PLACEMENT_FAILED"]


class ContainerResultPublic(BaseModel):
    container_index: int
    container_name: str
    placed_count: int
    known_weight_total_kg: Decimal
    actual_weight_total_kg: Decimal | None
    weight_validation_status: Literal["passed", "failed", "unknown"]


class PackingRunPublic(BaseModel):
    id: UUID
    status: Literal["completed"]
    strategy: PackingStrategy
    total_package_instances: int
    containers_used: int
    execution_duration_ms: int
    containers: list[ContainerResultPublic]
    placements: list[PackingPlacementPublic]
    unplaced_packages: list[UnplacedPackagePublic]
    validation: Literal["passed"]
