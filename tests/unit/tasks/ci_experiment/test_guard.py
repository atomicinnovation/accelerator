import copy
import dataclasses
import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.guard import (
    GATE_JOB_ID,
    GuardFinding,
    GuardRule,
    GuardViolatedError,
    experiment_workflows,
    guard_findings,
    guard_workflows,
    is_experiment_workflow,
)
from tasks.ci_experiment.refusals import ChangeRequiredError
from tasks.ci_experiment.workflow import CHECKOUT_ACTION, MISE_ACTION, Workflow
from tests.unit.tasks.ci_experiment_trigger_shapes import (
    EVERY_TRIGGER_SHAPE,
    workflow_with_triggers,
)
from tests.unit.tasks.cpu_count_report_rules import is_ci_experiment_workflow

REPO_ROOT = Path(__file__).resolve().parents[4]
FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-experiment"
BRANCH = ExperimentBranch("aa-check", Arm.BASELINE, 1)
JOB = "check-build-system"
SHA = "5" * 40

Rule = GuardRule
Document = dict
Mutation = Callable[[Document, Document], None]


def _compliant() -> Document:
    return Workflow.load((FIXTURES / "compliant.yml").read_text()).document


def _pipeline() -> Document:
    return Workflow.load((FIXTURES / "pipeline.yml").read_text()).document


def _rules(document: Document, pipeline: Document | None = None) -> set:
    findings = guard_findings(
        Workflow(document), Workflow(pipeline or _pipeline()), BRANCH
    )
    return {finding.rule for finding in findings}


def _job(document: Document) -> dict:
    return document["jobs"][JOB]


def _gate(document: Document) -> dict:
    return document["jobs"][GATE_JOB_ID]


def _gate_step(document: Document, name: str) -> dict:
    return next(
        step for step in _gate(document)["steps"] if step["name"] == name
    )


def _job_step(document: Document, name: str) -> dict:
    return next(
        step for step in _job(document)["steps"] if step["name"] == name
    )


def _checkout(document: Document) -> dict:
    return _gate_step(document, "Check out the attempt")


def _mise_install(document: Document) -> dict:
    return _gate_step(document, "Install mise")


def _tools_install(document: Document) -> dict:
    return _gate_step(document, "Install the gate's tools")


def _run_gate(document: Document) -> dict:
    return _gate_step(document, "Run the experiment gate")


def _mise(document: Document) -> dict:
    return _job_step(document, "Install dependencies")


def _job_checkout(document: Document) -> dict:
    return _job_step(document, "Checkout code")


def _rust_cache(document: Document) -> dict:
    return _job_step(document, "Cache cargo build")


def _vendored_trees(document: Document) -> dict:
    return _job_step(document, "Cache the vendored trees")


def _add_step(step: dict) -> Mutation:
    return lambda document, _: _job(document)["steps"].append(step)


def _set(target: Callable[[Document], dict], key: str, value) -> Mutation:
    def mutate(document: Document, _: Document) -> None:
        target(document)[key] = value

    return mutate


def _set_input(target: Callable[[Document], dict], key: str, value) -> Mutation:
    def mutate(document: Document, _: Document) -> None:
        target(document).setdefault("with", {})[key] = value

    return mutate


def _drop_input(target: Callable[[Document], dict], key: str) -> Mutation:
    def mutate(document: Document, _: Document) -> None:
        del target(document)["with"][key]

    return mutate


def _both(*mutations: Mutation) -> Mutation:
    def mutate(document: Document, pipeline: Document) -> None:
        for mutation in mutations:
            mutation(document, pipeline)

    return mutate


def _job_permission(scope: str, level: str = "write") -> Mutation:
    return lambda document, _: _job(document)["permissions"].update(
        {scope: level}
    )


def _job_env(value: str) -> Mutation:
    return lambda document, _: (
        _job(document).setdefault("env", {}).update({"VALUE": value})
    )


