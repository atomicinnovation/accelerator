import dataclasses
import hashlib
from fractions import Fraction

import pytest

from tasks.shared.ci_log_contract import PINNED_CHECKSUM, ProbePart
from tasks.shared.ci_timing.calibration_file import (
    CalibrationEntry,
    CalibrationOutcome,
    EntryClass,
    ReplacedEntry,
    Span,
    load_calibration_file,
    write_calibration_entry,
)
from tasks.shared.ci_timing.errors import UnreadableCalibrationFileError
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.speed_calibration import (
    SPEED_GROUPING_TASK,
    Fails,
    Holds,
    OneGroupObserved,
    TooCold,
    TooFewWarmYet,
    calibrate,
    calibration_repetitions,
    entry_of,
)
from tasks.shared.ci_timing.stratum import Stratum
from tests.unit.tasks.shared.ci_timing.calibration_doubles import (
    SLUG,
    STAND_IN_TASK,
    draw,
    oppositely_ordered_draw,
    repetition_job,
    runs_holding,
)

UBUNTU = Stratum(os=OperatingSystem.UBUNTU, cpus=None)
MACOS = Stratum(os=OperatingSystem.MACOS, cpus=3)
MACOS_INTEL = Stratum(os=OperatingSystem.MACOS_INTEL, cpus=None)


def _entry(
    stratum: Stratum = UBUNTU,
    outcome: CalibrationOutcome = CalibrationOutcome.HOLDS,
    names: tuple[str, ...] = ("fast", "slow"),
) -> CalibrationEntry:
    return CalibrationEntry(
        stratum=stratum,
        runner_label="ubuntu-latest",
        probe_checksum=PINNED_CHECKSUM,
        outcome=outcome,
        classifying_part=ProbePart.ALL_CORE,
        why_this_part="all-core is the only part that separates the groups",
        guard_band_seconds=Fraction("0.1"),
        grouping_task=SPEED_GROUPING_TASK,
        experiment=SLUG,
        runs=("1000/1", "1001/1"),
        classes=tuple(
            EntryClass(
                name=name,
                observed=Span(Fraction("1.0") + index, Fraction("1.1") + index),
                class_span=Span(
                    Fraction("0.9") + index, Fraction("1.2") + index
                ),
            )
            for index, name in enumerate(names)
        ),
    )


def _result(
    jobs,
    stratum=UBUNTU,
    toward_the_target=None,
    grouping_task=SPEED_GROUPING_TASK,
):
    return calibrate(
        calibration_repetitions(runs_holding(jobs), stratum, grouping_task),
        toward_the_target,
    )


class TestWritingAndLoading:
    def test_an_absent_file_is_no_calibration(self, tmp_path):
        loaded = load_calibration_file(tmp_path / "absent.toml")

        assert loaded.entries == ()
        assert loaded.entry_for(UBUNTU) is None

    def test_a_loaded_file_names_its_path_and_digest(self, tmp_path):
        path = tmp_path / "calibration.toml"
        write_calibration_entry(path, _entry())

        loaded = load_calibration_file(path)

        assert loaded.path == str(path.resolve())
        assert loaded.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()

    def test_an_absent_file_has_no_digest(self, tmp_path):
        assert load_calibration_file(tmp_path / "absent.toml").sha256 is None

    def test_writing_then_loading_round_trips_exact_decimals(self, tmp_path):
        path = tmp_path / "calibration.toml"
        entry = dataclasses.replace(
            _entry(), guard_band_seconds=Fraction("0.1000000000000000055")
        )

        replaced = write_calibration_entry(path, entry)

        assert replaced is None
        assert load_calibration_file(path).entry_for(UBUNTU) == entry
        assert 'guard_band_seconds = "0.1000000000000000055"' in (
            path.read_text()
        )
        assert f'probe_checksum = "{PINNED_CHECKSUM}"' in path.read_text()

    def test_a_macos_entry_keeps_its_cpu_count(self, tmp_path):
        path = tmp_path / "calibration.toml"
        entry = _entry(MACOS)

        write_calibration_entry(path, entry)

        assert load_calibration_file(path).entry_for(MACOS) == entry
        assert load_calibration_file(path).entry_for(UBUNTU) is None

    def test_writing_one_stratum_keeps_anothers_table(self, tmp_path):
        path = tmp_path / "calibration.toml"
        write_calibration_entry(path, _entry(MACOS))

        write_calibration_entry(path, _entry(UBUNTU))

        loaded = load_calibration_file(path)
        assert loaded.entry_for(MACOS) == _entry(MACOS)
        assert loaded.entry_for(UBUNTU) == _entry(UBUNTU)

    def test_replacing_an_entry_returns_what_it_replaced(self, tmp_path):
        path = tmp_path / "calibration.toml"
        write_calibration_entry(path, _entry())
        one_group = _entry(
            outcome=CalibrationOutcome.ONE_GROUP_OBSERVED,
            names=("one group",),
        )

        replaced = write_calibration_entry(path, one_group)

        assert replaced == ReplacedEntry(
            outcome=CalibrationOutcome.HOLDS, class_names=("fast", "slow")
        )
        assert load_calibration_file(path).entries == (one_group,)


