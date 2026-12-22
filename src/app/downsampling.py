from datetime import datetime, timedelta, timezone
from typing import Iterable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .config import settings

# Level configuration: target_level -> (source_level, bucket_interval_sql, bucket_interval_timedelta)
LEVEL_CONFIG = {
    "1min": {"source": "raw", "interval": timedelta(minutes=1), "trunc": "minute"},
    "1hour": {"source": "1min", "interval": timedelta(hours=1), "trunc": "hour"},
    "1day": {"source": "1hour", "interval": timedelta(days=1), "trunc": "day"},
}

RETENTION_BY_LEVEL = {
    "raw": lambda: settings.raw_retention_days,
    "1min": lambda: settings.minute_retention_days,
    "1hour": lambda: settings.hour_retention_days,
    "1day": lambda: settings.day_retention_days,
}


def floor_dt(dt: datetime, level: str) -> datetime:
    """Floor datetime to bucket start for the given level."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    if level == "1min":
        return dt.replace(second=0, microsecond=0)
    if level == "1hour":
        return dt.replace(minute=0, second=0, microsecond=0)
    if level == "1day":
        return dt.replace(hour=0, minute=0, second=0, microsecond=0)
    raise ValueError(f"Unknown level: {level}")


def safe_start(now: datetime, source_level: str, target_level: str) -> datetime:
    """First complete target bucket wholly within the source retention window.

    A bucket crossing the cutoff must never overwrite an aggregate calculated
    before the source was partially removed by retention.
    """
    cutoff = now - timedelta(days=RETENTION_BY_LEVEL[source_level]())
    start = floor_dt(cutoff, target_level)
    if start < cutoff:
        start += LEVEL_CONFIG[target_level]["interval"]
    return start


async def rollup_raw_to_minute(db: AsyncSession, sensor_id: int | None = None) -> int:
    """Aggregate raw readings into 1-minute rollups. Returns number of upserted rows."""
    params = {}
    sensor_filter = ""
    if sensor_id is not None:
        sensor_filter = "AND sensor_id = :sensor_id"
        params["sensor_id"] = sensor_id

    # Aggregate only completed minutes (exclude current minute)
    now = datetime.now(timezone.utc)
    current_bucket = floor_dt(now, "1min")
    start_bucket = safe_start(now, "raw", "1min")

    sql = text(
        f"""
        INSERT INTO readings_rollup (sensor_id, level, bucket_start, avg_value, min_value, max_value, sum_value, count)
        SELECT
            sensor_id,
            '1min' AS level,
            date_trunc('minute', ts) AS bucket_start,
            AVG(value) AS avg_value,
            MIN(value) AS min_value,
            MAX(value) AS max_value,
            SUM(value) AS sum_value,
            COUNT(*) AS count
        FROM readings_raw
         WHERE ts >= :start_bucket AND ts < :current_bucket {sensor_filter}
        GROUP BY sensor_id, date_trunc('minute', ts)
        ON CONFLICT (sensor_id, level, bucket_start)
        DO UPDATE SET
            avg_value = EXCLUDED.avg_value,
            min_value = EXCLUDED.min_value,
            max_value = EXCLUDED.max_value,
            sum_value = EXCLUDED.sum_value,
            count = EXCLUDED.count
        """
    )
    params["current_bucket"] = current_bucket
    params["start_bucket"] = start_bucket
    result = await db.execute(sql, params)
    return result.rowcount or 0


async def rollup_level(db: AsyncSession, source_level: str, target_level: str, sensor_id: int | None = None) -> int:
    """Aggregate rollup table from source_level to target_level."""
    trunc_map = {"1hour": "hour", "1day": "day"}
    trunc = trunc_map.get(target_level)
    if not trunc:
        raise ValueError(f"Unsupported target level: {target_level}")

    now = datetime.now(timezone.utc)
    current_bucket = floor_dt(now, target_level)
    start_bucket = safe_start(now, source_level, target_level)

    params = {"current_bucket": current_bucket, "start_bucket": start_bucket,
              "source_level": source_level, "target_level": target_level}
    sensor_filter = ""
    if sensor_id is not None:
        sensor_filter = "AND sensor_id = :sensor_id"
        params["sensor_id"] = sensor_id

    sql = text(
        f"""
        INSERT INTO readings_rollup (sensor_id, level, bucket_start, avg_value, min_value, max_value, sum_value, count)
        SELECT
            sensor_id,
            :target_level AS level,
            date_trunc('{trunc}', bucket_start) AS bucket_start,
            SUM(avg_value * count) / NULLIF(SUM(count), 0) AS avg_value,
            MIN(min_value) AS min_value,
            MAX(max_value) AS max_value,
            SUM(sum_value) AS sum_value,
            SUM(count) AS count
        FROM readings_rollup
         WHERE level = :source_level AND bucket_start >= :start_bucket
           AND bucket_start < :current_bucket {sensor_filter}
        GROUP BY sensor_id, date_trunc('{trunc}', bucket_start)
        ON CONFLICT (sensor_id, level, bucket_start)
        DO UPDATE SET
            avg_value = EXCLUDED.avg_value,
            min_value = EXCLUDED.min_value,
            max_value = EXCLUDED.max_value,
            sum_value = EXCLUDED.sum_value,
            count = EXCLUDED.count
        """
    )
    result = await db.execute(sql, params)
    return result.rowcount or 0


async def apply_retention(db: AsyncSession) -> dict:
    """Delete data older than retention policy for each level."""
    now = datetime.now(timezone.utc)
    deleted = {}

    # raw
    raw_cutoff = now - timedelta(days=settings.raw_retention_days)
    res = await db.execute(text("DELETE FROM readings_raw WHERE ts < :cutoff"), {"cutoff": raw_cutoff})
    deleted["raw"] = res.rowcount or 0

    # rollups
    for level, days_fn in [("1min", settings.minute_retention_days), ("1hour", settings.hour_retention_days), ("1day", settings.day_retention_days)]:
        cutoff = now - timedelta(days=days_fn)
        res = await db.execute(
            text("DELETE FROM readings_rollup WHERE level = :level AND bucket_start < :cutoff"),
            {"level": level, "cutoff": cutoff},
        )
        deleted[level] = res.rowcount or 0

    return deleted


async def run_rollup(db: AsyncSession, sensor_id: int | None = None, levels: Iterable[str] | None = None) -> dict:
    """Run rollup pipeline. Order matters: raw->1min, 1min->1hour, 1hour->1day."""
    levels = list(levels) if levels is not None else ["1min", "1hour", "1day"]
    if not set(levels).issubset(LEVEL_CONFIG):
        raise ValueError(f"Unsupported rollup levels: {levels}")
    stats = {"rolled_up": {}, "deleted": {}}

    try:
        # Serialise scheduler and manual runs (including runs from other workers).
        await db.execute(text("SELECT pg_advisory_xact_lock(504227, 1)"))
        await db.execute(text("SET LOCAL TIME ZONE 'UTC'"))
        if "1min" in levels:
            stats["rolled_up"]["1min"] = await rollup_raw_to_minute(db, sensor_id=sensor_id)
        if "1hour" in levels:
            stats["rolled_up"]["1hour"] = await rollup_level(db, "1min", "1hour", sensor_id=sensor_id)
        if "1day" in levels:
            stats["rolled_up"]["1day"] = await rollup_level(db, "1hour", "1day", sensor_id=sensor_id)

        # Manual partial runs must not delete source rows for levels not built.
        if sensor_id is None and levels == ["1min", "1hour", "1day"]:
            stats["deleted"] = await apply_retention(db)
        await db.commit()
    except Exception:
        await db.rollback()
        raise
    return stats
