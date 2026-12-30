import dataclasses
from fractions import Fraction

import pytest

from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    EntryClass,
    Span,
    load_calibration_file,
    write_calibration_entry,
)
from tasks.shared.ci_timing.record import (
    NotReportedReason,
    OperatingSystem,
    ProbeDidNotMeasure,
)
from tasks.shared.ci_timing.speed_classes import (
    UNCALIBRATED_CLASS,
    CalibratedClassification,
    CalibrationSource,
    LeftOutForSpeed,
    NearestSpan,
    NotCalibratedFor,
    NotPlaceable,
    Placed,
    SpeedLeftOutReason,
    SpeedNotReported,
    UncalibratedClassification,
    classification_for,
)
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import (
    NO_RUNNER_SPEED_LINE,
    job_record,
    runner_speed,
)
from tests.unit.tasks.shared.ci_timing.speed_class_doubles import (
    FAST,
    FAST_SPAN,
    LABEL,
    MACOS_ON_3,
    SLOW,
    SLOW_SPAN,
    SOURCE,
    UBUNTU,
    fast_and_slow,
    fast_and_slow_entry,
)


def _calibrated(
    entry: CalibrationEntry | None = None,
) -> CalibratedClassification:
    return fast_and_slow(entry)


def _job(seconds: float = 1.1, *, labels=(LABEL,), **fields):
    return job_record(
        "Run unit tests (ubuntu-latest)",
        os=OperatingSystem.UBUNTU,
        labels=labels,
        speed=runner_speed(seconds),
        **fields,
    )


def _single_core_job(seconds: float):
    return _job().model_copy(
        update={"runner_speed": runner_speed(single_core_seconds=seconds)}
    )


class TestPlacement:
    @pytest.mark.parametrize(
        ("seconds", "speed_class"),
        [
            (1.0, "fast"),
            (1.2, "fast"),
            (1.1, "fast"),
            (0.95, "fast"),
            (1.25, "fast"),
            (1.5, "slow"),
            (1.7, "slow"),
            (1.45, "slow"),
            (1.75, "slow"),
        ],
    )
    def test_a_figure_within_the_observed_span_or_the_guard_band_is_placed(
        self, seconds, speed_class
    ):
        assert _calibrated().place(_job(seconds)) == Placed(speed_class)

    @pytest.mark.parametrize(
        ("seconds", "speed_class"),
        [(0.9, "fast"), (1.3, "fast"), (1.4, "slow"), (1.8, "slow")],
    )
    def test_a_figure_exactly_on_a_class_spans_edge_is_placed(
        self, seconds, speed_class
    ):
        assert _calibrated().place(_job(seconds)) == Placed(speed_class)

    def test_a_figure_between_the_class_spans_is_unclassified(self):
        assert _calibrated().place(_job(1.35)) == LeftOutForSpeed(
            NotPlaceable(
                reason=SpeedLeftOutReason.UNCLASSIFIED,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=1.35,
                nearest_spans=(FAST_SPAN, SLOW_SPAN),
            )
        )

    def test_a_figure_between_the_second_and_third_class_names_those(self):
        slowest = EntryClass(
            name="slowest",
            observed=Span(Fraction("2.1"), Fraction("2.2")),
            class_span=Span(Fraction("2.0"), Fraction("2.3")),
        )
        three = dataclasses.replace(
            fast_and_slow_entry(), classes=(FAST, SLOW, slowest)
        )

        assert _calibrated(three).place(_job(1.9)) == LeftOutForSpeed(
            NotPlaceable(
                reason=SpeedLeftOutReason.UNCLASSIFIED,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=1.9,
                nearest_spans=(
                    SLOW_SPAN,
                    NearestSpan(
                        name="slowest", lowest_seconds=2.0, highest_seconds=2.3
                    ),
                ),
            )
        )

    @pytest.mark.parametrize(
        ("seconds", "nearest"), [(0.85, FAST_SPAN), (1.85, SLOW_SPAN)]
    )
    def test_a_figure_past_the_outermost_class_span_is_beyond_them(
        self, seconds, nearest
    ):
        assert _calibrated().place(_job(seconds)) == LeftOutForSpeed(
            NotPlaceable(
                reason=SpeedLeftOutReason.BEYOND_CLASS_SPANS,
                classifying_part=ProbePart.ALL_CORE,
                classifying_figure_seconds=seconds,
                nearest_spans=(nearest,),
            )
        )

    def test_a_job_on_another_runner_label_is_not_calibrated_for(self):
        assert _calibrated().place(
            _job(labels=("ubuntu-24.04",))
        ) == LeftOutForSpeed(
            NotCalibratedFor(
                reason=SpeedLeftOutReason.RUNNER_LABEL_NOT_CALIBRATED
            )
        )

    def test_an_entry_on_another_probe_leaves_every_job_out(self):
        classification = _calibrated(fast_and_slow_entry("0" * 16))

        assert classification.place(_job()) == LeftOutForSpeed(
            NotCalibratedFor(
                reason=SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE
            )
        )

    @pytest.mark.parametrize("labels", [(LABEL,), ("ubuntu-24.04",)])
    def test_a_job_without_a_probe_line_is_speed_not_reported(self, labels):
        job = _job(labels=labels).model_copy(
            update={"runner_speed": NO_RUNNER_SPEED_LINE}
        )

        assert _calibrated().place(job) == LeftOutForSpeed(
            SpeedNotReported(
                not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
            )
        )

    def test_a_probe_that_did_not_measure_keeps_what_it_said(self):
        job = _job().model_copy(
            update={"runner_speed": ProbeDidNotMeasure(why="timed out")}
        )

        assert _calibrated().place(job) == LeftOutForSpeed(
            SpeedNotReported(
                not_reported=NotReportedReason.PROBE_DID_NOT_MEASURE,
                probe_said="timed out",
            )
        )

    def test_another_probe_is_named_before_another_runner_label(self):
        classification = _calibrated(fast_and_slow_entry("0" * 16))

        assert classification.place(
            _job(labels=("ubuntu-24.04",))
        ) == LeftOutForSpeed(
            NotCalibratedFor(
                reason=SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE
            )
        )

    @pytest.mark.parametrize("reason", list(SpeedLeftOutReason))
    def test_only_another_probe_or_a_figure_beyond_needs_a_recalibration(
        self, reason
    ):
        assert reason.sets_recalibration_needed is (
            reason
            in {
                SpeedLeftOutReason.CALIBRATED_ON_ANOTHER_PROBE,
                SpeedLeftOutReason.BEYOND_CLASS_SPANS,
            }
        )

    def test_the_classes_are_named_fastest_first(self):
        assert _calibrated().speed_classes == ("fast", "slow")

    def test_a_calibrated_classification_names_its_source(self):
        assert _calibrated().calibration == SOURCE


