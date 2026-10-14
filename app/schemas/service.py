from datetime import datetime

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator


class ServiceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    url: AnyHttpUrl = Field(max_length=500)
    expected_status: int = Field(default=200, ge=100, le=599)
    latency_threshold_ms: float = Field(default=1000.0, gt=0, le=60000)

    @field_validator("name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name must not be blank")
        return cleaned


class ServiceStatus(BaseModel):
    is_up: bool
    status_code: int | None = None
    response_time_ms: float | None = None
    checked_at: datetime
    cached: bool = False


class ServiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    url: str
    expected_status: int
    latency_threshold_ms: float
    created_at: datetime
    status: ServiceStatus | None = None
    uptime_percent: float | None = None


class HealthCheckRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_id: int
    status_code: int | None
    response_time_ms: float
    is_up: bool
    error: str | None
    checked_at: datetime
