import re
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

import pytest

from tasks.shared.ci_timing.prerelease_step_times import (
    ExcludedProbe,
    MedianOfPrereleaseSteps,
    NoRecordedTime,
    PrereleaseJobStanding,
    SkippedByCondition,
    SumOfTaskMedians,
)
from tasks.shared.ci_timing.release_estimate import (
    AcceptedAllowance,
    CitedAllowance,
    EstimatedFromRun,
    EstimatedStep,
    MissingAllowance,
    ReleaseEstimate,
    StepSource,
)
from tasks.shared.ci_timing.release_estimate_report import (
    release_estimate_report,
)
from tasks.shared.ci_timing.release_step_allowances import (
    CitationCheck,
    CitedRunUnavailable,
    EvidenceDoesNotHold,
    EvidenceHolds,
    MeasurementCitation,
    RecordedAcceptance,
    ReleaseStepAllowance,
    load_release_step_allowances,
)
from tasks.shared.ci_timing.run_reference import RunReference
from tasks.shared.ci_timing.step_identity import (
    ActionUse,
    ShellCommand,
    StepIdentity,
    TaskRun,
)

WORKFLOW = ".github/workflows/main.yml"
WITHDRAW_CONDITION = "steps.token.outputs.withdraw == 'true'"
PREPARE = TaskRun(("prerelease:prepare",))
SIGN = TaskRun(("prerelease:sign",))
CITATION = MeasurementCitation(
    run=RunReference(51522550007, 2),
    job="Create prerelease",
    step="Prepare prerelease",
    measured_seconds=Fraction(5051),
    why="the matching prerelease step does the same work",
)
ACCEPTANCE = RecordedAcceptance(
    accepted_by="Toby Clemson", why="signing takes seconds"
)
RUN = EstimatedFromRun(
    reference=RunReference(51498542558, 4),
    qualifying=True,
    provisional=True,
    prerelease_job=PrereleaseJobStanding.GREEN,
)


def _median(identity: StepIdentity, name: str, *seconds: int) -> StepSource:
    return MedianOfPrereleaseSteps(
        identity, (name,), tuple(Fraction(second) for second in seconds)
    )


def _cited(check: CitationCheck, seconds: int = 5051) -> CitedAllowance:
    return CitedAllowance(
        identity=TaskRun(("release:prepare",)),
        allowance_seconds=Fraction(seconds),
        citation=CITATION,
        check=check,
    )


def _estimate(
    *steps: EstimatedStep,
    path_jobs: tuple[str, ...] = ("release",),
    counted_chain: tuple[str, ...] = ("release",),
    runs: tuple[EstimatedFromRun, ...] = (RUN,),
    unused: tuple[ReleaseStepAllowance, ...] = (),
) -> ReleaseEstimate:
    return ReleaseEstimate(
        workflow=WORKFLOW,
        runs=runs,
        path_jobs=path_jobs,
        counted_chain=counted_chain,
        steps=steps,
        unused_allowances=unused,
    )


def _step(name: str, source: StepSource, job: str = "release") -> EstimatedStep:
    return EstimatedStep(job=job, step=name, source=source)


COMPLETE = _estimate(
    _step("Prepare post-stable prerelease", _median(PREPARE, "Prepare", 600)),
    _step("Sign post-stable prerelease", _median(SIGN, "Sign", 13)),
)
INCOMPLETE = _estimate(
    _step("Prepare post-stable prerelease", _median(PREPARE, "Prepare", 600)),
    _step(
        "Build the release docs",
        NoRecordedTime(TaskRun(("docs:build",)), ("Build the docs",), None),
    ),
    _step("Finalise stable release", MissingAllowance(TaskRun(("f",)))),
)


def _report(estimate: ReleaseEstimate) -> list[str]:
    return release_estimate_report(estimate).splitlines()


def _line_for(estimate: ReleaseEstimate, step: str) -> str:
    [line] = [
        line for line in _report(estimate) if line.startswith(f"    {step}:")
    ]
    return line


