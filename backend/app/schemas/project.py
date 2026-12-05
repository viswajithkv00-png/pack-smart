from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)

    @field_validator("project_name", mode="before")
    @classmethod
    def strip_project_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ProjectPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_name: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "archived"] | None = None

    @field_validator("project_name", mode="before")
    @classmethod
    def strip_project_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_nonempty_patch(self) -> ProjectPatch:
        if not self.model_fields_set:
            raise ValueError("At least one project field must be supplied.")
        if "project_name" in self.model_fields_set and self.project_name is None:
            raise ValueError("Project name cannot be null.")
        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("Project status cannot be null.")
        return self


class ProjectPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_name: str
    description: str | None
    status: Literal["active", "archived"]
    created_at: datetime
    updated_at: datetime
