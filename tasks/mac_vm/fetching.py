import hashlib
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import IO

from .pins import Pin

_BLOCK = 1024 * 1024
_TIMEOUT_SECONDS = 60

type Opener = Callable[[str], IO[bytes]]


class FetchError(Exception):
    pass


def open_address(url: str) -> IO[bytes]:
    if not url.startswith("https://"):
        raise FetchError(f"{url} is not an https address")
    return urllib.request.urlopen(url, timeout=_TIMEOUT_SECONDS)  # noqa: S310


def sum_of(path: Path) -> str:
    with path.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def fetch_one(pin: Pin, path: Path, opener: Opener = open_address) -> Path:
    unchecked = path.with_name(f"{path.name}.unchecked")
    with opener(pin.url) as answer, unchecked.open("xb") as file:
        while block := answer.read(_BLOCK):
            file.write(block)
    if sum_of(unchecked) != pin.sha256:
        refused = unchecked.rename(path.with_name(f"{path.name}.refused"))
        raise FetchError(f"{pin.name} has the wrong sum; it is in {refused}")
    return unchecked.rename(path)


def fetch_pinned(
    pins: Iterable[Pin], folder: Path, opener: Opener = open_address
) -> list[Path]:
    try:
        folder.mkdir()
    except FileExistsError:
        raise FetchError(f"{folder} exists already") from None
    return [
        fetch_one(pin, folder / f"{pin.name}.tar.gz", opener) for pin in pins
    ]
