from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from garda_test_technique.main import create_app

SAMPLE_DATA = Path(__file__).resolve().parents[1] / "data" / "data.json"


@pytest.mark.parametrize("shift_id", ["shf_1", "shf_2"])
def test_sample_shift_returns_only_marc(shift_id: str) -> None:
    with TestClient(create_app(SAMPLE_DATA)) as client:
        response = client.get(f"/api/shifts/{shift_id}/available-agents")

    assert response.status_code == 200
    assert response.json() == [{"id": "agt_3", "name": "Marc Tremblay"}]


def test_unknown_shift_returns_404() -> None:
    with TestClient(create_app(SAMPLE_DATA)) as client:
        response = client.get("/api/shifts/missing/available-agents")

    assert response.status_code == 404


def test_known_shift_without_available_agents_returns_empty_array(
    tmp_path: Path,
) -> None:
    path = tmp_path / "data.json"
    path.write_text(
        """{
            "agents": [],
            "shifts": [{
                "id": "shift", "site": "Site", "headcount": 1,
                "start": "2026-09-15T22:00:00Z", "end": "2026-09-16T06:00:00Z"
            }],
            "assignments": []
        }""",
        encoding="utf-8",
    )
    with TestClient(create_app(path)) as client:
        response = client.get("/api/shifts/shift/available-agents")

    assert response.status_code == 200
    assert response.json() == []