def test_the_report_opens_with_the_total_beside_the_aim() -> None:
    assert _report(COMPLETE)[0] == (
        f"Release estimate for {WORKFLOW}: 10.2 min (613 s); aim 10-15 min: met"
    )


def test_a_total_outside_the_aim_says_it_is_not_met() -> None:
    estimate = _estimate(
        _step("Prepare", _median(PREPARE, "Prepare", 10842)),
    )

    assert _report(estimate)[0] == (
        f"Release estimate for {WORKFLOW}: 180.7 min (10842 s); "
        f"aim 10-15 min: not met"
    )


def test_a_total_under_the_aim_meets_it() -> None:
    estimate = _estimate(_step("Prepare", _median(PREPARE, "Prepare", 540)))

    assert _report(estimate)[0] == (
        f"Release estimate for {WORKFLOW}: 9.0 min (540 s); aim 10-15 min: met"
    )


def test_the_opening_line_says_how_much_of_the_total_is_from_allowances() -> (
    None
):
    estimate = _estimate(
        _step("Prepare", _median(PREPARE, "Prepare", 600)),
        _step("Prepare stable release", _cited(EvidenceHolds(Fraction(5051)))),
    )

    assert _report(estimate)[0] == (
        f"Release estimate for {WORKFLOW}: 94.2 min (5651 s), of which "
        f"84.2 min (5051 s) is from allowances; aim 10-15 min: not met"
    )


def test_an_incomplete_opening_line_says_how_much_is_from_allowances() -> None:
    estimate = _estimate(
        *INCOMPLETE.steps,
        _step("Prepare stable release", _cited(EvidenceHolds(Fraction(5051)))),
    )

    assert _report(estimate)[0].startswith(
        f"Release estimate for {WORKFLOW}: INCOMPLETE: at least 94.2 min "
        f"(5651 s), of which 84.2 min (5051 s) is from allowances, over 2 of "
        f"4 steps; "
    )


def test_an_incomplete_estimate_says_so_in_its_opening_line() -> None:
    assert _report(INCOMPLETE)[0] == (
        f"Release estimate for {WORKFLOW}: INCOMPLETE: at least 10.0 min "
        f"(600 s) over 1 of 3 steps; aim 10-15 min; 2 steps have no time, "
        f"listed below"
    )


UNTIMED = NoRecordedTime(TaskRun(("docs:build",)), ("Build the docs",), None)


def _branching(*steps: EstimatedStep) -> ReleaseEstimate:
    return _estimate(
        _step("Stage", _median(PREPARE, "P", 10), job="stage"),
        _step("Left", _median(PREPARE, "P", 30), job="left"),
        _step("Right", _median(PREPARE, "P", 20), job="right"),
        _step("Release", _median(PREPARE, "P", 5)),
        *steps,
        path_jobs=("stage", "left", "right", "release"),
        counted_chain=("stage", "left", "release"),
    )


def test_a_step_without_a_time_off_the_counted_chain_is_named_apart() -> None:
    estimate = _branching(_step("Build", UNTIMED, job="right"))

    assert _report(estimate)[0] == (
        f"Release estimate for {WORKFLOW}: INCOMPLETE: at least 0.8 min "
        f"(45 s) over 3 of 3 steps; aim 10-15 min; every counted step has a "
        f"time, but 1 step off the counted chain has none, which may change "
        f"it; listed below"
    )


def test_steps_without_a_time_on_and_off_the_chain_are_counted_apart() -> None:
    estimate = _branching(
        _step("Build", UNTIMED),
        _step("Build here", UNTIMED, job="right"),
        _step("Build there", UNTIMED, job="right"),
    )

    assert _report(estimate)[0] == (
        f"Release estimate for {WORKFLOW}: INCOMPLETE: at least 0.8 min "
        f"(45 s) over 3 of 4 steps; aim 10-15 min; 1 step has no time, and "
        f"2 more off the counted chain, which may change it; listed below"
    )


