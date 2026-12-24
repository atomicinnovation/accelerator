import re
from pathlib import PurePosixPath
from typing import Annotated, Final

from pydantic import StringConstraints

from tasks.shared.ci_timing.baseline_inventory import (
    BaselineCheck,
    BaselineInventory,
    LaneKey,
    Pipeline,
    PipelineVenue,
    TestReference,
    Venue,
)

_SCHEDULED_WORKFLOW_PATTERN: Final = r"^[A-Za-z0-9._-]+\.ya?ml$"

type ScheduledWorkflow = Annotated[
    str, StringConstraints(pattern=_SCHEDULED_WORKFLOW_PATTERN)
]
type Place = Pipeline | ScheduledWorkflow

PIPELINE_WORKFLOW: Final = ".github/workflows/main.yml"
_PIPELINE_WORKFLOW_NAME: Final = PurePosixPath(PIPELINE_WORKFLOW).name
_PIPELINES = " or ".join(Pipeline)


class NotAPlaceError(ValueError):
    pass


def scheduled_workflow_named(name: str) -> ScheduledWorkflow:
    if name == _PIPELINE_WORKFLOW_NAME:
        raise NotAPlaceError(
            f"{name} is the workflow of the pipelines; write {_PIPELINES} "
            f"instead"
        )
    if not re.fullmatch(_SCHEDULED_WORKFLOW_PATTERN, name):
        raise NotAPlaceError(
            f"{name!r} is no place; write {_PIPELINES}, or a scheduled "
            f"workflow's file name such as runtime-pin-guard.yml"
        )
    return name


def place_named(text: str) -> Place:
    try:
        return Pipeline(text)
    except ValueError:
        return scheduled_workflow_named(text)


def scheduled_workflow_of(workflow_path: str) -> ScheduledWorkflow:
    return scheduled_workflow_named(PurePosixPath(workflow_path).name)


def place_of(venue: Venue) -> Place:
    if isinstance(venue, PipelineVenue):
        return venue.pipeline
    return venue.workflow


def baseline_places(check: BaselineCheck) -> frozenset[Place]:
    ran: set[Place] = {*check.pipelines, *check.scheduled_workflows}
    not_run = {place_of(marker.venue) for marker in check.not_run}
    return frozenset(ran - not_run)


def baseline_pipelines(
    reference: TestReference, inventory: BaselineInventory
) -> frozenset[Pipeline]:
    lane = LaneKey(leaf=reference.leaf, os=reference.os)
    return frozenset(
        entry.pipeline
        for entry in inventory.pipelines
        if any(pipeline_lane.lane == lane for pipeline_lane in entry.lanes)
    )
