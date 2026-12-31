"""Mapping the jobs and steps GitHub lists onto the workflow file's.

The unexpanded skipped matrix names are captured from run 49881498629's
jobs (``gh api
repos/atomicinnovation/accelerator/actions/runs/49881498629/attempts/1/jobs``):
``Check measurement harness`` and ``Smoke vendored runtime`` are listed once,
with no matrix values, because the jobs were skipped.
"""

import pytest

from tasks.shared.ci_timing.errors import UnmappedJobError
from tasks.shared.ci_timing.job_log import POST_STEP_OPENING
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reported,
    RunEvent,
)
from tasks.shared.ci_timing.workflow import (
    JobInstance,
    MappedStep,
    UnreadableEnvironment,
    Workflow,
    job_instances,
)
from tasks.shared.yaml_documents import load_yaml

WORKFLOW = """\
name: Main
on:
  pull_request:
  push:
    branches: [main]
jobs:
  check-cli:
    name: Check cli
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0
      - run: |
          sudo apt-get update
          sudo apt-get install --yes zsh
      - uses: jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d
      - name: Run cli checks
        run: mise run cli:check
  lint:
    runs-on: ubuntu-latest
    steps:
      - run: mise run lint
  test-unit:
    name: Run unit tests
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - run: mise run test:unit
  check-measure-harness:
    name: Check measurement harness
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - run: mise run test:integration:measure
  multi:
    name: Cross
    strategy:
      matrix:
        os: [ubuntu-latest, macos-latest]
        profile: [dev, release]
        exclude:
          - os: macos-latest
            profile: dev
    runs-on: ${{ matrix.os }}
    steps:
      - run: mise run build
  smoke-runtime:
    name: Smoke vendored runtime
    strategy:
      matrix:
        include:
          - platform: darwin-arm64
            os: macos-latest
          - platform: darwin-x64
            os: macos-15-intel
    runs-on: ${{ matrix.os }}
    steps:
      - run: mise run vendor:smoke-runtime
  rendered:
    name: Build on ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest]
    runs-on: ${{ matrix.os }}
    steps:
      - run: mise run build
"""


@pytest.fixture
def workflow() -> Workflow:
    return Workflow.parse(WORKFLOW)


def test_on_is_read_as_the_triggers_yaml_parses_as_true(workflow):
    assert workflow.triggers == frozenset({"pull_request", "push"})


@pytest.mark.parametrize(
    ("api_name", "key"),
    [
        ("Check cli", "check-cli"),
        ("lint", "lint"),
        ("Run unit tests (ubuntu-latest)", "test-unit"),
        ("Run unit tests (macos-latest)", "test-unit"),
        ("Cross (ubuntu-latest, dev)", "multi"),
        ("Cross (ubuntu-latest, release)", "multi"),
        ("Cross (macos-latest, release)", "multi"),
        (
            "Smoke vendored runtime (darwin-arm64, macos-latest)",
            "smoke-runtime",
        ),
        (
            "Smoke vendored runtime (darwin-x64, macos-15-intel)",
            "smoke-runtime",
        ),
        ("Build on ubuntu-latest", "rendered"),
        ("Check measurement harness", "check-measure-harness"),
        ("Smoke vendored runtime", "smoke-runtime"),
    ],
)
def test_an_api_job_name_maps_to_its_workflow_job(workflow, api_name, key):
    assert workflow.job_named(api_name).key == key


def _instances_of(key: str) -> tuple[JobInstance, ...]:
    return job_instances(key, load_yaml(WORKFLOW)["jobs"][key])


@pytest.mark.parametrize(
    ("key", "instances"),
    [
        ("lint", (JobInstance("lint", {}),)),
        ("check-cli", (JobInstance("Check cli", {}),)),
        (
            "multi",
            (
                JobInstance(
                    "Cross (ubuntu-latest, dev)",
                    {"os": "ubuntu-latest", "profile": "dev"},
                ),
                JobInstance(
                    "Cross (ubuntu-latest, release)",
                    {"os": "ubuntu-latest", "profile": "release"},
                ),
                JobInstance(
                    "Cross (macos-latest, release)",
                    {"os": "macos-latest", "profile": "release"},
                ),
            ),
        ),
        (
            "smoke-runtime",
            (
                JobInstance(
                    "Smoke vendored runtime (darwin-arm64, macos-latest)",
                    {"platform": "darwin-arm64", "os": "macos-latest"},
                ),
                JobInstance(
                    "Smoke vendored runtime (darwin-x64, macos-15-intel)",
                    {"platform": "darwin-x64", "os": "macos-15-intel"},
                ),
            ),
        ),
        (
            "rendered",
            (JobInstance("Build on ubuntu-latest", {"os": "ubuntu-latest"}),),
        ),
    ],
)
def test_each_instance_of_a_job_is_named_with_its_combination(key, instances):
    assert _instances_of(key) == instances


