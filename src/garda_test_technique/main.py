from asyncio import to_thread
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from .repositories.json_scheduling import JsonSchedulingRepository
from .routers.shifts import router


def create_app(data_path: Path = Path("data/data.json")) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        app.state.scheduling_repository = await to_thread(
            JsonSchedulingRepository, data_path
        )
        yield

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
