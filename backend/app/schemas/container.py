from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, computed_field, field_validator, model_validator

from app.core.units import dimensions_to_millimeters, validate_stored_measurement

Unit = Literal["mm", "cm", "m", "in"]
_MAX_POSTGRES_INTEGER = 2_147_483_647


class ContainerCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    container_name: str = Field(min_length=1, max_length=160)
    length: Decimal
    width: Decimal
    height: Decimal
    unit: Unit = "cm"
    max_weight: Decimal | None = None
    quantity_available: StrictInt | None = Field(default=None, ge=1, le=_MAX_POSTGRES_INTEGER)

    @field_validator("container_name", mode="before")
    @classmethod
    def strip_container_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("length", "width", "height", "max_weight")
    @classmethod
    def validate_positive_storage_decimal(cls, value: Decimal | None) -> Decimal | None:
        return None if value is None else validate_stored_measurement(value)


class ContainerPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    container_name: str | None = Field(default=None, min_length=1, max_length=160)
    length: Decimal | None = None
    width: Decimal | None = None
    height: Decimal | None = None
    unit: Unit | None = None
    max_weight: Decimal | None = None
    quantity_available: StrictInt | None = Field(default=None, ge=1, le=_MAX_POSTGRES_INTEGER)

    @field_validator("container_name", mode="before")
    @classmethod
    def strip_container_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("length", "width", "height", "max_weight")
    @classmethod
    def validate_positive_storage_decimal(cls, value: Decimal | None) -> Decimal | None:
        return None if value is None else validate_stored_measurement(value)

    @model_validator(mode="after")
    def validate_patch_fields(self) -> ContainerPatch:
        if not self.model_fields_set:
            raise ValueError("At least one container field must be supplied.")
        for field in ("container_name", "length", "width", "height", "unit"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class ContainerPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    container_name: str
    length: Decimal
    width: Decimal
    height: Decimal
    unit: Unit
    max_weight: Decimal | None
    quantity_available: int | None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def canonical_dimensions_mm(self) -> dict[str, Decimal]:
        return dimensions_to_millimeters(self.length, self.width, self.height, self.unit)
