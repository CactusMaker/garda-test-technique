from datetime import UTC

from ..domain.availability import AvailableAgent
from ..repositories.models.scheduling_data import SchedulingData
from ..repositories.scheduling_protocol import SchedulingRepository


class AvailabilityService:
    def __init__(self, repository: SchedulingRepository) -> None:
        self._repository = repository

    async def available_agents(
        self, shift_id: str, snapshot: SchedulingData | None = None
    ) -> list[AvailableAgent] | None:
        data = (
            snapshot if snapshot is not None else await self._repository.load_snapshot()
        )

        # Find shift
        shift = next((shift for shift in data.shifts if shift.id == shift_id), None)
        if shift is None:
            return None

        start_date = shift.start.astimezone(UTC).date()
        required_codes = set(shift.required_qualifications)
        overlapping_shift_ids = {
            item.id
            for item in data.shifts
            if shift.start < item.end and item.start < shift.end
        }

        # Get existing booking
        booked_agents = {
            assignment.agent_id
            for assignment in data.assignments
            if assignment.shift_id in overlapping_shift_ids
        }

        # Validate agents availability
        available: list[AvailableAgent] = []
        for agent in data.agents:
            if agent.id in booked_agents:
                continue
            current_codes = {
                qualification.code
                for qualification in agent.qualifications
                if qualification.expires_on >= start_date
            }
            if required_codes.issubset(current_codes):
                available.append(AvailableAgent(id=agent.id, name=agent.name))

        return available
