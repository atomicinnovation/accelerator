from collections.abc import Mapping

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import RunnerLabelsChangedError
from tasks.shared.baseline_inventory.saved_evidence import SavedEvidence
from tasks.shared.baseline_inventory.window import BaselineWindow
from tasks.shared.baseline_inventory.workflow_jobs import workflow_jobs
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    attempt_id_of,
)
from tasks.shared.ci_timing.record import CiRunRecord

type _InstanceLabels = Mapping[str, tuple[str, ...]]

_REMEDY = (
    "a baseline set cannot span a change of runners; report it to the "
    "coordinator"
)


def _instance_labels(workflow_text: str) -> _InstanceLabels:
    return {
        instance: job.labels_of(instance)
        for job in workflow_jobs(workflow_text)
        for instance in job.instance_names
        if not job.runs_in_a_mac_vm(instance)
    }


def _shown(labels: tuple[str, ...] | None) -> str:
    return "none" if labels is None else str(list(labels))


def _refuse_changed_workflow_labels(
    run: AttemptId,
    labels: _InstanceLabels,
    baseline_run: AttemptId,
    baseline: _InstanceLabels,
) -> None:
    for instance in sorted(baseline.keys() | labels.keys()):
        if labels.get(instance) != baseline.get(instance):
            raise RunnerLabelsChangedError(
                f"run {run}'s workflow runs job instance {instance!r} on "
                f"{_shown(labels.get(instance))}, where the baseline main "
                f"run {baseline_run}'s runs it on "
                f"{_shown(baseline.get(instance))}; {_REMEDY}"
            )


def _refuse_changed_recorded_labels(
    run: AttemptId,
    record: CiRunRecord,
    baseline_run: AttemptId,
    baseline: _InstanceLabels,
) -> None:
    for job in record.jobs:
        if job.asks_for_a_mac_vm:
            continue
        expected = baseline.get(job.name)
        if job.ran and expected is not None and job.runner_labels != expected:
            raise RunnerLabelsChangedError(
                f"run {run}'s job instance {job.name!r} ran on "
                f"{_shown(job.runner_labels)}, where the baseline main run "
                f"{baseline_run}'s workflow runs it on {_shown(expected)}; "
                f"{_REMEDY}"
            )


def refuse_changed_runner_labels(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    baseline_run = attempt_id_of(copied_runs.derived.baseline_main)
    baseline = _instance_labels(copied_runs.workflow_texts[baseline_run])
    for run in choices.the_set:
        labels = _instance_labels(copied_runs.workflow_texts[run])
        _refuse_changed_workflow_labels(run, labels, baseline_run, baseline)
        _refuse_changed_recorded_labels(
            run, copied_runs.records[run], baseline_run, baseline
        )
