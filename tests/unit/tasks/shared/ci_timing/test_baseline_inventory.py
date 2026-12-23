import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import get_args

import pytest

import tasks.shared.ci_timing.baseline_inventory as baseline_inventory_module
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    INVENTORY_FORMAT_VERSION,
    MAXIMUM_LEAF_FILE_NAME_BYTES,
    BaselineCheck,
    BaselineInventory,
    BaselineLane,
    BaselineTest,
    CheckKey,
    InventoryDocument,
    InventoryRun,
    LaneKey,
    LaneSource,
    MiseTaskCheck,
    NotRun,
    NotRunReason,
    Pipeline,
    PipelineInventory,
    PipelineLane,
    PipelineVenue,
    ScheduledWorkflowVenue,
    SourcedReference,
    StepCommandCheck,
    TestReference,
    attempt_id,
    attempt_id_of,
    check_keys_of,
    inventory_texts,
    lane_references_of,
    leaf_file_name,
    leaf_of_file_name,
    leaf_tests_directory,
    read_inventory,
    run_and_attempt,
    sha256_digest,
    step_attributions,
    workflow_step_checks,
    write_inventory,
)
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
    ExecutedTest,
    JobConclusion,
    JobRecord,
    LaneRecord,
    NotReported,
    NotReportedReason,
    OperatingSystem,
    Reported,
    RunEvent,
    StepRecord,
)
from tasks.shared.files import atomic_write_bytes
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.baseline_inventory.inventory_fixture import (
    EXPECTED as EXPECTED_INVENTORY,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    job_record,
    run_record,
    task_record,
)

EXAMPLE = (
    REPO_ROOT
    / "tests/unit/tasks/fixtures/ci-timing/baseline-inventory-example.json"
)

UBUNTU = OperatingSystem.UBUNTU
_ESCAPING_RULE = (
    "each field with every %, |, whitespace character and character of "
    "Unicode 3.2's C categories, and no other, percent-encoded as its "
    "UTF-8 bytes in uppercase hex"
)
MACOS = OperatingSystem.MACOS
_LEAF_FILE_NAME_RULE = (
    "a leaf's test file is named for the leaf's UTF-8 bytes, with every "
    "byte other than a lower-case ASCII letter, a digit or a hyphen "
    "percent-encoded in uppercase hex, then .json"
)

ADVERSARIAL_NAMES = (
    "tests/x.py::test_a[b c]",
    "a.test.ts > renders \u203a twice / again",
    'it\'s "quoted"',
    "C:\\path\\to\\test",
    "a\ttab",
    "a\nnewline and an interior \r return",
    "a | pipe and a % percent and a literal %7C",
    "  leading and trailing  ",
    "",
    "zero\u200bwidth",
    "no\u00a0break, line\u2028separator and next\u0085line",
    "mongolian\u180evowel separator",
)


def _references() -> list[TestReference]:
    return [
        TestReference(
            leaf="test:unit:tasks",
            os=os,
            test=ExecutedTest(pass_label=pass_label, name=name),
        )
        for name in ADVERSARIAL_NAMES
        for os in OperatingSystem
        for pass_label in (None, "embed-dist", name)
    ]


class TestTheReferenceTextForm:
    @pytest.mark.parametrize("reference", _references(), ids=repr)
    def test_a_reference_reads_back_from_its_text(self, reference):
        assert TestReference.parse(reference.text) == reference

    @pytest.mark.parametrize("reference", _references(), ids=repr)
    def test_the_text_is_one_line_with_no_whitespace(self, reference):
        assert not any(character.isspace() for character in reference.text)
        assert len(reference.text.splitlines()) == 1

    def test_a_space_in_a_name_is_percent_encoded(self):
        assert (
            TestReference(
                leaf="test:unit:tasks",
                os=UBUNTU,
                test=ExecutedTest(
                    pass_label=None, name="tests/x.py::test_a[b c]"
                ),
            ).text
            == "test:unit:tasks|ubuntu|tests/x.py::test_a[b%20c]"
        )

    def test_a_pass_label_is_a_field_of_its_own(self):
        assert (
            TestReference(
                leaf="test:unit:visualiser",
                os=MACOS,
                test=ExecutedTest(
                    pass_label="embed-dist", name="src/a.rs tests::b"
                ),
            ).text
            == "test:unit:visualiser|macos|embed-dist|src/a.rs%20tests::b"
        )

    def test_a_line_break_is_percent_encoded_and_other_punctuation_kept(self):
        assert (
            TestReference(
                leaf="test:unit:frontend",
                os=UBUNTU,
                test=ExecutedTest(
                    pass_label=None, name="a.test.ts > renders\n    twice"
                ),
            ).text
            == "test:unit:frontend|ubuntu|"
            "a.test.ts%20>%20renders%0A%20%20%20%20twice"
        )

    def test_a_character_unassigned_in_unicode_3_2_is_escaped(self):
        assert (
            TestReference(
                leaf="test:unit:frontend",
                os=UBUNTU,
                test=ExecutedTest(pass_label=None, name="a \U0001f600"),
            ).text
            == "test:unit:frontend|ubuntu|a%20%F0%9F%98%80"
        )

    @pytest.mark.parametrize(
        "text",
        [
            pytest.param("test:unit:tasks|ubuntu", id="too few fields"),
            pytest.param("a|ubuntu|b|c|d", id="too many fields"),
            pytest.param("a|windows|b", id="an unknown OS"),
            pytest.param("a|ubuntu|b%0a", id="lowercase hex"),
            pytest.param("a|ubuntu|%41", id="an unnecessary escape"),
            pytest.param("a|ubuntu|%FF", id="invalid UTF-8"),
            pytest.param("a|ubuntu|b%", id="a bare percent"),
            pytest.param("a|ubuntu|b%4", id="a truncated escape"),
            pytest.param("a|ubuntu|b%G1", id="a non-hex escape"),
            pytest.param("a|ubuntu|b c", id="a raw space"),
        ],
    )
    def test_text_out_of_the_canonical_form_is_refused(self, text):
        with pytest.raises(UnreadableTestReferenceError, match="; ") as refused:
            TestReference.parse(text)

        assert _ESCAPING_RULE in str(refused.value)

    def test_a_reference_reads_back_from_a_command_line_argument(self):
        reference = TestReference(
            leaf="test:unit:frontend",
            os=MACOS,
            test=ExecutedTest(
                pass_label=None,
                name="it's a \\ path \u203a with\ta tab and a\nnewline",
            ),
        )

        completed = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; "
                "from tasks.shared.ci_timing.baseline_inventory "
                "import TestReference; "
                "sys.stdout.write("
                "TestReference.parse(sys.argv[1]).model_dump_json())",
                reference.text,
            ],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )

        assert TestReference.model_validate_json(completed.stdout) == reference


FIXTURE_LEAVES = tuple(
    dict.fromkeys(
        lane.lane.leaf
        for lane in read_inventory(
            EXPECTED_INVENTORY / INVENTORY_FILE_NAME
        ).lanes
    )
)
ESCAPED_LEAVES = (
    ("Upper", "%55pper.json"),
    ("a.b", "a%2Eb.json"),
    ("a/b", "a%2Fb.json"),
    ("100%", "100%25.json"),
    ("a_b", "a%5Fb.json"),
    ("a b\tc", "a%20b%09c.json"),
    ("café", "caf%C3%A9.json"),
)
LONGEST_LEAF = "a" * (MAXIMUM_LEAF_FILE_NAME_BYTES - len(".json"))
SWEEP_ALPHABET = ("A", "a", "7", "-", "%", ".", "/", "_", ":", " ", "é")


