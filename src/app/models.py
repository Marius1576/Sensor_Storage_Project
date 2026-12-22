from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Sensor(Base):
    __tablename__ = "sensors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    location: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    readings: Mapped[list["ReadingRaw"]] = relationship(back_populates="sensor", cascade="all, delete-orphan")


class ReadingRaw(Base):
    __tablename__ = "readings_raw"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False, index=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    sensor: Mapped[Sensor] = relationship(back_populates="readings")

    __table_args__ = (
        Index("ix_raw_sensor_ts", "sensor_id", "ts"),
        UniqueConstraint("sensor_id", "ts", name="uq_raw_sensor_ts"),
    )


class ReadingRollup(Base):
    __tablename__ = "readings_rollup"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[str] = mapped_column(String(10), nullable=False)  # 1min, 1hour, 1day
    bucket_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    avg_value: Mapped[float] = mapped_column(Float, nullable=False)
    min_value: Mapped[float] = mapped_column(Float, nullable=False)
    max_value: Mapped[float] = mapped_column(Float, nullable=False)
    sum_value: Mapped[float] = mapped_column(Float, nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("sensor_id", "level", "bucket_start", name="uq_rollup_sensor_level_bucket"),
        Index("ix_rollup_sensor_level_bucket", "sensor_id", "level", "bucket_start"),
    )


class RollupState(Base):
    """Stores last rolled-up bucket boundary per sensor/level."""

    __tablename__ = "rollup_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sensor_id: Mapped[int] = mapped_column(ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False)
    source_level: Mapped[str] = mapped_column(String(10), nullable=False)  # raw, 1min, 1hour
    target_level: Mapped[str] = mapped_column(String(10), nullable=False)  # 1min, 1hour, 1day
    last_bucket_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("sensor_id", "source_level", "target_level", name="uq_rollup_state"),
    )
