from itertools import pairwise

import pytest

from tasks.shared.ci_log_contract import PINNED_CHECKSUM
from tasks.shared.ci_timing.calibration_file import (
    RUNNER_SPEED_CALIBRATION_FILE,
    CalibrationEntry,
    CalibrationOutcome,
    load_calibration_file,
)
from tasks.shared.ci_timing.record import OperatingSystem

COMMITTED_ENTRIES = load_calibration_file(RUNNER_SPEED_CALIBRATION_FILE).entries


def _named(entry: CalibrationEntry) -> str:
    return str(entry.stratum.os)


every_committed_entry = pytest.mark.parametrize(
    "entry", COMMITTED_ENTRIES, ids=_named
)


def test_the_ubuntu_stratum_is_calibrated():
    assert OperatingSystem.UBUNTU in {
        entry.stratum.os for entry in COMMITTED_ENTRIES
    }


@every_committed_entry
def test_an_entry_was_calibrated_on_the_pinned_probe(entry):
    assert entry.probe_checksum == PINNED_CHECKSUM


@every_committed_entry
def test_each_class_span_is_its_observed_span_widened_by_the_guard_band(
    entry,
):
    for speed_class in entry.classes:
        assert speed_class.class_span == speed_class.observed.widened_by(
            entry.guard_band_seconds
        )


@every_committed_entry
def test_classes_run_fastest_first_with_spans_that_do_not_meet(entry):
    for faster, slower in pairwise(entry.classes):
        assert faster.class_span.highest < slower.class_span.lowest


@every_committed_entry
def test_one_group_observed_has_the_single_class_one_group(entry):
    if entry.outcome is CalibrationOutcome.ONE_GROUP_OBSERVED:
        assert entry.class_names == ("one group",)
