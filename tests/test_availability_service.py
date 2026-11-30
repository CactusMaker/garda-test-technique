from asyncio import run
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime

import pytest

from garda_test_technique.domain.availability import AvailableAgent
from garda_test_technique.repositories.models.agent import Agent
from garda_test_technique.repositories.models.assigned_shift_window import (
    AssignedShiftWindow,
)
from garda_test_technique.repositories.models.assignment import Assignment
from garda_test_technique.repositories.models.qualification import Qualification
from garda_test_technique.repositories.models.scheduling_data import SchedulingData
from garda_test_technique.repositories.models.shift import Shift
from garda_test_technique.services.availability import AvailabilityService


class StubRepository:
    def __init__(
        self, shift: Shift, agents: list[Agent], windows: list[AssignedShiftWindow]
    ) -> None:
        self.shift = shift
        self.agents = agents
        self.windows = windows

    async def load_snapshot(self) -> SchedulingData:
        shifts = [self.shift]
        assignments: list[Assignment] = []
        for index, window in enumerate(self.windows):
            shift_id = f"booked_{index}"
            shifts.append(
                Shift(
                    id=shift_id,
                    site="Site",
                    start=window.start,
                    end=window.end,
                    headcount=1,
                )
            )
            assignments.append(
                Assignment(id=f"asg_{index}", shiftId=shift_id, agentId=window.agent_id)
            )
        return SchedulingData(
            agents=self.agents, shifts=shifts, assignments=assignments
        )

    @asynccontextmanager
    async def booking(self) -> AsyncGenerator[SchedulingData]:
        yield await self.load_snapshot()

    async def save(self, data: SchedulingData) -> None:
        raise NotImplementedError


def test_all_required_qualifications_must_be_current_on_start_date() -> None:
    shift = Shift(
        id="shift",
        site="Site",
        start=datetime(2026, 9, 15, 22, tzinfo=UTC),
        end=datetime(2026, 9, 16, 6, tzinfo=UTC),
        requiredQualifications=["GUARD_LICENSE", "CROWD_CONTROL"],
        headcount=1,
    )
    current_license = Qualification(code="GUARD_LICENSE", expiresOn=date(2026, 9, 15))
    expired_license = Qualification(code="GUARD_LICENSE", expiresOn=date(2026, 9, 14))
    crowd_control = Qualification(code="CROWD_CONTROL", expiresOn=date(2026, 9, 16))
    agents = [
        Agent(id="missing", name="Missing", qualifications=[current_license]),
        Agent(
            id="expired",
            name="Expired",
            qualifications=[expired_license, crowd_control],
        ),
        Agent(
            id="current",
            name="Current",
            qualifications=[current_license, crowd_control],
        ),
    ]
    service = AvailabilityService(StubRepository(shift, agents, []))

    assert run(service.available_agents(shift.id)) == [
        AvailableAgent(id="current", name="Current")
    ]


@pytest.mark.parametrize(
    ("start", "end", "available"),
    [
        ("2026-09-15T22:00:00Z", "2026-09-16T06:00:00Z", False),
        ("2026-09-15T23:00:00Z", "2026-09-16T03:00:00Z", False),
        ("2026-09-16T05:00:00Z", "2026-09-16T08:00:00Z", False),
        ("2026-09-15T20:00:00Z", "2026-09-15T22:00:00Z", True),
        ("2026-09-16T06:00:00Z", "2026-09-16T08:00:00Z", True),
        ("2026-09-16T08:00:00Z", "2026-09-16T09:00:00Z", True),
    ],
)
def test_booking_windows_for_shift_with_no_requirements(
    start: str, end: str, available: bool
) -> None:
    shift = Shift(
        id="shift",
        site="Site",
        start=datetime(2026, 9, 15, 22, tzinfo=UTC),
        end=datetime(2026, 9, 16, 6, tzinfo=UTC),
        headcount=1,
    )
    agent = Agent(id="agent", name="Agent", qualifications=[])
    window = AssignedShiftWindow(
        agent_id=agent.id,
        start=datetime.fromisoformat(start),
        end=datetime.fromisoformat(end),
    )
    service = AvailabilityService(StubRepository(shift, [agent], [window]))

    expected = [AvailableAgent(id=agent.id, name=agent.name)] if available else []
    assert run(service.available_agents(shift.id)) == expected
