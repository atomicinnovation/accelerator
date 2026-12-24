import hashlib
import re
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum, unique
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import Final, Self

import tomlkit
from tomlkit.items import Table

from tasks.shared.ci_log_contract import ProbePart
from tasks.shared.ci_timing.errors import UnreadableCalibrationFileError
from tasks.shared.ci_timing.record import OperatingSystem
from tasks.shared.ci_timing.shown_path import shown_path
from tasks.shared.ci_timing.stratum import Stratum
from tasks.shared.files import atomic_write_text

RUNNER_SPEED_CALIBRATION_FILE: Final = Path(__file__).with_name(
    "runner_speed_calibration.toml"
)
CALIBRATION_FORMAT_VERSION: Final = 1

_DECIMAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
_FILE_KEYS = frozenset({"format_version", "stratum"})
_STRATUM_KEYS = frozenset(
    {
        "os",
        "cpus",
        "runner_label",
        "probe_checksum",
        "outcome",
        "classifying_part",
        "why_this_part",
        "guard_band_seconds",
        "grouping_task",
        "experiment",
        "runs",
        "class",
    }
)
_CLASS_KEYS = frozenset(
    {
        "name",
        "observed_lowest_seconds",
        "observed_highest_seconds",
        "lowest_seconds",
        "highest_seconds",
    }
)


@unique
class CalibrationOutcome(StrEnum):
    HOLDS = "holds"
    ONE_GROUP_OBSERVED = "one group observed"
    FAILS = "fails"


@dataclass(frozen=True, slots=True)
class Span:
    lowest: Fraction
    highest: Fraction

    def widened_by(self, band: Fraction) -> Self:
        return type(self)(self.lowest - band, self.highest + band)


@dataclass(frozen=True, slots=True)
class EntryClass:
    name: str
    observed: Span
    class_span: Span


@dataclass(frozen=True, slots=True)
class CalibrationEntry:
    stratum: Stratum
    runner_label: str
    probe_checksum: str
    outcome: CalibrationOutcome
    classifying_part: ProbePart
    why_this_part: str
    guard_band_seconds: Fraction
    grouping_task: str
    experiment: str
    runs: tuple[str, ...]
    classes: tuple[EntryClass, ...]

    @property
    def class_names(self) -> tuple[str, ...]:
        return tuple(each.name for each in self.classes)


@dataclass(frozen=True, slots=True)
class CalibrationFile:
    entries: tuple[CalibrationEntry, ...]
    path: str
    sha256: str | None

    def entry_for(self, stratum: Stratum) -> CalibrationEntry | None:
        return next(
            (entry for entry in self.entries if entry.stratum == stratum),
            None,
        )


@dataclass(frozen=True, slots=True)
class ReplacedEntry:
    outcome: CalibrationOutcome
    class_names: tuple[str, ...]


def _has_a_finite_decimal(value: Fraction) -> bool:
    denominator = value.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    return denominator == 1


def decimal_text(value: Fraction) -> str:
    if not _has_a_finite_decimal(value):
        raise ValueError(f"{value} has no finite decimal")
    places = 0
    while (value * 10**places).denominator != 1:
        places += 1
    digits = str(abs((value * 10**places).numerator)).rjust(places + 1, "0")
    sign = "-" if value < 0 else ""
    if places == 0:
        return f"{sign}{digits}"
    return f"{sign}{digits[:-places]}.{digits[-places:]}"


@dataclass(frozen=True, slots=True)
class _Table:
    path: Path
    where: str
    fields: Mapping[str, object]

    def refused(self, why: str) -> UnreadableCalibrationFileError:
        return UnreadableCalibrationFileError(
            f"{self.path} is not a runner speed calibration file: "
            f"{self.where} {why}"
        )

    def refuse_unknown(self, known: frozenset[str]) -> None:
        if unknown := self.fields.keys() - known:
            raise self.refused(f"has unknown keys {sorted(unknown)}")

    def value(self, key: str) -> object:
        if key not in self.fields:
            raise self.refused(f"has no {key}")
        return self.fields[key]

    def text(self, key: str) -> str:
        value = self.value(key)
        if not isinstance(value, str):
            raise self.refused(f"gives {key} as {value!r}, not a string")
        return value

    def seconds(self, key: str) -> Fraction:
        value = self.value(key)
        if not isinstance(value, str) or not _DECIMAL.fullmatch(value):
            raise self.refused(
                f"gives {key} as {value!r}, not a decimal string"
            )
        return Fraction(value)

    def member[E: StrEnum](self, kind: type[E], key: str) -> E:
        value = self.text(key)
        try:
            return kind(value)
        except ValueError:
            raise self.refused(
                f"gives {key} as {value!r}, not one of {', '.join(kind)}"
            ) from None

    def tables(self, key: str) -> list[Mapping[str, object]]:
        value = self.fields.get(key, [])
        if not isinstance(value, list) or not all(
            isinstance(each, dict) for each in value
        ):
            raise self.refused(f"gives {key} as {value!r}, not tables")
        return value


def _stratum(table: _Table) -> Stratum:
    system = table.member(OperatingSystem, "os")
    cpus = table.fields.get("cpus")
    if (system is OperatingSystem.MACOS) != (cpus is not None):
        raise table.refused(
            "gives cpus for a stratum other than macos, or no cpus for macos"
        )
    if cpus is not None and (
        not isinstance(cpus, int) or isinstance(cpus, bool) or cpus < 1
    ):
        raise table.refused(f"gives cpus as {cpus!r}, not a CPU count")
    return Stratum(os=system, cpus=cpus)


