import copy
from collections.abc import Callable
from pathlib import Path

import pytest

from tasks.ci_experiment.branches import Arm, ExperimentBranch
from tasks.ci_experiment.design import CachePolicy, ExperimentDesign
from tasks.ci_experiment.gate_job import GATE_JOB_ID, VERIFIED_MISE_ACTION_REF
from tasks.ci_experiment.generator import (
    experiment_workflow,
    oses_of,
    supported_job_ids,
)
from tasks.ci_experiment.job_token import (
    JOB_TOKEN,
    MAIN_ONLY_JOB_TOKEN,
    MISE_TOKEN_VARIABLE,
    WITHDRAWAL_STEP_NAME,
    job_token_withdrawal,
    withdraws_the_exported_job_token,
)
from tasks.ci_experiment.run_plan import RepetitionRange
from tasks.ci_experiment.workflow import MISE_ACTION, Step, Workflow
from tasks.shared.paths import REPO_ROOT
from tasks.shared.yaml_documents import load_yaml
from tests.unit.tasks.job_token_rules import (
    OFF_MAIN_AFTER_A_FAILED_INSTALL,
    OFF_MAIN_AFTER_AN_INSTALL,
    ON_MAIN_AFTER_A_FAILED_INSTALL,
    ON_MAIN_AFTER_AN_INSTALL,
    TOKEN_EXPORTS_AUDITED_AT,
    TOKEN_EXPORTS_AUDITED_WITH_MISE,
    Finding,
    Reach,
    Rule,
    job_token_findings,
    mise_configs_re_exporting_the_job_token,
)
from tests.unit.tasks.workflow_model import (
    MISE_ACTION_USES_PREFIX,
    index_of_step_using,
    workflow_paths,
)

WORKFLOWS = REPO_ROOT / ".github/workflows"
MAIN_WORKFLOW = WORKFLOWS / "main.yml"
PIN_GUARD_WORKFLOW = WORKFLOWS / "runtime-pin-guard.yml"
HELD_WORKFLOWS = workflow_paths(WORKFLOWS)
INSTALL = "Install dependencies"
REPORT = "Report the runner's CPU counts"
PROBE = "Probe the runner's speed"
WITHDRAWAL = WITHDRAWAL_STEP_NAME
GATE_MISE = "Install mise"
GATE_TOOLS = "Install the gate's tools"
GATE = "Run the experiment gate"
CHECKOUT = "Checkout code"
GATE_CHECKOUT = "Check out the attempt"

type Document = dict
type Steps = list[dict]
type Mutation = Callable[[Document], None]


def _load(path: Path) -> Document:
    return load_yaml(path.read_text())


def _is_mise_action(step: dict) -> bool:
    return Step(step).action == MISE_ACTION


def _compliant(document: Document) -> Document:
    compliant = copy.deepcopy(document)
    for job in compliant["jobs"].values():
        steps = job.get("steps") or []
        for index in reversed(range(len(steps))):
            if not _is_mise_action(steps[index]):
                continue
            steps[index].setdefault("with", {})["github_token"] = JOB_TOKEN
            following = steps[index + 1] if index + 1 < len(steps) else None
            if following is None or not withdraws_the_exported_job_token(
                Step(following)
            ):
                steps.insert(index + 1, job_token_withdrawal())
    return compliant


def _steps(document: Document, job: str) -> Steps:
    return document["jobs"][job]["steps"]


def _index_named(document: Document, job: str, name: str) -> int:
    return next(
        index
        for index, step in enumerate(_steps(document, job))
        if step.get("name") == name
    )


def _step_named(document: Document, job: str, name: str) -> dict:
    return _steps(document, job)[_index_named(document, job, name)]


def _install(document: Document, job: str) -> dict:
    return next(step for step in _steps(document, job) if _is_mise_action(step))


def _withdrawal(document: Document, job: str) -> dict:
    return _step_named(document, job, WITHDRAWAL)


def _insert_after(document: Document, job: str, name: str, step: dict) -> None:
    _steps(document, job).insert(_index_named(document, job, name) + 1, step)


def _drop_the_withdrawal(document: Document, job: str) -> None:
    _steps(document, job).pop(_index_named(document, job, WITHDRAWAL))


