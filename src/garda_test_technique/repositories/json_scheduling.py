from pathlib import Path

from .models.agent import Agent
from .models.assigned_shift_window import AssignedShiftWindow
from .models.scheduling_data import SchedulingData
from .models.shift import Shift


class JsonSchedulingRepository:
    def __init__(self, path: Path) -> None:

        # load json file
        jsonData = SchedulingData.model_validate_json(path.read_bytes())
        
        agent_ids = {agent.id for agent in jsonData.agents}
        shifts = {shift.id: shift for shift in jsonData.shifts}
        assignment_ids = {assignment.id for assignment in jsonData.assignments}

        # Validate duplicates
        if len(agent_ids) != len(jsonData.agents):
            raise ValueError("Duplicate agent IDs")
        if len(shifts) != len(jsonData.shifts):
            raise ValueError("Duplicate shift IDs")
        if len(assignment_ids) != len(jsonData.assignments):
            raise ValueError("Duplicate assignment IDs")

        # Data lives in memory for now
        self._agents = jsonData.agents
        self._shifts = shifts
        self._assigned_windows = self._get_assigned_shift_windows(
            jsonData, shifts, agent_ids
        )

    @staticmethod
    def _get_assigned_shift_windows(
        data: SchedulingData, shifts: dict[str, Shift], agent_ids: set[str]
    ) -> list[AssignedShiftWindow]:
        # Creating "Assigned Shift Windows"
        # representing when an agent is already booked.
        assigned_windows: list[AssignedShiftWindow] = []
        for assignment in data.assignments:
            shift = shifts.get(assignment.shift_id)
            if shift is None:
                raise ValueError(
                    f"Assignment {assignment.id} references unknown shift "
                    f"{assignment.shift_id}"
                )
            if assignment.agent_id not in agent_ids:
                raise ValueError(
                    f"Assignment {assignment.id} references unknown agent "
                    f"{assignment.agent_id}"
                )
            assigned_windows.append(
                AssignedShiftWindow(
                    agent_id=assignment.agent_id, start=shift.start, end=shift.end
                )
            )

        return assigned_windows

    async def get_shift(self, shift_id: str) -> Shift | None:
        shift = self._shifts.get(shift_id)
        return shift.model_copy(deep=True) if shift is not None else None

    async def list_agents(self) -> list[Agent]:
        return [agent.model_copy(deep=True) for agent in self._agents]

    async def list_assigned_shift_windows(self) -> list[AssignedShiftWindow]:
        return self._assigned_windows.copy()
