from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, computed_field, field_validator, model_validator

from app.core.units import dimensions_to_millimeters, validate_stored_measurement

Unit = Literal["mm", "cm", "m", "in"]
_MAX_POSTGRES_INTEGER = 2_147_483_647


class PackageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_name: str = Field(min_length=1, max_length=160)
    length: Decimal
    width: Decimal
    height: Decimal
    unit: Unit = "cm"
    quantity: StrictInt = Field(ge=1, le=_MAX_POSTGRES_INTEGER)
    weight: Decimal | None = None
    priority: StrictInt | None = Field(default=None, ge=0, le=_MAX_POSTGRES_INTEGER)
    rotation_allowed: StrictBool = True

    @field_validator("package_name", mode="before")
    @classmethod
    def strip_package_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("length", "width", "height", "weight")
    @classmethod
    def validate_positive_storage_decimal(cls, value: Decimal | None) -> Decimal | None:
        return None if value is None else validate_stored_measurement(value)


class PackagePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_name: str | None = Field(default=None, min_length=1, max_length=160)
    length: Decimal | None = None
    width: Decimal | None = None
    height: Decimal | None = None
    unit: Unit | None = None
    quantity: StrictInt | None = Field(default=None, ge=1, le=_MAX_POSTGRES_INTEGER)
    weight: Decimal | None = None
    priority: StrictInt | None = Field(default=None, ge=0, le=_MAX_POSTGRES_INTEGER)
    rotation_allowed: StrictBool | None = None

    @field_validator("package_name", mode="before")
    @classmethod
    def strip_package_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @field_validator("length", "width", "height", "weight")
    @classmethod
    def validate_positive_storage_decimal(cls, value: Decimal | None) -> Decimal | None:
        return None if value is None else validate_stored_measurement(value)

    @model_validator(mode="after")
    def validate_patch_fields(self) -> PackagePatch:
        if not self.model_fields_set:
            raise ValueError("At least one package field must be supplied.")
        for field in ("package_name", "length", "width", "height", "unit", "quantity", "rotation_allowed"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")
        return self


class PackagePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    package_name: str
    length: Decimal
    width: Decimal
    height: Decimal
    unit: Unit
    quantity: int
    weight: Decimal | None
    priority: int | None
    rotation_allowed: bool
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def canonical_dimensions_mm(self) -> dict[str, Decimal]:
        return dimensions_to_millimeters(self.length, self.width, self.height, self.unit)
