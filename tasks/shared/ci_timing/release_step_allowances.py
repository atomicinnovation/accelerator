import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Final

from tasks.shared.ci_timing.duration_tolerance import (
    DURATION_TOLERANCE,
    within_duration_tolerance,
)
from tasks.shared.ci_timing.errors import (
    InvalidRunReferenceError,
    UnreadableReleaseStepAllowancesError,
)
from tasks.shared.ci_timing.exact_arithmetic import decimal_text, exactly
from tasks.shared.ci_timing.record import CiRunRecord, NotReported
from tasks.shared.ci_timing.record_lookup import (
    RecordLookupFault,
    job_named_in,
    step_named_in,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.step_identity import (
    ActionUse,
    ShellCommand,
    StepIdentity,
    TaskRun,
    identity_of_command,
)
from tasks.shared.ci_timing.strict_toml import StrictFileKind, StrictTable
from tasks.shared.ci_timing.unreadable_run import UnreadableRun

RELEASE_STEP_ALLOWANCES_FILE: Final = Path(__file__).with_name(
    "release_step_allowances.toml"
)
RELEASE_STEP_ALLOWANCES_FORMAT_VERSION: Final = 1
_ALLOWANCES_FILE = StrictFileKind(
    "a release step allowances file", UnreadableReleaseStepAllowancesError
)

_FILE_KEYS = frozenset({"format_version", "allowance"})
_STEP_KEYS = ("tasks", "action", "command")
_EVIDENCE_KEYS = ("citation", "acceptance")
_ALLOWANCE_KEYS = frozenset({*_STEP_KEYS, "seconds", *_EVIDENCE_KEYS})
_CITATION_KEYS = frozenset({"run", "job", "step", "measured_seconds", "why"})
_ACCEPTANCE_KEYS = frozenset({"accepted_by", "why"})
_ONE_STEP = "give one of tasks, action or command"


@dataclass(frozen=True, slots=True)
class MeasurementCitation:
    run: RunReference
    job: str
    step: str
    measured_seconds: Fraction
    why: str


@dataclass(frozen=True, slots=True)
class RecordedAcceptance:
    accepted_by: str
    why: str


@dataclass(frozen=True, slots=True)
class ReleaseStepAllowance:
    identity: StepIdentity
    seconds: Fraction
    evidence: MeasurementCitation | RecordedAcceptance


@dataclass(frozen=True, slots=True)
class EvidenceHolds:
    remeasured_seconds: Fraction


@dataclass(frozen=True, slots=True)
class EvidenceDoesNotHold:
    why: str


@dataclass(frozen=True, slots=True)
class CitedRunUnavailable:
    why: str


type CitationCheck = EvidenceHolds | EvidenceDoesNotHold | CitedRunUnavailable


def _step_key_text(key: str, value: object) -> str:
    return f"{key} = {json.dumps(value)}"


def allowance_step_key(identity: StepIdentity) -> str:
    match identity:
        case TaskRun(tasks):
            return _step_key_text("tasks", list(tasks))
        case ActionUse(action):
            return _step_key_text("action", action)
        case ShellCommand(text):
            return _step_key_text("command", text)


def _identity(table: StrictTable, key: str) -> StepIdentity:
    if key == "tasks":
        tasks = table.value(key)
        if (
            not isinstance(tasks, list)
            or not tasks
            or not all(isinstance(task, str) for task in tasks)
        ):
            raise table.refused(
                f"gives tasks as {tasks!r}, not a list of task names"
            )
        return TaskRun(tuple(tasks))
    if key == "action":
        return ActionUse(table.text(key))
    return identity_of_command(table.text(key))


def _citation(table: StrictTable) -> MeasurementCitation:
    table.refuse_unknown(_CITATION_KEYS)
    run = table.text("run")
    try:
        reference = RunReference.parse(run)
    except InvalidRunReferenceError:
        raise table.refused(
            f"gives run as {run!r}, not <run-id> or <run-id>/<attempt>"
        ) from None
    return MeasurementCitation(
        run=reference,
        job=table.text("job"),
        step=table.text("step"),
        measured_seconds=table.positive_decimal("measured_seconds"),
        why=table.text("why"),
    )


def _acceptance(table: StrictTable) -> RecordedAcceptance:
    table.refuse_unknown(_ACCEPTANCE_KEYS)
    return RecordedAcceptance(
        accepted_by=table.text("accepted_by"), why=table.text("why")
    )


def _evidence(table: StrictTable) -> MeasurementCitation | RecordedAcceptance:
    given = [key for key in _EVIDENCE_KEYS if key in table.fields]
    if len(given) == len(_EVIDENCE_KEYS):
        raise table.refused("gives both a citation and an acceptance: give one")
    if not given:
        raise table.refused(
            "gives neither a citation nor an acceptance: give one"
        )
    if given == ["citation"]:
        return _citation(table.table("citation", "citation"))
    return _acceptance(table.table("acceptance", "acceptance"))


def _allowance(
    path: Path, position: int, fields: Mapping[str, object]
) -> ReleaseStepAllowance:
    named = [key for key in _STEP_KEYS if key in fields]
    unnamed = StrictTable(
        _ALLOWANCES_FILE, path, f"allowance {position}", fields
    )
    if not named:
        raise unnamed.refused(f"names no step: {_ONE_STEP}")
    if len(named) > 1:
        steps = ", ".join(_step_key_text(key, fields[key]) for key in named)
        raise unnamed.refused(f"names two steps ({steps}): {_ONE_STEP}")
    [key] = named
    table = unnamed.within(
        f"allowance {position} ({_step_key_text(key, fields[key])})", fields
    )
    table.refuse_unknown(_ALLOWANCE_KEYS)
    return ReleaseStepAllowance(
        identity=_identity(table, key),
        seconds=table.positive_decimal("seconds"),
        evidence=_evidence(table),
    )


def _document(path: Path) -> dict[str, object]:
    try:
        text = path.read_text()
    except FileNotFoundError:
        raise UnreadableReleaseStepAllowancesError(
            f"{path} cannot be read as release step allowances: it does not "
            f"exist"
        ) from None
    except OSError as error:
        raise UnreadableReleaseStepAllowancesError(
            f"{path} cannot be read as release step allowances: "
            f"{error.strerror}"
        ) from error
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise UnreadableReleaseStepAllowancesError(
            f"{path} is not TOML: {error}"
        ) from error


def _refuse_repeated_steps(
    path: Path, allowances: tuple[ReleaseStepAllowance, ...]
) -> None:
    first_for: dict[StepIdentity, int] = {}
    for position, allowance in enumerate(allowances, start=1):
        if (earlier := first_for.get(allowance.identity)) is not None:
            raise UnreadableReleaseStepAllowancesError(
                f"{path} is not a release step allowances file: "
                f"allowances {earlier} and {position} are both for the step "
                f"{allowance.identity}"
            )
        first_for[allowance.identity] = position


def load_release_step_allowances(
    path: Path,
) -> tuple[ReleaseStepAllowance, ...]:
    whole = StrictTable(_ALLOWANCES_FILE, path, "the file", _document(path))
    whole.refuse_unknown(_FILE_KEYS)
    version = whole.value("format_version")
    if version != RELEASE_STEP_ALLOWANCES_FORMAT_VERSION:
        raise whole.refused(
            f"is at format_version {version!r}; only "
            f"{RELEASE_STEP_ALLOWANCES_FORMAT_VERSION} is read"
        )
    allowances = tuple(
        _allowance(path, position, fields)
        for position, fields in enumerate(whole.tables("allowance"), start=1)
    )
    _refuse_repeated_steps(path, allowances)
    return allowances


def check_citation(
    citation: MeasurementCitation,
    allowance_seconds: Fraction,
    cited: CiRunRecord | UnreadableRun,
) -> CitationCheck:
    if isinstance(cited, UnreadableRun):
        return CitedRunUnavailable(cited.why)
    job = job_named_in(cited, citation.job)
    if isinstance(job, RecordLookupFault):
        return EvidenceDoesNotHold(job.why)
    if not job.green:
        return EvidenceDoesNotHold(
            f"the cited job {citation.job!r} did not succeed"
        )
    step = step_named_in(job, citation.step)
    if isinstance(step, RecordLookupFault):
        return EvidenceDoesNotHold(step.why)
    if isinstance(step.execution_seconds, NotReported):
        return EvidenceDoesNotHold(
            f"the cited step's execution is not reported: "
            f"{step.execution_seconds.reason}"
        )
    measured = exactly(step.execution_seconds.value)
    if measured != citation.measured_seconds:
        return EvidenceDoesNotHold(
            f"the citation states {decimal_text(citation.measured_seconds)} "
            f"s measured, but the run measures {decimal_text(measured)} s"
        )
    if not within_duration_tolerance(allowance_seconds, of=measured):
        return EvidenceDoesNotHold(
            f"the allowance of {decimal_text(allowance_seconds)} s lies "
            f"{decimal_text(abs(allowance_seconds - measured))} s from the "
            f"{decimal_text(measured)} s measured, beyond "
            f"{DURATION_TOLERANCE * 100}% of it"
        )
    return EvidenceHolds(measured)
