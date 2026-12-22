from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..downsampling import run_rollup
from ..schemas import RollupRunRequest
from ..security import require_api_key

router = APIRouter(prefix="/api/rollup", tags=["rollup"])


@router.post("/run", dependencies=[Depends(require_api_key)])
async def run_rollup_endpoint(payload: RollupRunRequest, db: AsyncSession = Depends(get_db)):
    stats = await run_rollup(db, sensor_id=payload.sensor_id, levels=payload.levels)
    return {"status": "ok", **stats}
