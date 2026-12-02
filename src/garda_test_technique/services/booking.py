from sqlalchemy.ext.asyncio import AsyncSession

from ..domain.booking import (
    AgentUnavailableError,
    BookedAssignment,
    ResourceNotFoundError,
    ShiftFullError,
)
from ..repositories.models.assignment import Assignment
from ..repositories.scheduling_protocol import SchedulingRepository
from .availability import AvailabilityService


class BookingService:
    def __init__(
        self, repository: SchedulingRepository, session: AsyncSession | None = None
    ) -> None:
        self._repository = repository
        self._availability = AvailabilityService(repository)
        self._session = session

    async def book(self, shift_id: str, agent_id: str) -> BookedAssignment:
        if self._session is None:
            return await self._book(shift_id, agent_id)
        async with self._session.begin():
            return await self._book(shift_id, agent_id)

    async def _book(self, shift_id: str, agent_id: str) -> BookedAssignment:
        async with self._repository.booking() as data:
            # Find shift
            shift = next((shift for shift in data.shifts if shift.id == shift_id), None)

            # Validations
            if shift is None:
                raise ResourceNotFoundError("Shift not found")
            if not any(agent.id == agent_id for agent in data.agents):
                raise ResourceNotFoundError("Agent not found")
            if sum(a.shift_id == shift_id for a in data.assignments) >= shift.headcount:
                raise ShiftFullError("Shift is full")

            # Check availability
            available = await self._availability.available_agents(shift_id, data)
            if available is None or not any(a.id == agent_id for a in available):
                raise AgentUnavailableError("Agent is unavailable for this shift")

            # Create new assignment
            suffixes = [
                int(a.id[4:])
                for a in data.assignments
                if a.id.startswith("asg_") and a.id[4:].isascii() and a.id[4:].isdigit()
            ]
            assignment_id = f"asg_{max(suffixes, default=0) + 1}"
            data.assignments.append(
                Assignment(id=assignment_id, shiftId=shift_id, agentId=agent_id)
            )

            # Save new assignment
            await self._repository.save(data)

            return BookedAssignment(assignment_id, shift_id, agent_id)
