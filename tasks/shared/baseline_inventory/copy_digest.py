import hashlib
from pathlib import Path

_RECORD_READ_FROM_THE_COPY = "record.json"


def _copied_files(attempt_directory: Path) -> list[tuple[str, Path]]:
    return sorted(
        (relative, path)
        for path in attempt_directory.rglob("*")
        if path.is_file()
        and (relative := path.relative_to(attempt_directory).as_posix())
        != _RECORD_READ_FROM_THE_COPY
    )


def copy_digest(attempt_directory: Path) -> str:
    digest = hashlib.sha256()
    for relative, path in _copied_files(attempt_directory):
        content = path.read_bytes()
        digest.update(relative.encode())
        digest.update(b"\0")
        digest.update(str(len(content)).encode())
        digest.update(b"\0")
        digest.update(content)
    return f"sha256:{digest.hexdigest()}"
