import copy
import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest

from tasks.mac_vm import allowed
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.mac_vm.recorded import recorded, runner_environment
from tests.unit.tasks.mac_vm_workflow_rules import (
    condition_of,
    label_of,
    labels_within_reach,
    mac_vm_findings,
    workflows_in,
)
from tests.unit.tasks.stub_gh import StubGh

WORKFLOWS = REPO_ROOT / ".github/workflows"
UNIT = allowed.LONGEST_FIRST[0]
CHOOSING = "choose-mac"
LABEL = label_of(UNIT)
SWITCH = "${{ vars.ACCELERATOR_MAC_VM_UNTIL }}"
WHILE_THE_SWITCH_IS_SET = (
    "github.event_name == 'pull_request' && vars.ACCELERATOR_MAC_VM_UNTIL != ''"
)

type Workflow = dict


@pytest.fixture
def main_workflow() -> Workflow:
    return dict(workflows_in(WORKFLOWS)["main.yml"])


@pytest.fixture
def jobs(main_workflow) -> dict:
    return main_workflow["jobs"]


def _step(job: dict, name: str) -> dict:
    [step] = [step for step in job["steps"] if step.get("name") == name]
    return step


def _changed(**changes) -> Callable[[Workflow], None]:
    return lambda workflow: workflow["jobs"][UNIT.id].update(changes)


def _without(key: str) -> Callable[[Workflow], None]:
    return lambda workflow: workflow["jobs"][UNIT.id].pop(key)


def _with_step(**step) -> Callable[[Workflow], None]:
    return lambda workflow: workflow["jobs"][UNIT.id]["steps"].append(step)


def _with_mise_saving_its_cache(workflow: Workflow) -> None:
    install = _step(workflow["jobs"][UNIT.id], "Install dependencies")
    del install["with"]["cache_save"]


def _with_a_secret_for_the_whole_workflow(workflow: Workflow) -> None:
    workflow["env"] = {"KEY": "${{ secrets.ACCELERATOR_RELEASE_SECRET_KEY }}"}


def _condition_without(part: str) -> str:
    condition = condition_of(UNIT)
    assert part in condition
    return condition.replace(part, "true")


BREAKAGES = {
    "any-event": _without("if"),
    "always": _changed(**{"if": f"always() || {condition_of(UNIT)}"}),
    "not-only-pull-requests": _changed(
        **{"if": _condition_without("github.event_name == 'pull_request'")}
    ),
    "forks": _changed(
        **{
            "if": _condition_without(
                "github.event.pull_request.head.repo.full_name"
                " == github.repository"
            )
        }
    ),
    "second-attempts": _changed(
        **{"if": _condition_without("github.run_attempt == 1")}
    ),
    "not-chosen": _changed(
        **{"if": _condition_without("needs.choose-mac.outputs.unit == 'mac'")}
    ),
    "a-shared-label": _changed(**{"runs-on": "accelerator-mac-vm-unit"}),
    "a-second-label": _changed(**{"runs-on": [LABEL, "self-hosted"]}),
    "a-matrix": _changed(strategy={"matrix": {"os": ["macos-latest"]}}),
    "an-environment": _changed(environment="publish"),
    "a-secret": _with_step(
        run="true", env={"KEY": "${{ secrets.ACCELERATOR_RELEASER_SECRET }}"}
    ),
    "a-secret-by-index": _with_step(
        run="true", env={"KEY": "${{ secrets['ANYTHING'] }}"}
    ),
    "all-secrets": _with_step(
        run="true", env={"KEYS": "${{ toJSON(secrets) }}"}
    ),
    "a-secret-of-the-workflow": _with_a_secret_for_the_whole_workflow,
    "default-rights": _without("permissions"),
    "no-rights-to-read": _changed(permissions={}),
    "a-second-right": _changed(
        permissions={"contents": "read", "actions": "read"}
    ),
    "a-write-right": _changed(permissions={"contents": "write"}),
    "all-rights": _changed(permissions="write-all"),
    "no-cache-mode": _without("cache-mode"),
    "a-cache-mode-that-writes": _changed(**{"cache-mode": "write"}),
    "no-time-limit": _without("timeout-minutes"),
    "a-long-time-limit": _changed(**{"timeout-minutes": 61}),
    "a-time-limit-that-is-computed": _changed(
        **{"timeout-minutes": "${{ 60 }}"}
    ),
    "a-cache": _with_step(uses="actions/cache@x", **{"with": {"key": "k"}}),
    "an-unknown-cache": _with_step(uses="somebody/cache-it@x"),
    "a-saving-tool-cache": _with_mise_saving_its_cache,
    "an-artifact": _with_step(uses="actions/upload-artifact@x"),
}


