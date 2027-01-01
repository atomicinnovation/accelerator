"""A failed job's failure: its step, task and test, and what caused it.

``rejected-push`` is the step-attribution fixture of job 137252798247 of run
45032281846 (see ``test_job_log.py``). Each fixture under ``failures/`` is a
trimmed excerpt of a real failed job's log, keeping its first line, each
step's opening line and the failing step's failure, beside its job's API
entry from ``gh api repos/atomicinnovation/accelerator/actions/jobs/<id>``:

- ``deny-check``: job 147951220206 of run 48200419072, whose ``deny:check``
  met new advisories (lines 1, 52, 150, 154, 297-330 and 2780-2826 of
  ``gh api --allow-escape-sequences
  repos/atomicinnovation/accelerator/actions/jobs/147951220206/logs``);
- ``docs-audit-check``: job 145695868257 of run 47527031468, whose
  ``docs:audit:check`` met advisory ignores past their review-by date (lines
  1, 52, 451 and 602-681);
- ``test-integration-deny``: job 129161486043 of run 42617669584, whose
  ``test:integration:deny`` found advisory ignores past their review-by date
  (lines 1, 53, 151, 155, 296, 423, 499, 683, 708 and 978-1050);
- ``unmatched-pytest``: job 155511337851 of run 50403277214, whose
  ``test:unit:tasks`` failed a test (lines 1, 53, 182, 186, 364, 523, 791,
  2370 and 9689-9796).

The saved copy ``copies/experiment-failed-repetition`` is run 52134378830,
an experiment repetition whose job 161208653022 failed in
``test:integration:design-automation``. It keeps only that job, and its log
only the lines outside lane output and those of the failing lane and
``test:integration:release-guard``, beside every task's start, finish and
failure lines.
"""

import hashlib
import traceback

import pytest

from tasks.shared.build_measurement.timeline import StampedLine, TaskOutcome
from tasks.shared.ci_timing.failures import (
    SIGNATURES_FILE,
    attribute_failure,
    load_signatures,
)
from tasks.shared.ci_timing.job_log import LoggedStep, StepLines, lines_by_step
from tasks.shared.ci_timing.reading import read_run
from tasks.shared.ci_timing.record import (
    FailingTask,
    FailureAttribution,
    MatchedSignature,
    NotReported,
    NotReportedReason,
    Reported,
    Unmatched,
)
from tasks.shared.ci_timing.task_records import task_records
from tasks.shared.main_publication import (
    BuiltCommit,
    BuiltCommitConflictsWithMainError,
    FrozenFiles,
    GitFailedAfterARejectionError,
    LocalCheckoutNotAdvancedError,
    MainAlreadyHoldsTheBuiltCommitError,
    MainChangedAFrozenFileError,
    MainCouldNotBeFetchedError,
    MainHistoryRewrittenError,
    MainKeptMovingError,
    MainPublicationError,
    MainUpdate,
    PushOutcomeUnknownError,
    PushRefusedError,
    ReleaseNotPublishedError,
)
from tasks.shared.paths import REPO_ROOT
from tasks.shared.push_report import PushReport
from tests.unit.tasks.shared.ci_timing.doubles import (
    PRERELEASE_OPENINGS,
    RELEASE_GUARD,
    STEP_ATTRIBUTION,
    lines_run_past_a_failure,
    logged_steps,
    saved_fixture_copy,
    step_attribution_job,
    step_attribution_log,
)

CLI = "\x1b[38;5;12m[test:unit:cli]\x1b[0m"
UNIT = "\x1b[38;5;13m[test:unit]\x1b[0m"
LINT = "\x1b[38;5;14m[lint:cli:check]\x1b[0m"
COMMITTED = load_signatures(SIGNATURES_FILE)
FAILURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/failures"
CHECK_OPENINGS = {
    **PRERELEASE_OPENINGS,
    "Route the rust toolchain into the cached mise data dir": (
        'echo "RUSTUP_HOME=$HOME/.local/share/mise/rustup" >> "$GITHUB_ENV"'
    ),
    "Run supply-chain checks": "mise run deny:check",
    "Run documentation site checks": "mise run docs:check",
    "Run unit tests": "mise run test:unit",
    "Run integration tests": "mise run test:integration",
}


