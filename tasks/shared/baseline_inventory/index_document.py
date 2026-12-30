import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import datetime, timedelta
from typing import Final

from tasks.shared.baseline_inventory.api_budget import (
    HOURLY_REQUEST_LIMIT,
    BusiestHour,
)
from tasks.shared.baseline_inventory.assembly import (
    AssembledInventory,
    InventoryIndex,
    ListingSlice,
)
from tasks.shared.baseline_inventory.choices import (
    AncestryMarker,
    ApiRead,
    Improvement,
    Merged,
    RecordedChoices,
)
from tasks.shared.baseline_inventory.figures import (
    CriticalPathSection,
    OffThreeCpuRun,
    PipelineFigures,
    StratumFigures,
    figure_text,
)
from tasks.shared.baseline_inventory.job_listings import (
    JobListing,
    PipelineJobs,
    ScheduledWorkflowJobs,
)
from tasks.shared.baseline_inventory.overlaps import ContendingSpan
from tasks.shared.baseline_inventory.saved_evidence import (
    ListingScope,
    SavedFile,
)
from tasks.shared.ci_timing.baseline_inventory import (
    INVENTORY_FILE_NAME,
    INVENTORY_FORMAT_VERSION,
    AttemptId,
    BaselineInventory,
    CheckKey,
    LaneKey,
    MiseTaskCheck,
    NotRun,
    Pipeline,
    StepAttribution,
    StepCommandCheck,
    escaped_field,
    lane_order,
    leaf_tests_directory,
    run_and_attempt,
)
from tasks.shared.ci_timing.comparison import (
    ExactSpread,
)
from tasks.shared.ci_timing.exact_arithmetic import exactly
from tasks.shared.ci_timing.figure_gathering import SetLeftOut
from tasks.shared.ci_timing.record import (
    CriticalPath,
    ExecutedTest,
    MainCriticalPath,
    NotReported,
    OperatingSystem,
    PullRequestCriticalPath,
    Reading,
    RunCriticalPath,
    RustCache,
    RustCacheRestore,
    WorkflowCriticalPath,
)
from tasks.shared.ci_timing.stratum import Stratum

INDEX_FORMAT_VERSION: Final = 3
INDEX_FILE_NAME: Final = "PP-1014-baseline-inventory.md"

_NOTHING_TO_LIST: Final = "None."
_EVERY_RUN: Final = "every run"
_PATH_STEP: Final = " → "
_UTC: Final = timedelta(0)
_BACKTICKS: Final = re.compile(r"`+")
_SPREAD_HEADERS: Final = ("Median", "Minimum", "Maximum", "Values")


def _cell(text: str) -> str:
    if "|" in text or text.splitlines() != [text]:
        return escaped_field(text)
    return text


def _code(text: str) -> str:
    shown = _cell(text)
    longest = max((len(run) for run in _BACKTICKS.findall(shown)), default=0)
    fence = "`" * (longest + 1)
    padding = " " if shown.startswith("`") or shown.endswith("`") else ""
    return f"{fence}{padding}{shown}{padding}{fence}"


def _instant(at: datetime) -> str:
    text = at.isoformat()
    if at.utcoffset() == _UTC:
        return f"{text.removesuffix('+00:00')}Z"
    return text


def _reading[T](reading: Reading[T], shown: Callable[[T], str]) -> str:
    if isinstance(reading, NotReported):
        return f"not reported ({reading.reason})"
    return shown(reading.value)


def _seconds(value: float) -> str:
    return figure_text(exactly(value))


def _spread(spread: ExactSpread) -> tuple[str, ...]:
    return (
        figure_text(spread.median),
        figure_text(spread.minimum),
        figure_text(spread.maximum),
        str(spread.values),
    )


def _lane(lane: LaneKey) -> tuple[str, str]:
    return (_code(lane.leaf), str(lane.os))


def _identity(test: ExecutedTest) -> str:
    if test.pass_label is None:
        return _code(test.name)
    return _code(f"[{test.pass_label}] {test.name}")