@pytest.mark.parametrize("break_it", BREAKAGES.values(), ids=BREAKAGES)
def test_a_broken_copy_of_the_mac_vm_job_is_found_and_named(
    main_workflow, break_it
):
    broken = copy.deepcopy(main_workflow)
    break_it(broken)

    findings = mac_vm_findings("main.yml", broken)

    assert {finding.job for finding in findings} == {UNIT.id}


STRANGE_RUNNERS = {
    "the-label": LABEL,
    "the-label-written-plainly": "accelerator-mac-vm-7-unit",
    "in-capitals": "Accelerator-Mac-VM-7-unit",
    "in-a-list": ["ubuntu-latest", LABEL],
    "through-an-unknown-expression": "${{ needs.choose-mac.outputs.label }}",
    "through-a-json-text": "${{ fromJSON('[\"macos-latest\"]') }}",
    "in-an-expression-after-a-known-beginning": "macos-${{ github.run_id }}",
    "in-a-group": {"group": "macs", "labels": "macos-latest"},
    "self-hosted": "self-hosted",
    "nothing": None,
}


@pytest.mark.parametrize(
    "runs_on", STRANGE_RUNNERS.values(), ids=STRANGE_RUNNERS
)
@pytest.mark.parametrize("file", ["main.yml", "ci-experiment.yml", "new.yml"])
def test_no_other_job_may_reach_the_mac(file, runs_on):
    workflow = {
        "on": {"push": {"branches": ["ci-experiment/**"]}},
        "jobs": {"test-unit": {"runs-on": runs_on, "steps": []}},
    }

    [finding] = mac_vm_findings(file, workflow)

    assert finding.job == "test-unit"


@pytest.mark.parametrize(
    "matrix",
    [
        {"os": ["macos-latest", LABEL]},
        {"include": [{"os": "accelerator-mac-vm-7-unit"}]},
        {"os": "${{ fromJSON(needs.choose-mac.outputs.oses) }}"},
        "${{ fromJSON(needs.choose-mac.outputs.matrix) }}",
    ],
)
def test_no_matrix_may_reach_the_mac(matrix):
    job = {"runs-on": "${{ matrix.os }}", "strategy": {"matrix": matrix}}

    assert mac_vm_findings("main.yml", {"jobs": {"test-e2e": job}})


def test_the_mac_vm_jobs_own_id_gives_no_right_in_another_file(jobs):
    workflow = {"jobs": {UNIT.id: jobs[UNIT.id]}}

    [finding] = mac_vm_findings("ci-experiment.yml", workflow)

    assert finding.job == UNIT.id


def test_a_called_workflow_is_refused_because_its_jobs_are_not_seen():
    workflow = {"jobs": {"tests": {"uses": "./.github/workflows/x.yml"}}}

    assert mac_vm_findings("main.yml", workflow)


def test_the_repositorys_workflows_break_no_rule():
    for file, workflow in workflows_in(WORKFLOWS).items():
        assert mac_vm_findings(file, workflow) == []


def test_every_listed_job_is_in_the_workflow(jobs):
    assert set(jobs) >= allowed.JOB_IDS


class TestTheTrialDecidesNothing:
    @pytest.mark.parametrize("job_id", [CHOOSING, UNIT.id])
    def test_its_failure_fails_no_run(self, jobs, job_id):
        assert jobs[job_id]["continue-on-error"] is True

    def test_no_job_waits_for_it(self, jobs):
        trial = {CHOOSING, UNIT.id}

        for job_id, job in jobs.items():
            if job_id not in trial:
                needs = job.get("needs", [])
                needed = [needs] if isinstance(needs, str) else needs
                assert not trial & set(needed), job_id

    def test_every_other_job_runs_on_githubs_machines(self, jobs):
        for job_id, job in jobs.items():
            if job_id != UNIT.id:
                for label in labels_within_reach(job):
                    assert str(label).startswith(("ubuntu-", "macos-")), job_id