def _step(name: str, *texts: str, failed: bool = False) -> StepLines:
    return StepLines(
        LoggedStep(
            name=name,
            ran=True,
            started_at=0,
            completed_at=100,
            opened_by=f"##[group]Run {name}",
            failed=failed,
        ),
        tuple(StampedLine(at=1.0, text=text) for text in texts),
    )


def _attributed(
    fixture: str, directory=FAILURES, openings=CHECK_OPENINGS
) -> tuple[StepLines, ...]:
    job = step_attribution_job(fixture, directory)
    return lines_by_step(
        step_attribution_log(fixture, job, directory),
        logged_steps(job, openings),
    )


def _rejected_push() -> tuple[StepLines, ...]:
    return _attributed("rejected-push", STEP_ATTRIBUTION, PRERELEASE_OPENINGS)


def _signatures(tmp_path, text: str):
    path = tmp_path / "signatures.toml"
    path.write_text(text)
    return load_signatures(path)


class TestTheFailingStep:
    def test_is_the_first_step_whose_conclusion_is_failure(self):
        failure = attribute_failure(
            [
                _step("Install", "installed"),
                _step("Build", "##[error]boom", failed=True),
                _step("Upload", "##[error]no artefact", failed=True),
            ],
            COMMITTED,
        )

        assert failure.step == Reported(value="Build")

    def test_is_not_reported_when_no_step_failed(self):
        failure = attribute_failure(
            [_step("Build", "built"), _step("Complete job", "##[error]lost")],
            COMMITTED,
        )

        assert failure.step == NotReported(
            reason=NotReportedReason.NO_FAILING_STEP
        )
        assert failure.cause == Unmatched(
            error_lines=("##[error]lost",), lines_before=("built",)
        )