def _swept_leaves() -> list[str]:
    single = [chr(point) for point in range(0x800)]
    pairs = [
        first + second for first in SWEEP_ALPHABET for second in SWEEP_ALPHABET
    ]
    return single + pairs


def _case_variants(name: str) -> set[str]:
    variants = {""}
    for character in name:
        variants = {
            variant + case
            for variant in variants
            for case in {character.lower(), character.upper()}
        }
    return variants


class TestALeafsTestFileName:
    def test_a_leafs_colons_are_escaped(self):
        assert leaf_file_name("test:unit:tasks") == "test%3Aunit%3Atasks.json"

    def test_lower_case_letters_digits_and_hyphens_are_kept(self):
        assert leaf_file_name("abc-xyz-0189") == "abc-xyz-0189.json"

    @pytest.mark.parametrize(("leaf", "name"), ESCAPED_LEAVES, ids=repr)
    def test_every_other_character_is_escaped_as_its_utf_8_bytes(
        self, leaf, name
    ):
        assert leaf_file_name(leaf) == name

    @pytest.mark.parametrize(
        "leaf",
        [
            "test:unit:tasks",
            *(leaf for leaf, _ in ESCAPED_LEAVES),
            *FIXTURE_LEAVES,
            LONGEST_LEAF,
        ],
        ids=repr,
    )
    def test_a_leaf_reads_back_from_its_file_name(self, leaf):
        assert leaf_of_file_name(leaf_file_name(leaf)) == leaf

    @pytest.mark.parametrize(
        "name",
        [
            pytest.param("test%3Aunit", id="no .json suffix"),
            pytest.param("test%3aunit.json", id="lower-case hex"),
            pytest.param("%61.json", id="an escaped kept character"),
            pytest.param("test:unit.json", id="an unescaped colon"),
            pytest.param("Test.json", id="an unescaped upper-case letter"),
            pytest.param("test%3.json", id="a broken escape"),
            pytest.param("test%G1.json", id="a non-hex escape"),
            pytest.param("%FF.json", id="escapes that are not UTF-8"),
            pytest.param(".json", id="no leaf"),
        ],
    )
    def test_a_name_the_writer_would_not_give_is_refused(self, name):
        with pytest.raises(UnreadableBaselineInventoryError) as refused:
            leaf_of_file_name(name)

        assert repr(name) in str(refused.value)
        assert _LEAF_FILE_NAME_RULE in str(refused.value)

    def test_a_refusal_names_the_canonical_form(self):
        with pytest.raises(
            UnreadableBaselineInventoryError,
            match=r"its canonical form is 'test%3Aunit\.json'",
        ):
            leaf_of_file_name("test%3aunit.json")

    @pytest.mark.parametrize(
        "leaf", ["", "a" * (len(LONGEST_LEAF) + 1), "é" * 84]
    )
    def test_a_leaf_that_cannot_be_named_is_refused(self, leaf):
        with pytest.raises(UnwritableBaselineInventoryError, match="; "):
            leaf_file_name(leaf)

    def test_a_name_at_the_limit_can_be_written_atomically(self, tmp_path):
        name = leaf_file_name(LONGEST_LEAF)
        assert len(name.encode()) == MAXIMUM_LEAF_FILE_NAME_BYTES

        atomic_write_bytes(tmp_path / name, b"{}\n")

        assert (tmp_path / name).read_bytes() == b"{}\n"

    def test_leaves_differing_in_case_have_names_differing_in_case(self):
        assert leaf_file_name("A").lower() != leaf_file_name("a").lower()

    def test_every_other_case_variant_of_a_name_is_refused(self):
        name = leaf_file_name("a:b")

        for variant in _case_variants(name) - {name}:
            with pytest.raises(UnreadableBaselineInventoryError):
                leaf_of_file_name(variant)

    def test_every_swept_leaf_reads_back_from_a_distinct_portable_name(self):
        leaves = [leaf for leaf in _swept_leaves() if leaf]
        names = [leaf_file_name(leaf) for leaf in leaves]

        for leaf, name in zip(leaves, names, strict=True):
            assert re.fullmatch(r"([a-z0-9-]|%[0-9A-F]{2})+\.json", name)
            assert leaf_of_file_name(name) == leaf
        assert len({name.lower() for name in names}) == len(leaves)


class TestTheCheckKeyTextForm:
    @pytest.mark.parametrize(
        "key",
        [
            CheckKey(os=UBUNTU, subject=MiseTaskCheck(task="lint:check")),
            CheckKey(
                os=MACOS, subject=MiseTaskCheck(task="deps:install:python")
            ),
            CheckKey(
                os=UBUNTU,
                subject=StepCommandCheck(
                    command='echo "a \\"b\\""\n\tcargo deny check \\\n  x'
                ),
            ),
            CheckKey(
                os=OperatingSystem.MACOS_INTEL,
                subject=StepCommandCheck(
                    command="actions/checkout@9c091bb21b7c1c1d1991bb908d89e4"
                ),
            ),
        ],
        ids=repr,
    )
    def test_a_key_reads_back_from_its_text(self, key):
        assert CheckKey.parse(key.text) == key

    def test_a_task_key_names_the_os_and_the_task(self):
        assert (
            CheckKey(os=UBUNTU, subject=MiseTaskCheck(task="lint:check")).text
            == "ubuntu|task|lint:check"
        )

    def test_a_step_key_encodes_its_command(self):
        assert (
            CheckKey(
                os=UBUNTU, subject=StepCommandCheck(command="cargo deny\ncheck")
            ).text
            == "ubuntu|step|cargo%20deny%0Acheck"
        )

    @pytest.mark.parametrize(
        "text",
        [
            "ubuntu|task",
            "ubuntu|task|a|b",
            "ubuntu|job|lint:check",
            "windows|task|lint:check",
            "ubuntu|step|cargo deny",
            "ubuntu|step|%41",
        ],
    )
    def test_malformed_key_text_is_refused(self, text):
        with pytest.raises(UnreadableCheckKeyError, match="; ") as refused:
            CheckKey.parse(text)

        assert _ESCAPING_RULE in str(refused.value)


def _step(
    name: str,
    command: str | NotReportedReason,
    *,
    ran: bool = True,
) -> StepRecord:
    return StepRecord(
        name=name,
        command=NotReported(reason=command)
        if isinstance(command, NotReportedReason)
        else Reported(value=command),
        execution_seconds=Reported(value=1.0)
        if ran
        else NotReported(reason=NotReportedReason.STEP_DID_NOT_RUN),
    )


CHECKOUT = "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
ATTRIBUTED_STEPS = (
    (CHECKOUT, (), (), (), True),
    (
        "mise run lint:check",
        ("lint:check",),
        ("lint:check",),
        ("lint:check",),
        False,
    ),
    (
        "mise run test:unit",
        ("test:unit:tasks", "test:unit:cli"),
        ("test:unit:tasks", "test:unit:cli"),
        ("test:unit",),
        False,
    ),
    (
        "mise run cli:check",
        ("format:cli:check", "lint:cli:check"),
        ("format:cli:check", "lint:cli:check"),
        ("cli:check",),
        False,
    ),
    (
        "mise run build && cargo deny check",
        ("build",),
        ("build",),
        ("build",),
        True,
    ),
    ("mise run a ::: b", ("a", "b"), ("a", "b"), ("a", "b"), False),
    ('mise run x -- --flag "${Y}"', ("x",), ("x",), ("x",), False),
    ("mise run x", (), (), ("x",), True),
    ("mise run x > out.txt", ("x",), ("x",), ("x",), True),
    ("mise run x &", ("x",), ("x",), ("x",), True),
    ("mise run x\ncargo deny check", ("x",), ("x",), ("x",), True),
    ("mise run a &&\nmise run b", ("a", "b"), ("a", "b"), ("a", "b"), False),
    ("mise run \\\n  --quiet \\\n  x", ("x",), ("x",), ("x",), False),
    ('echo "unclosed', (), (), (), True),
)


