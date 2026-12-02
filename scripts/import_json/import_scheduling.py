from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from garda_test_technique.repositories.models.scheduling_data import SchedulingData
from garda_test_technique.repositories.postgres import (
    Agent,
    AgentQualification,
    Assignment,
    Base,
    Qualification,
    Shift,
    ShiftRequiredQualification,
)


async def import_scheduling_data(
    data: SchedulingData, session: AsyncSession
) -> dict[str, int]:
    qualification_codes = {
        qualification.code
        for agent in data.agents
        for qualification in agent.qualifications
    } | {code for shift in data.shifts for code in shift.required_qualifications}
    expected_counts = {
        "agents": len(data.agents),
        "qualifications": len(qualification_codes),
        "shifts": len(data.shifts),
        "agent_qualifications": sum(len(agent.qualifications) for agent in data.agents),
        "shift_required_qualifications": sum(
            len(set(shift.required_qualifications)) for shift in data.shifts
        ),
        "assignments": len(data.assignments),
    }

    async with session.begin():
        # Prevent concurrent writes while checking and populating the empty store.
        await session.execute(
            text(
                "LOCK TABLE agents, qualifications, shifts, agent_qualifications, "
                "shift_required_qualifications, assignments "
                "IN SHARE ROW EXCLUSIVE MODE"
            )
        )
        for table in Base.metadata.sorted_tables:
            if await session.scalar(select(func.count()).select_from(table)):
                raise ValueError(
                    f"Import requires empty scheduling tables; {table.name} has data."
                )

        session.add_all([Agent(id=agent.id, name=agent.name) for agent in data.agents])
        session.add_all(
            [Qualification(code=code) for code in sorted(qualification_codes)]
        )
        session.add_all(
            [
                Shift(
                    id=shift.id,
                    site=shift.site,
                    starts_at=shift.start,
                    ends_at=shift.end,
                    headcount=shift.headcount,
                )
                for shift in data.shifts
            ]
        )
        # Parent rows must exist before inserting foreign-key references.
        await session.flush()

        session.add_all(
            [
                AgentQualification(
                    agent_id=agent.id,
                    qualification_code=qualification.code,
                    expires_on=qualification.expires_on,
                )
                for agent in data.agents
                for qualification in agent.qualifications
            ]
        )
        session.add_all(
            [
                ShiftRequiredQualification(shift_id=shift.id, qualification_code=code)
                for shift in data.shifts
                for code in sorted(set(shift.required_qualifications))
            ]
        )
        session.add_all(
            [
                Assignment(
                    id=assignment.id,
                    shift_id=assignment.shift_id,
                    agent_id=assignment.agent_id,
                )
                for assignment in data.assignments
            ]
        )
        await session.flush()

        for table in Base.metadata.sorted_tables:
            actual = await session.scalar(select(func.count()).select_from(table))
            if actual != expected_counts[table.name]:
                raise ValueError(f"Imported row count does not match for {table.name}.")

    return expected_counts
