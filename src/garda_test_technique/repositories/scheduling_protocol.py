from typing import Protocol

from .models.agent import Agent
from .models.assigned_shift_window import AssignedShiftWindow
from .models.shift import Shift


class SchedulingRepository(Protocol):
    async def get_shift(self, shift_id: str) -> Shift | None: ...

    async def list_agents(self) -> list[Agent]: ...

    async def list_assigned_shift_windows(self) -> list[AssignedShiftWindow]: ...
