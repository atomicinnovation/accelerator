from pathlib import Path

from tasks.shared.ci_timing.locations import (
    CI_COPIES_ROOT,
    default_record_path,
)
from tasks.shared.ci_timing.run_reference import RunAddress


def test_a_record_defaults_to_beside_its_copy_under_the_default_root():
    address = RunAddress("o/r", 49881498629, 2)

    assert default_record_path(address) == (
        CI_COPIES_ROOT / "49881498629" / "attempt-2" / "record.json"
    )
    assert not default_record_path(address).is_absolute()
    assert Path(".accelerator-measure") / "ci" == CI_COPIES_ROOT
