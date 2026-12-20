from invoke import Context, Exit, task

from tasks.shared.cargo_command import CargoCommand
from tasks.shared.paths import CARGO_TOML, FRONTEND

from .design_automation import (
    PLAYWRIGHT_DIR,
    bare_returns_in_tests,
    refuse_filtered_run_that_ran_nothing,
    tap_counts,
)
from .filters import (
    LIBTEST_UNIT_FILTER_HELP,
    NODE_TEST_UNIT_FILTER_HELP,
    VITEST_FILTER_HELP,
    VITEST_REPORTER_NAMING_EACH_TEST,
    command_line,
    npm_test_script_arguments,
    pytest_filter_help,
    run_libtest_lane,
    run_pytest_lane,
    selection_from,
    vitest_tests_run,
)
from .helpers import repo_root


@task(help={"filter_": LIBTEST_UNIT_FILTER_HELP})
def visualiser(context: Context, filter_: str | None = None) -> None:
    """Run the visualiser server unit tests.

    Runs cargo test twice to cover both feature-gated test modules:
      1. `--no-default-features --features dev-frontend` — covers
         `path_normalisation_tests` and `dev_frontend_tests`. Does not
         require the SPA to be built.
      2. default features (embed-dist) — covers `path_normalisation_tests`,
         `embed_tests` and `shipped_frontend_tests`. rust-embed reads
         `frontend/dist/` at compile time, and `shipped_frontend_tests`
         checks the real embed, so this pass needs a real `build:frontend`,
         not only the stub's `dist/index.html`; when invoked via
         `mise run test:unit:visualiser`, `build:frontend` runs first.
    """
    run_libtest_lane(
        context,
        [
            CargoCommand(
                ("test",),
                (
                    "--lib",
                    "--no-default-features",
                    "--features",
                    "dev-frontend",
                ),
                manifest=CARGO_TOML,
            ),
            CargoCommand(("test",), ("--lib",), manifest=CARGO_TOML),
        ],
        mise_task="test:unit:visualiser",
        filter_=filter_,
    )


@task(help={"filter_": VITEST_FILTER_HELP})
def frontend(context: Context, filter_: str | None = None) -> None:
    """Run the visualiser frontend unit tests (Vitest)."""
    selection = selection_from(filter_)
    result = context.run(
        command_line(
            f"npm --prefix {FRONTEND} run test",
            npm_test_script_arguments(
                VITEST_REPORTER_NAMING_EACH_TEST, selection.vitest()
            ),
        )
    )
    if selection.is_filtered and vitest_tests_run(result.stdout) == 0:
        raise Exit(selection.nothing_selected("test:unit:frontend"), code=1)


@task(
    name="tasks", help={"filter_": pytest_filter_help("filter and not empty")}
)
def build_system(context: Context, filter_: str | None = None) -> None:
    """Run the pytest unit tests for the invoke tasks."""
    run_pytest_lane(
        context,
        "uv run pytest tests/unit/tasks -v",
        mise_task="test:unit:tasks",
        filter_=filter_,
    )


@task(help={"filter_": pytest_filter_help("closure")})
def frontend_licenses(context: Context, filter_: str | None = None) -> None:
    """Guard the built frontend bundle's licence closure."""
    run_pytest_lane(
        context,
        "uv run pytest tests/unit/frontend -v",
        mise_task="test:unit:frontend-licenses",
        filter_=filter_,
    )


@task(help={"filter_": pytest_filter_help("pattern")})
def vcs(context: Context, filter_: str | None = None) -> None:
    """Run the pytest unit tests for the VCS test-support fixtures."""
    run_pytest_lane(
        context,
        "uv run pytest tests/unit/vcs -v",
        mise_task="test:unit:vcs",
        filter_=filter_,
    )


# The runtime-free JavaScript suites under the Playwright executor's `lib/`.
#
# A file-count floor alone would not catch a whole suite evaporating: `node
# --test` reports a skipped test as neither passed nor failed, so a suite that
# gated itself on an absent runtime looked identical to a passing one. Both
# floors are asserted, and the executed count comes from the runner's own TAP
# summary rather than from anything this task counts itself.
_EXPECTED_DESIGN_AUTOMATION_SUITES = 11

# Today's executed total across those files. An at-least floor: a suite may
# legitimately gain cases, but must never quietly lose them.
_EXPECTED_DESIGN_AUTOMATION_CASES = 114


@task(help={"filter_": NODE_TEST_UNIT_FILTER_HELP})
def design_automation(context: Context, filter_: str | None = None) -> None:
    """Run the runtime-free Playwright-executor JavaScript suites."""
    selection = selection_from(filter_)
    root = repo_root() / PLAYWRIGHT_DIR
    suites = sorted((root / "lib").glob("*.test.js"))
    if len(suites) < _EXPECTED_DESIGN_AUTOMATION_SUITES:
        raise Exit(
            f"expected at least {_EXPECTED_DESIGN_AUTOMATION_SUITES} suites "
            f"under {PLAYWRIGHT_DIR}/lib, found {len(suites)}: a suite has "
            "gone missing rather than been deliberately retired",
            code=1,
        )

    for suite in suites:
        offenders = bare_returns_in_tests(suite.read_text())
        if offenders:
            listed = "\n  ".join(offenders)
            raise Exit(
                f"{suite.name} returns early inside a test body, which "
                f"`node --test` reports as passed rather than skipped:\n  "
                f"{listed}",
                code=1,
            )

    discovered = " ".join(str(path) for path in suites)
    result = context.run(
        command_line(
            "node --test --test-reporter=tap", selection.node_test(), discovered
        ),
        warn=True,
        pty=False,
    )
    counts = tap_counts(result.stdout)

    if counts["fail"]:
        raise Exit(f"{counts['fail']} design-automation test(s) failed", code=1)
    if selection.is_filtered:
        refuse_filtered_run_that_ran_nothing(
            selection, "test:unit:design-automation", result.stdout, suites
        )
        return
    if counts["skipped"]:
        raise Exit(
            f"{counts['skipped']} design-automation test(s) skipped; this lane "
            "is runtime-free, so a skip means a suite is gating itself on "
            "something it should not need",
            code=1,
        )
    if counts["pass"] < _EXPECTED_DESIGN_AUTOMATION_CASES:
        raise Exit(
            f"expected at least {_EXPECTED_DESIGN_AUTOMATION_CASES} executed "
            f"cases, got {counts['pass']}",
            code=1,
        )