_VALID = """\
format_version = 1

[[stratum]]
os = "ubuntu"
runner_label = "ubuntu-latest"
probe_checksum = "a072f0b89bc11f33"
outcome = "holds"
classifying_part = "all-core"
why_this_part = "all-core is the only part that separates the groups"
guard_band_seconds = "0.1"
grouping_task = "test:integration:release-guard"
experiment = "speed-calibration-ubuntu-1"
runs = ["1000/1"]

[[stratum.class]]
name = "one group"
observed_lowest_seconds = "1.0"
observed_highest_seconds = "1.1"
lowest_seconds = "0.9"
highest_seconds = "1.2"
"""


def _second_class(lowest: str, highest: str) -> str:
    return f"""
[[stratum.class]]
name = "another group"
observed_lowest_seconds = "{lowest}"
observed_highest_seconds = "{highest}"
lowest_seconds = "{lowest}"
highest_seconds = "{highest}"
"""


class TestRefusals:
    def test_classes_fastest_first_with_spans_apart_load(self, tmp_path):
        path = tmp_path / "calibration.toml"
        path.write_text(_VALID + _second_class("1.3", "1.5"))

        [entry] = load_calibration_file(path).entries

        assert entry.class_names == ("one group", "another group")

    def test_the_valid_example_loads(self, tmp_path):
        path = tmp_path / "calibration.toml"
        path.write_text(_VALID)

        [entry] = load_calibration_file(path).entries

        assert entry.classes[0].class_span == Span(
            Fraction("0.9"), Fraction("1.2")
        )

    @pytest.mark.parametrize(
        ("text", "named"),
        [
            (_VALID.replace("format_version = 1", "format_version = 2"), "2"),
            (_VALID.replace("format_version = 1\n", ""), "format_version"),
            (_VALID + "colour = 1\n", "colour"),
            (
                _VALID.replace('os = "ubuntu"', 'os = "ubuntu"\nshade = 1'),
                "shade",
            ),
            (
                _VALID.replace('name = "one group"', 'name = "x"\nhue = 1'),
                "hue",
            ),
            (
                _VALID + _VALID.split("\n", 2)[2],
                "more than once",
            ),
            (_VALID.replace('runner_label = "ubuntu-latest"\n', ""), "runner"),
            (_VALID.replace('"0.1"', '"0.1s"'), "0.1s"),
            (_VALID.replace('"0.1"', "0.1"), "guard_band_seconds"),
            (_VALID.replace('"holds"', '"wobbles"'), "wobbles"),
            (_VALID.replace('"all-core"', '"gpu"'), "gpu"),
            (_VALID.replace('os = "ubuntu"', 'os = "macos"'), "cpus"),
            ("[[stratum]\n", "not TOML"),
            (_VALID + _second_class("1.2", "1.5"), "fastest first"),
            (_VALID + _second_class("0.1", "0.5"), "fastest first"),
            (
                _VALID.replace(
                    'lowest_seconds = "0.9"', 'lowest_seconds = "1.3"'
                ),
                "lowest above its highest",
            ),
        ],
    )
    def test_a_malformed_file_is_refused_naming_it(self, tmp_path, text, named):
        path = tmp_path / "calibration.toml"
        path.write_text(text)

        with pytest.raises(UnreadableCalibrationFileError) as refusal:
            load_calibration_file(path)

        assert str(path) in str(refusal.value)
        assert named in str(refusal.value)

    def test_writing_over_a_malformed_file_is_refused(self, tmp_path):
        path = tmp_path / "calibration.toml"
        path.write_text(_VALID + "colour = 1\n")

        with pytest.raises(UnreadableCalibrationFileError):
            write_calibration_entry(path, _entry())

        assert path.read_text() == _VALID + "colour = 1\n"


