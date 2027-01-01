"""The tests each runner names, and the count its own summary reports as run.

Each fixture under ``runner-reports/`` is one lane's output with its stamps,
mise prefix and colour removed:

- ``pytest-verbose.txt`` and ``pytest-verbose-xdist.txt``: ``uv run
  --frozen pytest test_lane.py -v`` (and ``-n 2``) over a passing, a
  parametrised, a skipped and a failing test.
- ``pytest-verbose-spaced-hyphen.txt`` and
  ``pytest-verbose-xdist-spaced-hyphen.txt``: the same over a passing test and
  a failing test whose node ID and message each hold a spaced hyphen, with
  ``CI=true``, which keeps pytest from trimming the summary line's message to
  the terminal's width.
- ``pytest-verbose-class-and-spaced-ids.txt`` and
  ``pytest-verbose-xdist-class-and-spaced-ids.txt``: ``uv run --frozen pytest
  test_ids.py -v`` (and ``-n 2``) over a passing test in a class, a failing
  one in it whose parametrised ID holds a space, and a passing plain test.
- ``nextest.txt``: ``cargo nextest run --retries 2 --status-level all
  --final-status-level all --no-fail-fast`` over a passing, an ignored, a
  failing and a flaky test, with the pinned ``cargo-nextest`` 0.9.138.
- ``libtest.txt``: ``cargo test --lib 2>&1`` over the same crate.
- ``libtest-binaries-out-of-order.txt``: ``test:integration:visualiser`` in
  run 49881498629's ``Run integration tests (macos-latest)`` job, from its
  first ``Running`` line to the ``tests/api_types.rs`` block, without the
  compile lines.
- ``tap-describe.txt``: ``node --test --test-reporter=tap`` over a file using
  ``describe``, with a skipped and a failing test.
- ``playwright-list.txt``: ``playwright test --reporter=list`` with
  ``retries: 1`` over a passing, a skipped, a failing and a flaky test, with
  the frontend's Playwright 1.59.1.
- ``vitest-verbose.txt``: ``vitest run --reporter=verbose`` over a passing, a
  skipped and a failing test, with the frontend's Vitest 5.1.0.
- ``vitest-multi-line-title.txt``: ``test:unit:frontend`` in run
  50676436259's ``Run unit tests (ubuntu-latest)`` job, a test whose title
  holds a template literal's line breaks and the test after it.
- ``playwright-dot.txt`` and ``vitest-default.txt``: ``test:e2e:visualiser``
  and ``test:unit:frontend`` in run 49881498629, before the lanes named each
  test.
- ``nextest-flaky-then-failing.txt``: ``test:unit:cli`` in run 49722960117's
  ``Run unit tests (macos-latest)`` job (job 153170869766), from a flaky
  test's first failed try to nextest's closing error lines.
"""

import pytest

from tasks.shared.ci_timing.runner_reports import (
    RunnerFormat,
    RunnerReport,
    first_failing_test,
    libtest_blocks,
    runner_report,
)
from tests.unit.tasks.shared.ci_timing.doubles import runner_output

GLYPH_SPLIT_AFTER_TWO_BYTES = "\N{REPLACEMENT CHARACTER}" * 2
GLYPH_SPLIT_AFTER_ONE_BYTE = "\N{REPLACEMENT CHARACTER}" * 3
SPLIT_GLYPHS = pytest.mark.parametrize(
    "split_glyph",
    [GLYPH_SPLIT_AFTER_TWO_BYTES, GLYPH_SPLIT_AFTER_ONE_BYTE],
    ids=["after-two-bytes", "after-one-byte"],
)


def _titled(*parts: str) -> str:
    return " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} ".join(parts)


def _report(runner: RunnerFormat, fixture: str) -> RunnerReport:
    return runner_report(runner, runner_output(fixture))