def test_the_probe_is_not_counted_among_the_steps() -> None:
    estimate = _estimate(
        _step("Probe the runner's speed", ExcludedProbe()),
        *INCOMPLETE.steps,
    )

    assert " over 1 of 3 steps; " in _report(estimate)[0]


def test_one_step_without_a_time_is_counted_in_the_singular() -> None:
    estimate = _estimate(*INCOMPLETE.steps[:2])

    assert _report(estimate)[0].endswith("; 1 step has no time, listed below")


def test_a_complete_estimate_says_so() -> None:
    report = _report(COMPLETE)

    assert "INCOMPLETE" not in report[0]
    assert "Incomplete: none" in report


def test_every_step_is_listed_with_its_source() -> None:
    estimate = _estimate(
        _step(
            "Attest",
            MedianOfPrereleaseSteps(
                ActionUse("actions/attest-build-provenance"),
                ("Attest binary", "Attest checksums"),
                (Fraction(2), Fraction(4), Fraction(6), Fraction(8)),
            ),
        ),
        _step(
            "Prepare and sign",
            SumOfTaskMedians(
                (
                    MedianOfPrereleaseSteps(
                        PREPARE, ("Prepare prerelease",), (Fraction(200),)
                    ),
                    MedianOfPrereleaseSteps(
                        SIGN, ("Sign prerelease",), (Fraction(20),)
                    ),
                )
            ),
        ),
        _step("Prepare stable release", _cited(EvidenceHolds(Fraction(5051)))),
        _step(
            "Sign stable release",
            AcceptedAllowance(
                TaskRun(("release:sign",)), Fraction(13), ACCEPTANCE
            ),
        ),
    )

    assert _line_for(estimate, "Attest") == (
        "    Attest: 0.1 min (5 s); median of 4 times of the prerelease "
        'job\'s "Attest binary", "Attest checksums"'
    )
    assert _line_for(estimate, "Prepare and sign") == (
        "    Prepare and sign: 3.7 min (220 s); sum of task medians: "
        'prerelease:prepare 3.3 min (200 s) from "Prepare prerelease"; '
        'prerelease:sign 0.3 min (20 s) from "Sign prerelease"'
    )
    assert _line_for(estimate, "Prepare stable release") == (
        "    Prepare stable release: 84.2 min (5051 s); allowance: the "
        "matching prerelease step does the same work; cited: 51522550007/2 "
        '"Create prerelease" / "Prepare prerelease", 5051 s; re-read 5051 s, '
        "holds"
    )
    assert _line_for(estimate, "Sign stable release") == (
        "    Sign stable release: 0.2 min (13 s); allowance: signing takes "
        "seconds; accepted by Toby Clemson"
    )


def test_a_cited_allowance_that_does_not_hold_shows_its_figure_and_why() -> (
    None
):
    estimate = _estimate(
        _step(
            "Prepare stable release",
            _cited(EvidenceDoesNotHold("the run measures 13 s"), seconds=100),
        )
    )

    assert _line_for(estimate, "Prepare stable release") == (
        "    Prepare stable release: no time; allowance of 1.7 min (100 s): "
        "the matching prerelease step does the same work; cited: "
        '51522550007/2 "Create prerelease" / "Prepare prerelease", 5051 s; '
        "does not hold: the run measures 13 s"
    )


@pytest.mark.parametrize(
    ("seconds", "shown"),
    [
        (Fraction(13), "0.2 min (13 s)"),
        (Fraction(4326), "72.1 min (4326 s)"),
        (Fraction(8641, 2), "72.0 min (4321 s)"),
        (Fraction(3), "0.1 min (3 s)"),
    ],
)
def test_each_step_shows_seconds_beside_minutes(
    seconds: Fraction, shown: str
) -> None:
    estimate = _estimate(
        _step("Prepare", MedianOfPrereleaseSteps(PREPARE, ("P",), (seconds,)))
    )

    assert _line_for(estimate, "Prepare").startswith(f"    Prepare: {shown};")


