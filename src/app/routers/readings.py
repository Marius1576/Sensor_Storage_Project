from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, and_, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert as pg_insert

from ..db import get_db
from ..models import Sensor, ReadingRaw, ReadingRollup
from ..schemas import ReadingCreate, ReadingBatchCreate, ReadingOut, RollupOut
from ..security import require_api_key

router = APIRouter(prefix="/api/readings", tags=["readings"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.post("", dependencies=[Depends(require_api_key)])
async def create_reading(payload: ReadingCreate, db: AsyncSession = Depends(get_db)):
    sensor = await db.get(Sensor, payload.sensor_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    stmt = pg_insert(ReadingRaw).values(
        sensor_id=payload.sensor_id,
        ts=_ensure_utc(payload.ts),
        value=payload.value,
    ).on_conflict_do_nothing(index_elements=["sensor_id", "ts"])
    await db.execute(stmt)
    await db.commit()
    return {"status": "ok"}


@router.post("/batch", dependencies=[Depends(require_api_key)])
async def create_readings_batch(payload: ReadingBatchCreate, db: AsyncSession = Depends(get_db)):
    if not payload.readings:
        return {"status": "ok", "inserted": 0}
    sensor_ids = {r.sensor_id for r in payload.readings}
    res = await db.execute(select(Sensor.id).where(Sensor.id.in_(sensor_ids)))
    existing_ids = set(res.scalars().all())
    missing = sensor_ids - existing_ids
    if missing:
        raise HTTPException(status_code=404, detail=f"Sensors not found: {sorted(missing)}")

    values = [
        {"sensor_id": r.sensor_id, "ts": _ensure_utc(r.ts), "value": r.value}
        for r in payload.readings
    ]
    stmt = pg_insert(ReadingRaw).values(values).on_conflict_do_nothing(index_elements=["sensor_id", "ts"])
    result = await db.execute(stmt)
    await db.commit()
    return {"status": "ok", "inserted": result.rowcount or 0}


@router.get("")
async def get_readings(
    sensor_id: int = Query(...),
    from_ts: Optional[datetime] = Query(None, alias="from"),
    to_ts: Optional[datetime] = Query(None, alias="to"),
    level: str = Query("raw", pattern="^(raw|1min|1hour|1day)$"),
    limit: int = Query(5000, ge=1, le=20000),
    db: AsyncSession = Depends(get_db),
):
    sensor = await db.get(Sensor, sensor_id)
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")

    if level == "raw":
        q = select(ReadingRaw.ts, ReadingRaw.value).where(ReadingRaw.sensor_id == sensor_id)
        if from_ts:
            q = q.where(ReadingRaw.ts >= _ensure_utc(from_ts))
        if to_ts:
            q = q.where(ReadingRaw.ts <= _ensure_utc(to_ts))
        q = q.order_by(ReadingRaw.ts).limit(limit)
        res = await db.execute(q)
        rows = [{"ts": r.ts.isoformat(), "value": r.value} for r in res.all()]
        return {"sensor_id": sensor_id, "level": level, "count": len(rows), "items": rows}
    else:
        q = select(
            ReadingRollup.bucket_start,
            ReadingRollup.avg_value,
            ReadingRollup.min_value,
            ReadingRollup.max_value,
            ReadingRollup.count,
        ).where(
            and_(ReadingRollup.sensor_id == sensor_id, ReadingRollup.level == level)
        )
        if from_ts:
            q = q.where(ReadingRollup.bucket_start >= _ensure_utc(from_ts))
        if to_ts:
            q = q.where(ReadingRollup.bucket_start <= _ensure_utc(to_ts))
        q = q.order_by(ReadingRollup.bucket_start).limit(limit)
        res = await db.execute(q)
        rows = [
            {
                "ts": r.bucket_start.isoformat(),
                "avg": r.avg_value,
                "min": r.min_value,
                "max": r.max_value,
                "count": r.count,
            }
            for r in res.all()
        ]
        return {"sensor_id": sensor_id, "level": level, "count": len(rows), "items": rows}
