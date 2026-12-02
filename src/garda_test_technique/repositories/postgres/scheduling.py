from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.agent import Agent as AgentData
from ..models.assignment import Assignment as AssignmentData
from ..models.qualification import Qualification as QualificationData
from ..models.scheduling_data import SchedulingData
from ..models.shift import Shift as ShiftData
from . import (
    Agent,
    AgentQualification,
    Assignment,
    Shift,
    ShiftRequiredQualification,
)


class PostgresSchedulingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def load_snapshot(self) -> SchedulingData:
        agents = (await self._session.scalars(select(Agent).order_by(Agent.id))).all()
        qualifications = (
            await self._session.scalars(
                select(AgentQualification).order_by(
                    AgentQualification.agent_id, AgentQualification.qualification_code
                )
            )
        ).all()
        shifts = (await self._session.scalars(select(Shift).order_by(Shift.id))).all()
        requirements = (
            await self._session.scalars(
                select(ShiftRequiredQualification).order_by(
                    ShiftRequiredQualification.shift_id,
                    ShiftRequiredQualification.qualification_code,
                )
            )
        ).all()
        assignments = (
            await self._session.scalars(select(Assignment).order_by(Assignment.id))
        ).all()
        return SchedulingData(
            agents=[
                AgentData(
                    id=agent.id,
                    name=agent.name,
                    qualifications=[
                        QualificationData(
                            code=item.qualification_code, expiresOn=item.expires_on
                        )
                        for item in qualifications
                        if item.agent_id == agent.id
                    ],
                )
                for agent in agents
            ],
            shifts=[
                ShiftData(
                    id=shift.id,
                    site=shift.site,
                    start=shift.starts_at,
                    end=shift.ends_at,
                    headcount=shift.headcount,
                    requiredQualifications=[
                        item.qualification_code
                        for item in requirements
                        if item.shift_id == shift.id
                    ],
                )
                for shift in shifts
            ],
            assignments=[
                AssignmentData(id=item.id, shiftId=item.shift_id, agentId=item.agent_id)
                for item in assignments
            ],
        )

    @asynccontextmanager
    async def booking(self) -> AsyncGenerator[SchedulingData]:
        # The service starts and commits the transaction. Hold this lock until
        # commit/rollback so other bookings read the latest committed assignments.
        await self._session.execute(
            text("LOCK TABLE assignments IN SHARE ROW EXCLUSIVE MODE")
        )
        yield await self.load_snapshot()

    async def save(self, data: SchedulingData) -> None:
        existing_ids = set(await self._session.scalars(select(Assignment.id)))
        self._session.add_all(
            [
                Assignment(id=item.id, shift_id=item.shift_id, agent_id=item.agent_id)
                for item in data.assignments
                if item.id not in existing_ids
            ]
        )
        await self._session.flush()