def _probe_design(
    job: str, runner_os: str, policy: CachePolicy
) -> ExperimentDesign:
    return ExperimentDesign(
        branch=ExperimentBranch("probe", Arm.BASELINE, 1),
        job_id=job,
        oses=(runner_os,),
        repetitions=RepetitionRange(1, 5),
        max_parallel=1,
        timeout_minutes=None,
        cache_policy=policy,
    )


def _generated_designs() -> list[ExperimentDesign]:
    main = Workflow.load(MAIN_WORKFLOW.read_text())
    return [
        _probe_design(job, runner_os, policy)
        for job in supported_job_ids(main)
        for runner_os in oses_of(main.jobs[job])
        for policy in CachePolicy
    ]


def _generated_check_cli() -> Document:
    main = Workflow.load(MAIN_WORKFLOW.read_text())
    design = _probe_design(
        "check-cli", "ubuntu-latest", CachePolicy.RESTORE_ONLY
    )
    return copy.deepcopy(experiment_workflow(main, design).document)


def _gate_step(document: Document, name: str) -> dict:
    return _step_named(document, GATE_JOB_ID, name)


def _audited_mise_action() -> dict:
    return {
        "name": INSTALL,
        "uses": f"{MISE_ACTION}@{TOKEN_EXPORTS_AUDITED_AT}",
        "with": {
            "github_token": JOB_TOKEN,
            "version": next(iter(TOKEN_EXPORTS_AUDITED_WITH_MISE)),
        },
    }


def _a_workflow_of(*steps: dict) -> Document:
    return {"on": "push", "jobs": {"build": {"steps": list(steps)}}}


def _a_step(name: str) -> dict:
    return {"name": name, "run": "true"}


@pytest.fixture
def compliant_main() -> Document:
    return _compliant_main()


def test_the_job_token_audit_follows_the_verified_mise_action_ref():
    assert TOKEN_EXPORTS_AUDITED_AT == VERIFIED_MISE_ACTION_REF, (
        f"{MISE_ACTION} moved to {VERIFIED_MISE_ACTION_REF}: re-read the "
        "variables it exports to $GITHUB_ENV for the job token before moving "
        "TOKEN_EXPORTS_AUDITED_AT"
    )


def _compliant_main() -> Document:
    return _compliant(_load(MAIN_WORKFLOW))


def _compliant_pin_guard() -> Document:
    return _compliant(_load(PIN_GUARD_WORKFLOW))


def _compliant_generated() -> Document:
    compliant = _compliant(_generated_check_cli())
    _gate_step(compliant, GATE_TOOLS)["env"][MISE_TOKEN_VARIABLE] = JOB_TOKEN
    return compliant


@pytest.mark.parametrize(
    "compliant_base",
    [_compliant_main, _compliant_pin_guard, _compliant_generated],
    ids=["main", "pin-guard", "generated"],
)
def test_the_compliant_base_has_no_findings(compliant_base):
    assert job_token_findings(compliant_base()) == []


@pytest.mark.parametrize(
    "path",
    HELD_WORKFLOWS,
    ids=lambda path: path.name,
)
def test_every_held_workflow_hands_mise_the_job_token_and_withdraws_it_off_main(
    path,
):
    assert job_token_findings(_load(path)) == []


def test_every_workflow_file_is_held():
    held = {path.name for path in HELD_WORKFLOWS}

    assert {MAIN_WORKFLOW.name, PIN_GUARD_WORKFLOW.name} <= held


_EVERY_RUN = (
    OFF_MAIN_AFTER_AN_INSTALL,
    OFF_MAIN_AFTER_A_FAILED_INSTALL,
    ON_MAIN_AFTER_AN_INSTALL,
    ON_MAIN_AFTER_A_FAILED_INSTALL,
)
_CANONICAL = "always() && github.ref != 'refs/heads/main'"


