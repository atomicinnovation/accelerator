from enum import StrEnum, unique


@unique
class Accounting(StrEnum):
    STILL_RUNS = "still runs"
    REPLACED_BY_GATE_CHANGE = "replaced by a gate change"
    REMOVED_BY_GATE_CHANGE = "removed by a gate change"
    REMOVED_BY_NAMED_COMMIT = "removed by a named commit"
    RENAMED_BY_NAMED_COMMIT = "renamed by a named commit"
    MISSING = "missing"
