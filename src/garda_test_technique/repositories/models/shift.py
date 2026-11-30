from datetime import UTC, datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, Field, field_validator, model_validator


class Shift(BaseModel):
    id: str
    site: str
    start: AwareDatetime
    end: AwareDatetime
    required_qualifications: list[str] = Field(
        default_factory=list, alias="requiredQualifications"
    )
    headcount: int

    @field_validator("start", "end")
    @classmethod
    def normalize_to_utc(cls, value: datetime) -> datetime:
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_window(self) -> Self:
        if self.end <= self.start:
            raise ValueError(f"Shift {self.id} must end after it starts")
        return self
