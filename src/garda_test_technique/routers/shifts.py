from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..core.dependencies import get_availability_service, get_booking_service
from ..domain.booking import (
    AgentUnavailableError,
    ResourceNotFoundError,
    ShiftFullError,
)
from ..schemas.agents import AvailableAgentResponse
from ..schemas.assignments import AssignmentRequest, AssignmentResponse
from ..services.availability import AvailabilityService
from ..services.booking import BookingService

router = APIRouter(prefix="/api/shifts", tags=["shifts"])


@router.get("/{id}/available-agents")
async def get_available_agents(
    id: str,
    service: Annotated[AvailabilityService, Depends(get_availability_service)],
) -> list[AvailableAgentResponse]:
    agents = await service.available_agents(id)
    if agents is None:
        raise HTTPException(status_code=404, detail="Shift not found")
    return [AvailableAgentResponse(id=agent.id, name=agent.name) for agent in agents]


@router.post("/{id}/assignments", status_code=201)
async def create_assignment(
    id: str,
    body: AssignmentRequest,
    service: Annotated[BookingService, Depends(get_booking_service)],
) -> AssignmentResponse:
    try:
        assignment = await service.book(id, body.agent_id)
    except ResourceNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ShiftFullError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except AgentUnavailableError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return AssignmentResponse(
        id=assignment.id, shiftId=assignment.shift_id, agentId=assignment.agent_id
    )
