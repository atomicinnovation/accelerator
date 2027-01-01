"""Regression guard for the mise task topology.

Textual-structure assertions (mirroring test_workflows.py's style) that the
Rust enforcement gates are wired into the aggregate `check` task, so a gate
cannot be silently unwired from the read-only CI-mirror.
"""

import re
import subprocess
from pathlib import Path

import pytest
from invoke import Context

from tasks.test import cli as test_cli
from tasks.test import e2e as test_e2e
from tasks.test import integration as test_integration
from tasks.test import unit as test_unit

REPO_ROOT = Path(__file__).resolve().parents[3]

# Gates that MUST be reachable from the aggregate `check` task.
_CHECK_GATES = [
    "cli:check",
    "deny:check",
    "pup:check",
    "public-api:check",
    "notices:check",
]

# cli/-scoped Python guards ride in cli:check, which is what CI runs, *and* in
# lint:check, which is the only path the bare `default` task reaches: `default`
# depends on lint:check but not on check, so a cli:check-only guard is green
# locally however badly the invariant is broken. Nothing else pins their
# placement, so either roll-up would otherwise happily lose one.
_CLI_CHECK_GATES = [
    "lint:vendor-shims:check",
    "lint:store-duplication:check",
    "lint:claude-coupling:check",
    "lint:vcs-settings:check",
    "lint:config-test-support:check",
    "lint:crate-dependencies:check",
    "lint:corpus-identity:check",
]

# The dispatch guard is a skills-tree guard, so it cannot join _CLI_CHECK_GATES
# — that would additionally force it into cli:check. It rides build-system:check
# because that is the roll-up CI runs, and lint:check for the same
# bare-`default` reason as the cli/-scoped guards above.
_BUILD_SYSTEM_CHECK_GATES = [
    "lint:dispatch-coherence:check",
    "lint:integration-skills:check",
    "lint:bare-invocation:check",
    "lint:git-tokens:check",
    "lint:skill-cli-refs:check",
    "lint:uv-lock:check",
]

_DEV_BUILD_LEAF = "build:cli:dev"
_INTEGRATION_PREFIX = "test:integration:"

# The one lane whose dependencies are wholly external: a live tracker, its
# credentials, and network egress.
_CONTRACT_LANE = "test:integration:tracker-contract"

# Without this edge a lane runs a stale or missing binary.
_LANES_RUNNING_DEV_BINARIES = {
    "test:integration:conformance",
    "test:integration:design-automation",
    "test:integration:entrypoint",
    "test:integration:evals",
    "test:integration:eval-fixtures",
    "test:integration:hooks",
    "test:integration:research",
    "test:integration:research-exhaustive",
    "test:integration:skill-invocation",
    "test:integration:visualiser",
}

# Kept apart so the lane set classifies exactly the test:integration:* lanes.
_EVALS_RUNNING_DEV_BINARIES = {"eval:ask-and-report", "eval:citing-once"}

# Integration tasks that deliberately need no dev build, each with a reason.
# Every test:integration:* task must appear in exactly one of the two.
_LANES_NEEDING_NO_DEV_BUILD = {
    "test:integration:tasks": "pytest over the invoke task modules",
    "test:integration:dev": "drives circusd with Python fake processes",
    "test:integration:deny": "cargo-deny over offline fixtures",
    "test:integration:pup": "cargo-pup, built through build:frontend:stub",
    "test:integration:tracker-contract": "cargo nextest against a live "
    "tracker; reaches no accelerator binary",
    "test:integration:arxiv-queue-stress": "cargo nextest builds "
    "accelerator-research itself",
    "test:integration:measure": "fetches the released launcher; builds nothing",
    "test:integration:visualiser-os-watcher": "cargo test builds the "
    "visualiser library itself; reaches no accelerator binary",
    "test:integration:release-guard": "cargo builds its own release "
    "binaries apart from the dev build",
    # A build-linkage guard rehomed into the roll-up, not an integration test:
    # it depends only on build:cli:fixture-size and reaches no dev binary.
    "test:integration:fixture-size": "depends-only shim for the gix/jj-lib "
    "link-ratio guard; reaches no dev binary",
}