class TestUncalibrated:
    @pytest.mark.parametrize("seconds", [0.1, 1.35, 99.0])
    def test_every_reported_figure_is_placed_in_the_one_class(self, seconds):
        assert UncalibratedClassification().place(_job(seconds)) == Placed(
            UNCALIBRATED_CLASS
        )

    def test_a_speed_not_reported_is_left_out(self):
        job = _job().model_copy(update={"runner_speed": NO_RUNNER_SPEED_LINE})

        assert UncalibratedClassification().place(job) == LeftOutForSpeed(
            SpeedNotReported(
                not_reported=NotReportedReason.NO_RUNNER_SPEED_LINE
            )
        )

    def test_it_has_one_class_and_no_calibration(self):
        classification = UncalibratedClassification()

        assert classification.speed_classes == ("every runner (uncalibrated)",)
        assert classification.calibration is None


class TestClassificationFor:
    @pytest.fixture
    def calibration_file(self, tmp_path):
        path = tmp_path / "calibration.toml"
        write_calibration_entry(path, fast_and_slow_entry())
        return load_calibration_file(path)

    def test_a_stratum_without_an_entry_is_uncalibrated(self, calibration_file):
        assert isinstance(
            classification_for(MACOS_ON_3, calibration_file),
            UncalibratedClassification,
        )

    def test_a_stratum_with_an_entry_is_classified_by_it(
        self, calibration_file
    ):
        classification = classification_for(UBUNTU, calibration_file)

        assert classification.place(_job(1.6)) == Placed("slow")
        assert classification.calibration == CalibrationSource(
            path=calibration_file.path,
            sha256=calibration_file.sha256,
            runner_label=LABEL,
            classifying_part=ProbePart.ALL_CORE,
        )

    def test_an_entry_classifies_by_its_own_part(self):
        entry = dataclasses.replace(
            fast_and_slow_entry(), classifying_part=ProbePart.SINGLE_CORE
        )
        job = _job().model_copy(
            update={"runner_speed": runner_speed(5.0, single_core_seconds=1.6)}
        )

        assert _calibrated(entry).place(job) == Placed("slow")


class TestTheUbuntuEntryGroupedOnReleaseGuard:
    @pytest.fixture
    def calibration_file(self):
        return load_calibration_file(
            REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing"
            "/ubuntu-calibration-grouped-on-release-guard.toml"
        )

    @pytest.fixture
    def classification(self, calibration_file):
        return classification_for(UBUNTU, calibration_file)

    def test_it_records_release_guard_as_its_grouping_task(
        self, calibration_file
    ):
        entry = calibration_file.entry_for(UBUNTU)

        assert entry is not None
        assert entry.grouping_task == "test:integration:release-guard"

    @pytest.mark.parametrize(
        ("single_core_seconds", "speed_class"),
        [
            (0.0519, "fast"),
            (0.0785, "fast"),
            (0.0926, "slow"),
            (0.1042, "slow"),
        ],
    )
    def test_a_figure_in_a_class_is_placed_there(
        self, classification, single_core_seconds, speed_class
    ):
        job = _single_core_job(single_core_seconds)

        assert classification.place(job) == Placed(speed_class)

    def test_a_figure_between_the_classes_is_placed_in_neither(
        self, classification
    ):
        placement = classification.place(_single_core_job(0.0855))

        assert isinstance(placement, LeftOutForSpeed)
        assert placement.speed.reason is SpeedLeftOutReason.UNCLASSIFIED
