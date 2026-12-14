import ctypes
import errno
import os
import platform
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

_UNSUPPORTED_ERRNOS = frozenset({errno.EINVAL, errno.ENOTSUP, errno.ENOSYS})
_AT_FDCWD = -100
_RENAME_EXCHANGE = 2
_RENAME_SWAP = 0x2

type ExchangeCall = Callable[[bytes, bytes], int]
type LoadLibc = Callable[[], ctypes.CDLL]


class DirectoryExchangeError(OSError):
    pass


class UnsupportedDirectoryExchangeError(DirectoryExchangeError):
    pass


def _load_this_process_libc() -> ctypes.CDLL:
    return ctypes.CDLL(None, use_errno=True)


def _renamex_np(load_libc: LoadLibc) -> ExchangeCall:
    function = load_libc().renamex_np
    function.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int

    def call(first: bytes, second: bytes) -> int:
        return function(first, second, _RENAME_SWAP)

    return call


def _renameat2(load_libc: LoadLibc) -> ExchangeCall:
    function = load_libc().renameat2
    function.argtypes = [
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_int,
        ctypes.c_char_p,
        ctypes.c_uint,
    ]
    function.restype = ctypes.c_int

    def call(first: bytes, second: bytes) -> int:
        return function(_AT_FDCWD, first, _AT_FDCWD, second, _RENAME_EXCHANGE)

    return call


@dataclass(frozen=True)
class DirectoryExchange:
    function_name: str
    call: ExchangeCall

    @classmethod
    def of_this_platform(
        cls, *, load_libc: LoadLibc = _load_this_process_libc
    ) -> DirectoryExchange:
        if platform.system() == "Darwin":
            return cls("renamex_np", _renamex_np(load_libc))
        return cls("renameat2", _renameat2(load_libc))

    def __call__(self, first: Path, second: Path) -> None:
        if self.call(os.fsencode(first), os.fsencode(second)) == 0:
            return
        code = ctypes.get_errno()
        if code in _UNSUPPORTED_ERRNOS:
            raise _unsupported(
                f"{self.function_name} failed with {_described(code)}", code
            )
        raise DirectoryExchangeError(
            code,
            f"{self.function_name} could not exchange {first} and "
            f"{second}: {_described(code)}",
        )


def _described(code: int) -> str:
    return f"{errno.errorcode[code]} ({os.strerror(code)})"


def _unsupported(reason: str, code: int) -> UnsupportedDirectoryExchangeError:
    return UnsupportedDirectoryExchangeError(
        code, f"atomic directory exchange is unsupported: {reason}"
    )
