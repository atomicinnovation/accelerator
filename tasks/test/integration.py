import os
import shlex
from pathlib import Path

from invoke import Context, Exit, task
from invoke.exceptions import CommandTimedOut

from tasks.shared import frontend_dist
from tasks.shared.cargo import run_cargo
from tasks.shared.cargo_command import CargoCommand
from tasks.shared.paths import (
    CARGO_TOML,
    CLI_TARGET_DIR,
)
from tasks.shared.vendor import pins
from tasks.test.cli import ALL_BUT_THE_VISUALISER
from tasks.test.filters import (
    LIBTEST_INTEGRATION_FILTER_HELP,
    NEXTEST_CONTRACT_FILTER_HELP,
    NODE_TEST_RUNTIME_FILTER_HELP,
    LibtestPass,
    command_line,
    pytest_filter_help,
    run_libtest_lane,
    run_libtest_pass,
    run_nextest_lane,
    run_pytest_lane,
    selection_from,
)

from .design_automation import (
    PLAYWRIGHT_DIR,
    refuse_filtered_run_that_ran_nothing,
    refuse_unguarded_suite,
    refuse_unsupervised_runtime_suite,
    tap_counts,
)
from .helpers import accelerator_env, repo_root


@task(help={"filter_": LIBTEST_INTEGRATION_FILTER_HELP})
def visualiser(context: Context, filter_: str | None = None) -> None:
    """Integration tests for the visualiser (its `tests/*.rs` targets).

    The `spa_serving.rs` integration test is gated on the `dev-frontend`
    feature, so the cargo invocation enables that feature to include it.
    `--test '*'` rather than `--tests`, which would run the library's unit
    tests a third time: `test:unit:visualiser` already runs them under both
    feature sets.
    """
    # The cargo tests include orchestration_lifecycle.rs, which dispatches the
    # compiled launcher, so they need it on the env (built by the build:cli:dev
    # mise dependency) rather than the signed-release bootstrap. The overlay is
    # passed to each child, not written into this process.
    run_libtest_lane(
        context,
        [
            LibtestPass(
                "dev-frontend",
                CargoCommand(
                    ("test",),
                    (
                        "--test",
                        "*",
                        "--no-default-features",
                        "--features",
                        "dev-frontend",
                    ),
                    manifest=CARGO_TOML,
                ),
            )
        ],
        mise_task="test:integration:visualiser",
        filter_=filter_,
        env=accelerator_env(),
    )


@task
def visualiser_os_watcher(context: Context) -> None:
    """Run the visualiser's OS file-watcher contract test (opt-in).

    Every other watcher and SSE test feeds the watcher scripted events; this
    one waits on the OS's own notifications, which a loaded macOS fseventsd
    delays by minutes, so on macOS it stays out of `test:integration` and the
    bare default task. Run it on a quiet machine after changing the watcher's
    OS adapter or the `notify` dependency.
    """
    run_libtest_pass(
        context,
        LibtestPass(
            "dev-frontend",
            CargoCommand(
                ("test",),
                (
                    "--lib",
                    "--no-default-features",
                    "--features",
                    "dev-frontend",
                    "--",
                    "--include-ignored",
                    "--exact",
                    "watcher::tests::"
                    "the_os_watcher_reports_a_write_"
                    "under_a_registered_directory",
                ),
                manifest=CARGO_TOML,
            ),
        ),
    )


@task(help={"filter_": pytest_filter_help("orphan")})
def dev(context: Context, filter_: str | None = None) -> None:
    """Integration tests for the dev task (real circusd, fake processes)."""
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/dev -n auto -v",
        mise_task="test:integration:dev",
        filter_=filter_,
    )


@task(help={"filter_": pytest_filter_help("launcher_removed")})
def entrypoint(context: Context, filter_: str | None = None) -> None:
    """Hermetic tests for the bin/accelerator plugin entry point.

    Exercises the bootstrap end-to-end against a stubbed downloader and real
    minisign signatures verified by the real accelerator-verify shim.
    """
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/entrypoint -v",
        mise_task="test:integration:entrypoint",
        filter_=filter_,
    )


