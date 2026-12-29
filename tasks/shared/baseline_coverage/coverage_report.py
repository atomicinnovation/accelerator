from collections.abc import Callable, Iterable, Iterator, Sequence

from tasks.shared.baseline_coverage.coverage import Coverage, CoverageSources
from tasks.shared.baseline_coverage.coverage_document import (
    CheckMapping,
    CheckNotRunAtBaseline,
    CountedRun,
    CoverageDocument,
    FallenLaneCount,
    FoundIn,
    Losses,
    MalformedEntry,
    MissingCheck,
    MissingReference,
    NamedCommitEntry,
    NotRunMarker,
    ReadingEntry,
    RecordOrigin,
    ReferenceMapping,
    RunListedApart,
    RunNotRead,
    coverage_document,
)

_ITEM = "  "
_DETAIL = "    "
_MAPPED = "    "
_MAPPED_DETAIL = "      "


def _section[T](
    heading: str, entries: Sequence[T], lines: Callable[[T], Iterable[str]]
) -> Iterator[str]:
    if not entries:
        yield f"{heading}: none"
        return
    yield f"{heading}:"
    for entry in entries:
        yield from lines(entry)


def _counted_run(run: CountedRun) -> Iterator[str]:
    counted = f"{_ITEM}{run.run} ({run.place})"
    if run.only_for_the_inventory:
        counted += ", only for what the inventory takes from it"
    yield counted


def _run_listed_apart(run: RunListedApart) -> Iterator[str]:
    yield f"{_ITEM}{run.run}"
    yield from (f"{_DETAIL}{reason}" for reason in run.reasons)
    yield from (
        f"{_DETAIL}does not count for {check}"
        for check in run.checks_not_counted
    )
    yield from (
        f"{_DETAIL}job not completed: {job}" for job in run.jobs_not_completed
    )


def _run_not_read(run: RunNotRead) -> Iterator[str]:
    yield f"{_ITEM}{run.run}: {run.error}"


def _malformed(entry: MalformedEntry) -> Iterator[str]:
    yield (
        f"{_ITEM}{entry.section}: {entry.entry}: {entry.field}: {entry.problem}"
    )


def _judged(named: NamedCommitEntry) -> str:
    if named.reason is None:
        return str(named.verdict)
    return f"{named.verdict}, {named.reason}"


def _from(named: NamedCommitEntry) -> str:
    if isinstance(named.origin, RecordOrigin):
        return f"recorded in {named.origin.entry}"
    return "argument"


def _named_commit(named: NamedCommitEntry) -> Iterator[str]:
    yield (
        f"{_ITEM}{named.kind} {named.reference} at {named.commit}: "
        f"{_judged(named)} ({_from(named)})"
    )


def _reading(reading: ReadingEntry) -> Iterator[str]:
    yield (
        f"{_ITEM}in {reading.run}, job {reading.job}, {reading.subject} not "
        f"reported: {reading.reason}"
    )


def _found_on(oses: Sequence[str], indent: str) -> Iterator[str]:
    if oses:
        yield f"{indent}found on {', '.join(oses)}"


def _missing_reference(missing: MissingReference) -> Iterator[str]:
    yield f"{_ITEM}{missing.reference}"
    yield from _found_on(missing.found_on, _DETAIL)
    yield from (f"{_DETAIL}{reason}" for reason in missing.reasons)


def _missing_check(missing: MissingCheck) -> Iterator[str]:
    yield f"{_ITEM}{missing.check}"
    yield from (f"{_DETAIL}{reason}" for reason in missing.reasons)


def _fallen(fallen: FallenLaneCount) -> Iterator[str]:
    count = (
        f"not reported ({fallen.not_reported})"
        if fallen.count is None
        else f"{fallen.count} below {fallen.expected}"
    )
    yield f"{_ITEM}{fallen.leaf} on {fallen.os} in run {fallen.run}: {count}"


def _marker(marker: NotRunMarker) -> str:
    step = "" if marker.step is None else f", step {marker.step}"
    condition = "" if marker.condition is None else f" (if: {marker.condition})"
    needs = f" (needs {', '.join(marker.needs)})" if marker.needs else ""
    return (
        f"in {marker.place}, job {marker.job}{step}: {marker.reason}"
        f"{condition}{needs}"
    )


