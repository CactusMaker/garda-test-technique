from pydantic import BaseModel, Field


class AssignmentRequest(BaseModel):
    agent_id: str = Field(alias="agentId")


class AssignmentResponse(BaseModel):
    id: str
    shift_id: str = Field(alias="shiftId")
    agent_id: str = Field(alias="agentId")
