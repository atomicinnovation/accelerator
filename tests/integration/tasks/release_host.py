"""A stand-in `gh`, first on `PATH`, that keeps one release on disk.

It answers the calls that publishing makes, as gh 2.89.0 does: an upload that
fails leaves behind whatever it had uploaded by then, and `--clobber` deletes a
file before it uploads the new one. Each scripted `UploadFault` applies to one
upload call, in order. An upload that hangs does so until its caller ends it.
"""

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

SECONDARY_RATE_LIMIT = (
    "HTTP 403: You have exceeded a secondary rate limit. Please wait a few "
    "minutes before you try again. (https://uploads.github.com/)"
)

_SCRIPT = """\
#!{python}
import hashlib
import json
import os
import pathlib
import shutil
import sys
import time

here = pathlib.Path(__file__).parent
held = here / "held"
state = here / "release.json"
action, tag, *words = sys.argv[2:]
if tag != "v1.20.0":
    sys.exit("release not found")
with (here / "calls.jsonl").open("a") as calls:
    calls.write(json.dumps(sys.argv[1:]) + "\\n")


def release():
    return json.loads(state.read_text())


def save(document):
    state.write_text(json.dumps(document))


def keep(source, *, partial, digest):
    content = source.read_bytes()
    if partial:
        content = content[:-1]
    (held / source.name).write_bytes(content)
    document = release()
    document["assets"][source.name] = {{
        "name": source.name,
        "size": len(content),
        "state": "starter" if partial else "uploaded",
        "digest": "sha256:" + hashlib.sha256(content).hexdigest()
        if digest
        else None,
    }}
    save(document)


def delete(name):
    document = release()
    if document["assets"].pop(name, None):
        (held / name).unlink()
        save(document)


def upload():
    numbered = sum(
        json.loads(line)[1] == "upload"
        for line in (here / "calls.jsonl").read_text().splitlines()
    )
    faults = json.loads((here / "faults.json").read_text())
    fault = faults[numbered - 1] if numbered <= len(faults) else {{}}
    sources = [pathlib.Path(word) for word in words if word != "--clobber"]
    for position, source in enumerate(sources):
        if position == fault.get("stops_after"):
            for half in sources[position : position + fault["leaves_partial"]]:
                delete(half.name)
                keep(half, partial=True, digest=False)
            if fault["hangs"]:
                (here / "hanging").write_text(str(os.getpid()))
                while os.getppid() == {caller}:
                    time.sleep(0.1)
            sys.exit(fault["message"])
        delete(source.name)
        if source.name not in fault.get("loses", []):
            keep(source, partial=False, digest=fault.get("digests", True))


def view():
    if words != ["--json", "assets"]:
        sys.exit("unexpected arguments")
    recorded = here / "view-answer"
    if recorded.exists():
        print(recorded.read_text())
        return
    print(json.dumps({{"assets": list(release()["assets"].values())}}))


def download():
    source = held / words[words.index("--pattern") + 1]
    if not source.exists():
        sys.exit("no assets match the file pattern")
    shutil.copy(source, words[words.index("--output") + 1])


def edit():
    save({{**release(), "draft": "--draft=false" not in words}})


{{"upload": upload, "view": view, "download": download, "edit": edit}}[action]()
"""


@dataclass(frozen=True, slots=True)
class UploadFault:
    """One upload call that stops, or silently loses files."""

    stops_after: int | None = None
    message: str = "HTTP 502: Bad Gateway"
    leaves_partial: int = 0
    hangs: bool = False
    loses: tuple[str, ...] = ()
    digests: bool = True


class ReleaseHost:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir()
        (root / "held").mkdir()
        gh = root / "gh"
        gh.write_text(_SCRIPT.format(python=sys.executable, caller=os.getpid()))
        gh.chmod(0o755)
        self._state.write_text(json.dumps({"draft": True, "assets": {}}))
        self.script_uploads()

    @property
    def _state(self) -> Path:
        return self.root / "release.json"

    def script_uploads(self, *faults: UploadFault) -> None:
        (self.root / "faults.json").write_text(
            json.dumps([asdict(fault) for fault in faults])
        )

    def answer_view_with(self, listing: str) -> None:
        (self.root / "view-answer").write_text(listing)

    def lose(self, name: str) -> None:
        (self.root / "held" / name).unlink()

    def tamper_with(self, name: str) -> None:
        (self.root / "held" / name).write_bytes(b"tampered")

    @property
    def draft(self) -> bool:
        return json.loads(self._state.read_text())["draft"]

    @property
    def files(self) -> dict[str, bytes]:
        return {
            path.name: path.read_bytes()
            for path in (self.root / "held").iterdir()
        }

    @property
    def hanging(self) -> bool:
        return (self.root / "hanging").exists()

    def hangs_in(self, pid: int) -> bool:
        return self.hanging and (self.root / "hanging").read_text() == str(pid)

    @property
    def calls(self) -> list[list[str]]:
        log = self.root / "calls.jsonl"
        if not log.exists():
            return []
        return [json.loads(line) for line in log.read_text().splitlines()]

    @property
    def uploads(self) -> list[list[str]]:
        """The names of the files that each upload call was given."""
        return [
            [Path(word).name for word in call[3:] if word != "--clobber"]
            for call in self.calls
            if call[1] == "upload"
        ]
