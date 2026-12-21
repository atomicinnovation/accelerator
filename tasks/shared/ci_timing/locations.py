from pathlib import Path

from tasks.shared.ci_timing.copy_source import attempt_directory_name
from tasks.shared.ci_timing.record import RECORD_NAME
from tasks.shared.ci_timing.run_reference import RunAddress
from tasks.shared.paths import MEASURE_SCRATCH_DIRNAME

CI_COPIES_ROOT = Path(MEASURE_SCRATCH_DIRNAME) / "ci"


def default_record_path(address: RunAddress) -> Path:
    return (
        CI_COPIES_ROOT
        / str(address.run_id)
        / attempt_directory_name(address.attempt)
        / RECORD_NAME
    )