def _yes_or_no(answer: bool) -> str:
    return "yes" if answer else "no"


class _Document:
    def __init__(self) -> None:
        self._blocks: list[str] = []

    def heading(self, level: int, text: str) -> None:
        self._blocks.append(f"{'#' * level} {text}")

    def paragraph(self, text: str) -> None:
        self._blocks.append(text)

    def table(
        self, headers: Sequence[str], rows: Iterable[Sequence[str]]
    ) -> None:
        body = [f"| {' | '.join(row)} |" for row in rows]
        if not body:
            self.paragraph(_NOTHING_TO_LIST)
            return
        self._blocks.append(
            "\n".join(
                [
                    f"| {' | '.join(headers)} |",
                    f"|{'|'.join('---' for _ in headers)}|",
                    *body,
                ]
            )
        )

    def text(self) -> str:
        return "\n\n".join(self._blocks) + "\n"


def _header(document: _Document, choices: RecordedChoices) -> None:
    document.heading(1, "PP-1014 baseline inventory")
    document.paragraph(
        f"Inventory format version {INVENTORY_FORMAT_VERSION}, index format "
        f"version {INDEX_FORMAT_VERSION}."
    )
    document.paragraph(
        f"Generated, with the inventory file {_code(INVENTORY_FILE_NAME)} "
        f"and its per-leaf test files under "
        f"{_code(f'{leaf_tests_directory(INVENTORY_FILE_NAME)}/')}, by "
        f"`mise run measure:baseline-inventory` from the saved copies and "
        f"the recorded choices; never edit it by hand. With `--check` the "
        f"task confirms that all of them still regenerate."
    )
    document.paragraph(f"Repository: {_cell(choices.repository)}.")


