import hashlib
import json
import os
import stat
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

_PARTS_THAT_A_START_READS = ("config.json", "disk.img", "nvram.bin")
_LONGEST_RECORD = 64 * 1024


def _text_of_a_plain_file(path: Path) -> str:
    """Read what another account wrote, which may be a pipe or a link."""
    with os.fdopen(
        os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb"
    ) as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("not a plain file")
        content = file.read(_LONGEST_RECORD + 1)
    if len(content) > _LONGEST_RECORD:
        raise ValueError("too long")
    return content.decode()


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
            return cls.from_json(_text_of_a_plain_file(path))
        except (
            AttributeError,
            KeyError,
            OSError,
            RecursionError,
            TypeError,
            ValueError,
        ):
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
