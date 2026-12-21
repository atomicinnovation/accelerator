import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from tasks.shared.build_measurement.timeline import ANSI_CSI, StampedLine
from tasks.shared.ci_timing.job_log import POST_STEP_OPENING
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reading,
    Reported,
    RustCache,
    RustCacheRestore,
)

_CACHE_KEY_HEADING = "Cache Key:"
_RESTORED = re.compile(
    r'Restored from cache key "(?P<key>[^"]+)" '
    r"full match: (?P<full_match>true|false)\."
)
_NO_CACHE_FOUND = "No cache found."
_SAVING = "... Saving cache ..."
_SAVE_REFUSED = re.compile(r"(?:##\[warning\])?Failed to save: ")


@dataclass
class _CacheReading:
    sought: str | None = None
    restores: list[RustCacheRestore] = field(default_factory=list)
    saves: list[bool] = field(default_factory=list)
    saving: bool = False

    def restored(self, restored_from: str | None, *, full_match: bool) -> None:
        if self.sought is None:
            return
        self.restores.append(
            RustCacheRestore(
                key=self.sought,
                restored_from=restored_from,
                full_match=full_match,
            )
        )
        self.sought = None

    def save_begun(self) -> None:
        self.saves.append(True)
        self.saving = True

    def save_refused(self) -> None:
        if self.saving:
            self.saves[-1] = False

    def next_post_step_opened(self) -> None:
        self.saving = False

    @property
    def cache(self) -> Reading[RustCache]:
        if not self.restores and not self.saves:
            return NotReported(reason=NotReportedReason.NO_CACHE_STEP)
        return Reported(
            value=RustCache(
                restores=tuple(self.restores), saved=any(self.saves)
            )
        )


def rust_cache(lines: Iterable[StampedLine]) -> Reading[RustCache]:
    reading = _CacheReading()
    key_follows = False
    for line in lines:
        text = ANSI_CSI.sub("", line.text).strip()
        if key_follows:
            reading.sought = text
            key_follows = False
        elif text == _CACHE_KEY_HEADING:
            key_follows = True
        elif restored := _RESTORED.fullmatch(text):
            reading.restored(
                restored["key"], full_match=restored["full_match"] == "true"
            )
        elif text == _NO_CACHE_FOUND:
            reading.restored(None, full_match=False)
        elif text == _SAVING:
            reading.save_begun()
        elif _SAVE_REFUSED.match(text):
            reading.save_refused()
        elif text == POST_STEP_OPENING:
            reading.next_post_step_opened()
    return reading.cache
