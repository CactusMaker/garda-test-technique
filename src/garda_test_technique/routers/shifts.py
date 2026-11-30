from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..core.dependencies import get_availability_service
from ..schemas.agents import AvailableAgentResponse
from ..services.availability import AvailabilityService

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
