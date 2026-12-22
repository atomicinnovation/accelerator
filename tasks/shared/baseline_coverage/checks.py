from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Final

from tasks.shared.baseline_coverage.accounting import Accounting
from tasks.shared.baseline_coverage.gate_changes import (
    CheckMove,
    GateChangeLedger,
)
from tasks.shared.baseline_coverage.observations import (
    ReadingNotReported,
    RunsShown,
    Sighting,
    no_counted_run_of,
)
from tasks.shared.baseline_coverage.places import (
    Place,
    ScheduledWorkflow,
    baseline_places,
)
from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    BaselineInventory,
    CheckKey,
    NotRun,
    Pipeline,
    StepCommandCheck,
)

_TASKS_READING: Final = "tasks"
_STEP_COMMAND_READING: Final = "step "


@dataclass(frozen=True, slots=True)
class CheckJudgement:
    check: CheckKey
    accounting: Accounting
    sightings: tuple[Sighting, ...]
    entries: tuple[str, ...]
    destinations_not_found: tuple[CheckMove, ...]
    not_run: tuple[NotRun, ...]
    reasons: tuple[str, ...]


def _is_scheduled(place: Place) -> bool:
    return not isinstance(place, Pipeline)


def _in_order(places: Iterable[Place]) -> list[Place]:
    wanted = set(places)
    pipelines = [pipeline for pipeline in Pipeline if pipeline in wanted]
    return [*pipelines, *sorted(wanted - set(pipelines))]


def _moved_to(move: CheckMove) -> CheckKey:
    return move.check.model_copy(update={"os": move.os})


def _expected_in_scheduled_workflows(
    check: BaselineCheck, ledger: GateChangeLedger
) -> Iterable[tuple[ScheduledWorkflow, CheckKey]]:
    if moves := ledger.moves_of(check.key):
        return [
            (move.destination, _moved_to(move))
            for move in moves
            if _is_scheduled(move.destination)
        ]
    removed = {
        place
        for removal in ledger.check_removals_of(check.key)
        for place in removal.places
    }
    return [
        (place, check.key)
        for place in baseline_places(check) - removed
        if _is_scheduled(place)
    ]


def expected_scheduled_checks(
    inventory: BaselineInventory, ledger: GateChangeLedger
) -> Mapping[ScheduledWorkflow, frozenset[CheckKey]]:
    expected: dict[ScheduledWorkflow, set[CheckKey]] = {}
    for check in inventory.checks:
        for workflow, key in _expected_in_scheduled_workflows(check, ledger):
            expected.setdefault(workflow, set()).add(key)
    return {workflow: frozenset(keys) for workflow, keys in expected.items()}


def _could_hide(reading: ReadingNotReported, check: CheckKey) -> bool:
    if reading.os is None:
        return True
    if reading.os != check.os:
        return False
    return reading.subject == _TASKS_READING or (
        isinstance(check.subject, StepCommandCheck)
        and reading.subject.startswith(_STEP_COMMAND_READING)
    )


@dataclass(frozen=True, slots=True)
class _CheckJudge:
    ledger: GateChangeLedger
    shown: RunsShown

    def judgement(self, check: BaselineCheck) -> CheckJudgement:
        places = baseline_places(check)
        if not places:
            return self._not_run_at_baseline(check)
        if moves := self.ledger.moves_of(check.key):
            return self._by_moves(check.key, moves)
        return self._by_places(check.key, places)

    def _not_run_at_baseline(self, check: BaselineCheck) -> CheckJudgement:
        return CheckJudgement(
            check=check.key,
            accounting=Accounting.NOT_RUN_AT_BASELINE,
            sightings=(),
            entries=(),
            destinations_not_found=(),
            not_run=check.not_run,
            reasons=(),
        )

    def _by_moves(
        self, check: CheckKey, moves: tuple[CheckMove, ...]
    ) -> CheckJudgement:
        sightings = {move: self._counted_sightings(move) for move in moves}
        not_found = tuple(move for move in moves if not sightings[move])
        return CheckJudgement(
            check=check,
            accounting=Accounting.MISSING
            if not_found
            else Accounting.MOVED_BY_GATE_CHANGE,
            sightings=tuple(
                sighting for found in sightings.values() for sighting in found
            ),
            entries=tuple(dict.fromkeys(move.entry for move in moves)),
            destinations_not_found=not_found,
            not_run=(),
            reasons=tuple(
                self._moved_but_not_found(move) for move in not_found
            ),
        )

    def _by_places(
        self, check: CheckKey, places: frozenset[Place]
    ) -> CheckJudgement:
        removals = [
            removal
            for removal in self.ledger.check_removals_of(check)
            if removal.places & places
        ]
        residual = places.difference(*(removal.places for removal in removals))
        sightings = tuple(
            sighting
            for place in _in_order(residual)
            for sighting in self.shown.sightings_of_check(check, place)
        )
        reasons = (
            [
                reason
                for place in _in_order(residual)
                for reason in self._not_sighted(check, place)
            ]
            if not sightings
            else []
        )
        return CheckJudgement(
            check=check,
            accounting=_accounting(reasons, residual),
            sightings=sightings,
            entries=tuple(dict.fromkeys(removal.entry for removal in removals)),
            destinations_not_found=(),
            not_run=(),
            reasons=tuple(reasons),
        )

    def _counted_sightings(self, move: CheckMove) -> tuple[Sighting, ...]:
        counted = {
            shows.run for shows in self.shown.counted.get(move.destination, ())
        }
        return tuple(
            sighting
            for sighting in self.shown.sightings_of_check(
                _moved_to(move), move.destination
            )
            if sighting.run in counted
        )

    def _moved_but_not_found(self, move: CheckMove) -> str:
        place = move.destination
        if self.shown.has_counted_run(place):
            return (
                f"moved, but not found on {move.os} in a counted run of {place}"
            )
        return f"moved, but {no_counted_run_of(place)}"

    def _not_sighted(self, check: CheckKey, place: Place) -> list[str]:
        shown_in = (
            *self.shown.counted.get(place, ()),
            *self.shown.sources.get(place, ()),
        )
        if not shown_in:
            return [no_counted_run_of(place)]
        return [
            f"not found on {check.os} in a counted run of {place}",
            *(
                reading.described
                for shows in shown_in
                for reading in shows.not_reported
                if _could_hide(reading, check)
            ),
        ]


def _accounting(reasons: list[str], residual: frozenset[Place]) -> Accounting:
    if reasons:
        return Accounting.MISSING
    if not residual:
        return Accounting.REMOVED_BY_GATE_CHANGE
    return Accounting.STILL_RUNS


def judge_checks(
    inventory: BaselineInventory,
    ledger: GateChangeLedger,
    shown: RunsShown,
) -> tuple[CheckJudgement, ...]:
    judge = _CheckJudge(ledger, shown)
    return tuple(judge.judgement(check) for check in inventory.checks)