def _entry_class(table: _Table) -> EntryClass:
    table.refuse_unknown(_CLASS_KEYS)
    return EntryClass(
        name=table.text("name"),
        observed=Span(
            table.seconds("observed_lowest_seconds"),
            table.seconds("observed_highest_seconds"),
        ),
        class_span=Span(
            table.seconds("lowest_seconds"), table.seconds("highest_seconds")
        ),
    )


def _runs(table: _Table) -> tuple[str, ...]:
    runs = table.value("runs")
    if not isinstance(runs, list) or not all(
        isinstance(run, str) for run in runs
    ):
        raise table.refused(f"gives runs as {runs!r}, not run references")
    return tuple(runs)


def _refuse_unordered_classes(
    table: _Table, classes: Sequence[EntryClass]
) -> None:
    for speed_class in classes:
        span = speed_class.class_span
        if span.lowest > span.highest:
            raise table.refused(
                f"gives the class {speed_class.name!r} a lowest above its "
                f"highest"
            )
    for faster, slower in pairwise(classes):
        if faster.class_span.highest >= slower.class_span.lowest:
            raise table.refused(
                f"gives the class {slower.name!r} a span not wholly above "
                f"{faster.name!r}'s; give the classes fastest first, their "
                f"spans apart"
            )


def _entry(table: _Table) -> CalibrationEntry:
    table.refuse_unknown(_STRATUM_KEYS)
    classes = tuple(
        _entry_class(_Table(table.path, f"{table.where}, class {index},", each))
        for index, each in enumerate(table.tables("class"), start=1)
    )
    _refuse_unordered_classes(table, classes)
    return CalibrationEntry(
        stratum=_stratum(table),
        runner_label=table.text("runner_label"),
        probe_checksum=table.text("probe_checksum"),
        outcome=table.member(CalibrationOutcome, "outcome"),
        classifying_part=table.member(ProbePart, "classifying_part"),
        why_this_part=table.text("why_this_part"),
        guard_band_seconds=table.seconds("guard_band_seconds"),
        grouping_task=table.text("grouping_task"),
        experiment=table.text("experiment"),
        runs=_runs(table),
        classes=classes,
    )


def _content(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise UnreadableCalibrationFileError(
            f"{path} cannot be read: {error.strerror}"
        ) from error


def _document(path: Path, content: bytes) -> dict[str, object]:
    try:
        return tomllib.loads(content.decode())
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise UnreadableCalibrationFileError(
            f"{path} is not TOML: {error}"
        ) from error


def load_calibration_file(path: Path) -> CalibrationFile:
    content = _content(path)
    if content is None:
        return CalibrationFile(entries=(), path=shown_path(path), sha256=None)
    document = _document(path, content)
    whole = _Table(path, "the file", document)
    whole.refuse_unknown(_FILE_KEYS)
    version = whole.value("format_version")
    if version != CALIBRATION_FORMAT_VERSION:
        raise whole.refused(
            f"is at format_version {version!r}; only "
            f"{CALIBRATION_FORMAT_VERSION} is read, and a file of another "
            f"version is regenerated, never upgraded"
        )
    entries = tuple(
        _entry(_Table(path, f"stratum {index}", each))
        for index, each in enumerate(whole.tables("stratum"), start=1)
    )
    strata = [entry.stratum for entry in entries]
    if repeated := [each for each in strata if strata.count(each) > 1]:
        raise whole.refused(
            f"names the stratum {repeated[0].os} more than once"
        )
    return CalibrationFile(
        entries=entries,
        path=shown_path(path),
        sha256=hashlib.sha256(content).hexdigest(),
    )


def _class_table(speed_class: EntryClass) -> Table:
    table = tomlkit.table()
    table["name"] = speed_class.name
    table["observed_lowest_seconds"] = decimal_text(speed_class.observed.lowest)
    table["observed_highest_seconds"] = decimal_text(
        speed_class.observed.highest
    )
    table["lowest_seconds"] = decimal_text(speed_class.class_span.lowest)
    table["highest_seconds"] = decimal_text(speed_class.class_span.highest)
    return table


def _entry_table(entry: CalibrationEntry) -> Table:
    table = tomlkit.table()
    table["os"] = str(entry.stratum.os)
    if entry.stratum.cpus is not None:
        table["cpus"] = entry.stratum.cpus
    table["runner_label"] = entry.runner_label
    table["probe_checksum"] = entry.probe_checksum
    table["outcome"] = str(entry.outcome)
    table["classifying_part"] = str(entry.classifying_part)
    table["why_this_part"] = entry.why_this_part
    table["guard_band_seconds"] = decimal_text(entry.guard_band_seconds)
    table["grouping_task"] = entry.grouping_task
    table["experiment"] = entry.experiment
    table["runs"] = list(entry.runs)
    classes = tomlkit.aot()
    for speed_class in entry.classes:
        classes.append(_class_table(speed_class))
    table["class"] = classes
    return table


def write_calibration_entry(
    path: Path, entry: CalibrationEntry
) -> ReplacedEntry | None:
    existing = load_calibration_file(path).entries
    if not existing:
        document = tomlkit.document()
        document["format_version"] = CALIBRATION_FORMAT_VERSION
        document["stratum"] = tomlkit.aot()
    else:
        document = tomlkit.parse(path.read_text())
    strata = document["stratum"]
    position = next(
        (
            index
            for index, each in enumerate(existing)
            if each.stratum == entry.stratum
        ),
        None,
    )
    if position is None:
        strata.append(_entry_table(entry))
    else:
        strata[position] = _entry_table(entry)
    atomic_write_text(path, tomlkit.dumps(document))
    if position is None:
        return None
    replaced = existing[position]
    return ReplacedEntry(replaced.outcome, replaced.class_names)
