import hashlib
import shlex
import string
import unicodedata
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from pathlib import Path, PurePosixPath
from typing import Annotated, ClassVar, Final, Literal, Self, override

from pydantic import (
    BaseModel,
    Field,
    PrivateAttr,
    StringConstraints,
    ValidationError,
    model_validator,
)
from pydantic_core import ErrorDetails

from tasks.shared.build_measurement.record_model import RecordModel
from tasks.shared.ci_timing.api_resources import COMMIT_SHA_PATTERN
from tasks.shared.ci_timing.errors import (
    DuplicateReferenceError,
    JobLanesNotReportedError,
    JobTasksNotReportedError,
    ReferencesDoNotSumError,
    UnreadableBaselineInventoryError,
    UnreadableCheckKeyError,
    UnreadableRunnerOsError,
    UnreadableTestReferenceError,
    UnwritableBaselineInventoryError,
)
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    ExecutedTest,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reading,
    Reported,
    RunEvent,
    StepRecord,
    TaskRecord,
)
from tasks.shared.files import atomic_write_bytes

INVENTORY_FORMAT_VERSION: Final = 2
INVENTORY_FILE_NAME: Final = "PP-1014-baseline-inventory.json"
TEST_FILES_DIRECTORY: Final = "tests"
MAXIMUM_LEAF_FILE_NAME_BYTES: Final = 251

type AttemptId = Annotated[
    str, StringConstraints(pattern=r"^[1-9]\d*/[1-9]\d*$")
]

type CommitSha = Annotated[
    str, StringConstraints(pattern=f"^{COMMIT_SHA_PATTERN}$")
]


type Sha256Digest = Annotated[
    str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")
]


def sha256_digest(content: bytes) -> Sha256Digest:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def attempt_id(run_id: int, attempt: int) -> AttemptId:
    return f"{run_id}/{attempt}"


def attempt_id_of(record: CiRunRecord) -> AttemptId:
    return attempt_id(record.run_id, record.attempt)


def run_and_attempt(attempt: AttemptId) -> tuple[int, int]:
    run_id, number = attempt.split("/")
    return (int(run_id), int(number))


@unique
class Pipeline(StrEnum):
    PULL_REQUEST = "pull request"
    MAIN = "push to main"

    @classmethod
    def of(cls, event: RunEvent) -> Self:
        if event is RunEvent.PULL_REQUEST:
            return cls(Pipeline.PULL_REQUEST)
        if event is RunEvent.PUSH:
            return cls(Pipeline.MAIN)
        message = f"a {event} run belongs to no pipeline"
        raise ValueError(message)


_SEPARATOR = "|"
_FROZEN_UNICODE = unicodedata.ucd_3_2_0
_WHITESPACE_BIDIRECTIONAL_CLASSES = frozenset({"WS", "B", "S"})


def _is_whitespace(character: str) -> bool:
    return (
        _FROZEN_UNICODE.category(character) == "Zs"
        or _FROZEN_UNICODE.bidirectional(character)
        in _WHITESPACE_BIDIRECTIONAL_CLASSES
    )


def _must_escape(character: str) -> bool:
    return (
        character in "%|"
        or _is_whitespace(character)
        or _FROZEN_UNICODE.category(character).startswith("C")
    )


def escaped_field(
    field: str, *, must_escape: Callable[[str], bool] = _must_escape
) -> str:
    return "".join(
        "".join(f"%{byte:02X}" for byte in character.encode())
        if must_escape(character)
        else character
        for character in field
    )


def _decoded(field: str, *, refuse: Callable[[str], Exception]) -> str:
    decoded = bytearray()
    position = 0
    while position < len(field):
        if field[position] != "%":
            decoded.extend(field[position].encode())
            position += 1
            continue
        digits = field[position + 1 : position + 3]
        if len(digits) != 2 or not set(digits) <= set(string.hexdigits):
            raise refuse(f"{field[position : position + 3]!r} is no escape")
        decoded.append(int(digits, 16))
        position += 3
    try:
        return decoded.decode()
    except UnicodeDecodeError as error:
        raise refuse("its escapes are not UTF-8") from error


def _refuse_non_canonical(
    form: str, canonical: str, *, refuse: Callable[[str], Exception]
) -> None:
    if canonical != form:
        raise refuse(f"its canonical form is {canonical!r}")


def _unescaped(field: str, *, refuse: Callable[[str], Exception]) -> str:
    text = _decoded(field, refuse=refuse)
    _refuse_non_canonical(field, escaped_field(text), refuse=refuse)
    return text


