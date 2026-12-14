"""Stand-ins for the C library the directory exchange loads through ctypes."""

import ctypes
import platform

EXCHANGE_CALL_OF_THIS_PLATFORM = {
    "Darwin": "renamex_np",
    "Linux": "renameat2",
}[platform.system()]


def exchange_call_failing_with(code: int):
    def call(first: bytes, second: bytes) -> int:
        ctypes.set_errno(code)
        return -1

    return call


class LibcLackingEveryFunction:
    pass


def libc_that_cannot_be_loaded() -> ctypes.CDLL:
    raise OSError("libc.so.6: cannot open shared object file")


class _RecordingFunction:
    def __init__(self, real):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "calls", [])

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def __call__(self, *arguments):
        self.calls.append(arguments)
        return self._real(*arguments)


class LibcRecordingTheExchangeCall:
    def __init__(self):
        real = ctypes.CDLL(None, use_errno=True)
        self.exchange_call = _RecordingFunction(
            getattr(real, EXCHANGE_CALL_OF_THIS_PLATFORM)
        )

    def __getattr__(self, name):
        if name == EXCHANGE_CALL_OF_THIS_PLATFORM:
            return self.exchange_call
        raise AttributeError(name)

    def paths_exchanged(self) -> list[list[bytes]]:
        return [
            [argument for argument in call if isinstance(argument, bytes)]
            for call in self.exchange_call.calls
        ]
