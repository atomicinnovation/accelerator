import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from typing import Self

from tasks.shared.build_measurement.comparison import (
    ChangeFromIdle,
    ChangeInPresence,
    MeasuredChange,
    Noise,
    ProcessChange,
    RecordComparison,
)
from tasks.shared.build_measurement.comparison_report import (
    comparison_report,
)
from tasks.shared.build_measurement.measured_build import (
    HostSettings,
    MeasuredBuild,
)
from tasks.shared.build_measurement.record_model import NoReading
from tasks.shared.paths import MEASUREMENTS_RELATIVE

FASTER_LOCAL_BUILDS = "## Faster local builds on macOS"
MEASURED_EFFECT = "### Measured effect"
CHANGE_TABLE_HEADER = ("Step", "Subject", "Change")
INDISTINGUISHABLE_FROM_NOISE = (
    "not distinguishable from noise on the reference host"
)
NOISE_VERDICTS = tuple(
    f"{noise} noise" for noise in (Noise.WITHIN, Noise.BEYOND)
)
NOISE_WORDS = (*NOISE_VERDICTS, "not distinguishable from noise")
FROM_IDLE = "from idle"
RATIO_MARK = "×"
NO_RATIO_FROM_ZERO = " (no ratio from zero)"
REQUIRED_PHRASES = ("on top of the exemption", "carry over to other Macs")
CITED_HOST_FIELDS = ("hostname", "chip", "os_version")
COMMIT_PREFIX_LENGTH = 8
_CITED_RECORD = re.compile(r"^- `(?P<label>[^`]+)`: `(?P<path>[^`]+)`$")


def faster_local_builds_in(contributing: str) -> str:
    start = contributing.index(FASTER_LOCAL_BUILDS)
    end = contributing.find("\n## ", start + len(FASTER_LOCAL_BUILDS))
    return contributing[start : end if end != -1 else None]


def _measured_effect_in(contributing: str) -> str:
    headings = contributing.splitlines().count(MEASURED_EFFECT)
    assert headings == 1, f"expected one '{MEASURED_EFFECT}', found {headings}"
    section = faster_local_builds_in(contributing)
    assert MEASURED_EFFECT in section, (
        f"'{MEASURED_EFFECT}' is not under '{FASTER_LOCAL_BUILDS}'"
    )
    start = section.index(MEASURED_EFFECT)
    end = section.find("\n#", start + len(MEASURED_EFFECT))
    return section[start : end if end != -1 else None]


class UncitableChangeError(AssertionError):
    pass


def _reported(report: str, subject: str) -> str:
    opening = f"{subject}: "
    lines = [
        line.removeprefix(opening)
        for line in report.splitlines()
        if line.startswith(opening)
    ]
    if len(lines) != 1:
        raise UncitableChangeError(
            f"{subject}: expected one report line, found {len(lines)}"
        )
    return lines[0]


def _without_ending(figure: str, ending: str, subject: str) -> str:
    if not figure.endswith(ending):
        raise UncitableChangeError(
            f"{subject}: '{figure}' does not end with '{ending}'; "
            "comparison_report's format has changed"
        )
    return figure.removesuffix(ending)


def _without_verdict(
    report: str, change: MeasuredChange | ChangeFromIdle
) -> str:
    return _without_ending(
        _reported(report, change.name), f", {change.noise} noise", change.name
    )


def _without_no_ratio(figure: str, change: ChangeFromIdle) -> str:
    return _without_ending(figure, NO_RATIO_FROM_ZERO, change.name)


@dataclass(frozen=True, slots=True)
class ConditionStep:
    previous: HostSettings
    current: HostSettings

    @classmethod
    def of(cls, comparison: RecordComparison) -> Self:
        return cls(comparison.previous_label, comparison.current_label)

    def __str__(self) -> str:
        return f"{self.previous} → {self.current}"


CONDITION_STEPS = (
    ConditionStep(HostSettings.NONE, HostSettings.DEVTOOLS),
    ConditionStep(
        HostSettings.DEVTOOLS, HostSettings.DEVTOOLS_AND_IDE_EXCLUSION
    ),
)
CONDITION_LABELS = tuple(
    dict.fromkeys(
        settings
        for step in CONDITION_STEPS
        for settings in (step.previous, step.current)
    )
)


def subject_changes(
    comparison: RecordComparison,
) -> tuple[ProcessChange, ...]:
    return (comparison.wall_clock, *comparison.processes)


