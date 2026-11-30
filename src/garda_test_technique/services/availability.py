from datetime import UTC

from ..domain.availability import AvailableAgent
from ..repositories.scheduling_protocol import SchedulingRepository


class AvailabilityService:
    def __init__(self, repository: SchedulingRepository) -> None:
        self._repository = repository

    async def available_agents(self, shift_id: str) -> list[AvailableAgent] | None:

        # Find shift
        shift = await self._repository.get_shift(shift_id)
        if shift is None:
            return None

        start_date = shift.start.astimezone(UTC).date()
        required_codes = set(shift.required_qualifications)
        
        # Get existing booking
        booked_agents = {
            window.agent_id
            for window in await self._repository.list_assigned_shift_windows()
            if shift.start < window.end and window.start < shift.end
        }

        # Validate agents availability
        available: list[AvailableAgent] = []
        for agent in await self._repository.list_agents():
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