class TestTheFailingTask:
    def test_is_the_first_task_mise_reported_failing(self):
        failure = attribute_failure(
            [
                _step(
                    "Run unit tests",
                    f"{LINT} $ invoke lint.cli.check",
                    f"{CLI} $ invoke test.cli.run",
                    f"{CLI} exited with status 101",
                    f"{LINT} \x1b[31mERROR\x1b[0m task failed",
                    f"{UNIT} \x1b[31mERROR\x1b[0m task failed",
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert failure.task == "test:unit:cli"

    def test_a_step_that_ran_no_task_names_none(self):
        failure = attribute_failure(
            [_step("Build", "##[error]boom", failed=True)], COMMITTED
        )

        assert (failure.task, failure.test) == (None, None)

    def test_a_task_that_is_not_a_lane_names_no_test(self):
        failure = attribute_failure(
            [
                _step(
                    "Lint",
                    f"{LINT} $ invoke lint.cli.check",
                    f"{LINT} \x1b[31mERROR\x1b[0m task failed",
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert (failure.task, failure.test) == ("lint:cli:check", None)

    def test_a_lane_whose_runner_named_no_failing_test_says_so(self):
        failure = attribute_failure(
            [
                _step(
                    "Run unit tests",
                    f"{CLI} $ invoke test.cli.run",
                    f"{CLI} error: could not compile `accelerator-work`",
                    f"{CLI} exited with status 101",
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert failure.test == NotReported(
            reason=NotReportedReason.NO_FAILING_TEST_NAMED
        )


ENTRYPOINT = "test:integration:entrypoint"
DESIGN_AUTOMATION = "test:integration:design-automation"
ENTRYPOINT_TEST = (
    "tests/integration/entrypoint/test_accelerator_entrypoint.py"
    "::test_concurrent_cold_cache_slow_downloader_all_succeed"
)
REFUSED_CLICK = "a click that navigates to an internal host is refused"


def _failing(task: str, *lines: str) -> tuple[str, ...]:
    prefix = _task_prefix(task)
    return (
        *(f"{prefix} {line}" for line in lines),
        f"{prefix} \x1b[31mERROR\x1b[0m task failed",
    )


def _two_lanes_failing() -> FailureAttribution:
    return attribute_failure(
        [
            _step(
                "Run integration tests",
                *_failing(
                    ENTRYPOINT,
                    f"{ENTRYPOINT_TEST} FAILED [100%]",
                    f"FAILED {ENTRYPOINT_TEST} - timed out",
                ),
                *_failing(DESIGN_AUTOMATION, f"not ok 1 - {REFUSED_CLICK}"),
                failed=True,
            )
        ],
        COMMITTED,
    )


class TestEveryFailingTask:
    def test_every_failing_task_is_named_with_its_failing_test(self):
        assert _two_lanes_failing().failing_tasks == (
            FailingTask(task=ENTRYPOINT, test=Reported(value=ENTRYPOINT_TEST)),
            FailingTask(
                task=DESIGN_AUTOMATION, test=Reported(value=REFUSED_CLICK)
            ),
        )

    def test_a_failing_task_that_is_not_a_lane_has_no_failing_test(self):
        failure = attribute_failure(
            [_step("Lint", *_failing("lint:cli:check"), failed=True)],
            COMMITTED,
        )

        assert failure.failing_tasks == (
            FailingTask(task="lint:cli:check", test=None),
        )

    def test_a_failing_lane_that_names_no_test_is_marked_not_reported(self):
        failure = attribute_failure(
            [
                _step(
                    "Run integration tests",
                    *_failing(ENTRYPOINT, "collected 0 items"),
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert failure.failing_tasks == (
            FailingTask(
                task=ENTRYPOINT,
                test=NotReported(
                    reason=NotReportedReason.NO_FAILING_TEST_NAMED
                ),
            ),
        )

    def test_the_first_failing_task_agrees_with_the_attributed_task(self):
        failure = _two_lanes_failing()

        assert (failure.task, failure.test) == (
            failure.failing_tasks[0].task,
            failure.failing_tasks[0].test,
        )

    def test_the_failing_tasks_of_every_failing_step_are_named(self):
        failure = attribute_failure(
            [
                _step(
                    "Run the integration tests without a browser",
                    *_failing(ENTRYPOINT, f"FAILED {ENTRYPOINT_TEST} - slow"),
                    failed=True,
                ),
                _step("Report", *_failing("host:cpu-counts")),
                _step(
                    "Run the browser integration tests",
                    *_failing(DESIGN_AUTOMATION, f"not ok 1 - {REFUSED_CLICK}"),
                    failed=True,
                ),
            ],
            COMMITTED,
        )

        assert failure.step == Reported(
            value="Run the integration tests without a browser"
        )
        assert failure.task == ENTRYPOINT
        assert [failing.task for failing in failure.failing_tasks] == [
            ENTRYPOINT,
            DESIGN_AUTOMATION,
        ]

    def test_a_step_that_ran_no_task_names_no_failing_task(self):
        failure = attribute_failure(
            [_step("Build", "##[error]boom", failed=True)], COMMITTED
        )

        assert failure.failing_tasks == ()


SPACED_HYPHEN_TEST = (
    "tests/unit/tasks/test_vendor_pin_guard_npm_ranges.py"
    "::test_syntax_beyond_the_feeds_subset_is_refused[1.2.3 - 1.4.0]"
)


class TestAFailingTestWhoseNodeIdHoldsASpacedHyphen:
    def test_is_attributed_by_its_whole_node_id(self):
        failure = attribute_failure(
            [
                _step(
                    "Run unit tests",
                    *_failing(
                        "test:unit:tasks",
                        f"{SPACED_HYPHEN_TEST} FAILED [100%]",
                        f"FAILED {SPACED_HYPHEN_TEST} - assert False",
                    ),
                    failed=True,
                )
            ],
            COMMITTED,
        )

        assert failure.test == Reported(value=SPACED_HYPHEN_TEST)
        assert failure.failing_tasks == (
            FailingTask(
                task="test:unit:tasks",
                test=Reported(value=SPACED_HYPHEN_TEST),
            ),
        )


class TestALogOfTasksRunPastAFailure:
    def test_names_the_failing_task_once(self):
        failure = attribute_failure(lines_run_past_a_failure(), COMMITTED)

        assert failure.failing_tasks == (
            FailingTask(task=ENTRYPOINT, test=Reported(value=ENTRYPOINT_TEST)),
        )

    def test_shows_a_lane_run_past_another_lanes_failure_finishing(self):
        records = {
            record.name: record
            for record in task_records(lines_run_past_a_failure())
        }

        assert records[RELEASE_GUARD].outcome is TaskOutcome.SUCCEEDED
        assert records[RELEASE_GUARD].finished_in_seconds == Reported(
            value=733.02
        )
        assert records[ENTRYPOINT].outcome is TaskOutcome.FAILED


def test_a_saved_real_failure_names_its_failing_tasks(tmp_path):
    record = read_run(
        saved_fixture_copy("experiment-failed-repetition", tmp_path),
        COMMITTED,
    )

    [job] = record.jobs
    assert isinstance(job.failure, Reported)
    assert job.failure.value.failing_tasks == (
        FailingTask(task=DESIGN_AUTOMATION, test=Reported(value=REFUSED_CLICK)),
    )


class TestARejectedPush:
    def test_is_attributed_to_finalise_prerelease_as_rejected_push(self):
        assert attribute_failure(_rejected_push(), COMMITTED) == (
            FailureAttribution(
                step=Reported(value="Finalise prerelease"),
                task="prerelease:finalise",
                test=None,
                failing_tasks=(
                    FailingTask(task="prerelease:finalise", test=None),
                ),
                cause=MatchedSignature(signature="rejected-push"),
            )
        )


BUILT = BuiltCommit(sha="b" * 40, parent="a" * 40, tag="v1.2.3-pre.4")
MOVED_TIP = "c" * 40
TAG_REF = "refs/tags/v1.2.3-pre.4"
MAIN_FETCH_FIRST = "!\tHEAD:refs/heads/main\t[rejected] (fetch first)"
TAG_HELD_BACK = f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (atomic push failed)"
TAG_ALREADY_EXISTS = f"!\t{TAG_REF}:{TAG_REF}\t[rejected] (already exists)"
TAG_UNREPORTED = (
    f"!\t{TAG_REF}:{TAG_REF}\t[remote failure] (remote failed to report status)"
)


def _pushed(*lines: str) -> PushReport:
    return PushReport.of("\n".join(lines), 1, TAG_REF)


FAILURES_FINALISE_CAN_END_WITH = {
    "push-refused": PushRefusedError(
        _pushed(MAIN_FETCH_FIRST, TAG_ALREADY_EXISTS)
    ),
    "push-outcome-unknown": PushOutcomeUnknownError(
        _pushed(MAIN_FETCH_FIRST, TAG_UNREPORTED),
        BUILT,
        MainUpdate.fast_forward_to(BUILT),
    ),
    "main-kept-moving": MainKeptMovingError(BUILT, pushes=4),
    "main-changed-a-frozen-file": MainChangedAFrozenFileError(
        BUILT, MOVED_TIP, ("CHANGELOG.md",), FrozenFiles(("CHANGELOG.md",), "")
    ),
    "main-history-rewritten": MainHistoryRewrittenError(
        BUILT, BUILT.parent, MOVED_TIP
    ),
    "main-already-holds-the-built-commit": (
        MainAlreadyHoldsTheBuiltCommitError(BUILT, MOVED_TIP)
    ),
    "main-could-not-be-fetched": MainCouldNotBeFetchedError(BUILT),
    "built-commit-conflicts-with-main": BuiltCommitConflictsWithMainError(
        BUILT, MOVED_TIP, ("plugin.json",)
    ),
    "git-failed-after-a-rejection": GitFailedAfterARejectionError(
        BUILT, MOVED_TIP
    ),
    "local-checkout-not-advanced": LocalCheckoutNotAdvancedError(MOVED_TIP),
    "release-not-published": ReleaseNotPublishedError(MOVED_TIP, BUILT.tag),
}
FINALISE_STEPS = {
    "Finalise prerelease": "prerelease:finalise",
    "Finalise stable release": "release:finalise",
    "Finalise post-stable prerelease": "prerelease:finalise",
}


def _task_prefix(task: str) -> str:
    return f"\x1b[38;5;13m[{task}]\x1b[0m"


def _finalise_failing(step: str, *lines: str) -> list[StepLines]:
    prefix = _task_prefix(FINALISE_STEPS[step])
    return [
        _step("Prepare prerelease", "prepared"),
        _step(
            step,
            *(f"{prefix} {line}" for line in lines),
            f"{prefix} \x1b[31mERROR\x1b[0m task failed",
            failed=True,
        ),
    ]


def _cause(step: str, *lines: str) -> MatchedSignature | Unmatched:
    return attribute_failure(_finalise_failing(step, *lines), COMMITTED).cause


def _uncaught(failure: Exception) -> list[str]:
    printed = "".join(traceback.format_exception_only(failure))
    return printed.splitlines()


def _subclasses(cls: type) -> set[type]:
    direct = set(cls.__subclasses__())
    return direct.union(*(_subclasses(each) for each in direct))


class TestAFinaliseThatCouldNotPublishOntoMain:
    @pytest.mark.parametrize("step", FINALISE_STEPS)
    @pytest.mark.parametrize(
        ("signature", "failure"),
        FAILURES_FINALISE_CAN_END_WITH.items(),
        ids=FAILURES_FINALISE_CAN_END_WITH,
    )
    def test_is_named_by_the_failure_it_raised(self, step, signature, failure):
        assert _cause(
            step, MAIN_FETCH_FIRST, TAG_HELD_BACK, *_uncaught(failure)
        ) == MatchedSignature(signature=signature)

    def test_every_failure_publishing_onto_main_has_a_name(self):
        named = {type(each) for each in FAILURES_FINALISE_CAN_END_WITH.values()}

        assert (
            _subclasses(MainPublicationError)
            | {LocalCheckoutNotAdvancedError, ReleaseNotPublishedError}
            <= named
        )

    def test_a_merge_that_failed_later_in_the_upload_is_not_a_rejected_push(
        self,
    ):
        cause = _cause(
            "Finalise prerelease",
            MAIN_FETCH_FIRST,
            TAG_HELD_BACK,
            f"main moved; merging into {MOVED_TIP}",
            f" \t{'d' * 40}:refs/heads/main\t{'c' * 7}..{'d' * 7}",
            f"*\t{TAG_REF}:{TAG_REF}\t[new tag]",
            "RuntimeError: uploading accelerator-darwin-arm64 failed",
        )

        assert cause != MatchedSignature(signature="rejected-push")


@pytest.mark.parametrize(
    ("fixture", "step", "task", "test"),
    [
        ("deny-check", "Run supply-chain checks", "deny:check", None),
        (
            "test-integration-deny",
            "Run integration tests",
            "test:integration:deny",
            Reported(
                value="tests/integration/deny/test_advisory_ignores.py"
                "::test_no_ignore_entry_is_past_its_review_by_date"
            ),
        ),
        (
            "docs-audit-check",
            "Run documentation site checks",
            "docs:audit:check",
            None,
        ),
    ],
)
def test_a_time_driven_policy_check_is_matched_naming_its_task(
    fixture, step, task, test
):
    assert attribute_failure(_attributed(fixture), COMMITTED) == (
        FailureAttribution(
            step=Reported(value=step),
            task=task,
            test=test,
            failing_tasks=(FailingTask(task=task, test=test),),
            cause=MatchedSignature(signature="time-driven-policy-check"),
        )
    )


class TestAnUnmatchedFailure:
    def test_a_failing_pytest_lane_names_its_test_and_its_last_lines(self):
        failure = attribute_failure(_attributed("unmatched-pytest"), COMMITTED)

        assert (failure.step, failure.task, failure.test) == (
            Reported(value="Run unit tests"),
            "test:unit:tasks",
            Reported(
                value="tests/unit/tasks/shared/shared_fixtures/test_runs.py"
                "::TestSweepingAbandonedRuns"
                "::test_keeps_a_run_whose_process_is_alive"
            ),
        )
        assert failure.cause == Unmatched(
            error_lines=("##[error]Process completed with exit code 1.",),
            lines_before=(
                '[test:unit:cli]     self.write_proc_stdin("\\x03")',
                "[test:unit:cli]     ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^",
                '[test:unit:cli]   File "/Users/runner/work/accelerator/'
                "accelerator/.venv/lib/python3.14/site-packages/invoke/"
                'runners.py", line 1035, in write_proc_stdin',
                "[test:unit:cli]     "
                "self._write_proc_stdin(data.encode(self.encoding))",
                "[test:unit:cli]     "
                "~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^",
                '[test:unit:cli]   File "/Users/runner/work/accelerator/'
                "accelerator/.venv/lib/python3.14/site-packages/invoke/"
                'runners.py", line 1309, in _write_proc_stdin',
                "[test:unit:cli]     fd = self.process.stdin.fileno()",
                "[test:unit:cli] ValueError: I/O operation on closed file",
                "Finished in 541.68s",
                "[test:unit:tasks] ERROR task failed",
            ),
        )

    def test_keeps_its_error_lines_and_the_ten_lines_before_the_first(self):
        output = [f"line {n}" for n in range(1, 13)]
        failure = attribute_failure(
            [
                _step("Install", "installed"),
                _step(
                    "Build",
                    *output,
                    "\x1b[31m##[error]boom\x1b[0m",
                    "cleaning up",
                    "##[error]Process completed with exit code 1.",
                    failed=True,
                ),
            ],
            COMMITTED,
        )

        assert failure.cause == Unmatched(
            error_lines=(
                "##[error]boom",
                "##[error]Process completed with exit code 1.",
            ),
            lines_before=tuple(output[2:]),
        )

    def test_without_an_error_line_keeps_the_steps_last_ten_lines(self):
        output = [f"line {n}" for n in range(1, 13)]
        failure = attribute_failure(
            [_step("Build", *output, failed=True)], COMMITTED
        )

        assert failure.cause == Unmatched(
            error_lines=(), lines_before=tuple(output[2:])
        )


class TestSignaturesPassedToTheReader:
    def test_a_signature_only_in_the_passed_file_matches(self, tmp_path):
        signatures = _signatures(
            tmp_path,
            "[[signature]]\n"
            'name = "atomic-push"\n'
            "pattern = 'atomic push failed for ref refs/heads/main'\n",
        )

        assert attribute_failure(
            _rejected_push(), signatures
        ).cause == MatchedSignature(signature="atomic-push")

    @pytest.mark.parametrize(
        ("first", "second"),
        [("by-step", "by-task"), ("by-task", "by-step")],
    )
    def test_the_first_matching_signature_in_the_file_wins(
        self, tmp_path, first, second
    ):
        declared = {
            "by-step": 'step = "Finalise prerelease"',
            "by-task": 'task = ["prerelease:finalise"]',
        }
        signatures = _signatures(
            tmp_path,
            f'[[signature]]\nname = "{first}"\n{declared[first]}\n'
            f'[[signature]]\nname = "{second}"\n{declared[second]}\n',
        )

        assert attribute_failure(
            _rejected_push(), signatures
        ).cause == MatchedSignature(signature=first)

    @pytest.mark.parametrize(
        ("declared", "matches"),
        [
            ('step = "Finalise prerelease"\npattern = "rejected"', True),
            ('step = "Prepare prerelease"\npattern = "rejected"', False),
            ('step = "Finalise prerelease"\npattern = "accepted"', False),
            ('task = ["deny:check", "prerelease:finalise"]', True),
            ('task = ["deny:check"]\npattern = "rejected"', False),
            (
                'step = "Finalise prerelease"\n'
                'task = ["prerelease:finalise"]\n'
                'pattern = "rejected"',
                True,
            ),
        ],
    )
    def test_a_signature_matches_only_when_every_field_it_declares_holds(
        self, tmp_path, declared, matches
    ):
        signatures = _signatures(
            tmp_path, f'[[signature]]\nname = "declared"\n{declared}\n'
        )

        cause = attribute_failure(_rejected_push(), signatures).cause

        assert isinstance(cause, MatchedSignature) is matches

    def test_the_signatures_are_named_by_file_and_sha256(self, tmp_path):
        text = '[[signature]]\nname = "any"\nstep = "Build"\n'
        signatures = _signatures(tmp_path, text)

        assert signatures.source.sha256 == (
            hashlib.sha256(text.encode()).hexdigest()
        )
        assert signatures.source.path.endswith("signatures.toml")
