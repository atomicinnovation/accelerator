from tasks.shared.baseline_inventory.verification import (
    INPUTS_CHECKS,
    RUNS_CHECKS,
)


def _names(checks) -> list[str]:
    return [check.__name__ for check in checks]


def test_the_read_log_is_audited_before_any_check_uses_a_files_read():
    names = _names(INPUTS_CHECKS)
    audited = max(
        names.index("refuse_unfounded_copy_manifest_reads"),
        names.index("refuse_unlogged_evidence"),
    )

    assert names[audited + 1 :] == [
        "refuse_stale_improvement_pull_requests",
        "refuse_misrecorded_improvement_merges",
        "refuse_incomplete_listings",
        "refuse_misrecorded_listing_time",
        "refuse_unrecorded_api_reads",
        "refuse_api_request_limit_breach",
    ]


def test_the_runs_checks_follow_the_checks_table():
    assert _names(RUNS_CHECKS) == [
        "refuse_unqualified_runs_in_the_set",
        "refuse_qualifying_runs_left_out",
        "refuse_runs_outside_the_window",
        "refuse_misrecorded_cut_off",
        "refuse_changed_runner_labels",
        "refuse_uncovered_listing_ranges",
        "refuse_stale_listings",
        "refuse_unfetched_listed_runs",
        "refuse_unaccounted_listed_runs",
        "refuse_earlier_opening_runs",
        "refuse_superseded_runtime_pin_guard_run",
        "refuse_unconfirmed_superseded_scheduled_runs",
        "refuse_unattributed_pull_request_runs",
        "refuse_unverifiable_pull_request_heads",
        "refuse_improvements_named_in_pull_requests",
        "refuse_unsaved_contending_runs",
        "refuse_unrecorded_contending_runs",
        "refuse_unconfirmed_window_rules",
    ]