@pytest.mark.parametrize(
    ("condition", "reached"),
    [
        pytest.param(
            None,
            (Reach.RUNS, Reach.SKIPPED, Reach.RUNS, Reach.SKIPPED),
            id="no-condition",
        ),
        pytest.param(
            "always()",
            (Reach.RUNS, Reach.RUNS, Reach.RUNS, Reach.RUNS),
            id="always",
        ),
        pytest.param(
            _CANONICAL,
            (Reach.RUNS, Reach.RUNS, Reach.SKIPPED, Reach.SKIPPED),
            id="off-main-always",
        ),
        pytest.param(
            f"${{{{ {_CANONICAL} }}}}",
            (Reach.RUNS, Reach.RUNS, Reach.SKIPPED, Reach.SKIPPED),
            id="off-main-always-wrapped",
        ),
        pytest.param(
            "failure()",
            (Reach.SKIPPED, Reach.RUNS, Reach.SKIPPED, Reach.RUNS),
            id="failure",
        ),
        pytest.param(
            "Always()",
            (Reach.RUNS, Reach.RUNS, Reach.RUNS, Reach.RUNS),
            id="always-capitalised",
        ),
        pytest.param(
            "failure( )",
            (Reach.SKIPPED, Reach.RUNS, Reach.SKIPPED, Reach.RUNS),
            id="failure-with-a-space-inside",
        ),
        pytest.param(
            "ALWAYS() && github.ref != 'refs/heads/main'",
            (Reach.RUNS, Reach.RUNS, Reach.SKIPPED, Reach.SKIPPED),
            id="off-main-always-in-capitals",
        ),
        pytest.param(
            "cancelled()",
            (Reach.SKIPPED, Reach.MAY_RUN, Reach.SKIPPED, Reach.MAY_RUN),
            id="cancelled",
        ),
        pytest.param(
            "github.ref == 'refs/heads/main'",
            (Reach.SKIPPED, Reach.SKIPPED, Reach.RUNS, Reach.SKIPPED),
            id="on-main",
        ),
        pytest.param(
            "always() || github.ref == 'refs/heads/main'",
            (Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN),
            id="a-disjunction",
        ),
        pytest.param(
            "!cancelled()",
            (Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN),
            id="a-negation",
        ),
        pytest.param(
            "always() && runner.os == 'Linux'",
            (Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN, Reach.MAY_RUN),
            id="an-unknown-term",
        ),
    ],
)
def test_a_run_values_each_condition_form(condition, reached):
    step = Step(
        {"run": "true", **({} if condition is None else {"if": condition})}
    )

    assert tuple(run.reaches(step) for run in _EVERY_RUN) == reached


def _handed_an_empty_token(document: Document) -> None:
    _install(document, "test-e2e")["with"]["github_token"] = ""


def _handed_the_token_on_main_only(document: Document) -> None:
    _install(document, "check-cli")["with"]["github_token"] = (
        MAIN_ONLY_JOB_TOKEN
    )


def _handed_the_token_on_main_only_and_not_withdrawn(
    document: Document,
) -> None:
    _handed_the_token_on_main_only(document)
    _drop_the_withdrawal(document, "check-cli")


def _without_the_token_input(document: Document) -> None:
    del _install(document, "check-cli")["with"]["github_token"]


def _at_another_ref(document: Document) -> None:
    _install(document, "check-cli")["uses"] = f"{MISE_ACTION}@v3"


def _with_another_mise(document: Document) -> None:
    _install(document, "check-cli")["with"]["version"] = "2026.11.1"


def _an_action_handed_the_token(document: Document) -> None:
    _insert_after(
        document,
        "check-cli",
        WITHDRAWAL,
        {
            "name": "Use the token",
            "uses": "actions/github-script@v7",
            "env": {"MISE_GITHUB_TOKEN": JOB_TOKEN},
        },
    )


def _no_withdrawal(document: Document) -> None:
    _drop_the_withdrawal(document, "check-cli")


def _a_step_before_the_withdrawal(document: Document) -> None:
    _insert_after(document, "check-cli", INSTALL, _a_step("Set up the runner"))


def _a_withdrawal_skipped_after_a_failed_install(document: Document) -> None:
    _withdrawal(document, "check-cli")["if"] = "github.ref != 'refs/heads/main'"
    _insert_after(
        document,
        "check-cli",
        WITHDRAWAL,
        {**_a_step("Print the annotations early"), "if": "always()"},
    )


def _a_withdrawal_without_its_own_blank(document: Document) -> None:
    del _withdrawal(document, "check-cli")["env"]


def _a_withdrawal_writing_a_value(document: Document) -> None:
    _withdrawal(document, "check-cli")["run"] = (
        'echo MISE_GITHUB_TOKEN=leaked >> "$GITHUB_ENV"'
    )


def _a_withdrawal_only_after_a_failure(document: Document) -> None:
    _withdrawal(document, "check-cli")["if"] = (
        "failure() && github.ref != 'refs/heads/main'"
    )