@task(name="tasks", help={"filter_": pytest_filter_help("partial")})
def build_system(context: Context, filter_: str | None = None) -> None:
    """Run the pytest integration tests for the invoke tasks."""
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/tasks -v",
        mise_task="test:integration:tasks",
        filter_=filter_,
    )


@task
def release_guard(context: Context) -> None:
    """Prove the test-loopback guard rejects a real stripped release binary."""
    context.run("uv run --frozen pytest tests/integration/release_guard -v")


@task
def skill_invocation(context: Context) -> None:
    """Run every SKILL.md `!`-site config command in the production shape."""
    context.run("uv run --frozen pytest tests/integration/skill-invocation -v")


@task(help={"filter_": pytest_filter_help("gate")})
def eval_fixtures(context: Context, filter_: str | None = None) -> None:
    """Pre-flight the ask-and-report reference corpus on debug CLI builds."""
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/eval-fixtures -v",
        mise_task="test:integration:eval-fixtures",
        filter_=filter_,
    )


@task
def deny(context: Context) -> None:
    """cargo-deny native-tls/OpenSSL ban regression (offline fixtures)."""
    context.run("uv run --frozen pytest tests/integration/deny -v")


@task(help={"filter_": pytest_filter_help("adf_rule")})
def pup(context: Context, filter_: str | None = None) -> None:
    """cargo-pup architecture regression (needs the nightly lane)."""
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        run_pytest_lane(
            context,
            "uv run --frozen pytest tests/integration/pup -v",
            mise_task="test:integration:pup",
            filter_=filter_,
        )


@task(help={"filter_": NEXTEST_CONTRACT_FILTER_HELP})
def tracker_contract(context: Context, filter_: str | None = None) -> None:
    """Run the RemoteTracker contract harness (excluded from test:unit:cli)."""
    with frontend_dist.FRONTEND_DIST.held_for_compiling():
        run_nextest_lane(
            context,
            CargoCommand(
                ("nextest", "run"),
                ("--profile", "contract", *ALL_BUT_THE_VISUALISER),
            ),
            mise_task="test:integration:tracker-contract",
            filter_=filter_,
            env={"ACCELERATOR_TRACKER_CONTRACT": "1"},
        )


@task
def conformance(context: Context) -> None:
    """Producer-conformance guard: drives the real corpus validator.

    Runs the launcher-provisioning pytest lane with ACCELERATOR_CORPUS_BIN
    overlaid (via ``accelerator_env(corpus_bin=True)``) and the launcher and
    sub-binary built by the ``build:cli:dev`` mise dependency, so it dispatches
    ``accelerator corpus frontmatter validate`` to the compiled sub-binary.
    """
    context.run(
        "uv run --frozen pytest tests/integration/conformance -v",
        env=accelerator_env(corpus_bin=True),
    )


@task(help={"filter_": pytest_filter_help("quoted_block")})
def evals(context: Context, filter_: str | None = None) -> None:
    """Hold the CLI output skill evals quote to what the CLI prints.

    Runs against the accelerator-work built by the build:cli:dev dependency.
    """
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/evals -v",
        mise_task="test:integration:evals",
        filter_=filter_,
    )


@task(help={"filter_": pytest_filter_help("refused")})
def hooks(context: Context, filter_: str | None = None) -> None:
    """Integration tests for the hooks/ subtree.

    The suite runs the launcher, accelerator-vcs and accelerator-research
    built by the build:cli:dev dependency.
    """
    run_pytest_lane(
        context,
        "uv run --frozen pytest tests/integration/hooks -v",
        mise_task="test:integration:hooks",
        filter_=filter_,
    )


_RESEARCH_DIFFERENTIAL = "uv run --frozen pytest tests/integration/research -v"


@task(help={"filter_": pytest_filter_help("profile_invocation")})
def research(context: Context, filter_: str | None = None) -> None:
    """Run the research guard's lexer differential against bash and zsh.

    Runs the measured baseline, the lexer-boundary rows, and a fixed-seed
    sample of mutants through the compiled accelerator-research built by the
    build:cli:dev dependency, and every fetch the academic profiles
    show through the same guard.
    """
    run_pytest_lane(
        context,
        _RESEARCH_DIFFERENTIAL,
        mise_task="test:integration:research",
        filter_=filter_,
    )


