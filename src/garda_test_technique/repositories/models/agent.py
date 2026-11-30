from pydantic import BaseModel

from .qualification import Qualification


class Agent(BaseModel):
    id: str
    name: str
    qualifications: list[Qualification]
