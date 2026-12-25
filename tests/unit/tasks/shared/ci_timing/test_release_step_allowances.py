from fractions import Fraction
from pathlib import Path

import pytest

from tasks.shared.ci_timing.errors import UnreadableReleaseStepAllowancesError
from tasks.shared.ci_timing.record import (
    CiRunRecord,
    JobConclusion,
    NotReported,
    NotReportedReason,
    Reported,
    RunEvent,
    StepRecord,
)
from tasks.shared.ci_timing.release_step_allowances import (
    RELEASE_STEP_ALLOWANCES_FILE,
    CitedRunUnavailable,
    EvidenceDoesNotHold,
    EvidenceHolds,
    MeasurementCitation,
    RecordedAcceptance,
    ReleaseStepAllowance,
    check_citation,
    load_release_step_allowances,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.step_identity import (
    ActionUse,
    TaskRun,
    identity_of_command,
)
from tasks.shared.ci_timing.unreadable_run import UnreadableRun
from tests.unit.tasks.shared.ci_timing.doubles import job_record, run_record

CITED = """\
[[allowance]]
tasks = ["release:prepare"]
seconds = "5051"

[allowance.citation]
run = "51522550007/2"
job = "Create prerelease"
step = "Prepare prerelease"
measured_seconds = "5051"
why = "the matching prerelease step does the same work"
"""
ACCEPTED = """\
[[allowance]]
tasks = ["release:sign"]
seconds = "12.5"

[allowance.acceptance]
accepted_by = "Toby Clemson"
why = "signing takes seconds"
"""


def _file(tmp_path: Path, *allowances: str, version: int = 1) -> Path:
    path = tmp_path / "allowances.toml"
    path.write_text(f"format_version = {version}\n\n" + "\n".join(allowances))
    return path


def _refusal(path: Path) -> str:
    with pytest.raises(UnreadableReleaseStepAllowancesError) as refusal:
        load_release_step_allowances(path)
    return str(refusal.value)


def _refused_as(path: Path, fault: str) -> str:
    return f"{path} is not a release step allowances file: {fault}"


def test_a_cited_allowance_is_read_with_its_citation(tmp_path: Path) -> None:
    assert load_release_step_allowances(_file(tmp_path, CITED)) == (
        ReleaseStepAllowance(
            identity=TaskRun(("release:prepare",)),
            seconds=Fraction(5051),
            evidence=MeasurementCitation(
                run=RunReference(51522550007, 2),
                job="Create prerelease",
                step="Prepare prerelease",
                measured_seconds=Fraction(5051),
                why="the matching prerelease step does the same work",
            ),
        ),
    )


def test_an_accepted_allowance_is_read_with_who_and_why(
    tmp_path: Path,
) -> None:
    assert load_release_step_allowances(_file(tmp_path, ACCEPTED)) == (
        ReleaseStepAllowance(
            identity=TaskRun(("release:sign",)),
            seconds=Fraction(25, 2),
            evidence=RecordedAcceptance(
                accepted_by="Toby Clemson", why="signing takes seconds"
            ),
        ),
    )


@pytest.mark.parametrize(
    ("step_key", "identity"),
    [
        ('action = "actions/attest"', ActionUse("actions/attest")),
        (
            'command = "mise run release:sign"',
            identity_of_command("mise run release:sign"),
        ),
        ('command = "echo done"', identity_of_command("echo done")),
    ],
)
def test_an_allowance_keyed_by_action_or_command_is_read_as_that_identity(
    tmp_path: Path, step_key: str, identity: object
) -> None:
    path = _file(
        tmp_path, ACCEPTED.replace('tasks = ["release:sign"]', step_key)
    )

    [allowance] = load_release_step_allowances(path)

    assert allowance.identity == identity


def test_an_unknown_key_is_refused(tmp_path: Path) -> None:
    path = _file(
        tmp_path,
        CITED,
        ACCEPTED,
        ACCEPTED.replace('seconds = "12.5"', 'seconds = "12.5"\nsecond = 1'),
    )

    assert _refusal(path) == _refused_as(
        path,
        "allowance 3 (tasks = [\"release:sign\"]) has unknown keys ['second']",
    )


def test_an_unknown_key_in_a_citation_is_refused(tmp_path: Path) -> None:
    path = _file(tmp_path, CITED + "colour = 1\n")

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 (tasks = ["release:prepare"]), citation, has unknown '
        "keys ['colour']",
    )