def _a_withdrawal_that_may_not_run(document: Document) -> None:
    _withdrawal(document, "check-cli")["if"] = (
        "always() && github.ref != 'refs/heads/main' && runner.os == 'Linux'"
    )


def _a_later_step_re_exporting_the_token(document: Document) -> None:
    _insert_after(
        document,
        "check-cli",
        REPORT,
        {
            "name": "Re-export",
            "env": {"T": JOB_TOKEN},
            "run": 'echo MISE_GITHUB_TOKEN=$T >> "${GITHUB_ENV}"',
        },
    )


def _a_later_step_re_exporting_the_token_through_tee(
    document: Document,
) -> None:
    _insert_after(
        document,
        "check-cli",
        REPORT,
        {
            "name": "Re-export through tee",
            "env": {"T": JOB_TOKEN},
            "run": 'echo MISE_GITHUB_TOKEN=$T | tee -a "$GITHUB_ENV"',
        },
    )


def _a_step_re_reading_the_copy(document: Document) -> None:
    _insert_after(
        document,
        "check-cli",
        INSTALL,
        {
            "name": "Re-read the copy",
            "env": {"MISE_GITHUB_TOKEN": "${{ env.MISE_GITHUB_TOKEN }}"},
            "run": "true",
        },
    )


def _the_workflow_carrying_the_token(document: Document) -> None:
    document["env"] = {"MISE_GITHUB_TOKEN": JOB_TOKEN}


def _a_withdrawal_that_runs_on_main(document: Document) -> None:
    _withdrawal(document, "check-cli")["if"] = "always()"


def _a_withdrawal_on_main_the_reader_cannot_parse(document: Document) -> None:
    _insert_after(
        document,
        "check-cli",
        REPORT,
        {
            "name": "Withdraw through tee",
            "if": "github.ref == 'refs/heads/main'",
            "run": 'echo MISE_GITHUB_TOKEN= | tee -a "$GITHUB_ENV"',
        },
    )


def _checkout_persisting_credentials_as(*, value: object) -> Mutation:
    def mutate(document: Document) -> None:
        _step_named(document, "check-cli", CHECKOUT)["with"][
            "persist-credentials"
        ] = value

    return mutate


def _a_checkout_persisting_credentials_by_default(document: Document) -> None:
    del _step_named(document, "check-cli", CHECKOUT)["with"][
        "persist-credentials"
    ]


def _a_checkout_persisting_credentials_on_main_only(
    document: Document,
) -> None:
    checkout = _step_named(document, "check-cli", CHECKOUT)
    del checkout["with"]["persist-credentials"]
    checkout["if"] = "github.ref == 'refs/heads/main'"


def _a_write_on_main_from_a_variable_that_may_be_empty(
    document: Document,
) -> None:
    _insert_after(
        document,
        "check-cli",
        REPORT,
        {
            "name": "Write the copy from another variable",
            "if": "github.ref == 'refs/heads/main'",
            "run": 'echo MISE_GITHUB_TOKEN=$OTHER >> "$GITHUB_ENV"',
        },
    )


def _jobs_installing_with_mise(document: Document) -> list[str]:
    return [
        name
        for name, job in document["jobs"].items()
        if any(_is_mise_action(step) for step in job.get("steps") or [])
    ]


def _every_mise_job_exposing_its_report() -> list[Finding]:
    return [
        Finding(Rule.JOB_TOKEN_READABLE_OFF_MAIN, job, REPORT)
        for job in _jobs_installing_with_mise(_load(MAIN_WORKFLOW))
    ]


def _one(rule: Rule, job: str, step: str) -> Callable[[], list[Finding]]:
    return lambda: [Finding(rule, job, step)]


_NOT_HANDED = Rule.JOB_TOKEN_NOT_HANDED_TO_MISE
_NOT_AUDITED = Rule.MISE_ACTION_NOT_AUDITED
_READABLE = Rule.JOB_TOKEN_READABLE_OFF_MAIN
_ON_MAIN = Rule.EXPORTED_COPY_WITHDRAWN_ON_MAIN
_IN_GIT_CONFIG = Rule.JOB_TOKEN_LEFT_IN_GIT_CONFIG_OFF_MAIN

