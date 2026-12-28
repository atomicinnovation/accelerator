import dataclasses
from collections.abc import Iterable
from typing import Protocol

from .failed_repetition_records import Histories, judge_slug
from .failed_repetitions import (
    ArmRuns,
    RepetitionRulesOutTheSlugError,
    SlugFailures,
)
from .history import (
    AttemptRepetitions,
    StartAgain,
    require_no_failed_repetition,
)
from .measured_lanes import MeasuredLanes
from .recorded_repetitions import RepetitionRecords


@dataclasses.dataclass(frozen=True)
class FailuresReported:
    lines: tuple[str, ...]
    rules_the_slug_out: bool


class FailedRepetitionPolicy(Protocol):
    def before_pushing(
        self,
        histories: Histories,
        records: RepetitionRecords,
        start_again: StartAgain,
    ) -> SlugFailures: ...

    def after_waiting(
        self, judged: Iterable[AttemptRepetitions], start_again: StartAgain
    ) -> None: ...

    def reported(
        self, histories: Histories, records: RepetitionRecords
    ) -> FailuresReported: ...


@dataclasses.dataclass(frozen=True)
class RefuseEveryFailure:
    def before_pushing(
        self,
        histories: Histories,
        records: RepetitionRecords,
        start_again: StartAgain,
    ) -> SlugFailures:
        require_no_failed_repetition(
            (
                attempt
                for history in histories.values()
                for attempt in history.failed_attempts
            ),
            start_again,
        )
        return SlugFailures.none()

    def after_waiting(
        self, judged: Iterable[AttemptRepetitions], start_again: StartAgain
    ) -> None:
        require_no_failed_repetition(judged, start_again)

    def reported(
        self, histories: Histories, records: RepetitionRecords
    ) -> FailuresReported:
        return FailuresReported(
            lines=(),
            rules_the_slug_out=any(
                history.failed_attempts for history in histories.values()
            ),
        )


@dataclasses.dataclass(frozen=True)
class SetAsideOutsideMeasuredLanes:
    measured: MeasuredLanes

    def before_pushing(
        self,
        histories: Histories,
        records: RepetitionRecords,
        start_again: StartAgain,
    ) -> SlugFailures:
        failures = judge_slug(histories, records, self.measured)
        if failures.ruled_out:
            raise RepetitionRulesOutTheSlugError(
                failures.ruled_out, start_again
            )
        return failures

    def after_waiting(
        self, judged: Iterable[AttemptRepetitions], start_again: StartAgain
    ) -> None:
        return

    def reported(
        self, histories: Histories, records: RepetitionRecords
    ) -> FailuresReported:
        failures = judge_slug(histories, records, self.measured)
        return FailuresReported(
            lines=(
                *(aside.described for aside in failures.every_set_aside),
                *(held.described for held in failures.held),
                *(
                    line
                    for arm, history in histories.items()
                    for line in ArmRuns.of(arm, history, failures).described
                ),
                *(ruled_out.described for ruled_out in failures.ruled_out),
            ),
            rules_the_slug_out=bool(failures.ruled_out),
        )


def failed_repetition_policy(
    measured: MeasuredLanes,
) -> FailedRepetitionPolicy:
    if measured:
        return SetAsideOutsideMeasuredLanes(measured)
    return RefuseEveryFailure()