class TestTheChoosingJob:
    @pytest.fixture
    def job(self, jobs) -> dict:
        return jobs[CHOOSING]

    def test_it_runs_the_code_of_main_and_not_of_the_pull_request(self, job):
        checkout = _step(job, "Checkout main")

        assert checkout["with"] == {
            "ref": "main",
            "persist-credentials": False,
        }
        assert [step["name"] for step in job["steps"] if "uses" in step] == [
            "Checkout main"
        ]

    def test_it_can_only_read(self, job):
        assert job["permissions"] == {"contents": "read", "actions": "read"}

    def test_it_does_nothing_without_a_switch_or_a_pull_request(self, job):
        _, *others = job["steps"]

        assert [step["if"] for step in others] == [WHILE_THE_SWITCH_IS_SET] * 2

    def test_only_its_own_step_can_choose_the_mac(self, job):
        assert job["outputs"] == {"unit": "${{ steps.choose.outputs.unit }}"}
        assert _step(job, "Choose the machines")["id"] == "choose"

    def _chosen(self, job, tmp_path, until: str) -> str:
        step = _step(job, "Choose the machines")
        assert step["env"]["ACCELERATOR_MAC_VM_UNTIL"] == SWITCH
        event = tmp_path / "event.json"
        event.write_text(json.dumps(recorded("event")))
        gh = StubGh.on_path_in(tmp_path / "bin")
        gh.answer(
            "api --paginate", stdout='[{"workflow_runs": [], "jobs": []}]'
        )
        output = tmp_path / "output"
        subprocess.run(
            ["bash", "-ec", step["run"].replace("python3", sys.executable)],
            cwd=REPO_ROOT,
            env={
                **runner_environment(GITHUB_JOB=CHOOSING),
                "PATH": f"{gh.directory}{os.pathsep}{os.environ['PATH']}",
                "GITHUB_EVENT_PATH": str(event),
                "GITHUB_OUTPUT": str(output),
                "ACCELERATOR_MAC_VM_UNTIL": until,
            },
            check=True,
        )
        return output.read_text()

    def _in(self, **ahead) -> str:
        moment = datetime.now(UTC) + timedelta(**ahead)
        return moment.strftime("%Y-%m-%dT%H:%M:%SZ")

    @pytest.mark.parametrize("ahead", [{"hours": -1}, {"hours": 13}])
    def test_a_past_or_far_end_time_chooses_githubs_machines(
        self, job, tmp_path, ahead
    ):
        assert self._chosen(job, tmp_path, self._in(**ahead)) == "unit=github\n"

    def test_an_unreadable_end_time_chooses_githubs_machines(
        self, job, tmp_path
    ):
        assert self._chosen(job, tmp_path, "always") == "unit=github\n"

    def test_a_switch_that_is_on_chooses_the_mac(self, job, tmp_path):
        assert self._chosen(job, tmp_path, self._in(hours=1)) == "unit=mac\n"


CARGO_CACHE_AND_LINUX_STEPS = {
    "Compute this job's cache key input",
    "Cache cargo build",
    "Hand the cache state to the cargo guard",
    "Install acl",
}
INSTALL_DIFFERENCES = {
    "cache_key_prefix": "mise-test-unit-macos-latest-v1",
    "cache_save": False,
}


def test_the_mac_vm_job_has_the_steps_of_the_unit_test_job(jobs):
    expected = [
        copy.deepcopy(step)
        for step in jobs["test-unit"]["steps"]
        if step["name"] not in CARGO_CACHE_AND_LINUX_STEPS
    ]
    install = _step({"steps": expected}, "Install dependencies")
    assert install["with"]["cache_key_prefix"] == (
        "mise-test-unit-${{ matrix.os }}-v1"
    )
    install["with"] |= INSTALL_DIFFERENCES

    assert jobs[UNIT.id]["steps"] == expected
    assert len(expected) == len(jobs["test-unit"]["steps"]) - len(
        CARGO_CACHE_AND_LINUX_STEPS
    )


def test_the_watched_step_is_the_one_that_runs_the_tests(jobs):
    assert _step(jobs[UNIT.id], UNIT.test_step)["run"] == "mise run test:unit"
