"""Unit tests for the warm-dispatch measurement harness.

The harness splits into a pure analysis core (`tasks/shared/measurement.py`)
and a subprocess driver (`tasks/measure.py`). Everything decidable is a pure
function over recorded observations, because the measurement session runs once
and a defect in it yields a plausible-looking ratio rather than a crash.
"""

import hashlib
import json
import os
import platform
import random
import re
import shutil
import signal
import subprocess
import time
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import pytest
from invoke import Context, Exit
from invoke.parser import Parser, ParserContext

import tasks.measure as measure_module
from tasks.measure import (
    BASELINE_COMMIT,
    CACHE_TEMP_PREFIX,
    DEFAULT_RELEASE_WORKFLOW,
    FALLBACK_ABSENT_REASON,
    FALLBACK_BACKEND,
    FAST_BACKEND,
    FLOOR_RETRY_CAP,
    GUARDED_FILES,
    LAUNCHER_TARGET,
    MANIFEST_DIRNAME,
    MANIFEST_NAME,
    PERSONAL_CONFIG,
    PLATFORM_TABLE,
    RATIO_TARGET,
    RATIO_THRESHOLD,
    RECOVERED_FILES,
    REFUSING_RELEASE_URL,
    SUMMARY_RUNS,
    SUMMARY_WARMUPS,
    TRACKED_WARNING,
    UNCHECKED_NOTE,
    WALL_CLOCK_BUDGET_S,
    ArtefactKind,
    CacheMode,
    Host,
    LargeRepository,
    LatencyFigure,
    LauncherTerms,
    Manifest,
    MeasurementSession,
    PreconditionFailureError,
    RunResult,
    StaleManifestError,
    SummarySetting,
    analyse,
    assemble_terms_report,
    assert_backends,
    assert_throughput_recorded,
    backend_delta_check,
    build_farm,
    build_provenance,
    build_target_triple,
    calibration_note,
    cells_for,
    checkout_commands,
    classify_cell,
    commit_argv,
    create_fixture,
    criterion_constants,
    digest_backend_population,
    fallback_backend_available,
    farm_environment,
    fetch_commands,
    gate_floors,
    initialise_commands,
    jj_pin,
    last_floors,
    launcher_size_report,
    measure_build_with,
    measure_digest_bracket,
    measure_floors,
    measure_shell_terms,
    next_record_paths,
    observed_chip,
    parse_asset_bytes,
    parse_term_report,
    plugin_version,
    prime_cache,
    ratio_target_for,
    ratio_threshold_for,
    recover_baseline,
    recovery_argv,
    require_tracked_warning,
    sample_blocks,
    staged_shim_targets,
    store_argv,
    summary_environment,
    summary_latency_report,
    time_summaries,
    tool_provenance,
    track_commands,
    warm_cache_gaps,
    write_personal_config,
)
from tasks.measure import build as build_task
from tasks.measure import check_ci_accuracy as check_ci_accuracy_task
from tasks.measure import ci_run as ci_run_task
from tasks.measure import compare_builds as compare_builds_task
from tasks.measure import compare_ci as compare_ci_task
from tasks.measure import estimate_release as estimate_release_task
from tasks.measure import per_test_durations as durations_task
from tasks.shared.build_measurement.cache_states import BuildCacheState
from tasks.shared.build_measurement.locations import RUN_DIRECTORY_ROOT
from tasks.shared.build_measurement.measured_build import HostSettings
from tasks.shared.build_measurement.record import record_text
from tasks.shared.build_measurement.settings import FullBuild, IsolatedTasks
from tasks.shared.build_measurement.timeline import TaskOutcome
from tasks.shared.build_measurement.tracked_processes import (
    DEFAULT_TRACKED_PROCESSES,
    with_ide_patterns,
)
from tasks.shared.build_measurement.wiring import real_ports
from tasks.shared.ci_log_contract import (
    PINNED_CHECKSUM,
    RUNNER_SPEED_LINE,
    RUNNER_SPEED_PART,
)
from tasks.shared.ci_timing import wiring as ci_timing_wiring
from tasks.shared.ci_timing.accuracy import REFERENCE_FIGURES_FILE
from tasks.shared.ci_timing.comparison import ArmComparison
from tasks.shared.ci_timing.comparison_report import JUDGED_UNCALIBRATED
from tasks.shared.ci_timing.errors import ApiRequestError
from tasks.shared.ci_timing.locations import CI_COPIES_ROOT
from tasks.shared.ci_timing.record import RECORD_NAME, JobConclusion
from tasks.shared.ci_timing.release_step_allowances import (
    RELEASE_STEP_ALLOWANCES_FILE,
)
from tasks.shared.ci_timing.workflow import Workflow
from tasks.shared.measurement import (
    PLATFORM_KEY_ENV,
    ArtefactState,
    Branch,
    Calibration,
    CellKind,
    CellOutcome,
    CpuProbes,
    Decision,
    IllFormedCellError,
    Interval,
    PlatformEntry,
    Validity,
    Variant,
    accelerator_override_keys,
    budget_exhausted,
    calibration_holds,
    ceiling_directories,
    classify,
    closure_verdict,
    dirname_spawn_count,
    drift_band_from_permutation,
    drift_significance,
    drift_statistic,
    drift_verdict,
    expected_decision,
    generate_schedule,
    log_appended_lines,
    median,
    median_of_ratios,
    normalise_envelope,
    outlier_trip,
    paired_ratio_interval,
    percentile,
    pilot_sizing,
    platform_constants,
    power_state,
    ratio_of_medians,
    required_samples,
    residual_verdict,
    resolve_cpu_count,
    resolve_platform_key,
    retry_budget,
    spawned_executables,
    subtract_floor,
    summarise,
    thirds,
    tmp_containment,
    unchanged_artefacts,
    unconfirmed_calibration_fields,
    unpaired_interval,
    unpaired_ratio_interval,
    validate_sample,
)
from tasks.shared.paths import REPO_ROOT
from tasks.shared.repository import RepositoryKind
from tasks.shared.runner_speed_probe import SHIPPED_WORKLOAD
from tests.unit.tasks.shared.build_measurement.doubles import (
    CLEAN_BUILD,
    TEST_FAILS,
    FakeSession,
    measured_build,
)
from tests.unit.tasks.shared.ci_timing.doubles import (
    FIXTURE_COPIES,
    RUN_ID,
    FixtureRun,
    RecordedTransport,
    api_job,
    awaiting_approval_job,
    checkout_log,
    job_record,
    jobs_endpoint,
    main_path,
    probe_log,
    run_record,
    saved_fixture_copy,
    task_record,
)

REPO = Path(__file__).resolve().parents[3]
README = REPO / "tasks/README.md"
CONSTANTS_HEADING = "### Criterion constants"
# The `asset_bytes` the committed warm-terms golden carries: the size of the
# cached sub-binary the capture ran against, pinning the Rust-emits,
# Python-parses contract at warm_terms.rs's trailing line.
GOLDEN_ASSET_BYTES = 2493392


def rng() -> random.Random:
    return random.Random(20260813)


def deny_envelope(reason: str) -> str:
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }
        }
    )


BLOCK_REASON = (
    "This is a pure jujutsu repository. Use jj instead of git status. "
    "Equivalent: jj status"
)
LEGACY_BLOCK = json.dumps({"decision": "block", "reason": BLOCK_REASON})


class TestSummaryStatistics:
    def test_percentile_interpolates_linearly(self):
        # Hand-computed: with n = 4 the 90th percentile sits at index
        # 0.9 * 3 = 2.7, i.e. 30 + 0.7 * (40 - 30).
        assert percentile([10, 20, 30, 40], 0.9) == pytest.approx(37.0)
        assert percentile([10, 20, 30, 40], 0.25) == pytest.approx(17.5)
        assert percentile([10, 20, 30, 40], 0.75) == pytest.approx(32.5)

    def test_percentile_at_the_bounds_returns_the_extremes(self):
        assert percentile([5, 6, 7], 0.0) == 5
        assert percentile([5, 6, 7], 1.0) == 7

    def test_median_of_an_even_sample_averages_the_two_middles(self):
        assert summarise([1, 2, 3, 4]).median == pytest.approx(2.5)

    def test_median_of_an_odd_sample_is_the_middle(self):
        assert summarise([1, 2, 3, 4, 5]).median == pytest.approx(3.0)

    def test_summary_carries_n_min_median_p90_and_iqr(self):
        summary = summarise([10, 20, 30, 40])
        assert summary.n == 4
        assert summary.minimum == 10
        assert summary.median == pytest.approx(25.0)
        assert summary.p90 == pytest.approx(37.0)
        assert summary.iqr == pytest.approx(15.0)

    def test_an_empty_sample_raises(self):
        with pytest.raises(ValueError, match="empty"):
            summarise([])


class TestPairedRatioInterval:
    def test_bounds_bracket_the_point_estimate(self):
        baseline = [30 + (i % 7) for i in range(200)]
        variant = [40 + (i % 5) for i in range(200)]
        interval = paired_ratio_interval(
            baseline, variant, resamples=200, confidence=0.95, rng=rng()
        )
        assert interval.lower <= interval.point <= interval.upper

    def test_the_same_seed_yields_identical_bounds(self):
        baseline = [30 + (i % 7) for i in range(120)]
        variant = [40 + (i % 5) for i in range(120)]
        first = paired_ratio_interval(
            baseline, variant, resamples=200, confidence=0.95, rng=rng()
        )
        second = paired_ratio_interval(
            baseline, variant, resamples=200, confidence=0.95, rng=rng()
        )
        assert (first.lower, first.point, first.upper) == (
            second.lower,
            second.point,
            second.upper,
        )

    def test_a_wider_confidence_level_never_narrows_the_interval(self):
        baseline = [30 + (i % 7) for i in range(200)]
        variant = [40 + (i % 5) for i in range(200)]
        narrow = paired_ratio_interval(
            baseline, variant, resamples=400, confidence=0.80, rng=rng()
        )
        wide = paired_ratio_interval(
            baseline, variant, resamples=400, confidence=0.99, rng=rng()
        )
        assert wide.upper - wide.lower >= narrow.upper - narrow.lower

    def test_zero_variance_input_collapses_to_zero_width(self):
        interval = paired_ratio_interval(
            [30.0] * 50, [42.0] * 50, resamples=100, confidence=0.95, rng=rng()
        )
        assert interval.lower == interval.upper == pytest.approx(1.4)

    def test_unequal_length_vectors_raise_rather_than_being_truncated(self):
        with pytest.raises(ValueError, match="length"):
            paired_ratio_interval(
                [30.0] * 10,
                [42.0] * 9,
                resamples=10,
                confidence=0.95,
                rng=rng(),
            )

    def test_the_resample_count_is_honoured(self):
        draws: list[int] = []

        class CountingRandom(random.Random):
            def randrange(self, *args, **kwargs):  # type: ignore[override]
                draws.append(1)
                return super().randrange(*args, **kwargs)

        paired_ratio_interval(
            [30.0] * 4,
            [42.0] * 4,
            resamples=25,
            confidence=0.95,
            rng=CountingRandom(1),
        )
        assert len(draws) == 25 * 4

    def test_upper_distance_measures_the_gated_tail(self):
        baseline = [30 + (i % 7) for i in range(200)]
        variant = [40 + (i % 5) for i in range(200)]
        interval = paired_ratio_interval(
            baseline, variant, resamples=200, confidence=0.95, rng=rng()
        )
        assert interval.upper_distance == pytest.approx(
            interval.upper - interval.point
        )


class TestUnpairedInterval:
    def test_bounds_bracket_the_point_estimate_of_the_statistic(self):
        samples = [40 + (i % 11) * 0.5 for i in range(300)]
        interval = unpaired_interval(
            samples,
            statistic=lambda values: summarise(values).median,
            resamples=200,
            confidence=0.95,
            rng=rng(),
        )
        assert interval.lower <= interval.point <= interval.upper

    def test_it_carries_the_statistic_over_the_whole_sample_as_the_point(self):
        samples = [40.0, 41.0, 42.0, 43.0]
        interval = unpaired_interval(
            samples,
            statistic=lambda values: summarise(values).p90,
            resamples=50,
            confidence=0.95,
            rng=rng(),
        )
        assert interval.point == pytest.approx(percentile(samples, 0.9))


class TestSizing:
    def test_it_round_trips_the_pilot_when_the_target_is_the_achieved(self):
        assert required_samples(200, 0.0086, 0.0086) == 200

    def test_a_tighter_target_scales_by_the_square_of_the_ratio(self):
        assert required_samples(300, 0.0086, 0.0043) == 1200

    def test_a_non_integral_result_rounds_up(self):
        # 200 * (0.0086 / 0.0060)^2 = 410.9 — truncation would under-sample.
        assert required_samples(200, 0.0086, 0.0060) == 411

    def test_a_looser_target_never_returns_fewer_than_the_pilot(self):
        assert required_samples(200, 0.0086, 0.02) == 200

    def test_a_non_positive_target_raises(self):
        with pytest.raises(ValueError, match="positive"):
            required_samples(200, 0.0086, 0.0)


class TestScheduleGeneration:
    def schedule(self, **kwargs):
        defaults = {
            "block_a_pairs": 300,
            "block_b_samples": 250,
            "pilot_pairs": 50,
            "pilot_samples": 50,
            "segment": 100,
            "rng": rng(),
        }
        return generate_schedule(**{**defaults, **kwargs})

    def analysed(self, schedule):
        return [sample for sample in schedule if not sample.pilot]

    def test_each_block_reaches_its_own_n(self):
        schedule = self.analysed(self.schedule())
        pairs = {s.pair for s in schedule if s.block == "A"}
        b_samples = [s for s in schedule if s.block == "B"]
        assert len(pairs) == 300
        assert len(b_samples) == 250

    def test_every_block_a_pair_holds_both_variants_exactly_once(self):
        by_pair: dict[int, list[Variant]] = {}
        for sample in self.schedule():
            if sample.block == "A":
                by_pair.setdefault(sample.pair, []).append(sample.variant)
        assert by_pair
        for variants in by_pair.values():
            assert sorted(variants) == sorted([Variant.BASELINE, Variant.FAST])

    def test_block_b_samples_never_enter_a_pair(self):
        for sample in self.schedule():
            if sample.block == "B":
                assert sample.pair is None
                assert sample.variant is Variant.FALLBACK

    def test_segments_alternate_between_the_blocks(self):
        blocks = [s.block for s in self.analysed(self.schedule())]
        runs = [blocks[0]]
        runs += [b for a, b in pairwise(blocks) if a != b]
        assert len(runs) > 2, "a batched all-A-then-all-B schedule is rejected"
        assert set(runs) == {"A", "B"}

    def test_the_pilot_segments_run_first_and_are_flagged(self):
        schedule = self.schedule()
        pilot_len = len([s for s in schedule if s.pilot])
        assert pilot_len == 50 * 2 + 50
        assert all(s.pilot for s in schedule[:pilot_len])
        assert not any(s.pilot for s in schedule[pilot_len:])

    def test_pilot_pairs_are_disjoint_from_the_analysed_pairs(self):
        schedule = self.schedule()
        pilot = {s.pair for s in schedule if s.pilot and s.block == "A"}
        analysed = {s.pair for s in self.analysed(schedule) if s.block == "A"}
        assert pilot and analysed
        assert not pilot & analysed

    def test_a_fixed_seed_reproduces_the_schedule(self):
        first = self.schedule(rng=random.Random(7))
        second = self.schedule(rng=random.Random(7))
        assert first == second

    def test_within_pair_order_is_randomised_rather_than_alternated(self):
        firsts = [
            s.variant
            for s in self.schedule(block_a_pairs=400)
            if s.block == "A" and s.first_of_pair
        ]
        alternating = [
            Variant.BASELINE if i % 2 == 0 else Variant.FAST
            for i in range(len(firsts))
        ]
        assert set(firsts) == {Variant.BASELINE, Variant.FAST}
        assert firsts != alternating


class TestEnvelopeNormalisation:
    def test_the_legacy_shape_is_taken_verbatim(self):
        assert normalise_envelope(LEGACY_BLOCK) == (
            Decision.BLOCK,
            BLOCK_REASON,
        )

    def test_a_legacy_allow_is_taken_verbatim(self):
        envelope = json.dumps({"decision": "allow", "reason": ""})
        assert normalise_envelope(envelope) == (Decision.ALLOW, "")

    def test_a_rust_deny_normalises_to_block_and_never_to_allow(self):
        decision, reason = normalise_envelope(deny_envelope(BLOCK_REASON))
        assert decision is Decision.BLOCK
        assert reason == BLOCK_REASON

    def test_a_top_level_system_message_normalises_to_warn(self):
        envelope = json.dumps({"systemMessage": "colocated"})
        assert normalise_envelope(envelope) == (Decision.WARN, "colocated")

    def test_a_nested_system_message_normalises_to_warn(self):
        envelope = json.dumps(
            {"hookSpecificOutput": {"systemMessage": "colocated"}}
        )
        assert normalise_envelope(envelope) == (Decision.WARN, "colocated")

    def test_empty_stdout_is_degraded_rather_than_allow(self):
        assert normalise_envelope("")[0] is Decision.DEGRADED
        assert normalise_envelope("   \n")[0] is Decision.DEGRADED

    def test_unparseable_stdout_is_degraded(self):
        assert normalise_envelope("not json at all")[0] is Decision.DEGRADED

    def test_a_permission_decision_of_allow_is_unrecognised_not_block(self):
        envelope = json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "allow",
                    "permissionDecisionReason": "fine",
                }
            }
        )
        decision, reason = normalise_envelope(envelope)
        assert decision is Decision.UNRECOGNISED
        assert envelope in reason

    def test_a_session_start_envelope_is_unrecognised(self):
        envelope = json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "SessionStart",
                    "additionalContext": "ctx",
                }
            }
        )
        assert normalise_envelope(envelope)[0] is Decision.UNRECOGNISED

    def test_a_json_scalar_is_unrecognised(self):
        assert normalise_envelope("42")[0] is Decision.UNRECOGNISED

    @pytest.mark.parametrize(
        "row",
        json.loads(
            (
                Path(__file__).resolve().parents[3]
                / "cli/vcs-test-support/fixtures/vcs-guard/decision-table.json"
            ).read_text()
        )[:40],
    )
    def test_every_golden_row_round_trips_through_its_wire_shape(self, row):
        decision, reason = row["decision"], row["reason_pattern"]
        if decision == "block":
            wire = deny_envelope(reason)
            expected = (Decision.BLOCK, reason)
        elif decision == "warn":
            wire = json.dumps({"systemMessage": reason})
            expected = (Decision.WARN, reason)
        else:
            wire = ""
            expected = (Decision.DEGRADED, "")
        assert normalise_envelope(wire) == expected


class TestValidateSample:
    def test_a_matching_block_pair_is_accepted(self):
        verdict = validate_sample(
            LEGACY_BLOCK, deny_envelope(BLOCK_REASON), BLOCK_REASON
        )
        assert verdict.valid
        assert verdict.diagnostic == ""

    @pytest.mark.parametrize(
        "raw_g",
        [
            "",
            json.dumps({"systemMessage": "colocated"}),
            "{not json",
            json.dumps({"hookSpecificOutput": {"hookEventName": "X"}}),
        ],
        ids=["empty", "warn", "malformed", "unrecognised"],
    )
    def test_every_degraded_variant_shape_is_rejected(self, raw_g):
        verdict = validate_sample(LEGACY_BLOCK, raw_g, BLOCK_REASON)
        assert not verdict.valid
        assert verdict.diagnostic

    def test_the_wrong_reason_text_is_rejected(self):
        verdict = validate_sample(
            LEGACY_BLOCK, deny_envelope("some other reason"), BLOCK_REASON
        )
        assert not verdict.valid
        assert "reason" in verdict.diagnostic

    def test_a_degraded_baseline_is_rejected_too(self):
        verdict = validate_sample("", deny_envelope(BLOCK_REASON), BLOCK_REASON)
        assert not verdict.valid


class TestBrakes:
    def test_the_absolute_ceiling_governs_before_the_warm_up_window(self):
        assert not outlier_trip(499.0, arm_median=42.0, arm_count=19)
        assert outlier_trip(501.0, arm_median=42.0, arm_count=19)

    def test_the_warm_up_window_ends_at_twenty_samples(self):
        # At 19 samples the running median is not yet trusted, so a 6x
        # sample passes; at 20 the 5x rule takes over and trips it.
        assert not outlier_trip(252.0, arm_median=42.0, arm_count=19)
        assert outlier_trip(252.0, arm_median=42.0, arm_count=20)
        assert outlier_trip(252.0, arm_median=42.0, arm_count=21)

    def test_five_times_the_running_median_is_the_boundary(self):
        assert not outlier_trip(210.0, arm_median=42.0, arm_count=50)
        assert outlier_trip(210.1, arm_median=42.0, arm_count=50)

    def test_the_wall_clock_budget_is_exhausted_at_its_limit(self):
        assert not budget_exhausted(2099.0, 2100.0, 100, 1700)
        assert budget_exhausted(2100.0, 2100.0, 100, 1700)

    def test_the_sample_cap_exhausts_the_budget_too(self):
        assert not budget_exhausted(10.0, 2100.0, 1699, 1700)
        assert budget_exhausted(10.0, 2100.0, 1700, 1700)

    def test_drift_is_judged_on_the_gated_ratio_against_its_band(self):
        assert drift_verdict(1.2800, 1.2849, band=0.005)
        assert not drift_verdict(1.2800, 1.2851, band=0.005)
        assert not drift_verdict(1.2851, 1.2800, band=0.005)

    def test_the_retry_budget_permits_three_attempts_and_no_fourth(self):
        assert retry_budget(0, cap=3)
        assert retry_budget(2, cap=3)
        assert not retry_budget(3, cap=3)


class TestLogAppendedLines:
    def test_byte_identical_contents_are_accepted(self):
        assert log_appended_lines("a\nb\n", "a\nb\n") == []

    def test_an_appended_line_invalidates_rather_than_truncating(self):
        appended = log_appended_lines("a\n", "a\nb\n")
        assert appended == ["b"]

    def test_a_rewritten_prefix_is_reported_rather_than_diffed(self):
        with pytest.raises(ValueError, match="append-only"):
            log_appended_lines("a\n", "z\n")


def cell_states():
    """Every well-formed classifier input, by relative position.

    `cell_kind` and `robustness_ok` are coupled — `bool` for ratio cells,
    `None` for absolute ones — so they are enumerated as pairs rather than
    crossed, which would make branch 1 and branch 3 both unmatchable for
    `(ratio, None)` and leave the cascade with no verdict.
    """
    kinds = [
        (CellKind.ABSOLUTE, None),
        (CellKind.RATIO, True),
        (CellKind.RATIO, False),
    ]
    threshold = 50.0
    positions = [
        (threshold + 1, threshold + 2),
        (threshold, threshold + 1),
        (threshold - 1, threshold + 1),
        (threshold - 1, threshold),
        (threshold - 2, threshold - 1),
    ]
    for kind, robustness in kinds:
        for lower, upper in positions:
            for escalations in (0, 1):
                for validity in Validity:
                    for sizing in (True, False):
                        for applicable in (True, False):
                            for budget in (True, False):
                                for distance in (0.5, 2.0):
                                    yield {
                                        "cell_kind": kind,
                                        "lower": lower,
                                        "upper": upper,
                                        "threshold": threshold,
                                        "upper_distance": distance,
                                        "target_distance": 1.0,
                                        "robustness_ok": robustness,
                                        "escalations_used": escalations,
                                        "validity": validity,
                                        "sizing_feasible": sizing,
                                        "applicable": applicable,
                                        "budget_exhausted": budget,
                                    }