MAIN_FIXTURES = [
    pytest.param(
        _handed_an_empty_token,
        _one(_NOT_HANDED, "test-e2e", INSTALL),
        id="main-a-mise-action-handed-an-empty-token",
    ),
    pytest.param(
        _handed_the_token_on_main_only,
        _one(_NOT_HANDED, "check-cli", INSTALL),
        id="main-a-mise-action-handed-the-token-on-main-only",
    ),
    pytest.param(
        _handed_the_token_on_main_only_and_not_withdrawn,
        _one(_NOT_HANDED, "check-cli", INSTALL),
        id="main-a-mise-action-handed-the-token-on-main-only-and-not-withdrawn",
    ),
    pytest.param(
        _without_the_token_input,
        _one(_NOT_HANDED, "check-cli", INSTALL),
        id="main-a-mise-action-without-the-token-input",
    ),
    pytest.param(
        _at_another_ref,
        _one(_NOT_AUDITED, "check-cli", INSTALL),
        id="main-a-mise-action-at-another-ref",
    ),
    pytest.param(
        _with_another_mise,
        _one(_NOT_AUDITED, "check-cli", INSTALL),
        id="main-a-mise-action-with-another-mise",
    ),
    pytest.param(
        _an_action_handed_the_token,
        _one(_READABLE, "check-cli", "Use the token"),
        id="main-an-action-handed-the-token",
    ),
    pytest.param(
        _no_withdrawal,
        _one(_READABLE, "check-cli", REPORT),
        id="main-no-withdrawal",
    ),
    pytest.param(
        _a_step_before_the_withdrawal,
        _one(_READABLE, "check-cli", "Set up the runner"),
        id="main-a-step-before-the-withdrawal",
    ),
    pytest.param(
        _a_withdrawal_skipped_after_a_failed_install,
        _one(_READABLE, "check-cli", "Print the annotations early"),
        id="main-a-withdrawal-skipped-after-a-failed-install",
    ),
    pytest.param(
        _a_withdrawal_without_its_own_blank,
        _one(_READABLE, "check-cli", WITHDRAWAL),
        id="main-a-withdrawal-without-its-own-blank",
    ),
    pytest.param(
        _a_withdrawal_writing_a_value,
        _one(_READABLE, "check-cli", WITHDRAWAL),
        id="main-a-withdrawal-writing-a-value",
    ),
    pytest.param(
        _a_withdrawal_only_after_a_failure,
        _one(_READABLE, "check-cli", REPORT),
        id="main-a-withdrawal-only-after-a-failure",
    ),
    pytest.param(
        _a_withdrawal_that_may_not_run,
        _one(_READABLE, "check-cli", REPORT),
        id="main-a-withdrawal-that-may-not-run",
    ),
    pytest.param(
        _a_later_step_re_exporting_the_token,
        _one(_READABLE, "check-cli", "Re-export"),
        id="main-a-later-step-re-exporting-the-token",
    ),
    pytest.param(
        _a_later_step_re_exporting_the_token_through_tee,
        _one(_READABLE, "check-cli", "Re-export through tee"),
        id="main-a-later-step-re-exporting-the-token-through-tee",
    ),
    pytest.param(
        _a_step_re_reading_the_copy,
        _one(_READABLE, "check-cli", "Re-read the copy"),
        id="main-a-step-re-reading-the-copy",
    ),
    pytest.param(
        _the_workflow_carrying_the_token,
        _every_mise_job_exposing_its_report,
        id="main-the-workflow-carrying-the-token",
    ),
    pytest.param(
        _a_withdrawal_that_runs_on_main,
        _one(_ON_MAIN, "check-cli", WITHDRAWAL),
        id="main-a-withdrawal-that-runs-on-main",
    ),
    pytest.param(
        _a_checkout_persisting_credentials_by_default,
        _one(_IN_GIT_CONFIG, "check-cli", CHECKOUT),
        id="main-a-checkout-persisting-credentials-by-default",
    ),
    pytest.param(
        _checkout_persisting_credentials_as(value=True),
        _one(_IN_GIT_CONFIG, "check-cli", CHECKOUT),
        id="main-a-checkout-persisting-credentials",
    ),
    pytest.param(
        _checkout_persisting_credentials_as(value="${{ inputs.persist }}"),
        _one(_IN_GIT_CONFIG, "check-cli", CHECKOUT),
        id="main-a-checkout-persisting-credentials-by-an-expression",
    ),
    pytest.param(
        _checkout_persisting_credentials_as(value="False"),
        list,
        id="main-a-checkout-declining-credentials-as-a-string",
    ),
    pytest.param(
        _a_checkout_persisting_credentials_on_main_only,
        list,
        id="main-a-checkout-persisting-credentials-on-main-only",
    ),
    pytest.param(
        _a_withdrawal_on_main_the_reader_cannot_parse,
        _one(_ON_MAIN, "check-cli", "Withdraw through tee"),
        id="main-a-withdrawal-on-main-the-reader-cannot-parse",
    ),
    pytest.param(
        _a_write_on_main_from_a_variable_that_may_be_empty,
        _one(_ON_MAIN, "check-cli", "Write the copy from another variable"),
        id="main-a-write-on-main-from-a-variable-that-may-be-empty",
    ),
]


