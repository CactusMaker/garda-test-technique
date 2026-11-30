from dataclasses import dataclass


@dataclass(frozen=True)
class BookedAssignment:
    id: str
    shift_id: str
    agent_id: str


class ResourceNotFoundError(Exception):
    pass


class ShiftFullError(Exception):
    pass


class AgentUnavailableError(Exception):
    pass