def _noise_phrases(noise: Noise) -> tuple[str, ...]:
    if noise is Noise.WITHIN:
        return (INDISTINGUISHABLE_FROM_NOISE,)
    return ()


@dataclass(frozen=True, slots=True)
class Citation:
    subject: str
    figure: str
    required_phrases: tuple[str, ...] = ()
    forbidden_phrases: tuple[str, ...] = NOISE_WORDS

    @classmethod
    def of(cls, change: ProcessChange, report: str) -> Self:
        match change:
            case (
                MeasuredChange(noise=Noise.UNJUDGED)
                | ChangeFromIdle(noise=Noise.UNJUDGED)
            ):
                raise UncitableChangeError(f"{change.name}: noise is unjudged")
            case MeasuredChange():
                return cls(
                    change.name,
                    _without_verdict(report, change),
                    required_phrases=_noise_phrases(change.noise),
                )
            case ChangeFromIdle():
                return cls(
                    change.name,
                    _without_no_ratio(_without_verdict(report, change), change),
                    required_phrases=(FROM_IDLE, *_noise_phrases(change.noise)),
                    forbidden_phrases=(RATIO_MARK, *NOISE_WORDS),
                )
            case ChangeInPresence():
                return cls(
                    change.name,
                    _reported(report, change.name),
                    forbidden_phrases=(RATIO_MARK, *NOISE_WORDS),
                )
            case _:
                raise UncitableChangeError(
                    f"{change.name}: no citation for {type(change).__name__}"
                )

    @property
    def expected_cell(self) -> str:
        return " ".join((self.figure, *self.required_phrases))

    def miscitations(self, cell: str) -> list[str]:
        problems = []
        if not cell.startswith(self.figure):
            problems.append(
                f"{self.subject}: expected the cell to start with "
                f"'{self.figure}', found '{cell}'"
            )
        problems.extend(
            f"{self.subject}: missing '{phrase}'"
            for phrase in self.required_phrases
            if phrase not in cell
        )
        unrequired = cell
        for phrase in self.required_phrases:
            unrequired = unrequired.replace(phrase, "")
        problems.extend(
            f"{self.subject}: '{phrase}' is not allowed in this cell"
            for phrase in self.forbidden_phrases
            if phrase in unrequired
        )
        return problems


def _host_settings_cited_by(line: str, label: str) -> HostSettings:
    labels = [str(each) for each in HostSettings]
    assert label in labels, (
        f"'{line}' cites '{label}', not one of: {', '.join(labels)}"
    )
    return HostSettings(label)


def _cited_records_in(subsection: str) -> dict[HostSettings, Path]:
    records: dict[HostSettings, Path] = {}
    for line in subsection.splitlines():
        cited = _CITED_RECORD.match(line)
        if cited is None:
            continue
        settings = _host_settings_cited_by(line, cited["label"])
        assert settings not in records, f"'{settings}' is cited twice"
        records[settings] = Path(cited["path"])
    return records


def _tables_in(subsection: str) -> list[list[str]]:
    return [
        list(lines)
        for in_table, lines in groupby(
            subsection.splitlines(), key=lambda line: line.startswith("|")
        )
        if in_table
    ]


def _cells_of(row: str) -> tuple[str, ...]:
    inner = row.strip().removeprefix("|").removesuffix("|")
    return tuple(cell.strip() for cell in inner.split("|"))


def _change_table_in(subsection: str) -> dict[tuple[str, str], str]:
    tables = _tables_in(subsection)
    assert len(tables) == 1, f"expected one change table, found {len(tables)}"
    header, _delimiter, *rows = tables[0]
    assert _cells_of(header) == CHANGE_TABLE_HEADER, (
        f"the change table's header is {_cells_of(header)}, "
        f"not {CHANGE_TABLE_HEADER}"
    )
    changes: dict[tuple[str, str], str] = {}
    for row in rows:
        cells = _cells_of(row)
        assert len(cells) == len(CHANGE_TABLE_HEADER), (
            f"'{row}' has {len(cells)} cells, not {len(CHANGE_TABLE_HEADER)}"
        )
        step, subject, change = cells
        assert (step, subject) not in changes, (
            f"'{step}' has two rows for '{subject}'"
        )
        changes[step, subject] = change
    return changes


