import json
from datetime import datetime
from pathlib import Path

from tasks.shared.files import atomic_write_text


def record_requests_made(
    record_path: Path, moment: datetime, count: int
) -> None:
    record_path.parent.mkdir(parents=True, exist_ok=True)
    requests = [*_recorded(record_path), *[moment.isoformat()] * count]
    atomic_write_text(record_path, json.dumps({"requests": requests}))


def _recorded(record_path: Path) -> list[str]:
    try:
        return json.loads(record_path.read_text())["requests"]
    except FileNotFoundError:
        return []