def test_an_unknown_key_in_the_file_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "allowances.toml"
    path.write_text("format_version = 1\ncolour = 1\n")

    assert _refusal(path) == _refused_as(
        path, "the file has unknown keys ['colour']"
    )


def test_an_allowance_naming_no_step_is_refused(tmp_path: Path) -> None:
    path = _file(tmp_path, ACCEPTED.replace('tasks = ["release:sign"]\n', ""))

    assert _refusal(path) == _refused_as(
        path,
        "allowance 1 names no step: give one of tasks, action or command",
    )


def test_an_allowance_naming_two_steps_is_refused(tmp_path: Path) -> None:
    path = _file(
        tmp_path,
        ACCEPTED.replace(
            'tasks = ["release:sign"]',
            'tasks = ["release:sign"]\naction = "actions/attest"',
        ),
    )

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 names two steps (tasks = ["release:sign"], action = '
        '"actions/attest"): give one of tasks, action or command',
    )


@pytest.mark.parametrize(
    "tasks", ["[]", '"release:sign"', '["release:sign", 3]']
)
def test_an_allowance_whose_tasks_are_not_task_names_is_refused(
    tmp_path: Path, tasks: str
) -> None:
    path = _file(
        tmp_path,
        ACCEPTED.replace('tasks = ["release:sign"]', f"tasks = {tasks}"),
    )

    assert "not a list of task names" in _refusal(path)


def test_an_allowance_with_both_citation_and_acceptance_is_refused(
    tmp_path: Path,
) -> None:
    path = _file(tmp_path, CITED + ACCEPTED.split("\n", 3)[3])

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 (tasks = ["release:prepare"]) gives both a citation '
        "and an acceptance: give one",
    )


def test_an_allowance_with_neither_citation_nor_acceptance_is_refused(
    tmp_path: Path,
) -> None:
    path = _file(
        tmp_path, ACCEPTED.split("\n[allowance.acceptance]", maxsplit=1)[0]
    )

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 (tasks = ["release:sign"]) gives neither a citation '
        "nor an acceptance: give one",
    )


@pytest.mark.parametrize(
    ("seconds", "shown"),
    [
        ('"12.5s"', "'12.5s'"),
        ("12.5", "12.5"),
        ('"0"', "'0'"),
        ('"-3"', "'-3'"),
    ],
)
def test_seconds_that_are_not_a_positive_decimal_are_refused(
    tmp_path: Path, seconds: str, shown: str
) -> None:
    path = _file(
        tmp_path,
        ACCEPTED.replace('seconds = "12.5"', f"seconds = {seconds}"),
    )

    assert _refusal(path) == _refused_as(
        path,
        f'allowance 1 (tasks = ["release:sign"]) gives seconds as {shown}, '
        "not a positive decimal string",
    )


def test_a_cited_measurement_that_is_not_a_positive_decimal_is_refused(
    tmp_path: Path,
) -> None:
    path = _file(
        tmp_path,
        CITED.replace('measured_seconds = "5051"', 'measured_seconds = "x"'),
    )

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 (tasks = ["release:prepare"]), citation, gives '
        "measured_seconds as 'x', not a positive decimal string",
    )


def test_a_citation_of_an_unreadable_run_reference_is_refused(
    tmp_path: Path,
) -> None:
    path = _file(tmp_path, CITED.replace('"51522550007/2"', '"latest"'))

    assert _refusal(path) == _refused_as(
        path,
        'allowance 1 (tasks = ["release:prepare"]), citation, gives run '
        "as 'latest', not <run-id> or <run-id>/<attempt>",
    )


