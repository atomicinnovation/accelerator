"""The runner every task's commands stream their output through."""

import codecs
from collections.abc import Callable, Generator

from invoke.runners import Local


class WholeCharacterRunner(Local):
    """Run commands locally without splitting a character of their output."""

    def read_proc_output(
        self, reader: Callable[[int], bytes | None]
    ) -> Generator[str]:
        decoder = codecs.getincrementaldecoder(self.encoding)("replace")
        while chunk := reader(self.read_chunk_size):
            if text := decoder.decode(chunk):
                yield text
        if tail := decoder.decode(b"", final=True):
            yield tail
