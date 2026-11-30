from typing import cast

from fastapi import Request

from ..repositories.scheduling_protocol import SchedulingRepository
from ..services.availability import AvailabilityService


def get_availability_service(request: Request) -> AvailabilityService:
    repository = cast(SchedulingRepository, request.app.state.scheduling_repository)
    return AvailabilityService(repository)