def test_docs_tasks_stay_out_of_default_and_aggregate_check(mise):
    # The docs tasks write gitignored artefacts and need network + a
    # Chromium install, so the docs CI lane owns them — default and the
    # aggregate check must stay hermetic.
    assert "docs:build" not in _task_depends(mise, "default"), (
        "docs:build is in default.depends — it gives the local CI mirror a "
        "network + Chromium dependency; the docs CI lane owns the docs build"
    )
    assert "docs:check" not in _task_depends(mise, "check"), (
        "docs:check is in check.depends — it breaks the read-only/hermetic "
        "contract of the aggregate check; the docs CI lane owns it"
    )


def _task_depends(mise: dict, task: str) -> list[str]:
    return mise["tasks"][task].get("depends", [])


def _integration_tasks(mise: dict) -> set[str]:
    return {t for t in mise["tasks"] if t.startswith(_INTEGRATION_PREFIX)}


@pytest.mark.parametrize("gate", _CHECK_GATES)
def test_gate_wired_into_check(mise, gate):
    assert gate in _task_depends(mise, "check"), (
        f"{gate} is not in check.depends — the gate is unwired from the "
        f"read-only CI-mirror"
    )


@pytest.mark.parametrize("gate", _CLI_CHECK_GATES)
def test_gate_wired_into_cli_check(mise, gate):
    assert gate in _task_depends(mise, "cli:check"), (
        f"{gate} is not in cli:check.depends — the guard is unwired from the "
        f"roll-up CI runs"
    )


@pytest.mark.parametrize("gate", _BUILD_SYSTEM_CHECK_GATES)
def test_gate_wired_into_build_system_check(mise, gate):
    assert gate in _task_depends(mise, "build-system:check"), (
        f"{gate} is not in build-system:check.depends — the guard is unwired "
        f"from the roll-up CI runs"
    )


@pytest.mark.parametrize("gate", _CLI_CHECK_GATES + _BUILD_SYSTEM_CHECK_GATES)
def test_gate_wired_into_lint_check(mise, gate):
    assert gate in _task_depends(mise, "lint:check"), (
        f"{gate} is not in lint:check.depends — the guard is unreachable from "
        f"the bare `default` task, which depends on lint:check and not on check"
    )


def _cli_dev_builds(mise: dict, task: str) -> set[str]:
    return {
        dependency
        for dependency in _task_depends(mise, task)
        if dependency.startswith("build:cli:") and dependency.endswith("dev")
    }


@pytest.mark.parametrize(
    "task",
    sorted(_LANES_RUNNING_DEV_BINARIES | _EVALS_RUNNING_DEV_BINARIES),
)
def test_a_task_running_dev_binaries_depends_on_the_dev_build(mise, task):
    assert _cli_dev_builds(mise, task) == {_DEV_BUILD_LEAF}


def test_the_dev_build_leaf_runs_the_dev_build(mise):
    assert mise["tasks"][_DEV_BUILD_LEAF]["run"] == "invoke build.cli-dev"


def test_the_dev_build_is_the_only_cli_dev_leaf(mise):
    leaves = {
        name
        for name in mise["tasks"]
        if name.startswith("build:cli:") and name.endswith(":dev")
    }
    assert leaves == {_DEV_BUILD_LEAF}


@pytest.mark.parametrize("task", sorted(_LANES_NEEDING_NO_DEV_BUILD))
def test_a_lane_needing_no_dev_build_omits_its_edge(mise, task):
    assert not _cli_dev_builds(mise, task), (
        f"{task} is recorded as needing no dev build "
        f"({_LANES_NEEDING_NO_DEV_BUILD[task]}) but depends on a cli dev build"
    )


def test_every_integration_lane_declares_whether_it_runs_dev_binaries(mise):
    classified = _LANES_RUNNING_DEV_BINARIES | set(_LANES_NEEDING_NO_DEV_BUILD)
    assert _integration_tasks(mise) == classified, (
        "every test:integration:* task must appear in exactly one of "
        "_LANES_RUNNING_DEV_BINARIES or _LANES_NEEDING_NO_DEV_BUILD"
    )


def test_the_two_lane_sets_are_disjoint():
    assert not _LANES_RUNNING_DEV_BINARIES & set(_LANES_NEEDING_NO_DEV_BUILD)


