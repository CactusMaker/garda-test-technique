from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AssignedShiftWindow:
    agent_id: str
    start: datetime
    end: datetime
