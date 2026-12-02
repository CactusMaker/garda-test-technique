import asyncio
import os
import threading
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from garda_test_technique.main import create_app
from garda_test_technique.repositories.json.scheduling import JsonSchedulingRepository
from garda_test_technique.repositories.models.assignment import Assignment
from garda_test_technique.repositories.models.scheduling_data import SchedulingData
from garda_test_technique.services.booking import BookingService

SAMPLE_DATA = Path(__file__).resolve().parents[1] / "data" / "data.json"


@pytest.fixture
def data_path(tmp_path: Path) -> Path:
    path = tmp_path / "data.json"
    path.write_bytes(SAMPLE_DATA.read_bytes())
    return path


def test_booking_persists_and_updates_both_shifts(data_path: Path) -> None:
    with TestClient(create_app(data_path)) as client:
        response = client.post(
            "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
        )
        assert response.status_code == 201
        assert response.json() == {
            "id": "asg_2",
            "shiftId": "shf_2",
            "agentId": "agt_3",
        }
        data = SchedulingData.model_validate_json(data_path.read_bytes())
        assert data.assignments[-1] == Assignment(
            id="asg_2", shiftId="shf_2", agentId="agt_3"
        )
        for shift in ("shf_1", "shf_2"):
            assert client.get(f"/api/shifts/{shift}/available-agents").json() == []
    with TestClient(create_app(data_path)) as client:
        assert client.get("/api/shifts/shf_2/available-agents").json() == []
        assert (
            client.post(
                "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
            ).status_code
            == 409
        )


@pytest.mark.parametrize(
    ("shift", "body", "status"),
    [
        ("missing", {"agentId": "agt_3"}, 404),
        ("shf_2", {"agentId": "missing"}, 404),
        ("shf_2", {"agentId": "agt_1"}, 422),
        ("shf_2", {"agentId": "agt_2"}, 422),
        ("shf_2", {}, 422),
        ("shf_2", {"agentId": None}, 422),
        ("shf_2", {"agentId": 3}, 422),
        ("shf_2", [], 422),
    ],
)
def test_rejections_do_not_write(
    data_path: Path, shift: str, body: dict[str, object] | list[object], status: int
) -> None:
    original = data_path.read_bytes()
    with TestClient(create_app(data_path)) as client:
        assert (
            client.post(f"/api/shifts/{shift}/assignments", json=body).status_code
            == status
        )
    assert data_path.read_bytes() == original


def test_full_shift_precedence_and_get_has_no_capacity_filter(data_path: Path) -> None:
    data = SchedulingData.model_validate_json(data_path.read_bytes())
    data.shifts[1].headcount = 0
    data_path.write_text(data.model_dump_json(by_alias=True), encoding="utf-8")
    original = data_path.read_bytes()
    with TestClient(create_app(data_path)) as client:
        for agent, status in (("missing", 404), ("agt_2", 409), ("agt_3", 409)):
            assert (
                client.post(
                    "/api/shifts/shf_2/assignments", json={"agentId": agent}
                ).status_code
                == status
            )
        assert client.get("/api/shifts/shf_2/available-agents").json() == [
            {"id": "agt_3", "name": "Marc Tremblay"}
        ]
    assert data_path.read_bytes() == original


def test_fresh_file_reads_and_unrelated_agent_remains_available(
    data_path: Path,
) -> None:
    with TestClient(create_app(data_path)) as client:
        assert len(client.get("/api/shifts/shf_1/available-agents").json()) == 1
        data = SchedulingData.model_validate_json(data_path.read_bytes())
        data.agents.append(data.agents[2].model_copy(update={"id": "agt_4"}))
        data.assignments[0].id = "asg_41"
        data_path.write_text(data.model_dump_json(by_alias=True), encoding="utf-8")
        assert len(client.get("/api/shifts/shf_1/available-agents").json()) == 2
        response = client.post(
            "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
        )
        assert response.json()["id"] == "asg_42"
        assert client.get("/api/shifts/shf_1/available-agents").json() == [
            {"id": "agt_4", "name": "Marc Tremblay"}
        ]