_LEAF_FILE_SUFFIX = ".json"
_KEPT_IN_A_FILE_NAME = frozenset(string.ascii_lowercase + string.digits + "-")
_LEAF_FILE_NAME_RULE = (
    "a leaf's test file is named for the leaf's UTF-8 bytes, with every "
    "byte other than a lower-case ASCII letter, a digit or a hyphen "
    "percent-encoded in uppercase hex, then .json"
)


def _must_escape_in_a_file_name(character: str) -> bool:
    return character not in _KEPT_IN_A_FILE_NAME


def _is_nameable(name: str) -> bool:
    return len(name.encode()) <= MAXIMUM_LEAF_FILE_NAME_BYTES


def _canonical_file_name(leaf: str) -> str:
    return (
        escaped_field(leaf, must_escape=_must_escape_in_a_file_name)
        + _LEAF_FILE_SUFFIX
    )


def leaf_file_name(leaf: str) -> str:
    name = _canonical_file_name(leaf)
    if not leaf or not _is_nameable(name):
        raise UnwritableBaselineInventoryError(
            f"leaf {leaf!r} cannot name a test file: a name is at most "
            f"{MAXIMUM_LEAF_FILE_NAME_BYTES} bytes and names a leaf; "
            f"{_LEAF_FILE_NAME_RULE}"
        )
    return name


def leaf_of_file_name(name: str) -> str:
    def refuse(why: str) -> UnreadableBaselineInventoryError:
        return UnreadableBaselineInventoryError(
            f"{name!r} is not a leaf's test file name: {why}; "
            f"{_LEAF_FILE_NAME_RULE}"
        )

    if not name.endswith(_LEAF_FILE_SUFFIX):
        raise refuse(f"it does not end in {_LEAF_FILE_SUFFIX}")
    leaf = _decoded(name.removesuffix(_LEAF_FILE_SUFFIX), refuse=refuse)
    _refuse_non_canonical(name, _canonical_file_name(leaf), refuse=refuse)
    if not leaf:
        raise refuse("it names no leaf")
    if not _is_nameable(name):
        raise refuse(f"it is longer than {MAXIMUM_LEAF_FILE_NAME_BYTES} bytes")
    return leaf


def _fields(text: str) -> list[str]:
    return text.split(_SEPARATOR)


_ESCAPING_RULE = (
    "each field with every %, |, whitespace character and character of "
    "Unicode 3.2's C categories, and no other, percent-encoded as its "
    "UTF-8 bytes in uppercase hex"
)
_REFERENCE_FORM = (
    f"write it as leaf|os|name or leaf|os|pass label|name, {_ESCAPING_RULE}"
)


class TestReference(RecordModel):
    __test__: ClassVar[bool] = False

    leaf: str
    os: OperatingSystem
    test: ExecutedTest

    @property
    def text(self) -> str:
        labelled = (
            () if self.test.pass_label is None else (self.test.pass_label,)
        )
        return _SEPARATOR.join(
            escaped_field(field)
            for field in (self.leaf, self.os, *labelled, self.test.name)
        )

    @classmethod
    def parse(cls, text: str) -> Self:
        def refuse(why: str) -> UnreadableTestReferenceError:
            return UnreadableTestReferenceError(
                f"{text!r} is not a test reference: {why}; {_REFERENCE_FORM}"
            )

        fields = [_unescaped(field, refuse=refuse) for field in _fields(text)]
        if len(fields) == 3:
            leaf, os, name = fields
            pass_label = None
        elif len(fields) == 4:
            leaf, os, pass_label, name = fields
        else:
            raise refuse(f"it has {len(fields)} fields, not 3 or 4")
        return cls(
            leaf=leaf,
            os=_operating_system(os, refuse=refuse),
            test=ExecutedTest(pass_label=pass_label, name=name),
        )


def _operating_system(
    text: str, *, refuse: Callable[[str], Exception]
) -> OperatingSystem:
    try:
        return OperatingSystem(text)
    except ValueError as error:
        raise refuse(f"{text!r} is no operating system") from error


class SourcedReference(RecordModel):
    reference: TestReference
    run: AttemptId


class BaselineTest(RecordModel):
    leaf: str
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]

    def references_on_each_os(self) -> tuple[TestReference, ...]:
        return tuple(
            TestReference(leaf=self.leaf, os=os, test=self.test)
            for os in self.oses
        )


