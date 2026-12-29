from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from typing import Final, Self

from tasks.shared.baseline_inventory.ancestry import (
    CommitAncestry,
    confirm_ancestry,
)
from tasks.shared.baseline_inventory.choices import RecordedChoices
from tasks.shared.baseline_inventory.derived_runs import (
    DerivedRuns,
    attempt_time,
    derive_runs,
)
from tasks.shared.baseline_inventory.errors import (
    BaselineInventoryRefusedError,
    IncompleteRecordedChoicesError,
    UnreadableNamedRunError,
)
from tasks.shared.baseline_inventory.misread_identities import (
    records_as_they_ran,
)
from tasks.shared.baseline_inventory.workflow_identity import (
    refuse_foreign_workflow_runs,
)
from tasks.shared.ci_timing.api_resources import ApiJob
from tasks.shared.ci_timing.baseline_inventory import (
    AttemptId,
    attempt_id_of,
    run_and_attempt,
)
from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.errors import CiTimingRefusedError
from tasks.shared.ci_timing.failures import Signatures
from tasks.shared.ci_timing.read_path import record_for
from tasks.shared.ci_timing.record import CiRunRecord, RunEvent
from tasks.shared.ci_timing.run_copy import RunCopy
from tasks.shared.ci_timing.run_reference import RunAddress, RunReference
from tasks.shared.ci_timing.transport import ApiTransport

_PIPELINE_EVENTS: Final = frozenset({RunEvent.PULL_REQUEST, RunEvent.PUSH})


@contextmanager
def _read_as_named_run(run: AttemptId) -> Iterator[None]:
    try:
        yield
    except BaselineInventoryRefusedError:
        raise
    except CiTimingRefusedError as error:
        raise UnreadableNamedRunError(
            f"run {run}, named in the recorded choices, cannot be read from "
            f"its saved copy: {error}"
        ) from error


def _refuse_runs_of_no_pipeline(the_set: Sequence[CiRunRecord]) -> None:
    for run in the_set:
        if run.event not in _PIPELINE_EVENTS:
            raise IncompleteRecordedChoicesError(
                f"run {attempt_id_of(run)} in the_set is a {run.event} run, "
                f"of neither pipeline; leave it out of the_set, which holds "
                f"only pull_request and push runs"
            )


@dataclass(frozen=True, slots=True)
class CopiedRuns:
    records: Mapping[AttemptId, CiRunRecord]
    set_jobs: Mapping[AttemptId, tuple[ApiJob, ...]]
    workflow_texts: Mapping[AttemptId, str]
    derived: DerivedRuns
    ancestry: CommitAncestry

    @classmethod
    def read(
        cls,
        choices: RecordedChoices,
        copies: CopySource,
        signatures: Signatures,
        transport: ApiTransport,
        ancestry: CommitAncestry,
    ) -> Self:
        records: dict[AttemptId, CiRunRecord] = {}
        copies_read: dict[AttemptId, RunCopy] = {}
        for run in sorted(choices.accounted_runs, key=run_and_attempt):
            address = RunAddress(choices.repository, *run_and_attempt(run))
            with _read_as_named_run(run):
                records[run] = record_for(
                    address.repository,
                    RunReference(address.run_id, address.attempt),
                    transport,
                    copies,
                    offline=True,
                    signatures=signatures,
                )
                copies_read[run] = RunCopy.open(address, copies)
        records = records_as_they_ran(records, choices.misread_identities)
        refuse_foreign_workflow_runs(choices, records)
        the_set = [records[run] for run in choices.the_set]
        _refuse_runs_of_no_pipeline(the_set)
        derived = derive_runs(the_set)
        confirm_ancestry(
            choices,
            {run: record.head_sha for run, record in records.items()},
            ancestry,
        )
        return cls(
            records=records,
            set_jobs={run: copies_read[run].jobs for run in choices.the_set},
            workflow_texts={
                run: copies_read[run].workflow_text
                for run in (*choices.the_set, choices.runtime_pin_guard_run)
            },
            derived=derived,
            ancestry=ancestry,
        )

    def latest_set_job_completion(self) -> datetime:
        completions = [
            job.completed_at
            for jobs in self.set_jobs.values()
            for job in jobs
            if job.completed_at is not None
        ]
        attempts = [attempt_time(self.records[run]) for run in self.set_jobs]
        return max(completions or attempts)