@pytest.mark.parametrize(("mutate", "expected"), MAIN_FIXTURES)
def test_main_fixture(compliant_main, mutate, expected):
    mutate(compliant_main)

    assert job_token_findings(compliant_main) == expected()


def test_the_workflow_carrying_the_token_reaches_every_mise_job():
    main = _load(MAIN_WORKFLOW)
    mise_jobs = {
        name
        for name, job in main["jobs"].items()
        if index_of_step_using(job, MISE_ACTION_USES_PREFIX) is not None
    }

    assert {
        finding.job for finding in _every_mise_job_exposing_its_report()
    } == (mise_jobs)


def test_each_exposure_is_attributed_to_the_nearest_install():
    workflow = _a_workflow_of(
        _audited_mise_action(),
        job_token_withdrawal(),
        _a_step("Build"),
        _audited_mise_action(),
        _a_step("Test"),
    )

    assert job_token_findings(workflow) == [
        Finding(Rule.JOB_TOKEN_READABLE_OFF_MAIN, "build", "Test")
    ]


def test_the_walk_stops_at_the_next_install():
    workflow = _a_workflow_of(
        _audited_mise_action(),
        _audited_mise_action(),
        job_token_withdrawal(),
        _a_step(REPORT),
    )

    assert job_token_findings(workflow) == []


def test_the_sign_steps_own_blanks_are_not_a_withdrawal_on_main(
    compliant_main,
):
    _drop_the_withdrawal(compliant_main, "prerelease")

    assert [
        finding
        for finding in job_token_findings(compliant_main)
        if finding.rule is Rule.EXPORTED_COPY_WITHDRAWN_ON_MAIN
    ] == []


def test_a_step_handed_its_own_token_is_not_exposed(compliant_main):
    _drop_the_withdrawal(compliant_main, "check-cli")
    _step_named(compliant_main, "check-cli", REPORT)["env"] = {
        "MISE_GITHUB_TOKEN": JOB_TOKEN
    }

    assert job_token_findings(compliant_main) == [
        Finding(Rule.JOB_TOKEN_READABLE_OFF_MAIN, "check-cli", PROBE)
    ]


def test_a_step_skipped_off_main_is_not_exposed(compliant_main):
    _drop_the_withdrawal(compliant_main, "check-cli")
    steps = _steps(compliant_main, "check-cli")
    for step in steps[_index_named(compliant_main, "check-cli", INSTALL) + 1 :]:
        step["if"] = "github.ref == 'refs/heads/main'"

    assert job_token_findings(compliant_main) == []


def test_no_mise_config_re_exports_the_job_token():
    assert mise_configs_re_exporting_the_job_token(REPO_ROOT) == []


_CONFIG_LOCATIONS = [
    "mise.toml",
    "mise.local.toml",
    ".mise.toml",
    ".mise.ci.toml",
    ".config/mise.toml",
    ".config/mise.ci.toml",
    ".config/mise/config.toml",
    ".config/mise/config.ci.toml",
    ".config/mise/conf.d/tools.toml",
    "mise/config.toml",
    "mise/config.ci.toml",
    "mise/conf.d/tools.toml",
    ".mise/config.toml",
    ".mise/config.ci.toml",
]
_RE_EXPORTING_CONFIGS = {
    "a-token-mention": '[env]\nTOKEN = "{{ env.GITHUB_TOKEN }}"\n',
    "a-sourced-script": '[env]\n_.source = "./token.sh"\n',
    "a-loaded-file": '[env]\n_.file = ".env"\n',
    "a-sourced-script-in-table-form": '[env._]\nsource = "./token.sh"\n',
    "a-sourced-script-in-list-form": '[[env]]\n_.source = "./token.sh"\n',
}
_HARMLESS_CONFIGS = {
    "a-python-venv": '[env]\n_.python.venv = { path = ".venv" }\n',
    "a-plain-variable": '[env]\nEDITOR = "vi"\n',
    "a-plain-variable-in-list-form": '[[env]]\nEDITOR = "vi"\n',
}