class TestClassifier:
    @pytest.mark.parametrize("state", cell_states())
    def test_every_well_formed_state_selects_exactly_one_branch(self, state):
        assert isinstance(classify(**state), Branch)

    def test_the_domain_is_covered_by_the_enumeration(self):
        branches = {classify(**state) for state in cell_states()}
        assert branches == set(Branch)

    @pytest.mark.parametrize(
        ("kind", "robustness"),
        [
            (CellKind.ABSOLUTE, True),
            (CellKind.ABSOLUTE, False),
            (CellKind.RATIO, None),
        ],
    )
    def test_an_ill_formed_kind_and_robustness_pair_raises(
        self, kind, robustness
    ):
        with pytest.raises(IllFormedCellError):
            classify(
                cell_kind=kind,
                lower=1.0,
                upper=2.0,
                threshold=3.0,
                upper_distance=0.5,
                target_distance=1.0,
                robustness_ok=robustness,
                escalations_used=0,
                validity=Validity.VALID,
                sizing_feasible=True,
                applicable=True,
                budget_exhausted=False,
            )

    def state(self, **overrides):
        base = {
            "cell_kind": CellKind.ABSOLUTE,
            "lower": 40.0,
            "upper": 45.0,
            "threshold": 50.0,
            "upper_distance": 0.5,
            "target_distance": 1.0,
            "robustness_ok": None,
            "escalations_used": 0,
            "validity": Validity.VALID,
            "sizing_feasible": True,
            "applicable": True,
            "budget_exhausted": False,
        }
        return {**base, **overrides}

    def test_an_interval_below_the_ceiling_passes(self):
        assert classify(**self.state()) is Branch.PASS

    def test_the_upper_bound_exactly_at_the_ceiling_passes(self):
        assert classify(**self.state(upper=50.0)) is Branch.PASS

    def test_the_lower_bound_exactly_at_the_ceiling_is_indeterminate(self):
        assert (
            classify(**self.state(lower=50.0, upper=55.0))
            is Branch.INDETERMINATE
        )

    def test_a_lower_bound_above_the_ceiling_fails(self):
        assert classify(**self.state(lower=51.0, upper=55.0)) is Branch.FAIL

    def test_a_straddling_interval_is_indeterminate(self):
        assert (
            classify(**self.state(lower=45.0, upper=55.0))
            is Branch.INDETERMINATE
        )

    def test_an_imprecise_interval_is_indeterminate_before_escalation(self):
        assert (
            classify(**self.state(upper_distance=2.0)) is Branch.INDETERMINATE
        )

    def test_a_ratio_cell_failing_robustness_is_indeterminate(self):
        assert (
            classify(
                **self.state(cell_kind=CellKind.RATIO, robustness_ok=False)
            )
            is Branch.INDETERMINATE
        )

    def test_a_ratio_cell_clearing_robustness_passes(self):
        assert (
            classify(**self.state(cell_kind=CellKind.RATIO, robustness_ok=True))
            is Branch.PASS
        )

    @pytest.mark.parametrize(
        "overrides",
        [
            {"lower": 45.0, "upper": 55.0},
            {"cell_kind": CellKind.RATIO, "robustness_ok": False},
            {"upper_distance": 2.0},
        ],
        ids=["straddle", "robustness", "imprecise"],
    )
    def test_a_spent_escalation_is_terminal_for_each_cause(self, overrides):
        state = self.state(escalations_used=1, **overrides)
        assert classify(**state) is Branch.TERMINAL

    def test_a_spent_escalation_does_not_block_a_pass_or_a_fail(self):
        assert classify(**self.state(escalations_used=1)) is Branch.PASS
        assert (
            classify(**self.state(escalations_used=1, lower=51.0, upper=55.0))
            is Branch.FAIL
        )

    @pytest.mark.parametrize(
        ("validity", "expected"),
        [
            (Validity.INVALID_PRE_SAMPLING, Branch.INVALID_PRE),
            (Validity.INVALID_POST_RUN, Branch.INVALID_POST),
        ],
    )
    def test_an_invalid_session_selects_five_whatever_the_bounds(
        self, validity, expected
    ):
        assert classify(**self.state(validity=validity)) is expected
        assert (
            classify(**self.state(validity=validity, lower=51.0, upper=55.0))
            is expected
        )

    def test_infeasible_sizing_selects_six_a(self):
        assert (
            classify(**self.state(sizing_feasible=False)) is Branch.INFEASIBLE
        )

    def test_an_exhausted_budget_selects_six_b(self):
        assert classify(**self.state(budget_exhausted=True)) is Branch.BUDGET

    def test_an_inapplicable_cell_selects_seven_ahead_of_everything(self):
        state = self.state(
            applicable=False,
            validity=Validity.INVALID_PRE_SAMPLING,
            sizing_feasible=False,
            budget_exhausted=True,
        )
        assert classify(**state) is Branch.NOT_APPLICABLE

    def test_invalidity_precedes_infeasible_sizing(self):
        state = self.state(
            validity=Validity.INVALID_PRE_SAMPLING, sizing_feasible=False
        )
        assert classify(**state) is Branch.INVALID_PRE

    def test_a_budget_abort_precedes_a_terminal_indeterminate(self):
        state = self.state(
            budget_exhausted=True, escalations_used=1, lower=45.0, upper=55.0
        )
        assert classify(**state) is Branch.BUDGET


class TestClosureVerdict:
    def cells(self, **overrides):
        base = {
            "C1": Branch.PASS,
            "C2": Branch.PASS,
            "C3": Branch.PASS,
            "C4": Branch.PASS,
            "C5": Branch.PASS,
            "C6": Branch.FAIL,
        }
        base.update(overrides)
        return [
            CellOutcome(cell=cell, gates=cell != "C6", branch=branch)
            for cell, branch in base.items()
        ]

    def test_every_gating_cell_passing_closes(self):
        assert closure_verdict(self.cells())

    def test_c6_is_ignored_in_every_branch(self):
        for branch in Branch:
            assert closure_verdict(self.cells(C6=branch))

    @pytest.mark.parametrize(
        "branch",
        [
            Branch.FAIL,
            Branch.INDETERMINATE,
            Branch.TERMINAL,
            Branch.INVALID_PRE,
            Branch.INVALID_POST,
            Branch.INFEASIBLE,
            Branch.BUDGET,
        ],
    )
    def test_one_failing_gating_cell_blocks_closure(self, branch):
        assert not closure_verdict(self.cells(C3=branch))

    def test_a_branch_seven_gating_cell_needs_a_recorded_acceptance(self):
        cells = [
            c
            if c.cell != "C3"
            else CellOutcome("C3", gates=True, branch=Branch.NOT_APPLICABLE)
            for c in self.cells()
        ]
        assert not closure_verdict(cells)

    def test_a_branch_seven_gating_cell_with_acceptance_closes(self):
        cells = [
            c
            if c.cell != "C3"
            else CellOutcome(
                "C3",
                gates=True,
                branch=Branch.NOT_APPLICABLE,
                accepted_by="Toby Clemson",
            )
            for c in self.cells()
        ]
        assert closure_verdict(cells)

    def test_every_gating_cell_in_branch_seven_with_acceptance_closes(self):
        cells = [
            CellOutcome(
                c.cell,
                gates=c.gates,
                branch=Branch.NOT_APPLICABLE,
                accepted_by="Toby Clemson" if c.gates else None,
            )
            for c in self.cells()
        ]
        assert closure_verdict(cells)

    def test_an_empty_cell_set_does_not_close(self):
        assert not closure_verdict([])


class TestExpectedDecision:
    def test_a_legacy_probe_yields_its_own_decision(self):
        assert expected_decision(LEGACY_BLOCK) == (Decision.BLOCK, BLOCK_REASON)

    def test_a_rust_deny_probe_yields_block(self):
        assert expected_decision(deny_envelope("r")) == (Decision.BLOCK, "r")

    def test_a_warn_probe_yields_warn(self):
        envelope = json.dumps({"systemMessage": "colocated"})
        assert expected_decision(envelope) == (Decision.WARN, "colocated")

    def test_empty_stdout_refuses_rather_than_yielding_an_expectation(self):
        with pytest.raises(ValueError, match="no usable decision"):
            expected_decision("")

    def test_an_unrecognised_probe_refuses_too(self):
        with pytest.raises(ValueError, match="no usable decision"):
            expected_decision(json.dumps({"hookSpecificOutput": {}}))


class TestAcceleratorOverrideKeys:
    def test_it_reports_the_offending_key_names(self):
        env = {"PATH": "/usr/bin", "ACCELERATOR_CACHE_DIR": "/tmp/x"}
        assert accelerator_override_keys(env) == ["ACCELERATOR_CACHE_DIR"]

    def test_a_clean_environment_reports_nothing(self):
        assert accelerator_override_keys({"PATH": "/usr/bin"}) == []

    def test_the_release_base_url_is_permitted_but_still_reported(self):
        env = {"ACCELERATOR_RELEASE_BASE_URL": "https://mirror.example"}
        assert accelerator_override_keys(env) == []
        assert accelerator_override_keys(env, permitted=()) == [
            "ACCELERATOR_RELEASE_BASE_URL"
        ]

    def test_it_matches_names_not_values(self):
        env = {"EDITOR": "ACCELERATOR_BIN"}
        assert accelerator_override_keys(env) == []


class TestTmpContainment:
    def test_a_symlinked_temp_root_is_accepted_on_both_sides(self, tmp_path):
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "link"
        link.symlink_to(real)
        assert tmp_containment(link / "artefact", real)

    def test_a_path_outside_the_root_is_rejected(self, tmp_path):
        outside = tmp_path / "outside"
        root = tmp_path / "root"
        root.mkdir()
        assert not tmp_containment(outside, root)

    def test_the_root_itself_is_not_contained(self, tmp_path):
        assert not tmp_containment(tmp_path, tmp_path)


class TestCeilingDirectories:
    def test_it_canonicalises_a_symlinked_root(self, tmp_path):
        real = tmp_path / "real"
        real.mkdir()
        link = tmp_path / "link"
        link.symlink_to(real)
        assert ceiling_directories(link) == str(real.resolve())


class TestUnchangedArtefacts:
    def witness(self, **kwargs):
        base = {"inode": 1, "mtime": 100.0, "digest": "abc"}
        return {"launcher": ArtefactState(**{**base, **kwargs})}

    def test_identical_state_is_accepted(self):
        assert unchanged_artefacts(self.witness(), self.witness()) == []

    def test_a_changed_inode_is_reported(self):
        assert unchanged_artefacts(self.witness(), self.witness(inode=2))

    def test_a_changed_mtime_is_reported(self):
        assert unchanged_artefacts(self.witness(), self.witness(mtime=101.0))

    def test_a_changed_digest_is_reported(self):
        assert unchanged_artefacts(self.witness(), self.witness(digest="def"))

    def test_a_missing_file_is_reported_rather_than_ignored(self):
        problems = unchanged_artefacts(self.witness(), {"launcher": None})
        assert problems and "missing" in problems[0]

    def test_an_appearing_file_is_reported_too(self):
        problems = unchanged_artefacts({"launcher": None}, self.witness())
        assert problems


class TestResolveCpuCount:
    def test_a_resolving_cgroup_quota_wins(self):
        count, rung = resolve_cpu_count(
            CpuProbes(cgroup_cpu_max="200000 100000", process_cpu_count=10)
        )
        assert (count, rung) == (2, "cgroup-v2")

    def test_the_literal_max_means_the_rung_did_not_fire(self):
        count, rung = resolve_cpu_count(
            CpuProbes(cgroup_cpu_max="max 100000", process_cpu_count=10)
        )
        assert (count, rung) == (10, "process-cpu-count")

    def test_an_absent_cgroup_falls_through(self):
        count, rung = resolve_cpu_count(
            CpuProbes(cgroup_cpu_max=None, process_cpu_count=8)
        )
        assert (count, rung) == (8, "process-cpu-count")

    def test_an_unparseable_quota_falls_through(self):
        count, rung = resolve_cpu_count(
            CpuProbes(cgroup_cpu_max="garbage", process_cpu_count=8)
        )
        assert (count, rung) == (8, "process-cpu-count")

    def test_a_fractional_quota_rounds_up_to_a_whole_cpu(self):
        count, rung = resolve_cpu_count(
            CpuProbes(cgroup_cpu_max="150000 100000", process_cpu_count=10)
        )
        assert (count, rung) == (2, "cgroup-v2")


class TestPowerState:
    def test_a_resolving_probe_is_recorded_stripped(self):
        probes = [["pmset", "-g", "ps"]]
        state = power_state(lambda argv: f"  output of {argv[0]}\n", probes)
        assert state == {"pmset": "output of pmset"}

    def test_an_absent_probe_names_the_source_rather_than_propagating(self):
        def runner(argv):
            raise FileNotFoundError(argv[0])

        assert power_state(runner, [["pmset", "-g", "ps"]]) == {
            "pmset": "no reading from pmset -g ps"
        }

    def test_a_denied_probe_names_the_source_too(self):
        def runner(argv):
            raise PermissionError(argv[0])

        assert power_state(runner, [["cat", "/sys/class/power_supply/AC"]]) == {
            "cat": "no reading from cat /sys/class/power_supply/AC"
        }

    def test_a_silent_probe_names_the_source_it_probed(self):
        assert power_state(lambda argv: "  \n", [["cat", "/sys/x"]]) == {
            "cat": "no reading from cat /sys/x"
        }


class TestObservedChip:
    """The brand string, parsed rather than read off line one.

    `lscpu -J` reports the brand under a "Model name" field, so its first line
    is the literal `{` — which no recorded chip could ever match, so the
    `calibrated` note could never hold on linux.
    """

    LSCPU_JSON = json.dumps(
        {
            "lscpu": [
                {"field": "Architecture:", "data": "aarch64"},
                {
                    "field": "Vendor ID:",
                    "data": "ARM",
                    "children": [
                        {
                            "field": "Model name:",
                            "data": "Neoverse-N1",
                            "children": [{"field": "Model:", "data": "1"}],
                        }
                    ],
                },
            ]
        }
    )
    LSCPU_PLAIN = (
        "Architecture:        aarch64\n"
        "Model name:          Neoverse-N1\n"
        "BogoMIPS:            50.00\n"
    )

    def diagnostics(self, *, sysctl="", lscpu_json="", lscpu_plain=""):
        def runner(argv):
            key = tuple(argv)
            if key == ("sysctl", "-n", "machdep.cpu.brand_string"):
                if sysctl is None:
                    raise FileNotFoundError("sysctl")
                return sysctl
            if key == ("lscpu", "-J"):
                return lscpu_json
            if key == ("lscpu",):
                return lscpu_plain
            raise FileNotFoundError(argv[0])

        return runner

    def test_it_parses_the_brand_from_lscpu_json_not_its_first_line(self):
        chip = observed_chip(
            self.diagnostics(sysctl=None, lscpu_json=self.LSCPU_JSON)
        )
        assert chip == "Neoverse-N1"

    def test_it_falls_back_to_the_plain_lscpu_model_name_line(self):
        chip = observed_chip(
            self.diagnostics(sysctl="", lscpu_plain=self.LSCPU_PLAIN)
        )
        assert chip == "Neoverse-N1"

    def test_the_darwin_sysctl_branch_returns_its_brand_verbatim(self):
        chip = observed_chip(self.diagnostics(sysctl="Apple M4 Max\n"))
        assert chip == "Apple M4 Max"


class TestPilotSizing:
    def test_h_zero_is_the_upper_distance_not_the_half_width(self):
        # 0.0151 below the point, 0.0086 above it: the half-width 0.0119
        # corresponds to neither tail.
        interval = Interval(point=1.2813, lower=1.2662, upper=1.2899)
        n, feasible = pilot_sizing(
            interval, target=0.0043, pilot_n=300, cap=7000
        )
        assert feasible
        assert n == required_samples(300, 0.0086, 0.0043)

    def test_a_worse_dispersion_pilot_sizes_up(self):
        tight = Interval(point=1.28, lower=1.27, upper=1.285)
        loose = Interval(point=1.28, lower=1.26, upper=1.30)
        assert (
            pilot_sizing(loose, target=0.003, pilot_n=200, cap=99999)[0]
            > pilot_sizing(tight, target=0.003, pilot_n=200, cap=99999)[0]
        )

    def test_a_target_beyond_the_cap_is_infeasible(self):
        interval = Interval(point=1.2813, lower=1.2662, upper=1.2899)
        n, feasible = pilot_sizing(
            interval, target=0.0001, pilot_n=300, cap=6900
        )
        assert not feasible
        assert n > 6900


class TestPlatformConstants:
    def table(self):
        return {
            ("Darwin", "arm64"): PlatformEntry(
                key="darwin-arm64",
                path_tools=("bash",),
                power_probes=(["pmset", "-g", "ps"],),
                median_ceiling_fast_ms=50.0,
                p90_ceiling_fast_ms=60.0,
                median_ceiling_fallback_ms=70.0,
                p90_ceiling_fallback_ms=80.0,
                bash_floor_ms=7.8,
                true_floor_ms=1.95,
                reference_bash="GNU bash, version 3.2.57",
                calibration=Calibration(
                    session="calibrating-session",
                    chip="Apple M4 Max",
                    bash="GNU bash, version 3.2.57",
                    shasum="Perl shasum 6.04",
                ),
            )
        }

    def test_a_calibrated_key_returns_its_entry(self):
        entry = platform_constants(("Darwin", "arm64"), self.table())
        assert entry is not None
        assert entry.median_ceiling_fast_ms == 50.0

    def test_an_uncalibrated_key_returns_nothing(self):
        assert platform_constants(("Linux", "riscv64"), self.table()) is None

    def test_a_non_host_key_exercises_the_other_platform_path(self):
        table = self.table()
        table[("Linux", "x86_64")] = PlatformEntry(
            key="linux-x64",
            path_tools=("bash",),
            power_probes=(),
            median_ceiling_fast_ms=45.0,
            p90_ceiling_fast_ms=55.0,
            median_ceiling_fallback_ms=65.0,
            p90_ceiling_fallback_ms=75.0,
            bash_floor_ms=5.0,
            true_floor_ms=1.0,
            reference_bash="GNU bash, version 5.2.21",
            calibration=None,
        )
        entry = platform_constants(("Linux", "x86_64"), table)
        assert entry is not None
        assert entry.key == "linux-x64"
        assert entry.calibration is None

    def test_the_host_table_carries_every_shipped_platform_key(self):
        assert set(PLATFORM_TABLE) >= {("Darwin", "arm64")}

    def test_a_calibrated_entry_demotes_on_a_provenance_mismatch(self):
        entry = platform_constants(("Darwin", "arm64"), self.table())
        assert entry is not None
        assert calibration_holds(
            entry,
            observed_chip="Apple M4 Max",
            observed_bash="GNU bash, version 3.2.57",
            observed_shasum="Perl shasum 6.04",
        )
        assert not calibration_holds(
            entry,
            observed_chip="Apple M1",
            observed_bash="GNU bash, version 3.2.57",
            observed_shasum="Perl shasum 6.04",
        )

    def test_an_uncalibrated_entry_never_holds(self):
        table = self.table()
        entry = table[("Darwin", "arm64")]
        bare = replace(entry, calibration=None)
        assert not calibration_holds(
            bare, observed_chip="x", observed_bash="y", observed_shasum="z"
        )


class TestPlatformKeyResolution:
    def test_the_host_key_is_the_default(self):
        key, source = resolve_platform_key(option=None, env={})
        assert source == "host"
        assert key == (platform.system(), platform.machine())

    def test_the_task_option_wins(self):
        key, source = resolve_platform_key(option="Linux/x86_64", env={})
        assert key == ("Linux", "x86_64")
        assert source == "--platform-key"

    def test_the_env_fallback_is_honoured_and_named(self):
        key, source = resolve_platform_key(
            option=None, env={PLATFORM_KEY_ENV: "Linux/aarch64"}
        )
        assert key == ("Linux", "aarch64")
        assert source == PLATFORM_KEY_ENV

    def test_the_override_env_var_carries_no_accelerator_prefix(self):
        assert not PLATFORM_KEY_ENV.startswith("ACCELERATOR_")


class TestResidualVerdict:
    def terms(self, total: float, spread: float = 0.2):
        # Four terms summing to `total`, each with the same upper distance.
        each = total / 4
        return [
            Interval(point=each, lower=each - spread, upper=each + spread)
            for _ in range(4)
        ]

    def test_a_residual_inside_the_band_closes(self):
        verdict = residual_verdict(self.terms(43.0), 42.28, attempts_used=0)
        assert verdict.closed
        assert not verdict.remeasure

    def test_the_band_never_falls_below_the_floor(self):
        verdict = residual_verdict(self.terms(43.0), 42.28, attempts_used=0)
        assert verdict.band == pytest.approx(1.5)

    def test_propagated_uncertainty_dominates_when_it_exceeds_the_floor(self):
        verdict = residual_verdict(
            self.terms(43.0, spread=2.0), 42.28, attempts_used=0
        )
        assert verdict.band == pytest.approx(4.0)

    def test_equal_magnitude_residuals_of_both_signs_are_treated_alike(self):
        over = residual_verdict(self.terms(45.0), 42.28, attempts_used=0)
        under = residual_verdict(self.terms(39.56), 42.28, attempts_used=0)
        assert over.closed == under.closed
        assert over.absolute_residual == pytest.approx(under.absolute_residual)
        assert over.signed_residual == pytest.approx(-under.signed_residual)

    def test_a_residual_outside_the_band_triggers_a_re_measurement(self):
        verdict = residual_verdict(self.terms(48.0), 42.28, attempts_used=0)
        assert not verdict.closed
        assert verdict.remeasure

    def test_the_second_attempt_exhausts_the_cap(self):
        verdict = residual_verdict(self.terms(48.0), 42.28, attempts_used=2)
        assert not verdict.closed
        assert not verdict.remeasure


class TestCriterionConstantsLockstep:
    """The doc block and `criterion_constants()` must agree, both ways.

    Deliberately does not read `meta/`: corpus documents have their own gate.
    This table is the authoritative numeric source, so the two cannot drift
    without the doc block changing.
    """

    def block(self) -> dict[str, float]:
        text = README.read_text()
        start = text.index(CONSTANTS_HEADING)
        end = text.index("\n### ", start + len(CONSTANTS_HEADING))
        pattern = re.compile(r"^- `([^`]+)` = (-?[\d.]+)$", re.MULTILINE)
        return {
            name: float(value)
            for name, value in pattern.findall(text[start:end])
        }

    def test_the_section_exists(self):
        assert CONSTANTS_HEADING in README.read_text()

    def test_every_constant_appears_in_the_doc_block(self):
        missing = set(criterion_constants()) - set(self.block())
        assert not missing

    def test_every_documented_number_resolves_to_a_named_constant(self):
        stale = set(self.block()) - set(criterion_constants())
        assert not stale

    def test_every_documented_value_matches_its_constant(self):
        documented = self.block()
        for name, value in criterion_constants().items():
            assert documented[name] == pytest.approx(float(value)), name

    def test_the_gate_numbers_are_per_platform_rather_than_host_constants(self):
        keys = set(self.block())
        assert any(key.startswith("darwin-arm64.") for key in keys)
        assert "darwin-arm64.bash_floor_ms" in keys


def _measure_prose() -> str:
    text = README.read_text()
    start = text.index("### The measure namespace")
    return " ".join(
        text[start : text.index("\n### Criterion constants")].split()
    )


