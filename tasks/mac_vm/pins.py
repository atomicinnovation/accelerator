import tomllib
from dataclasses import dataclass
from pathlib import Path

_PINS = Path(__file__).with_name("pins.toml")


class PinsError(Exception):
    pass


@dataclass(frozen=True)
class Pin:
    name: str
    version: str
    url: str
    sha256: str
    published_in: str


def read_pins() -> dict[str, Pin]:
    return {
        name: Pin(name=name, **fields)
        for name, fields in tomllib.loads(_PINS.read_text()).items()
    }


def pinned(name: str) -> Pin:
    pins = read_pins()
    if name not in pins:
        raise PinsError(f"nothing is pinned as {name!r}")
    return pins[name]