def test_the_report_lists_each_run_with_its_qualification_and_standing() -> (
    None
):
    estimate = replace(
        COMPLETE,
        runs=(
            RUN,
            EstimatedFromRun(
                reference=RunReference(12, 1),
                qualifying=False,
                provisional=False,
                prerelease_job=PrereleaseJobStanding.ABSENT,
            ),
        ),
    )

    report = _report(estimate)

    runs_at = report.index("Runs read:")
    assert report[runs_at + 1 : runs_at + 3] == [
        "  51498542558/4: qualifying, provisional; its prerelease job "
        "succeeded; its times are used",
        "  12/1: not qualifying, final; no job of the record has the "
        "prerelease job's name",
    ]


def test_the_report_marks_a_job_off_the_counted_chain() -> None:
    estimate = _estimate(
        _step("Stage", _median(PREPARE, "P", 10), job="stage"),
        _step("Left", _median(PREPARE, "P", 30), job="left"),
        _step("Right", _median(PREPARE, "P", 20), job="right"),
        _step("Release", _median(PREPARE, "P", 5)),
        path_jobs=("stage", "left", "right", "release"),
        counted_chain=("stage", "left", "release"),
    )

    report = _report(estimate)

    assert [line for line in report if re.fullmatch(r"  \S.*", line)][:4] == [
        "  stage (counted)",
        "  left (counted)",
        "  right (not counted: off the longest chain)",
        "  release (counted)",
    ]


def test_a_condition_skipped_step_is_named_with_its_condition() -> None:
    estimate = _estimate(
        _step(
            "Withdraw mise's copy of the job token",
            SkippedByCondition(WITHDRAW_CONDITION),
        )
    )

    assert _line_for(estimate, "Withdraw mise's copy of the job token") == (
        "    Withdraw mise's copy of the job token: 0.0 min (0 s); skipped "
        f"by its condition: {WITHDRAW_CONDITION}"
    )


def test_the_probe_is_named_as_excluded() -> None:
    estimate = _estimate(_step("Probe the runner's speed", ExcludedProbe()))

    assert _line_for(estimate, "Probe the runner's speed") == (
        "    Probe the runner's speed: excluded: the runner-speed probe"
    )


def test_a_step_without_a_recorded_time_names_what_is_missing() -> None:
    estimate = _estimate(
        _step(
            "Build the release docs",
            NoRecordedTime(TaskRun(("docs:build",)), ("Build the docs",), None),
        ),
        _step(
            "Prepare and build",
            NoRecordedTime(
                TaskRun(("prerelease:prepare", "docs:build")),
                ("Prepare prerelease", "Build the docs"),
                TaskRun(("docs:build",)),
            ),
        ),
    )

    report = _report(estimate)

    assert _line_for(estimate, "Build the release docs") == (
        "    Build the release docs: no time; no recorded time for the "
        'prerelease job\'s "Build the docs" in the runs read'
    )
    assert _line_for(estimate, "Prepare and build") == (
        "    Prepare and build: no time; no recorded time for its part "
        "docs:build in the runs read"
    )
    incomplete_at = report.index("Incomplete:")
    assert report[incomplete_at + 1] == (
        "  release / Build the release docs: no recorded time for the "
        'prerelease job\'s "Build the docs" in the runs read'
    )


@pytest.mark.parametrize(
    "identity",
    [
        TaskRun(("release:finalise",)),
        TaskRun(("release:a", "release:b --fix")),
        ActionUse("actions/upload-release-asset"),
        ShellCommand('echo "release"\ngh release edit --draft=false'),
    ],
)
def test_a_missing_allowance_is_listed_with_a_stanza_to_paste(
    identity: StepIdentity, tmp_path: Path
) -> None:
    estimate = _estimate(_step("Finalise", MissingAllowance(identity)))

    report = _report(estimate)

    assert _line_for(estimate, "Finalise") == (
        "    Finalise: no time; release-only, with no allowance"
    )
    incomplete_at = report.index("Incomplete:")
    assert report[incomplete_at + 1] == (
        "  release / Finalise: release-only, with no allowance; add one to "
        "the allowances file:"
    )
    stanza = report[incomplete_at + 2 : report.index("Unused allowances: none")]
    assert stanza[0] == "      [[allowance]]"
    assert '      seconds = ""' in stanza
    assert "      [allowance.citation]" in stanza
    filled = (
        "\n".join(stanza)
        .replace('""', '"1"')
        .replace('run = "1"', 'run = "1/1"')
    )
    allowances = tmp_path / "allowances.toml"
    allowances.write_text(f"format_version = 1\n{filled}\n")
    [allowance] = load_release_step_allowances(allowances)
    assert allowance.identity == identity