class InventoryRun(RecordModel):
    run: AttemptId
    event: RunEvent
    commit: CommitSha


class LaneKey(RecordModel):
    leaf: str
    os: OperatingSystem


_OS_ORDER: Final = {os: position for position, os in enumerate(OperatingSystem)}


def os_order(os: OperatingSystem) -> int:
    return _OS_ORDER[os]


def lane_order(lane: LaneKey) -> tuple[str, int]:
    return (lane.leaf, os_order(lane.os))


class BaselineLane(RecordModel):
    lane: LaneKey
    baseline_count: int
    source: AttemptId


class PipelineLane(RecordModel):
    lane: LaneKey
    ran_only_in: tuple[AttemptId, ...]


class PipelineInventory(RecordModel):
    pipeline: Pipeline
    check_source: AttemptId
    lanes: tuple[PipelineLane, ...]


class LaneSource(RecordModel):
    run: AttemptId
    lanes: tuple[LaneKey, ...]


class MiseTaskCheck(RecordModel):
    kind: Literal["mise task"] = "mise task"
    task: str


class StepCommandCheck(RecordModel):
    kind: Literal["step command"] = "step command"
    command: str


type CheckSubject = Annotated[
    MiseTaskCheck | StepCommandCheck, Field(discriminator="kind")
]

_TASK_KEY = "task"
_STEP_KEY = "step"
_CHECK_KEY_FORM = (
    f"write it as os|task|<task> or os|step|<command>, {_ESCAPING_RULE}"
)


class CheckKey(RecordModel):
    os: OperatingSystem
    subject: CheckSubject

    @property
    def text(self) -> str:
        kind, value = (
            (_TASK_KEY, self.subject.task)
            if isinstance(self.subject, MiseTaskCheck)
            else (_STEP_KEY, self.subject.command)
        )
        return _SEPARATOR.join(
            escaped_field(field) for field in (self.os, kind, value)
        )

    @classmethod
    def parse(cls, text: str) -> Self:
        def refuse(why: str) -> UnreadableCheckKeyError:
            return UnreadableCheckKeyError(
                f"{text!r} is not a check key: {why}; {_CHECK_KEY_FORM}"
            )

        fields = [_unescaped(field, refuse=refuse) for field in _fields(text)]
        if len(fields) != 3:
            raise refuse(f"it has {len(fields)} fields, not 3")
        os, kind, value = fields
        subject: MiseTaskCheck | StepCommandCheck
        if kind == _TASK_KEY:
            subject = MiseTaskCheck(task=value)
        elif kind == _STEP_KEY:
            subject = StepCommandCheck(command=value)
        else:
            raise refuse(f"{kind!r} is neither {_TASK_KEY!r} nor {_STEP_KEY!r}")
        return cls(os=_operating_system(os, refuse=refuse), subject=subject)


_SIMPLE_COMMAND_SEPARATORS = frozenset({"&&", "||", ";", "|"})
_SHELL_PUNCTUATION = frozenset("();<>|&")
_MISE_RUN = ["mise", "run"]
_TASK_SEPARATOR = ":::"
_TASK_ARGUMENTS = "--"


@dataclass(frozen=True, slots=True)
class _CommandReading:
    named_tasks: tuple[str, ...]
    does_more_than_run_tasks: bool


def _tokens(line: str) -> list[str]:
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def _is_punctuation(token: str) -> bool:
    return bool(token) and set(token) <= _SHELL_PUNCTUATION


def _simple_commands(tokens: Iterable[str]) -> Iterator[list[str]]:
    command: list[str] = []
    for token in tokens:
        if not _is_punctuation(token):
            command.append(token)
            continue
        if command:
            yield command
        command = []
        if token not in _SIMPLE_COMMAND_SEPARATORS:
            yield [token]
    if command:
        yield command


def _named_tasks(arguments: Sequence[str]) -> list[str]:
    names: list[str] = []
    expecting_a_name = True
    for argument in arguments:
        if argument == _TASK_ARGUMENTS:
            break
        if argument == _TASK_SEPARATOR:
            expecting_a_name = True
        elif expecting_a_name and not argument.startswith("-"):
            names.append(argument)
            expecting_a_name = False
    return names


def _command_reading(command: str) -> _CommandReading:
    named: list[str] = []
    does_more = False
    for line in command.replace("\\\n", "").split("\n"):
        try:
            tokens = _tokens(line)
        except ValueError:
            does_more = True
            continue
        for simple_command in _simple_commands(tokens):
            if simple_command[:2] != _MISE_RUN:
                does_more = True
            else:
                named.extend(_named_tasks(simple_command[2:]))
    return _CommandReading(tuple(dict.fromkeys(named)), does_more)