def _the_set(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    document.heading(3, "Runs in the set")
    document.table(
        ("Run", "Pipeline", "Commit", "Attempt time"),
        (
            (
                run.run,
                str(Pipeline.of(run.event)),
                _code(run.commit),
                _instant(index.attempt_times[run.run]),
            )
            for run in inventory.runs
        ),
    )


def _runs_left_out(document: _Document, choices: RecordedChoices) -> None:
    document.heading(3, "Runs left out")
    document.table(
        ("Run", "Reason"),
        (
            (entry.run, str(entry.reason))
            for entry in sorted(
                choices.runs_left_out,
                key=lambda entry: run_and_attempt(entry.run),
            )
        ),
    )


def _runtime_pin_guard_run(
    document: _Document, inventory: BaselineInventory, workflow: str
) -> None:
    run = inventory.runtime_pin_guard_run
    document.heading(3, f"The {_code(workflow)} run")
    document.table(
        ("Run", "Event", "Commit"),
        [(run.run, str(run.event), _code(run.commit))],
    )


def _window(document: _Document, index: InventoryIndex) -> None:
    opening = index.choices.window_opening
    document.heading(3, "Window")
    document.paragraph(
        f"The window opens with run {opening.opening_run}, the first to "
        f"contain {_cell(opening.opening_marker)}, at "
        f"{_instant(index.window.start)}."
    )


def _pull_request(number: int | None) -> str:
    return "none" if number is None else f"#{number}"


def _improvements(
    document: _Document, improvements: Sequence[Improvement]
) -> None:
    document.heading(3, "Improvements checked")
    document.table(
        ("Number", "Item", "Pull request"),
        (
            (
                str(improvement.number),
                _cell(improvement.item),
                _pull_request(improvement.pull_request),
            )
            for improvement in sorted(
                improvements, key=lambda improvement: improvement.number
            )
        ),
    )


def _scope(scope: ListingScope) -> str:
    return str(scope) if scope.workflow_file is None else _code(str(scope))


def _listing_slices(
    document: _Document, slices: Sequence[ListingSlice]
) -> None:
    document.heading(3, "Listing slices")
    document.table(
        ("Slice", "Scope", "Created", "Read at"),
        (
            (
                _cell(each.name),
                _scope(each.scope),
                str(each.created),
                _instant(each.read_at),
            )
            for each in slices
        ),
    )


def _improvement(document: _Document, index: InventoryIndex) -> None:
    choices = index.choices
    listing = choices.listing
    document.heading(3, "Cut-off")
    document.paragraph(
        f"The cut-off is {_instant(choices.cut_off)}. The runs were listed "
        f"at {_instant(listing.taken_at)}."
    )
    workflows = ", ".join(
        _code(each) for each in sorted(listing.contending_workflows)
    )
    files = ", ".join(_cell(each) for each in sorted(listing.files))
    document.paragraph(
        f"Listings read: {files}. Contending workflows: {workflows or 'none'}."
    )
    _listing_slices(document, index.listing_slices)
    document.heading(3, "First improvement merge")
    merge = choices.first_improvement_merge
    if merge is None:
        document.paragraph("No improvement merged.")
    else:
        document.table(
            ("Item", "Commit", "Merged at"),
            [
                (
                    _cell(merge.item),
                    _code(merge.commit),
                    _instant(merge.merged_at),
                )
            ],
        )
    checked = choices.children_checked
    items = ", ".join(_cell(item) for item in sorted(checked.items))
    document.paragraph(
        f"Children checked at {_instant(checked.checked_at)}: "
        f"{items or 'none'}."
    )
    _improvements(document, checked.improvements)


def _span_cells(contending: ContendingSpan) -> tuple[str, str]:
    if contending.span is None:
        return ("no jobs", "")
    return (
        _instant(contending.span.started_at),
        _instant(contending.span.ended_at),
    )


def _contending_run(contending: ContendingSpan) -> str:
    return f"{contending.run.run} ({contending.run.kind})"


def _overlaps_and_evidence(document: _Document, index: InventoryIndex) -> None:
    document.heading(3, "Experiment, probe and harness runs")
    document.table(
        ("Run", "Kind", "Started", "Ended"),
        (
            (
                contending.run.run,
                str(contending.run.kind),
                *_span_cells(contending),
            )
            for contending in index.contending_runs
        ),
    )
    document.heading(3, "Overlaps")
    document.table(
        ("Run", "Overlapped by"),
        (
            (
                run,
                ", ".join(_contending_run(each) for each in overlapped)
                or "none",
            )
            for run, overlapped in index.overlapped_by.items()
        ),
    )
    document.heading(3, "Pull-request evidence")
    document.table(
        ("Run", "Pull request", "Evidence"),
        (
            (
                evidence.run,
                _pull_request(evidence.pull_request),
                _cell(evidence.evidence),
            )
            for evidence in sorted(
                index.choices.pull_request_evidence,
                key=lambda evidence: run_and_attempt(evidence.run),
            )
        ),
    )


def _improvement_patterns(document: _Document, index: InventoryIndex) -> None:
    patterns = ", ".join(
        _code(pattern.text) for pattern in index.improvement_patterns
    )
    document.heading(3, "Improvement patterns")
    document.paragraph(
        "Each pull-request run's saved pull request, head branch and commit "
        "messages were checked for these patterns, case-insensitively."
    )
    document.table(
        ("Run", "Pull request", "Checked for"),
        (
            (
                checked.run,
                _pull_request(checked.pull_request),
                patterns or "no pattern",
            )
            for checked in index.pull_request_runs
        ),
    )


def _marker(marker: AncestryMarker) -> tuple[str, ...]:
    merge = marker.merge
    if isinstance(merge, Merged):
        return (
            _cell(marker.name),
            "merged",
            _code(merge.commit),
            _instant(merge.merged_at),
        )
    return (
        _cell(marker.name),
        f"not merged by the cut-off, checked {_instant(merge.checked_at)}",
        "",
        "",
    )


def _ancestry(document: _Document, choices: RecordedChoices) -> None:
    document.heading(3, "Ancestry markers")
    document.table(
        ("Marker", "Standing", "Commit", "Merged at"),
        (
            _marker(marker)
            for marker in sorted(
                choices.ancestry_markers, key=lambda marker: marker.name
            )
        ),
    )
    document.heading(3, "Ancestry")
    document.table(
        ("Run", "Recorded at", "Marker", "Contains it"),
        (
            (
                ancestry.run,
                _instant(ancestry.recorded_at),
                _cell(containment.marker),
                _yes_or_no(containment.contained),
            )
            for ancestry in sorted(
                choices.ancestry,
                key=lambda ancestry: run_and_attempt(ancestry.run),
            )
            for containment in sorted(
                ancestry.contains, key=lambda containment: containment.marker
            )
        ),
    )


def _contract_problems(document: _Document, choices: RecordedChoices) -> None:
    document.heading(3, "Contract fixes")
    document.table(
        ("Commit", "Caused by run", "Summary"),
        (
            (_code(fix.commit), fix.caused_by, _cell(fix.summary))
            for fix in sorted(
                choices.contract_fixes,
                key=lambda fix: (run_and_attempt(fix.caused_by), fix.commit),
            )
        ),
    )
    document.heading(3, "Contract bugs")
    document.table(
        ("Bug", "Run", "Leaf", "OS", "Summary"),
        (
            (_cell(bug.bug), bug.run, *_lane(bug.lane), _cell(bug.summary))
            for bug in sorted(
                choices.contract_bugs,
                key=lambda bug: (
                    run_and_attempt(bug.run),
                    lane_order(bug.lane),
                    bug.bug,
                ),
            )
        ),
    )


def _misread_identities(document: _Document, choices: RecordedChoices) -> None:
    document.heading(3, "Identities misread on the runner")
    document.table(
        ("Run", "Leaf", "OS", "As read", "As ran", "Cause"),
        (
            (
                misread.run,
                *_lane(misread.lane),
                _code(misread.as_read),
                _code(misread.as_ran),
                _cell(misread.cause),
            )
            for misread in sorted(
                choices.misread_identities,
                key=lambda misread: (
                    run_and_attempt(misread.run),
                    lane_order(misread.lane),
                    misread.as_read,
                ),
            )
        ),
    )


def _api_read(read: ApiRead) -> tuple[str, ...]:
    return (
        _instant(read.span.started_at),
        _instant(read.span.ended_at),
        _code(read.request),
        str(read.outcome),
        str(read.requests_made),
        str(read.counted_by),
        read.fetched or "",
        "" if read.detail is None else _cell(read.detail),
    )


def _api_reads(document: _Document, choices: RecordedChoices) -> None:
    document.heading(3, "API reads")
    document.table(
        (
            "Started",
            "Ended",
            "Request",
            "Outcome",
            "Requests",
            "Counted by",
            "Fetched",
            "Detail",
        ),
        (
            _api_read(read)
            for read in sorted(
                choices.api_reads,
                key=lambda read: (read.span.started_at, read.request),
            )
        ),
    )


def _busiest_hour(document: _Document, hour: BusiestHour | None) -> None:
    document.heading(3, "Busiest hour")
    if hour is None:
        document.paragraph("No API reads were made.")
        return
    document.paragraph(
        f"The busiest hour, from {_instant(hour.start)}, holds "
        f"{hour.requests} requests of the {HOURLY_REQUEST_LIMIT:,} allowed."
    )


def _evidence_digests(document: _Document, files: Sequence[SavedFile]) -> None:
    document.heading(3, "Saved evidence digests")
    document.table(
        ("File", "Digest"),
        ((file.path.as_posix(), _code(file.digest)) for file in files),
    )


def _copy_digests(document: _Document, index: InventoryIndex) -> None:
    document.heading(3, "Copy digests")
    document.table(
        ("Run", "Copy digest"),
        ((run, _code(digest)) for run, digest in index.copy_digests.items()),
    )


def _runs(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    choices = index.choices
    document.heading(2, "Runs")
    document.paragraph(f"Baseline commit: {_code(inventory.baseline_commit)}.")
    document.paragraph(f"Baseline `main` run: {inventory.baseline_main_run}.")
    _the_set(document, inventory, index)
    _runs_left_out(document, choices)
    _runtime_pin_guard_run(
        document, inventory, index.scheduled_workflow.workflow
    )
    _window(document, index)
    _improvement(document, index)
    _overlaps_and_evidence(document, index)
    _improvement_patterns(document, index)
    _ancestry(document, choices)
    _contract_problems(document, choices)
    _misread_identities(document, choices)
    _api_reads(document, choices)
    _busiest_hour(document, index.busiest_hour)
    _copy_digests(document, index)
    _evidence_digests(document, index.evidence_files)


def _pipeline_lanes(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    baseline = {lane.lane: lane for lane in inventory.lanes}
    for entry in inventory.pipelines:
        document.heading(3, f"Lanes run by {entry.pipeline}")
        document.table(
            ("Leaf", "OS", "Baseline count", "Lane source run", "Ran only in"),
            (
                (
                    *_lane(lane.lane),
                    str(baseline[lane.lane].baseline_count),
                    baseline[lane.lane].source,
                    ", ".join(lane.ran_only_in) or _EVERY_RUN,
                )
                for lane in entry.lanes
            ),
        )
    document.heading(3, "Lanes only one pipeline runs")
    document.table(
        ("Leaf", "OS", "Pipeline"),
        (
            (*_lane(lane), str(pipeline))
            for pipeline, lanes in index.pipeline_only_lanes.items()
            for lane in lanes
        ),
    )


def _lane_sources(document: _Document, inventory: BaselineInventory) -> None:
    document.heading(3, "Lane source runs")
    beyond = inventory.lane_sources_beyond_baseline()
    if not beyond:
        document.paragraph(
            "No lane source run other than the baseline `main` run."
        )
        return
    document.paragraph(
        f"The baseline `main` run, {inventory.baseline_main_run}, is the lane "
        f"source run of every other lane."
    )
    document.table(
        ("Lane source run", "Leaf", "OS"),
        (
            (source.run, *_lane(lane))
            for source in beyond
            for lane in source.lanes
        ),
    )


def _lane_details(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    document.heading(3, "Tests per lane")
    document.table(
        ("Leaf", "OS", "Tests"),
        (
            (*_lane(lane.lane), str(len(inventory.tests_of(lane.lane))))
            for lane in inventory.lanes
        ),
    )
    document.heading(3, "Lane counts per run")
    document.table(
        (
            "Run",
            "Commit",
            "Leaf",
            "OS",
            "Leg",
            "Count",
            "Runner count",
            "Identity count",
            "Contract bugs",
        ),
        (
            (
                counts.run,
                _code(counts.commit),
                *_lane(lane.lane),
                _cell(leg.job),
                _reading(leg.count, str),
                _reading(leg.runner_count, str),
                _reading(leg.identity_count, str),
                ", ".join(sorted(_cell(bug.bug) for bug in lane.contract_bugs)),
            )
            for counts in index.lane_counts
            for lane in counts.lanes
            for leg in lane.legs
        ),
    )
    document.heading(3, "Identities found on one OS only")
    document.table(
        ("Leaf", "OS", "Test"),
        (
            (_code(found.leaf), str(found.os), _identity(test))
            for found in index.one_os_identities
            for test in found.tests
        ),
    )
    document.heading(3, "Identities found in only some legs")
    document.table(
        ("Leaf", "OS", "Test", "Legs"),
        (
            (
                *_lane(found.lane),
                _identity(found.test),
                ", ".join(_cell(leg) for leg in found.legs),
            )
            for found in index.identities_in_some_legs
        ),
    )


def _lanes(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    document.heading(2, "Lanes")
    _pipeline_lanes(document, inventory, index)
    _lane_sources(document, inventory)
    _lane_details(document, inventory, index)


def _rust_cache_restore(restore: RustCacheRestore) -> str:
    if restore.restored_from is None:
        return f"{_code(restore.key)} not restored"
    match = "full match" if restore.full_match else "partial match"
    return (
        f"{_code(restore.key)} restored from "
        f"{_code(restore.restored_from)} ({match})"
    )


def _rust_cache(cache: RustCache) -> str:
    return "; ".join(
        [
            *(_rust_cache_restore(restore) for restore in cache.restores),
            "saved" if cache.saved else "not saved",
        ]
    )


def _job_rows(
    listings: Sequence[JobListing], runs: Sequence[AttemptId]
) -> Iterator[tuple[str, ...]]:
    position = {run: place for place, run in enumerate(runs)}
    for listing in listings:
        for figures in sorted(
            listing.runs,
            key=lambda figures: position[figures.run],
        ):
            yield (
                _cell(listing.name),
                _reading(listing.os, str),
                figures.run,
                _reading(figures.cpu_count, str),
                _reading(figures.rust_cache, _rust_cache),
            )


def _attributed_tasks(attribution: StepAttribution) -> str:
    return ", ".join(
        _code(task)
        if task in attribution.named_tasks
        else f"{_code(task)} (as a dependency)"
        for task in attribution.tasks
    )


def _step_rows(listings: Sequence[JobListing]) -> Iterator[tuple[str, ...]]:
    for listing in listings:
        for attribution in listing.steps:
            check = attribution.command_check
            yield (
                _cell(listing.name),
                _cell(attribution.step.name),
                _reading(attribution.step.command, _code),
                _attributed_tasks(attribution),
                "" if check is None else _code(check.command),
            )


def _jobs_and_steps(
    document: _Document,
    level: int,
    subject: str,
    listings: Sequence[JobListing],
    runs: Sequence[AttemptId],
) -> None:
    document.heading(level, f"Jobs of {subject}")
    document.table(
        ("Job", "OS", "Run", "CPU count", "Rust cache"),
        _job_rows(listings, runs),
    )
    document.heading(level, f"Steps of {subject}")
    document.table(
        ("Job", "Step", "Command", "Tasks", "Command check"),
        _step_rows(listings),
    )


def _condition(not_run: NotRun) -> str:
    return "" if not_run.condition is None else _code(not_run.condition)


def _check_subject(key: CheckKey) -> str:
    match key.subject:
        case MiseTaskCheck(task=task):
            return f"task {_code(task)}"
        case StepCommandCheck(command=command):
            return f"step {_code(command)}"


def _pipeline_jobs(
    document: _Document,
    pipeline: Pipeline,
    check_source: AttemptId,
    jobs: PipelineJobs,
    runs: Sequence[AttemptId],
) -> None:
    document.heading(3, f"Jobs and checks of {pipeline}")
    document.paragraph(f"Check source run of {pipeline}: {check_source}.")
    _jobs_and_steps(document, 4, str(pipeline), jobs.listings, runs)
    document.heading(4, f"Jobs not run in {pipeline}")
    document.table(
        ("Job", "Reason", "Condition", "Needs"),
        (
            (
                _cell(not_run.job),
                str(not_run.reason),
                _condition(not_run),
                ", ".join(_cell(need) for need in not_run.needs),
            )
            for not_run in jobs.not_run
        ),
    )
    document.heading(4, f"Checks from other runs of {pipeline}")
    document.table(
        ("OS", "Check", "Runs", "Jobs"),
        (
            (
                str(check.key.os),
                _check_subject(check.key),
                ", ".join(check.runs),
                ", ".join(_cell(job) for job in check.jobs),
            )
            for check in jobs.checks_from_other_runs
        ),
    )


def _not_run_text(not_run: NotRun) -> str:
    where = _cell(not_run.job)
    if not_run.step is not None:
        where = f"{where}, step {_cell(not_run.step)}"
    text = f"{not_run.venue}: {where}, {not_run.reason}"
    if not_run.condition is not None:
        text = f"{text} ({_code(not_run.condition)})"
    if not_run.needs:
        text = f"{text} (needs {', '.join(_cell(n) for n in not_run.needs)})"
    return text


def _baseline_checks(document: _Document, inventory: BaselineInventory) -> None:
    document.heading(3, "Baseline checks")
    document.table(
        ("OS", "Check", "Pipelines", "Scheduled workflows", "Jobs", "Not run"),
        (
            (
                str(check.key.os),
                _check_subject(check.key),
                ", ".join(check.pipelines),
                ", ".join(_cell(each) for each in check.scheduled_workflows),
                ", ".join(_cell(job) for job in check.jobs),
                "; ".join(_not_run_text(each) for each in check.not_run),
            )
            for check in inventory.checks
        ),
    )


def _jobs_and_checks(
    document: _Document, inventory: BaselineInventory, index: InventoryIndex
) -> None:
    runs = [run.run for run in inventory.runs]
    document.heading(2, "Jobs and checks")
    for entry in inventory.pipelines:
        _pipeline_jobs(
            document,
            entry.pipeline,
            entry.check_source,
            index.jobs[entry.pipeline],
            runs,
        )
    _baseline_checks(document, inventory)


def _scheduled_workflow(
    document: _Document,
    inventory: BaselineInventory,
    scheduled: ScheduledWorkflowJobs,
) -> None:
    workflow = scheduled.workflow
    run = inventory.runtime_pin_guard_run.run
    document.heading(2, f"The scheduled workflow {_code(workflow)}")
    document.paragraph(f"Run: {run}.")
    _jobs_and_steps(document, 3, _code(workflow), scheduled.listings, [run])
    document.heading(3, f"Jobs and steps not run in {_code(workflow)}")
    document.table(
        ("Job", "Step", "Reason", "Condition", "Needs"),
        (
            (
                _cell(not_run.job),
                "" if not_run.step is None else _cell(not_run.step),
                str(not_run.reason),
                _condition(not_run),
                ", ".join(_cell(need) for need in not_run.needs),
            )
            for not_run in scheduled.not_run
        ),
    )


def _stratum_name(stratum: Stratum) -> str:
    if stratum.cpus is None:
        return str(stratum.os)
    return f"{stratum.os} on {stratum.cpus} CPUs"


def _left_out_reason(entry: SetLeftOut) -> str:
    if entry.not_reported is None:
        return str(entry.reason)
    return f"{entry.reason}: not reported ({entry.not_reported})"


def _stratum(
    document: _Document, pipeline: Pipeline, stratum: StratumFigures
) -> None:
    where = f"{pipeline}, stratum {_stratum_name(stratum.stratum)}"
    document.heading(3, where)
    if stratum.stratum.os is OperatingSystem.UBUNTU:
        document.paragraph(
            "Jobs on `ubuntu-24.04-arm` runners are read as ubuntu and join "
            "this stratum."
        )
    document.table(
        ("Figure", "Unit", *_SPREAD_HEADERS),
        (
            (_code(str(figure)), str(figure.unit), *_spread(spread))
            for figure, spread in stratum.figures.spreads
        ),
    )
    document.heading(4, f"Queue of {where}")
    document.table(
        ("Job", *_SPREAD_HEADERS),
        ((_cell(queue.job), *_spread(queue.spread)) for queue in stratum.queue),
    )
    document.heading(4, f"Left out of {where}")
    document.table(
        ("Run", "Figure", "Job", "Reason"),
        (
            (
                entry.run,
                "queue" if entry.figure is None else _code(str(entry.figure)),
                "" if entry.job is None else _cell(entry.job),
                _left_out_reason(entry),
            )
            for entry in (*stratum.figures.left_out, *stratum.queue_left_out)
        ),
    )


def _path_cells(path: Reading[CriticalPath]) -> tuple[str, ...]:
    if isinstance(path, NotReported):
        return (_reading(path, str), "", "", "")
    return (
        _PATH_STEP.join(_cell(job) for job in path.value.jobs),
        _seconds(path.value.execution_seconds),
        _seconds(path.value.runner_queue_seconds),
        _seconds(path.value.lock_wait_seconds),
    )


def _wall_figure(pipeline: Pipeline) -> str:
    if pipeline is Pipeline.PULL_REQUEST:
        return "wall time to CI passed"
    return "wall time to the published prerelease"


def _critical_path(
    document: _Document, pipeline: Pipeline, section: CriticalPathSection
) -> None:
    document.heading(4, f"Critical path of {pipeline}")
    document.table(
        ("Run", "Path", "Execution", "Runner queue", "Release-lock wait"),
        ((path.run, *_path_cells(path.path)) for path in section.paths),
    )
    document.heading(4, f"Critical-path spreads of {pipeline}")
    spreads = (
        ("path execution", section.execution),
        ("runner queue", section.runner_queue),
        ("release-lock wait", section.lock_wait),
        (_wall_figure(pipeline), section.wall),
    )
    document.table(
        ("Figure", *_SPREAD_HEADERS),
        (
            (figure, *_spread(spread))
            for figure, spread in spreads
            if spread is not None
        ),
    )
    document.heading(4, f"Walls not reported of {pipeline}")
    document.table(
        ("Run", "Wall"),
        (
            (wall.run, f"not reported ({wall.reason})")
            for wall in section.walls_not_reported
        ),
    )


def _mac_vm_jobs(document: _Document, figures: PipelineFigures) -> None:
    if not figures.mac_vm_jobs:
        return
    named = ", ".join(
        f"{entry.run} {_cell(entry.job or '')}" for entry in figures.mac_vm_jobs
    )
    document.paragraph(
        f"Jobs of {figures.pipeline} left out of every figure because they "
        f"run in a VM on the maintainer's Mac: {len(figures.mac_vm_jobs)} "
        f"({named})."
    )


def _figures(document: _Document, figures: Sequence[PipelineFigures]) -> None:
    document.heading(2, "Figures")
    for pipeline_figures in figures:
        pipeline = pipeline_figures.pipeline
        _mac_vm_jobs(document, pipeline_figures)
        for stratum in pipeline_figures.strata:
            _stratum(document, pipeline, stratum)
            if stratum.stratum.os is OperatingSystem.MACOS:
                _critical_path(
                    document, pipeline, pipeline_figures.critical_path
                )


def _wall(critical_path: RunCriticalPath) -> str:
    match critical_path:
        case PullRequestCriticalPath():
            return _reading(critical_path.wall_to_ci_passed_seconds, _seconds)
        case MainCriticalPath():
            return _reading(critical_path.wall_to_prerelease_seconds, _seconds)
        case WorkflowCriticalPath():
            return ""


def _off_three_cpus(
    document: _Document, cpus: int, runs: Sequence[OffThreeCpuRun]
) -> None:
    document.heading(2, f"macOS on {cpus} CPUs")
    document.table(
        ("Run", "Job", "CPU count", "Queue", "Execution"),
        (
            (
                run.run,
                _cell(job.name),
                _reading(job.cpu_count, str),
                _reading(job.queue_seconds, _seconds),
                _reading(job.execution_seconds, _seconds),
            )
            for run in runs
            for job in run.jobs
        ),
    )
    document.heading(3, f"Critical paths on {cpus} CPUs")
    document.table(
        (
            "Run",
            "Path",
            "Execution",
            "Runner queue",
            "Release-lock wait",
            "Wall",
        ),
        (
            (
                run.run,
                *_path_cells(run.critical_path.path),
                _wall(run.critical_path),
            )
            for run in runs
        ),
    )


def index_document(assembled: AssembledInventory) -> str:
    inventory, index = assembled.inventory, assembled.index
    document = _Document()
    _header(document, index.choices)
    _runs(document, inventory, index)
    _lanes(document, inventory, index)
    _jobs_and_checks(document, inventory, index)
    _scheduled_workflow(document, inventory, index.scheduled_workflow)
    _figures(document, index.figures)
    for cpus, runs in index.off_three_cpus.items():
        _off_three_cpus(document, cpus, runs)
    return document.text()
