from typing import cast

from fastapi import Request

from ..repositories.scheduling_protocol import SchedulingRepository
from ..services.availability import AvailabilityService
from ..services.booking import BookingService


def get_availability_service(request: Request) -> AvailabilityService:
    repository = cast(SchedulingRepository, request.app.state.scheduling_repository)
    return AvailabilityService(repository)


def get_booking_service(request: Request) -> BookingService:
    repository = cast(SchedulingRepository, request.app.state.scheduling_repository)
    return BookingService(repository)
