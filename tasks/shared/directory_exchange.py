import ctypes
import errno
import os
import platform
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

_UNSUPPORTED_ERRNOS = frozenset({errno.EINVAL, errno.ENOTSUP, errno.ENOSYS})
_AT_FDCWD = -100
_RENAME_EXCHANGE = 0x2
_RENAME_SWAP = 0x2

type ExchangeCall = Callable[[bytes, bytes], int]
type Exchange = Callable[[Path, Path], None]
type LoadLibc = Callable[[], ctypes.CDLL]
type CArgument = ctypes.c_int | ctypes.c_uint | ctypes.c_char_p


class DirectoryExchangeError(OSError):
    pass


class UnsupportedDirectoryExchangeError(DirectoryExchangeError):
    pass


def _load_this_process_libc() -> ctypes.CDLL:
    return ctypes.CDLL(None, use_errno=True)


@dataclass(frozen=True)
class Unavailable:
    reason: str

    def __call__(self, first: bytes, second: bytes) -> int:
        raise _unsupported(
            Path(os.fsdecode(first)), Path(os.fsdecode(second)), self.reason
        )


@dataclass(frozen=True)
class DirectoryExchange:
    function_name: str
    call: ExchangeCall

    @classmethod
    def of_this_platform(
        cls, *, load_libc: LoadLibc = _load_this_process_libc
    ) -> DirectoryExchange:
        if platform.system() == "Darwin":
            return _renamex_np(load_libc)
        return _renameat2(load_libc)

    def __call__(self, first: Path, second: Path) -> None:
        if self.call(os.fsencode(first), os.fsencode(second)) == 0:
            return
        code = ctypes.get_errno()
        if code in _UNSUPPORTED_ERRNOS:
            raise _unsupported(
                first,
                second,
                f"{self.function_name} failed with {_described(code)}",
                code,
            )
        if code == errno.EXDEV:
            raise _unsupported(
                first,
                second,
                f"{self.function_name} failed with {_described(code)}, as "
                f"they lie on different sides of a mount or overlayfs layer",
                code,
            )
        raise DirectoryExchangeError(
            code,
            f"{self.function_name} could not exchange {first} and "
            f"{second}: {_described(code)}",
        )


def _renamex_np(load_libc: LoadLibc) -> DirectoryExchange:
    name = "renamex_np"
    function = _c_library_function(
        load_libc, name, [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    )
    if isinstance(function, Unavailable):
        return DirectoryExchange(name, function)

    def swap(first: bytes, second: bytes) -> int:
        return function(first, second, _RENAME_SWAP)

    return DirectoryExchange(name, swap)


def _renameat2(load_libc: LoadLibc) -> DirectoryExchange:
    name = "renameat2"
    function = _c_library_function(
        load_libc,
        name,
        [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ],
    )
    if isinstance(function, Unavailable):
        return DirectoryExchange(name, function)

    def exchange(first: bytes, second: bytes) -> int:
        return function(_AT_FDCWD, first, _AT_FDCWD, second, _RENAME_EXCHANGE)

    return DirectoryExchange(name, exchange)


def _c_library_function(
    load_libc: LoadLibc, name: str, argtypes: list[type[CArgument]]
) -> Callable[..., int] | Unavailable:
    try:
        libc = load_libc()
    except OSError as error:
        return Unavailable(f"could not load the C library: {error}")
    try:
        function = getattr(libc, name)
    except AttributeError:
        return Unavailable(f"the C library lacks {name}")
    function.argtypes = argtypes
    function.restype = ctypes.c_int
    return function


def _described(code: int) -> str:
    return f"{errno.errorcode[code]} ({os.strerror(code)})"


def _unsupported(
    first: Path, second: Path, reason: str, code: int | None = None
) -> UnsupportedDirectoryExchangeError:
    message = (
        f"atomic directory exchange is unsupported: cannot exchange {first} "
        f'and {second}: {reason}; see "System prerequisites" in '
        f"tasks/README.md"
    )
    if code is None:
        return UnsupportedDirectoryExchangeError(message)
    return UnsupportedDirectoryExchangeError(code, message)
