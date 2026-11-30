from pydantic import BaseModel


class AvailableAgentResponse(BaseModel):
    id: str
    name: str