@pytest.mark.parametrize(
    ("text", "fault"),
    [
        (
            "allowance = 3\n",
            "the file gives allowance as 3, not tables",
        ),
        (
            ACCEPTED.replace('"Toby Clemson"', "3"),
            'allowance 1 (tasks = ["release:sign"]), acceptance, gives '
            "accepted_by as 3, not a string",
        ),
        (
            ACCEPTED.replace('tasks = ["release:sign"]', "action = 3"),
            "allowance 1 (action = 3) gives action as 3, not a string",
        ),
        (
            ACCEPTED.split("\n[allowance.acceptance]", maxsplit=1)[0]
            + '\nacceptance = "yes"\n',
            'allowance 1 (tasks = ["release:sign"]) gives acceptance as '
            "'yes', not a table",
        ),
    ],
)
def test_a_value_of_the_wrong_kind_is_refused(
    tmp_path: Path, text: str, fault: str
) -> None:
    path = _file(tmp_path, text)

    assert _refusal(path) == _refused_as(path, fault)


def test_a_missing_citation_key_is_refused(tmp_path: Path) -> None:
    path = _file(tmp_path, CITED.replace('job = "Create prerelease"\n', ""))

    assert _refusal(path) == _refused_as(
        path, 'allowance 1 (tasks = ["release:prepare"]), citation, has no job'
    )


@pytest.mark.parametrize(("version", "shown"), [("2", "2"), ('"1"', "'1'")])
def test_a_wrong_format_version_is_refused(
    tmp_path: Path, version: str, shown: str
) -> None:
    path = tmp_path / "allowances.toml"
    path.write_text(f"format_version = {version}\n\n{CITED}")

    assert _refusal(path) == _refused_as(
        path,
        f"the file is at format_version {shown}; only 1 is read",
    )


def test_two_allowances_for_one_identity_are_refused(tmp_path: Path) -> None:
    path = _file(
        tmp_path,
        CITED,
        ACCEPTED,
        ACCEPTED.replace(
            'tasks = ["release:sign"]', 'command = "mise run release:sign"'
        ),
    )

    assert _refusal(path) == _refused_as(
        path, "allowances 2 and 3 are both for the step release:sign"
    )


def test_a_missing_file_is_refused_rather_than_read_as_empty(
    tmp_path: Path,
) -> None:
    path = tmp_path / "absent.toml"

    assert _refusal(path) == (
        f"{path} cannot be read as release step allowances: it does not exist"
    )


def test_an_unreadable_file_is_refused(tmp_path: Path) -> None:
    assert _refusal(tmp_path).startswith(
        f"{tmp_path} cannot be read as release step allowances: "
    )


def test_a_file_that_is_not_toml_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "allowances.toml"
    path.write_text("[[allowance]\n")

    assert _refusal(path).startswith(f"{path} is not TOML: ")


CITATION = MeasurementCitation(
    run=RunReference(51522550007, 2),
    job="Create prerelease",
    step="Prepare prerelease",
    measured_seconds=Fraction(5051),
    why="the matching prerelease step does the same work",
)


def _cited(
    *steps: StepRecord,
    job: str = "Create prerelease",
    conclusion: JobConclusion = JobConclusion.SUCCESS,
) -> CiRunRecord:
    return run_record(
        51522550007,
        job_record(job, steps=steps, conclusion=conclusion),
        attempt=2,
        event=RunEvent.PUSH,
    )


def _step(seconds: float, name: str = "Prepare prerelease") -> StepRecord:
    return StepRecord(
        name=name,
        command=Reported(value="mise run prerelease:prepare"),
        execution_seconds=Reported(value=seconds),
    )