def _attributed_job(command: str, logged: Sequence[str]) -> JobRecord:
    return job_record(
        "Check",
        os=UBUNTU,
        steps=[_step("Run the step", command)],
        tasks=[task_record(task, step="Run the step") for task in logged],
    )


class TestStepAttributions:
    @pytest.mark.parametrize(
        ("command", "logged", "tasks", "named", "keyed"),
        ATTRIBUTED_STEPS,
        ids=[row[0] for row in ATTRIBUTED_STEPS],
    )
    def test_a_step_is_attributed_to_the_tasks_its_log_holds(
        self, command, logged, tasks, named, keyed
    ):
        job = _attributed_job(command, logged)

        (attribution,) = step_attributions(job)

        assert attribution.step == job.steps[0]
        assert attribution.tasks == tasks
        assert attribution.named_tasks == named
        assert attribution.command_check == (
            StepCommandCheck(command=command) if keyed else None
        )

    def test_names_separated_by_three_colons_are_each_named(self):
        (attribution,) = step_attributions(
            _attributed_job("mise run a:b ::: c:d", ("a:b", "c:d"))
        )

        assert attribution.named_tasks == ("a:b", "c:d")

    def test_a_task_logged_in_another_step_is_not_attributed(self):
        job = job_record(
            "Check",
            os=UBUNTU,
            steps=[
                _step("First", "mise run a"),
                _step("Second", "mise run b"),
            ],
            tasks=[
                task_record("a", step="First"),
                task_record("b", step="Second"),
            ],
        )

        first, second = step_attributions(job)

        assert (first.tasks, second.tasks) == (("a",), ("b",))

    @pytest.mark.parametrize(
        "step",
        [
            _step("Set up job", NotReportedReason.GITHUB_SUPPLIED_STEP),
            _step("Extra", NotReportedReason.NO_WORKFLOW_STEP),
            _step("Run the step", "mise run x", ran=False),
        ],
        ids=["GitHub-supplied", "unmatched", "not run"],
    )
    def test_a_step_with_no_command_or_no_run_is_attributed_nothing(self, step):
        job = job_record(
            "Check",
            os=UBUNTU,
            steps=[step],
            tasks=[task_record("x", step=step.name)],
        )

        (attribution,) = step_attributions(job)

        assert (
            attribution.tasks,
            attribution.named_tasks,
            attribution.command_check,
        ) == ((), (), None)

    def test_a_job_that_did_not_run_has_no_attributions(self):
        job = job_record(
            "Check",
            conclusion=JobConclusion.SKIPPED,
            steps=[_step("Run the step", "mise run x", ran=False)],
        )

        assert step_attributions(job) == ()

    def test_a_job_whose_tasks_are_not_reported_is_refused(self):
        job = job_record(
            "Check lint",
            steps=[_step("Run the step", "mise run x")],
            unread_log=NotReportedReason.NO_JOB_LOG,
        )

        with pytest.raises(JobTasksNotReportedError) as refused:
            step_attributions(job)

        assert "Check lint" in str(refused.value)
        assert NotReportedReason.NO_JOB_LOG.value in str(refused.value)


class TestCheckKeysOfAJob:
    def test_each_task_and_command_check_is_keyed_once_in_text_order(self):
        job = job_record(
            "Check cli",
            os=UBUNTU,
            steps=[
                _step("Checkout", CHECKOUT),
                _step("Check", "mise run cli:check"),
                _step("Test", "mise run test:unit"),
                _step("Deny", "mise run deny:check && cargo tree"),
            ],
            tasks=[
                task_record("deps:install:python", step="Check"),
                task_record("format:cli:check", step="Check"),
                task_record("lint:cli:check", step="Check"),
                task_record("deps:install:python", step="Test"),
                task_record("test:unit:tasks", step="Test"),
                task_record("deny:check", step="Deny"),
            ],
        )

        assert [key.text for key in check_keys_of(job)] == [
            f"ubuntu|step|{CHECKOUT}",
            "ubuntu|step|mise%20run%20deny:check%20&&%20cargo%20tree",
            "ubuntu|task|deny:check",
            "ubuntu|task|deps:install:python",
            "ubuntu|task|format:cli:check",
            "ubuntu|task|lint:cli:check",
        ]

    def test_the_key_takes_the_jobs_os(self):
        job = job_record(
            "Check lint",
            os=MACOS,
            steps=[_step("Lint", "mise run lint:check")],
            tasks=[task_record("lint:check", step="Lint")],
        )

        assert check_keys_of(job) == (
            CheckKey(os=MACOS, subject=MiseTaskCheck(task="lint:check")),
        )

    @pytest.mark.parametrize(
        ("task", "keyed"),
        [
            ("test", False),
            ("test:unit", False),
            ("test:unit:tasks", False),
            ("test:e2e", False),
            ("testing:x", True),
            ("tests", True),
            ("lint:test", True),
        ],
    )
    def test_only_test_tasks_are_never_keyed(self, task, keyed):
        job = job_record(
            "Check",
            os=UBUNTU,
            steps=[_step("Run", f"mise run {task}")],
            tasks=[task_record(task, step="Run")],
        )

        assert check_keys_of(job) == (
            (CheckKey(os=UBUNTU, subject=MiseTaskCheck(task=task)),)
            if keyed
            else ()
        )

    def test_a_skipped_job_with_no_os_has_no_keys(self):
        job = job_record(
            "Release", conclusion=JobConclusion.SKIPPED
        ).model_copy(
            update={"os": NotReported(reason=NotReportedReason.NO_OS_LABEL)}
        )

        assert check_keys_of(job) == ()

    def test_a_job_that_ran_with_no_os_is_refused(self):
        job = job_record("Check lint").model_copy(
            update={"os": NotReported(reason=NotReportedReason.NO_OS_LABEL)}
        )

        with pytest.raises(UnreadableRunnerOsError, match="Check lint"):
            check_keys_of(job)

    def test_a_job_whose_tasks_are_not_reported_is_refused(self):
        job = job_record("Check lint", unread_log=NotReportedReason.NO_JOB_LOG)

        with pytest.raises(JobTasksNotReportedError) as refused:
            check_keys_of(job)

        assert NotReportedReason.NO_JOB_LOG.value in str(refused.value)


class TestWorkflowStepChecks:
    def test_a_named_task_is_a_check(self):
        assert workflow_step_checks("mise run lint:check") == (
            MiseTaskCheck(task="lint:check"),
        )

    def test_a_named_test_task_is_no_check(self):
        assert workflow_step_checks("mise run test:unit") == ()

    def test_a_command_doing_anything_else_is_a_check(self):
        command = "mise run x && cargo tree"

        assert workflow_step_checks(command) == (
            MiseTaskCheck(task="x"),
            StepCommandCheck(command=command),
        )


def _identities(*names: str) -> Reported[tuple[ExecutedTest, ...]]:
    return Reported(
        value=tuple(ExecutedTest(pass_label=None, name=n) for n in names)
    )


def _lane(leaf: str, *names: str) -> LaneRecord:
    return LaneRecord(
        leaf=leaf,
        identities=_identities(*names),
        count=Reported(value=len(names)),
        runner_reported_run=Reported(value=len(names)),
    )


