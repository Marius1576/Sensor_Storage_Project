import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .config import settings
from .db import Base, engine, SessionLocal
from .routers import sensors, readings, rollup, stats
from .downsampling import run_rollup

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("sensor-app")

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


async def rollup_scheduler():
    """Background task: periodically aggregate raw data into rollup levels."""
    while True:
        try:
            async with SessionLocal() as db:
                result = await run_rollup(db)
                logger.info("Scheduled rollup completed: %s", result)
        except Exception as e:
            logger.exception("Rollup scheduler error: %s", e)
        await asyncio.sleep(settings.rollup_interval_seconds)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ready")

    task = asyncio.create_task(rollup_scheduler())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(sensors.router)
app.include_router(readings.router)
app.include_router(rollup.router)
app.include_router(stats.router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {"title": "Дашборд"})


@app.get("/sensors", response_class=HTMLResponse)
async def sensors_page(request: Request):
    return templates.TemplateResponse(request, "sensors.html", {"title": "Датчики"})


@app.get("/readings", response_class=HTMLResponse)
async def readings_page(request: Request):
    return templates.TemplateResponse(request, "readings.html", {"title": "Показания"})


@app.get("/metrics", response_class=HTMLResponse)
async def metrics_page(request: Request):
    return templates.TemplateResponse(request, "metrics.html", {"title": "Метрики хранилища"})