class TestMeasureNamespaceDocs:
    def test_the_namespace_has_its_own_conventions_subsection(self):
        assert "### The measure namespace" in README.read_text()

    def test_build_is_documented_without_a_quiet_host(self):
        section = _measure_prose()
        for required in (
            "measure:build",
            ".accelerator-measure/build/",
            "--keep",
            "needs no quiet host",
            "lower bound",
            "`presence`",
            "`conditions`",
            "--isolate",
            "--skip-deps",
            "run-2-test_unit_cli.log",
            "_isolated",
            "--cache-state incremental",
            "--cache-state cold",
            "cold-trash-",
            ".accelerator-dev-launcher",
            "CONTRIBUTING.md#faster-local-builds-on-macos",
            "measure:compare-builds",
            "--task",
        ):
            assert required in section, required

    def test_ci_timing_is_documented(self):
        section = _measure_prose()
        for required in (
            "measure:ci-run",
            ".accelerator-measure/ci/",
            "--offline",
            "--copies",
            "copy.json",
            "attempt-<n>/record.json",
            "[--record <path>]",
            "API requests",
            "gh auth login",
            "gh auth status",
            "(HTTP 404)",
            "the runner speed the job's probe line reports",
            "`schema_version` 2",
            "less the probe step's duration",
            "the probe yields no task figure",
            "A change to the record's shape bumps its `schema_version`",
        ):
            assert required in section, required

    def test_runner_speed_probe_is_documented(self):
        section = _measure_prose()
        for required in (
            "mise run host:runner-speed",
            "runner speed:",
            "checksum",
            "not measured",
            "every `main.yml` job that runs `mise run host:cpu-counts`",
            "every experiment repetition job",
            "`timeout-minutes: 2`",
            "`RunnerSpeedNotProbedError`",
            "finish it from a workspace at its base",
            "a job under test that does not probe its runner",
            "Its single-core part runs one unit in one worker",
            "Its memory part",
            "at most 20 s on every ubuntu runner",
            "at most 20 s on a 3-CPU macOS runner",
        ):
            assert required in section, required

    def test_the_example_probe_line_is_a_pinned_contract_line(self):
        examples = re.findall(
            r"```text\n(runner speed: [^\n]*)\n```", README.read_text()
        )

        assert len(examples) == 1, examples
        line = RUNNER_SPEED_LINE.fullmatch(examples[0])
        assert line is not None, examples[0]
        assert [
            part["part"] for part in RUNNER_SPEED_PART.finditer(line["parts"])
        ] == list(SHIPPED_WORKLOAD)
        assert line["checksum"] == PINNED_CHECKSUM

    def test_runner_speed_calibration_is_documented(self):
        section = _measure_prose()
        for required in (
            "mise run measure:calibrate-speed -- --experiment <slug>",
            "[--run <run-ref>]",
            "--os <os> [--cpus <n>]",
            "[--write]",
            "[--offline]",
            "runner_speed_calibration.toml",
            "`format_version`",
            "A/A experiment",
            "`--base X --candidate X`",
            "warm",
            "10%",
            "guard band",
            "twice its guard band",
            "holds",
            "one group observed",
            "fails",
            "too cold",
            "too few warm yet",
            "Every result exits 0",
            "a refusal exits 1",
            "`NotAnAaExperimentError`",
            "`RunNotInExperimentError`",
            "`RunsRequiredOfflineError`",
            "`UnknownSlugError`",
            "`InvalidStratumError`",
            "`NoRepetitionInTheStratumError`",
            "`MixedRunnerLabelsError`",
            "`UnreadableCalibrationFileError`",
            "When to recalibrate",
            "when a comparison reports it",
            "the pinned Python",
            "with its ledger entry",
            "All seven",
        ):
            assert required in section, required

    def test_failure_attribution_is_documented(self):
        section = _measure_prose()
        for required in (
            "[--signatures <path>]",
            "tasks/shared/ci_timing/failure_signatures.toml",
            "[[signature]]",
            "`step`, `task` and `pattern`",
            "the first signature, in file order, that matches",
            "`unmatched`",
            "`##[error]`",
            "SHA-256",
        ):
            assert required in section, required

    def test_baseline_inventory_is_documented(self):
        section = _measure_prose()
        for required in (
            "measure:baseline-inventory",
            "PP-1014-baseline-inventory-choices.json",
            "--check",
            "runs offline",
            "API requests: 0",
            "after a change to `tasks/shared/ci_timing/`",
        ):
            assert required in section, required

    def test_the_baseline_inventory_stored_form_is_documented(self):
        section = _measure_prose()
        for required in (
            "inventory format version 2",
            "PP-1014-baseline-inventory/tests/",
            "`<inventory file's stem>/tests/<name>.json`",
            "`test%3Aunit%3Atasks.json`",
            "`test_files`",
            "`sha256:<hex>`",
            "derived from the lane sources",
            "an unlisted test file",
            "keeps its file name and its `<stem>/tests/` directory",
            "`InventoryDocument` and `LeafTestsDocument`",
        ):
            assert required in section, required

    def test_the_baseline_inventory_choices_format_is_documented(self):
        section = _measure_prose()
        for required in (
            "`format_version` 3",
            "`misread_identities`",
            "index format version 3",
            "each misread identity, as read and as it ran",
            "`window_opening`",
            "`listing`",
            "`contending_runs`",
            "`counted_by`",
            "`not merged`",
            "contending-runs/<run-id>/attempt-<n>/jobs.json",
            "(remedy: <kind>)",
            "`choices`",
            "`evidence`",
            "`regenerate`",
            "`stop`",
        ):
            assert required in section, required

    def test_the_baseline_inventory_window_and_runner_checks_are_documented(
        self,
    ):
        section = _measure_prose()
        for required in (
            "every `macos-latest` job that ran, judged or not, ran on 3 CPUs",
            "the Intel class is outside the rule",
            "`measure:ci-run`'s own qualification is unchanged",
            "`does-not-qualify` only when it does not qualify",
            "`.github/workflows/main.yml`",
            "`.github/workflows/runtime-pin-guard.yml`",
            "nothing in the set may start before it",
            "before the first improvement merged",
            "the latest attempt time in the set",
            "the latest contract fix",
            "at or after the cut-off",
            "the baseline `main` run's workflow",
            "`${{ matrix.os }}`",
        ):
            assert required in section, required

    def test_the_baseline_inventory_evidence_checks_are_documented(self):
        section = _measure_prose()
        for required in (
            "listings/<name>.json",
            "pull-requests/<n>/pull.json",
            "pull-requests/<n>/commits.json",
            "reads/api-reads.jsonl",
            "`listing <name> <API path>`",
            "`pull request <n> commits`",
            "`measure:ci-run <run-id>/<attempt>`",
            "exactly one succeeded read",
            "1,000 requests",
            "`unverifiable-pull-request-head`",
            "the head branch",
            "the improvement merges",
            "the scheduled run",
            "every listed attempt",
        ):
            assert required in section, required

    def test_the_coverage_check_is_documented(self):
        section = _measure_prose()
        for required in (
            "mise run measure:check-coverage",
            "--removed '<leaf>|<os>|<identity>=<commit>'",
            "A `<run-ref>` is `<run-id>`, or `<run-id>/<attempt>`",
            "A removal also lowers its lane's expected count; a rename "
            "does not",
            "nothing checks that the new name runs",
            "Fetching pull-request heads",
            "--mapping",
            "jj git import",
            "refs/pull/*/head",
            "## Ordinary removals and renames",
            "not applied",
            "`schema_version` 2",
            "changes the test file",
            "Malformed ledger entries",
        ):
            assert required in section, required

    def test_comparing_ci_runs_is_documented(self):
        section = _measure_prose()
        for required in (
            "measure:compare-ci",
            "--baseline <run-ref>",
            "--candidate <run-ref>",
            "<run-id>[/<attempt>]",
            "--os macos --cpus 3",
            "job:<job>",
            "task:<job>/<task>[#<step>]",
            "critical-path",
            "--qualifying-only",
            "--json",
            "`schema_version`",
            "Every verdict exits 0",
            "too few runs",
            "rejected",
            "accepted",
            "within noise",
            "[--pooled-stratum]",
            "speed class",
            "**too thin**",
            "the runs each arm needs",
            "the test-count guard",
            "whatever its speed class",
            "a failed task rejects even when no class is judged",
            "the shell-form jobs",
            "stratum not calibrated: every runner is judged as one class",
            "uncalibrated: judged as one class of unmeasured speed",
            "the committed entry is missing",
            "`recalibration_needed`",
            "comparison document version 2",
            "`pooled_across_speed_classes`",
            "pooled across speed classes",
            "never the default",
            "PP-1017",
            "judged from a workspace at its base",
            "[--set-aside <job-id> ...]",
            "set aside by ci-experiment:push for a re-run",
            "unless its job was set aside",
            "A summed lane's count leaves out a set-aside job's tests",
            "a set-aside job with its `job_id`",
            "Text that is not a bare job ID, a job ID of no run given",
            "a reader of version 2 accepts a left-out reason or key it does "
            "not know",
        ):
            assert required in section, required

    def test_a_run_holding_a_set_aside_job_is_given_with_it(self):
        section = _measure_prose()
        for required in (
            "give that run to `measure:compare-ci` with `--set-aside`",
            "the job IDs listed beside it",
        ):
            assert required in section, required
        for gone in (
            "reads every job of each run it is given",
            "is not given to it",
            "until PP-1085",
        ):
            assert gone not in section, gone

    def test_qualification_is_documented(self):
        section = _measure_prose()
        for required in (
            "A run qualifies when",
            "its required jobs (the jobs the `CI passed` gate needs)",
            "succeeding or failing",
            "A workflow with no `CI passed` gate never qualifies",
            "3-CPU runners",
            "a `push` run whose workflow defines a `prerelease` job",
            "the prerelease and every job it needs",
            "every job the gate needs",
            "only their macOS jobs are held to 3 CPUs",
            "Its required jobs must still have finished",
            "do not count",
            "final for qualification while the run still awaits approval",
        ):
            assert required in section, required

    def test_the_accuracy_check_is_documented(self):
        section = _measure_prose()
        for required in (
            "measure:check-ci-accuracy",
            "tasks/shared/ci_timing/reference_figures.toml",
            "`ok`, `MISS`, `UNMAPPED`, `UNALLOWED` or `UNREADABLE`",
            "early to mid-March 2027",
            "the reference copies are to be preserved",
            "--offline --copies <root>",
        ):
            assert required in section, required

    def test_the_release_estimate_is_documented(self):
        section = _measure_prose()
        for required in (
            "measure:estimate-release",
            "--run",
            "--workflow",
            "--allowances",
            "release_step_allowances.toml",
            "release-only step",
            "skipped by its condition",
            "left out",
        ):
            assert required in section, required

    def test_taking_a_comparable_record_is_documented(self):
        section = _measure_prose()
        start = section.index("Taking a baseline or condition record")
        rules = section[start:]
        for required in (
            "`none`",
            "`devtools`",
            "`devtools+ide-exclusion`",
            "keep the IDE open",
            "retake on any fetch failure",
            "nothing heavy in any other workspace",
        ):
            assert required in rules, required
        assert "make no commit" not in rules

    def test_it_states_every_prerequisite_a_run_needs(self):
        text = README.read_text()
        start = text.index("### The measure namespace")
        section = text[start : text.index("\n### Criterion constants")]
        for prerequisite in (
            "quiet",
            "network egress",
            "published signed release",
            "measure:teardown",
            ".accelerator-measure/manifest.json",
        ):
            assert prerequisite in section


class TestArtefactManifestCoverage:
    """Exhaustiveness is a property of the enumeration, not of a directory."""

    def source(self) -> str:
        return (REPO / "tasks/measure.py").read_text()

    def test_every_kind_is_created_through_the_register_seam(self):
        registered = set(
            re.findall(
                r"register_artefact\(\s*ArtefactKind\.([A-Z_]+)", self.source()
            )
        )
        assert registered == {kind.name for kind in ArtefactKind}

    def test_the_manifest_is_not_a_row_in_its_own_table(self):
        # It is the interlock token, not a managed artefact: the containment
        # guard admits the temp parent, bin/.tmp-* and the manifest directory,
        # and a manifest row would fail the absence assertion on every run.
        assert MANIFEST_NAME not in {kind.value for kind in ArtefactKind}

    def test_the_manifest_lives_outside_the_launchers_cache_root(self):
        assert MANIFEST_DIRNAME != "bin"
        assert not MANIFEST_DIRNAME.startswith(CACHE_TEMP_PREFIX)

    def test_the_manifest_directory_is_gitignored(self):
        ignored = (REPO / ".gitignore").read_text()
        assert f"/{MANIFEST_DIRNAME}/" in ignored


class FakeWitness:
    def __init__(self, entries=(), log=None):
        self._entries = list(entries)
        self._log = log
        self.removed: list[Path] = []

    def state(self, path):
        return ArtefactState(inode=1, mtime=1.0, digest="d") if path else None

    def entries(self, path):
        del path
        return sorted(self._entries)

    def read_text(self, path):
        del path
        return self._log

    def remove(self, path):
        self.removed.append(path)
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink()


class FakeHost:
    def __init__(self, temp_root: Path, env=None):
        self._temp_root = temp_root
        self._env = env or {}

    def env(self):
        return self._env

    def loadavg(self):
        return (0.1, 0.2, 0.3)

    def cpu_probes(self):
        return CpuProbes(cgroup_cpu_max=None, process_cpu_count=8)

    def temp_root(self):
        return self._temp_root


def fake_session(plugin_root: Path, temp_root: Path, **kwargs):
    return MeasurementSession(
        plugin_root,
        witness=kwargs.pop("witness", FakeWitness()),
        diagnostics=kwargs.pop("diagnostics", lambda argv: ""),
        host=FakeHost(temp_root),
    )


@pytest.fixture
def plugin_root(tmp_path, monkeypatch):
    """A plugin root carrying just enough for the session to capture state."""
    root = tmp_path / "plugin"
    (root / "keys").mkdir(parents=True)
    (root / "bin").mkdir()
    (root / "scripts").mkdir()
    (root / "hooks").mkdir()
    shutil.copy(
        REPO / "keys/accelerator-release.pub",
        root / "keys/accelerator-release.pub",
    )
    for name in (
        "bin/accelerator",
        "scripts/vcs-common.sh",
        "hooks/hooks.json",
    ):
        (root / name).write_text("stub\n")
    return root


class TestMeasurementSession:
    def test_it_captures_and_then_verifies_a_clean_exit(
        self, plugin_root, tmp_path
    ):
        with fake_session(plugin_root, tmp_path) as session:
            assert session.baseline is not None
            assert session.manifest_path.exists()
        assert session.failures == []
        assert not session.manifest_path.exists()

    def test_it_refuses_to_start_while_a_stale_manifest_exists(
        self, plugin_root, tmp_path
    ):
        stale = plugin_root / MANIFEST_DIRNAME / MANIFEST_NAME
        stale.parent.mkdir(parents=True)
        stale.write_text("{}")
        with (
            pytest.raises(StaleManifestError, match="measure:teardown"),
            fake_session(plugin_root, tmp_path),
        ):
            pass

    def test_a_substituted_release_key_refuses_the_run(
        self, plugin_root, tmp_path
    ):
        (plugin_root / "keys/accelerator-release.pub").write_text("swapped\n")
        with (
            pytest.raises(PreconditionFailureError, match="published"),
            fake_session(plugin_root, tmp_path),
        ):
            pass

    def test_a_dirty_guarded_path_refuses_the_run(self, plugin_root, tmp_path):
        with (
            pytest.raises(PreconditionFailureError, match="sample one"),
            fake_session(
                plugin_root,
                tmp_path,
                diagnostics=lambda argv: "M bin/accelerator\n",
            ),
        ):
            pass

    def test_every_registered_artefact_is_removed_on_exit(
        self, plugin_root, tmp_path
    ):
        created = []
        with fake_session(plugin_root, tmp_path) as session:
            for kind in ArtefactKind:
                path = session.register_artefact(
                    kind, tmp_path / f"artefact-{kind.name}"
                )
                path.mkdir()
                created.append(path)
        assert session.failures == []
        assert all(not path.exists() for path in created)

    def test_an_artefact_outside_every_admitted_root_is_refused(
        self, plugin_root, tmp_path, monkeypatch
    ):
        outside = plugin_root / "keys"
        with fake_session(plugin_root, tmp_path) as session:
            session.manifest.artefacts["scratch-tree"] = str(outside)
        assert any("outside every admitted root" in f for f in session.failures)
        assert outside.exists()

    def test_the_build_harness_run_directories_are_never_admitted(
        self, plugin_root, tmp_path
    ):
        run_directories = plugin_root / RUN_DIRECTORY_ROOT
        run_directories.mkdir(parents=True)
        with fake_session(plugin_root, tmp_path) as session:
            session.manifest.artefacts["scratch-tree"] = str(run_directories)
        assert any("outside every admitted root" in f for f in session.failures)
        assert run_directories.exists()

    def test_a_surviving_artefact_is_reported_rather_than_ignored(
        self, plugin_root, tmp_path
    ):
        class RefusingWitness(FakeWitness):
            def remove(self, path):
                self.removed.append(path)

        with fake_session(
            plugin_root, tmp_path, witness=RefusingWitness()
        ) as session:
            path = session.register_artefact(
                ArtefactKind.FIXTURE_ROOT, tmp_path / "fixture"
            )
            path.mkdir()
        assert any("still present" in f for f in session.failures)

    def test_a_leaked_cache_temp_entry_is_reported_with_its_remedy(
        self, plugin_root, tmp_path
    ):
        witness = FakeWitness(entries=[])
        with fake_session(plugin_root, tmp_path, witness=witness) as session:
            witness._entries = [".tmp-accelerator-vcs-123-1"]
        assert any("leaked temp entry" in f for f in session.failures)
        assert any("rm -rf" in f for f in session.failures)

    def test_an_orphaned_lock_directory_is_reported_with_its_remedy(
        self, plugin_root, tmp_path
    ):
        witness = FakeWitness(entries=[])
        with fake_session(plugin_root, tmp_path, witness=witness) as session:
            witness._entries = [".accelerator-lock-darwin-arm64"]
        assert any("orphaned lock" in f for f in session.failures)
        assert any("rmdir" in f for f in session.failures)

    def test_a_grown_unverified_log_invalidates_the_session(
        self, plugin_root, tmp_path
    ):
        witness = FakeWitness(log="2026-08-13 pid=1 first\n")
        with fake_session(plugin_root, tmp_path, witness=witness) as session:
            witness._log = "2026-08-13 pid=1 first\n2026-08-13 pid=2 second\n"
        assert any("the unverified log grew" in f for f in session.failures)

    def test_a_created_unverified_log_invalidates_the_session(
        self, plugin_root, tmp_path
    ):
        witness = FakeWitness(log=None)
        with fake_session(plugin_root, tmp_path, witness=witness) as session:
            witness._log = "2026-08-13 pid=2 integrity failure\n"
        assert any("was created during the run" in f for f in session.failures)

    def test_a_mid_run_edit_to_a_guarded_path_is_reported(
        self, plugin_root, tmp_path
    ):
        with fake_session(plugin_root, tmp_path) as session:
            (plugin_root / "bin/accelerator").write_text("edited\n")
        assert any("bin/accelerator changed" in f for f in session.failures)

    def test_the_manifest_is_removed_even_when_verification_fails(
        self, plugin_root, tmp_path
    ):
        witness = FakeWitness(entries=[])
        with fake_session(plugin_root, tmp_path, witness=witness) as session:
            witness._entries = [".tmp-leaked"]
        assert session.failures
        assert not session.manifest_path.exists(), (
            "an unclearable failure must not wedge the harness shut"
        )

    def test_an_accelerator_override_at_exit_is_reported(
        self, plugin_root, tmp_path
    ):
        session = MeasurementSession(
            plugin_root,
            witness=FakeWitness(),
            diagnostics=lambda argv: "",
            host=FakeHost(tmp_path, env={"ACCELERATOR_VCS_BIN": "/tmp/x"}),
        )
        with session:
            pass
        assert any("overrides present at exit" in f for f in session.failures)


class TestTeardownReplay:
    def test_it_removes_the_artefacts_a_dead_run_left_behind(
        self, plugin_root, tmp_path
    ):
        leftover = tmp_path / "leftover"
        leftover.mkdir()
        manifest = Manifest(
            plugin_root=str(plugin_root),
            cache_root=str(plugin_root / "bin"),
            artefacts={"fixture-root": str(leftover)},
            baseline=None,
        )
        path = plugin_root / MANIFEST_DIRNAME / MANIFEST_NAME
        manifest.write(path)

        session = MeasurementSession(
            plugin_root, witness=FakeWitness(), diagnostics=lambda argv: ""
        )
        session.manifest = Manifest.load(path)
        session.restore()
        assert not leftover.exists()

    def test_a_manifest_round_trips_through_disk(self, plugin_root, tmp_path):
        manifest = Manifest(
            plugin_root=str(plugin_root),
            cache_root=str(plugin_root / "bin"),
            artefacts={"fast-farm": str(tmp_path / "farm")},
            baseline=None,
        )
        path = plugin_root / MANIFEST_DIRNAME / MANIFEST_NAME
        manifest.write(path)
        assert Manifest.load(path) == manifest


class TestFixtureConstruction:
    """Tested against a real `jj git init`, not a double.

    `jj` is pinned in `mise.toml` and the init is offline, so this stays
    hermetic — and it is the only way to test the property that matters. A
    colocated fixture emits **warn** rather than the blocked decision, so it is
    the one fixture defect that would invalidate a whole session without
    crashing anything; stubbing the init would leave it untested by
    construction.
    """

    def runner(self, argv):
        resolved = shutil.which(argv[0])
        if resolved is None:
            pytest.skip(f"{argv[0]} not on PATH")
        subprocess.run([resolved, *argv[1:]], check=True, capture_output=True)
        return ""

    def test_it_leaves_git_absent_and_jj_present(self, tmp_path):
        root = create_fixture(tmp_path / "fixture", runner=self.runner)
        assert (root / ".jj").is_dir()
        assert not (root / ".git").exists()

    def test_a_colocated_fixture_is_refused(self, tmp_path):
        def colocating(argv):
            resolved = shutil.which("jj")
            if resolved is None:
                pytest.skip("jj not on PATH")
            stripped = [a for a in argv[1:] if a != "git.colocate=false"]
            stripped = [a for a in stripped if a != "--config"]
            subprocess.run(
                [resolved, *stripped], check=True, capture_output=True
            )
            return ""

        with pytest.raises(PreconditionFailureError, match="colocated"):
            create_fixture(tmp_path / "colocated", runner=colocating)


class TestFarmConstruction:
    def test_the_fast_farm_carries_the_backend_and_the_fallback_does_not(
        self, tmp_path
    ):
        tools = ("bash", "true", FAST_BACKEND)
        if shutil.which(FAST_BACKEND) is None:
            pytest.skip(f"{FAST_BACKEND} not on PATH")
        fast = build_farm(tmp_path / "fast", tools, include_fast_backend=True)
        fallback = build_farm(
            tmp_path / "fallback", tools, include_fast_backend=False
        )
        assert (fast / FAST_BACKEND).exists()
        assert not (fallback / FAST_BACKEND).exists()

    def test_every_link_resolves_to_a_concrete_binary(self, tmp_path):
        farm = build_farm(
            tmp_path / "farm", ("bash",), include_fast_backend=False
        )
        target = (farm / "bash").readlink()
        assert target.is_absolute()
        assert target == target.resolve()

    def test_an_absent_tool_refuses_rather_than_degrading_silently(
        self, tmp_path
    ):
        with pytest.raises(PreconditionFailureError, match="absent from PATH"):
            build_farm(
                tmp_path / "farm",
                ("definitely-not-a-real-binary",),
                include_fast_backend=False,
            )

    def test_the_environment_pins_the_locale_and_the_git_ceiling(
        self, tmp_path
    ):
        env = farm_environment(tmp_path / "farm", temp_root=tmp_path)
        assert env["LC_ALL"] == "C"
        assert env["PATH"] == str(tmp_path / "farm")
        assert env["GIT_CEILING_DIRECTORIES"] == str(tmp_path.resolve())
        assert not accelerator_override_keys(env)


class TestFallbackBackendAvailability:
    def test_it_reports_true_when_the_backend_resolves(self, monkeypatch):
        monkeypatch.setattr(shutil, "which", lambda tool: f"/usr/bin/{tool}")
        assert fallback_backend_available()

    def test_it_reports_false_when_the_backend_is_absent(self, monkeypatch):
        monkeypatch.setattr(
            shutil,
            "which",
            lambda tool: None if tool == FALLBACK_BACKEND else f"/bin/{tool}",
        )
        assert not fallback_backend_available()


class TestBackendAssertions:
    def farms(
        self,
        tmp_path,
        *,
        fast_has_backend,
        fallback_has_backend,
        fallback_has_shasum=True,
    ):
        fast = tmp_path / "fast"
        fallback = tmp_path / "fallback"
        fast.mkdir()
        fallback.mkdir()
        if fast_has_backend:
            (fast / FAST_BACKEND).write_text("")
        if fallback_has_backend:
            (fallback / FAST_BACKEND).write_text("")
        if fallback_has_shasum:
            (fallback / FALLBACK_BACKEND).write_text("")
        return fast, fallback

    def test_both_farms_correctly_configured_pass(self, tmp_path):
        fast, fallback = self.farms(
            tmp_path, fast_has_backend=True, fallback_has_backend=False
        )
        assert_backends(fast, fallback)

    def test_a_fast_farm_missing_its_backend_is_refused(self, tmp_path):
        fast, fallback = self.farms(
            tmp_path, fast_has_backend=False, fallback_has_backend=False
        )
        with pytest.raises(
            PreconditionFailureError, match="fast farm resolves no"
        ):
            assert_backends(fast, fallback)

    def test_a_fallback_farm_resolving_the_backend_is_refused(self, tmp_path):
        fast, fallback = self.farms(
            tmp_path, fast_has_backend=True, fallback_has_backend=True
        )
        with pytest.raises(PreconditionFailureError, match="not the"):
            assert_backends(fast, fallback)

    def test_a_missing_shasum_is_refused_when_the_fallback_is_expected(
        self, tmp_path
    ):
        fast, fallback = self.farms(
            tmp_path,
            fast_has_backend=True,
            fallback_has_backend=False,
            fallback_has_shasum=False,
        )
        with pytest.raises(PreconditionFailureError, match="branch 7"):
            assert_backends(fast, fallback)

    def test_an_absent_fallback_backend_is_tolerated_not_refused(
        self, tmp_path
    ):
        fast, fallback = self.farms(
            tmp_path,
            fast_has_backend=True,
            fallback_has_backend=False,
            fallback_has_shasum=False,
        )
        assert_backends(fast, fallback, fallback_available=False)

    def test_the_fast_backend_is_still_asserted_when_the_fallback_is_absent(
        self, tmp_path
    ):
        fast, fallback = self.farms(
            tmp_path,
            fast_has_backend=False,
            fallback_has_backend=False,
            fallback_has_shasum=False,
        )
        with pytest.raises(
            PreconditionFailureError, match="fast farm resolves no"
        ):
            assert_backends(fast, fallback, fallback_available=False)


