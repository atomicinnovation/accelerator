import os
import time
from collections.abc import Callable
from pathlib import Path


def stamped_build(stamp: Path, build: Callable[[], object]) -> None:
    """Run `build`, leaving `stamp` as the marker mise judges it by.

    The stamp is written only once the build has succeeded, but dated to when
    it started, so a source saved mid-build is newer than the stamp and the
    next run rebuilds.
    """
    started = time.time()
    stamp.unlink(missing_ok=True)
    build()
    stamp.parent.mkdir(parents=True, exist_ok=True)
    stamp.touch()
    os.utime(stamp, (started, started))