# test:integration.depends is curated rather than derived, so membership is an
# explicit decision — and an omission means a whole suite ships green and never
# runs. Each exclusion carries its reason.
_NOT_IN_INTEGRATION_ROLLUP = {
    "test:integration:pup": "needs the isolated nightly toolchain lane",
    # It waits on the OS's file notifications, which a loaded macOS fseventsd
    # delays by minutes; in the roll-up it would time out whenever the default
    # task's other lanes saturate the machine. The scripted-event watcher and
    # SSE tests in test:unit:visualiser and test:integration:visualiser are the
    # enforcing route.
    "test:integration:visualiser-os-watcher": "waits on the OS's file "
    "notifications; the scripted-event tests are the enforcing route",
    # Membership would put it under `test` -> `default` and on both CI legs,
    # including macos-latest, which resolves no sha256sum. It dispatches through
    # the real bootstrap, so it needs network egress and a published signed
    # release for the tree's own version. Owned by its own non-blocking job.
    "test:integration:measure": "live release fetch; quiet-host harness, "
    "owned by its own lane",
    # Every provider client's contract binary talks to a real tenant, so the
    # lane depends on credentials no CI job holds and no contributor
    # necessarily has. Membership would put it under `test` -> `default` and
    # fail every bare `mise run` on an unconfigured machine. The port's
    # invariants are enforced offline instead, by each client's
    # contract_offline binary in the default nextest profile; this lane is the
    # live-tenant assurance beside it, and what proves it ran is the committed
    # evidence file rather than its exit status.
    "test:integration:tracker-contract": "live tracker credentials no CI job "
    "holds; the offline conformance run is the enforcing route",
    "test:integration:research-exhaustive": "splices at every position, so "
    "it runs for minutes; the fixed-seed sample is the enforcing route",
    "test:integration:arxiv-queue-stress": "real-time 30-process run takes "
    "minutes; the default lane's queue tests are the enforcing route",
}


# The measurement harness needs a quiet host, network egress and several
# minutes, so no task reaching it may be reachable from the CI mirror. Keyed on
# the `run` string rather than the `measure:*` name prefix: the prefix form does
# not match `test:integration:measure`, so the one live-dispatch path the guard
# exists to contain would be invisible to it.
_MEASURE_MODULE = "tasks/measure.py"
_MEASURE_INVOCATION = "invoke measure."


def _tasks_reaching_measure(mise: dict) -> set[str]:
    return {
        name
        for name, body in mise["tasks"].items()
        if _MEASURE_INVOCATION in str(body.get("run", ""))
    }


def _transitive_depends(mise: dict, task: str) -> set[str]:
    """Every task reachable from `task` through `depends`, at any depth.

    A single-level assertion would stay green if a future edge added a
    measure-reaching task under any task already inside the closure — and
    `default` reaches work through `lint:check` rather than through `check`, so
    one-level assertions miss real indirection.
    """
    seen: set[str] = set()
    frontier = [task]
    while frontier:
        current = frontier.pop()
        for dependency in _task_depends(mise, current):
            if dependency not in seen and dependency in mise["tasks"]:
                seen.add(dependency)
                frontier.append(dependency)
            else:
                seen.add(dependency)
    return seen


def test_the_measure_module_is_reached_by_at_least_one_task(mise):
    # Otherwise the guards below are vacuous, and the module rots invisibly.
    assert _tasks_reaching_measure(mise) >= {
        "measure:warm-dispatch",
        "measure:teardown",
        "measure:build",
        "measure:compare-builds",
        "measure:test-durations",
        "measure:ci-run",
        "measure:compare-ci",
        "measure:calibrate-speed",
        "measure:check-ci-accuracy",
        "measure:baseline-inventory",
        "measure:check-coverage",
        "measure:estimate-release",
        "test:integration:measure",
    }


@pytest.mark.parametrize("root", ["check", "default"])
def test_no_measure_reaching_task_is_in_the_ci_mirror(mise, root):
    closure = _transitive_depends(mise, root)
    offenders = sorted(closure & _tasks_reaching_measure(mise))
    assert not offenders, (
        f"{offenders} reach {_MEASURE_MODULE} from the transitive closure of "
        f"{root}.depends — every `mise run` would become a benchmark needing a "
        f"quiet host and network egress"
    )


# Behavioural evals run headless `claude` sessions: they need the CLI, network
# egress and model usage, so no local mirror of CI may reach one.
_EVAL_INVOCATION = "invoke eval."