class TestAnalyseFallbackDegradation:
    """C3/C4/C6 are accepted, not merely absent, on a fallback-absent host.

    The acceptance reason is bound to a cell with no interval on a host with no
    fallback backend and a populated fast arm, so it reaches exactly the three
    fallback cells and never relabels an unexpectedly empty fast arm.
    """

    def entry(self):
        return PLATFORM_TABLE[("Darwin", "arm64")]

    def floors(self):
        return {"attempts": [{"bash_ms": 4.0, "true_ms": 1.3}]}

    def samples(self, *, baseline, fast, fallback):
        return {
            Variant.BASELINE: list(baseline),
            Variant.FAST: list(fast),
            Variant.FALLBACK: list(fallback),
        }

    def run(self, *, fallback_available, baseline, fast, fallback):
        return analyse(
            self.entry(),
            self.samples(baseline=baseline, fast=fast, fallback=fallback),
            floors=self.floors(),
            elapsed=1.0,
            fallback_available=fallback_available,
        )

    def test_an_absent_fallback_accepts_c3_c4_c6_and_closes(self):
        outcomes, _ = self.run(
            fallback_available=False,
            baseline=[33.0] * 40,
            fast=[42.0] * 40,
            fallback=[],
        )
        by_cell = {outcome.cell: outcome for outcome in outcomes}
        for name in ("C3", "C4", "C6"):
            assert by_cell[name].branch is Branch.NOT_APPLICABLE
            assert by_cell[name].accepted_by == FALLBACK_ABSENT_REASON
        for name in ("C1", "C2", "C5"):
            assert by_cell[name].accepted_by is None
        assert closure_verdict(outcomes)

    def test_a_present_fallback_attaches_no_reason(self):
        outcomes, _ = self.run(
            fallback_available=True,
            baseline=[33.0] * 40,
            fast=[42.0] * 40,
            fallback=[55.0] * 40,
        )
        assert all(outcome.accepted_by is None for outcome in outcomes)

    def test_an_empty_fast_arm_is_not_relabelled_as_a_degradation(self):
        outcomes, _ = self.run(
            fallback_available=False, baseline=[], fast=[], fallback=[]
        )
        assert all(outcome.accepted_by is None for outcome in outcomes)
        assert not closure_verdict(outcomes)


class TestSampleBlocksFallbackArm:
    """The fallback arm is dropped when the host has no fallback backend.

    Driven through the injected runner and a fake rig, so the schedule filter
    is exercised without a live dispatch.
    """

    def rig(self, *, fallback_available):
        dispatch = ["dispatch"]
        return SimpleNamespace(
            fixture=Path("/dev/null"),
            variants={
                Variant.BASELINE: ["baseline"],
                Variant.FAST: dispatch,
                Variant.FALLBACK: dispatch,
            },
            environments={variant: {} for variant in Variant},
            expected_reason=BLOCK_REASON,
            fallback_available=fallback_available,
        )

    def runner(self, argv, *, cwd, env):
        del cwd, env
        return RunResult(
            stdout=deny_envelope(BLOCK_REASON),
            stderr="",
            exit_code=0,
            elapsed_ms=1.0,
        )

    def observed(self, *, fallback_available):
        return sample_blocks(
            self.rig(fallback_available=fallback_available),
            self.runner,
            block_a_pairs=2,
            block_b_samples=2,
            blocks="AB",
            started=time.perf_counter(),
        )

    def test_an_absent_fallback_backend_empties_the_fallback_arm(self):
        observed = self.observed(fallback_available=False)
        assert observed[Variant.FALLBACK] == []
        assert observed[Variant.FAST]

    def test_a_present_fallback_backend_still_populates_it(self):
        observed = self.observed(fallback_available=True)
        assert observed[Variant.FALLBACK]
        assert observed[Variant.FAST]


class TestCellsAndClassification:
    def entry(self):
        return PLATFORM_TABLE[("Darwin", "arm64")]

    def test_six_cells_are_defined_with_five_gating(self):
        cells = cells_for(self.entry())
        assert [cell.name for cell in cells] == [
            "C1",
            "C2",
            "C3",
            "C4",
            "C5",
            "C6",
        ]
        assert [cell.gates for cell in cells] == [True] * 5 + [False]

    def test_the_absolute_cells_carry_the_platform_ceilings(self):
        cells = {cell.name: cell for cell in cells_for(self.entry())}
        entry = self.entry()
        assert cells["C1"].threshold == entry.median_ceiling_fast_ms
        assert cells["C2"].threshold == entry.p90_ceiling_fast_ms
        assert cells["C3"].threshold == entry.median_ceiling_fallback_ms
        assert cells["C4"].threshold == entry.p90_ceiling_fallback_ms

    def test_the_ratio_cells_carry_the_ratio_threshold_and_target(self):
        cells = {cell.name: cell for cell in cells_for(self.entry())}
        assert cells["C5"].threshold == RATIO_THRESHOLD
        assert cells["C5"].target == RATIO_TARGET
        assert cells["C5"].kind is CellKind.RATIO

    def test_a_cell_with_no_interval_is_not_applicable(self):
        cell = cells_for(self.entry())[2]
        outcome = classify_cell(
            cell,
            None,
            robustness_ok=None,
            escalations_used=0,
            validity=Validity.VALID,
            sizing_feasible=True,
            applicable=False,
            budget_spent=False,
        )
        assert outcome.branch is Branch.NOT_APPLICABLE
        assert outcome.gates

    def test_an_absolute_cell_under_its_ceiling_passes(self):
        cell = cells_for(self.entry())[0]
        outcome = classify_cell(
            cell,
            Interval(point=42.28, lower=41.8, upper=42.8),
            robustness_ok=None,
            escalations_used=0,
            validity=Validity.VALID,
            sizing_feasible=True,
            applicable=True,
            budget_spent=False,
        )
        assert outcome.branch is Branch.PASS

    def test_a_not_applicable_cell_can_carry_an_acceptance_reason(self):
        cell = cells_for(self.entry())[2]
        outcome = classify_cell(
            cell,
            None,
            robustness_ok=None,
            escalations_used=0,
            validity=Validity.VALID,
            sizing_feasible=True,
            applicable=False,
            budget_spent=False,
            accepted_by=FALLBACK_ABSENT_REASON,
        )
        assert outcome.branch is Branch.NOT_APPLICABLE
        assert outcome.accepted_by == FALLBACK_ABSENT_REASON


class TestPerPlatformRatioBudget:
    """The ratio budget and its precision target resolve per platform.

    The linux entry overrides the global 1.4 / 0.0036, and darwin falls back to
    them, so a VM's higher dispatch-overhead ratio closes against its own budget
    without loosening darwin's guard.
    """

    def floors(self):
        return {"attempts": [{"bash_ms": 0.0, "true_ms": 0.0}]}

    def samples(self, *, baseline, fast, fallback):
        return {
            Variant.BASELINE: list(baseline),
            Variant.FAST: list(fast),
            Variant.FALLBACK: list(fallback),
        }

    def test_the_linux_entry_overrides_the_global_budget(self):
        entry = PLATFORM_TABLE[("Linux", "aarch64")]
        assert ratio_threshold_for(entry) == 3.5
        assert ratio_target_for(entry) == 0.013

    def test_darwin_falls_back_to_the_global_budget(self):
        entry = PLATFORM_TABLE[("Darwin", "arm64")]
        assert ratio_threshold_for(entry) == RATIO_THRESHOLD
        assert ratio_target_for(entry) == RATIO_TARGET

    def test_the_linux_ratio_cells_carry_the_per_platform_budget(self):
        cells = {
            cell.name: cell
            for cell in cells_for(PLATFORM_TABLE[("Linux", "aarch64")])
        }
        for name in ("C5", "C6"):
            assert cells[name].threshold == 3.5
            assert cells[name].target == 0.013

    def test_the_linux_budget_closes_a_mid_range_ratio(self):
        outcomes, _ = analyse(
            PLATFORM_TABLE[("Linux", "aarch64")],
            self.samples(
                baseline=[10.0] * 40, fast=[25.0] * 40, fallback=[30.0] * 40
            ),
            floors=self.floors(),
            elapsed=1.0,
        )
        by_cell = {outcome.cell: outcome for outcome in outcomes}
        assert by_cell["C5"].branch is Branch.PASS
        assert closure_verdict(outcomes)

    def test_the_global_budget_fails_the_same_mid_range_ratio(self):
        entry = replace(
            PLATFORM_TABLE[("Linux", "aarch64")],
            ratio_threshold_override=None,
            ratio_target_override=None,
        )
        outcomes, _ = analyse(
            entry,
            self.samples(
                baseline=[10.0] * 40, fast=[25.0] * 40, fallback=[30.0] * 40
            ),
            floors=self.floors(),
            elapsed=1.0,
        )
        by_cell = {outcome.cell: outcome for outcome in outcomes}
        assert by_cell["C5"].branch is Branch.FAIL
        assert not closure_verdict(outcomes)


class TestRehearsals:
    """The abort paths, driven through the injected ports.

    A gate never shown to fire is not evidence, and on a happy-path session
    none of these ever runs — so their first execution would otherwise be the
    incident they exist to stop.
    """

    def test_the_validity_gate_refuses_every_non_block_shape(self):
        for stdout in (
            "",
            json.dumps({"decision": "allow", "reason": ""}),
            json.dumps({"systemMessage": "colocated"}),
            json.dumps({"hookSpecificOutput": {"hookEventName": "X"}}),
        ):
            verdict = validate_sample(LEGACY_BLOCK, stdout, BLOCK_REASON)
            assert not verdict.valid, stdout
            assert verdict.diagnostic

    def test_an_injected_outlier_trips_the_brake_with_its_diagnostic(self):
        arm = [42.0] * 30
        assert outlier_trip(420.0, arm_median=median(arm), arm_count=len(arm))

    def test_an_exhausted_budget_selects_branch_six_b(self):
        assert budget_exhausted(WALL_CLOCK_BUDGET_S, WALL_CLOCK_BUDGET_S, 1, 2)

    @pytest.mark.parametrize(
        "number",
        [signal.SIGINT, signal.SIGTERM, signal.SIGHUP],
        ids=["sigint", "sigterm", "sighup"],
    )
    def test_each_unwinding_signal_runs_restore_and_verify(
        self, plugin_root, tmp_path, number
    ):
        session = fake_session(plugin_root, tmp_path)
        with pytest.raises(KeyboardInterrupt), session as entered:
            artefacts = [
                entered.register_artefact(kind, tmp_path / kind.name)
                for kind in ArtefactKind
            ]
            for path in artefacts:
                path.mkdir()
            os.kill(os.getpid(), number)
        assert all(not path.exists() for path in artefacts), (
            "every artefact in the manifest table must be positively absent"
        )
        assert session.failures == []
        assert not session.manifest_path.exists()


class TestRecoveryContract:
    """The most fragile of the volatile contracts the self-test protects."""

    def recovered(self, name: str) -> str:
        source, _ = RECOVERED_FILES[name]
        return source

    def test_both_files_are_recovered_at_one_revision(self):
        assert set(RECOVERED_FILES) == {
            "bin/vcs-guard",
            "scripts/vcs-common.sh",
        }

    def test_the_layout_resolves_the_guards_own_relative_dependency(self):
        # The recovered layout must satisfy the baseline's own relative
        # lookup of its dependency.
        assert self.recovered("bin/vcs-guard") == "hooks/vcs-guard.sh"
        assert (
            self.recovered("scripts/vcs-common.sh") == "scripts/vcs-common.sh"
        )

    def test_the_jj_form_uses_the_revset(self):
        argv = recovery_argv("hooks/vcs-guard.sh", engine="jj")
        assert argv[:2] == ["jj", "file"]
        assert "cf42441e2aad-" in argv

    def test_the_git_form_uses_the_resolved_commit_id(self):
        argv = recovery_argv("hooks/vcs-guard.sh", engine="git")
        assert argv[0] == "git"
        assert argv[-1] == f"{BASELINE_COMMIT}:hooks/vcs-guard.sh"
        assert len(BASELINE_COMMIT) == 40, (
            "a short prefix can be a jj change id, so the full commit id is "
            "what a git clone resolves"
        )

    def test_a_rotted_recovery_is_refused_rather_than_measured(self, tmp_path):
        with pytest.raises(PreconditionFailureError, match="rotted"):
            recover_baseline(
                tmp_path / "scratch", runner=lambda argv: "not the guard\n"
            )

    def test_the_recovered_files_match_their_recorded_digests(self, tmp_path):
        def runner(argv):
            resolved = shutil.which("jj")
            if resolved is None:
                pytest.skip("jj not on PATH")
            completed = subprocess.run(
                [resolved, *argv[1:]],
                check=False,
                capture_output=True,
                text=True,
                cwd=REPO,
            )
            if completed.returncode != 0:
                pytest.skip(f"revision unresolvable here: {completed.stderr}")
            return completed.stdout

        guard = recover_baseline(tmp_path / "scratch", runner=runner)
        assert guard.exists()
        assert os.access(guard, os.X_OK)
        assert (guard.parent.parent / "scripts/vcs-common.sh").exists()


class TestDigestBackendPopulation:
    def test_both_backends_are_reported_by_name(self):
        population = digest_backend_population()
        assert set(population) == {FAST_BACKEND, FALLBACK_BACKEND}

    def test_an_absent_backend_reports_none_rather_than_raising(self):
        for resolved in digest_backend_population().values():
            assert resolved is None or Path(resolved).exists()


class TestFloorTreatment:
    def test_subtracting_a_floor_shifts_every_sample_down(self):
        assert subtract_floor([10.0, 12.0], 2.0) == [8.0, 10.0]

    def test_a_floor_never_drives_a_sample_negative(self):
        assert subtract_floor([1.0], 2.0) == [0.0]

    def test_raw_medians_are_the_lenient_statistic_for_a_ratio_gate(self):
        # (G - c) / (B - c) > G / B, so subtracting a shared floor makes the
        # ratio larger — raw medians gate, the subtracted one is the check.
        baseline, variant = [33.0] * 20, [42.28] * 20
        raw = ratio_of_medians(baseline, variant)
        subtracted = ratio_of_medians(
            subtract_floor(baseline, 1.75), subtract_floor(variant, 1.75)
        )
        assert subtracted > raw

    def test_the_ratio_of_medians_is_not_the_median_of_ratios(self):
        baseline = [30.0, 40.0, 50.0]
        variant = [45.0, 44.0, 55.0]
        assert ratio_of_medians(baseline, variant) != pytest.approx(
            median_of_ratios(baseline, variant)
        )

    def test_the_median_of_ratios_pairs_element_wise(self):
        assert median_of_ratios([10.0, 20.0], [20.0, 60.0]) == pytest.approx(
            2.5
        )

    def test_unequal_vectors_raise_in_the_paired_statistic(self):
        with pytest.raises(ValueError, match="length"):
            median_of_ratios([1.0], [1.0, 2.0])


class TestThirds:
    def test_it_splits_a_paired_sequence_into_first_and_last_thirds(self):
        first, last = thirds(list(range(9)))
        assert first == [0, 1, 2]
        assert last == [6, 7, 8]

    def test_a_remainder_never_leaks_into_either_third(self):
        first, last = thirds(list(range(11)))
        assert len(first) == len(last) == 3
        assert first == [0, 1, 2]
        assert last == [8, 9, 10]

    def test_too_short_a_sequence_yields_empty_thirds(self):
        assert thirds([1, 2]) == ([], [])


class TestDirnameSpawnCount:
    def test_it_counts_dirname_invocations_in_a_trace(self):
        trace = "+ dir=/tmp/x\n+ dirname /tmp/x\n+ dirname /tmp\n+ echo done\n"
        assert dirname_spawn_count(trace) == 2

    def test_a_trace_with_no_spawns_counts_zero(self):
        # find_repo_root tests -e "$dir/.jj" on $PWD before its first dirname
        # call, and the sampling cwd is the fixture root — so the expected
        # count is zero at any depth, which makes B depth-insensitive.
        trace = "+ dir=/tmp/fixture\n+ [ -e /tmp/fixture/.jj ]\n"
        assert dirname_spawn_count(trace) == 0

    def test_a_dirname_inside_a_path_is_not_counted(self):
        assert dirname_spawn_count("+ cat /usr/bin/dirname-ish\n") == 0


class TestTermReportParsing:
    REPORT = (
        "running 1 test\n"
        '{"term":"cache::find","n":200,"median_ms":0.0232,'
        '"p2_5_ms":0.0171,"p97_5_ms":0.0677}\n'
        '{"term":"reverify","n":200,"median_ms":6.3964,'
        '"p2_5_ms":6.1949,"p97_5_ms":6.6337}\n'
        '{"asset_bytes":2493376}\n'
        "test result: ok.\n"
    )

    def test_it_reads_every_term_as_an_interval(self):
        terms = parse_term_report(self.REPORT)
        assert set(terms) == {"cache::find", "reverify"}
        assert terms["reverify"].point == pytest.approx(6.3964)
        assert terms["reverify"].upper == pytest.approx(6.6337)

    def test_non_term_lines_are_ignored_rather_than_parsed(self):
        assert "asset_bytes" not in parse_term_report(self.REPORT)

    def test_an_empty_report_yields_no_terms(self):
        assert parse_term_report("running 1 test\n") == {}

    def test_the_upper_distance_feeds_the_residual_band(self):
        terms = parse_term_report(self.REPORT)
        verdict = residual_verdict(list(terms.values()), 6.0, attempts_used=0)
        assert verdict.band == pytest.approx(1.5)
        assert verdict.total == pytest.approx(6.4196)


class TestAssetBytesParsing:
    def test_asset_bytes_reads_the_trailing_line(self):
        assert parse_asset_bytes(TestTermReportParsing.REPORT) == 2493376

    def test_asset_bytes_is_none_when_the_line_is_absent(self):
        assert parse_asset_bytes("running 1 test\ntest result: ok.\n") is None

    def test_asset_bytes_raises_on_a_non_json_line(self):
        with pytest.raises(json.JSONDecodeError):
            parse_asset_bytes('{"asset_bytes": not valid}\n')

    def test_asset_bytes_raises_on_a_non_numeric_value(self):
        with pytest.raises(ValueError):
            parse_asset_bytes('{"asset_bytes":"two"}\n')

    def test_asset_bytes_takes_the_first_of_several_lines(self):
        stdout = '{"asset_bytes":11}\n{"asset_bytes":22}\n'
        assert parse_asset_bytes(stdout) == 11

    def test_asset_bytes_parses_a_real_captured_harness_golden(self):
        golden = (
            Path(__file__).resolve().parent
            / "fixtures/warm-terms-stdout.golden"
        ).read_text()
        assert parse_asset_bytes(golden) == GOLDEN_ASSET_BYTES


class TestTermsReport:
    def interval(self, point):
        return Interval(point=point, lower=point, upper=point)

    def launcher_terms(self, asset_bytes):
        return LauncherTerms(
            terms={"cache::find": self.interval(0.02)},
            asset_bytes=asset_bytes,
        )

    def test_the_asset_size_rides_alongside_the_cache_root_size(self):
        report = assemble_terms_report(
            self.launcher_terms(2493376),
            {"bash startup": self.interval(1.1)},
            cache_root_entries=7,
            cache_root_bytes=999,
        )
        assert report["asset_bytes"] == 2493376
        assert report["cache_root_bytes"] == 999

    def test_an_absent_asset_size_is_persisted_as_none(self):
        report = assemble_terms_report(
            self.launcher_terms(None),
            {},
            cache_root_entries=0,
            cache_root_bytes=0,
        )
        assert report["asset_bytes"] is None

    def test_it_carries_both_launcher_and_shell_terms(self):
        report = assemble_terms_report(
            self.launcher_terms(1),
            {"bash startup": self.interval(1.1)},
            cache_root_entries=1,
            cache_root_bytes=1,
        )
        assert set(report["terms"]) == {"cache::find", "bash startup"}


class TestBuildProvenance:
    """The build toolchain the musl throughput figure depends on, recorded.

    Probed through the diagnostic runner and the ambient environment, so the
    committed record can reconstruct how the cross-target artefact was built.
    """

    def diagnostics(self, table):
        def runner(argv):
            key = tuple(argv)
            if key in table:
                return table[key]
            raise FileNotFoundError(argv[0])

        return runner

    def test_it_records_the_probed_build_toolchain(self):
        table = {
            ("rustc", "-vV"): "rustc 1.90.0\nhost: aarch64-apple-darwin\n",
            ("cargo", "--version"): "cargo 1.90.0 (abcdef)\n",
            ("rustc", "--version"): "rustc 1.90.0 (abcdef)\n",
            ("musl-gcc", "--version"): "musl-gcc (GCC) 12.2.0\n",
        }
        provenance = build_provenance(self.diagnostics(table), env={})
        assert provenance["target_triple"] == "aarch64-apple-darwin"
        assert provenance["cargo"] == "cargo 1.90.0 (abcdef)"
        assert provenance["rustc"] == "rustc 1.90.0 (abcdef)"
        assert provenance["musl_linker"] == "musl-gcc (GCC) 12.2.0"

    def test_cargo_build_target_overrides_the_host_triple(self):
        table = {
            ("cargo", "--version"): "cargo 1.90.0\n",
            ("rustc", "--version"): "rustc 1.90.0\n",
        }
        triple = build_target_triple(
            self.diagnostics(table),
            env={"CARGO_BUILD_TARGET": "aarch64-unknown-linux-musl"},
        )
        assert triple == "aarch64-unknown-linux-musl"

    def test_an_absent_tool_records_unknown_rather_than_aborting(self):
        provenance = build_provenance(self.diagnostics({}), env={})
        assert provenance["cargo"] == "unknown"
        assert provenance["target_triple"] == "unknown"


class TestThroughputGuard:
    """The musl throughput figure fails loudly rather than dropping silently.

    A cross-target build that compiles but runs no test persists a valid-
    looking record with neither figure, and a forgotten `CARGO_BUILD_TARGET`
    persists a glibc figure the entry labels `musl`.
    """

    def term(self):
        return {"verifier::sha256_hex": Interval(1.0, 1.0, 1.0)}

    def test_a_missing_asset_size_is_refused(self):
        with pytest.raises(PreconditionFailureError, match="asset_bytes"):
            assert_throughput_recorded(
                None,
                self.term(),
                "aarch64-unknown-linux-musl",
                expected_libc="musl",
            )

    def test_a_missing_throughput_term_is_refused(self):
        with pytest.raises(
            PreconditionFailureError, match="verifier::sha256_hex"
        ):
            assert_throughput_recorded(
                100,
                {"cache::find": Interval(1.0, 1.0, 1.0)},
                "aarch64-unknown-linux-musl",
                expected_libc="musl",
            )

    def test_a_non_musl_triple_is_refused_when_musl_is_expected(self):
        with pytest.raises(PreconditionFailureError, match="musl"):
            assert_throughput_recorded(
                100,
                self.term(),
                "aarch64-unknown-linux-gnu",
                expected_libc="musl",
            )

    def test_a_musl_triple_with_both_figures_passes(self):
        assert_throughput_recorded(
            100,
            self.term(),
            "aarch64-unknown-linux-musl",
            expected_libc="musl",
        )

    def test_a_darwin_run_is_not_held_to_the_musl_triple(self):
        assert_throughput_recorded(
            100, self.term(), "aarch64-apple-darwin", expected_libc=None
        )


