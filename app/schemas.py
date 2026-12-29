from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class MonitorCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    url: HttpUrl
    interval_minutes: int = Field(default=5, ge=1, le=1440)


class Credentials(BaseModel):
    email: str = Field(max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=64)


class MonitorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    url: str
    interval_minutes: int
    last_checked_at: datetime | None
    created_at: datetime


class CheckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    is_up: bool
    status_code: int | None
    response_ms: int | None
    error: str | None
    checked_at: datetime