def _is_test_task(task: str) -> bool:
    return task == "test" or task.startswith("test:")


@dataclass(frozen=True, slots=True)
class StepAttribution:
    step: StepRecord
    named_tasks: tuple[str, ...]
    tasks: tuple[str, ...]
    command_check: StepCommandCheck | None


_STEP_DID_NOT_RUN = NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN)


def _attribution(
    step: StepRecord, tasks: Sequence[TaskRecord]
) -> StepAttribution:
    if (
        isinstance(step.command, NotReported)
        or step.execution_seconds == _STEP_DID_NOT_RUN
    ):
        return StepAttribution(step, (), (), None)
    command = step.command.value
    reading = _command_reading(command)
    ran = tuple(dict.fromkeys(t.name for t in tasks if t.step == step.name))
    keyed = reading.does_more_than_run_tasks or not ran
    return StepAttribution(
        step=step,
        named_tasks=reading.named_tasks,
        tasks=ran,
        command_check=StepCommandCheck(command=command) if keyed else None,
    )


def _reported_tasks(job: JobRecord) -> tuple[TaskRecord, ...]:
    if isinstance(job.tasks, NotReported):
        raise JobTasksNotReportedError(
            f"job {job.name!r} ran, but its tasks are not reported: "
            f"{job.tasks.reason}; save the job's log in the run's copy "
            f"before deriving its checks"
        )
    return job.tasks.value


def _runner_os(job: JobRecord) -> OperatingSystem:
    if isinstance(job.os, NotReported):
        raise UnreadableRunnerOsError(
            f"job {job.name!r} ran, but its operating system is not "
            f"reported: {job.os.reason}; give the job a runner label "
            f"naming its operating system"
        )
    return job.os.value


def step_attributions(job: JobRecord) -> tuple[StepAttribution, ...]:
    if not job.ran:
        return ()
    tasks = _reported_tasks(job)
    return tuple(_attribution(step, tasks) for step in job.steps)


def check_keys_of(job: JobRecord) -> tuple[CheckKey, ...]:
    if not job.ran:
        return ()
    os = _runner_os(job)
    subjects: list[MiseTaskCheck | StepCommandCheck] = [
        MiseTaskCheck(task=task.name)
        for task in _reported_tasks(job)
        if not _is_test_task(task.name)
    ]
    subjects.extend(
        attribution.command_check
        for attribution in step_attributions(job)
        if attribution.command_check is not None
    )
    keys = {
        key.text: key
        for key in (CheckKey(os=os, subject=subject) for subject in subjects)
    }
    return tuple(keys[text] for text in sorted(keys))


def workflow_step_checks(command: str) -> tuple[CheckSubject, ...]:
    reading = _command_reading(command)
    tasks = tuple(
        MiseTaskCheck(task=task)
        for task in reading.named_tasks
        if not _is_test_task(task)
    )
    if reading.does_more_than_run_tasks:
        return (*tasks, StepCommandCheck(command=command))
    return tasks


type LaneReferences = Reading[frozenset[TestReference]]


def _joined(
    lane: LaneKey, so_far: LaneReferences | None, leg: LaneRecord
) -> LaneReferences:
    if isinstance(so_far, NotReported):
        return so_far
    if isinstance(leg.identities, NotReported):
        return leg.identities
    earlier = frozenset() if so_far is None else so_far.value
    return Reported(
        value=earlier
        | {
            TestReference(leaf=lane.leaf, os=lane.os, test=test)
            for test in leg.identities.value
        }
    )


def lane_references_of(
    record: CiRunRecord,
) -> Mapping[LaneKey, Reading[frozenset[TestReference]]]:
    lanes: dict[LaneKey, LaneReferences] = {}
    for job in record.jobs:
        if not job.ran:
            continue
        if isinstance(job.lanes, NotReported):
            raise JobLanesNotReportedError(
                f"job {job.name!r} of run {attempt_id_of(record)} ran, but "
                f"its lanes are not reported: {job.lanes.reason}; save the "
                f"job's log in the run's copy before deriving its lanes"
            )
        for leg in job.lanes.value:
            lane = LaneKey(leaf=leg.leaf, os=_runner_os(job))
            lanes[lane] = _joined(lane, lanes.get(lane), leg)
    return {lane: lanes[lane] for lane in sorted(lanes, key=lane_order)}