class TestPytestVerbose:
    def test_each_passing_and_failing_test_is_named_by_its_node_id(self):
        report = _report(RunnerFormat.PYTEST_VERBOSE, "pytest-verbose.txt")

        assert report.tests == (
            "test_lane.py::test_a_passing_test[1]",
            "test_lane.py::test_a_passing_test[2]",
            "test_lane.py::test_a_failing_test",
        )

    def test_the_summary_counts_passed_and_failed_tests_as_run(self):
        report = _report(RunnerFormat.PYTEST_VERBOSE, "pytest-verbose.txt")

        assert report.runner_reported_run == 3

    def test_an_xdist_run_names_its_tests_after_the_worker(self):
        report = _report(
            RunnerFormat.PYTEST_VERBOSE, "pytest-verbose-xdist.txt"
        )

        assert sorted(report.tests) == [
            "test_lane.py::test_a_failing_test",
            "test_lane.py::test_a_passing_test[1]",
            "test_lane.py::test_a_passing_test[2]",
        ]
        assert report.runner_reported_run == 3

    @pytest.mark.parametrize(
        "fixture",
        [
            "pytest-verbose-class-and-spaced-ids.txt",
            "pytest-verbose-xdist-class-and-spaced-ids.txt",
        ],
    )
    def test_class_based_and_spaced_ids_are_named_whole(self, fixture):
        report = _report(RunnerFormat.PYTEST_VERBOSE, fixture)

        assert sorted(report.tests) == [
            "test_ids.py::TestGroup::test_fails[a b]",
            "test_ids.py::TestGroup::test_passes",
            "test_ids.py::test_plain",
        ]
        assert report.runner_reported_run == 3

    def test_the_summary_of_a_run_of_thousands_gives_its_count(self):
        report = runner_report(
            RunnerFormat.PYTEST_VERBOSE,
            [
                "tests/unit/tasks/test_version.py::TestWrite::test_idempotent "
                "PASSED      [ 98%]",
                "================= 6448 passed, 3 skipped in 206.60s "
                "(0:03:26) ==================",
            ],
        )

        assert report.tests == (
            "tests/unit/tasks/test_version.py::TestWrite::test_idempotent",
        )
        assert report.runner_reported_run == 6448

    def test_a_summary_with_a_failure_counts_it_as_run(self):
        report = runner_report(
            RunnerFormat.PYTEST_VERBOSE,
            ["==== 1 failed, 6447 passed, 3 skipped in 206.60s ===="],
        )

        assert report.runner_reported_run == 6448

    def test_a_test_printing_past_capture_is_named_by_its_own_line(self):
        report = runner_report(
            RunnerFormat.PYTEST_VERBOSE,
            [
                "tests/integration/skill-invocation/"
                "test_skill_invocation_conformance.py::TestCorpusIntegrity::"
                "test_the_corpus_size_is_reported ",
                "corpus: 246 commands, 152 distinct, 55 SKILL.md files",
                "PASSED [  3%]",
            ],
        )

        assert report.tests == (
            "tests/integration/skill-invocation/"
            "test_skill_invocation_conformance.py::TestCorpusIntegrity::"
            "test_the_corpus_size_is_reported",
        )

    def test_a_passing_line_names_a_passing_test(self):
        assert _report(
            RunnerFormat.PYTEST_VERBOSE, "pytest-verbose.txt"
        ).names_passing_tests


class TestNextest:
    def test_each_test_that_ran_is_named_once_by_binary_and_test(self):
        report = _report(RunnerFormat.NEXTEST, "nextest.txt")

        assert report.tests == (
            "lanes tests::a_failing_test",
            "lanes tests::a_passing_test",
            "lanes tests::a_flaky_test",
        )

    def test_the_summary_gives_the_tests_run(self):
        assert (
            _report(RunnerFormat.NEXTEST, "nextest.txt").runner_reported_run
            == 3
        )

    def test_a_ci_pass_line_and_summary_are_read(self):
        report = runner_report(
            RunnerFormat.NEXTEST,
            [
                "        PASS [   0.012s] (   1/8847) accelerator "
                "config_command::core::context::tests::"
                "a_whitespace_only_body_trims_to_empty",
                "         LEAK [   0.100s] (   2/8847) accelerator "
                "kernel::tests::a_leaky_test",
                "     Summary [  87.256s] 8847 tests run: 8847 passed, "
                "2 skipped",
            ],
        )

        assert report.tests == (
            "accelerator config_command::core::context::tests::"
            "a_whitespace_only_body_trims_to_empty",
            "accelerator kernel::tests::a_leaky_test",
        )
        assert report.runner_reported_run == 8847


