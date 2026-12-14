import hashlib
import shutil
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

type Tree = dict[str, bytes]

_PAST_A_COARSE_FILESYSTEM_TICK = 0.02


class FakeBuildError(Exception):
    pass


def _nothing(_out: Path) -> None:
    pass


class FakeViteBuild:
    def __init__(
        self,
        sources: Path,
        *,
        on_partial_write: Callable[[Path], None] = _nothing,
    ) -> None:
        self.sources = sources
        self.on_partial_write = on_partial_write

    def __call__(self, out: Path) -> None:
        digest = _digest_of(self.sources)
        _emptied(out)
        time.sleep(_PAST_A_COARSE_FILESYSTEM_TICK)
        (out / "index.html").write_text(
            "<!doctype html>"
            f'<script src="assets/index-{digest}.js"></script>'
            f'<link rel="stylesheet" href="assets/index-{digest}.css">\n'
        )
        self.on_partial_write(out)
        (out / "assets").mkdir()
        (out / "assets" / f"index-{digest}.js").write_text(
            f"console.log('{digest}');\n"
        )
        (out / "assets" / f"index-{digest}.css").write_text(f"/* {digest} */\n")
        (out / "fonts").mkdir()
        (out / "fonts" / "a.woff2").write_bytes(b"wOF2")


def expected_output(sources: Path) -> Tree:
    with tempfile.TemporaryDirectory() as scratch:
        out = Path(scratch) / "out"
        FakeViteBuild(sources)(out)
        return tree_of(out)


def tree_of(directory: Path) -> Tree:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def _digest_of(sources: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(sources.rglob("*")):
        if path.is_file():
            digest.update(path.relative_to(sources).as_posix().encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


def _emptied(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for entry in out.iterdir():
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
