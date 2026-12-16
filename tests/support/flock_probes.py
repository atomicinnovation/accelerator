import fcntl
import os
from pathlib import Path


def exclusive_granted(lock: Path) -> bool:
    return _granted(lock, fcntl.LOCK_EX)


def shared_granted(lock: Path) -> bool:
    return _granted(lock, fcntl.LOCK_SH)


def _granted(lock: Path, operation: int) -> bool:
    lock.parent.mkdir(parents=True, exist_ok=True)
    contender = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(contender, operation | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    else:
        return True
    finally:
        os.close(contender)