def _not_run(not_run: CheckNotRunAtBaseline) -> Iterator[str]:
    yield f"{_ITEM}{not_run.check}"
    yield from (f"{_DETAIL}{_marker(marker)}" for marker in not_run.markers)


def _verdict(holds: bool, losses: Losses) -> str:
    if holds:
        return "Coverage: holds"
    return (
        f"Coverage: lost (missing references {losses.missing_references}, "
        f"missing checks {losses.missing_checks}, "
        f"fallen lane counts {losses.fallen_lane_counts}, "
        f"malformed entries {losses.malformed_entries}, "
        f"runs not read {losses.runs_not_read})"
    )


def _where(found: FoundIn) -> str:
    jobs = "job" if len(found.jobs) == 1 else "jobs"
    return (
        f"found in {found.run} ({found.place}) on {found.os}, "
        f"{jobs} {', '.join(found.jobs)}"
    )


def _entries(entries: Sequence[str]) -> Iterator[str]:
    yield from (f"{_MAPPED_DETAIL}entry: {entry}" for entry in entries)


def _reference_mapping(mapped: ReferenceMapping) -> Iterator[str]:
    yield f"{_MAPPED}{mapped.reference}: {mapped.accounting}"
    yield from _entries(mapped.entries)
    if (named := mapped.named_commit) is not None:
        yield f"{_MAPPED_DETAIL}named commit: {named.kind} at {named.commit}"
        if isinstance(named.origin, RecordOrigin):
            yield f"{_MAPPED_DETAIL}recorded in: {named.origin.entry}"
    yield from (f"{_MAPPED_DETAIL}{_where(found)}" for found in mapped.found_in)
    yield from (
        f"{_MAPPED_DETAIL}replacement {replaced.replacement} {_where(found)}"
        for replaced in mapped.replacements
        for found in replaced.found_in
    )
    yield from _found_on(mapped.found_on, _MAPPED_DETAIL)
    yield from (f"{_MAPPED_DETAIL}{reason}" for reason in mapped.reasons)


def _check_mapping(mapped: CheckMapping) -> Iterator[str]:
    yield f"{_MAPPED}{mapped.check}: {mapped.accounting}"
    yield from _entries(mapped.entries)
    yield from (f"{_MAPPED_DETAIL}{_where(found)}" for found in mapped.found_in)
    yield from (
        f"{_MAPPED_DETAIL}{_marker(marker)}" for marker in mapped.markers
    )
    yield from (f"{_MAPPED_DETAIL}{reason}" for reason in mapped.reasons)


def _lines(document: CoverageDocument) -> Iterator[str]:
    yield f"Baseline inventory: {document.inventory}"
    yield f"Baseline commit: {document.baseline_commit}"
    yield f"Gate-change ledger: {document.ledger}"
    yield from _section("Runs counted", document.runs_counted, _counted_run)
    yield from _section(
        "Runs listed apart", document.runs_listed_apart, _run_listed_apart
    )
    yield from _section("Runs not read", document.runs_not_read, _run_not_read)
    yield from _section(
        "Malformed ledger entries", document.malformed_entries, _malformed
    )
    yield from _section("Named commits", document.named_commits, _named_commit)
    yield from _section(
        "Readings not reported", document.readings_not_reported, _reading
    )
    yield from _section(
        "Missing references", document.missing_references, _missing_reference
    )
    yield from _section(
        "Missing checks", document.missing_checks, _missing_check
    )
    yield from _section(
        "Fallen lane counts", document.fallen_lane_counts, _fallen
    )
    yield from _section(
        "Checks not run at the baseline",
        document.checks_not_run_at_baseline,
        _not_run,
    )
    if (mapping := document.mapping) is not None:
        yield "Mapping:"
        yield "  References:"
        for reference in mapping.references:
            yield from _reference_mapping(reference)
        yield "  Checks:"
        for check in mapping.checks:
            yield from _check_mapping(check)
    yield _verdict(document.holds, document.losses)


def coverage_report(
    coverage: Coverage, sources: CoverageSources, *, mapping: bool
) -> str:
    document = coverage_document(coverage, sources, mapping=mapping)
    return "".join(f"{line}\n" for line in _lines(document))
