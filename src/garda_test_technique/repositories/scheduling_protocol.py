from contextlib import AbstractAsyncContextManager
from typing import Protocol

from .models.scheduling_data import SchedulingData


class SchedulingRepository(Protocol):
    async def load_snapshot(self) -> SchedulingData: ...

    def booking(self) -> AbstractAsyncContextManager[SchedulingData]: ...

    async def save(self, data: SchedulingData) -> None: ...