class TestLastFloors:
    def test_the_final_attempt_is_the_instrument_the_samples_used(self):
        floors = {
            "attempts": [
                {"bash_ms": 9.0, "true_ms": 3.0},
                {"bash_ms": 6.1, "true_ms": 1.4},
            ]
        }
        assert last_floors(floors) == (1.4, 6.1)

    def test_no_attempts_yields_zero_rather_than_raising(self):
        assert last_floors({}) == (0.0, 0.0)
        assert last_floors({"attempts": []}) == (0.0, 0.0)


class TestFloorGate:
    def entry(self):
        return PLATFORM_TABLE[("Darwin", "arm64")]

    def rig(self, tmp_path):
        farm = tmp_path / "farm"
        farm.mkdir()
        (farm / "bash").write_text("")
        (farm / "true").write_text("")
        script = tmp_path / "floor.sh"
        script.write_text("exit 0\n")
        return SimpleNamespace(
            fast_farm=farm,
            fixture=tmp_path,
            temp_parent=tmp_path,
            floor_script=script,
        )

    def runner_at(self, elapsed):
        def runner(argv, *, cwd, env):
            del cwd, env
            quiet = elapsed if "true" in argv[0] else elapsed * 4
            return RunResult(
                stdout="", stderr="", exit_code=0, elapsed_ms=quiet
            )

        return runner

    def test_a_quiet_host_clears_the_gate_on_the_first_attempt(self, tmp_path):
        report = gate_floors(
            self.entry(),
            self.rig(tmp_path),
            self.runner_at(1.4),
            when="pre",
        )
        assert report["holds"]
        assert len(report["attempts"]) == 1

    def test_a_noisy_host_retries_to_the_cap_and_then_fails(self, tmp_path):
        report = gate_floors(
            self.entry(),
            self.rig(tmp_path),
            self.runner_at(5.0),
            when="pre",
        )
        assert not report["holds"]
        assert len(report["attempts"]) == FLOOR_RETRY_CAP, (
            "every attempt is recorded — an operator retrying informally "
            "until the floors look good is optional stopping"
        )

    def test_a_farm_without_true_refuses_rather_than_reporting_zero(
        self, tmp_path
    ):
        rig = self.rig(tmp_path)
        (rig.fast_farm / "true").unlink()
        with pytest.raises(PreconditionFailureError, match="no `true`"):
            measure_floors(
                self.runner_at(1.0),
                floor_script=rig.floor_script,
                farm=rig.fast_farm,
                cwd=rig.fixture,
                temp_root=rig.temp_parent,
                samples=1,
            )


class TestToolProvenanceMissingFarm:
    """A fallback-absent host never builds the fallback farm.

    Its directory is therefore absent when the provenance is gathered, which is
    an accepted host property rather than a defect, so an empty tool set is
    recorded rather than aborting the run.
    """

    def test_a_missing_farm_records_an_empty_tool_set(self, tmp_path):
        assert tool_provenance(tmp_path / "absent", lambda argv: "") == {}

    def test_a_built_farm_still_records_its_links(self, tmp_path):
        farm = tmp_path / "farm"
        farm.mkdir()
        (farm / "bash").symlink_to(shutil.which("bash") or "/bin/bash")
        record = tool_provenance(farm, lambda argv: "GNU bash 5\n")
        assert set(record) == {"bash"}
        assert record["bash"]["version"] == "GNU bash 5"


class TestMeasureShellTermsFallback:
    """The fallback digest bracket is omitted on a fallback-absent host.

    Its farm is never built, so measuring it would abort; the cross-check it
    produces is dropped rather than the run failing.
    """

    def plugin_root(self, root):
        (root / "bin").mkdir(parents=True)
        (root / "bin/accelerator-verify-darwin-arm64").write_text("")
        return root

    def rig(self, root, *, fallback_available):
        fast = root / "fast"
        fallback = root / "fallback"
        fast.mkdir(parents=True)
        fallback.mkdir(parents=True)
        (fast / "bash").write_text("")
        (fallback / "bash").write_text("")
        return SimpleNamespace(
            fast_farm=fast,
            fallback_farm=fallback,
            fixture=root,
            temp_parent=root,
            fallback_available=fallback_available,
        )

    def runner(self, seen):
        def run(argv, *, cwd, env):
            del cwd
            seen.append(env["PATH"])
            empty = argv[-1] == ":"
            return RunResult(
                stdout="" if empty else f"{'a' * 64}\n{'b' * 64}\n",
                stderr="",
                exit_code=0,
                elapsed_ms=4.0 if empty else 11.0,
            )

        return run

    def measure(self, tmp_path, *, fallback_available):
        seen: list[str] = []
        rig = self.rig(tmp_path / "rig", fallback_available=fallback_available)
        terms, backend_check = measure_shell_terms(
            self.plugin_root(tmp_path / "plugin"),
            rig,
            self.runner(seen),
            version="testver",
            bash_floor=1.0,
            true_floor=0.5,
        )
        return rig, terms, backend_check, seen

    def test_an_absent_fallback_omits_the_bracket_and_cross_check(
        self, tmp_path
    ):
        rig, _, backend_check, seen = self.measure(
            tmp_path, fallback_available=False
        )
        assert backend_check is None
        assert str(rig.fallback_farm) not in seen

    def test_a_present_fallback_measures_the_bracket(self, tmp_path):
        rig, _, backend_check, seen = self.measure(
            tmp_path, fallback_available=True
        )
        assert backend_check is not None
        assert str(rig.fallback_farm) in seen


class TestStagedShimTargets:
    def test_it_names_the_source_shim_and_its_staged_copy(self, tmp_path):
        cache = tmp_path / "bin"
        cache.mkdir()
        source = cache / "accelerator-verify-darwin-arm64"
        staged = cache / f"accelerator-verify-darwin-arm64-{'a' * 64}"
        source.write_text("")
        staged.write_text("")
        targets = staged_shim_targets(tmp_path)
        assert targets == [source, staged]

    def test_two_targets_are_always_returned(self, tmp_path):
        cache = tmp_path / "bin"
        cache.mkdir()
        (cache / "accelerator-verify-darwin-arm64").write_text("")
        assert len(staged_shim_targets(tmp_path)) == 2


class TestPluginProvenance:
    def test_the_plugin_version_is_read_from_the_manifest(self):
        assert plugin_version(REPO).count(".") >= 2

    def test_the_jj_pin_is_read_from_mise_toml(self):
        assert jj_pin(REPO)[0].isdigit()


class TestSpawnedExecutables:
    """The farm's tool set is derived from the scripts, not from memory.

    A hand-written list is how the farm came to be missing `chmod`: the
    bootstrap's exec probe could not make its probe file executable, so it
    reported the cache root unwritable, and `--fail-safe` turned that into an
    exit 0 with empty stdout — the degraded shape that records a spuriously low
    latency. Enumerating mechanically removes the class of error rather than
    that instance of it.
    """

    def test_it_finds_a_command_at_the_start_of_a_pipeline(self):
        assert "chmod" in spawned_executables("chmod +x /tmp/x\n")

    def test_it_finds_a_command_inside_a_substitution(self):
        assert "uname" in spawned_executables("arch=$(uname -m)\n")

    def test_it_ignores_a_locally_defined_function(self):
        text = "sha256_file() {\n  true\n}\nsha256_file /tmp/x\n"
        assert "sha256_file" not in spawned_executables(text)

    def test_it_ignores_shell_builtins(self):
        assert spawned_executables("printf '%s' x\nexport A=b\n") == set()

    def test_it_ignores_a_bare_word_in_prose(self):
        assert spawned_executables("# we give the cache a chance\n") == set()

    def test_the_bootstrap_spawns_nothing_the_farm_lacks(self):
        text = (REPO / "bin/accelerator").read_text()
        missing = spawned_executables(text) - set(
            PLATFORM_TABLE[("Darwin", "arm64")].path_tools
        )
        assert not missing, (
            f"bin/accelerator spawns {sorted(missing)}, absent from the farm — "
            f"under --fail-safe each absence exits 0 with empty stdout, the "
            f"degraded shape that records a spuriously low latency"
        )

    def test_the_recovered_baseline_spawns_nothing_the_farm_lacks(self):
        tools = set(PLATFORM_TABLE[("Darwin", "arm64")].path_tools)
        for source, _ in RECOVERED_FILES.values():
            text = _recovered_text(source)
            assert not spawned_executables(text) - tools, source

    def test_the_bootstrap_needs_chmod_and_the_farm_has_it(self):
        # The specific spawn whose absence produced a degraded sample.
        text = (REPO / "bin/accelerator").read_text()
        assert "chmod" in spawned_executables(text)
        assert "chmod" in PLATFORM_TABLE[("Darwin", "arm64")].path_tools

    def test_the_bootstrap_spawns_nothing_the_linux_farm_lacks(self):
        text = (REPO / "bin/accelerator").read_text()
        missing = spawned_executables(text) - set(
            PLATFORM_TABLE[("Linux", "aarch64")].path_tools
        )
        assert not missing

    def test_the_recovered_baseline_spawns_nothing_the_linux_farm_lacks(self):
        tools = set(PLATFORM_TABLE[("Linux", "aarch64")].path_tools)
        for source, _ in RECOVERED_FILES.values():
            text = _recovered_text(source)
            assert not spawned_executables(text) - tools, source

    def test_the_linux_farm_carries_the_floor_binaries(self):
        tools = set(PLATFORM_TABLE[("Linux", "aarch64")].path_tools)
        assert {"bash", "true"} <= tools

    def test_the_linux_power_probes_have_distinct_leaders(self):
        probes = PLATFORM_TABLE[("Linux", "aarch64")].power_probes
        assert len({probe[0] for probe in probes}) == len(probes)


def _recovered_text(source: str) -> str:
    resolved = shutil.which("jj")
    if resolved is None:
        pytest.skip("jj not on PATH")
    completed = subprocess.run(
        [resolved, "file", "show", "-r", "cf42441e2aad-", source],
        check=False,
        capture_output=True,
        text=True,
        cwd=REPO,
    )
    if completed.returncode != 0:
        pytest.skip("the baseline revision is unresolvable here")
    return completed.stdout


class TestDegradedSampleDiagnostic:
    def test_the_diagnostic_carries_the_dispatch_stderr(self):
        stderr = (
            "accelerator: no writable, exec-capable cache directory: "
            "/repo/bin is not writable"
        )
        verdict = validate_sample(
            LEGACY_BLOCK, "", BLOCK_REASON, variant_stderr=stderr
        )
        assert not verdict.valid
        assert "not writable" in verdict.diagnostic, (
            "a degraded sample's stderr is its only clue; discarding it turns "
            "a clear bootstrap message into an unexplained empty envelope"
        )

    def test_a_valid_sample_needs_no_stderr(self):
        verdict = validate_sample(
            LEGACY_BLOCK, deny_envelope(BLOCK_REASON), BLOCK_REASON
        )
        assert verdict.valid

    def test_the_baseline_stderr_is_carried_too(self):
        verdict = validate_sample(
            "",
            deny_envelope(BLOCK_REASON),
            BLOCK_REASON,
            baseline_stderr="vcs-guard: jq not found",
        )
        assert not verdict.valid
        assert "jq not found" in verdict.diagnostic

    def test_an_empty_stderr_leaves_the_diagnostic_unchanged(self):
        verdict = validate_sample(LEGACY_BLOCK, "", BLOCK_REASON)
        assert not verdict.valid
        assert verdict.diagnostic.endswith("'')")


class TestWarmCachePrecondition:
    def state(self, **overrides):
        base = {
            "version": "1.24.0-pre.41",
            "cache_root_entries": [
                "accelerator-launcher-1.24.0-pre.41-darwin-arm64",
                "accelerator-launcher-1.24.0-pre.41-darwin-arm64.minisig",
                "vcs-1.24.0-pre.41-" + "a" * 64,
                "vcs-1.24.0-pre.41-" + "a" * 64 + ".minisig",
            ],
            "platform": "darwin-arm64",
        }
        return {**base, **overrides}

    def test_a_warm_cache_for_this_version_satisfies_it(self):
        assert warm_cache_gaps(**self.state()) == []

    def test_a_cache_holding_only_an_older_version_is_named_as_the_gap(self):
        gaps = warm_cache_gaps(
            **self.state(
                cache_root_entries=[
                    "accelerator-launcher-1.24.0-pre.38-darwin-arm64",
                    "vcs-1.24.0-pre.38-" + "a" * 64,
                ]
            )
        )
        assert gaps
        assert any("1.24.0-pre.41" in gap for gap in gaps)

    def test_a_missing_signature_sidecar_is_a_gap(self):
        gaps = warm_cache_gaps(
            **self.state(
                cache_root_entries=[
                    "accelerator-launcher-1.24.0-pre.41-darwin-arm64",
                    "vcs-1.24.0-pre.41-" + "a" * 64,
                ]
            )
        )
        assert gaps

    def test_a_missing_sub_binary_is_a_gap(self):
        gaps = warm_cache_gaps(
            **self.state(
                cache_root_entries=[
                    "accelerator-launcher-1.24.0-pre.41-darwin-arm64",
                    "accelerator-launcher-1.24.0-pre.41-darwin-arm64.minisig",
                ]
            )
        )
        assert gaps
        assert any("vcs" in gap for gap in gaps)


class TestUnpairedRatioInterval:
    """C6's estimator: the two arms are independent, not paired.

    Block B is single-arm by design — it takes no `B` samples, because the
    fallback cells are absolute and C6 is not gated. Pairing its samples with
    Block A's baseline is therefore impossible, and the paired estimator
    silently produced no figure at all when the arms differed in length.
    """

    def test_the_point_estimate_is_the_ratio_of_the_two_medians(self):
        baseline = [31.0] * 400
        variant = [55.0] * 900
        interval = unpaired_ratio_interval(
            baseline, variant, resamples=100, confidence=0.95, rng=rng()
        )
        assert interval.point == pytest.approx(55.0 / 31.0)

    def test_arms_of_different_length_are_accepted(self):
        interval = unpaired_ratio_interval(
            [31 + (i % 5) for i in range(600)],
            [55 + (i % 7) for i in range(900)],
            resamples=200,
            confidence=0.95,
            rng=rng(),
        )
        assert interval.lower <= interval.point <= interval.upper

    def test_the_same_seed_reproduces_the_bounds(self):
        args = ([31.0, 32.0, 33.0] * 40, [55.0, 56.0] * 60)
        first = unpaired_ratio_interval(
            *args, resamples=150, confidence=0.95, rng=rng()
        )
        second = unpaired_ratio_interval(
            *args, resamples=150, confidence=0.95, rng=rng()
        )
        assert first == second

    def test_zero_variance_arms_collapse_to_zero_width(self):
        interval = unpaired_ratio_interval(
            [31.0] * 50, [55.0] * 90, resamples=80, confidence=0.95, rng=rng()
        )
        assert interval.lower == interval.upper

    def test_an_empty_arm_raises(self):
        with pytest.raises(ValueError, match="empty"):
            unpaired_ratio_interval(
                [], [55.0], resamples=10, confidence=0.95, rng=rng()
            )

    def test_it_reproduces_the_recorded_session_c6(self):
        # The invalidated session recorded median(B) = 31.085 and
        # median(G-fallback) = 55.474, which the paired estimator dropped.
        interval = unpaired_ratio_interval(
            [31.085] * 100,
            [55.474] * 100,
            resamples=50,
            confidence=0.95,
            rng=rng(),
        )
        assert interval.point == pytest.approx(1.7846, abs=1e-4)


class TestBackendDeltaCrossCheck:
    def test_the_delta_is_the_fallback_cost_less_the_fast_cost(self):
        check = backend_delta_check(fast_ms=5.79, fallback_ms=22.7)
        assert check["delta_ms"] == pytest.approx(16.91)

    def test_it_reports_the_implied_per_call_difference(self):
        # The delta covers two calls, so per call it is half of it.
        check = backend_delta_check(fast_ms=5.79, fallback_ms=22.7)
        assert check["implied_per_call_difference_ms"] == pytest.approx(8.455)

    def test_it_states_that_the_delta_is_not_the_absolute_figure(self):
        check = backend_delta_check(fast_ms=5.79, fallback_ms=22.7)
        assert "cross-check" in check["role"]
        assert check["absolute_under_the_gating_backend_ms"] == pytest.approx(
            5.79
        )

    def test_a_missing_fallback_measurement_yields_no_delta(self):
        check = backend_delta_check(fast_ms=5.79, fallback_ms=None)
        assert check["delta_ms"] is None


class TestRecordPaths:
    def test_the_first_attempt_is_numbered_one(self, tmp_path):
        paths = next_record_paths(tmp_path)
        assert paths.attempt == 1
        assert paths.record.name == "warm-dispatch-1.json"
        assert paths.samples.name == "warm-dispatch-1-samples.json"

    def test_an_existing_attempt_is_never_overwritten(self, tmp_path):
        (tmp_path / "warm-dispatch-1.json").write_text("{}")
        paths = next_record_paths(tmp_path)
        assert paths.attempt == 2
        assert not paths.record.exists(), (
            "an invalidated session's record is evidence of an attempt; a "
            "re-run must not clobber it"
        )

    def test_gaps_in_the_numbering_do_not_reuse_a_number(self, tmp_path):
        (tmp_path / "warm-dispatch-1.json").write_text("{}")
        (tmp_path / "warm-dispatch-3.json").write_text("{}")
        assert next_record_paths(tmp_path).attempt == 4

    def test_a_rehearsal_keeps_its_own_unnumbered_name(self, tmp_path):
        paths = next_record_paths(tmp_path, rehearse=True)
        assert paths.attempt == 0
        assert "rehearsal" in paths.record.name


class TestDigestBracket:
    """The bracket must fail loudly when its backend is absent.

    A backend missing from the farm makes `$(...)` empty rather than making the
    script fail, so the bracket times a failed lookup and returns a plausible
    small number — which is how the fallback-backend figure came back *smaller*
    than the fast one, implying a negative delta.
    """

    def farm(self, tmp_path):
        farm = tmp_path / "farm"
        farm.mkdir()
        (farm / "bash").write_text("")
        return farm

    def runner_returning(self, stdout, stderr=""):
        def runner(argv, *, cwd, env):
            del cwd, env
            empty = argv[-1] == ":"
            return RunResult(
                stdout="" if empty else stdout,
                stderr="" if empty else stderr,
                exit_code=0,
                elapsed_ms=4.0 if empty else 11.0,
            )

        return runner

    def targets(self, tmp_path):
        return [tmp_path / "one", tmp_path / "two"]

    def test_two_digests_give_the_marginal_cost(self, tmp_path):
        stdout = f"{'a' * 64}\n{'b' * 64}\n"
        marginal = measure_digest_bracket(
            self.runner_returning(stdout),
            farm=self.farm(tmp_path),
            cwd=tmp_path,
            temp_root=tmp_path,
            targets=self.targets(tmp_path),
            samples=2,
        )
        assert marginal == pytest.approx(7.0)

    def test_an_absent_backend_is_refused_rather_than_timed(self, tmp_path):
        with pytest.raises(PreconditionFailureError, match="missing from the"):
            measure_digest_bracket(
                self.runner_returning("", "bash: sha256sum: command not found"),
                farm=self.farm(tmp_path),
                cwd=tmp_path,
                temp_root=tmp_path,
                targets=self.targets(tmp_path),
                samples=2,
            )

    def test_the_absence_diagnostic_carries_the_stderr(self, tmp_path):
        with pytest.raises(PreconditionFailureError, match="command not found"):
            measure_digest_bracket(
                self.runner_returning("", "bash: shasum: command not found"),
                farm=self.farm(tmp_path),
                cwd=tmp_path,
                temp_root=tmp_path,
                targets=self.targets(tmp_path),
                samples=2,
                backend=FALLBACK_BACKEND,
            )

    def test_a_short_digest_is_refused(self, tmp_path):
        with pytest.raises(PreconditionFailureError):
            measure_digest_bracket(
                self.runner_returning("deadbeef\ncafebabe\n"),
                farm=self.farm(tmp_path),
                cwd=tmp_path,
                temp_root=tmp_path,
                targets=self.targets(tmp_path),
                samples=2,
            )

    def test_one_digest_for_two_targets_is_refused(self, tmp_path):
        with pytest.raises(PreconditionFailureError):
            measure_digest_bracket(
                self.runner_returning(f"{'a' * 64}\n"),
                farm=self.farm(tmp_path),
                cwd=tmp_path,
                temp_root=tmp_path,
                targets=self.targets(tmp_path),
                samples=2,
            )


class TestUnrecordedCalibration:
    """A provenance field the reference session never recorded cannot match.

    The criterion demotes a verdict to uncalibrated context when the observed
    host disagrees with the entry's provenance. That rule is only sound if the
    provenance is real. The calibrating session recorded its chip and its
    floors but not which `bash` or `shasum` it resolved, so asserting values for
    those two would confirm agreement with a figure nobody measured.
    """

    def entry(self, **overrides):
        base = {
            "session": "calibrating-session",
            "chip": "Apple M4 Max",
            "bash": None,
            "shasum": None,
        }
        return replace(
            PLATFORM_TABLE[("Darwin", "arm64")],
            calibration=Calibration(**{**base, **overrides}),
        )

    def test_an_unrecorded_field_cannot_be_confirmed(self):
        assert not calibration_holds(
            self.entry(),
            observed_chip="Apple M4 Max",
            observed_bash="GNU bash, version 5.3.15(1)-release",
            observed_shasum="6.02",
        )

    def test_a_fully_recorded_matching_provenance_holds(self):
        entry = self.entry(bash="GNU bash, version 5.3.15", shasum="6.02")
        assert calibration_holds(
            entry,
            observed_chip="Apple M4 Max",
            observed_bash="GNU bash, version 5.3.15",
            observed_shasum="6.02",
        )

    def test_the_shipped_darwin_entry_records_no_bash_or_shasum(self):
        # The calibrating session did not record them, so the table must not
        # claim them.
        calibration = PLATFORM_TABLE[("Darwin", "arm64")].calibration
        assert calibration is not None
        assert calibration.bash is None
        assert calibration.shasum is None

    def test_the_shipped_entry_never_reports_itself_calibrated(self):
        entry = PLATFORM_TABLE[("Darwin", "arm64")]
        assert not calibration_holds(
            entry,
            observed_chip="Apple M4 Max",
            observed_bash="anything",
            observed_shasum="anything",
        )

    def test_the_note_names_what_could_not_be_confirmed(self):
        note = calibration_note(
            PLATFORM_TABLE[("Darwin", "arm64")],
            chip="Apple M4 Max",
            bash="GNU bash, version 5.3.15",
            shasum="6.02",
        )
        assert "uncalibrated" in note
        assert "bash" in note or "shasum" in note

    def test_a_recorded_libc_is_pure_provenance_and_never_demotes(self):
        entry = self.entry(
            bash="GNU bash, version 5.3.15", shasum="6.02", libc="musl"
        )
        observed = {
            "observed_chip": "Apple M4 Max",
            "observed_bash": "GNU bash, version 5.3.15",
            "observed_shasum": "6.02",
        }
        assert unconfirmed_calibration_fields(entry, **observed) == []
        assert calibration_holds(entry, **observed)


def stationary_pairs(n: int, seed: int = 11):
    """A stationary paired series: no temporal structure, realistic spread."""
    source = random.Random(seed)
    return (
        [source.gauss(28.0, 1.0) for _ in range(n)],
        [source.gauss(37.5, 1.0) for _ in range(n)],
    )


def drifting_pairs(n: int, shift: float, seed: int = 11):
    """The same series with the variant ramping linearly across the session."""
    baseline, variant = stationary_pairs(n, seed)
    return (
        baseline,
        [value + shift * index / n for index, value in enumerate(variant)],
    )


class TestDriftStatistic:
    def test_it_is_the_signed_last_third_minus_first_third_ratio(self):
        baseline = [10.0] * 30
        variant = [10.0] * 10 + [11.0] * 10 + [12.0] * 10
        assert drift_statistic(baseline, variant) == pytest.approx(0.2)

    def test_a_stationary_series_has_a_small_statistic(self):
        assert abs(drift_statistic(*stationary_pairs(900))) < 0.02

    def test_unequal_arms_raise(self):
        with pytest.raises(ValueError, match="length"):
            drift_statistic([1.0, 2.0], [1.0])


