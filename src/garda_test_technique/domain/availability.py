from dataclasses import dataclass


@dataclass(frozen=True)
class AvailableAgent:
    id: str
    name: str