def _tasks_reaching_an_eval(mise: dict) -> set[str]:
    return {
        name
        for name, body in mise["tasks"].items()
        if _EVAL_INVOCATION in str(body.get("run", ""))
    }


def test_the_citing_once_eval_is_reached_by_its_own_task(mise):
    assert "eval:citing-once" in _tasks_reaching_an_eval(mise)


def test_the_ask_and_report_eval_is_reached_by_its_own_task(mise):
    assert "eval:ask-and-report" in _tasks_reaching_an_eval(mise)


@pytest.mark.parametrize("root", ["check", "default", "test"])
def test_no_eval_reaching_task_is_in_the_ci_mirror(mise, root):
    closure = _transitive_depends(mise, root) | {root}
    offenders = sorted(closure & _tasks_reaching_an_eval(mise))
    assert not offenders, (
        f"{offenders} reach a behavioural eval from {root}.depends — every "
        f"`mise run {root}` would then spend model usage"
    )


# The pin guard is networked and, with --open-issues, writes GitHub issues; the
# scheduled runtime-pin-guard workflow owns it.
_GUARD_INVOCATION = "invoke vendor.guard-pins"


def _tasks_reaching_the_pin_guard(mise: dict) -> set[str]:
    return {
        name
        for name, body in mise["tasks"].items()
        if _GUARD_INVOCATION in str(body.get("run", ""))
    }


def test_the_pin_guard_is_reached_by_its_own_task(mise):
    assert "vendor:guard-pins" in _tasks_reaching_the_pin_guard(mise)


@pytest.mark.parametrize("root", ["check", "default"])
def test_no_pin_guard_reaching_task_is_in_the_ci_mirror(mise, root):
    closure = _transitive_depends(mise, root)
    offenders = sorted(closure & _tasks_reaching_the_pin_guard(mise))
    assert not offenders, (
        f"{offenders} reach the runtime pin guard from the transitive closure "
        f"of {root}.depends — every `mise run` would need network egress"
    )


_NETWORKED_EXPERIMENT_INVOCATIONS = (
    "invoke ci-experiment.push",
    "invoke ci-experiment.quota",
    "invoke ci-experiment.runs",
)


def _tasks_reaching_a_networked_experiment_command(mise: dict) -> set[str]:
    return {
        name
        for name, body in mise["tasks"].items()
        if any(
            invocation in str(body.get("run", ""))
            for invocation in _NETWORKED_EXPERIMENT_INVOCATIONS
        )
    }


def test_the_networked_experiment_commands_are_reached_by_their_own_tasks(
    mise,
):
    assert _tasks_reaching_a_networked_experiment_command(mise) >= {
        "ci-experiment:push",
        "ci-experiment:quota",
        "ci-experiment:runs",
    }


@pytest.mark.parametrize("root", ["check", "default"])
def test_no_networked_experiment_command_is_in_the_ci_mirror(mise, root):
    closure = _transitive_depends(mise, root) | {root}
    offenders = sorted(
        closure & _tasks_reaching_a_networked_experiment_command(mise)
    )
    assert not offenders, (
        f"{offenders} reach a networked ci-experiment command from {root} — "
        f"every `mise run {root}` would read GitHub or push branches"
    )


@pytest.mark.parametrize("root", ["default", "test", "check"])
def test_no_local_mirror_task_reaches_the_live_contract_lane(mise, root):
    # The lane needs a real tenant, credentials no CI job holds and network
    # egress. Reachable from any of these roots, an unconfigured machine could
    # not run the local CI mirror at all — and the harness fails rather than
    # skips by design, so there is no benign outcome. Roll-up membership alone
    # would not catch a future edge added somewhere else in the closure.
    closure = _transitive_depends(mise, root) | {root}

    assert _CONTRACT_LANE not in closure, (
        f"{_CONTRACT_LANE} is reachable from {root}.depends — every "
        f"`mise run {root}` would then need live tracker credentials"
    )


_BROWSER_LANE = "test:integration:design-automation"
_WITHOUT_BROWSER = "test:integration-without-browser"


def _integration_lanes_of_the_rollup(mise: dict) -> set[str]:
    return _transitive_depends(mise, "test:integration") & _integration_tasks(
        mise
    )