def _write_config(root: Path, location: str, text: str) -> Path:
    path = root / location
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.mark.parametrize("location", _CONFIG_LOCATIONS)
@pytest.mark.parametrize(
    "text", _RE_EXPORTING_CONFIGS.values(), ids=_RE_EXPORTING_CONFIGS.keys()
)
def test_a_mise_config_re_exporting_the_job_token_is_reported(
    tmp_path, location, text
):
    config = _write_config(tmp_path, location, text)

    assert mise_configs_re_exporting_the_job_token(tmp_path) == [config]


@pytest.mark.parametrize("location", _CONFIG_LOCATIONS)
@pytest.mark.parametrize(
    "text", _HARMLESS_CONFIGS.values(), ids=_HARMLESS_CONFIGS.keys()
)
def test_a_harmless_mise_config_is_not_reported(tmp_path, location, text):
    _write_config(tmp_path, location, text)

    assert mise_configs_re_exporting_the_job_token(tmp_path) == []


def test_an_ignored_mise_config_is_not_reported(tmp_path):
    (tmp_path / ".gitignore").write_text("mise.local.toml\n")
    _write_config(
        tmp_path, "mise.local.toml", _RE_EXPORTING_CONFIGS["a-token-mention"]
    )

    assert mise_configs_re_exporting_the_job_token(tmp_path) == []


@pytest.fixture
def compliant_pin_guard() -> Document:
    return _compliant_pin_guard()


def _pin_guard_handed_an_empty_token(document: Document) -> None:
    _install(document, "guard-pins")["with"]["github_token"] = ""


def _pin_guard_handed_the_token_on_main_only(document: Document) -> None:
    _install(document, "guard-pins")["with"]["github_token"] = (
        MAIN_ONLY_JOB_TOKEN
    )


def _pin_guard_without_the_token_input(document: Document) -> None:
    del _install(document, "guard-pins")["with"]["github_token"]


def _pin_guard_without_a_withdrawal(document: Document) -> None:
    _drop_the_withdrawal(document, "guard-pins")


def _pin_guard_checkout_persisting_credentials(document: Document) -> None:
    del _step_named(document, "guard-pins", CHECKOUT)["with"][
        "persist-credentials"
    ]


GUARD_PINS = "Guard the vendored runtime pins"

PIN_GUARD_FIXTURES = [
    pytest.param(
        _pin_guard_handed_an_empty_token,
        Finding(_NOT_HANDED, "guard-pins", INSTALL),
        id="pin-guard-a-mise-action-handed-an-empty-token",
    ),
    pytest.param(
        _pin_guard_handed_the_token_on_main_only,
        Finding(_NOT_HANDED, "guard-pins", INSTALL),
        id="pin-guard-a-mise-action-handed-the-token-on-main-only",
    ),
    pytest.param(
        _pin_guard_without_the_token_input,
        Finding(_NOT_HANDED, "guard-pins", INSTALL),
        id="pin-guard-a-mise-action-without-the-token-input",
    ),
    pytest.param(
        _pin_guard_without_a_withdrawal,
        Finding(_READABLE, "guard-pins", GUARD_PINS),
        id="pin-guard-no-withdrawal",
    ),
    pytest.param(
        _pin_guard_checkout_persisting_credentials,
        Finding(_IN_GIT_CONFIG, "guard-pins", CHECKOUT),
        id="pin-guard-a-checkout-persisting-credentials",
    ),
]


@pytest.mark.parametrize(("mutate", "expected"), PIN_GUARD_FIXTURES)
def test_pin_guard_fixture(compliant_pin_guard, mutate, expected):
    mutate(compliant_pin_guard)

    assert job_token_findings(compliant_pin_guard) == [expected]


@pytest.mark.parametrize(
    "design",
    _generated_designs(),
    ids=lambda design: (
        f"{design.job_id}-{design.oses[0]}-{design.cache_policy}"
    ),
)
def test_every_generated_workflow_hands_mise_the_token_and_withdraws_it(
    design,
):
    main = Workflow.load(MAIN_WORKFLOW.read_text())

    assert job_token_findings(experiment_workflow(main, design).document) == []