@unique
class NotRunReason(StrEnum):
    AWAITED_APPROVAL = "it awaited an environment approval"
    NEEDED_JOB_DID_NOT_SUCCEED = "a job it needs did not succeed"
    CONDITION_NOT_MET = "its if: condition was not met"
    CANCELLED = "GitHub cancelled it"
    SKIPPED = "GitHub skipped it"
    NOT_LISTED = "no run listed it"


class PipelineVenue(RecordModel):
    kind: Literal["pipeline"] = "pipeline"
    pipeline: Pipeline

    @override
    def __str__(self) -> str:
        return str(self.pipeline)


class ScheduledWorkflowVenue(RecordModel):
    kind: Literal["scheduled workflow"] = "scheduled workflow"
    workflow: str

    @override
    def __str__(self) -> str:
        return self.workflow


type Venue = Annotated[
    PipelineVenue | ScheduledWorkflowVenue, Field(discriminator="kind")
]


class NotRun(RecordModel):
    venue: Venue
    job: str
    step: str | None
    reason: NotRunReason
    condition: str | None
    needs: tuple[str, ...]


class BaselineCheck(RecordModel):
    key: CheckKey
    pipelines: tuple[Pipeline, ...]
    scheduled_workflows: tuple[str, ...]
    jobs: tuple[str, ...]
    not_run: tuple[NotRun, ...]


_REGENERATE = (
    "regenerate the inventory with mise run measure:baseline-inventory "
    "from its saved copies and recorded choices"
)


def _repeated[T](items: Iterable[T]) -> list[T]:
    return [item for item, seen in Counter(items).items() if seen > 1]


class BaselineInventory(RecordModel):
    baseline_commit: CommitSha
    baseline_main_run: AttemptId
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    tests: tuple[BaselineTest, ...]
    lanes: tuple[BaselineLane, ...]
    pipelines: tuple[PipelineInventory, ...]
    checks: tuple[BaselineCheck, ...]

    _references: tuple[SourcedReference, ...] = PrivateAttr()

    @model_validator(mode="after")
    def holds_its_invariants(self) -> Self:
        _refuse_repeated_lanes(self)
        _refuse_tests_off_their_lanes(self)
        _refuse_repeated_oses(self)
        _refuse_malformed_oses(self)
        self._references = _derived_references(self)  # pyrefly: ignore[read-only]
        _refuse_unknown_runs(self)
        _refuse_split_tests(self)
        _refuse_miscounted_lanes(self)
        _refuse_malformed_pipelines(self)
        _refuse_malformed_checks(self)
        return self

    def references(self) -> tuple[SourcedReference, ...]:
        return self._references

    def tests_of(self, lane: LaneKey) -> tuple[BaselineTest, ...]:
        return tuple(
            test
            for test in self.tests
            if test.leaf == lane.leaf and lane.os in test.oses
        )

    def pipeline(self, pipeline: Pipeline) -> PipelineInventory:
        return next(
            entry for entry in self.pipelines if entry.pipeline is pipeline
        )

    def lane_sources_beyond_baseline(self) -> tuple[LaneSource, ...]:
        positions = {
            run.run: position for position, run in enumerate(self.runs)
        }
        supplied: dict[AttemptId, list[LaneKey]] = {}
        for lane in self.lanes:
            if lane.source != self.baseline_main_run:
                supplied.setdefault(lane.source, []).append(lane.lane)
        return tuple(
            LaneSource(run=run, lanes=tuple(sorted(lanes, key=lane_order)))
            for run, lanes in sorted(
                supplied.items(),
                key=lambda entry: positions.get(entry[0], len(positions)),
            )
        )


def _refuse_unknown_runs(inventory: BaselineInventory) -> None:
    known = {run.run for run in inventory.runs} | {
        inventory.runtime_pin_guard_run.run
    }
    named = [
        ("the baseline main run", inventory.baseline_main_run),
        *(
            (f"the source of lane {_lane_text(lane.lane)}", lane.source)
            for lane in inventory.lanes
        ),
        *(
            (
                f"the check source of the {entry.pipeline} pipeline",
                entry.check_source,
            )
            for entry in inventory.pipelines
        ),
        *(
            (f"a run of lane {_lane_text(lane.lane)} in {entry.pipeline}", run)
            for entry in inventory.pipelines
            for lane in entry.lanes
            for run in lane.ran_only_in
        ),
    ]
    for role, run in named:
        if run not in known:
            raise UnreadableBaselineInventoryError(
                f"the inventory names run {run} as {role}, but lists no "
                f"such run; {_REGENERATE}"
            )


