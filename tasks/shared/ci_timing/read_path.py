from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.failures import Signatures
from tasks.shared.ci_timing.reading import read_run
from tasks.shared.ci_timing.record import CiRunRecord
from tasks.shared.ci_timing.run_copy import RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunReference, resolve_attempt
from tasks.shared.ci_timing.run_under_its_workflow import RunUnderItsWorkflow
from tasks.shared.ci_timing.transport import ApiTransport
from tasks.shared.ci_timing.workflow import Workflow


def _run_copy_for(
    repository: str,
    reference: RunReference,
    transport: ApiTransport,
    source: CopySource,
    *,
    offline: bool,
) -> RunCopy:
    address = resolve_attempt(
        reference, repository, transport, source, offline=offline
    )
    if source.writable and not offline:
        fetch_run_copy(
            address,
            transport,
            source.attempt_directory(address.run_id, address.attempt),
        )
    return RunCopy.open(address, source)


def record_for(
    repository: str,
    reference: RunReference,
    transport: ApiTransport,
    source: CopySource,
    *,
    offline: bool,
    signatures: Signatures,
) -> CiRunRecord:
    return read_run(
        _run_copy_for(
            repository, reference, transport, source, offline=offline
        ),
        signatures,
    )


def run_under_its_workflow_for(
    repository: str,
    reference: RunReference,
    transport: ApiTransport,
    source: CopySource,
    *,
    offline: bool,
    signatures: Signatures,
) -> RunUnderItsWorkflow:
    copy = _run_copy_for(
        repository, reference, transport, source, offline=offline
    )
    return RunUnderItsWorkflow(
        record=read_run(copy, signatures),
        workflow=Workflow.parse(copy.workflow_text),
    )
