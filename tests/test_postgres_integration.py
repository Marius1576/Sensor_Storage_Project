"""Run against an isolated, temporary PostgreSQL database (never the main DB)."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import psycopg2
import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.app.config import settings
from src.app.db import Base, get_db
from src.app.downsampling import floor_dt, run_rollup, safe_start
from src.app.main import app
from src.app.models import ReadingRaw, ReadingRollup, Sensor


@pytest_asyncio.fixture
async def database():
    base = make_url(os.environ.get("DATABASE_URL", settings.database_url))
    name = "test_sensors_" + uuid.uuid4().hex[:12]
    admin = psycopg2.connect(host=base.host, port=base.port or 5432,
                             user=base.username, password=base.password, dbname="postgres")
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'CREATE DATABASE "{name}"')
    engine = create_async_engine(base.set(database=name), pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async def test_db():
            async with factory() as session:
                yield session

        app.dependency_overrides[get_db] = test_db
        yield factory
    finally:
        app.dependency_overrides.pop(get_db, None)
        await engine.dispose()
        with admin.cursor() as cur:
            cur.execute(f'DROP DATABASE "{name}" WITH (FORCE)')
        admin.close()


@pytest.mark.asyncio
async def test_api_roundtrip_and_auth(database):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://test") as client:
        assert (await client.get("/api/health")).json()["status"] == "ok"
        payload = {"name": "integration_temperature", "type": "temperature",
                   "unit": "C", "location": "boiler"}
        assert (await client.post("/api/sensors", json=payload)).status_code == 422
        assert (await client.post("/api/sensors", json=payload,
                                  headers={"X-API-Key": "wrong"})).status_code == 401
        response = await client.post("/api/sensors", json=payload,
                                     headers={"X-API-Key": settings.api_key})
        assert response.status_code in (200, 201), response.text
        sensor_id = response.json()["id"]
        moment = (datetime.now(timezone.utc) - timedelta(minutes=3)).replace(second=5, microsecond=0)
        point = {"sensor_id": sensor_id, "ts": moment.isoformat(), "value": 79.0}
        for _ in range(2):
            assert (await client.post("/api/readings", json=point,
                                      headers={"X-API-Key": settings.api_key})).status_code == 200
        response = await client.get("/api/readings", params={"sensor_id": sensor_id})
        assert response.status_code == 200 and response.json()["count"] == 1
        assert (await client.get("/api/readings", params={"sensor_id": sensor_id,
                                                           "level": "5min"})).status_code == 422
        response = await client.post("/api/rollup/run", json={"sensor_id": sensor_id,
                                                               "levels": ["1min"]},
                                     headers={"X-API-Key": settings.api_key})
        assert response.status_code == 200, response.text
        response = await client.get("/api/readings", params={"sensor_id": sensor_id,
                                                               "level": "1min"})
        assert response.status_code == 200 and response.json()["items"][0]["count"] == 1
        assert (await client.get("/")).status_code == 200
        assert (await client.get("/readings")).status_code == 200


@pytest.mark.asyncio
async def test_retention_cannot_overwrite_historical_aggregate(database):
    """Source rows remaining on a retention boundary must not shrink old rollups."""
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=settings.minute_retention_days)
    affected_hour = floor_dt(cutoff, "1hour")
    assert safe_start(now, "1min", "1hour") > affected_hour
    async with database() as db:
        sensor = Sensor(name="historical", type="temperature", unit="C", location="",
                        description="")
        db.add(sensor)
        await db.flush()
        db.add(ReadingRollup(sensor_id=sensor.id, level="1hour",
                             bucket_start=affected_hour, avg_value=25,
                             min_value=10, max_value=40, sum_value=1500, count=60))
        # A partial surviving source for the same hour, after older rows expired.
        db.add(ReadingRollup(sensor_id=sensor.id, level="1min",
                             bucket_start=affected_hour + timedelta(minutes=59),
                             avg_value=100, min_value=100, max_value=100,
                             sum_value=100, count=1))
        await db.commit()
        await run_rollup(db, sensor_id=sensor.id, levels=["1hour"])
        await run_rollup(db, sensor_id=sensor.id, levels=["1hour"])
        saved = (await db.execute(select(ReadingRollup).where(
            ReadingRollup.sensor_id == sensor.id, ReadingRollup.level == "1hour",
            ReadingRollup.bucket_start == affected_hour))).scalar_one()
        assert (saved.count, saved.sum_value, saved.avg_value) == (60, 1500, 25)


@pytest.mark.asyncio
async def test_raw_boundary_does_not_replace_minute(database):
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=settings.raw_retention_days)
    affected_minute = floor_dt(cutoff, "1min")
    if affected_minute == cutoff:
        pytest.skip("Exactly on minute boundary; retry the test later")
    async with database() as db:
        sensor = Sensor(name="raw_boundary", type="temperature", unit="C",
                        location="", description="")
        db.add(sensor)
        await db.flush()
        db.add(ReadingRollup(sensor_id=sensor.id, level="1min",
                             bucket_start=affected_minute, avg_value=20,
                             min_value=10, max_value=30, sum_value=1200, count=60))
        db.add(ReadingRaw(sensor_id=sensor.id, ts=cutoff + timedelta(seconds=1), value=99))
        await db.commit()
        await run_rollup(db, sensor_id=sensor.id, levels=["1min"])
        saved = (await db.execute(select(ReadingRollup).where(
            ReadingRollup.sensor_id == sensor.id, ReadingRollup.level == "1min",
            ReadingRollup.bucket_start == affected_minute))).scalar_one()
        assert saved.count == 60 and saved.avg_value == 20