def _copy_prerelease(document: Document, pipeline: Document) -> None:
    document["jobs"]["prerelease"] = copy.deepcopy(
        pipeline["jobs"]["prerelease"]
    )


def _no_permissions_anywhere(document: Document, _: Document) -> None:
    del document["permissions"]
    del _job(document)["permissions"]


def _drop_gate(document: Document, _: Document) -> None:
    del document["jobs"][GATE_JOB_ID]


def _drop_needs(document: Document, _: Document) -> None:
    del _job(document)["needs"]


def _triggers(value) -> Mutation:
    return _set(lambda document: document, "on", value)


def _add_trigger(event: str, value) -> Mutation:
    return lambda document, _: document["on"].update({event: value})


def _add_gate_step(document: Document, _: Document) -> None:
    _gate(document)["steps"].append({"run": "echo extra"})


def _or_true(document: Document, _: Document) -> None:
    _run_gate(document)["run"] += " || true"


def _gate_step_env(document: Document, _: Document) -> None:
    _run_gate(document)["env"]["BASH_ENV"] = "/tmp/env"


def _drop_tools_install(document: Document, _: Document) -> None:
    _gate(document)["steps"].remove(_tools_install(document))


def _tools_install_moved_to(position: int) -> Mutation:
    def mutate(document: Document, _: Document) -> None:
        steps = _gate(document)["steps"]
        tools_install = _tools_install(document)
        steps.remove(tools_install)
        steps.insert(position, tools_install)

    return mutate


def _gate_reads_pull_requests(document: Document, _: Document) -> None:
    _gate(document)["permissions"]["pull-requests"] = "read"


def _uses(target: Callable[[Document], dict], uses: str) -> Mutation:
    return _set(target, "uses", uses)


def _in_pipeline(mutation: Mutation) -> Mutation:
    return lambda document, pipeline: mutation(pipeline, document)


@dataclasses.dataclass(frozen=True)
class Breakage:
    name: str
    mutate: Mutation
    rules: frozenset[GuardRule]


def _breakage(name: str, mutate: Mutation, *rules: GuardRule) -> Breakage:
    return Breakage(name, mutate, frozenset(rules))