def _reference(leaf: str, os: OperatingSystem, name: str) -> TestReference:
    return TestReference(
        leaf=leaf, os=os, test=ExecutedTest(pass_label=None, name=name)
    )


class TestLaneReferencesOfARun:
    def test_legs_of_one_leaf_on_one_os_are_one_lane_of_their_union(self):
        record = run_record(
            1,
            job_record(
                "Unit (x64)",
                os=UBUNTU,
                job_id=1,
                lanes=[_lane("test:unit:frontend", "a", "b")],
            ),
            job_record(
                "Unit (arm)",
                os=UBUNTU,
                job_id=2,
                lanes=[_lane("test:unit:frontend", "b", "c")],
            ),
        )

        assert lane_references_of(record) == {
            LaneKey(leaf="test:unit:frontend", os=UBUNTU): Reported(
                value=frozenset(
                    _reference("test:unit:frontend", UBUNTU, name)
                    for name in ("a", "b", "c")
                )
            )
        }

    def test_one_identity_on_two_oses_is_two_lanes(self):
        record = run_record(
            1,
            job_record("U", os=UBUNTU, job_id=1, lanes=[_lane("t", "a")]),
            job_record("M", os=MACOS, job_id=2, lanes=[_lane("t", "a")]),
        )

        assert lane_references_of(record) == {
            LaneKey(leaf="t", os=UBUNTU): Reported(
                value=frozenset({_reference("t", UBUNTU, "a")})
            ),
            LaneKey(leaf="t", os=MACOS): Reported(
                value=frozenset({_reference("t", MACOS, "a")})
            ),
        }

    def test_lanes_are_ordered_by_leaf_then_os_declaration(self):
        record = run_record(
            1,
            job_record("M", os=MACOS, job_id=1, lanes=[_lane("t", "a")]),
            job_record("U", os=UBUNTU, job_id=2, lanes=[_lane("t", "a")]),
            job_record("S", os=UBUNTU, job_id=3, lanes=[_lane("s", "a")]),
        )

        assert list(lane_references_of(record)) == [
            LaneKey(leaf="s", os=UBUNTU),
            LaneKey(leaf="t", os=UBUNTU),
            LaneKey(leaf="t", os=MACOS),
        ]

    def test_a_skipped_jobs_lanes_are_passed_over(self):
        record = run_record(
            1, job_record("U", conclusion=JobConclusion.SKIPPED)
        )

        assert lane_references_of(record) == {}

    def test_a_lane_with_a_leg_naming_no_identities_is_not_reported(self):
        unrecognised = NotReported(
            reason=NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED
        )
        record = run_record(
            1,
            job_record("A", os=UBUNTU, job_id=1, lanes=[_lane("t", "a")]),
            job_record(
                "B",
                os=UBUNTU,
                job_id=2,
                lanes=[
                    _lane("t", "b").model_copy(
                        update={"identities": unrecognised}
                    )
                ],
            ),
        )

        assert lane_references_of(record) == {
            LaneKey(leaf="t", os=UBUNTU): unrecognised
        }

    def test_a_lane_keeps_the_reason_of_its_first_unreported_leg(self):
        def leg(job_id: int, reason: NotReportedReason | None) -> JobRecord:
            lane = _lane("t", f"test {job_id}")
            if reason is not None:
                lane = lane.model_copy(
                    update={"identities": NotReported(reason=reason)}
                )
            return job_record(
                f"Leg {job_id}", os=UBUNTU, job_id=job_id, lanes=[lane]
            )

        record = run_record(
            1,
            leg(1, NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS),
            leg(2, None),
            leg(3, NotReportedReason.PER_TEST_LINES_NOT_RECOGNISED),
        )

        assert lane_references_of(record) == {
            LaneKey(leaf="t", os=UBUNTU): NotReported(
                reason=NotReportedReason.REPORTER_NAMES_NO_PASSING_TESTS
            )
        }

    def test_a_job_with_lanes_that_ran_with_no_os_is_refused(self):
        job = job_record("Unit tests", lanes=[_lane("t", "a")]).model_copy(
            update={"os": NotReported(reason=NotReportedReason.NO_OS_LABEL)}
        )

        with pytest.raises(UnreadableRunnerOsError, match="Unit tests"):
            lane_references_of(run_record(1, job))

    def test_a_job_that_ran_with_no_lanes_reading_is_refused(self):
        record = run_record(
            1,
            job_record("Unit tests", unread_log=NotReportedReason.NO_JOB_LOG),
        )

        with pytest.raises(JobLanesNotReportedError, match="Unit tests"):
            lane_references_of(record)


BASELINE_RUN = "48501144593/2"
OLDER_MAIN_RUN = "48390022417/1"
PULL_REQUEST_RUN = "48612077190/1"
RUNTIME_PIN_GUARD_RUN = "48650113022/1"

TASKS = "test:unit:tasks"
VISUALISER = "test:unit:visualiser"
DOCKER = "test:e2e:visualiser:docker"


def _sourced(
    leaf: str, test: ExecutedTest, os: OperatingSystem, run: str
) -> SourcedReference:
    return SourcedReference(
        reference=TestReference(leaf=leaf, os=os, test=test), run=run
    )


def _test_on_both_oses(leaf: str, test: ExecutedTest) -> BaselineTest:
    return BaselineTest(leaf=leaf, test=test, oses=(UBUNTU, MACOS))


def _lane_key(leaf: str, os: OperatingSystem) -> LaneKey:
    return LaneKey(leaf=leaf, os=os)