@pytest.mark.parametrize(
    "key", ["lint", "check-cli", "multi", "smoke-runtime", "rendered"]
)
def test_the_instances_are_named_as_the_workflow_names_them(workflow, key):
    [job] = [job for job in workflow.jobs if job.key == key]

    assert {instance.name for instance in _instances_of(key)} == (
        job.instance_names
    )


def test_an_excluded_combination_maps_to_no_job(workflow):
    with pytest.raises(
        UnmappedJobError, match=r"'Cross \(macos-latest, dev\)'"
    ):
        workflow.job_named("Cross (macos-latest, dev)")


def test_an_api_job_matching_no_workflow_job_is_refused_naming_it(workflow):
    with pytest.raises(UnmappedJobError, match="'Deploy'"):
        workflow.job_named("Deploy")


class TestSteps:
    API_STEPS = (
        "Set up job",
        "Checkout code",
        "Run sudo apt-get update",
        "Run jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d",
        "Run cli checks",
        "Post Checkout code",
        "Complete job",
    )

    @pytest.fixture
    def mapped(self, workflow) -> dict[str, MappedStep]:
        job = workflow.job_named("Check cli")
        return dict(
            zip(self.API_STEPS, job.map_steps(self.API_STEPS), strict=True)
        )

    def test_a_step_is_mapped_by_its_name(self, mapped):
        assert mapped["Run cli checks"] == MappedStep(
            command=Reported(value="mise run cli:check"),
            opened_by="##[group]Run mise run cli:check",
        )

    def test_a_step_is_mapped_by_the_first_line_of_its_run(self, mapped):
        assert mapped["Run sudo apt-get update"] == MappedStep(
            command=Reported(
                value="sudo apt-get update\nsudo apt-get install --yes zsh"
            ),
            opened_by="##[group]Run sudo apt-get update",
        )

    def test_a_step_is_mapped_by_what_it_uses(self, mapped):
        uses = "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"

        assert mapped[f"Run {uses}"] == MappedStep(
            command=Reported(value=uses), opened_by=f"##[group]Run {uses}"
        )
        assert mapped["Checkout code"].opened_by == (
            "##[group]Run "
            "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
        )

    @pytest.mark.parametrize("name", ["Set up job", "Complete job"])
    def test_github_supplied_steps_have_no_command(self, mapped, name):
        assert mapped[name] == MappedStep(
            command=NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP),
            opened_by=None,
        )

    def test_a_post_step_opens_at_the_post_step_line(self, mapped):
        assert mapped["Post Checkout code"] == MappedStep(
            command=NotReported(reason=NotReportedReason.GITHUB_SUPPLIED_STEP),
            opened_by=POST_STEP_OPENING,
        )

    def test_a_step_the_workflow_lacks_has_no_command(self, workflow):
        [mapped] = workflow.job_named("lint").map_steps(["Run renamed"])

        assert mapped == MappedStep(
            command=NotReported(reason=NotReportedReason.NO_WORKFLOW_STEP),
            opened_by=None,
        )


GRAPH_WORKFLOW = """\
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps: []
  single-need:
    needs: build
    runs-on: ubuntu-latest
    steps: []
  prerelease:
    name: Create prerelease
    needs: [build, single-need]
    concurrency:
      group: accelerator-release
      cancel-in-progress: false
    runs-on: macos-latest
    steps: []
  deploy:
    concurrency: github-pages
    runs-on: ubuntu-latest
    steps: []
"""


def test_a_job_needs_the_jobs_its_needs_name_as_a_string_or_a_list():
    workflow = Workflow.parse(GRAPH_WORKFLOW)

    assert [job.needs for job in workflow.jobs] == [
        (),
        ("build",),
        ("build", "single-need"),
        (),
    ]


def test_a_job_declares_its_concurrency_group_as_a_mapping_or_a_string():
    workflow = Workflow.parse(GRAPH_WORKFLOW)

    assert [job.concurrency_group for job in workflow.jobs] == [
        None,
        None,
        "accelerator-release",
        "github-pages",
    ]


@pytest.mark.parametrize(
    ("api_name", "declares"),
    [
        ("Create prerelease", True),
        ("build", False),
        ("Create release", False),
    ],
)
def test_a_job_is_in_a_group_only_when_its_workflow_job_declares_it(
    api_name, declares
):
    workflow = Workflow.parse(GRAPH_WORKFLOW)

    assert workflow.declares_group(api_name, "accelerator-release") is declares


def test_a_job_no_workflow_job_names_is_in_no_group():
    assert Workflow.parse(GRAPH_WORKFLOW).group_of("Unlisted") is None


