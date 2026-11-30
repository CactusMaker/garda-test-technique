from asyncio import run
from datetime import UTC, datetime
from pathlib import Path

import pytest

from garda_test_technique.repositories.json_scheduling import JsonSchedulingRepository
from garda_test_technique.repositories.models.agent import Agent
from garda_test_technique.repositories.models.assigned_shift_window import (
    AssignedShiftWindow,
)
from garda_test_technique.repositories.models.assignment import Assignment
from garda_test_technique.repositories.models.scheduling_data import SchedulingData

SAMPLE_DATA = Path(__file__).resolve().parents[1] / "data" / "data.json"


def test_load_sample_and_resolve_assignment() -> None:
    repository = JsonSchedulingRepository(SAMPLE_DATA)

    agents = run(repository.list_agents())
    assert len(agents) == 3
    assert isinstance(agents[0], Agent)
    shift = run(repository.get_shift("shf_1"))
    assert shift is not None
    assert shift.site == "Warehouse 3, Dorval"
    assert shift.headcount == 2
    assert run(repository.get_shift("shf_2")) is not None
    assert run(repository.list_assigned_shift_windows()) == [
        AssignedShiftWindow(
            agent_id="agt_1",
            start=datetime(2026, 9, 15, 22, tzinfo=UTC),
            end=datetime(2026, 9, 16, 6, tzinfo=UTC),
        )
    ]


@pytest.mark.parametrize(
    ("shift_id", "agent_id", "message"),
    [
        ("missing", "agt_1", "unknown shift missing"),
        ("shf_1", "missing", "unknown agent missing"),
    ],
)
def test_reject_unresolved_assignment(
    tmp_path: Path, shift_id: str, agent_id: str, message: str
) -> None:
    data = SchedulingData.model_validate_json(SAMPLE_DATA.read_bytes())
    data.assignments.append(
        Assignment(id="invalid", shiftId=shift_id, agentId=agent_id)
    )
    path = tmp_path / "data.json"
    path.write_text(data.model_dump_json(by_alias=True), encoding="utf-8")

    with pytest.raises(ValueError, match=message):
        JsonSchedulingRepository(path)
