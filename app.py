from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routes import router
from broker.market_stream import market_stream
from analysis.premarket_scheduler import start_premarket_scheduler
from config import settings


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
    scheduler = start_premarket_scheduler()
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)
        market_stream.stop()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.include_router(router)
