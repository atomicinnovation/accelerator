import string
from pathlib import Path


def link_beside(folder: Path) -> Path:
    """The `<name>current` link pytest leaves beside `<name><number>`."""
    return folder.with_name(folder.name.rstrip(string.digits) + "current")
