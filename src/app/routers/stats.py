from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db

router = APIRouter(prefix="/api/stats", tags=["stats"])


def _pretty_size(nbytes: int) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(nbytes)
    for u in units:
        if size < 1024 or u == units[-1]:
            return f"{size:.2f} {u}"
        size /= 1024
    return f"{nbytes} B"


@router.get("/storage")
async def storage_stats(db: AsyncSession = Depends(get_db)):
    # counts
    raw_count = (await db.execute(text("SELECT COUNT(*) FROM readings_raw"))).scalar_one()
    rollup_count = (await db.execute(text("SELECT COUNT(*) FROM readings_rollup"))).scalar_one()
    sensors_count = (await db.execute(text("SELECT COUNT(*) FROM sensors"))).scalar_one()

    # sizes
    raw_size = (await db.execute(text("SELECT pg_total_relation_size('readings_raw')"))).scalar_one() or 0
    rollup_size = (await db.execute(text("SELECT pg_total_relation_size('readings_rollup')"))).scalar_one() or 0
    total = raw_size + rollup_size

    # per level counts
    per_level_rows = (await db.execute(
        text("SELECT level, COUNT(*) AS cnt FROM readings_rollup GROUP BY level ORDER BY level")
    )).all()
    per_level = {row.level: row.cnt for row in per_level_rows}
    per_level["raw"] = raw_count

    # per sensor raw counts
    per_sensor_rows = (await db.execute(text(
        """
        SELECT s.id, s.name, s.unit,
               (SELECT COUNT(*) FROM readings_raw r WHERE r.sensor_id = s.id) AS raw_count,
               (SELECT COUNT(*) FROM readings_rollup rr WHERE rr.sensor_id = s.id) AS rollup_count
        FROM sensors s
        ORDER BY s.id
        """
    ))).all()
    per_sensor = [
        {
            "id": r.id, "name": r.name, "unit": r.unit,
            "raw_count": r.raw_count, "rollup_count": r.rollup_count
        } for r in per_sensor_rows
    ]

    return {
        "sensors_count": sensors_count,
        "raw_count": raw_count,
        "rollup_count": rollup_count,
        "raw_size_bytes": raw_size,
        "rollup_size_bytes": rollup_size,
        "total_size_bytes": total,
        "raw_size_pretty": _pretty_size(raw_size),
        "rollup_size_pretty": _pretty_size(rollup_size),
        "total_size_pretty": _pretty_size(total),
        "per_level": per_level,
        "per_sensor": per_sensor,
    }
