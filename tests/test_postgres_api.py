import asyncio
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.schema import CreateSchema, DropSchema

from garda_test_technique.core.database import database_url
from garda_test_technique.core.dependencies import get_session
from garda_test_technique.main import create_app
from garda_test_technique.repositories.json.scheduling import JsonSchedulingRepository
from garda_test_technique.repositories.models.scheduling_data import SchedulingData
from garda_test_technique.repositories.postgres import Assignment, Base
from garda_test_technique.repositories.postgres.scheduling import (
    PostgresSchedulingRepository,
)
from scripts.import_json.import_scheduling import import_scheduling_data

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_POSTGRES_TESTS") != "1",
    reason="Set RUN_POSTGRES_TESTS=1 to use PostgreSQL with temporary test schemas.",
)
SAMPLE_DATA = Path(__file__).resolve().parents[1] / "data" / "data.json"


@asynccontextmanager
async def postgres_app() -> AsyncGenerator[FastAPI]:
    schema = f"test_{uuid4().hex}"
    admin_engine = create_async_engine(database_url, poolclass=NullPool)
    test_engine = create_async_engine(
        database_url,
        poolclass=NullPool,
        connect_args={"server_settings": {"search_path": schema, "lock_timeout": "5s"}},
    )
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with admin_engine.begin() as connection:
        await connection.execute(CreateSchema(schema))
    try:
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        data = await JsonSchedulingRepository(SAMPLE_DATA).load_snapshot()
        data.agents.append(data.agents[2].model_copy(update={"id": "agt_4"}))
        data.shifts.append(
            data.shifts[1].model_copy(
                update={
                    "id": "shf_3",
                    "start": data.shifts[1].start + timedelta(days=1),
                    "end": data.shifts[1].end + timedelta(days=1),
                }
            )
        )
        async with factory() as session:
            await import_scheduling_data(data, session)

        app = create_app()

        async def test_session() -> AsyncGenerator[AsyncSession]:
            async with factory() as session:
                yield session

        app.dependency_overrides[get_session] = test_session
        yield app
    finally:
        await test_engine.dispose()
        async with admin_engine.begin() as connection:
            await connection.execute(DropSchema(schema, cascade=True))
        await admin_engine.dispose()


def test_postgres_booking_persists_and_rejections_roll_back() -> None:
    async def exercise() -> None:
        async with postgres_app() as app:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                for shift, agent, status in (
                    ("missing", "agt_3", 404),
                    ("shf_2", "missing", 404),
                    ("shf_2", "agt_1", 422),
                    ("shf_2", "agt_2", 422),
                ):
                    response = await client.post(
                        f"/api/shifts/{shift}/assignments", json={"agentId": agent}
                    )
                    assert response.status_code == status
                response = await client.post(
                    "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
                )
                assert response.status_code == 201
                assert response.json() == {
                    "id": "asg_2",
                    "shiftId": "shf_2",
                    "agentId": "agt_3",
                }
                # A new client/request must observe the committed booking.
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                for shift in ("shf_1", "shf_2"):
                    response = await client.get(f"/api/shifts/{shift}/available-agents")
                    assert response.json() == [{"id": "agt_4", "name": "Marc Tremblay"}]
                response = await client.post(
                    "/api/shifts/shf_2/assignments", json={"agentId": "agt_4"}
                )
                assert response.status_code == 409
            # Check persisted rows through an independent session.
            async for session in app.dependency_overrides[get_session]():
                assert await session.scalar(select(func.count(Assignment.id))) == 2

    asyncio.run(exercise())


def test_postgres_failure_after_insert_rolls_back_and_releases_lock() -> None:
    original_save = PostgresSchedulingRepository.save

    async def failed_save(
        repository: PostgresSchedulingRepository, data: SchedulingData
    ) -> None:
        await original_save(repository, data)
        raise RuntimeError("Simulated failure after flushing assignment")

    async def exercise() -> None:
        async with (
            postgres_app() as app,
            AsyncClient(
                transport=ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://test",
            ) as client,
        ):
            with patch.object(PostgresSchedulingRepository, "save", failed_save):
                response = await client.post(
                    "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
                )
                assert response.status_code == 500
            async for session in app.dependency_overrides[get_session]():
                assert await session.scalar(select(func.count(Assignment.id))) == 1
            response = await client.post(
                "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
            )
            assert response.status_code == 201
            assert response.json()["id"] == "asg_2"

    asyncio.run(exercise())


def test_postgres_concurrent_nonoverlapping_bookings_have_distinct_ids() -> None:
    async def exercise() -> None:
        async with postgres_app() as app:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                responses = await asyncio.gather(
                    *(
                        client.post(
                            f"/api/shifts/{shift}/assignments",
                            json={"agentId": "agt_3"},
                        )
                        for shift in ("shf_2", "shf_3")
                    )
                )
                assert all(response.status_code == 201 for response in responses)
                assert {response.json()["id"] for response in responses} == {
                    "asg_2",
                    "asg_3",
                }
            async for session in app.dependency_overrides[get_session]():
                assert await session.scalar(select(func.count(Assignment.id))) == 3

    asyncio.run(exercise())


@pytest.mark.parametrize("overlapping", [False, True])
def test_postgres_concurrent_bookings(overlapping: bool) -> None:
    async def exercise() -> None:
        async with postgres_app() as app:
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                responses = await asyncio.gather(
                    client.post(
                        "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
                    ),
                    client.post(
                        f"/api/shifts/{'shf_1' if overlapping else 'shf_2'}/assignments",
                        json={"agentId": "agt_3" if overlapping else "agt_4"},
                    ),
                )
                assert sorted(response.status_code for response in responses) == [
                    201,
                    422 if overlapping else 409,
                ]
            async for session in app.dependency_overrides[get_session]():
                assert await session.scalar(select(func.count(Assignment.id))) == 2

    asyncio.run(exercise())
