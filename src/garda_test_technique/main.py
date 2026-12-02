from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from .core.database import engine
from .repositories.json.scheduling import JsonSchedulingRepository
from .routers.shifts import router


def create_app(data_path: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if data_path is not None:
            app.state.scheduling_repository = JsonSchedulingRepository(data_path)
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
