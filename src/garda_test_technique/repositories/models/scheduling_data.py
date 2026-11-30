from pydantic import BaseModel

from .agent import Agent
from .assignment import Assignment
from .shift import Shift


class SchedulingData(BaseModel):
    agents: list[Agent]
    shifts: list[Shift]
    assignments: list[Assignment]