def _two_groups():
    return draw({800.0: [1.0] * 10, 1000.0: [1.5] * 10})


class TestEntryOf:
    def test_holds_yields_its_entry(self):
        result = _result(_two_groups())
        assert isinstance(result, Holds)

        entry = entry_of(result, UBUNTU, SLUG)

        assert entry is not None
        assert entry.outcome is CalibrationOutcome.HOLDS
        assert entry.stratum == UBUNTU
        assert entry.runner_label == "ubuntu-latest"
        assert entry.probe_checksum == PINNED_CHECKSUM
        assert entry.classifying_part is ProbePart.ALL_CORE
        assert entry.why_this_part == result.why
        assert entry.guard_band_seconds == Fraction("0.1")
        assert entry.grouping_task == SPEED_GROUPING_TASK
        assert entry.experiment == SLUG
        assert entry.runs == tuple(f"{1000 + n}/1" for n in range(20))
        assert [each.name for each in entry.classes] == ["fast", "slow"]
        assert entry.classes[0].observed == Span(Fraction(1), Fraction(1))
        assert entry.classes[0].class_span == Span(
            Fraction("0.9"), Fraction("1.1")
        )

    def test_the_entry_names_the_chosen_grouping_task(self):
        result = _result(oppositely_ordered_draw(), grouping_task=STAND_IN_TASK)

        entry = entry_of(result, UBUNTU, SLUG)

        assert entry is not None
        assert entry.grouping_task == "build:stand-in"

    def test_one_group_observed_yields_an_entry_on_ubuntu(self):
        result = _result(draw({900.0: [1.0] * 20}))
        assert isinstance(result, OneGroupObserved)

        entry = entry_of(result, UBUNTU, SLUG)

        assert entry is not None
        assert entry.outcome is CalibrationOutcome.ONE_GROUP_OBSERVED
        assert [each.name for each in entry.classes] == ["one group"]

    @pytest.mark.parametrize(
        ("stratum", "label"),
        [(MACOS, "macos-latest"), (MACOS_INTEL, "macos-15-intel")],
    )
    def test_one_group_observed_on_macos_yields_nothing(self, stratum, label):
        jobs = [
            repetition_job(
                number,
                os=stratum.os,
                cpus=stratum.cpus,
                labels=(label,),
            )
            for number in range(1, 21)
        ]
        result = _result(jobs, stratum)
        assert isinstance(result, OneGroupObserved)

        assert entry_of(result, stratum, SLUG) is None

    def test_fails_yields_nothing(self):
        result = _result(draw({800.0: [1.0] * 10, 1000.0: [1.1] * 10}))
        assert isinstance(result, Fails)

        assert entry_of(result, UBUNTU, SLUG) is None

    def test_too_few_warm_yet_yields_nothing(self):
        result = _result([repetition_job(1)])
        assert isinstance(result, TooFewWarmYet)

        assert entry_of(result, UBUNTU, SLUG) is None

    def test_too_cold_yields_nothing(self):
        result = _result(
            [repetition_job(number, warm=False) for number in range(1, 41)]
        )
        assert isinstance(result, TooCold)

        assert entry_of(result, UBUNTU, SLUG) is None