@pytest.mark.parametrize(
    ("allowance", "check"),
    [
        (Fraction(5051), EvidenceHolds(Fraction(5051))),
        (Fraction(5300), EvidenceHolds(Fraction(5051))),
        (
            Fraction(5400),
            EvidenceDoesNotHold(
                "the allowance of 5400 s lies 349 s from the 5051 s "
                "measured, beyond 5% of it"
            ),
        ),
        (
            Fraction(4790),
            EvidenceDoesNotHold(
                "the allowance of 4790 s lies 261 s from the 5051 s "
                "measured, beyond 5% of it"
            ),
        ),
    ],
)
def test_cited_evidence_holds_within_five_percent(
    allowance: Fraction, check: object
) -> None:
    assert check_citation(CITATION, allowance, _cited(_step(5051))) == check


def test_the_tolerance_is_taken_of_the_measurement() -> None:
    citation = MeasurementCitation(
        run=CITATION.run,
        job=CITATION.job,
        step=CITATION.step,
        measured_seconds=Fraction(100),
        why=CITATION.why,
    )

    assert check_citation(
        citation, Fraction("95.2"), _cited(_step(100))
    ) == EvidenceHolds(Fraction(100))


def test_cited_evidence_needs_the_stored_measurement_to_match_the_record() -> (
    None
):
    assert check_citation(
        CITATION, Fraction(5051), _cited(_step(5050))
    ) == EvidenceDoesNotHold(
        "the citation states 5051 s measured, but the run measures 5050 s"
    )


def test_cited_evidence_from_an_unreadable_run_is_unavailable() -> None:
    why = (
        "no saved copy of run 51522550007 under /copies; read it once over "
        "the network"
    )

    assert check_citation(
        CITATION, Fraction(5051), UnreadableRun(why)
    ) == CitedRunUnavailable(why)


@pytest.mark.parametrize(
    "conclusion", [JobConclusion.FAILURE, JobConclusion.CANCELLED]
)
def test_cited_evidence_from_a_job_that_did_not_succeed_does_not_hold(
    conclusion: JobConclusion,
) -> None:
    assert check_citation(
        CITATION, Fraction(5051), _cited(_step(5051), conclusion=conclusion)
    ) == EvidenceDoesNotHold(
        "the cited job 'Create prerelease' did not succeed"
    )


def test_cited_evidence_naming_a_missing_job_does_not_hold() -> None:
    assert check_citation(
        CITATION, Fraction(5051), _cited(_step(5051), job="Release")
    ) == EvidenceDoesNotHold("no job named 'Create prerelease'")


@pytest.mark.parametrize(
    ("steps", "why"),
    [
        ((_step(5051, name="Prepare"),), "0 steps named 'Prepare prerelease'"),
        ((_step(5051), _step(5051)), "2 steps named 'Prepare prerelease'"),
    ],
    ids=["missing", "ambiguous"],
)
def test_cited_evidence_naming_a_missing_or_ambiguous_step_does_not_hold(
    steps: tuple[StepRecord, ...], why: str
) -> None:
    assert check_citation(
        CITATION, Fraction(5051), _cited(*steps)
    ) == EvidenceDoesNotHold(why)


def test_a_skipped_cited_step_does_not_hold() -> None:
    skipped = StepRecord(
        name="Prepare prerelease",
        command=Reported(value="mise run prerelease:prepare"),
        execution_seconds=NotReported(
            reason=NotReportedReason.STEP_DID_NOT_RUN
        ),
    )

    assert check_citation(
        CITATION, Fraction(5051), _cited(skipped)
    ) == EvidenceDoesNotHold(
        "the cited step's execution is not reported: the step did not run"
    )


def test_the_committed_allowances_file_is_readable() -> None:
    assert load_release_step_allowances(RELEASE_STEP_ALLOWANCES_FILE)


def test_each_committed_citation_states_its_allowance_as_measured() -> None:
    cited = [
        allowance
        for allowance in load_release_step_allowances(
            RELEASE_STEP_ALLOWANCES_FILE
        )
        if isinstance(allowance.evidence, MeasurementCitation)
    ]

    assert cited
    assert all(
        allowance.seconds == allowance.evidence.measured_seconds
        for allowance in cited
    )