def test_integration_is_the_browser_lane_beside_every_other_lane(mise):
    assert set(_task_depends(mise, "test:integration")) == {
        _WITHOUT_BROWSER,
        _BROWSER_LANE,
    }
    assert set(_task_depends(mise, _WITHOUT_BROWSER)) == (
        _integration_lanes_of_the_rollup(mise) - {_BROWSER_LANE}
    )


def test_every_integration_task_is_in_the_rollup_or_excluded_with_a_reason(
    mise,
):
    rollup = _integration_lanes_of_the_rollup(mise)
    assert rollup | set(_NOT_IN_INTEGRATION_ROLLUP) == _integration_tasks(mise)
    assert not rollup & set(_NOT_IN_INTEGRATION_ROLLUP)


def test_fixture_size_leaf_reaches_the_guard(mise):
    # The leaf's entire protective value is one depends edge; pin it so a
    # future removal fails here rather than passing vacuously green.
    assert "build:cli:fixture-size" in _transitive_depends(
        mise, "test:integration:fixture-size"
    )


def test_fixture_size_guard_runs_in_the_integration_rollup(mise):
    # Pin the roll-up -> guard half of the chain: the roll-up is the guard's
    # only CI home, so a future exclusion must not silently relocate it out of
    # CI.
    assert "build:cli:fixture-size" in _transitive_depends(
        mise, "test:integration"
    )


# Vitest's worker-to-runner RPC has a fixed 60-second timeout that no config
# reaches. On the 3-vCPU, 7 GB macos-latest runner the instrumented cargo build
# and nextest run starve the Vitest forks past it, so a run whose every test
# passed still fails with `Timeout calling "onTaskUpdate"`. `wait_for` orders
# the suite after those lanes only when they share a run, so running
# test:unit:frontend on its own stays as fast as before.
_RUST_COMPILING_UNIT_LANES = {"test:unit:cli", "test:unit:visualiser"}


def test_the_rust_compiling_lanes_are_in_the_unit_rollup(mise):
    rollup = set(_task_depends(mise, "test:unit"))
    assert rollup >= _RUST_COMPILING_UNIT_LANES


def test_the_vitest_suite_waits_out_the_rust_compiling_unit_lanes(mise):
    waits_for = set(mise["tasks"]["test:unit:frontend"].get("wait_for", []))
    assert waits_for >= _RUST_COMPILING_UNIT_LANES, (
        "test:unit:frontend runs alongside cargo; on a small runner Vitest's "
        "fixed 60s worker RPC timeout then fails a fully passing suite"
    )


@pytest.mark.parametrize(
    "task", ["build:frontend:stub", "types:frontend:check"]
)
def test_a_task_sharing_files_with_build_frontend_waits_for_it(mise, task):
    assert "build:frontend" in mise["tasks"][task].get("wait_for", []), (
        f"{task} shares files with build:frontend; within one run the "
        f"stub stays ordered after the build because measurement found "
        f"dropping the wait gains nothing, and a type-check alongside "
        f"it repeats the build's tsc -b"
    )


_FILTER_FLAG = re.compile(
    r'flag "--filter <(?P<value>[a-z]+)>" help="(?P<help>[^"]*)"'
)
_FORWARDS_FILTER = '${usage_filter+--filter="$usage_filter"}'


