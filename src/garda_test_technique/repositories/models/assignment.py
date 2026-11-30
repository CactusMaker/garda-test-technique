from pydantic import BaseModel, Field


class Assignment(BaseModel):
    id: str
    shift_id: str = Field(alias="shiftId")
    agent_id: str = Field(alias="agentId")