class TestLibtest:
    def test_each_test_that_ran_is_named_by_its_source_and_path(self):
        report = _report(RunnerFormat.LIBTEST, "libtest.txt")

        assert report.tests == (
            "src/lib.rs tests::a_passing_test",
            "src/lib.rs tests::a_failing_test",
            "src/lib.rs tests::a_flaky_test",
        )

    def test_the_result_lines_give_the_tests_run(self):
        assert (
            _report(RunnerFormat.LIBTEST, "libtest.txt").runner_reported_run
            == 3
        )

    def test_the_result_lines_of_every_binary_sum(self):
        report = runner_report(
            RunnerFormat.LIBTEST,
            [
                "     Running tests/a.rs (cli/target/debug/deps/a-1)",
                "running 1 test",
                "test one ... ok",
                "test result: ok. 1 passed; 0 failed; 0 ignored; "
                "0 measured; 0 filtered out; finished in 0.01s",
                "     Running tests/b.rs (cli/target/debug/deps/b-2)",
                "running 2 tests",
                "test two ... ok",
                "test three ... FAILED",
                "test result: FAILED. 1 passed; 1 failed; 0 ignored; "
                "0 measured; 0 filtered out; finished in 0.01s",
            ],
        )

        assert report.tests == (
            "tests/a.rs one",
            "tests/b.rs two",
            "tests/b.rs three",
        )
        assert report.runner_reported_run == 3

    def test_each_block_takes_the_binary_of_its_own_running_line(self):
        report = _report(
            RunnerFormat.LIBTEST, "libtest-binaries-out-of-order.txt"
        )

        assert (
            "tests/api_types.rs "
            "types_returns_every_doc_type_with_virtual_flag_on_templates"
        ) in report.tests
        assert (
            "tests/api_templates.rs "
            "template_detail_for_unknown_name_returns_404"
        ) in report.tests
        assert not any(
            test.startswith("tests/api_work_item_pattern.rs ")
            for test in report.tests
        )
        assert len(report.tests) == report.runner_reported_run

    def test_a_running_line_after_its_first_test_line_still_names_it(self):
        report = runner_report(
            RunnerFormat.LIBTEST,
            [
                "running 1 test",
                "test one ... ok",
                "     Running tests/a.rs (cli/target/debug/deps/a-1)",
                "test result: ok. 1 passed; 0 failed; 0 ignored; "
                "0 measured; 0 filtered out; finished in 0.01s",
            ],
        )

        assert report.tests == ("tests/a.rs one",)

    def test_each_block_records_the_pass_marked_before_it(self):
        blocks = libtest_blocks(runner_output("visualiser-passes-marked.txt"))

        assert [block.marked_pass for block in blocks] == [
            "dev-frontend",
            "embed-dist",
        ]
        assert [block.runner_reported_run for block in blocks] == [371, 368]


class TestTap:
    def test_tests_are_named_under_their_suites_and_suites_are_not_tests(
        self,
    ):
        report = _report(RunnerFormat.TAP, "tap-describe.txt")

        assert report.tests == (
            "a daemon > answers a ping",
            "a daemon > when stopped > refuses a command",
            "a daemon > fails loudly",
            "a top-level test",
        )

    def test_the_tests_named_are_the_passes_and_failures_counted(self):
        report = _report(RunnerFormat.TAP, "tap-describe.txt")

        assert report.runner_reported_run == 4 == len(report.tests)

    def test_a_diagnostic_block_holding_a_test_point_is_not_read_as_one(self):
        report = runner_report(
            RunnerFormat.TAP,
            [
                "# Subtest: quotes its input",
                "not ok 1 - quotes its input",
                "  ---",
                "  type: 'test'",
                "  error: |-",
                "    ok 2 - not a test",
                "  ...",
                "1..1",
                "# pass 0",
                "# fail 1",
            ],
        )

        assert report.tests == ("quotes its input",)
        assert report.runner_reported_run == 1


