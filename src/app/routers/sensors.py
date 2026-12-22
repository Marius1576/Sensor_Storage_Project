from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..models import Sensor, ReadingRaw, ReadingRollup
from ..schemas import SensorCreate, SensorOut
from ..security import require_api_key

router = APIRouter(prefix="/api/sensors", tags=["sensors"])


@router.post("", response_model=SensorOut, dependencies=[Depends(require_api_key)])
async def create_sensor(payload: SensorCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Sensor).where(Sensor.name == payload.name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Sensor with this name already exists")
    sensor = Sensor(**payload.model_dump())
    db.add(sensor)
    await db.commit()
    await db.refresh(sensor)
    return sensor


@router.get("", response_model=list[SensorOut])
async def list_sensors(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Sensor).order_by(Sensor.id))
    return list(res.scalars().all())


@router.get("/{sensor_id}", response_model=SensorOut)
async def get_sensor(sensor_id: int, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = res.scalar_one_or_none()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    return sensor


@router.delete("/{sensor_id}", dependencies=[Depends(require_api_key)])
async def delete_sensor(sensor_id: int, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Sensor).where(Sensor.id == sensor_id))
    sensor = res.scalar_one_or_none()
    if not sensor:
        raise HTTPException(status_code=404, detail="Sensor not found")
    await db.delete(sensor)
    await db.commit()
    return {"status": "deleted", "id": sensor_id}
