import asyncio
import os
import tempfile
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from .models.scheduling_data import SchedulingData


class JsonSchedulingRepository:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = asyncio.Lock()

    def _load(self) -> SchedulingData:
        
        # Load json file
        data = SchedulingData.model_validate_json(self._path.read_bytes())

        # Extract data
        agent_ids = {agent.id for agent in data.agents}
        shift_ids = {shift.id for shift in data.shifts}
        assignment_ids = {assignment.id for assignment in data.assignments}

        # Validations
        if len(agent_ids) != len(data.agents):
            raise ValueError("Duplicate agent IDs")
        if len(shift_ids) != len(data.shifts):
            raise ValueError("Duplicate shift IDs")
        if len(assignment_ids) != len(data.assignments):
            raise ValueError("Duplicate assignment IDs")

        # References validation
        for assignment in data.assignments:
            if assignment.shift_id not in shift_ids:
                raise ValueError(
                    f"Assignment {assignment.id} references unknown shift "
                    f"{assignment.shift_id}"
                )
            if assignment.agent_id not in agent_ids:
                raise ValueError(
                    f"Assignment {assignment.id} references unknown agent "
                    f"{assignment.agent_id}"
                )
            
        return data

    async def load_snapshot(self) -> SchedulingData:
        return await asyncio.to_thread(self._load)

    @asynccontextmanager
    async def booking(self) -> AsyncGenerator[SchedulingData]:
        async with self._lock:
            yield await self.load_snapshot()

    def _save(self, data: SchedulingData) -> None:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self._path.parent,
                prefix=f".{self._path.name}.",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(data.model_dump_json(by_alias=True, indent=2))
            os.replace(temporary_path, self._path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    async def save(self, data: SchedulingData) -> None:
        # Keep the booking lock until the worker finishes, even on cancellation.
        worker = asyncio.create_task(asyncio.to_thread(self._save, data))
        cancelled = False
        while not worker.done():
            try:
                await asyncio.shield(worker)
            except asyncio.CancelledError:
                cancelled = True
        worker.result()
        if cancelled:
            raise asyncio.CancelledError
