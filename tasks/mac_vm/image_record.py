import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

_PARTS_THAT_A_START_READS = ("config.json", "disk.img", "nvram.bin")


@dataclass(frozen=True)
class ImageRecord:
    name: str
    sum: str
    made: datetime
    commit: str

    def to_json(self) -> str:
        return json.dumps({**asdict(self), "made": self.made.isoformat()})

    @classmethod
    def from_json(cls, text: str) -> ImageRecord:
        fields = json.loads(text)
        made = datetime.fromisoformat(fields.pop("made"))
        return cls(made=made, **fields)

    @classmethod
    def read(cls, path: Path) -> ImageRecord | None:
        try:
            return cls.from_json(path.read_text())
        except OSError, ValueError, TypeError, KeyError:
            return None


def sum_of_vm(folder: Path) -> str | None:
    """Give one sum for all parts, and none when a part is missing."""
    whole = hashlib.sha256()
    for name in _PARTS_THAT_A_START_READS:
        try:
            with (folder / name).open("rb") as content:
                digest = hashlib.file_digest(content, "sha256").hexdigest()
        except FileNotFoundError:
            return None
        whole.update(f"{name} {digest}\n".encode())
    return whole.hexdigest()