def _lane_text(lane: LaneKey) -> str:
    return f"{lane.leaf} on {lane.os}"


def _does_not_sum(why: str) -> ReferencesDoNotSumError:
    return ReferencesDoNotSumError(f"{why}; {_REGENERATE}")


def _refuse_repeated_lanes(inventory: BaselineInventory) -> None:
    repeated = _repeated(lane.lane for lane in inventory.lanes)
    if repeated:
        raise _does_not_sum(
            f"lane {_lane_text(repeated[0])} is listed more than once"
        )


def _refuse_tests_off_their_lanes(inventory: BaselineInventory) -> None:
    lanes = {lane.lane for lane in inventory.lanes}
    for test in inventory.tests:
        for reference in test.references_on_each_os():
            if LaneKey(leaf=reference.leaf, os=reference.os) not in lanes:
                raise _does_not_sum(
                    f"reference {reference.text} belongs to no listed lane"
                )


def _refuse_repeated_oses(inventory: BaselineInventory) -> None:
    for test in inventory.tests:
        repeated = _repeated(test.references_on_each_os())
        if repeated:
            raise DuplicateReferenceError(
                f"the inventory lists reference {repeated[0].text} more "
                f"than once; {_REGENERATE}"
            )


def _refuse_malformed_oses(inventory: BaselineInventory) -> None:
    for test in inventory.tests:
        if not test.oses:
            raise _malformed(
                f"test {test.test.name!r} of {test.leaf} lists no OS"
            )
        if list(test.oses) != sorted(test.oses, key=os_order):
            raise _malformed(
                f"test {test.test.name!r} of {test.leaf} lists OSes "
                f"{list(test.oses)}, out of their order"
            )


def _derived_references(
    inventory: BaselineInventory,
) -> tuple[SourcedReference, ...]:
    sources = {lane.lane: lane.source for lane in inventory.lanes}
    return tuple(
        SourcedReference(
            reference=reference,
            run=sources[LaneKey(leaf=reference.leaf, os=reference.os)],
        )
        for test in inventory.tests
        for reference in test.references_on_each_os()
    )


def _refuse_split_tests(inventory: BaselineInventory) -> None:
    repeated = _repeated((test.leaf, test.test) for test in inventory.tests)
    if repeated:
        leaf, test = repeated[0]
        raise _does_not_sum(
            f"test {test.name!r} of {leaf} is listed more than once"
        )


def _refuse_miscounted_lanes(inventory: BaselineInventory) -> None:
    counts = Counter(
        LaneKey(leaf=sourced.reference.leaf, os=sourced.reference.os)
        for sourced in inventory.references()
    )
    for lane in inventory.lanes:
        if lane.baseline_count != counts[lane.lane]:
            raise _does_not_sum(
                f"lane {_lane_text(lane.lane)} counts "
                f"{lane.baseline_count} tests, but holds "
                f"{counts[lane.lane]} references"
            )


def _malformed(why: str) -> UnreadableBaselineInventoryError:
    return UnreadableBaselineInventoryError(f"{why}; {_REGENERATE}")


def _refuse_malformed_pipelines(inventory: BaselineInventory) -> None:
    listed = Counter(entry.pipeline for entry in inventory.pipelines)
    for pipeline in Pipeline:
        if listed[pipeline] != 1:
            raise _malformed(
                f"the {pipeline} pipeline is listed {listed[pipeline]} "
                f"times, not once"
            )
    lanes = {lane.lane for lane in inventory.lanes}
    for entry in inventory.pipelines:
        for lane in entry.lanes:
            if lane.lane not in lanes:
                raise _malformed(
                    f"the {entry.pipeline} pipeline runs lane "
                    f"{_lane_text(lane.lane)}, which is not listed"
                )


def _refuse_malformed_checks(inventory: BaselineInventory) -> None:
    repeated = _repeated(check.key.text for check in inventory.checks)
    if repeated:
        raise _malformed(f"check {repeated[0]} is listed more than once")


class LeafTest(RecordModel):
    test: ExecutedTest
    oses: tuple[OperatingSystem, ...]


class LeafTestsDocument(RecordModel):
    leaf: str
    tests: tuple[LeafTest, ...]


class LeafTestFile(RecordModel):
    leaf: str
    file: str
    digest: Sha256Digest


