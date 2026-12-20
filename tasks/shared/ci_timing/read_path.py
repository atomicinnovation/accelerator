from tasks.shared.ci_timing.copy_source import CopySource
from tasks.shared.ci_timing.run_copy import RunCopy, fetch_run_copy
from tasks.shared.ci_timing.run_reference import RunReference, resolve_attempt
from tasks.shared.ci_timing.transport import ApiTransport


def run_copy_for(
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