class TestDriftBandFromPermutation:
    """The band is derived from the null, never from the observed drift.

    Permuting the pair *order* destroys temporal structure while preserving the
    pairing and both arms' dispersion, so the resulting spread of the statistic
    is what no-drift looks like at this sample size. A quantile of it is a band
    with a stated false-positive rate — which the superseded constant, taken as
    a fraction of a margin the measurement disproved, did not have.
    """

    def band(self, baseline, variant, **kwargs):
        defaults = {"permutations": 300, "quantile": 0.95, "rng": rng()}
        return drift_band_from_permutation(
            baseline, variant, **{**defaults, **kwargs}
        )

    def test_the_band_is_positive_and_finite(self):
        assert self.band(*stationary_pairs(600)) > 0

    def test_it_is_reproducible_under_a_fixed_seed(self):
        args = stationary_pairs(600)
        assert self.band(*args) == self.band(*args)

    def test_a_stationary_series_falls_inside_its_own_band(self):
        baseline, variant = stationary_pairs(900)
        assert abs(drift_statistic(baseline, variant)) <= self.band(
            baseline, variant
        )

    def test_a_strongly_drifting_series_exceeds_its_band(self):
        baseline, variant = drifting_pairs(900, shift=4.0)
        assert abs(drift_statistic(baseline, variant)) > self.band(
            baseline, variant
        )

    def test_the_band_does_not_depend_on_the_observed_ordering(self):
        # The non-circularity property: the band measures the null, so
        # scrambling the input's order must leave it essentially unchanged even
        # though it changes the observed statistic beyond recognition.
        baseline, variant = drifting_pairs(600, shift=4.0)
        scrambled = list(zip(baseline, variant, strict=True))
        random.Random(3).shuffle(scrambled)
        rescrambled = (
            [b for b, _ in scrambled],
            [g for _, g in scrambled],
        )
        assert self.band(baseline, variant) == pytest.approx(
            self.band(*rescrambled), rel=0.25
        )

    def test_a_higher_quantile_widens_the_band(self):
        args = stationary_pairs(600)
        assert self.band(*args, quantile=0.99) >= self.band(
            *args, quantile=0.90
        )

    def test_more_samples_tighten_the_band(self):
        assert self.band(*stationary_pairs(1500)) < self.band(
            *stationary_pairs(300)
        )


class TestDriftSignificance:
    def test_a_stationary_series_is_not_significant(self):
        baseline, variant = stationary_pairs(900)
        assert (
            drift_significance(baseline, variant, permutations=300, rng=rng())
            > 0.05
        )

    def test_a_strongly_drifting_series_is_significant(self):
        baseline, variant = drifting_pairs(900, shift=4.0)
        assert (
            drift_significance(baseline, variant, permutations=300, rng=rng())
            <= 0.01
        )

    def test_the_p_value_is_bounded(self):
        baseline, variant = stationary_pairs(300)
        p = drift_significance(baseline, variant, permutations=200, rng=rng())
        assert 0.0 <= p <= 1.0


class TestCachePriming:
    """A cold cache is a prerequisite, not a cleanup failure.

    The smoke check's own dispatch populates the cache root on a fresh runner,
    and the integrity witness then reports those entries as appearing during
    the run — which they did.
    """

    def gaps_for(self, version, entries):
        return warm_cache_gaps(
            version=version,
            cache_root_entries=entries,
            platform="darwin-arm64",
        )

    def warm(self, version="1.24.0-pre.41"):
        digest = "a" * 64
        return [
            f"accelerator-launcher-{version}-darwin-arm64",
            f"accelerator-launcher-{version}-darwin-arm64.minisig",
            f"vcs-{version}-{digest}",
            f"vcs-{version}-{digest}.minisig",
        ]

    def test_a_warm_cache_is_left_alone(self, tmp_path):
        dispatches = []

        def runner(argv, *, cwd, env):
            dispatches.append(argv)
            return RunResult("", "", 0, 1.0)

        report = prime_cache(
            tmp_path,
            runner=runner,
            entries=self.warm,
            version="1.24.0-pre.41",
            platform="darwin-arm64",
        )
        assert report["primed"] is False
        assert not dispatches, "a warm cache needs no fetch"

    def test_a_cold_cache_is_primed_by_one_dispatch(self, tmp_path):
        state = {"entries": []}
        dispatches = []

        def runner(argv, *, cwd, env):
            dispatches.append(argv)
            state["entries"] = self.warm()
            return RunResult("", "", 0, 1.0)

        report = prime_cache(
            tmp_path,
            runner=runner,
            entries=lambda: state["entries"],
            version="1.24.0-pre.41",
            platform="darwin-arm64",
        )
        assert report["primed"] is True
        assert len(dispatches) == 1
        assert report["gaps_before"]
        assert report["gaps_after"] == []

    def test_a_fetch_that_does_not_close_the_gaps_is_reported(self, tmp_path):
        def runner(argv, *, cwd, env):
            return RunResult("", "no release published", 0, 1.0)

        report = prime_cache(
            tmp_path,
            runner=runner,
            entries=list,
            version="1.24.0-pre.41",
            platform="darwin-arm64",
        )
        assert report["primed"] is True
        assert report["gaps_after"], (
            "an unclosed gap must be reported, not swallowed — it is the "
            "unmet-prerequisite signal the lane exists to surface"
        )

    def test_priming_uses_the_ambient_environment_not_a_farm(self, tmp_path):
        seen = {}

        def runner(argv, *, cwd, env):
            seen["path"] = env.get("PATH")
            return RunResult("", "", 0, 1.0)

        prime_cache(
            tmp_path,
            runner=runner,
            entries=list,
            version="1.24.0-pre.41",
            platform="darwin-arm64",
        )
        # The farms do not exist yet at priming time, and the fetch needs curl
        # or wget, which a farm built for the two variants need not carry.
        assert seen["path"] == os.environ.get("PATH")

    def test_only_the_smoke_check_primes_the_cache(self):
        """The measurement must refuse a cold cache, never populate it.

        A freshly fetched entry is not the warm path the measurement times, and
        the fetch would mutate the cache root its own integrity witness is
        compared against. Asserted at the source, so the two paths cannot
        converge by accident.
        """
        source = (REPO / "tasks/measure.py").read_text()
        definitions = re.split(r"^def ", source, flags=re.MULTILINE)[1:]
        callers = {
            name
            for name, body in ((d.split("(", 1)[0], d) for d in definitions)
            # The definition of `prime_cache` names itself in its own signature.
            if name != "prime_cache"
            and re.search(r"(?<![\w_])prime_cache\(", body)
        }
        assert callers == {"smoke_report"}, (
            f"prime_cache is called from {sorted(callers)}; only the smoke "
            f"check may prime, because the measurement must refuse a cold "
            f"cache rather than fetch into the root it witnesses"
        )


class TestGuardedFiles:
    def test_the_baseline_is_recovered_not_read_from_the_tree(self):
        """No guarded file may be one the measurement recovers from history.

        The baseline and its dependency are read at a pinned revision, so the
        live copies are not inputs to anything measured. Guarding them would
        couple the harness to files that may be deleted.
        """
        recovered = {source for source, _ in RECOVERED_FILES.values()}
        assert not recovered & set(GUARDED_FILES)

    def test_an_absent_guarded_file_does_not_crash_the_capture(
        self, plugin_root, tmp_path
    ):
        (plugin_root / "hooks/hooks.json").unlink()
        with fake_session(plugin_root, tmp_path) as session:
            assert session.baseline is not None
            digests = session.baseline.guarded_file_digests
            assert digests["hooks/hooks.json"] is None
        assert session.failures == []

    def test_a_guarded_file_appearing_mid_run_is_reported(
        self, plugin_root, tmp_path
    ):
        (plugin_root / "hooks/hooks.json").unlink()
        with fake_session(plugin_root, tmp_path) as session:
            (plugin_root / "hooks/hooks.json").write_text("stub\n")
        assert any("hooks.json changed" in f for f in session.failures)

    def test_a_guarded_file_vanishing_mid_run_is_reported(
        self, plugin_root, tmp_path
    ):
        with fake_session(plugin_root, tmp_path) as session:
            (plugin_root / "hooks/hooks.json").unlink()
        assert any("hooks.json changed" in f for f in session.failures)


HOST = Host(model="Mac15,8", os="macOS-26.3-arm64", load=(1.5, 1.25, 1.0))


class TestLauncherSize:
    def test_the_report_names_the_binary_its_size_and_the_host(self):
        report = launcher_size_report(
            Path("/target/release/accelerator"), 4_194_304, HOST
        )
        assert report == (
            "launcher size: 4194304 bytes (/target/release/accelerator)\n"
            "host: Mac15,8, macOS-26.3-arm64, load 1.50 1.25 1.00"
        )

    def test_the_size_is_measured_for_the_shipped_target(self):
        assert LAUNCHER_TARGET == "aarch64-apple-darwin"


class TestSummaryFixtureCommands:
    def test_git_initialises_a_plain_repository(self, tmp_path):
        assert initialise_commands(RepositoryKind.GIT, tmp_path) == [
            ["git", "init", "--quiet", str(tmp_path)]
        ]

    def test_jj_pins_colocation_off(self, tmp_path):
        assert initialise_commands(RepositoryKind.JJ, tmp_path) == [
            [
                "jj",
                "--config",
                "git.colocate=false",
                "git",
                "init",
                "--quiet",
                str(tmp_path),
            ]
        ]

    def test_colocated_jj_pins_colocation_on(self, tmp_path):
        assert initialise_commands(RepositoryKind.COLOCATED_JJ, tmp_path) == [
            [
                "jj",
                "--config",
                "git.colocate=true",
                "git",
                "init",
                "--quiet",
                str(tmp_path),
            ]
        ]

    def test_git_tracks_the_personal_config_even_when_ignored(self, tmp_path):
        assert track_commands(RepositoryKind.GIT, tmp_path) == [
            [
                "git",
                "-C",
                str(tmp_path),
                "add",
                "--force",
                str(tmp_path / PERSONAL_CONFIG),
            ],
            ["git", "-C", str(tmp_path), "commit", "--quiet", "-m", "track"],
        ]

    @pytest.mark.parametrize(
        "kind", [RepositoryKind.JJ, RepositoryKind.COLOCATED_JJ]
    )
    def test_jj_tracks_the_personal_config_even_when_ignored(
        self, kind, tmp_path
    ):
        assert track_commands(kind, tmp_path) == [
            [
                "jj",
                "-R",
                str(tmp_path),
                "file",
                "track",
                "--include-ignored",
                str(tmp_path / PERSONAL_CONFIG),
            ],
            ["jj", "-R", str(tmp_path), "commit", "--quiet", "-m", "track"],
        ]

    def test_the_personal_config_is_written_owner_only(self, tmp_path):
        write_personal_config(tmp_path)
        written = tmp_path / PERSONAL_CONFIG
        assert written.read_text().startswith("---\n")
        assert written.stat().st_mode & 0o777 == 0o600


class TestLargeRepositorySnapshot:
    def test_a_git_revision_resolves_to_its_commit(self, tmp_path):
        assert commit_argv(RepositoryKind.GIT, tmp_path, "main") == [
            "git",
            "-C",
            str(tmp_path),
            "rev-parse",
            "--verify",
            "main^{commit}",
        ]

    @pytest.mark.parametrize(
        "kind", [RepositoryKind.JJ, RepositoryKind.COLOCATED_JJ]
    )
    def test_a_jj_revision_resolves_without_snapshotting(self, kind, tmp_path):
        assert commit_argv(kind, tmp_path, "main") == [
            "jj",
            "-R",
            str(tmp_path),
            "log",
            "--ignore-working-copy",
            "--no-graph",
            "-r",
            "main",
            "-T",
            "commit_id",
        ]

    def test_a_git_store_is_its_git_directory(self, tmp_path):
        assert store_argv(RepositoryKind.GIT, tmp_path) == [
            "git",
            "-C",
            str(tmp_path),
            "rev-parse",
            "--absolute-git-dir",
        ]

    def test_a_jj_store_is_its_backing_git_directory(self, tmp_path):
        assert store_argv(RepositoryKind.JJ, tmp_path) == [
            "jj",
            "-R",
            str(tmp_path),
            "git",
            "root",
            "--ignore-working-copy",
        ]

    def test_the_commit_is_fetched_into_a_fresh_bare_store(self, tmp_path):
        source = tmp_path / "source.git"
        store = tmp_path / "store.git"
        assert fetch_commands(source, "abc123", store) == [
            ["git", "init", "--quiet", "--bare", str(store)],
            [
                "git",
                "-C",
                str(store),
                "fetch",
                "--quiet",
                str(source),
                "abc123:refs/heads/measured",
            ],
        ]

    def test_git_checks_the_commit_out_by_cloning_the_store(self, tmp_path):
        store = tmp_path / "store.git"
        copy = tmp_path / "copy"
        assert checkout_commands(RepositoryKind.GIT, store, copy) == [
            [
                "git",
                "clone",
                "--quiet",
                "--branch",
                "measured",
                str(store),
                str(copy),
            ]
        ]

    def test_jj_checks_the_commit_out_over_the_store(self, tmp_path):
        store = tmp_path / "store.git"
        copy = tmp_path / "copy"
        assert checkout_commands(RepositoryKind.JJ, store, copy) == [
            [
                "jj",
                "--config",
                "git.colocate=false",
                "git",
                "init",
                "--quiet",
                "--git-repo",
                str(store),
                str(copy),
            ],
            ["jj", "-R", str(copy), "new", "--quiet", "measured"],
        ]

    def test_colocated_jj_colocates_over_a_git_clone(self, tmp_path):
        store = tmp_path / "store.git"
        copy = tmp_path / "copy"
        assert checkout_commands(RepositoryKind.COLOCATED_JJ, store, copy) == [
            [
                "git",
                "clone",
                "--quiet",
                "--branch",
                "measured",
                str(store),
                str(copy),
            ],
            [
                "jj",
                "--config",
                "git.colocate=true",
                "git",
                "init",
                "--quiet",
                str(copy),
            ],
        ]

    def test_the_record_describes_a_jj_snapshot_with_its_operations(self):
        record = LargeRepository(
            path=Path("/src/repo"),
            revision="main",
            commit="abc123",
            kind=RepositoryKind.JJ,
            index_entries=4200,
            operations=17,
        )
        assert record.describe() == (
            "large repository /src/repo at main (abc123): jj, "
            "4200 index entries, 17 operations"
        )

    def test_the_record_of_a_git_snapshot_has_no_operations(self):
        record = LargeRepository(
            path=Path("/src/repo"),
            revision="main",
            commit="abc123",
            kind=RepositoryKind.GIT,
            index_entries=4200,
            operations=None,
        )
        assert record.describe() == (
            "large repository /src/repo at main (abc123): git, "
            "4200 index entries"
        )


