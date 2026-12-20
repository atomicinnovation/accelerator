"""Rust-cache restores and saves, read from a job's log by content.

Each ``rust-cache/`` fixture is a ``Run unit tests (ubuntu-latest)`` log from
an attempt-1 logs zip (``gh api
repos/atomicinnovation/accelerator/actions/runs/<id>/attempts/1/logs``), cut
to the rust-cache step's header, its ``Restore Key:`` and ``Cache Key:``
lines, its restore result and its post step, beside a few lines of
mise-action's own cache restore:

- ``full-match-up-to-date.log``: run 49881498629, a full match not saved again
- ``partial-save-refused.log``: run 48501144593, a partial match whose save
  GitHub refused
- ``miss-saved.log``: run 50196028545, PR #306's first run, whose new key
  matched nothing and was saved
"""

from datetime import UTC, datetime

from tasks.shared.ci_timing.job_log import read_job_log
from tasks.shared.ci_timing.record import (
    NotReported,
    NotReportedReason,
    Reported,
    RustCache,
    RustCacheRestore,
)
from tasks.shared.ci_timing.rust_cache import rust_cache
from tasks.shared.paths import REPO_ROOT
from tests.unit.tasks.shared.ci_timing.doubles import FIXTURE_COPIES

FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/rust-cache"
STARTED_AT = datetime(2026, 12, 1, tzinfo=UTC)
STALE_MAIN_KEY = "v0-rust-test-unit-Linux-x64-b1c81373-0a1b5451"
PARTIAL_MATCH_KEY = "v0-rust-test-unit-Linux-x64-b1c81373-50fa45d2"
NEW_KEY = (
    "v0-rust-9c762c5e847cc646f24cb703ca91f84be7471cfcb6b8ec61fab62dcb1d8d843e"
    "-cargo-llvm-cov-0.8.7-test-unit-Linux-x64-b1c81373-eaddbe4b"
)


def _lines(fixture: str):
    return read_job_log((FIXTURES / fixture).read_text(), STARTED_AT)


def test_a_full_match_restores_the_key_it_sought():
    cache = rust_cache(_lines("full-match-up-to-date.log"))

    assert isinstance(cache, Reported)
    assert cache.value.restores == (
        RustCacheRestore(
            key=STALE_MAIN_KEY, restored_from=STALE_MAIN_KEY, full_match=True
        ),
    )


def test_a_partial_match_names_the_key_it_restored_instead():
    cache = rust_cache(_lines("partial-save-refused.log"))

    assert isinstance(cache, Reported)
    assert cache.value.restores == (
        RustCacheRestore(
            key=STALE_MAIN_KEY,
            restored_from=PARTIAL_MATCH_KEY,
            full_match=False,
        ),
    )


def test_a_key_matching_no_cache_restores_nothing():
    cache = rust_cache(_lines("miss-saved.log"))

    assert isinstance(cache, Reported)
    assert cache.value.restores == (
        RustCacheRestore(key=NEW_KEY, restored_from=None, full_match=False),
    )


def test_a_job_with_two_restores_records_both_in_order():
    cache = rust_cache(
        (*_lines("full-match-up-to-date.log"), *_lines("miss-saved.log"))
    )

    assert isinstance(cache, Reported)
    assert [restore.key for restore in cache.value.restores] == [
        STALE_MAIN_KEY,
        NEW_KEY,
    ]


def test_a_cache_up_to_date_is_not_saved():
    assert rust_cache(_lines("full-match-up-to-date.log")) == Reported(
        value=RustCache(
            restores=(
                RustCacheRestore(
                    key=STALE_MAIN_KEY,
                    restored_from=STALE_MAIN_KEY,
                    full_match=True,
                ),
            ),
            saved=False,
        )
    )


def test_a_cache_the_post_step_sent_is_saved():
    cache = rust_cache(_lines("miss-saved.log"))

    assert isinstance(cache, Reported)
    assert cache.value.saved is True


def test_a_save_github_refused_is_not_saved():
    cache = rust_cache(_lines("partial-save-refused.log"))

    assert isinstance(cache, Reported)
    assert cache.value.saved is False


def test_a_later_steps_failed_save_does_not_unsave_the_cache():
    lines = read_job_log(
        (FIXTURES / "miss-saved.log").read_text()
        + "2026-12-18T01:11:18.0000000Z Failed to save: Unable to reserve "
        "cache with key mise-test-unit, another job may be creating this "
        "cache.\n",
        STARTED_AT,
    )

    cache = rust_cache(lines)

    assert isinstance(cache, Reported)
    assert cache.value.saved is True


def test_a_job_with_no_cache_step_does_not_report_a_cache():
    log = (
        FIXTURE_COPIES / "pull-request/logs/attempt-1/3_CI passed.txt"
    ).read_text()

    assert rust_cache(read_job_log(log, STARTED_AT)) == NotReported(
        reason=NotReportedReason.NO_CACHE_STEP
    )