@pytest.mark.parametrize("overlapping", [False, True])
def test_concurrent_requests_are_serialized(data_path: Path, overlapping: bool) -> None:
    data = SchedulingData.model_validate_json(data_path.read_bytes())
    data.agents.append(data.agents[2].model_copy(update={"id": "agt_4"}))
    data_path.write_text(data.model_dump_json(by_alias=True), encoding="utf-8")
    app = create_app(data_path)

    async def exercise() -> None:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            responses = await asyncio.gather(
                client.post("/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}),
                client.post(
                    f"/api/shifts/{'shf_1' if overlapping else 'shf_2'}/assignments",
                    json={"agentId": "agt_3" if overlapping else "agt_4"},
                ),
            )
            assert sorted(r.status_code for r in responses) == [
                201,
                422 if overlapping else 409,
            ]

    asyncio.run(exercise())
    assert (
        len(SchedulingData.model_validate_json(data_path.read_bytes()).assignments) == 2
    )


def test_failed_save_preserves_file_cleans_temp_and_releases_lock(
    data_path: Path,
) -> None:
    original = data_path.read_bytes()
    with TestClient(create_app(data_path), raise_server_exceptions=False) as client:
        with patch.object(os, "replace", side_effect=OSError("Cannot replace")):
            assert (
                client.post(
                    "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
                ).status_code
                == 500
            )
        assert data_path.read_bytes() == original
        assert list(data_path.parent.iterdir()) == [data_path]
        assert (
            client.post(
                "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
            ).status_code
            == 201
        )


def test_cancelled_save_holds_lock_until_worker_finishes(data_path: Path) -> None:
    repository = JsonSchedulingRepository(data_path)
    service = BookingService(repository)
    started = threading.Event()
    release = threading.Event()
    replace = os.replace

    def slow_replace(source: Path, destination: Path) -> None:
        started.set()
        if not release.wait(timeout=5):
            raise TimeoutError("Test did not release worker")
        replace(source, destination)

    async def exercise() -> None:
        with patch.object(os, "replace", side_effect=slow_replace):
            first = asyncio.create_task(service.book("shf_2", "agt_3"))
            try:
                assert await asyncio.to_thread(started.wait, 5)
                first.cancel()
                # Give cancellation a turn to reach the shielded worker.
                await asyncio.sleep(0)
                first.cancel()

                async def read_next() -> SchedulingData:
                    async with repository.booking() as data:
                        return data

                second = asyncio.create_task(read_next())
                await asyncio.sleep(0)
                assert not first.done()
                assert not second.done()
            finally:
                release.set()
            with pytest.raises(asyncio.CancelledError):
                await first
            data = await asyncio.wait_for(second, timeout=5)
            assert len(data.assignments) == 2

    asyncio.run(exercise())


def test_invalid_file_is_server_error_instead_of_cached_data(data_path: Path) -> None:
    with TestClient(create_app(data_path), raise_server_exceptions=False) as client:
        assert client.get("/api/shifts/shf_1/available-agents").status_code == 200
        data_path.write_text("invalid JSON", encoding="utf-8")
        assert client.get("/api/shifts/shf_1/available-agents").status_code == 500
        assert (
            client.post(
                "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
            ).status_code
            == 500
        )
        assert data_path.read_text(encoding="utf-8") == "invalid JSON"


def test_each_operation_loads_one_snapshot(data_path: Path) -> None:
    app = create_app(data_path)
    repository = JsonSchedulingRepository(data_path)

    async def exercise() -> None:
        async with app.router.lifespan_context(app):
            app.state.scheduling_repository = repository
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                with patch.object(
                    repository, "load_snapshot", wraps=repository.load_snapshot
                ) as load:
                    assert (
                        await client.get("/api/shifts/shf_1/available-agents")
                    ).status_code == 200
                    assert load.await_count == 1
                    load.reset_mock()
                    assert (
                        await client.post(
                            "/api/shifts/shf_2/assignments", json={"agentId": "agt_3"}
                        )
                    ).status_code == 201
                    assert load.await_count == 1

    asyncio.run(exercise())
