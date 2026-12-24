from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UnreadableRun:
    why: str