@dataclass(frozen=True, slots=True)
class MeasuredEffect:
    text: str
    records: Mapping[HostSettings, Path]
    changes: Mapping[tuple[str, str], str]

    @classmethod
    def of(cls, contributing: str) -> Self:
        subsection = _measured_effect_in(contributing)
        return cls(
            subsection,
            _cited_records_in(subsection),
            _change_table_in(subsection),
        )

    @property
    def prose(self) -> str:
        return " ".join(self.text.split())

    @property
    def regeneration_hint(self) -> str:
        commands = (
            "  mise run measure:compare-builds -- "
            f"{self.records[step.previous]} {self.records[step.current]}"
            for step in CONDITION_STEPS
            if {step.previous, step.current} <= self.records.keys()
        )
        return "\n".join(("Regenerate each step's rows with:", *commands))

    def miscitations(
        self, comparisons: Sequence[RecordComparison]
    ) -> list[str]:
        judged = {str(ConditionStep.of(each)) for each in comparisons}
        return [
            *(
                miscitation
                for comparison in comparisons
                for miscitation in self._step_miscitations(comparison)
            ),
            *(
                f"{step} | {subject}: no comparison covers this step"
                for step, subject in self.changes
                if step not in judged
            ),
        ]

    def _step_miscitations(self, comparison: RecordComparison) -> Iterator[str]:
        step = str(ConditionStep.of(comparison))
        report = comparison_report(comparison)
        changes = subject_changes(comparison)
        for change in changes:
            for miscitation in self._subject_miscitations(step, change, report):
                yield f"{step} | {miscitation}"
        subjects = {change.name for change in changes}
        for row_step, subject in self.changes:
            if row_step == step and subject not in subjects:
                yield f"{step} | {subject}: not a subject of the comparison"

    def _subject_miscitations(
        self, step: str, change: ProcessChange, report: str
    ) -> list[str]:
        try:
            citation = Citation.of(change, report)
        except UncitableChangeError as uncitable:
            return [str(uncitable)]
        cell = self.changes.get((step, change.name))
        if cell is None:
            return [
                f"{change.name}: no row; add "
                f"| {step} | {change.name} | {citation.expected_cell} |"
            ]
        return citation.miscitations(cell)

    def record_miscitations(
        self, records: Mapping[HostSettings, MeasuredBuild]
    ) -> list[str]:
        return [
            *self._label_miscitations(),
            *self._path_miscitations(),
            *_host_settings_miscitations(records),
            *self._commit_miscitations(records),
            *self._host_miscitations(records),
        ]

    def missing_phrases(self) -> list[str]:
        return [
            phrase for phrase in REQUIRED_PHRASES if phrase not in self.prose
        ]

    def _label_miscitations(self) -> Iterator[str]:
        if self.records.keys() != set(CONDITION_LABELS):
            yield (
                f"the section cites {_listed(self.records)}, "
                f"not {_listed(CONDITION_LABELS)}"
            )

    def _path_miscitations(self) -> Iterator[str]:
        for label, path in self.records.items():
            if path.parent != MEASUREMENTS_RELATIVE:
                yield f"'{label}' cites {path}, outside {MEASUREMENTS_RELATIVE}"

    def _commit_miscitations(
        self, records: Mapping[HostSettings, MeasuredBuild]
    ) -> Iterator[str]:
        commits = tuple(
            dict.fromkeys(record.commit.id for record in records.values())
        )
        if len(commits) != 1:
            yield (
                "the cited records are at different commits: "
                f"{', '.join(commits)}"
            )
            return
        prefix = commits[0][:COMMIT_PREFIX_LENGTH]
        if prefix not in self.prose:
            yield f"the section does not name commit '{prefix}'"

    def _host_miscitations(
        self, records: Mapping[HostSettings, MeasuredBuild]
    ) -> Iterator[str]:
        for field in CITED_HOST_FIELDS:
            readings = {
                label: getattr(record.host, field)
                for label, record in records.items()
            }
            for label, reading in readings.items():
                if isinstance(reading, NoReading):
                    yield f"'{label}' has no reading of the host's {field}"
            read = dict.fromkeys(
                reading
                for reading in readings.values()
                if not isinstance(reading, NoReading)
            )
            for reading in read:
                if reading not in self.prose:
                    yield (
                        f"the section does not name the host's {field} "
                        f"'{reading}'"
                    )


def _listed(labels: Iterable[HostSettings]) -> str:
    return ", ".join(labels)


def _host_settings_miscitations(
    records: Mapping[HostSettings, MeasuredBuild],
) -> Iterator[str]:
    for label, record in records.items():
        measured_with = record.conditions.host_settings
        if measured_with != label:
            yield f"'{label}' cites a record measured with '{measured_with}'"