class InventoryDocument(RecordModel):
    format_version: Literal[2] = INVENTORY_FORMAT_VERSION
    baseline_commit: CommitSha
    baseline_main_run: AttemptId
    runs: tuple[InventoryRun, ...]
    runtime_pin_guard_run: InventoryRun
    test_files: tuple[LeafTestFile, ...]
    lanes: tuple[BaselineLane, ...]
    pipelines: tuple[PipelineInventory, ...]
    checks: tuple[BaselineCheck, ...]

    @model_validator(mode="after")
    def lists_one_test_file_for_each_leaf_its_lanes_list(self) -> Self:
        leaves = [entry.leaf for entry in self.test_files]
        repeated = _repeated(leaves)
        if repeated:
            raise _malformed(
                f"it lists the test file of {repeated[0]} more than once"
            )
        if leaves != sorted(leaves):
            raise _malformed("it does not list its test files in leaf order")
        laned = {lane.lane.leaf for lane in self.lanes}
        unlisted = sorted(laned - set(leaves))
        if unlisted:
            raise _malformed(
                f"it lists no test file for {unlisted[0]}, a leaf its lanes "
                f"list"
            )
        unlaned = sorted(set(leaves) - laned)
        if unlaned:
            raise _malformed(
                f"it lists a test file for {unlaned[0]}, a leaf no lane lists"
            )
        return self


def leaf_tests_directory(inventory_name: str) -> PurePosixPath:
    return PurePosixPath(PurePosixPath(inventory_name).stem) / (
        TEST_FILES_DIRECTORY
    )


@dataclass(frozen=True, slots=True)
class InventoryTexts:
    inventory: bytes
    test_files: Mapping[PurePosixPath, bytes]
    inventory_name: str

    def in_writing_order(self) -> Iterator[tuple[PurePosixPath, bytes]]:
        yield from self.test_files.items()
        yield PurePosixPath(self.inventory_name), self.inventory


def _stored(document: BaseModel) -> bytes:
    return (document.model_dump_json(indent=2) + "\n").encode()


def _refuse_tests_out_of_leaf_order(inventory: BaselineInventory) -> None:
    leaves = [test.leaf for test in inventory.tests]
    if leaves != sorted(leaves):
        raise UnwritableBaselineInventoryError(
            "the inventory's tests are not grouped by leaf in leaf order, so "
            "its test files would not read back in its order; sort them by "
            "leaf before writing the inventory"
        )


def _leaf_tests(inventory: BaselineInventory, leaf: str) -> LeafTestsDocument:
    return LeafTestsDocument(
        leaf=leaf,
        tests=tuple(
            LeafTest(test=test.test, oses=test.oses)
            for test in inventory.tests
            if test.leaf == leaf
        ),
    )


def inventory_texts(
    inventory: BaselineInventory, *, name: str
) -> InventoryTexts:
    _refuse_tests_out_of_leaf_order(inventory)
    leaves = sorted(
        {lane.lane.leaf for lane in inventory.lanes}
        | {test.leaf for test in inventory.tests}
    )
    test_files = {
        leaf_tests_directory(name) / leaf_file_name(leaf): _stored(
            _leaf_tests(inventory, leaf)
        )
        for leaf in leaves
    }
    document = InventoryDocument.model_construct(
        baseline_commit=inventory.baseline_commit,
        baseline_main_run=inventory.baseline_main_run,
        runs=inventory.runs,
        runtime_pin_guard_run=inventory.runtime_pin_guard_run,
        test_files=tuple(
            LeafTestFile(
                leaf=leaf, file=file.as_posix(), digest=sha256_digest(content)
            )
            for leaf, (file, content) in zip(
                leaves, test_files.items(), strict=True
            )
        ),
        lanes=inventory.lanes,
        pipelines=inventory.pipelines,
        checks=inventory.checks,
    )
    return InventoryTexts(
        inventory=_stored(document), test_files=test_files, inventory_name=name
    )


def _test_directory(texts: InventoryTexts, inventory_path: Path) -> Path:
    return inventory_path.parent / leaf_tests_directory(texts.inventory_name)


def stray_test_files(
    texts: InventoryTexts, inventory_path: Path
) -> tuple[Path, ...]:
    directory = _test_directory(texts, inventory_path)
    if not directory.is_dir():
        return ()
    listed = {inventory_path.parent / file for file in texts.test_files}
    return tuple(
        sorted(
            entry
            for entry in directory.iterdir()
            if not entry.name.startswith(".")
            and not entry.is_symlink()
            and entry.is_file()
            and entry not in listed
        )
    )