class TestPlaywrightList:
    def test_a_test_is_named_by_project_file_and_title_path_once(self):
        report = _report(RunnerFormat.PLAYWRIGHT_LIST, "playwright-list.txt")

        assert report.tests == (
            _titled(
                "[chromium]", "e2e/lane.spec.js", "a lane", "a passing test"
            ),
            _titled(
                "[chromium]", "e2e/lane.spec.js", "a lane", "a failing test"
            ),
            _titled("[chromium]", "e2e/lane.spec.js", "a lane", "a flaky test"),
        )

    def test_passed_failed_and_flaky_tests_are_counted_as_run(self):
        report = _report(RunnerFormat.PLAYWRIGHT_LIST, "playwright-list.txt")

        assert report.runner_reported_run == 3

    @SPLIT_GLYPHS
    def test_a_line_whose_status_glyph_was_split_still_names_its_test(
        self, split_glyph: str
    ):
        spec = (
            "tests/resolved-styles/"
            "dev-design-system-glyph-resolved-fill.spec.ts"
        )
        report = runner_report(
            RunnerFormat.PLAYWRIGHT_LIST,
            [
                f"  {split_glyph}   7 "
                + _titled(
                    "[resolved-styles]",
                    f"{spec}:16:7",
                    "glyph resolved fill \N{EM DASH} light",
                    "decisions (1.2s)",
                ),
                "  1 passed (2.1s)",
            ],
        )

        assert report.tests == (
            _titled(
                "[resolved-styles]",
                spec,
                "glyph resolved fill \N{EM DASH} light",
                "decisions",
            ),
        )
        assert report.runner_reported_run == 1


class TestVitestVerbose:
    def test_a_test_is_named_by_file_and_title_path(self):
        report = _report(RunnerFormat.VITEST_VERBOSE, "vitest-verbose.txt")

        assert report.tests == (
            "src/lane.test.ts > a lane > passes",
            "src/lane.test.ts > a lane > fails",
        )

    def test_the_summary_counts_passed_and_failed_tests_as_run(self):
        report = _report(RunnerFormat.VITEST_VERBOSE, "vitest-verbose.txt")

        assert report.runner_reported_run == 2

    @SPLIT_GLYPHS
    def test_a_line_whose_status_glyph_was_split_still_names_its_test(
        self, split_glyph: str
    ):
        saved_with_a_split_glyph = (
            f" {split_glyph} src/styles/migration.test.ts > AC4: no px/rem/em "
            "literals outside EXCEPTIONS (0-resets auto-excluded) > "
            "../components/Toaster/Toaster.module.css px/rem/em literals all "
            "accounted for 0ms"
        )

        report = runner_report(
            RunnerFormat.VITEST_VERBOSE,
            [saved_with_a_split_glyph, "      Tests  1 passed (1)"],
        )

        assert report.tests == (
            "src/styles/migration.test.ts > AC4: no px/rem/em literals "
            "outside EXCEPTIONS (0-resets auto-excluded) > "
            "../components/Toaster/Toaster.module.css px/rem/em literals all "
            "accounted for",
        )
        assert report.names_passing_tests

    def test_a_title_spanning_several_lines_names_its_test(self):
        report = _report(
            RunnerFormat.VITEST_VERBOSE, "vitest-multi-line-title.txt"
        )

        assert report.tests == (
            "scripts/parametrised-titles.test.ts > a parametrised title that "
            'names no case > is found in it.each`\n  n\n  ${1}\n`("adds", '
            "({ n }) => {});",
            "scripts/parametrised-titles.test.ts > a parametrised title that "
            "names no case > is found when the title is not written out",
        )

    def test_a_skipped_test_does_not_take_the_lines_after_it(self):
        report = runner_report(
            RunnerFormat.VITEST_VERBOSE,
            [
                " ↓ src/a.test.ts > a > is skipped",
                " ✓ src/a.test.ts > a > passes 3ms",
            ],
        )

        assert report.tests == ("src/a.test.ts > a > passes",)

    def test_a_test_printing_to_stderr_is_not_named_twice(self):
        report = runner_report(
            RunnerFormat.VITEST_VERBOSE,
            [
                "stderr | src/a.test.tsx > a > renders",
                " ✓ src/a.test.tsx > a > renders 3ms",
            ],
        )

        assert report.tests == ("src/a.test.tsx > a > renders",)


@pytest.mark.parametrize(
    ("runner", "fixture", "run"),
    [
        (RunnerFormat.PLAYWRIGHT_LIST, "playwright-dot.txt", 355),
        (RunnerFormat.VITEST_VERBOSE, "vitest-default.txt", 2697),
    ],
)
def test_a_reporter_naming_no_passing_test_still_gives_the_count(
    runner, fixture, run
):
    report = _report(runner, fixture)

    assert report.tests == ()
    assert not report.names_passing_tests
    assert report.runner_reported_run == run