class TestSummaryEnvironment:
    def environment(self, tmp_path):
        return summary_environment(
            temp_root=tmp_path,
            cache=tmp_path / "cache",
            vcs_binary=tmp_path / "accelerator-vcs",
        )

    def test_tracking_dispatches_to_the_local_vcs_binary(self, tmp_path):
        env = self.environment(tmp_path)
        assert env["ACCELERATOR_VCS_BIN"] == str(tmp_path / "accelerator-vcs")

    def test_a_release_fetch_is_refused_on_loopback(self, tmp_path):
        env = self.environment(tmp_path)
        assert env["ACCELERATOR_RELEASE_BASE_URL"] == REFUSING_RELEASE_URL
        assert REFUSING_RELEASE_URL.startswith("http://127.0.0.1:")

    def test_the_launcher_cache_is_the_given_directory(self, tmp_path):
        env = self.environment(tmp_path)
        assert env["ACCELERATOR_CACHE_DIR"] == str(tmp_path / "cache")

    def test_the_host_vcs_configuration_is_isolated(self, tmp_path):
        env = self.environment(tmp_path)
        assert env["HOME"] == str(tmp_path / "home")
        assert env["XDG_CONFIG_HOME"] == str(tmp_path / "home/.config")
        assert env["GIT_CONFIG_NOSYSTEM"] == "1"
        assert env["GIT_CONFIG_GLOBAL"] == os.devnull
        assert env["GIT_CEILING_DIRECTORIES"] == ceiling_directories(tmp_path)

    def test_no_ambient_accelerator_override_leaks_in(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setenv("ACCELERATOR_PLUGIN_ROOT", "/elsewhere")
        env = self.environment(tmp_path)
        assert "ACCELERATOR_PLUGIN_ROOT" not in env


class TestTrackedWarningRequirement:
    def result(self, stdout, exit_code=0):
        return RunResult(stdout, "", exit_code, 1.0)

    def test_the_tracked_warning_satisfies_it(self):
        require_tracked_warning(
            self.result(f"...config.local.md {TRACKED_WARNING}, so...")
        )

    def test_a_missing_warning_is_refused(self):
        with pytest.raises(PreconditionFailureError, match="tracked-file"):
            require_tracked_warning(self.result("{}"))

    def test_the_unchecked_note_is_refused_even_beside_the_warning(self):
        with pytest.raises(PreconditionFailureError, match="not checked"):
            require_tracked_warning(
                self.result(f"{TRACKED_WARNING} ... {UNCHECKED_NOTE}")
            )

    def test_a_failing_run_is_refused(self):
        with pytest.raises(PreconditionFailureError, match="exited 1"):
            require_tracked_warning(self.result(TRACKED_WARNING, exit_code=1))


class TestSummaryScheduling:
    def run(self, mode, *, warmups=3, runs=20):
        prepared: list[int] = []
        invocations: list[Path] = []

        def prepare():
            prepared.append(len(prepared))
            return SummarySetting(
                cwd=Path(f"/repo/{len(prepared)}"), env={"N": "1"}
            )

        def runner(argv, *, cwd, env):
            invocations.append(cwd)
            return RunResult(TRACKED_WARNING, "", 0, float(len(invocations)))

        samples = time_summaries(
            Path("/bin/accelerator"),
            mode,
            prepare,
            runner,
            warmups=warmups,
            runs=runs,
        )
        return samples, prepared, invocations

    def test_warm_ups_are_run_then_discarded(self):
        samples, _, invocations = self.run(CacheMode.WARM)
        assert len(invocations) == 23
        assert samples == [float(n) for n in range(4, 24)]

    def test_a_cold_run_prepares_a_fresh_setting_every_time(self):
        _, prepared, invocations = self.run(CacheMode.COLD)
        assert len(prepared) == 23
        assert len(set(invocations)) == 23

    def test_a_warm_run_prepares_one_shared_setting(self):
        _, prepared, invocations = self.run(CacheMode.WARM)
        assert len(prepared) == 1
        assert set(invocations) == {Path("/repo/1")}

    def test_the_summary_hook_is_what_runs(self):
        seen = []

        def runner(argv, *, cwd, env):
            seen.append(list(argv))
            return RunResult(TRACKED_WARNING, "", 0, 1.0)

        time_summaries(
            Path("/bin/accelerator"),
            CacheMode.WARM,
            lambda: SummarySetting(cwd=Path("/repo"), env={}),
            runner,
            warmups=0,
            runs=1,
        )
        assert seen == [
            ["/bin/accelerator", "config", "summary", "--format=hook"]
        ]

    def test_a_run_without_the_warning_fails_the_measurement(self):
        def runner(argv, *, cwd, env):
            return RunResult("{}", "", 0, 1.0)

        with pytest.raises(PreconditionFailureError):
            time_summaries(
                Path("/bin/accelerator"),
                CacheMode.WARM,
                lambda: SummarySetting(cwd=Path("/repo"), env={}),
                runner,
            )

    def test_at_least_twenty_timed_runs_follow_three_warm_ups(self):
        assert SUMMARY_WARMUPS == 3
        assert SUMMARY_RUNS >= 20


class TestSummaryLatencyReport:
    def test_each_figure_reports_its_median_and_p90(self):
        report = summary_latency_report(
            [
                LatencyFigure(
                    RepositoryKind.GIT, CacheMode.COLD, summarise([10.0, 20.0])
                )
            ],
            HOST,
            None,
        )
        assert report == (
            "summary latency\n"
            "host: Mac15,8, macOS-26.3-arm64, load 1.50 1.25 1.00\n"
            "git cold: median 15.00 ms, p90 19.00 ms (n=2)"
        )

    def test_the_large_repository_figure_follows_its_record(self):
        record = LargeRepository(
            path=Path("/src/repo"),
            revision="main",
            commit="abc123",
            kind=RepositoryKind.GIT,
            index_entries=10,
            operations=None,
        )
        report = summary_latency_report(
            [],
            HOST,
            (
                record,
                [
                    LatencyFigure(
                        RepositoryKind.GIT, CacheMode.WARM, summarise([4.0])
                    )
                ],
            ),
        )
        assert report.splitlines()[-2:] == [
            record.describe(),
            "large git warm: median 4.00 ms, p90 4.00 ms (n=1)",
        ]


@pytest.fixture
def no_real_ports(monkeypatch):
    def refuse(root):
        raise AssertionError("the real ports were built")

    monkeypatch.setattr(measure_module, "real_ports", refuse)


@pytest.mark.usefixtures("no_real_ports")
class TestBuildTask:
    def captured_settings(self, monkeypatch, **flags):
        seen = {}

        def capture(make_settings, make_ports):
            seen["settings"] = make_settings()

        monkeypatch.setattr(measure_module, "measure_build_with", capture)
        build_task(Context(), **flags)
        return seen["settings"]

    def test_runs_below_one_is_refused(self):
        with pytest.raises(Exit, match="--runs must be at least 1"):
            build_task(Context(), runs=0)

    def test_an_unknown_host_settings_label_is_refused_listing_the_known_ones(
        self,
    ):
        with pytest.raises(
            Exit, match=r"known: none, devtools, devtools\+ide-exclusion"
        ):
            build_task(Context(), host_settings="quiet")

    def test_runs_default_to_three(self, monkeypatch):
        settings = self.captured_settings(monkeypatch)
        assert settings.runs == 3
        assert settings.root == REPO_ROOT
        assert not settings.keep
        assert settings.host_settings is HostSettings.UNSPECIFIED

    def test_an_ide_pattern_replaces_only_the_ide_in_the_settings(
        self, monkeypatch
    ):
        settings = self.captured_settings(
            monkeypatch, ide_pattern=["/MacOS/clion"]
        )
        assert settings.tracked == with_ide_patterns(
            DEFAULT_TRACKED_PROCESSES, ["/MacOS/clion"]
        )

    def test_each_flag_has_help(self):
        assert set(build_task.help) == {
            "runs",
            "keep",
            "host_settings",
            "ide_pattern",
            "isolate",
            "cache_state",
        }

    def test_isolated_tasks_reach_the_settings(self, monkeypatch):
        settings = self.captured_settings(
            monkeypatch, isolate=["test:unit:cli", "build:frontend"]
        )
        assert settings.scope == IsolatedTasks(
            ("test:unit:cli", "build:frontend")
        )

    def test_no_isolated_task_measures_a_full_build(self, monkeypatch):
        assert self.captured_settings(monkeypatch).scope == FullBuild()

    def test_the_cache_state_defaults_to_warm_no_op(self, monkeypatch):
        assert (
            self.captured_settings(monkeypatch).cache_state
            is BuildCacheState.WARM_NO_OP
        )

    def test_the_cache_state_reaches_the_settings(self, monkeypatch):
        settings = self.captured_settings(monkeypatch, cache_state="cold")
        assert settings.cache_state is BuildCacheState.COLD

    def test_the_cache_state_help_names_what_cold_deletes(self):
        help_text = build_task.help["cache_state"]
        for required in (
            "warm-no-op",
            "incremental",
            "cold",
            *(str(path) for path in BuildCacheState.COLD.deletions),
        ):
            assert required in help_text, required

    def test_isolate_with_cold_exits_one_and_nothing_is_deleted(
        self, monkeypatch, tmp_path
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        built = [
            tmp_path / deleted / "sentinel"
            for deleted in BuildCacheState.COLD.deletions
        ]
        for path in built:
            path.parent.mkdir(parents=True)
            path.write_text("built")
        with pytest.raises(
            Exit, match="--isolate does not support --cache-state cold"
        ) as refusal:
            build_task(Context(), isolate=["test:unit:cli"], cache_state="cold")
        assert refusal.value.code == 1
        assert all(path.exists() for path in built)

    def test_repeated_flags_are_parsed_as_lists(self):
        context = ParserContext(
            name="measure.build", args=build_task.get_arguments()
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            [
                "measure.build",
                "--ide-pattern",
                "a",
                "--ide-pattern",
                "b",
                "--isolate",
                "a",
                "--isolate",
                "b",
            ]
        )
        assert parsed.args.ide_pattern.value == ["a", "b"]
        assert parsed.args.isolate.value == ["a", "b"]


class TestMeasureBuildWith:
    def run(self, session: FakeSession, **settings):
        measure_build_with(
            lambda: session.settings(**settings),
            lambda root: session.ports(),
        )

    def test_a_failed_task_still_exits_zero_writes_the_record_and_names_it(
        self, tmp_path, capsys
    ):
        session = FakeSession(tmp_path, scripts=[CLEAN_BUILD, TEST_FAILS])
        self.run(session, runs=1)
        assert (session.run_directory / "record.json").exists()
        assert "failed: test (run 1" in capsys.readouterr().out

    def test_a_non_macos_host_exits_one_naming_macos_and_creates_nothing(
        self, tmp_path
    ):
        session = FakeSession(tmp_path)
        with pytest.raises(Exit, match="macOS") as refusal:
            measure_build_with(
                session.settings,
                lambda root: session.ports(system=lambda: "Linux"),
            )
        assert refusal.value.code == 1
        assert not (tmp_path / ".accelerator-measure").exists()

    def test_a_directory_that_is_no_repository_exits_one(self, tmp_path):
        session = FakeSession(tmp_path)
        with pytest.raises(Exit, match=str(tmp_path)) as refusal:
            measure_build_with(session.settings, real_ports)
        assert refusal.value.code == 1

    def test_keep_writes_the_record_under_measurements(self, tmp_path, capsys):
        session = FakeSession(tmp_path)
        self.run(session, runs=1, keep=True)
        [kept] = (tmp_path / "meta" / "measurements").iterdir()
        assert f"kept: {kept}" in capsys.readouterr().out


class TestCompareBuildsTask:
    def written(self, tmp_path, name, measured):
        path = tmp_path / f"{name}.json"
        path.write_text(record_text(measured))
        return str(path)

    def test_differing_conditions_still_exit_zero(self, tmp_path, capsys):
        previous = self.written(
            tmp_path, "none", measured_build(host_settings=HostSettings.NONE)
        )
        current = self.written(tmp_path, "devtools", measured_build())
        compare_builds_task(Context(), previous, current)
        assert capsys.readouterr().out.splitlines()[0] == (
            "conditions differ: host_settings (none → devtools)"
        )

    def test_an_unreadable_record_exits_one_naming_the_file(self, tmp_path):
        previous = self.written(tmp_path, "previous", measured_build())
        unreadable = tmp_path / "current.json"
        unreadable.write_text("{}")
        with pytest.raises(Exit, match=str(unreadable)) as refusal:
            compare_builds_task(Context(), previous, str(unreadable))
        assert refusal.value.code == 1

    def test_a_missing_record_exits_one_naming_the_file(self, tmp_path):
        previous = self.written(tmp_path, "previous", measured_build())
        missing = tmp_path / "missing.json"
        with pytest.raises(Exit, match=str(missing)) as refusal:
            compare_builds_task(Context(), previous, str(missing))
        assert refusal.value.code == 1

    def test_a_named_task_reaches_the_report(self, tmp_path, capsys):
        record = self.written(tmp_path, "record", measured_build())
        compare_builds_task(Context(), record, record, task=["build:cli"])
        assert "build:cli duration: " in capsys.readouterr().out

    def test_each_argument_has_help(self):
        assert set(compare_builds_task.help) == {"previous", "current", "task"}

    def test_repeated_task_flags_reach_the_comparison(self):
        context = ParserContext(
            name="measure.compare-builds",
            args=compare_builds_task.get_arguments(),
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            [
                "measure.compare-builds",
                "before.json",
                "after.json",
                "--task",
                "a",
                "--task",
                "b",
            ]
        )
        assert parsed.args.previous.value == "before.json"
        assert parsed.args.current.value == "after.json"
        assert parsed.args.task.value == ["a", "b"]


class TestTestDurationsTask:
    RUN_ID = "build_2026-11-23T140904Z_host_warm-no-op_devtools_isolated"
    BINARY = "accelerator-migrate::guarded_resume"

    def record(self, monkeypatch, tmp_path, *runs: tuple[float, ...]):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        directory = tmp_path / RUN_DIRECTORY_ROOT / self.RUN_ID
        directory.mkdir(parents=True)
        for number, (build, scenario, checker) in enumerate(runs, start=1):
            (directory / f"run-{number}-test_unit_cli.log").write_text(
                f"3.0 [test:unit:cli] shared VCS fixtures: status-log set "
                f"built in {build} s\n"
                f"9.5 [test:unit:cli]         PASS [{scenario:>8.3f}s] "
                f"(   1/   2) {self.BINARY} a_scenario\n"
                f"9.9 [test:unit:cli]         PASS [{checker:>8.3f}s] "
                f"(   2/   2) {self.BINARY} an_oracle\n"
                "10.0 [test:unit:cli]      Summary [   1.000s] 2 tests run\n"
            )
        return self.RUN_ID

    def test_a_record_prints_each_tests_figures_and_the_last_finishers(
        self, monkeypatch, tmp_path, capsys
    ):
        run_id = self.record(
            monkeypatch, tmp_path, (1.0, 2.0, 1.0), (1.0, 4.0, 1.0)
        )
        durations_task(Context(), record=run_id, binary=[self.BINARY])
        out = capsys.readouterr().out
        assert "  a_scenario: 2.0 / 4.0 s, median 3.0 s" in out
        assert "  total test-seconds: 3.0 / 5.0 s, median 4.0 s" in out
        assert "  slowest test: a_scenario, median 3.0 s" in out
        assert "run 2 phase ends at 10.0 s" in out
        assert f"  (2) {self.BINARY} an_oracle: 1.0 s, finished at 9.9 s" in out

    def test_a_charge_and_a_served_family_reach_the_figures(
        self, monkeypatch, tmp_path, capsys
    ):
        run_id = self.record(
            monkeypatch, tmp_path, (10.0, 1.0, 5.0), (2.0, 3.0, 1.0)
        )
        durations_task(
            Context(),
            record=run_id,
            binary=[self.BINARY],
            charge=[f"{self.BINARY} an_oracle={self.BINARY} a_scenario"],
            served_by=[f"{self.BINARY}=status-log"],
        )
        out = capsys.readouterr().out
        assert (
            "  a_scenario (charged with an_oracle): 6.0 / 4.0 s, median 5.0 s"
        ) in out
        assert (
            "  total test-seconds with the status-log set's build: "
            "16.0 / 6.0 s, median 11.0 s"
        ) in out
        assert "the status-log set built in 10.0 / 2.0 s, median 6.0 s" in out

    def test_the_stalled_migration_build_serves_a_binary(
        self, monkeypatch, tmp_path, capsys
    ):
        run_id = self.record(monkeypatch, tmp_path, (1.0, 2.0, 1.0))
        log = next((tmp_path / RUN_DIRECTORY_ROOT / run_id).iterdir())
        log.write_text(
            "3.1 [test:unit:cli] shared VCS fixtures: stalled-migration set "
            "built in 4.0 s\n" + log.read_text()
        )
        durations_task(
            Context(),
            record=run_id,
            binary=[self.BINARY],
            served_by=[f"{self.BINARY}=stalled-migration"],
        )
        out = capsys.readouterr().out
        assert (
            "  total test-seconds with the stalled-migration set's build: "
            "7.0 s, median 7.0 s"
        ) in out

    def test_alone_logs_print_no_finishers(self, tmp_path, capsys):
        log = tmp_path / "alone-1.log"
        log.write_text(
            f"        PASS [   2.000s] (   1/   1) {self.BINARY} a_scenario\n"
        )
        durations_task(
            Context(), log=[str(tmp_path / "alone-*.log")], binary=[self.BINARY]
        )
        out = capsys.readouterr().out
        assert "  a_scenario: 2.0 s, median 2.0 s" in out
        assert "phase ends" not in out

    def test_an_unknown_run_id_exits_one_naming_it(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        with pytest.raises(Exit, match="build_unknown") as refusal:
            durations_task(
                Context(), record="build_unknown", binary=[self.BINARY]
            )
        assert refusal.value.code == 1

    def test_a_log_matching_no_file_exits_one_naming_it(self, tmp_path):
        missing = str(tmp_path / "absent-*.log")
        with pytest.raises(Exit, match=re.escape(missing)) as refusal:
            durations_task(Context(), log=[missing], binary=[self.BINARY])
        assert refusal.value.code == 1

    def test_a_record_and_logs_together_exit_one(self, tmp_path):
        with pytest.raises(Exit, match="--record or --log") as refusal:
            durations_task(
                Context(), record="r", log=["l"], binary=[self.BINARY]
            )
        assert refusal.value.code == 1

    def test_no_binary_exits_one(self, monkeypatch, tmp_path):
        run_id = self.record(monkeypatch, tmp_path, (1.0, 1.0, 1.0))
        with pytest.raises(Exit, match="--binary") as refusal:
            durations_task(Context(), record=run_id)
        assert refusal.value.code == 1

    @pytest.mark.parametrize(
        ("options", "named"),
        [
            ({"binary": ["absent::binary"]}, "absent::binary"),
            ({"charge": ["no equals sign"]}, "no equals sign"),
            (
                {"charge": [f"{BINARY} absent={BINARY} a_scenario"]},
                "absent",
            ),
            ({"served_by": [f"{BINARY}"]}, BINARY),
            ({"served_by": [f"{BINARY}=unknown"]}, "unknown"),
            ({"served_by": [f"{BINARY}=matrix"]}, "the matrix"),
        ],
    )
    def test_an_unusable_option_exits_one_naming_it(
        self, monkeypatch, tmp_path, options, named
    ):
        run_id = self.record(monkeypatch, tmp_path, (1.0, 1.0, 1.0))
        arguments = {"binary": [self.BINARY], **options}
        with pytest.raises(Exit, match=re.escape(named)) as refusal:
            durations_task(Context(), record=run_id, **arguments)
        assert refusal.value.code == 1

    def test_each_argument_has_help(self):
        assert set(durations_task.help) == {
            "record",
            "log",
            "binary",
            "charge",
            "served_by",
        }

    def test_repeated_flags_reach_the_task(self):
        context = ParserContext(
            name="measure.test-durations",
            args=durations_task.get_arguments(),
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            [
                "measure.test-durations",
                "--log",
                "a.log",
                "--log",
                "b.log",
                "--binary",
                "x",
                "--binary",
                "y",
                "--charge",
                "c",
                "--served-by",
                "d",
            ]
        )
        assert parsed.args.log.value == ["a.log", "b.log"]
        assert parsed.args.binary.value == ["x", "y"]
        assert parsed.args.charge.value == ["c"]
        assert parsed.args.served_by.value == ["d"]


class TestCiRunTask:
    JOBS = (
        api_job(1, "Check cli"),
        api_job(2, "Release", runner_name=None, conclusion="skipped"),
    )

    @pytest.fixture
    def transport(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = FixtureRun(
            repository="atomicinnovation/accelerator",
            pages=(self.JOBS,),
            archives={1: {"0_Check cli.txt": checkout_log()}},
        ).transport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )
        return transport

    def test_the_copy_is_saved_under_the_default_root(
        self, transport, tmp_path
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")

        directory = tmp_path / CI_COPIES_ROOT / str(RUN_ID) / "attempt-1"
        assert (directory / "copy.json").is_file()

    def test_it_prints_the_attempt_and_each_jobs_conclusion(
        self, transport, capsys
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")

        out = capsys.readouterr().out
        assert f"Run {RUN_ID}/1" in out
        assert "  Check cli: success" in out
        assert "  Release: skipped" in out
        assert "API requests" not in out

    @pytest.mark.parametrize(
        ("reference", "requests"), [(f"{RUN_ID}/1", 4), (str(RUN_ID), 5)]
    )
    def test_it_reports_the_requests_it_made(
        self, transport, capsys, reference, requests
    ):
        ci_run_task(Context(), reference)

        assert len(transport.requests) == requests
        assert capsys.readouterr().err == f"API requests: {requests}\n"

    def test_a_second_read_of_an_attempt_makes_no_request(
        self, transport, capsys
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")
        capsys.readouterr()

        ci_run_task(Context(), f"{RUN_ID}/1")

        assert capsys.readouterr().err == "API requests: 0\n"

    def test_offline_with_no_copy_exits_one_naming_the_run(
        self, transport, capsys
    ):
        with pytest.raises(Exit, match=f"run {RUN_ID}") as refusal:
            ci_run_task(Context(), str(RUN_ID), offline=True)

        assert refusal.value.code == 1
        assert transport.requests == []
        assert capsys.readouterr().err == "API requests: 0\n"

    def test_a_failed_request_exits_one_still_reporting_the_count(
        self, transport, capsys
    ):
        transport.answer(
            jobs_endpoint(1, repository="atomicinnovation/accelerator"),
            ApiRequestError("jobs", "HTTP 500"),
        )

        with pytest.raises(Exit, match="HTTP 500") as refusal:
            ci_run_task(Context(), str(RUN_ID))

        assert refusal.value.code == 1
        assert len(transport.requests) == 3
        assert capsys.readouterr().err == "API requests: 3\n"

    def test_an_invalid_run_reference_exits_one(self, transport):
        with pytest.raises(Exit, match="not a run reference") as refusal:
            ci_run_task(Context(), "latest")

        assert refusal.value.code == 1

    def test_a_preserved_copy_is_read_from_its_root_without_requests(
        self, transport, tmp_path, capsys
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")
        preserved = tmp_path / "preserved"
        shutil.copytree(tmp_path / CI_COPIES_ROOT, preserved)
        capsys.readouterr()

        ci_run_task(Context(), str(RUN_ID), copies=str(preserved))

        captured = capsys.readouterr()
        assert "  Check cli: success" in captured.out
        assert captured.err == "API requests: 0\n"

    def test_a_run_awaiting_approval_is_read_offline_as_provisional(
        self, monkeypatch, tmp_path, capsys
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = FixtureRun(
            repository="atomicinnovation/accelerator",
            status="waiting",
            pages=(
                (api_job(1, "Check cli"), awaiting_approval_job(2, "Release")),
            ),
            archives={},
            job_logs={1: checkout_log()},
        ).transport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )
        ci_run_task(Context(), f"{RUN_ID}/1")
        capsys.readouterr()

        ci_run_task(Context(), f"{RUN_ID}/1", offline=True)

        out = capsys.readouterr().out
        assert "  Check cli: success" in out
        assert (
            "  Release: not reported (an environment approval is still "
            "pending)" in out
        )
        assert (
            "Provisional: taken while an environment approval was pending; "
            "read it again once the run completes" in out
        )

    def test_a_completed_run_is_not_called_provisional(self, transport, capsys):
        ci_run_task(Context(), f"{RUN_ID}/1")

        assert "Provisional" not in capsys.readouterr().out

    def test_the_default_root_named_with_copies_is_still_written(
        self, transport, tmp_path
    ):
        ci_run_task(
            Context(),
            f"{RUN_ID}/1",
            copies=str(tmp_path / CI_COPIES_ROOT),
        )

        assert (tmp_path / CI_COPIES_ROOT / str(RUN_ID)).is_dir()

    def test_another_repository_is_read(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = FixtureRun(repository="fork/accel").transport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )

        ci_run_task(Context(), f"{RUN_ID}/1", repository="fork/accel")

        assert all(
            e.startswith("repos/fork/accel/") for e in transport.endpoints
        )

    def test_the_record_is_written_beside_the_copy(self, transport, tmp_path):
        ci_run_task(Context(), f"{RUN_ID}/1")

        record = json.loads(
            (
                tmp_path
                / CI_COPIES_ROOT
                / str(RUN_ID)
                / "attempt-1"
                / RECORD_NAME
            ).read_text()
        )
        assert (record["run_id"], record["attempt"]) == (RUN_ID, 1)
        assert [job["name"] for job in record["jobs"]] == [
            "Check cli",
            "Release",
        ]

    def test_the_summary_names_the_record(self, transport, tmp_path, capsys):
        ci_run_task(Context(), f"{RUN_ID}/1")

        path = (
            tmp_path / CI_COPIES_ROOT / str(RUN_ID) / "attempt-1" / RECORD_NAME
        )
        assert f"Record: {path}" in capsys.readouterr().out

    def test_an_offline_rebuild_writes_the_same_record_with_no_request(
        self, transport, tmp_path, monkeypatch, capsys
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")
        path = (
            tmp_path / CI_COPIES_ROOT / str(RUN_ID) / "attempt-1" / RECORD_NAME
        )
        fetched = path.read_bytes()
        path.unlink()
        silent = RecordedTransport()
        monkeypatch.setattr(ci_timing_wiring, "live_transport", lambda: silent)
        capsys.readouterr()

        ci_run_task(Context(), f"{RUN_ID}/1", offline=True)

        assert path.read_bytes() == fetched
        assert silent.requests == []
        assert capsys.readouterr().err == "API requests: 0\n"

    def test_a_preserved_copy_writes_its_record_where_asked(
        self, transport, tmp_path
    ):
        preserved = self._preserved(tmp_path)
        before = sorted(preserved.rglob("*"))
        record = tmp_path / "elsewhere" / "record.json"

        ci_run_task(
            Context(),
            f"{RUN_ID}/1",
            copies=str(preserved),
            record=str(record),
        )

        assert json.loads(record.read_text())["run_id"] == RUN_ID
        assert sorted(preserved.rglob("*")) == before

    def test_a_preserved_copy_writes_its_record_under_the_default_root(
        self, transport, tmp_path
    ):
        preserved = self._preserved(tmp_path)
        before = sorted(preserved.rglob("*"))

        ci_run_task(Context(), f"{RUN_ID}/1", copies=str(preserved))

        assert (
            tmp_path / CI_COPIES_ROOT / str(RUN_ID) / "attempt-1" / RECORD_NAME
        ).is_file()
        assert sorted(preserved.rglob("*")) == before

    @staticmethod
    def _preserved(tmp_path: Path) -> Path:
        ci_run_task(Context(), f"{RUN_ID}/1")
        preserved = tmp_path / "preserved"
        shutil.copytree(tmp_path / CI_COPIES_ROOT, preserved)
        shutil.rmtree(tmp_path / CI_COPIES_ROOT)
        for record in preserved.rglob(RECORD_NAME):
            record.unlink()
        return preserved

    def test_each_argument_has_help(self):
        assert set(ci_run_task.help) == {
            "run",
            "offline",
            "copies",
            "record",
            "signatures",
            "repository",
        }

    def test_the_record_names_the_committed_signatures_by_default(
        self, transport, tmp_path
    ):
        ci_run_task(Context(), f"{RUN_ID}/1")

        record = json.loads(
            (
                tmp_path
                / CI_COPIES_ROOT
                / str(RUN_ID)
                / "attempt-1"
                / RECORD_NAME
            ).read_text()
        )
        assert record["signatures"]["path"] == (
            "tasks/shared/ci_timing/failure_signatures.toml"
        )

    def test_the_failures_are_matched_with_the_signatures_named(
        self, transport, tmp_path
    ):
        signatures = tmp_path / "signatures.toml"
        signatures.write_text('[[signature]]\nname = "any"\nstep = "Build"\n')

        ci_run_task(Context(), f"{RUN_ID}/1", signatures=str(signatures))

        record = json.loads(
            (
                tmp_path
                / CI_COPIES_ROOT
                / str(RUN_ID)
                / "attempt-1"
                / RECORD_NAME
            ).read_text()
        )
        assert record["signatures"]["sha256"] == (
            hashlib.sha256(signatures.read_bytes()).hexdigest()
        )

    def test_an_unreadable_signatures_file_exits_one_naming_it(
        self, transport, tmp_path, capsys
    ):
        signatures = tmp_path / "signatures.toml"
        signatures.write_text('[[signature]]\nname = "bare"\n')

        with pytest.raises(Exit, match=str(signatures)) as refusal:
            ci_run_task(Context(), f"{RUN_ID}/1", signatures=str(signatures))

        assert refusal.value.code == 1
        assert capsys.readouterr().err == "API requests: 0\n"

    def test_the_run_reference_is_positional(self):
        context = ParserContext(
            name="measure.ci-run", args=ci_run_task.get_arguments()
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            ["measure.ci-run", "49881498629/1", "--offline"]
        )
        assert parsed.args.run.value == "49881498629/1"
        assert parsed.args.offline.value is True


COMPARISON_EXAMPLE = (
    REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/comparison-example.json"
)
INTEGRATION_MACOS = "Run integration tests (macos-latest)"


def _key_orders(document: object, path: tuple[str, ...] = ()):
    if isinstance(document, dict):
        yield path, tuple(document)
        for key, value in document.items():
            yield from _key_orders(value, (*path, key))
    elif isinstance(document, list):
        for value in document:
            yield from _key_orders(value, (*path, "[]"))


class TestCompareCiTask:
    BASELINE = tuple(f"{RUN_ID + offset}/1" for offset in range(5))
    CANDIDATE = tuple(f"{RUN_ID + offset}/1" for offset in range(5, 10))

    @pytest.fixture(autouse=True)
    def no_calibration(self, monkeypatch, tmp_path):
        monkeypatch.setattr(
            measure_module,
            "RUNNER_SPEED_CALIBRATION_FILE",
            tmp_path / "no-calibration.toml",
        )

    @pytest.fixture
    def transport(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = RecordedTransport()
        for offset in range(10):
            FixtureRun(
                repository="atomicinnovation/accelerator",
                run_id=RUN_ID + offset,
                archives={1: {"0_Check cli.txt": checkout_log() + probe_log()}},
            ).answer(transport)
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )
        return transport

    @pytest.fixture
    def records(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", RecordedTransport
        )
        built: dict[str, object] = {}

        def record_for(
            repository, reference, transport, source, *, offline, signatures
        ):
            return built[str(reference)]

        monkeypatch.setattr(measure_module, "record_for", record_for)
        return built

    def _compare(self, **arguments) -> None:
        arguments = {
            "baseline": list(self.BASELINE),
            "candidate": list(self.CANDIDATE),
            "os": "ubuntu",
            "figure": "job:Check cli",
            **arguments,
        }
        compare_ci_task(Context(), **arguments)

    def test_it_fetches_each_missing_copy_then_compares_the_records(
        self, transport, capsys
    ):
        self._compare()

        captured = capsys.readouterr()
        assert captured.out.endswith(
            f"\nVerdict: within noise ({JUDGED_UNCALIBRATED})\n"
        )
        assert captured.err == "API requests: 40\n"

    def test_offline_it_compares_saved_copies_with_no_request(
        self, transport, monkeypatch, capsys
    ):
        self._compare()
        silent = RecordedTransport()
        monkeypatch.setattr(ci_timing_wiring, "live_transport", lambda: silent)
        capsys.readouterr()

        self._compare(offline=True)

        captured = capsys.readouterr()
        assert captured.out.endswith(
            f"\nVerdict: within noise ({JUDGED_UNCALIBRATED})\n"
        )
        assert captured.err == "API requests: 0\n"
        assert silent.requests == []

    def test_a_missing_copy_offline_exits_one(self, transport, capsys):
        with pytest.raises(Exit, match=f"run {RUN_ID}") as refusal:
            self._compare(baseline=[str(RUN_ID)], offline=True)

        assert refusal.value.code == 1
        assert capsys.readouterr().err == "API requests: 0\n"

    def test_a_preserved_copies_root_is_read(self, transport, tmp_path, capsys):
        self._compare()
        preserved = tmp_path / "preserved"
        shutil.copytree(tmp_path / CI_COPIES_ROOT, preserved)
        capsys.readouterr()

        self._compare(
            baseline=[str(RUN_ID), *self.BASELINE[1:]], copies=str(preserved)
        )

        assert capsys.readouterr().err == "API requests: 0\n"

    def test_the_report_names_each_arms_resolved_runs(self, transport, capsys):
        self._compare(baseline=[str(RUN_ID)])

        out = capsys.readouterr().out
        assert f"Baseline runs: {RUN_ID}/1\n" in out
        assert f"Candidate runs: {' '.join(self.CANDIDATE)}\n" in out

    def test_json_prints_the_comparison_document_alone(self, transport, capsys):
        self._compare(baseline=[str(RUN_ID)], json=True)

        captured = capsys.readouterr()
        comparison = ArmComparison.model_validate_json(captured.out)
        assert comparison.schema_version == 2
        assert comparison.baseline_runs == (f"{RUN_ID}/1",)
        assert captured.err == "API requests: 25\n"

    def test_the_json_keys_are_in_the_committed_examples_order(
        self, transport, capsys
    ):
        self._compare(json=True)

        printed = dict(_key_orders(json.loads(capsys.readouterr().out)))
        example = dict(_key_orders(json.loads(COMPARISON_EXAMPLE.read_text())))
        assert printed
        for path, keys in printed.items():
            assert example[path] == keys, path

    def test_only_qualifying_runs_are_compared_when_asked(
        self, transport, capsys
    ):
        self._compare(qualifying_only=True)

        out = capsys.readouterr().out
        assert f"  baseline {RUN_ID}/1: the run does not qualify\n" in out
        assert out.endswith(
            f"\nVerdict: too few runs ({JUDGED_UNCALIBRATED})\n"
        )

    @pytest.mark.parametrize(
        ("candidate_seconds", "verdict"),
        [
            ((90.0,) * 5, "accepted"),
            ((100.0,) * 5, "within noise"),
            ((120.0,) * 5, "rejected"),
            ((90.0,) * 4, "too few runs"),
        ],
    )
    def test_every_verdict_exits_zero(
        self, records, capsys, candidate_seconds, verdict
    ):
        for offset in range(5):
            records[f"{100 + offset}/1"] = run_record(
                100 + offset, job_record(INTEGRATION_MACOS, seconds=100.0)
            )
        for offset, seconds in enumerate(candidate_seconds):
            records[f"{200 + offset}/1"] = run_record(
                200 + offset, job_record(INTEGRATION_MACOS, seconds=seconds)
            )

        self._compare(
            baseline=[f"{100 + offset}/1" for offset in range(5)],
            candidate=[
                f"{200 + offset}/1" for offset in range(len(candidate_seconds))
            ],
            os="macos",
            cpus="3",
            figure=f"job:{INTEGRATION_MACOS}",
        )

        assert capsys.readouterr().out.endswith(
            f"\nVerdict: {verdict} ({JUDGED_UNCALIBRATED})\n"
        )

    def test_mixed_critical_paths_exit_one(self, records, capsys):
        records["1/1"] = run_record(1, job_record(INTEGRATION_MACOS))
        records["2/1"] = run_record(
            2, job_record(INTEGRATION_MACOS), critical_path=main_path()
        )

        with pytest.raises(Exit, match="critical paths") as refusal:
            self._compare(
                baseline=["1/1"],
                candidate=["2/1"],
                os="macos",
                cpus="3",
                figure=f"job:{INTEGRATION_MACOS}",
            )

        assert refusal.value.code == 1
        assert capsys.readouterr().err == "API requests: 0\n"

    SET_ASIDE_ID = 4002

    def _arms_with_a_failed_candidate_job(self, records) -> dict[str, object]:
        for offset in range(5):
            records[f"{100 + offset}/1"] = run_record(
                100 + offset, job_record(INTEGRATION_MACOS, seconds=100.0)
            )
            records[f"{200 + offset}/1"] = run_record(
                200 + offset, job_record(INTEGRATION_MACOS, seconds=90.0)
            )
        records["205/1"] = run_record(
            205,
            job_record(
                INTEGRATION_MACOS,
                seconds=90.0,
                job_id=self.SET_ASIDE_ID,
                conclusion=JobConclusion.FAILURE,
                tasks=[
                    task_record("test:integration", outcome=TaskOutcome.FAILED)
                ],
            ),
        )
        return {
            "baseline": [f"{100 + offset}/1" for offset in range(5)],
            "candidate": [f"{200 + offset}/1" for offset in range(6)],
            "os": "macos",
            "cpus": "3",
            "figure": f"job:{INTEGRATION_MACOS}",
        }

    @pytest.mark.parametrize("pooled_stratum", [False, True])
    def test_a_set_aside_job_is_left_out_of_the_comparison(
        self, records, capsys, pooled_stratum
    ):
        arms = self._arms_with_a_failed_candidate_job(records)

        self._compare(**arms, pooled_stratum=pooled_stratum)
        without = capsys.readouterr().out
        self._compare(
            **arms,
            pooled_stratum=pooled_stratum,
            set_aside=[str(self.SET_ASIDE_ID)],
        )
        with_it = capsys.readouterr().out

        set_aside_line = (
            f"  candidate 205/1 job:{INTEGRATION_MACOS}: set aside by "
            f"ci-experiment:push for a re-run (job {self.SET_ASIDE_ID})\n"
        )
        assert "\nVerdict: rejected" in without
        assert set_aside_line not in without
        assert "\nVerdict: accepted" in with_it
        assert set_aside_line in with_it
        assert "test:integration" not in with_it

    def test_unknown_set_aside_jobs_exit_one_naming_them_and_every_run(
        self, records, capsys
    ):
        arms = self._arms_with_a_failed_candidate_job(records)

        with pytest.raises(Exit) as refusal:
            self._compare(**arms, set_aside=["7", "8"])

        assert refusal.value.code == 1
        message = str(refusal.value)
        assert "set-aside jobs 7, 8 are no job of a run given" in message
        for run in (*arms["baseline"], *arms["candidate"]):
            assert run in message
        assert capsys.readouterr().err.startswith("API requests: ")

    def test_a_set_aside_job_given_twice_exits_one_naming_it(
        self, records, capsys
    ):
        arms = self._arms_with_a_failed_candidate_job(records)
        twice = str(self.SET_ASIDE_ID)

        with pytest.raises(Exit, match=f"more than once: {twice};") as refusal:
            self._compare(**arms, set_aside=[twice, twice])

        assert refusal.value.code == 1
        assert capsys.readouterr().err.startswith("API requests: ")

    def test_set_aside_text_that_is_not_a_job_id_exits_one_before_reading_runs(
        self, monkeypatch, tmp_path, capsys
    ):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        silent = RecordedTransport()
        monkeypatch.setattr(ci_timing_wiring, "live_transport", lambda: silent)

        with pytest.raises(Exit, match="'4002,' is not a job ID") as refusal:
            self._compare(set_aside=["4002,"])

        assert refusal.value.code == 1
        assert capsys.readouterr().err == "API requests: 0\n"
        assert silent.requests == []

    @pytest.mark.parametrize(
        ("arguments", "named"),
        [
            ({"figure": "job:Nonexistent"}, "job:Check cli"),
            ({"figure": None}, "--figure"),
            ({"os": "macos"}, "--cpus"),
            ({"os": "ubuntu", "cpus": "3"}, "--cpus"),
            ({"os": None}, "--os"),
        ],
    )
    def test_a_refusal_exits_one_reporting_its_requests(
        self, transport, capsys, arguments, named
    ):
        with pytest.raises(Exit, match=re.escape(named)) as refusal:
            self._compare(**arguments)

        assert refusal.value.code == 1
        assert capsys.readouterr().err.startswith("API requests: ")

    def test_pooled_the_report_and_verdict_say_it_was_pooled(
        self, transport, capsys
    ):
        self._compare(pooled_stratum=True)

        out = capsys.readouterr().out
        assert out.splitlines()[0] == (
            "pooled across speed classes: runner speed is not judged, so "
            "the verdict may have been decided by the runner draw"
        )
        assert out.endswith(
            "\nVerdict: within noise (pooled across speed classes)\n"
        )

    def test_pooled_the_document_says_it_was_pooled(self, transport, capsys):
        self._compare(pooled_stratum=True, json=True)

        document = json.loads(capsys.readouterr().out)
        assert document["pooled_across_speed_classes"] is True
        assert document["judgement"]["kind"] == "pooled across speed classes"

    def test_without_the_flag_nothing_is_pooled(self, transport, capsys):
        self._compare(json=True)

        document = json.loads(capsys.readouterr().out)
        assert document["pooled_across_speed_classes"] is False
        assert document["judgement"]["kind"] == "per speed class"

    def test_pooled_no_calibration_is_read(
        self, transport, monkeypatch, tmp_path, capsys
    ):
        unreadable = tmp_path / "unreadable.toml"
        unreadable.write_text("[[stratum]\n")
        monkeypatch.setattr(
            measure_module, "RUNNER_SPEED_CALIBRATION_FILE", unreadable
        )

        self._compare(pooled_stratum=True)

        assert capsys.readouterr().out.endswith(
            "(pooled across speed classes)\n"
        )

    def test_each_argument_has_help(self):
        assert set(compare_ci_task.help) == {
            "baseline",
            "candidate",
            "os",
            "cpus",
            "figure",
            "qualifying_only",
            "pooled_stratum",
            "set_aside",
            "offline",
            "copies",
            "signatures",
            "repository",
            "json",
        }

    def test_an_unreadable_signatures_file_exits_one_naming_it(
        self, transport, tmp_path
    ):
        signatures = tmp_path / "signatures.toml"
        signatures.write_text("[[signature]\n")

        with pytest.raises(Exit, match=str(signatures)) as refusal:
            self._compare(signatures=str(signatures))

        assert refusal.value.code == 1

    def test_the_records_are_built_with_the_signatures_named(
        self, transport, tmp_path, monkeypatch
    ):
        signatures = tmp_path / "signatures.toml"
        signatures.write_text('[[signature]]\nname = "any"\nstep = "Build"\n')
        built = measure_module.record_for
        built_with: list[str] = []

        def record_for(*arguments, **keywords):
            record = built(*arguments, **keywords)
            built_with.append(record.signatures.sha256)
            return record

        monkeypatch.setattr(measure_module, "record_for", record_for)

        self._compare(signatures=str(signatures))

        assert set(built_with) == {
            hashlib.sha256(signatures.read_bytes()).hexdigest()
        }

    def test_repeated_flags_reach_the_task(self):
        context = ParserContext(
            name="measure.compare-ci", args=compare_ci_task.get_arguments()
        )
        [parsed] = Parser(contexts=[context]).parse_argv(
            [
                "measure.compare-ci",
                "--baseline",
                "1/1",
                "--baseline",
                "2",
                "--candidate",
                "3",
                "--os",
                "macos",
                "--cpus",
                "3",
                "--figure",
                "critical-path",
                "--qualifying-only",
                "--pooled-stratum",
                "--set-aside",
                "4002",
                "--set-aside",
                "4003",
                "--offline",
                "--copies",
                "kept",
                "--json",
            ]
        )
        assert parsed.args.pooled_stratum.value is True
        assert parsed.args.set_aside.value == ["4002", "4003"]
        assert parsed.args.baseline.value == ["1/1", "2"]
        assert parsed.args.candidate.value == ["3"]
        assert parsed.args.os.value == "macos"
        assert parsed.args.cpus.value == "3"
        assert parsed.args.figure.value == "critical-path"
        assert parsed.args.qualifying_only.value is True
        assert parsed.args.offline.value is True
        assert parsed.args.copies.value == "kept"
        assert parsed.args.json.value is True


def _jobs_figure(figure_id: str, run: str, expected: int) -> str:
    return (
        "[[figure]]\n"
        f'id = "{figure_id}"\n'
        f'runs = ["{run}"]\n'
        'appendix = "15"\n'
        'passage = "15"\n'
        "index = 0\n"
        'output = { selector = "jobs-before-ci-passed.count" }\n'
        f"expected = {expected}\n"
        'tolerance = "exact"\n'
    )


class TestCheckCiAccuracyTask:
    @pytest.fixture
    def transport(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = FixtureRun(
            repository="atomicinnovation/accelerator"
        ).transport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )
        return transport

    @pytest.fixture
    def figures(self, monkeypatch, tmp_path):
        path = tmp_path / "reference_figures.toml"
        monkeypatch.setattr(measure_module, "REFERENCE_FIGURES_FILE", path)
        return path

    def test_it_reads_each_reference_run_and_prints_each_figure(
        self, transport, figures, capsys
    ):
        figures.write_text(
            _jobs_figure("jobs", f"{RUN_ID}/1", 1) + "[[figure]]\n"
            'id = "batched"\n'
            'appendix = "yes"\n'
            'passage = "yes"\n'
            "index = 0\n"
            'left_out = "batched-column"\n'
        )

        check_ci_accuracy_task(Context())

        captured = capsys.readouterr()
        assert captured.out == (
            "ok          jobs: expected 1, measured 1\n"
            "ok          batched: left out (batched-column)\n"
            "\n"
            "Figures: 2; ok 2, MISS 0, UNMAPPED 0, UNALLOWED 0, "
            "UNREADABLE 0\n"
        )
        assert captured.err == "API requests: 4\n"

    def test_a_failing_figure_exits_one_listing_it_again(
        self, transport, figures, capsys
    ):
        figures.write_text(_jobs_figure("jobs", f"{RUN_ID}/1", 15))

        with pytest.raises(Exit) as failure:
            check_ci_accuracy_task(Context())

        assert failure.value.code == 1
        captured = capsys.readouterr()
        assert captured.out.endswith(
            "\nFailing:\nMISS        jobs: expected 15, measured 1\n"
        )
        assert captured.err == "API requests: 4\n"

    def test_a_run_that_cannot_be_read_leaves_its_figures_unreadable(
        self, transport, figures, capsys
    ):
        transport.answer(
            "repos/atomicinnovation/accelerator/actions/runs/8/attempts/1",
            ApiRequestError("runs/8/attempts/1", "HTTP 502"),
        )
        figures.write_text(
            _jobs_figure("readable", f"{RUN_ID}/1", 1)
            + _jobs_figure("unreadable", "8/1", 1)
        )

        with pytest.raises(Exit) as failure:
            check_ci_accuracy_task(Context())

        assert failure.value.code == 1
        out = capsys.readouterr().out
        assert "ok          readable: expected 1, measured 1\n" in out
        assert "UNREADABLE  unreadable: gh api runs/8/attempts/1 failed" in out

    def test_offline_it_reads_a_preserved_copies_root_with_no_request(
        self, transport, figures, tmp_path, monkeypatch, capsys
    ):
        figures.write_text(_jobs_figure("jobs", f"{RUN_ID}/1", 1))
        check_ci_accuracy_task(Context())
        preserved = tmp_path / "preserved"
        shutil.move(tmp_path / CI_COPIES_ROOT, preserved)
        silent = RecordedTransport()
        monkeypatch.setattr(ci_timing_wiring, "live_transport", lambda: silent)
        capsys.readouterr()

        check_ci_accuracy_task(Context(), offline=True, copies=str(preserved))

        captured = capsys.readouterr()
        assert "ok          jobs: expected 1, measured 1\n" in captured.out
        assert captured.err == "API requests: 0\n"
        assert silent.requests == []

    def test_an_unreadable_figures_file_exits_one_naming_it(
        self, transport, figures
    ):
        figures.write_text("[[figure]]\nid = 1\n")

        with pytest.raises(Exit, match=r"reference_figures\.toml") as refusal:
            check_ci_accuracy_task(Context())

        assert refusal.value.code == 1

    def test_each_argument_has_help(self):
        assert set(check_ci_accuracy_task.help) == {
            "offline",
            "copies",
            "repository",
        }

    def test_the_committed_figures_are_checked_by_default(self):
        assert measure_module.REFERENCE_FIGURES_FILE == REFERENCE_FIGURES_FILE


MAIN_FIXTURE_RUN = "48501144593/1"
MAIN_FIXTURE_WORKFLOW = (
    FIXTURE_COPIES
    / "main/workflow/468a632c9ac4994cd4fbda3968e56fe0098b0468.yml"
)


def _cited_allowance(task: str, step: str, seconds: int, run: str) -> str:
    return (
        f"[[allowance]]\n"
        f'tasks = ["{task}"]\n'
        f'seconds = "{seconds}"\n\n'
        f"[allowance.citation]\n"
        f'run = "{run}"\n'
        f'job = "Create prerelease"\n'
        f'step = "{step}"\n'
        f'measured_seconds = "{seconds}"\n'
        f'why = "the matching prerelease step does the same work"\n\n'
    )


def _release_allowances(cited_run: str = MAIN_FIXTURE_RUN) -> str:
    return "format_version = 1\n\n" + "".join(
        _cited_allowance(task, step, seconds, cited_run)
        for task, step, seconds in (
            ("release:prepare", "Prepare prerelease", 5607),
            ("release:sign", "Sign prerelease", 12),
            ("release:finalise", "Finalise prerelease", 520),
        )
    )


class TestEstimateReleaseTask:
    @pytest.fixture
    def transport(self, monkeypatch, tmp_path):
        monkeypatch.setattr(measure_module, "REPO_ROOT", tmp_path)
        transport = RecordedTransport()
        monkeypatch.setattr(
            ci_timing_wiring, "live_transport", lambda: transport
        )
        return transport

    @pytest.fixture
    def copies(self, tmp_path):
        root = tmp_path / "copies"
        saved_fixture_copy("main", root)
        return root

    @pytest.fixture
    def allowances(self, tmp_path):
        path = tmp_path / "allowances.toml"
        path.write_text(_release_allowances())
        return path

    def _estimate(
        self,
        copies,
        allowances,
        *,
        run=(MAIN_FIXTURE_RUN,),
        workflow=MAIN_FIXTURE_WORKFLOW,
    ):
        estimate_release_task(
            Context(),
            run=list(run),
            workflow=str(workflow),
            allowances=str(allowances),
            offline=True,
            copies=str(copies),
        )

    def _refusal(self, copies, allowances, **arguments):
        with pytest.raises(Exit) as refusal:
            self._estimate(copies, allowances, **arguments)
        assert refusal.value.code == 1
        return str(refusal.value)

    def _workflow(self, tmp_path, text):
        path = tmp_path / "workflow.yml"
        path.write_text(text)
        return path

    def test_offline_it_prints_the_estimate(
        self, transport, copies, allowances, capsys
    ):
        self._estimate(copies, allowances)

        lines = capsys.readouterr().out.splitlines()
        assert lines[0].startswith(
            f"Release estimate for {MAIN_FIXTURE_WORKFLOW}: "
        )
        assert "INCOMPLETE" not in lines[0]
        assert "  release (counted)" in lines
        assert (
            "    Prepare post-stable prerelease: 93.5 min (5607 s); median "
            'of 1 time of the prerelease job\'s "Prepare prerelease"'
        ) in lines
        assert f"  {MAIN_FIXTURE_RUN}: not qualifying, final; its " in (
            "\n".join(lines)
        )
        assert lines[-1].startswith("Left out: job setup")

    def test_it_makes_no_request(self, transport, copies, allowances, capsys):
        self._estimate(copies, allowances)

        assert capsys.readouterr().err == "API requests: 0\n"
        assert transport.requests == []

    def test_it_reads_cited_runs_from_the_same_copies_root(
        self, transport, copies, allowances, capsys
    ):
        self._estimate(copies, allowances)

        out = capsys.readouterr().out
        assert (
            "    Prepare stable release: 93.5 min (5607 s); allowance: the "
            "matching prerelease step does the same work; cited: "
            f'{MAIN_FIXTURE_RUN} "Create prerelease" / "Prepare prerelease", '
            "5607 s; re-read 5607 s, holds"
        ) in out
        assert "Incomplete: none" in out

    def test_no_run_refuses_naming_the_option(
        self, transport, copies, allowances
    ):
        refusal = self._refusal(copies, allowances, run=())

        assert refusal == (
            "no run is named; name at least one run with "
            "--run <run-id>[/<attempt>]"
        )

    def test_an_unreadable_run_refuses(self, transport, copies, allowances):
        refusal = self._refusal(copies, allowances, run=("8/1",))

        assert "run 8" in refusal

    def test_an_unreadable_cited_run_lists_its_allowance_as_unavailable(
        self, transport, copies, tmp_path, capsys
    ):
        allowances = tmp_path / "unavailable.toml"
        allowances.write_text(_release_allowances(cited_run="8/1"))

        self._estimate(copies, allowances)

        out = capsys.readouterr().out
        assert out.startswith(
            f"Release estimate for {MAIN_FIXTURE_WORKFLOW}: INCOMPLETE"
        )
        assert "the cited run is unavailable: " in out
        assert f"preserve the copy under {copies} again" in out

    def test_a_malformed_allowances_file_refuses_naming_the_entry(
        self, transport, copies, tmp_path
    ):
        allowances = tmp_path / "malformed.toml"
        allowances.write_text(
            'format_version = 1\n\n[[allowance]]\ntasks = ["release:sign"]\n'
            'seconds = "12"\nsecond = "12"\n'
        )

        refusal = self._refusal(copies, allowances)

        assert 'allowance 1 (tasks = ["release:sign"])' in refusal

    @pytest.mark.parametrize(
        ("workflow", "refused"),
        [
            (
                "on: push\njobs:\n  prerelease:\n    runs-on: macos-latest\n",
                "no 'approve-release' job",
            ),
            (
                "on: push\njobs:\n  approve-release:\n"
                "    runs-on: ubuntu-latest\n  release:\n"
                "    runs-on: macos-latest\n    needs: approve-release\n",
                "no 'prerelease' job",
            ),
        ],
    )
    def test_a_workflow_without_a_release_path_or_prerelease_job_refuses(
        self, transport, copies, allowances, tmp_path, workflow, refused
    ):
        path = self._workflow(tmp_path, workflow)

        assert refused in self._refusal(copies, allowances, workflow=path)

    @pytest.mark.parametrize(
        ("text", "fault"),
        [
            ("jobs: [unclosed\n", "is not YAML"),
            ("", "is not a workflow"),
            ("- a list\n", "is not a workflow"),
        ],
    )
    def test_a_workflow_file_that_is_not_a_workflow_refuses(
        self, transport, copies, allowances, tmp_path, text, fault
    ):
        path = self._workflow(tmp_path, text)

        refusal = self._refusal(copies, allowances, workflow=path)

        assert refusal.startswith(f"{path} {fault}")

    @pytest.mark.parametrize("kind", ["missing", "a directory"])
    def test_a_workflow_file_that_cannot_be_read_refuses(
        self, transport, copies, allowances, tmp_path, kind
    ):
        path = tmp_path / "workflows"
        if kind == "a directory":
            path.mkdir()

        refusal = self._refusal(copies, allowances, workflow=path)

        assert refusal.startswith(f"{path} cannot be read as a workflow: ")

    def test_an_incomplete_estimate_prints_and_exits_zero(
        self, transport, copies, tmp_path, capsys
    ):
        allowances = tmp_path / "none.toml"
        allowances.write_text("format_version = 1\n")

        self._estimate(copies, allowances)

        out = capsys.readouterr().out
        assert "INCOMPLETE" in out.splitlines()[0]
        assert "release-only, with no allowance" in out

    def test_the_workflow_and_allowances_default_to_the_committed_files(
        self, transport, copies, monkeypatch, tmp_path, capsys
    ):
        read = []

        def workflow_read(path):
            read.append(path)
            return Workflow.parse(MAIN_FIXTURE_WORKFLOW.read_text())

        def allowances_read(path):
            read.append(path)
            return ()

        monkeypatch.setattr(measure_module, "read_workflow_file", workflow_read)
        monkeypatch.setattr(
            measure_module, "load_release_step_allowances", allowances_read
        )

        estimate_release_task(
            Context(),
            run=[MAIN_FIXTURE_RUN],
            offline=True,
            copies=str(copies),
        )

        assert read == [
            tmp_path / ".github/workflows/main.yml",
            RELEASE_STEP_ALLOWANCES_FILE,
        ]
        assert capsys.readouterr().out.startswith(
            "Release estimate for .github/workflows/main.yml: "
        )

    def test_each_argument_has_help(self):
        assert set(estimate_release_task.help) == {
            "run",
            "workflow",
            "allowances",
            "offline",
            "copies",
            "signatures",
            "repository",
        }

    def test_the_run_help_takes_an_attempt_as_optional(self):
        assert estimate_release_task.help["run"].startswith(
            "A Main run to estimate from: <run-id>, or <run-id>/<attempt>. "
        )

    def test_a_bare_run_id_reads_its_latest_attempt(
        self, transport, copies, allowances, capsys
    ):
        self._estimate(
            copies, allowances, run=(MAIN_FIXTURE_RUN.partition("/")[0],)
        )

        assert f"  {MAIN_FIXTURE_RUN}: " in capsys.readouterr().out

    def test_the_default_paths_help_names_the_defaults(self):
        assert estimate_release_task.help["workflow"].endswith(
            f"(default {DEFAULT_RELEASE_WORKFLOW})."
        )
        assert estimate_release_task.help["allowances"].endswith(
            f"(default {RELEASE_STEP_ALLOWANCES_FILE.relative_to(REPO_ROOT)})."
        )
