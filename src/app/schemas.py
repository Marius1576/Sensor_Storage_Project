from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict


class SensorCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, examples=["temperature_boiler"])
    type: str = Field(..., min_length=1, max_length=50, examples=["temperature"])
    unit: str = Field(..., min_length=1, max_length=20, examples=["C"])
    location: str = Field("", max_length=120, examples=["Boiler room, line A"])
    description: str = Field("", max_length=255)


class SensorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    unit: str
    location: str
    description: str
    created_at: datetime


class ReadingCreate(BaseModel):
    sensor_id: int
    ts: datetime
    value: float


class ReadingBatchCreate(BaseModel):
    readings: list[ReadingCreate]


class ReadingOut(BaseModel):
    sensor_id: int
    ts: datetime
    value: float


class RollupOut(BaseModel):
    sensor_id: int
    level: str
    bucket_start: datetime
    avg_value: float
    min_value: float
    max_value: float
    sum_value: float
    count: int


class RollupRunRequest(BaseModel):
    sensor_id: Optional[int] = None
    levels: list[str] = Field(default_factory=lambda: ["1min", "1hour", "1day"])


class StorageStats(BaseModel):
    raw_count: int
    rollup_count: int
    raw_size_bytes: int
    rollup_size_bytes: int
    total_size_bytes: int
    raw_size_pretty: str
    rollup_size_pretty: str
    total_size_pretty: str
    sensors_count: int
    per_level: dict