@pytest.fixture
def compliant_generated() -> Document:
    return _compliant_generated()


def _gate_mise_handed_an_empty_token(document: Document) -> None:
    _gate_step(document, GATE_MISE)["with"]["github_token"] = ""


def _gate_mise_handed_the_token_on_main_only(document: Document) -> None:
    _gate_step(document, GATE_MISE)["with"]["github_token"] = (
        MAIN_ONLY_JOB_TOKEN
    )


def _gate_mise_without_the_token_input(document: Document) -> None:
    del _gate_step(document, GATE_MISE)["with"]["github_token"]


def _generated_without_a_withdrawal(document: Document) -> None:
    _drop_the_withdrawal(document, "check-cli")


def _the_gates_tools_also_running(command: str) -> Mutation:
    def mutate(document: Document) -> None:
        tools = _gate_step(document, GATE_TOOLS)
        tools["run"] = f"{tools['run']}{command}\n"

    return mutate


def _generated_checkout_persisting_credentials(document: Document) -> None:
    del _step_named(document, "check-cli", CHECKOUT)["with"][
        "persist-credentials"
    ]


def _gate_checkout_persisting_credentials(document: Document) -> None:
    del _gate_step(document, GATE_CHECKOUT)["with"]["persist-credentials"]


def _the_gate_job_carrying_the_token(document: Document) -> None:
    document["jobs"][GATE_JOB_ID]["env"] = {"MISE_GITHUB_TOKEN": JOB_TOKEN}


GENERATED_FIXTURES = [
    pytest.param(
        _gate_mise_handed_an_empty_token,
        Finding(_NOT_HANDED, GATE_JOB_ID, GATE_MISE),
        id="generated-a-gate-mise-action-handed-an-empty-token",
    ),
    pytest.param(
        _gate_mise_handed_the_token_on_main_only,
        Finding(_NOT_HANDED, GATE_JOB_ID, GATE_MISE),
        id="generated-a-gate-mise-action-handed-the-token-on-main-only",
    ),
    pytest.param(
        _gate_mise_without_the_token_input,
        Finding(_NOT_HANDED, GATE_JOB_ID, GATE_MISE),
        id="generated-a-gate-mise-action-without-the-token-input",
    ),
    pytest.param(
        _generated_without_a_withdrawal,
        Finding(_READABLE, "check-cli", REPORT),
        id="generated-no-withdrawal",
    ),
    pytest.param(
        _the_gates_tools_also_running(
            'echo "MISE_GITHUB_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"'
        ),
        Finding(_READABLE, GATE_JOB_ID, GATE_TOOLS),
        id="generated-the-gates-tools-passing-the-token-on",
    ),
    pytest.param(
        _the_gates_tools_also_running(
            'echo "token=$MISE_GITHUB_TOKEN" >> "${GITHUB_OUTPUT}"'
        ),
        Finding(_READABLE, GATE_JOB_ID, GATE_TOOLS),
        id="generated-the-gates-tools-writing-a-step-output",
    ),
    pytest.param(
        _the_gates_tools_also_running(
            'echo "GH_TOKEN=$MISE_GITHUB_TOKEN" >> "$GITHUB_ENV"'
        ),
        Finding(_READABLE, GATE_JOB_ID, GATE_TOOLS),
        id="generated-the-gates-tools-re-exporting-under-another-name",
    ),
    pytest.param(
        _the_gate_job_carrying_the_token,
        Finding(_READABLE, GATE_JOB_ID, GATE),
        id="generated-the-gate-job-carrying-the-token",
    ),
    pytest.param(
        _generated_checkout_persisting_credentials,
        Finding(_IN_GIT_CONFIG, "check-cli", CHECKOUT),
        id="generated-a-checkout-persisting-credentials",
    ),
    pytest.param(
        _gate_checkout_persisting_credentials,
        Finding(_IN_GIT_CONFIG, GATE_JOB_ID, GATE_CHECKOUT),
        id="generated-the-gates-checkout-persisting-credentials",
    ),
]


@pytest.mark.parametrize(("mutate", "expected"), GENERATED_FIXTURES)
def test_generated_fixture(compliant_generated, mutate, expected):
    mutate(compliant_generated)

    assert job_token_findings(compliant_generated) == [expected]
