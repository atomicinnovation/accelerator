import json

import pytest

from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.errors import ForeignWorkflowRunError
from tasks.shared.baseline_inventory.workflow_identity import (
    refuse_foreign_workflow_runs,
)
from tasks.shared.ci_timing.record import RunEvent
from tests.unit.tasks.shared.baseline_inventory.recorded_choices import (
    LEFT_OUT_MACOS_5_CPUS,
    LEFT_OUT_RED,
    MAIN_RUN,
    PULL_REQUEST_RUN,
    RUNTIME_PIN_GUARD_RUN,
    choices_document,
)
from tests.unit.tasks.shared.baseline_inventory.set_records import run

MAIN = ".github/workflows/main.yml"
GUARD = ".github/workflows/runtime-pin-guard.yml"
SUPERSEDED_GUARD_RUN = "98/1"


def _choices() -> RecordedChoices:
    document = choices_document()
    document["runs_left_out"].append(
        {"run": SUPERSEDED_GUARD_RUN, "reason": "superseded-scheduled-run"}
    )
    return RecordedChoices.model_validate_json(json.dumps(document))


def _records(paths: dict[str, str] | None = None) -> dict:
    defaults = {
        MAIN_RUN: MAIN,
        PULL_REQUEST_RUN: MAIN,
        LEFT_OUT_MACOS_5_CPUS: MAIN,
        LEFT_OUT_RED: MAIN,
        RUNTIME_PIN_GUARD_RUN: GUARD,
        SUPERSEDED_GUARD_RUN: GUARD,
    }
    defaults.update(paths or {})
    records = {}
    for named, path in defaults.items():
        run_id, attempt = map(int, named.split("/"))
        records[named] = run(
            run_id, attempt=attempt, event=RunEvent.PUSH
        ).model_copy(update={"workflow_path": path})
    return records


def test_runs_of_their_expected_workflows_pass():
    refuse_foreign_workflow_runs(_choices(), _records())


@pytest.mark.parametrize(
    ("named", "path"),
    [
        (MAIN_RUN, GUARD),
        (PULL_REQUEST_RUN, ".github/workflows/ci-experiment.yml"),
        (LEFT_OUT_RED, GUARD),
        (RUNTIME_PIN_GUARD_RUN, MAIN),
        (SUPERSEDED_GUARD_RUN, MAIN),
    ],
    ids=[
        "a guard run in the set",
        "an experiment run in the set",
        "a guard run left out as not qualifying",
        "a main run as the scheduled run",
        "a main run left out as a superseded scheduled run",
    ],
)
def test_a_run_of_another_workflow_than_its_place_wants_is_refused(named, path):
    with pytest.raises(ForeignWorkflowRunError) as refusal:
        refuse_foreign_workflow_runs(_choices(), _records({named: path}))

    assert f"run {named}" in str(refusal.value)
    assert path in str(refusal.value)