@task
def arxiv_queue_stress(context: Context) -> None:
    """Run 30 arXiv fetches through the queue in real time (minutes)."""
    run_cargo(
        context,
        CargoCommand(
            ("nextest", "run"),
            (
                "-p",
                "accelerator-research",
                "--features",
                "test-loopback",
                "--run-ignored",
                "only",
                "-E",
                "binary(=arxiv_queue_stress)",
            ),
        ),
        pty=True,
    )


@task(help={"filter_": pytest_filter_help("smuggles")})
def research_exhaustive(context: Context, filter_: str | None = None) -> None:
    """Run the research guard's lexer differential at every position."""
    run_pytest_lane(
        context,
        _RESEARCH_DIFFERENTIAL,
        mise_task="test:integration:research-exhaustive",
        filter_=filter_,
        env={"RESEARCH_DIFFERENTIAL_EXHAUSTIVE": "1"},
    )


# The Playwright-executor suites that need a real runtime.
#
# Discovered by name, not by a glob, so this lane's file set is stated rather
# than implied and can never overlap the unit lane's `lib/*.test.js`.
_DESIGN_AUTOMATION_RUNTIME_SUITES = (
    "test-run.js",
    "daemon-runtime.test.js",
)


# The vendored trees the runtime suites launch: the driver tree's
# playwright-core, and the bundled browser. The launcher exports each as
# ACCELERATOR_TREE_<ARTIFACT> on a tree-consuming dispatch; the lane reuses
# them when present rather than paying a second materialisation.
_RUNTIME_TREES = ("driver", "browser")

# The launcher's default cache root is the plugin's own bin/, which the
# entrypoint suite running beside this lane asserts nothing writes into.
_RUNTIME_TREE_CACHE = CLI_TARGET_DIR / "design-automation-cache"

# Today's executed total across the two runtime suites. An at-least floor,
# mirroring the unit lane: `node --test` reports a vanished suite or an
# early-returning test body as passing, so this floor and the bare-return guard
# are what catch them.
_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES = 38


def _tree_variable(artifact: str) -> str:
    return f"ACCELERATOR_TREE_{artifact.upper()}"


def _resolve_runtime_trees(context: Context) -> dict[str, str]:
    """Resolve the materialised runtime trees, or refuse the lane.

    Prefers the launcher-exported tree paths; failing that, materialises them
    through the `build:cli:dev` launcher's `cache ensure`. An unresolvable
    runtime is a visible refusal rather than a silent pass.
    """
    trees = _exported_runtime_trees() or _ensured_runtime_trees(context)
    return {_tree_variable(artifact): path for artifact, path in trees.items()}


def _exported_runtime_trees() -> dict[str, str] | None:
    exported = {
        artifact: os.environ.get(_tree_variable(artifact), "")
        for artifact in _RUNTIME_TREES
    }
    if all(path and Path(path).is_dir() for path in exported.values()):
        return exported
    return None


def _ensured_runtime_trees(context: Context) -> dict[str, str]:
    """Materialise the trees, reading each path from its success line."""
    launcher_env = {
        **accelerator_env(),
        "ACCELERATOR_CACHE_DIR": str(_RUNTIME_TREE_CACHE),
    }
    ensured = context.run(
        f"{shlex.quote(launcher_env['ACCELERATOR_BIN'])} cache ensure "
        + " ".join(_RUNTIME_TREES),
        warn=True,
        hide=True,
        env=launcher_env,
    )
    if ensured is None or ensured.exited != 0:
        raise _runtime_tree_unavailable(
            _RUNTIME_TREES[0], None if ensured is None else ensured.stderr
        )
    reported = {}
    for line in ensured.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) >= 2 and fields[0] in _RUNTIME_TREES:
            reported[fields[0]] = fields[1]
    for artifact in _RUNTIME_TREES:
        tree = reported.get(artifact)
        if tree is None or not Path(tree).is_dir():
            raise _runtime_tree_unavailable(artifact)
    return reported


