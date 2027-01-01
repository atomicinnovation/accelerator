"""What a pull request's diff changes, whatever a rebase alone changes.

fingerprint_of splits a unified diff at its files. The part of a file keeps
its path, its modes and names, and every added, removed and unchanged line.
"""

import hashlib
import json
import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

FILE_START = b"diff --git "
HUNK = re.compile(rb"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")
OBJECT_IDS = re.compile(rb"index ([0-9a-f]+)\.\.([0-9a-f]+)(?: (\d+))?")
NO_FILE = re.compile(rb"0+")
EMPTY_FILE = b"e69de29"
OLD_MODE = b"old mode "
SHAPE_LINES = (
    OLD_MODE,
    b"new mode ",
    b"new file mode ",
    b"deleted file mode ",
    b"rename from ",
    b"rename to ",
    b"copy from ",
    b"copy to ",
)
LIKENESS = b"similarity index "
UNCHANGED_CONTENT = b"similarity index 100%"
CALCULATED_LINES = (LIKENESS, b"dissimilarity index ")
NAME_LINES = (b"--- ", b"+++ ")
BINARY_LINES = (b"Binary files ", b"GIT binary patch")
PATH_PREFIXES = (
    b"+++ b/",
    b'+++ "b/',
    b"--- a/",
    b'--- "a/',
    b"rename to ",
    b"copy to ",
)
CONTENT_SHAPES = (["mode 100644"], ["new file mode 100644"])

type Part = dict[str, object]


class IncomparableError(ValueError):
    pass


@dataclass(frozen=True)
class Fingerprint:
    parts: dict[str, Part]
    additions: int
    deletions: int

    @property
    def size(self) -> tuple[int, int, int]:
        return len(self.parts), self.additions, self.deletions


def fingerprint_of(diff: bytes) -> Fingerprint:
    if not diff:
        raise IncomparableError("the diff is empty")
    if not diff.endswith(b"\n"):
        raise IncomparableError("the diff is cut short")
    parts: dict[str, Part] = {}
    additions = deletions = 0
    for header, body in _files_of(diff.split(b"\n")[:-1]):
        path = _path_of(header)
        if path in parts:
            raise IncomparableError(f"the diff holds {path} twice")
        parts[path] = {
            "shape": _shape_of(path, header[1:], body),
            "lines": _digest_of_lines(body),
        }
        additions += sum(line.startswith(b"+") for line in body)
        deletions += sum(line.startswith(b"-") for line in body)
    return Fingerprint(parts, additions, deletions)


def _files_of(lines: list[bytes]) -> Iterator[tuple[list[bytes], list[bytes]]]:
    if not lines[0].startswith(FILE_START):
        raise IncomparableError("the answer is not a diff")
    header: list[bytes] = []
    body: list[bytes] = []
    old = new = 0
    for line in lines:
        if old or new:
            kind = line[:1]
            old -= kind in {b" ", b"-"}
            new -= kind in {b" ", b"+"}
            if kind not in {b" ", b"+", b"-", b"\\"}:
                raise IncomparableError("the diff is cut short")
            body.append(line)
        elif line.startswith(FILE_START):
            if header:
                yield header, body
            header, body = [line], []
        elif hunk := HUNK.match(line):
            old, new = (int(count or 1) for count in hunk.groups())
            body.append(line)
        else:
            (body or header).append(line)
    if old or new:
        raise IncomparableError("the diff is cut short")
    yield header, body


def _shape_of(path: str, header: list[bytes], body: list[bytes]) -> list[str]:
    if any(line.startswith(BINARY_LINES) for line in header):
        raise IncomparableError(f"{path} is a binary file")
    shape = []
    for line in header:
        if line.startswith(SHAPE_LINES):
            shape.append(_text(line))
        elif ids := OBJECT_IDS.fullmatch(line):
            if ids[3]:
                shape.append(f"mode {_text(ids[3])}")
        elif not line.startswith(CALCULATED_LINES + NAME_LINES):
            raise IncomparableError(f"the diff of {path} has an unknown line")
    if not body and not _has_no_content_to_show(header):
        raise IncomparableError(f"the content of {path} is left out")
    return shape


def _has_no_content_to_show(header: list[bytes]) -> bool:
    for line in header:
        if ids := OBJECT_IDS.fullmatch(line):
            before, after = ids[1], ids[2]
            return _is_empty_beside_none(before, after) or (
                _is_empty_beside_none(after, before)
            )
    if any(line.startswith(LIKENESS) for line in header):
        return UNCHANGED_CONTENT in header
    return any(line.startswith(OLD_MODE) for line in header)


def _is_empty_beside_none(file: bytes, other: bytes) -> bool:
    return file.startswith(EMPTY_FILE) and bool(NO_FILE.fullmatch(other))


def _path_of(header: list[bytes]) -> str:
    for prefix in PATH_PREFIXES:
        for line in header:
            if line.startswith(prefix):
                return _text(line.removeprefix(prefix).strip(b'\t"'))
    names = header[0].removeprefix(FILE_START)
    return _text(names[: len(names) // 2].strip(b'"').removeprefix(b"a/"))


def _digest_of_lines(lines: list[bytes]) -> str:
    kept = (b"@@" if HUNK.match(line) else line for line in lines)
    return hashlib.sha256(b"\n".join(kept)).hexdigest()


def _text(line: bytes) -> str:
    return line.decode("utf-8", "backslashreplace")


def digest_of(parts: Mapping[str, Part]) -> str:
    text = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()


def differing_paths(
    approved: Mapping[str, Part],
    present: Mapping[str, Part],
    content_ignored: Callable[[str], bool] = lambda _: False,
) -> list[str]:
    before, after = (
        {
            path: part
            for path, part in parts.items()
            if not content_ignored(path) or part["shape"] not in CONTENT_SHAPES
        }
        for parts in (approved, present)
    )
    return sorted(
        path
        for path in before.keys() | after.keys()
        if before.get(path) != after.get(path)
    )