def _forwarded_arguments(environment: dict[str, str]) -> list[str]:
    printed = subprocess.run(
        ["sh", "-c", f'set -- {_FORWARDS_FILTER}; printf "%s\\0" "$#" "$@"'],
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    _count, *arguments = printed.split("\0")[:-1]
    return arguments


@pytest.mark.parametrize("value", ["", "test(a) & test('b c')"])
def test_the_forwarded_filter_reaches_invoke_as_given(value):
    arguments = _forwarded_arguments({"usage_filter": value})

    assert arguments in (["--filter", value], [f"--filter={value}"])


def test_an_absent_filter_forwards_nothing():
    assert _forwarded_arguments({}) == []


def test_the_cli_lane_declares_filter_with_the_invoke_task_s_help(mise):
    [flag] = _FILTER_FLAG.finditer(mise["tasks"]["test:unit:cli"]["usage"])

    assert flag["help"] == test_cli._FILTER_HELP


def test_the_cli_lane_s_filter_help_names_both_selectors():
    assert "test() matches test names" in test_cli._FILTER_HELP
    assert "binary_id() matches test binaries" in test_cli._FILTER_HELP


def test_the_cli_lane_forwards_filter_only_when_it_is_given(mise):
    assert mise["tasks"]["test:unit:cli"]["run"] == (
        f"invoke test.cli.run {_FORWARDS_FILTER}"
    )


@pytest.mark.parametrize(
    "rollup",
    [
        "test",
        "test:unit",
        "test:integration",
        _WITHOUT_BROWSER,
        "test:e2e",
    ],
)
def test_a_test_rollup_says_it_ignores_filter(mise, rollup):
    description = mise["tasks"][rollup]["description"]

    assert "takes no options, so --filter is ignored" in description
    assert "pass --filter to one of its leaf tasks" in description


_PYTEST_LANES = {
    "test:unit:tasks": ("test.unit.tasks", test_unit.build_system),
    "test:unit:frontend-licenses": (
        "test.unit.frontend-licenses",
        test_unit.frontend_licenses,
    ),
    "test:unit:vcs": ("test.unit.vcs", test_unit.vcs),
    "test:integration:tasks": (
        "test.integration.tasks",
        test_integration.build_system,
    ),
    "test:integration:dev": ("test.integration.dev", test_integration.dev),
    "test:integration:entrypoint": (
        "test.integration.entrypoint",
        test_integration.entrypoint,
    ),
    "test:integration:evals": (
        "test.integration.evals",
        test_integration.evals,
    ),
    "test:integration:eval-fixtures": (
        "test.integration.eval-fixtures",
        test_integration.eval_fixtures,
    ),
    "test:integration:pup": ("test.integration.pup", test_integration.pup),
    "test:integration:hooks": (
        "test.integration.hooks",
        test_integration.hooks,
    ),
    "test:integration:research": (
        "test.integration.research",
        test_integration.research,
    ),
    "test:integration:research-exhaustive": (
        "test.integration.research-exhaustive",
        test_integration.research_exhaustive,
    ),
}


@pytest.mark.parametrize("mise_task", sorted(_PYTEST_LANES))
def test_a_pytest_lane_declares_filter_with_the_invoke_task_s_help(
    mise, mise_task
):
    _, invoke_task = _PYTEST_LANES[mise_task]
    [flag] = _FILTER_FLAG.finditer(mise["tasks"][mise_task]["usage"])

    assert flag["value"] == "expression"
    assert flag["help"] == invoke_task.help["filter_"]


@pytest.mark.parametrize("mise_task", sorted(_PYTEST_LANES))
def test_a_pytest_lane_forwards_filter_only_when_it_is_given(mise, mise_task):
    invoke_name, _ = _PYTEST_LANES[mise_task]

    assert mise["tasks"][mise_task]["run"] == (
        f"invoke {invoke_name} {_FORWARDS_FILTER}"
    )


_FILTER_EXAMPLE = re.compile(r"e\.g\. '(?P<example>[^']+)'$")


def _pytest_lane_test_path(invoke_task, mocker) -> str:
    context = mocker.MagicMock(spec=Context)
    invoke_task(context)
    [command] = [call.args[0] for call in context.run.call_args_list]
    [path] = [token for token in command.split() if token.startswith("tests/")]
    return path


@pytest.mark.parametrize("mise_task", sorted(_PYTEST_LANES))
def test_a_pytest_lane_s_filter_example_selects_a_test_in_it(mise_task, mocker):
    _, invoke_task = _PYTEST_LANES[mise_task]
    example = _FILTER_EXAMPLE.search(invoke_task.help["filter_"])
    assert example is not None

    collected = subprocess.run(
        [
            "uv",
            "run",
            "--frozen",
            "pytest",
            _pytest_lane_test_path(invoke_task, mocker),
            "--collect-only",
            "-q",
            "-k",
            example["example"],
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert collected.returncode == 0, collected.stdout + collected.stderr


_CARGO_AND_NODE_LANES = {
    "test:unit:visualiser": (
        "test.unit.visualiser",
        test_unit.visualiser,
    ),
    "test:integration:visualiser": (
        "test.integration.visualiser",
        test_integration.visualiser,
    ),
    "test:unit:frontend": (
        "test.unit.frontend",
        test_unit.frontend,
    ),
    "test:unit:design-automation": (
        "test.unit.design-automation",
        test_unit.design_automation,
    ),
    "test:integration:design-automation": (
        "test.integration.design-automation",
        test_integration.design_automation,
    ),
    "test:e2e:visualiser": (
        "test.e2e.visualiser",
        test_e2e.visualiser,
    ),
    "test:e2e:visualiser:docker": (
        "test.e2e.visualiser-docker",
        test_e2e.visualiser_docker,
    ),
    "test:e2e:visualiser:docker:update": (
        "test.e2e.visualiser-docker --update",
        test_e2e.visualiser_docker,
    ),
    "test:integration:tracker-contract": (
        "test.integration.tracker-contract",
        test_integration.tracker_contract,
    ),
}


@pytest.mark.parametrize("mise_task", sorted(_CARGO_AND_NODE_LANES))
def test_a_cargo_or_node_lane_declares_filter_with_the_invoke_task_s_help(
    mise, mise_task
):
    _, invoke_task = _CARGO_AND_NODE_LANES[mise_task]
    [flag] = _FILTER_FLAG.finditer(mise["tasks"][mise_task]["usage"])

    assert flag["value"] == "expression"
    assert flag["help"] == invoke_task.help["filter_"]


@pytest.mark.parametrize("mise_task", sorted(_CARGO_AND_NODE_LANES))
def test_a_cargo_or_node_lane_forwards_filter_only_when_it_is_given(
    mise, mise_task
):
    invoke_name, _ = _CARGO_AND_NODE_LANES[mise_task]

    assert mise["tasks"][mise_task]["run"] == (
        f"invoke {invoke_name} {_FORWARDS_FILTER}"
    )


_EXEMPT_GUARDS = {
    "test:integration:release-guard",
    "test:integration:deny",
    "test:integration:fixture-size",
    "test:integration:measure",
    "test:integration:skill-invocation",
    "test:integration:conformance",
}
_SINGLE_TEST_LANES = {
    "test:integration:visualiser-os-watcher",
    "test:integration:arxiv-queue-stress",
}
_TEST_ROLL_UPS = {
    "test",
    "test:unit",
    "test:integration",
    _WITHOUT_BROWSER,
    "test:e2e",
}
_TAKES_NO_FILTER = _EXEMPT_GUARDS | _SINGLE_TEST_LANES | _TEST_ROLL_UPS


def _test_tasks(mise: dict) -> set[str]:
    return {
        name
        for name in mise["tasks"]
        if name == "test" or name.startswith("test:")
    }


def _filter_gaps(task: dict) -> list[str]:
    flags = list(_FILTER_FLAG.finditer(task.get("usage", "")))
    gaps = []
    if not flags:
        gaps.append("declares no --filter in usage")
    elif "e.g." not in flags[0]["help"]:
        gaps.append("gives no e.g. example in its --filter help")
    if _FORWARDS_FILTER not in task.get("run", ""):
        gaps.append("does not forward $usage_filter")
    return gaps


def test_every_multi_test_leaf_declares_a_filter(mise):
    gaps = {
        name: _filter_gaps(mise["tasks"][name])
        for name in sorted(_test_tasks(mise) - _TAKES_NO_FILTER)
    }

    assert not {name: gap for name, gap in gaps.items() if gap}, (
        "every multi-test test:* leaf takes --filter; give it one, or add it "
        "to the exempt guards or single-test lanes here"
    )


def test_every_task_that_takes_no_filter_exists(mise):
    assert _test_tasks(mise) >= _TAKES_NO_FILTER


def test_every_filtered_leaf_has_its_help_compared_with_invoke_s(mise):
    compared = set(_PYTEST_LANES) | set(_CARGO_AND_NODE_LANES)
    compared.add("test:unit:cli")

    assert _test_tasks(mise) - _TAKES_NO_FILTER <= compared, (
        "a test:* leaf taking --filter has no check that its mise help "
        "matches the invoke task's; add it to _PYTEST_LANES or "
        "_CARGO_AND_NODE_LANES"
    )


@pytest.mark.parametrize("task", ["host:cpu-counts", "host:runner-speed"])
def test_a_host_report_runs_its_invoke_task_with_no_depends(mise, task):
    namespaced = task.replace(":", ".", 1)

    assert mise["tasks"][task]["run"] == f"invoke {namespaced}"
    assert "depends" not in mise["tasks"][task]