def example_inventory() -> BaselineInventory:
    docker_test = ExecutedTest(
        pass_label=None, name="library.spec.ts \u203a lists the documents"
    )
    return BaselineInventory(
        baseline_commit="3f2a9c41d07e5b8a6c1d2e3f4a5b6c7d8e9f0a1b",
        baseline_main_run=BASELINE_RUN,
        runs=(
            InventoryRun(
                run=OLDER_MAIN_RUN,
                event=RunEvent.PUSH,
                commit="1b2c3d4e5f60718293a4b5c6d7e8f90123456789",
            ),
            InventoryRun(
                run=BASELINE_RUN,
                event=RunEvent.PUSH,
                commit="3f2a9c41d07e5b8a6c1d2e3f4a5b6c7d8e9f0a1b",
            ),
            InventoryRun(
                run=PULL_REQUEST_RUN,
                event=RunEvent.PULL_REQUEST,
                commit="9e8d7c6b5a4f3e2d1c0b9a8f7e6d5c4b3a2f1e0d",
            ),
        ),
        runtime_pin_guard_run=InventoryRun(
            run=RUNTIME_PIN_GUARD_RUN,
            event=RunEvent.SCHEDULE,
            commit="3f2a9c41d07e5b8a6c1d2e3f4a5b6c7d8e9f0a1b",
        ),
        tests=(
            BaselineTest(leaf=DOCKER, test=docker_test, oses=(UBUNTU,)),
            _test_on_both_oses(
                TASKS,
                ExecutedTest(pass_label=None, name="tests/x.py::test_a[b c]"),
            ),
            _test_on_both_oses(
                TASKS,
                ExecutedTest(pass_label=None, name="tests/x.py::test_b"),
            ),
            _test_on_both_oses(
                VISUALISER,
                ExecutedTest(pass_label="embed-dist", name="src/a.rs tests::b"),
            ),
        ),
        lanes=(
            BaselineLane(
                lane=_lane_key(DOCKER, UBUNTU),
                baseline_count=1,
                source=PULL_REQUEST_RUN,
            ),
            BaselineLane(
                lane=_lane_key(TASKS, UBUNTU),
                baseline_count=2,
                source=BASELINE_RUN,
            ),
            BaselineLane(
                lane=_lane_key(TASKS, MACOS),
                baseline_count=2,
                source=BASELINE_RUN,
            ),
            BaselineLane(
                lane=_lane_key(VISUALISER, UBUNTU),
                baseline_count=1,
                source=BASELINE_RUN,
            ),
            BaselineLane(
                lane=_lane_key(VISUALISER, MACOS),
                baseline_count=1,
                source=BASELINE_RUN,
            ),
        ),
        pipelines=(
            PipelineInventory(
                pipeline=Pipeline.PULL_REQUEST,
                check_source=PULL_REQUEST_RUN,
                lanes=tuple(
                    PipelineLane(lane=_lane_key(leaf, os), ran_only_in=())
                    for leaf, os in (
                        (DOCKER, UBUNTU),
                        (TASKS, UBUNTU),
                        (TASKS, MACOS),
                        (VISUALISER, UBUNTU),
                        (VISUALISER, MACOS),
                    )
                ),
            ),
            PipelineInventory(
                pipeline=Pipeline.MAIN,
                check_source=BASELINE_RUN,
                lanes=(
                    PipelineLane(lane=_lane_key(TASKS, UBUNTU), ran_only_in=()),
                    PipelineLane(lane=_lane_key(TASKS, MACOS), ran_only_in=()),
                    PipelineLane(
                        lane=_lane_key(VISUALISER, UBUNTU),
                        ran_only_in=(BASELINE_RUN,),
                    ),
                    PipelineLane(
                        lane=_lane_key(VISUALISER, MACOS),
                        ran_only_in=(BASELINE_RUN,),
                    ),
                ),
            ),
        ),
        checks=(
            BaselineCheck(
                key=CheckKey(
                    os=MACOS, subject=MiseTaskCheck(task="lint:check")
                ),
                pipelines=(Pipeline.PULL_REQUEST, Pipeline.MAIN),
                scheduled_workflows=(),
                jobs=("Check lint (macos-latest)",),
                not_run=(),
            ),
            BaselineCheck(
                key=CheckKey(
                    os=UBUNTU,
                    subject=StepCommandCheck(
                        command="mise run deny:check && cargo tree"
                    ),
                ),
                pipelines=(Pipeline.PULL_REQUEST, Pipeline.MAIN),
                scheduled_workflows=(),
                jobs=("Check cli",),
                not_run=(),
            ),
            BaselineCheck(
                key=CheckKey(
                    os=UBUNTU,
                    subject=MiseTaskCheck(task="deps:check-runtime-pins"),
                ),
                pipelines=(),
                scheduled_workflows=("runtime-pin-guard.yml",),
                jobs=("Check runtime pins",),
                not_run=(),
            ),
            BaselineCheck(
                key=CheckKey(
                    os=UBUNTU, subject=MiseTaskCheck(task="release:publish")
                ),
                pipelines=(Pipeline.MAIN,),
                scheduled_workflows=(),
                jobs=("Release",),
                not_run=(
                    NotRun(
                        venue=PipelineVenue(pipeline=Pipeline.MAIN),
                        job="Release",
                        step=None,
                        reason=NotRunReason.NEEDED_JOB_DID_NOT_SUCCEED,
                        condition=None,
                        needs=("approve-release",),
                    ),
                ),
            ),
        ),
    )


def _replaced[T](items: tuple[T, ...], index: int, item: T) -> tuple[T, ...]:
    return (*items[:index], item, *items[index + 1 :])


def _refused(
    broken: BaselineInventory,
    error: type[Exception],
    *,
    read_as: type[Exception] | None = None,
) -> None:
    with pytest.raises(error, match="; "):
        BaselineInventory(**dict(broken))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "inventory.json"
        write_inventory(broken, path)
        with pytest.raises(read_as or error, match="; "):
            read_inventory(path)


def _with_test(index: int, **update: object) -> BaselineInventory:
    example = example_inventory()
    return example.model_copy(
        update={
            "tests": _replaced(
                example.tests,
                index,
                example.tests[index].model_copy(update=update),
            )
        }
    )


def _with_oses(test: int, *oses: OperatingSystem) -> BaselineInventory:
    return _with_test(test, oses=oses)


def _varied(**fields: object) -> BaselineInventory:
    return BaselineInventory(**{**dict(example_inventory()), **fields})


def _with_lane(index: int, **update: object) -> BaselineInventory:
    example = example_inventory()
    return example.model_copy(
        update={
            "lanes": _replaced(
                example.lanes,
                index,
                example.lanes[index].model_copy(update=update),
            )
        }
    )


def _with_pipeline(index: int, **update: object) -> BaselineInventory:
    example = example_inventory()
    return example.model_copy(
        update={
            "pipelines": _replaced(
                example.pipelines,
                index,
                example.pipelines[index].model_copy(update=update),
            )
        }
    )


def _with_not_run(**update: object) -> BaselineInventory:
    example = example_inventory()
    release = example.checks[3]
    return example.model_copy(
        update={
            "checks": _replaced(
                example.checks,
                3,
                release.model_copy(
                    update={
                        "not_run": (
                            release.not_run[0].model_copy(update=update),
                        )
                    }
                ),
            )
        }
    )


UNKNOWN_RUN = "48999999999/1"


EXAMPLE_TESTS = EXAMPLE.parent / leaf_tests_directory(EXAMPLE.name)
EMPTY_LEAF = "test:unit:empty"


def _written(
    tmp_path: Path, inventory: BaselineInventory | None = None
) -> Path:
    path = tmp_path / "inventory.json"
    write_inventory(inventory or example_inventory(), path)
    return path


def written_inventory(
    tmp_path: Path,
    inventory: BaselineInventory,
    *,
    edit_inventory: Callable[[dict], None] | None = None,
    edit_test_file: tuple[str, Callable[[bytes], bytes]] | None = None,
) -> Path:
    path = _written(tmp_path, inventory)
    document = json.loads(path.read_text())
    if edit_test_file is not None:
        leaf, edit = edit_test_file
        [entry] = [e for e in document["test_files"] if e["leaf"] == leaf]
        test_file = path.parent / entry["file"]
        content = edit(test_file.read_bytes())
        test_file.write_bytes(content)
        entry["digest"] = sha256_digest(content)
    if edit_inventory is not None:
        edit_inventory(document)
    path.write_text(json.dumps(document, indent=2) + "\n")
    return path


def _test_file_of(path: Path, leaf: str) -> Path:
    return path.parent / leaf_tests_directory(path.name) / leaf_file_name(leaf)


def _with_an_empty_lane() -> BaselineInventory:
    example = example_inventory()
    return _varied(
        lanes=(
            *example.lanes,
            BaselineLane(
                lane=_lane_key(EMPTY_LEAF, UBUNTU),
                baseline_count=0,
                source=BASELINE_RUN,
            ),
        )
    )


def _listed_twice(document: dict) -> None:
    document["test_files"].insert(0, document["test_files"][0])


def _listed_without_tasks(document: dict) -> None:
    document["test_files"] = [
        entry for entry in document["test_files"] if entry["leaf"] != TASKS
    ]


def _listing_a_leaf_no_lane_lists(path: Path) -> Callable[[dict], None]:
    leaf = "test:zz:unlisted"
    test_file = _test_file_of(path, leaf)
    content = b'{\n  "leaf": "test:zz:unlisted",\n  "tests": []\n}\n'

    def edit(document: dict) -> None:
        test_file.write_bytes(content)
        document["test_files"].append(
            {
                "leaf": leaf,
                "file": test_file.relative_to(path.parent).as_posix(),
                "digest": sha256_digest(content),
            }
        )

    return edit