def _runtime_tree_unavailable(
    artifact: str, launcher_stderr: str | None = None
) -> Exit:
    launcher_said = (
        [f"The launcher said:\n  {launcher_stderr.strip()}"]
        if launcher_stderr
        else []
    )
    return Exit(
        "\n".join(
            [
                f"the vendored Playwright {artifact} tree is not available.",
                *launcher_said,
                "Fix the cause, then re-run "
                "`mise run test:integration:design-automation`. This lane "
                "fails rather than skipping: a skipped runtime suite is "
                "indistinguishable from a passing one.",
            ]
        ),
        code=1,
    )


_BROWSER_WARM_UP_ENTRY_POINT = "run-browser-warm-up.js"
_BROWSER_WARM_UP_CUT_OFF_S = 150
_LANE_COMPILE_CACHE = CLI_TARGET_DIR / "design-automation-compile-cache"


def _lane_environment(runtime_trees: dict[str, str]) -> dict[str, str]:
    return {
        **runtime_trees,
        "ACCELERATOR_PINNED_NODE": pins.node_version(),
        "NODE_COMPILE_CACHE": str(_LANE_COMPILE_CACHE),
    }


def _warm_up_the_browser(
    context: Context, root: Path, lane_environment: dict[str, str]
) -> None:
    try:
        warm_up = context.run(
            command_line(
                "node",
                str(root / PLAYWRIGHT_DIR / _BROWSER_WARM_UP_ENTRY_POINT),
            ),
            warn=True,
            pty=False,
            env=lane_environment,
            timeout=_BROWSER_WARM_UP_CUT_OFF_S,
        )
        completed = warm_up.ok
    except CommandTimedOut:
        completed = False
    if not completed:
        print(
            "design-automation: the Chromium warm-up did not complete "
            "(see above); the suites run on a cold browser"
        )


@task(help={"filter_": NODE_TEST_RUNTIME_FILTER_HELP})
def design_automation(context: Context, filter_: str | None = None) -> None:
    """Run the Playwright-executor suites against the vendored runtime.

    Rather than skip without a runtime — which is indistinguishable from
    passing — this refuses up front, following the `docker info` preflight
    precedent in `tasks/test/e2e.py`.
    """
    selection = selection_from(filter_)
    root = repo_root()
    lane_environment = _lane_environment(_resolve_runtime_trees(context))

    suites = [
        root / PLAYWRIGHT_DIR / name
        for name in _DESIGN_AUTOMATION_RUNTIME_SUITES
    ]
    missing = [str(path) for path in suites if not path.exists()]
    if missing:
        raise Exit(
            f"named runtime suite(s) missing: {', '.join(missing)}", code=1
        )

    for suite in suites:
        source = suite.read_text()
        refuse_unguarded_suite(suite.name, source)
        refuse_unsupervised_runtime_suite(suite.name, source)

    _warm_up_the_browser(context, root, lane_environment)

    discovered = " ".join(str(path) for path in suites)
    result = context.run(
        command_line(
            "node --test --test-reporter=tap", selection.node_test(), discovered
        ),
        warn=True,
        pty=False,
        env=lane_environment,
    )
    counts = tap_counts(result.stdout)
    if counts["fail"]:
        raise Exit(
            f"{counts['fail']} design-automation runtime test(s) failed", code=1
        )
    if selection.is_filtered:
        refuse_filtered_run_that_ran_nothing(
            selection,
            "test:integration:design-automation",
            result.stdout,
            suites,
        )
        return
    if counts["skipped"]:
        raise Exit(
            f"{counts['skipped']} design-automation runtime test(s) skipped; "
            "this lane's preflight guarantees a runtime, so a skip means a "
            "suite is gating itself on something it should not need",
            code=1,
        )
    if counts["pass"] < _EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES:
        raise Exit(
            f"expected at least {_EXPECTED_DESIGN_AUTOMATION_RUNTIME_CASES} "
            f"executed runtime cases, got {counts['pass']}",
            code=1,
        )