@pytest.mark.parametrize("runner", list(RunnerFormat))
def test_output_without_a_summary_reports_no_count(runner):
    assert runner_report(runner, ["$ invoke"]).runner_reported_run is None


IN = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
SPACED_HYPHEN_TEST = "test_lane.py::test_a_failing_test[1.2.3 - 1.4.0]"


class TestTheFirstFailingTest:
    @pytest.mark.parametrize(
        ("runner", "fixture", "test"),
        [
            (
                RunnerFormat.NEXTEST,
                "nextest.txt",
                "lanes tests::a_failing_test",
            ),
            (RunnerFormat.LIBTEST, "libtest.txt", "tests::a_failing_test"),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose.txt",
                "test_lane.py::test_a_failing_test",
            ),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-xdist.txt",
                "test_lane.py::test_a_failing_test",
            ),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-spaced-hyphen.txt",
                SPACED_HYPHEN_TEST,
            ),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-xdist-spaced-hyphen.txt",
                SPACED_HYPHEN_TEST,
            ),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-class-and-spaced-ids.txt",
                "test_ids.py::TestGroup::test_fails[a b]",
            ),
            (
                RunnerFormat.PYTEST_VERBOSE,
                "pytest-verbose-xdist-class-and-spaced-ids.txt",
                "test_ids.py::TestGroup::test_fails[a b]",
            ),
            (RunnerFormat.TAP, "tap-describe.txt", "a daemon > fails loudly"),
            (
                RunnerFormat.PLAYWRIGHT_LIST,
                "playwright-list.txt",
                f"[chromium]{IN}e2e/lane.spec.js{IN}a lane{IN}a failing test",
            ),
            (
                RunnerFormat.VITEST_VERBOSE,
                "vitest-verbose.txt",
                "src/lane.test.ts > a lane > fails",
            ),
        ],
    )
    def test_is_named_from_its_runners_failure_signal(
        self, runner, fixture, test
    ):
        assert first_failing_test(runner, runner_output(fixture)) == test

    def test_a_failure_without_a_message_is_named_by_its_whole_node_id(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [
                    f"{SPACED_HYPHEN_TEST} FAILED [100%]",
                    f"FAILED {SPACED_HYPHEN_TEST}",
                ],
            )
            == SPACED_HYPHEN_TEST
        )

    def test_a_summary_line_alone_names_no_test(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [f"FAILED {SPACED_HYPHEN_TEST} - assert False"],
            )
            is None
        )

    def test_a_test_that_wrote_past_capture_is_named_whole(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [
                    SPACED_HYPHEN_TEST,
                    "written - past capture",
                    "FAILED [100%]",
                ],
            )
            == SPACED_HYPHEN_TEST
        )

    def test_is_the_first_of_several_pytest_failures(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [
                    "test_lane.py::test_one FAILED [ 50%]",
                    "[gw0] [100%] FAILED test_lane.py::test_two",
                    "FAILED test_lane.py::test_one - assert 1 == 2",
                    "FAILED test_lane.py::test_two - assert 1 == 2",
                ],
            )
            == "test_lane.py::test_one"
        )

    def test_is_not_a_passing_test_that_wrote_past_capture(self):
        assert (
            first_failing_test(
                RunnerFormat.PYTEST_VERBOSE,
                [
                    "test_lane.py::test_one",
                    "written past capture",
                    "PASSED [ 50%]",
                    "test_lane.py::test_two FAILED [100%]",
                    "FAILED test_lane.py::test_two - assert 1 == 2",
                ],
            )
            == "test_lane.py::test_two"
        )

    def test_a_flaky_test_that_passed_a_retry_is_not_the_failing_test(self):
        assert first_failing_test(
            RunnerFormat.NEXTEST,
            runner_output("nextest-flaky-then-failing.txt"),
        ) == (
            "accelerator-research::fetch_doi "
            "public_pool_calls_start_without_needless_waits"
        )

    @pytest.mark.parametrize("runner", list(RunnerFormat))
    def test_output_without_a_failure_signal_names_none(self, runner):
        assert first_failing_test(runner, ["$ invoke", "ok"]) is None