def _filed_as(file: str) -> Callable[[dict], None]:
    def edit(document: dict) -> None:
        [entry] = [e for e in document["test_files"] if e["leaf"] == TASKS]
        entry["file"] = file

    return edit


class TestTheStoredInventory:
    def test_a_written_inventory_reads_back(self, tmp_path):
        path = tmp_path / "measurements" / "inventory.json"

        write_inventory(example_inventory(), path)

        assert read_inventory(path) == example_inventory()
        assert sorted(
            file.name for file in (path.parent / "inventory/tests").iterdir()
        ) == sorted(
            leaf_file_name(leaf) for leaf in (DOCKER, TASKS, VISUALISER)
        )

    def test_the_texts_match_the_committed_example(self):
        texts = inventory_texts(example_inventory(), name=EXAMPLE.name)

        assert texts.inventory == EXAMPLE.read_bytes()
        for relative, content in texts.test_files.items():
            assert (EXAMPLE.parent / relative).read_bytes() == content, relative
        assert sorted(file.name for file in EXAMPLE_TESTS.iterdir()) == sorted(
            relative.name for relative in texts.test_files
        )

    def test_the_test_files_are_listed_in_leaf_order_with_their_digests(self):
        texts = inventory_texts(example_inventory(), name="inventory.json")
        document = InventoryDocument.model_validate_json(texts.inventory)

        assert [entry.leaf for entry in document.test_files] == [
            DOCKER,
            TASKS,
            VISUALISER,
        ]
        for entry in document.test_files:
            assert entry.file == (
                f"inventory/tests/{leaf_file_name(entry.leaf)}"
            )
            assert entry.digest == sha256_digest(
                texts.test_files[PurePosixPath(entry.file)]
            )

    def test_a_test_file_holds_its_leafs_tests_once_each(self, tmp_path):
        path = _written(tmp_path)

        assert json.loads(_test_file_of(path, TASKS).read_text()) == {
            "leaf": TASKS,
            "tests": [
                {
                    "test": {
                        "pass_label": None,
                        "name": "tests/x.py::test_a[b c]",
                    },
                    "oses": ["ubuntu", "macos"],
                },
                {
                    "test": {"pass_label": None, "name": "tests/x.py::test_b"},
                    "oses": ["ubuntu", "macos"],
                },
            ],
        }

    def test_a_leaf_whose_lanes_hold_no_test_has_an_empty_test_file(
        self, tmp_path
    ):
        with_an_empty_lane = _with_an_empty_lane()

        path = _written(tmp_path, with_an_empty_lane)

        assert json.loads(_test_file_of(path, EMPTY_LEAF).read_text()) == {
            "leaf": EMPTY_LEAF,
            "tests": [],
        }
        assert read_inventory(path) == with_an_empty_lane

    def test_tests_not_grouped_by_leaf_in_leaf_order_are_refused(self):
        example = example_inventory()
        docker, *rest = example.tests
        reordered = example.model_copy(update={"tests": (*rest, docker)})

        with pytest.raises(UnwritableBaselineInventoryError, match="; "):
            inventory_texts(reordered, name="inventory.json")

    def test_writing_twice_gives_the_same_bytes(self, tmp_path):
        first = _written(tmp_path / "first")
        second = _written(tmp_path / "second")
        write_inventory(example_inventory(), second)

        assert _tree(first.parent) == _tree(second.parent)

    def test_the_inventory_file_is_written_last_and_strays_removed_after(
        self, tmp_path, monkeypatch
    ):
        path = tmp_path / "inventory.json"
        tests = tmp_path / "inventory" / "tests"
        (tests / "nested").mkdir(parents=True)
        (tests / "nested" / "kept.json").write_text("{}")
        for kept in (".DS_Store", ".hidden.json"):
            (tests / kept).write_text("kept")
        for stray in ("stray.json", "x.json.tmp", "notes.txt"):
            (tests / stray).write_text("stray")
        (tmp_path / "outside.json").write_text("outside")
        (tests / "link.json").symlink_to(tmp_path / "outside.json")
        events = []
        write = baseline_inventory_module.atomic_write_bytes
        unlink = Path.unlink

        def recorded_write(target: Path, content: bytes) -> None:
            events.append(("write", target.relative_to(tmp_path).as_posix()))
            write(target, content)

        def recorded_unlink(target: Path, missing_ok: bool = False) -> None:
            events.append(("remove", target.relative_to(tmp_path).as_posix()))
            unlink(target, missing_ok=missing_ok)

        monkeypatch.setattr(
            baseline_inventory_module, "atomic_write_bytes", recorded_write
        )
        monkeypatch.setattr(Path, "unlink", recorded_unlink)

        write_inventory(example_inventory(), path)

        monkeypatch.undo()
        assert events == [
            *(
                ("write", f"inventory/tests/{leaf_file_name(leaf)}")
                for leaf in (DOCKER, TASKS, VISUALISER)
            ),
            ("write", "inventory.json"),
            ("remove", "inventory/tests/notes.txt"),
            ("remove", "inventory/tests/stray.json"),
            ("remove", "inventory/tests/x.json.tmp"),
        ]
        assert sorted(entry.name for entry in tests.iterdir()) == sorted(
            [
                ".DS_Store",
                ".hidden.json",
                "link.json",
                "nested",
                *(leaf_file_name(leaf) for leaf in (DOCKER, TASKS, VISUALISER)),
            ]
        )
        assert (tests / "nested" / "kept.json").exists()
        assert (tmp_path / "outside.json").exists()

    def test_the_format_version_admits_only_version_2(self):
        annotation = InventoryDocument.model_fields["format_version"].annotation

        assert get_args(annotation) == (2,)
        assert INVENTORY_FORMAT_VERSION == 2

    @pytest.mark.parametrize(
        ("old", "new", "field"),
        [
            ('"format_version": 2', '"format_version": 1', "format_version"),
            (
                '"format_version": 2',
                '"format_version": 2,\n  "colour": "blue"',
                "colour",
            ),
            (
                f'"baseline_main_run": "{BASELINE_RUN}"',
                '"baseline_main_run": "48501144593"',
                "baseline_main_run",
            ),
            (
                '"baseline_commit": "3f2a9c41d07e5b8a6c1d2e3f4a5b6c7d8e9f0a1b"',
                '"baseline_commit": "main"',
                "baseline_commit",
            ),
            (
                '"commit": "1b2c3d4e5f60718293a4b5c6d7e8f90123456789"',
                '"commit": "1b2c3d4"',
                "runs.0.commit",
            ),
        ],
        ids=[
            "an earlier version",
            "an unknown field",
            "a malformed attempt",
            "a symbolic baseline commit",
            "an abbreviated run commit",
        ],
    )
    def test_an_unreadable_document_is_refused_naming_path_and_field(
        self, tmp_path, old, new, field
    ):
        path = _written(tmp_path)
        text = path.read_text()
        assert old in text
        path.write_text(text.replace(old, new, 1))

        with pytest.raises(UnreadableBaselineInventoryError) as refused:
            read_inventory(path)

        assert str(path) in str(refused.value)
        assert field in str(refused.value)
        assert "; regenerate the inventory with mise run " in str(refused.value)

    def test_a_later_version_is_refused_as_newer_than_this_checkout(
        self, tmp_path
    ):
        path = _written(tmp_path)
        path.write_text(
            path.read_text().replace(
                '"format_version": 2', '"format_version": 3', 1
            )
        )

        with pytest.raises(UnreadableBaselineInventoryError) as refused:
            read_inventory(path)

        assert str(refused.value) == (
            f"{path} is in inventory format 3, newer than format 2, the "
            f"latest this checkout reads; read it with a checkout that "
            f"reads format 3"
        )

    def test_a_missing_file_is_refused_naming_its_path(self, tmp_path):
        path = tmp_path / "PP-1014-baseline-inventory.json"

        with pytest.raises(
            UnreadableBaselineInventoryError, match="; "
        ) as refused:
            read_inventory(path)

        assert str(path) in str(refused.value)

    def test_a_missing_test_file_is_refused_naming_it(self, tmp_path):
        path = _written(tmp_path)
        test_file = _test_file_of(path, TASKS)
        test_file.unlink()

        _refused_naming(path, test_file, "could not be read")

    def test_a_test_file_that_does_not_match_its_digest_is_refused(
        self, tmp_path
    ):
        path = _written(tmp_path)
        test_file = _test_file_of(path, TASKS)
        test_file.write_bytes(test_file.read_bytes().replace(b"test_b", b"c"))

        _refused_naming(path, test_file, "does not match its digest")

    @pytest.mark.parametrize(
        ("edit", "reason"),
        [
            (lambda content: b"not JSON", "is not a readable test file"),
            (lambda content: b'{"tests": []}', "is not a readable test file"),
            (
                lambda content: content.replace(
                    TASKS.encode(), VISUALISER.encode(), 1
                ),
                f"holds the tests of {VISUALISER}, not {TASKS}",
            ),
        ],
        ids=["not JSON", "not a test file", "another leaf's tests"],
    )
    def test_a_test_file_of_another_shape_is_refused(
        self, tmp_path, edit, reason
    ):
        path = written_inventory(
            tmp_path, example_inventory(), edit_test_file=(TASKS, edit)
        )

        _refused_naming(path, _test_file_of(path, TASKS), reason)

    @pytest.mark.parametrize(
        "file",
        [
            "/tmp/test%3Aunit%3Atasks.json",
            "inventory/tests/../tests/test%3Aunit%3Atasks.json",
            "other/tests/test%3Aunit%3Atasks.json",
            "inventory/tests/test%3aunit%3atasks.json",
            "inventory/tests/test%3Aunit%3Avisualiser.json",
        ],
        ids=[
            "an absolute path",
            "a path through ..",
            "another stem",
            "a name out of the canonical form",
            "another leaf's name",
        ],
    )
    def test_a_test_file_listed_out_of_place_is_refused(self, tmp_path, file):
        path = written_inventory(
            tmp_path, example_inventory(), edit_inventory=_filed_as(file)
        )

        with pytest.raises(UnreadableBaselineInventoryError) as refused:
            read_inventory(path)

        message = str(refused.value)
        assert str(path) in message
        assert f"inventory/tests/{leaf_file_name(TASKS)}" in message
        assert "keeps its file name and its test directory" in message
        assert "; regenerate the inventory with mise run " in message

    @pytest.mark.parametrize(
        ("edit", "reason"),
        [
            (lambda path: _listed_twice, "more than once"),
            (lambda path: _listed_without_tasks, f"no test file for {TASKS}"),
            (_listing_a_leaf_no_lane_lists, "a leaf no lane lists"),
        ],
        ids=[
            "a leaf listed twice",
            "a lane's leaf with no entry",
            "an entry for a leaf no lane lists",
        ],
    )
    def test_a_test_file_listing_out_of_step_with_the_lanes_is_refused(
        self, tmp_path, edit, reason
    ):
        path = tmp_path / "inventory.json"
        written_inventory(
            tmp_path, example_inventory(), edit_inventory=edit(path)
        )

        with pytest.raises(UnreadableBaselineInventoryError) as refused:
            read_inventory(path)

        assert str(path) in str(refused.value)
        assert reason in str(refused.value)
        assert "; regenerate the inventory with mise run " in str(refused.value)

    def test_an_unlisted_file_in_the_test_directory_is_not_read(self, tmp_path):
        path = _written(tmp_path)
        (_test_file_of(path, TASKS).parent / "stray.json").write_text("{")

        assert read_inventory(path) == example_inventory()


