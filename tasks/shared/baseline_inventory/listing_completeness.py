from typing import Final

from tasks.shared.baseline_inventory.choices import (
    RecordedChoices,
    recorded_instant,
)
from tasks.shared.baseline_inventory.copied_runs import CopiedRuns
from tasks.shared.baseline_inventory.errors import (
    IncompleteListingError,
    MisrecordedListingTimeError,
    StaleListingError,
    UncoveredListingRangeError,
    UnloggedEvidenceError,
)
from tasks.shared.baseline_inventory.saved_evidence import (
    EVERY_WORKFLOW,
    MAIN_RUNS,
    RUNTIME_PIN_GUARD_RUNS,
    ListingRequest,
    SavedEvidence,
    SavedListing,
    utc_day,
)
from tasks.shared.baseline_inventory.window import BaselineWindow

LISTING_CAP: Final = 1_000
REQUIRED_SCOPES: Final = (MAIN_RUNS, EVERY_WORKFLOW, RUNTIME_PIN_GUARD_RUNS)
_SAVE_AGAIN: Final = (
    "save the slice again under a new name, through the operator script's "
    "reopened root, and name it in listing.files"
)


def refuse_incomplete_listings(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    for listing in evidence.listings.values():
        counts = set(listing.total_counts)
        if len(counts) > 1:
            raise IncompleteListingError(
                f"the listing {listing.path} has pages whose total_count "
                f"differs ({sorted(counts)}), so runs were created while it "
                f"was read; {_SAVE_AGAIN}"
            )
        [count] = counts
        if count > LISTING_CAP:
            raise IncompleteListingError(
                f"the listing {listing.path} counts {count} runs, over the "
                f"{LISTING_CAP:,} GitHub lists for one created range; split "
                f"the slice's range in two and save each half under a new "
                f"name"
            )
        if len(listing.runs) < count:
            raise IncompleteListingError(
                f"the listing {listing.path} holds {len(listing.runs)} of the "
                f"{count} runs its total_count says; {_SAVE_AGAIN}"
            )


def refuse_misrecorded_listing_time(
    choices: RecordedChoices, evidence: SavedEvidence
) -> None:
    latest = max(listing.read_end for listing in evidence.listings.values())
    if choices.listing.taken_at != latest:
        raise MisrecordedListingTimeError(
            f"listing.taken_at {choices.listing.taken_at.isoformat()} is not "
            f"the latest end among the reads of the listings it names, "
            f"{latest.isoformat()}; record "
            f'"taken_at": "{recorded_instant(latest)}"'
        )


def _request_of(listing: SavedListing) -> ListingRequest:
    if listing.read is None:
        raise UnloggedEvidenceError(
            f"the listing {listing.path} is named by no succeeded read, so "
            f"its request cannot be known; every saved file is read once, "
            f"through the operator script, which logs the read"
        )
    return ListingRequest.parse(listing.read.request)


def _refuse_slices_of_another_repository(
    listing: SavedListing, request: ListingRequest, repository: str
) -> None:
    if request.repository != repository:
        raise UncoveredListingRangeError(
            f"the listing {listing.path} lists the runs of "
            f"{request.repository}, not of {repository}, the recorded "
            f"repository, so it covers none of its dates; {_SAVE_AGAIN}"
        )


def _refuse_runs_outside_their_slice(
    listing: SavedListing, request: ListingRequest
) -> None:
    for run in listing.runs:
        created = utc_day(run.created_at)
        if not request.created.holds(created):
            raise UncoveredListingRangeError(
                f"the listing {listing.path} lists run {run.run_id}, created "
                f"{created.isoformat()}, outside its read's created range "
                f"{request.created}; {_SAVE_AGAIN}"
            )
        if not request.scope.holds(run.workflow_path):
            raise UncoveredListingRangeError(
                f"the listing {listing.path} of {request.scope} lists run "
                f"{run.run_id} of {run.workflow_path}; {_SAVE_AGAIN}"
            )


def refuse_uncovered_listing_ranges(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    requests = []
    for listing in evidence.listings.values():
        request = _request_of(listing)
        _refuse_slices_of_another_repository(
            listing, request, choices.repository
        )
        _refuse_runs_outside_their_slice(listing, request)
        requests.append(request)
    for scope in REQUIRED_SCOPES:
        required = window.required_listing_dates(scope)
        if required is None:
            continue
        slices = [request for request in requests if request.scope == scope]
        for day in required.days():
            if not any(request.created.holds(day) for request in slices):
                raise UncoveredListingRangeError(
                    f"no listing slice of {scope} that listing.files names "
                    f"covers {day.isoformat()}, which its required range "
                    f"{required} holds; save a slice of {scope} covering it "
                    f"under a new name, and name it in listing.files"
                )


def refuse_stale_listings(
    choices: RecordedChoices,
    evidence: SavedEvidence,
    copied_runs: CopiedRuns,
    window: BaselineWindow,
) -> None:
    for listing in evidence.listings.values():
        if listing.read_end < window.horizon_end:
            raise StaleListingError(
                f"the listing {listing.path} was read at "
                f"{listing.read_end.isoformat()}, before the set's latest job "
                f"completed at {window.horizon_end.isoformat()}; {_SAVE_AGAIN}"
            )