def test_unused_allowances_are_listed() -> None:
    estimate = replace(
        COMPLETE,
        unused_allowances=(
            ReleaseStepAllowance(
                TaskRun(("release:unused",)), Fraction(60), ACCEPTANCE
            ),
        ),
    )

    report = _report(estimate)

    unused_at = report.index("Unused allowances:")
    assert report[unused_at + 1] == (
        '  tasks = ["release:unused"]: 1.0 min (60 s); no release-only step '
        "on the path has this identity"
    )


def test_no_unused_allowance_says_none() -> None:
    assert "Unused allowances: none" in _report(COMPLETE)


def test_an_unavailable_cited_run_is_listed_with_its_remedy() -> None:
    estimate = _estimate(
        _step(
            "Prepare stable release",
            _cited(
                CitedRunUnavailable(
                    "no saved copy of run 51522550007 under /copies; save it "
                    "with measure:ci-run"
                )
            ),
        )
    )

    report = _report(estimate)

    incomplete_at = report.index("Incomplete:")
    assert report[incomplete_at + 1] == (
        "  release / Prepare stable release: allowance of 84.2 min (5051 s): "
        "the matching prerelease step does the same work; cited: "
        '51522550007/2 "Create prerelease" / "Prepare prerelease", 5051 s; '
        "the cited run is unavailable: no saved copy of run 51522550007 "
        "under /copies; save it with measure:ci-run"
    )


def test_the_report_states_what_the_estimate_assumes() -> None:
    assert _report(COMPLETE)[-2] == (
        "Assumed: each matched step takes as long as the prerelease job's "
        "run of it, even after earlier work in the same release job; so the "
        "post-stable prerelease:prepare, which follows release:prepare's "
        "compile in the same job and target directory, is timed as a first "
        "compile, which no release has measured"
    )


def test_the_report_names_what_the_estimate_leaves_out() -> None:
    assert _report(COMPLETE)[-1] == (
        "Left out: job setup (Set up job); post steps and Complete job; the "
        "runner queue; the wait for the accelerator-release lock; the "
        "approve-release job after its approval: its runner's setup and its "
        "steps"
    )


def test_the_report_reads_in_order() -> None:
    report = _report(COMPLETE)

    assert report == [
        f"Release estimate for {WORKFLOW}: 10.2 min (613 s); "
        "aim 10-15 min: met",
        "Steps:",
        "  release (counted)",
        "    Prepare post-stable prerelease: 10.0 min (600 s); median of 1 "
        'time of the prerelease job\'s "Prepare"',
        "    Sign post-stable prerelease: 0.2 min (13 s); median of 1 time "
        'of the prerelease job\'s "Sign"',
        "Incomplete: none",
        "Unused allowances: none",
        "Runs read:",
        "  51498542558/4: qualifying, provisional; its prerelease job "
        "succeeded; its times are used",
        "Assumed: each matched step takes as long as the prerelease job's "
        "run of it, even after earlier work in the same release job; so the "
        "post-stable prerelease:prepare, which follows release:prepare's "
        "compile in the same job and target directory, is timed as a first "
        "compile, which no release has measured",
        "Left out: job setup (Set up job); post steps and Complete job; the "
        "runner queue; the wait for the accelerator-release lock; the "
        "approve-release job after its approval: its runner's setup and its "
        "steps",
    ]