GUARD_BREAKAGES = [
    _breakage("contents write", _job_permission("contents"), Rule.RELEASES),
    _breakage("packages write", _job_permission("packages"), Rule.RELEASES),
    _breakage("id-token write", _job_permission("id-token"), Rule.RELEASES),
    _breakage(
        "attestations write",
        _job_permission("attestations"),
        Rule.RELEASES,
    ),
    _breakage(
        "gh release create",
        _add_step({"run": "gh release create v1.0.0 dist/*"}),
        Rule.RELEASES,
    ),
    _breakage(
        "git tag",
        _add_step({"run": "git tag -a v1.0.0 -m release"}),
        Rule.RELEASES,
    ),
    _breakage(
        "git push",
        _add_step({"run": "git push origin HEAD:main"}),
        Rule.RELEASES,
    ),
    _breakage(
        "release signing task",
        _add_step({"run": "mise run release:sign"}),
        Rule.RELEASES,
    ),
    _breakage(
        "copied prerelease job",
        _copy_prerelease,
        Rule.RELEASES,
        Rule.DECLARES_AN_ENVIRONMENT,
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "needs a publishing-chain job",
        _set(_job, "needs", [GATE_JOB_ID, "approve-release"]),
        Rule.RELEASES,
    ),
    _breakage(
        "environment by name",
        _set(_job, "environment", "staging"),
        Rule.DECLARES_AN_ENVIRONMENT,
    ),
    _breakage(
        "environment as a mapping",
        _set(_job, "environment", {"name": "staging", "url": "https://x"}),
        Rule.DECLARES_AN_ENVIRONMENT,
    ),
    _breakage(
        "secret in workflow env",
        _set(lambda document: document, "env", {"V": "${{ secrets.OTHER }}"}),
        Rule.REFERENCES_A_SECRET,
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "secret in job env",
        _job_env("${{ secrets.OTHER }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret in a step's with",
        _set_input(_mise, "github_token", "${{ secrets.OTHER }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret in a job's if",
        _set(_job, "if", "secrets.OTHER != ''"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret in a run line",
        _add_step({"run": 'echo "${{ secrets.OTHER }}"'}),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret by index",
        _job_env("${{ secrets['X'] }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret by matrix index",
        _job_env("${{ secrets[matrix.name] }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "every secret as JSON",
        _job_env("${{ toJSON(secrets) }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret in upper case",
        _job_env("${{ SECRETS.OTHER }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret after a closing brace inside a string literal",
        _job_env("${{ format('}}{0}', secrets.OTHER) }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "secret in a value's second expression",
        _job_env("${{ github.sha }}-${{ Secrets.OTHER }}"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "inherited secrets",
        _set(_job, "secrets", "inherit"),
        Rule.REFERENCES_A_SECRET,
    ),
    _breakage(
        "actions write",
        _job_permission("actions"),
        Rule.CAN_WRITE_OTHER_CACHES,
    ),
    _breakage(
        "repository default permissions",
        _no_permissions_anywhere,
        Rule.CAN_WRITE_OTHER_CACHES,
    ),
    _breakage(
        "pages write",
        _job_permission("pages"),
        Rule.GRANTS_UNNEEDED_WRITE,
    ),
    _breakage(
        "pull-requests write",
        _job_permission("pull-requests"),
        Rule.GRANTS_UNNEEDED_WRITE,
    ),
    _breakage(
        "write-all on a job",
        _set(_job, "permissions", "write-all"),
        Rule.RELEASES,
        Rule.CAN_WRITE_OTHER_CACHES,
        Rule.GRANTS_UNNEEDED_WRITE,
    ),
    _breakage(
        "write-all on the workflow",
        _set(lambda document: document, "permissions", "write-all"),
        Rule.RELEASES,
        Rule.CAN_WRITE_OTHER_CACHES,
        Rule.GRANTS_UNNEEDED_WRITE,
    ),
    _breakage(
        "saving rust-cache",
        _drop_input(_rust_cache, "save-if"),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "rust-cache saving under another prefix",
        _both(
            _drop_input(_rust_cache, "save-if"),
            _set_input(_rust_cache, "prefix-key", "v0-rust"),
        ),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "saving mise-action by its prefix",
        _drop_input(_mise, "cache_save"),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "saving mise-action by its key",
        _both(
            _drop_input(_mise, "cache_save"),
            _set_input(_mise, "cache_key_prefix", "ci-experiment-aa-mise"),
            _set_input(_mise, "cache_key", "mise-everything"),
        ),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "saving actions/cache",
        _uses(_vendored_trees, "actions/cache@" + SHA),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "actions/cache/save",
        _uses(_vendored_trees, "actions/cache/save@" + SHA),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "saving under a key that starts with an expression",
        _both(
            _uses(_vendored_trees, "actions/cache/save@" + SHA),
            _set_input(
                _vendored_trees, "key", "${{ runner.os }}-ci-experiment-x"
            ),
        ),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "unlisted caching action",
        _add_step({"uses": "mozilla-actions/sccache-action@" + SHA}),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "unlisted caching action told not to save",
        _add_step(
            {
                "uses": "mozilla-actions/sccache-action@" + SHA,
                "with": {"cache": False, "save-if": False},
            }
        ),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "setup-node caching npm",
        _add_step(
            {"uses": "actions/setup-node@" + SHA, "with": {"cache": "npm"}}
        ),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "setup-go caching by default",
        _add_step({"uses": "actions/setup-go@" + SHA}),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "unrecognised action given a cache input",
        _add_step({"uses": "example/build@" + SHA, "with": {"cache-key": "x"}}),
        Rule.SAVES_OUTSIDE_THE_PREFIX,
    ),
    _breakage(
        "pull_request trigger",
        _add_trigger("pull_request", None),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage(
        "workflow_dispatch trigger",
        _add_trigger("workflow_dispatch", None),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage(
        "schedule trigger",
        _add_trigger("schedule", [{"cron": "0 0 * * *"}]),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage(
        "push with no branch filter",
        _triggers("push"),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage(
        "push to main as well",
        _triggers({"push": {"branches": ["ci-experiment/**", "main"]}}),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage(
        "create trigger",
        _add_trigger("create", None),
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
    ),
    _breakage("no gate job", _drop_gate, Rule.BYPASSES_THE_GATE),
    _breakage(
        "a job that does not need the gate",
        _drop_needs,
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a job needing another job by string",
        _set(_job, "needs", "other"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a job needing other jobs by list",
        _set(_job, "needs", ["other"]),
        Rule.BYPASSES_THE_GATE,
    ),
    *(
        _breakage(
            f"a job starting {condition}",
            _set(_job, "if", condition),
            Rule.BYPASSES_THE_GATE,
        )
        for condition in [
            "always()",
            "${{ always() }}",
            "failure()",
            "!cancelled()",
            "success() || failure()",
            "success()",
            "!success()",
            "${{ !success() }}",
            "success() || true",
            "Always()",
            "SUCCESS() || true",
            "github.event_name == 'push' && Cancelled()",
        ]
    ),
    _breakage(
        "a job calling a local reusable workflow",
        _set(_job, "uses", "./.github/workflows/other.yml"),
        Rule.RUNS_CODE_IT_CANNOT_SEE,
    ),
    _breakage(
        "a job calling another repository's reusable workflow",
        _set(_job, "uses", "someone/repo/.github/workflows/x.yml@" + SHA),
        Rule.RUNS_CODE_IT_CANNOT_SEE,
    ),
    _breakage(
        "a step using a local action",
        _add_step({"uses": "./.github/actions/build"}),
        Rule.RUNS_CODE_IT_CANNOT_SEE,
    ),
    _breakage(
        "continue-on-error on the gate step",
        _set(_run_gate, "continue-on-error", value=True),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a condition on the gate step",
        _set(_run_gate, "if", "false"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage("the gate run || true", _or_true, Rule.BYPASSES_THE_GATE),
    _breakage(
        "a shell override on the gate step",
        _set(_run_gate, "shell", "python {0}"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage("env on the gate step", _gate_step_env, Rule.BYPASSES_THE_GATE),
    _breakage(
        "an extra step in the gate job",
        _add_gate_step,
        Rule.BYPASSES_THE_GATE,
    ),
    *(
        _breakage(
            f"the gate job's {key} changed",
            _set(_gate, key, value),
            Rule.BYPASSES_THE_GATE,
        )
        for key, value in [
            ("runs-on", "self-hosted"),
            ("timeout-minutes", 600),
            ("env", {"BASH_ENV": "/tmp/env"}),
            ("defaults", {"run": {"shell": "python {0}"}}),
            ("container", "node:22"),
            ("services", {"db": {"image": "postgres"}}),
            ("continue-on-error", True),
            ("if", "false"),
        ]
    ),
    _breakage(
        "the gate job reading pull requests",
        _gate_reads_pull_requests,
        Rule.BYPASSES_THE_GATE,
    ),
    *(
        _breakage(
            f"the gate checkout's {key} changed",
            _set_input(_checkout, key, value),
            Rule.BYPASSES_THE_GATE,
        )
        for key, value in [
            ("ref", "main"),
            ("repository", "someone/fork"),
            ("persist-credentials", True),
        ]
    ),
    *(
        _breakage(
            f"the gate mise install's {key} changed",
            _set_input(_mise_install, key, value),
            Rule.BYPASSES_THE_GATE,
        )
        for key, value in [
            ("working_directory", "."),
            ("mise_toml", '[tools]\npython = "3.12"\n'),
            ("install", True),
            ("env", True),
        ]
    ),
    *(
        _breakage(
            f"the gate tools install's {key} changed",
            _set(_tools_install, key, value),
            Rule.BYPASSES_THE_GATE,
        )
        for key, value in [
            ("working-directory", "."),
            ("run", "mise install"),
            ("env", {"MISE_TRUSTED_CONFIG_PATHS": "."}),
            ("continue-on-error", True),
        ]
    ),
    _breakage(
        "the gate tools install's env dropped",
        lambda document, _: _tools_install(document).pop("env"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "the gate tools install removed",
        _drop_tools_install,
        Rule.BYPASSES_THE_GATE,
    ),
    *(
        _breakage(
            f"the gate tools install moved to step {position}",
            _tools_install_moved_to(position),
            Rule.BYPASSES_THE_GATE,
        )
        for position in (3, 6)
    ),
    _breakage(
        "the gate step's working-directory changed",
        _set(_run_gate, "working-directory", "."),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "workflow env",
        _set(lambda document: document, "env", {"BASH_ENV": "/tmp/env"}),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "workflow run defaults",
        _set(
            lambda document: document,
            "defaults",
            {"run": {"shell": "python {0}"}},
        ),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a checkout pinned to a tag",
        _uses(_checkout, "actions/checkout@v4"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "another action at the checkout's position",
        _uses(_checkout, "someone/checkout@" + SHA),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "another action at the mise install's position",
        _uses(_mise_install, "someone/mise-action@" + SHA),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a checkout at another full SHA",
        _uses(_checkout, f"{CHECKOUT_ACTION}@{SHA}"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "a mise install at another full SHA",
        _uses(_mise_install, f"{MISE_ACTION}@{SHA}"),
        Rule.BYPASSES_THE_GATE,
    ),
    _breakage(
        "gate actions moved with the pipeline's to another full SHA",
        _both(
            _uses(_checkout, f"{CHECKOUT_ACTION}@{SHA}"),
            _uses(_mise_install, f"{MISE_ACTION}@{SHA}"),
            _in_pipeline(_uses(_job_checkout, f"{CHECKOUT_ACTION}@{SHA}")),
            _in_pipeline(_uses(_mise, f"{MISE_ACTION}@{SHA}")),
        ),
        Rule.BYPASSES_THE_GATE,
    ),
]

COMPLIANT_VARIANTS = [
    _breakage(
        "only the job token",
        _job_env("${{ secrets.GITHUB_TOKEN }}"),
    ),
    _breakage(
        "only the job token, in any case",
        _job_env("${{ SECRETS.github_token }}"),
    ),
    _breakage(
        "the word secrets outside any expression",
        _add_step({"name": "Scan for secrets", "run": "echo no secrets"}),
    ),
    _breakage(
        "rust-cache saving under the experiments' prefix",
        _both(
            _drop_input(_rust_cache, "save-if"),
            _set_input(
                _rust_cache, "prefix-key", "ci-experiment-aa-check-baseline-v0"
            ),
        ),
    ),
    _breakage(
        "mise-action saving under the experiments' prefix",
        _both(
            _drop_input(_mise, "cache_save"),
            _set_input(_mise, "cache_key_prefix", "ci-experiment-aa-mise"),
        ),
    ),
    _breakage(
        "mise-action saving under an experiments' key",
        _both(
            _drop_input(_mise, "cache_save"),
            _set_input(_mise, "cache_key", "ci-experiment-aa-mise"),
        ),
    ),
    _breakage(
        "mise-action with caching off",
        _both(
            _drop_input(_mise, "cache_save"),
            _set_input(_mise, "cache", value=False),
        ),
    ),
    _breakage(
        "actions/cache saving under the experiments' prefix",
        _both(
            _uses(_vendored_trees, "actions/cache@" + SHA),
            _set_input(_vendored_trees, "key", "ci-experiment-aa-vendor"),
        ),
    ),
    _breakage(
        "actions/cache/save under the experiments' prefix",
        _both(
            _uses(_vendored_trees, "actions/cache/save@" + SHA),
            _set_input(_vendored_trees, "key", "ci-experiment-aa-vendor"),
        ),
    ),
    _breakage(
        "setup-go with caching off",
        _add_step(
            {"uses": "actions/setup-go@" + SHA, "with": {"cache": False}}
        ),
    ),
    *(
        _breakage(
            f"an unrecognised action given cache-key {value!r}",
            _add_step(
                {"uses": "example/build@" + SHA, "with": {"cache-key": value}}
            ),
        )
        for value in [False, "false", ""]
    ),
    _breakage(
        "a job that needs the gate by list", _set(_job, "needs", [GATE_JOB_ID])
    ),
    _breakage(
        "a job starting on a condition naming no status function",
        _set(_job, "if", "github.event_name == 'push'"),
    ),
    _breakage(
        "pushes filtered by a single experiment pattern",
        _triggers({"push": {"branches": "ci-experiment/**"}}),
    ),
]


def test_the_compliant_workflow_breaks_no_rule():
    assert _rules(_compliant()) == set()


@pytest.mark.parametrize(
    "breakage", GUARD_BREAKAGES, ids=[b.name for b in GUARD_BREAKAGES]
)
def test_each_breakage_reports_exactly_its_rules(breakage):
    document = _compliant()
    pipeline = _pipeline()

    breakage.mutate(document, pipeline)

    assert _rules(document, pipeline) == breakage.rules


@pytest.mark.parametrize(
    "variant", COMPLIANT_VARIANTS, ids=[v.name for v in COMPLIANT_VARIANTS]
)
def test_each_compliant_variant_breaks_no_rule(variant):
    document = _compliant()
    pipeline = _pipeline()

    variant.mutate(document, pipeline)

    assert _rules(document, pipeline) == set()


def test_every_rule_has_a_breakage():
    covered = {rule for breakage in GUARD_BREAKAGES for rule in breakage.rules}

    assert covered == set(GuardRule) - {GuardRule.CANNOT_BE_READ}


def test_a_gate_named_for_another_attempt_bypasses_the_gate():
    findings = guard_findings(
        Workflow(_compliant()),
        Workflow(_pipeline()),
        ExperimentBranch("aa-check", Arm.BASELINE, 2),
    )

    assert {finding.rule for finding in findings} == {Rule.BYPASSES_THE_GATE}


def test_a_secret_added_to_the_pipeline_is_caught_with_no_guard_change():
    pipeline = _pipeline()
    pipeline["jobs"][JOB]["env"] = {"KEY": "${{ secrets.DEPLOY_KEY }}"}
    document = _compliant()
    _job(document)["env"] = {"KEY": "${{ secrets.DEPLOY_KEY }}"}

    assert _rules(document, pipeline) == {Rule.REFERENCES_A_SECRET}


def test_an_environment_added_to_the_pipeline_is_caught_with_no_change():
    pipeline = _pipeline()
    pipeline["jobs"][JOB]["environment"] = "staging"
    document = _compliant()
    _job(document)["environment"] = "staging"

    assert _rules(document, pipeline) == {Rule.DECLARES_AN_ENVIRONMENT}


def test_a_finding_says_where_it_was_found():
    document = _compliant()
    _job(document)["environment"] = "staging"

    (finding,) = guard_findings(
        Workflow(document), Workflow(_pipeline()), BRANCH
    )

    assert JOB in finding.where
    assert "staging" in finding.where


@pytest.fixture
def workflows(tmp_path: Path) -> Path:
    directory = tmp_path / "workflows"
    directory.mkdir()
    shutil.copy(FIXTURES / "pipeline.yml", directory / "main.yml")
    return directory


def _write(directory: Path, name: str, text: str) -> None:
    (directory / name).write_text(text)


def test_workflows_triggered_by_the_attempt_branch_are_experiment_workflows(
    tmp_path,
):
    directory = tmp_path / "workflows"
    directory.mkdir()
    shutil.copy(REPO_ROOT / ".github/workflows/main.yml", directory)
    shutil.copy(FIXTURES / "compliant.yml", directory / "anything.yml")
    _write(directory, "every-push.yaml", "on: push\njobs: {}\n")
    _write(directory, "creation.yml", "on: [create]\njobs: {}\n")
    _write(
        directory,
        "single-pattern.yml",
        "on:\n  push:\n    branches: ci-experiment/**\njobs: {}\n",
    )
    _write(directory, "pull-requests.yml", "on: pull_request\njobs: {}\n")
    _write(
        directory,
        "named-pattern.yml",
        "on:\n  pull_request:\n    branches: [ci-experiment/other/**]\n"
        "jobs: {}\n",
    )

    names = {path.name for path, _ in experiment_workflows(directory, BRANCH)}

    assert names == {
        "anything.yml",
        "every-push.yaml",
        "creation.yml",
        "single-pattern.yml",
        "named-pattern.yml",
    }


def test_a_compliant_workflows_directory_has_no_findings(workflows):
    shutil.copy(FIXTURES / "compliant.yml", workflows / "ci-experiment.yml")

    assert guard_workflows(workflows, BRANCH) == []


def test_a_directory_finding_names_the_workflow_file(workflows):
    _write(workflows, "rogue.yml", "on: push\njobs: {}\n")

    findings = guard_workflows(workflows, BRANCH)

    assert {finding.rule for finding in findings} == {
        Rule.TRIGGERS_BEYOND_EXPERIMENT_PUSHES,
        Rule.BYPASSES_THE_GATE,
    }
    assert all("rogue.yml" in finding.where for finding in findings)


@pytest.mark.parametrize(
    "text",
    [
        "jobs: [\n",
        "- not a mapping\n",
        "on: 5\njobs: {}\n",
        "on: push\njobs: [build]\n",
    ],
)
def test_a_workflow_that_cannot_be_read_is_a_finding_naming_it(workflows, text):
    _write(workflows, "broken.yml", text)

    (finding,) = guard_workflows(workflows, BRANCH)

    assert finding.rule == Rule.CANNOT_BE_READ
    assert "broken.yml" in finding.where


def test_an_unreadable_pipeline_is_a_finding_naming_it(workflows):
    shutil.copy(FIXTURES / "compliant.yml", workflows / "ci-experiment.yml")
    _write(workflows, "main.yml", "jobs: [\n")

    findings = guard_workflows(workflows, BRANCH)

    assert [finding.rule for finding in findings] == [Rule.CANNOT_BE_READ]
    assert "main.yml" in findings[0].where


def test_a_violated_guard_gives_one_reason_and_line_per_finding():
    findings = [
        GuardFinding(Rule.RELEASES, "check-cli: grants contents: write"),
        GuardFinding(Rule.BYPASSES_THE_GATE, "the workflow: has no gate"),
    ]

    refusal = GuardViolatedError(findings)

    assert isinstance(refusal, ChangeRequiredError)
    assert refusal.reasons == [
        (Rule.RELEASES, "check-cli: grants contents: write"),
        (Rule.BYPASSES_THE_GATE, "the workflow: has no gate"),
    ]
    assert str(refusal).splitlines() == [
        f"{Rule.RELEASES}: check-cli: grants contents: write",
        f"{Rule.BYPASSES_THE_GATE}: the workflow: has no gate",
    ]


@pytest.mark.parametrize("shape", EVERY_TRIGGER_SHAPE)
def test_every_workflow_held_to_the_cpu_count_report_is_guarded(shape):
    held = workflow_with_triggers(shape)

    if is_ci_experiment_workflow(held):
        assert is_experiment_workflow(
            Workflow.load(yaml.safe_dump(held)), BRANCH
        )