PRERELEASE_WORKFLOW = """\
on: push
jobs:
  b:
    runs-on: ubuntu-latest
  a:
    runs-on: ubuntu-latest
    needs: b
  unneeded:
    runs-on: ubuntu-latest
  prerelease:
    name: Create prerelease
    runs-on: macos-latest
    needs: a
"""


def test_a_needs_closure_holds_the_job_and_every_job_it_needs_transitively():
    workflow = Workflow.parse(PRERELEASE_WORKFLOW)
    prerelease = workflow.prerelease()

    assert prerelease is not None
    assert prerelease.key == "prerelease"
    assert workflow.needs_closure(prerelease) == frozenset(
        {"prerelease", "a", "b"}
    )


def test_a_workflow_that_defines_no_prerelease_has_none(workflow):
    assert workflow.prerelease() is None


def test_a_push_run_of_a_workflow_with_a_prerelease_is_a_main_run():
    workflow = Workflow.parse(PRERELEASE_WORKFLOW)

    assert workflow.main_run_prerelease(RunEvent.PUSH) == workflow.prerelease()


@pytest.mark.parametrize(
    "event", [RunEvent.PULL_REQUEST, RunEvent.WORKFLOW_DISPATCH]
)
def test_a_run_not_pushed_is_not_a_main_run(event):
    workflow = Workflow.parse(PRERELEASE_WORKFLOW)

    assert workflow.main_run_prerelease(event) is None


def test_a_push_run_of_a_workflow_with_no_prerelease_is_not_a_main_run(
    workflow,
):
    assert workflow.main_run_prerelease(RunEvent.PUSH) is None


CONDITIONED_WORKFLOW = """\
on: push
jobs:
  release:
    name: Release
    if: github.event_name == 'push'
    runs-on: [self-hosted, macOS]
    environment:
      name: production
    steps:
      - name: Publish
        if: success()
        run: mise run release:publish
      - run: mise run release:announce
  approve:
    runs-on: ${{ matrix.os }}
    strategy:
      matrix:
        os: [ubuntu-latest]
    environment: approvals
    steps: []
  plain:
    steps: []
"""


def test_a_job_keeps_its_condition_runner_environment_and_instances():
    release, approve, plain = Workflow.parse(CONDITIONED_WORKFLOW).jobs

    assert (
        release.condition,
        release.runs_on,
        release.environment,
        release.instances,
    ) == (
        "github.event_name == 'push'",
        ("self-hosted", "macOS"),
        "production",
        (JobInstance("Release", {}),),
    )
    assert (approve.condition, approve.runs_on, approve.environment) == (
        None,
        "${{ matrix.os }}",
        "approvals",
    )
    assert approve.instances == (
        JobInstance("approve (ubuntu-latest)", {"os": "ubuntu-latest"}),
    )
    assert (plain.condition, plain.runs_on, plain.environment) == (
        None,
        (),
        None,
    )


def test_a_step_keeps_its_condition():
    [release, *_] = Workflow.parse(CONDITIONED_WORKFLOW).jobs

    assert [step.condition for step in release.steps] == ["success()", None]


ENVIRONMENT_WORKFLOW = """\
on: push
env:
  {workflow_env}
jobs:
  release:
    env:
      {job_env}
    steps:
      - env:
          {step_env}
        run: mise run release:prepare
"""


def _environments(workflow_env="A: x", job_env="A: x", step_env="A: x"):
    workflow = Workflow.parse(
        ENVIRONMENT_WORKFLOW.format(
            workflow_env=workflow_env, job_env=job_env, step_env=step_env
        )
    )
    [job] = workflow.jobs
    [step] = job.steps
    return workflow.env, job.env, step.env


@pytest.mark.parametrize(
    ("written", "value"),
    [("true", "true"), ("false", "false"), ("~", ""), ("1", "1")],
    ids=["true", "false", "null", "a-number"],
)
def test_an_environment_value_is_spelled_as_github_actions_spells_it(
    written, value
):
    environments = _environments(
        workflow_env=f"A: {written}",
        job_env=f"A: {written}",
        step_env=f"A: {written}",
    )

    assert environments == ((("A", value),),) * 3


@pytest.mark.parametrize("level", ["workflow_env", "job_env", "step_env"])
def test_an_environment_given_by_an_expression_is_unreadable(level):
    environments = _environments(**{level: "${{ fromJSON(vars.RELEASE_ENV) }}"})
    unreadable = [
        environment
        for environment in environments
        if isinstance(environment, UnreadableEnvironment)
    ]

    assert unreadable == [
        UnreadableEnvironment("${{ fromJSON(vars.RELEASE_ENV) }}")
    ]