def _tree(root: Path) -> dict[str, bytes]:
    return {
        file.relative_to(root).as_posix(): file.read_bytes()
        for file in sorted(root.rglob("*"))
        if file.is_file()
    }


def _refused_naming(path: Path, test_file: Path, reason: str) -> None:
    with pytest.raises(UnreadableBaselineInventoryError) as refused:
        read_inventory(path)

    message = str(refused.value)
    assert str(test_file) in message
    assert reason in message
    assert "; regenerate the inventory with mise run " in message


class TestTheInventorysInvariants:
    def test_a_test_whose_oses_repeat_an_os_is_refused(self):
        with pytest.raises(DuplicateReferenceError) as refused:
            BaselineInventory(**dict(_with_oses(1, UBUNTU, UBUNTU)))

        assert "test:unit:tasks|ubuntu|tests/x.py::test_a[b%20c]" in str(
            refused.value
        )
        _refused(_with_oses(1, UBUNTU, UBUNTU), DuplicateReferenceError)

    @pytest.mark.parametrize(
        "oses", [(), (MACOS, UBUNTU)], ids=["no OS", "OSes out of order"]
    )
    def test_a_test_with_malformed_oses_is_refused(self, oses):
        _refused(_with_oses(1, *oses), UnreadableBaselineInventoryError)

    def test_a_lane_count_beyond_its_references_is_refused(self):
        _refused(_with_lane(1, baseline_count=3), ReferencesDoNotSumError)

    def test_a_lane_count_short_of_its_references_is_refused(self):
        _refused(_with_lane(1, baseline_count=1), ReferencesDoNotSumError)

    def test_a_test_split_across_entries_is_refused(self):
        example = example_inventory()
        test = example.tests[1]
        split = (
            BaselineTest(leaf=test.leaf, test=test.test, oses=(UBUNTU,)),
            BaselineTest(leaf=test.leaf, test=test.test, oses=(MACOS,)),
        )

        _refused(
            example.model_copy(
                update={"tests": (example.tests[0], *split, *example.tests[2:])}
            ),
            ReferencesDoNotSumError,
        )

    def test_a_test_on_an_os_whose_lane_is_not_listed_is_refused(self):
        with pytest.raises(
            ReferencesDoNotSumError, match="belongs to no listed lane"
        ):
            BaselineInventory(**dict(_with_oses(0, MACOS)))
        _refused(_with_oses(0, MACOS), ReferencesDoNotSumError)

    def test_a_test_on_a_leaf_no_lane_lists_is_refused(self):
        example = example_inventory()
        last = example.tests[-1]
        off_the_lanes = example.model_copy(
            update={
                "tests": (
                    *example.tests[:-1],
                    last.model_copy(update={"leaf": "test:zz:unlisted"}),
                )
            }
        )

        _refused(
            off_the_lanes,
            ReferencesDoNotSumError,
            read_as=UnreadableBaselineInventoryError,
        )

    def test_a_lane_listed_twice_is_refused(self):
        example = example_inventory()

        _refused(
            example.model_copy(
                update={"lanes": (*example.lanes, example.lanes[0])}
            ),
            ReferencesDoNotSumError,
        )

    @pytest.mark.parametrize(
        "broken",
        [
            pytest.param(
                lambda: _with_lane(0, source=UNKNOWN_RUN), id="a lane's source"
            ),
            pytest.param(
                lambda: _with_pipeline(0, check_source=UNKNOWN_RUN),
                id="a check source",
            ),
            pytest.param(
                lambda: _with_pipeline(
                    1,
                    lanes=_replaced(
                        example_inventory().pipelines[1].lanes,
                        2,
                        PipelineLane(
                            lane=_lane_key(VISUALISER, UBUNTU),
                            ran_only_in=(UNKNOWN_RUN,),
                        ),
                    ),
                ),
                id="a ran-only-in entry",
            ),
            pytest.param(
                lambda: example_inventory().model_copy(
                    update={"baseline_main_run": UNKNOWN_RUN}
                ),
                id="the baseline main run",
            ),
        ],
    )
    def test_a_run_missing_from_the_runs_is_refused(self, broken):
        _refused(broken(), UnreadableBaselineInventoryError)

    def test_a_pipeline_lane_naming_no_lane_is_refused(self):
        _refused(
            _with_pipeline(
                1,
                lanes=(
                    *example_inventory().pipelines[1].lanes,
                    PipelineLane(lane=_lane_key(DOCKER, MACOS), ran_only_in=()),
                ),
            ),
            UnreadableBaselineInventoryError,
        )

    def test_a_check_key_given_twice_is_refused(self):
        example = example_inventory()

        _refused(
            example.model_copy(
                update={"checks": (*example.checks, example.checks[0])}
            ),
            UnreadableBaselineInventoryError,
        )

    def test_a_not_run_names_its_venue_by_kind(self, tmp_path):
        document = json.loads(_written(tmp_path).read_text())

        assert document["checks"][3]["not_run"][0]["venue"] == {
            "kind": "pipeline",
            "pipeline": "push to main",
        }

    def test_a_not_run_in_a_scheduled_workflow_reads_back(self, tmp_path):
        in_the_guard = _with_not_run(
            venue=ScheduledWorkflowVenue(workflow="runtime-pin-guard.yml")
        )

        assert read_inventory(_written(tmp_path, in_the_guard)) == in_the_guard

    @pytest.mark.parametrize(
        "venue",
        [
            {
                "kind": "pipeline",
                "pipeline": "push to main",
                "workflow": "runtime-pin-guard.yml",
            },
            {"kind": "scheduled workflow", "pipeline": "push to main"},
            {"pipeline": "push to main"},
            {},
        ],
        ids=["both", "the other kind's field", "no kind", "neither"],
    )
    def test_a_not_run_venue_of_no_single_kind_is_unreadable(
        self, venue, tmp_path
    ):
        def with_venue(document: dict) -> None:
            document["checks"][3]["not_run"][0]["venue"] = venue

        path = written_inventory(
            tmp_path, example_inventory(), edit_inventory=with_venue
        )

        with pytest.raises(UnreadableBaselineInventoryError, match="venue"):
            read_inventory(path)

    @pytest.mark.parametrize(
        ("venue", "text"),
        [
            (PipelineVenue(pipeline=Pipeline.MAIN), "push to main"),
            (
                ScheduledWorkflowVenue(workflow="runtime-pin-guard.yml"),
                "runtime-pin-guard.yml",
            ),
        ],
    )
    def test_a_venue_reads_as_its_pipeline_or_workflow(self, venue, text):
        assert str(venue) == text

    def test_a_missing_pipeline_is_refused(self):
        example = example_inventory()

        _refused(
            example.model_copy(update={"pipelines": example.pipelines[:1]}),
            UnreadableBaselineInventoryError,
        )

    def test_a_pipeline_given_twice_is_refused(self):
        example = example_inventory()

        _refused(
            example.model_copy(
                update={"pipelines": (*example.pipelines, example.pipelines[0])}
            ),
            UnreadableBaselineInventoryError,
        )


