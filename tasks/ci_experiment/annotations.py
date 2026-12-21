import dataclasses
from enum import StrEnum


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclasses.dataclass(frozen=True)
class Annotation:
    severity: Severity
    title: str
    message: str

    def workflow_command(self) -> str:
        return (
            f"::{self.severity} title={_escaped_property(self.title)}::"
            f"{_escaped_data(self.message)}\n"
        )


def _escaped_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escaped_property(text: str) -> str:
    return _escaped_data(text).replace(":", "%3A").replace(",", "%2C")
