"""The command `ci-vm`, for the account that owns the VMs."""

import os
import signal
import sys
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from .fetching import FetchError
from .host_state import ThisMac
from .image import ImageError, Images
from .keeper import Keeper, KeeperLog, serve
from .keeper_service import KeeperService
from .layout import Layout
from .step_runner import ClosedFromOutside, unwind_when_the_terminal_closes
from .tart import Tart, TartError

_USAGE = """\
This takes one of:
  ci-vm image base | build | prune | delete --all
  ci-vm keeper install | remove | serve"""


def images_of(layout: Layout) -> Images:
    host = ThisMac()
    return Images(layout, Tart(layout, host), host)


def keeper_service() -> KeeperService:
    return KeeperService(Path.home(), os.getuid())


def _make_the_base(layout: Layout) -> None:
    images = images_of(layout)
    images.make_the_base()
    images.accept_the_base()


def _serve(layout: Layout) -> None:
    stop = threading.Event()
    for name in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(name, lambda *_: stop.set())
    host = ThisMac()
    keeper = Keeper(layout, Tart(layout, host), host, KeeperLog(layout.log))
    serve(keeper, layout.socket, int(layout.client.read_text()), stop)


def _install(layout: Layout) -> None:
    if not keeper_service().install():
        raise ImageError("the keeper cannot be started in this session")


def _remove(layout: Layout) -> None:
    if not keeper_service().remove():
        raise ImageError("the keeper or one of its machines still runs")


_REQUESTS: dict[tuple[str, ...], Callable[[Layout], None]] = {
    ("image", "base"): _make_the_base,
    ("image", "build"): lambda layout: print(images_of(layout).build().name),
    ("image", "prune"): lambda layout: images_of(layout).prune(),
    ("image", "delete", "--all"): lambda layout: images_of(layout).delete_all(),
    ("keeper", "install"): _install,
    ("keeper", "remove"): _remove,
    ("keeper", "serve"): _serve,
}


def main(
    arguments: Sequence[str] | None = None, layout: Layout | None = None
) -> int:
    given = sys.argv[1:] if arguments is None else arguments
    request = _REQUESTS.get(tuple(given))
    if request is None:
        print(_USAGE, file=sys.stderr)
        return 2
    unwind_when_the_terminal_closes()
    try:
        request(layout or Layout())
    except ClosedFromOutside:
        return 1
    except (FetchError, ImageError, TartError) as error:
        print(f"It failed: {error}", file=sys.stderr)
        return 1
    return 0