class TestReadingTheInventory:
    def test_the_references_are_each_tests_on_each_os_in_test_order(self):
        example = example_inventory()
        docker, a, b, visualiser = example.tests

        assert example.references() == (
            _sourced(DOCKER, docker.test, UBUNTU, PULL_REQUEST_RUN),
            _sourced(TASKS, a.test, UBUNTU, BASELINE_RUN),
            _sourced(TASKS, a.test, MACOS, BASELINE_RUN),
            _sourced(TASKS, b.test, UBUNTU, BASELINE_RUN),
            _sourced(TASKS, b.test, MACOS, BASELINE_RUN),
            _sourced(VISUALISER, visualiser.test, UBUNTU, BASELINE_RUN),
            _sourced(VISUALISER, visualiser.test, MACOS, BASELINE_RUN),
        )

    def test_each_reference_comes_from_its_lanes_source(self):
        example = example_inventory()
        lanes = _replaced(
            example.lanes,
            2,
            example.lanes[2].model_copy(update={"source": OLDER_MAIN_RUN}),
        )
        a = example.tests[1]

        references = _varied(lanes=lanes).references()

        assert references[1:3] == (
            _sourced(TASKS, a.test, UBUNTU, BASELINE_RUN),
            _sourced(TASKS, a.test, MACOS, OLDER_MAIN_RUN),
        )

    def test_a_copy_with_other_lanes_derives_its_references_from_them(self):
        example = example_inventory()
        lanes = _replaced(
            example.lanes,
            2,
            example.lanes[2].model_copy(update={"source": OLDER_MAIN_RUN}),
        )
        a = example.tests[1]

        references = example.model_copy(update={"lanes": lanes}).references()

        assert references[2] == _sourced(TASKS, a.test, MACOS, OLDER_MAIN_RUN)

    def test_a_copy_with_other_tests_derives_its_references_from_them(self):
        example = example_inventory()

        copied = example.model_copy(update={"tests": example.tests[:1]})

        assert len(copied.references()) == 1

    def test_a_lanes_tests_are_those_with_its_leaf_on_its_os(self):
        example = example_inventory()

        assert example.tests_of(_lane_key(TASKS, MACOS)) == example.tests[1:3]
        assert example.tests_of(_lane_key(DOCKER, MACOS)) == ()

    def test_a_pipeline_is_found_by_name(self):
        example = example_inventory()

        assert example.pipeline(Pipeline.MAIN) == example.pipelines[1]

    def test_the_lane_sources_beyond_the_baseline_name_their_lanes(self):
        assert example_inventory().lane_sources_beyond_baseline() == (
            LaneSource(
                run=PULL_REQUEST_RUN, lanes=(_lane_key(DOCKER, UBUNTU),)
            ),
        )


class TestAttemptsAndPipelines:
    def test_an_attempt_is_its_run_and_attempt_number(self):
        assert attempt_id(12, 2) == "12/2"

    def test_an_attempt_reads_back_as_its_run_and_attempt_number(self):
        assert run_and_attempt(attempt_id(48501144593, 3)) == (48501144593, 3)

    def test_attempts_order_by_run_number_rather_than_by_text(self):
        assert sorted(["100/1", "99/2", "99/1"], key=run_and_attempt) == [
            "99/1",
            "99/2",
            "100/1",
        ]

    def test_a_records_attempt_is_its_run_and_attempt_number(self):
        assert attempt_id_of(run_record(48501144593, attempt=3)) == (
            "48501144593/3"
        )

    @pytest.mark.parametrize(
        ("event", "pipeline"),
        [
            (RunEvent.PUSH, Pipeline.MAIN),
            (RunEvent.PULL_REQUEST, Pipeline.PULL_REQUEST),
        ],
    )
    def test_a_pipeline_is_its_runs_event(self, event, pipeline):
        assert Pipeline.of(event) is pipeline

    def test_a_scheduled_run_is_of_no_pipeline(self):
        with pytest.raises(ValueError, match="schedule"):
            Pipeline.of(RunEvent.SCHEDULE)
