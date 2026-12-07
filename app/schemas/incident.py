
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


ValidationStatus = Literal[
    "pending_review",
    "under_review",
    "validated",
    "rejected",
    "needs_more_information",
]


class IncidentCreate(BaseModel):
    """Validated input for submitting a new crime incident."""

    model_config = ConfigDict(extra="forbid")

    category_id: int = Field(gt=0)
    description: str | None = Field(default=None, max_length=10000)
    incident_date: date | None = None

    state_id: int | None = Field(default=None, gt=0)
    district_id: int | None = Field(default=None, gt=0)

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_location(self):
        if self.district_id is not None and self.state_id is None:
            raise ValueError("A state is required when a district is provided.")

        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("Latitude and longitude must be provided together.")

        return self


class IncidentUpdate(BaseModel):
    """Partial incident update. Only explicitly supplied fields are updated."""

    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=10000)
    incident_date: date | None = None

    state_id: int | None = Field(default=None, gt=0)
    district_id: int | None = Field(default=None, gt=0)

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def validate_coordinate_pair(self):
        supplied = self.model_fields_set

        if (
            "latitude" in supplied
            and "longitude" in supplied
            and (self.latitude is None) != (self.longitude is None)
        ):
            raise ValueError("Latitude and longitude must be provided together.")

        return self


class IncidentResponse(BaseModel):
    """Safe incident representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_number: str
    category_id: int
    description: str | None
    incident_date: date | None
    state_id: int | None
    district_id: int | None
    latitude: float | None
    longitude: float | None
    created_by_id: int | None
    validation_status: ValidationStatus
    created_at: datetime


class IncidentListResponse(BaseModel):
    """Paginated incident listing."""

    offset: int
    limit: int
    returned: int
    total: int
    incidents: list[IncidentResponse]
