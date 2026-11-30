from asyncio import run
from pathlib import Path

import pytest

from garda_test_technique.repositories.json_scheduling import JsonSchedulingRepository
from garda_test_technique.repositories.models.agent import Agent
from garda_test_technique.repositories.models.assignment import Assignment
from garda_test_technique.repositories.models.scheduling_data import SchedulingData

SAMPLE_DATA = Path(__file__).resolve().parents[1] / "data" / "data.json"


def test_load_sample_and_resolve_assignment() -> None:
    repository = JsonSchedulingRepository(SAMPLE_DATA)

    data = run(repository.load_snapshot())
    assert len(data.agents) == 3
    assert isinstance(data.agents[0], Agent)
    shift = next(shift for shift in data.shifts if shift.id == "shf_1")
    assert shift.site == "Warehouse 3, Dorval"
    assert shift.headcount == 2
    assert {shift.id for shift in data.shifts} == {"shf_1", "shf_2"}
    assert data.assignments == [
        Assignment(id="asg_1", shiftId="shf_1", agentId="agt_1")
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
        run(JsonSchedulingRepository(path).load_snapshot())