def write_inventory_texts(texts: InventoryTexts, inventory_path: Path) -> None:
    _test_directory(texts, inventory_path).mkdir(parents=True, exist_ok=True)
    for relative, content in texts.in_writing_order():
        atomic_write_bytes(inventory_path.parent / relative, content)
    for stray in stray_test_files(texts, inventory_path):
        stray.unlink()


def write_inventory(inventory: BaselineInventory, path: Path) -> InventoryTexts:
    texts = inventory_texts(inventory, name=path.name)
    write_inventory_texts(texts, path)
    return texts


def _is_a_later_format(error: ErrorDetails) -> bool:
    version = error["input"]
    return (
        error["loc"] == ("format_version",)
        and isinstance(version, int)
        and not isinstance(version, bool)
        and version > INVENTORY_FORMAT_VERSION
    )


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError as error:
        raise UnreadableBaselineInventoryError(
            f"{path} could not be read: {error.strerror}; {_REGENERATE}"
        ) from error


def _first_error(error: ValidationError) -> str:
    first = error.errors()[0]
    location = ".".join(str(part) for part in first["loc"]) or "document"
    return f"{location}: {first['msg']}"


def _inventory_document(path: Path) -> InventoryDocument:
    try:
        return InventoryDocument.model_validate_json(_read_bytes(path))
    except ValidationError as error:
        first = error.errors()[0]
        if _is_a_later_format(first):
            raise UnreadableBaselineInventoryError(
                f"{path} is in inventory format {first['input']}, newer "
                f"than format {INVENTORY_FORMAT_VERSION}, the latest this "
                f"checkout reads; read it with a checkout that reads format "
                f"{first['input']}"
            ) from error
        raise UnreadableBaselineInventoryError(
            f"{path} is not a readable baseline inventory: "
            f"{_first_error(error)}; {_REGENERATE}"
        ) from error
    except UnreadableBaselineInventoryError as error:
        raise UnreadableBaselineInventoryError(
            f"{path} is not a readable baseline inventory: {error}"
        ) from error


def _expected_test_file(path: Path, entry: LeafTestFile) -> PurePosixPath:
    try:
        return leaf_tests_directory(path.name) / leaf_file_name(entry.leaf)
    except UnwritableBaselineInventoryError as error:
        raise UnreadableBaselineInventoryError(
            f"{path} lists a test file for a leaf that cannot name one: "
            f"{error}; {_REGENERATE}"
        ) from error


def _leaf_tests_of(path: Path, entry: LeafTestFile) -> tuple[BaselineTest, ...]:
    expected = _expected_test_file(path, entry)
    if entry.file != expected.as_posix():
        raise UnreadableBaselineInventoryError(
            f"{path} lists {entry.file!r} as the test file of {entry.leaf}, "
            f"not {expected.as_posix()!r}: an inventory's test files sit "
            f"under <its stem>/{TEST_FILES_DIRECTORY}/ beside it, so a copy "
            f"of the inventory keeps its file name and its test directory; "
            f"{_REGENERATE}"
        )
    test_file = path.parent / expected
    content = _read_bytes(test_file)
    if sha256_digest(content) != entry.digest:
        raise UnreadableBaselineInventoryError(
            f"{test_file} does not match its digest in {path}; {_REGENERATE}"
        )
    try:
        document = LeafTestsDocument.model_validate_json(content)
    except ValidationError as error:
        raise UnreadableBaselineInventoryError(
            f"{test_file} is not a readable test file: "
            f"{_first_error(error)}; {_REGENERATE}"
        ) from error
    if document.leaf != entry.leaf:
        raise UnreadableBaselineInventoryError(
            f"{test_file} holds the tests of {document.leaf}, not "
            f"{entry.leaf}; {_REGENERATE}"
        )
    return tuple(
        BaselineTest(leaf=entry.leaf, test=test.test, oses=test.oses)
        for test in document.tests
    )


def read_inventory(path: Path) -> BaselineInventory:
    document = _inventory_document(path)
    return BaselineInventory(
        baseline_commit=document.baseline_commit,
        baseline_main_run=document.baseline_main_run,
        runs=document.runs,
        runtime_pin_guard_run=document.runtime_pin_guard_run,
        tests=tuple(
            test
            for entry in document.test_files
            for test in _leaf_tests_of(path, entry)
        ),
        lanes=document.lanes,
        pipelines=document.pipelines,
        checks=document.checks,
    )
