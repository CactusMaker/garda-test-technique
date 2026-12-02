from collections.abc import AsyncIterator
from typing import Annotated, cast

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..repositories.postgres.scheduling import PostgresSchedulingRepository
from ..repositories.scheduling_protocol import SchedulingRepository
from ..services.availability import AvailabilityService
from ..services.booking import BookingService
from .database import session_factory


async def get_session() -> AsyncIterator[AsyncSession]:
    async with session_factory() as session:
        yield session


def get_repository(
    request: Request, session: Annotated[AsyncSession, Depends(get_session)]
) -> SchedulingRepository:
    if hasattr(request.app.state, "scheduling_repository"):
        return cast(SchedulingRepository, request.app.state.scheduling_repository)
    return PostgresSchedulingRepository(session)


def get_availability_service(
    repository: Annotated[SchedulingRepository, Depends(get_repository)],
) -> AvailabilityService:
    return AvailabilityService(repository)


def get_booking_service(
    repository: Annotated[SchedulingRepository, Depends(get_repository)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> BookingService:
    return BookingService(repository, session)
