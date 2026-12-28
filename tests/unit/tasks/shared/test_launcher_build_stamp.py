import json
import re
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks.shared import launcher_build_stamp
from tasks.shared.cargo_command import JOB_TOKEN_VARIABLES
from tasks.shared.launcher_build_stamp import (
    BuildWindow,
    LauncherVersionReport,
    build_timestamps_in,
    parse_build_timestamp,
    stamp_refusal_cause,
)
from tasks.shared.paths import REPO_ROOT

LAUNCHER_START_UP_VARIABLES = (
    "ACCELERATOR_PLUGIN_ROOT",
    "ACCELERATOR_LOG",
    "ACCELERATOR_RELEASE_BASE_URL",
    "ACCELERATOR_CACHE_TRUSTED_OWNERS",
)


def fake_launcher(directory: Path, body: str) -> Path:
    launcher = directory / "accelerator-darwin-arm64"
    launcher.write_text(f"#!/bin/sh\n{body}\n")
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR)
    return launcher


def reporting(directory: Path, built_line: str) -> Path:
    return fake_launcher(
        directory,
        "printf 'accelerator 1.21.0-pre.4\\n"
        "commit: c33c2e1654faac2007faa0d2c430124c2de24c90\\n"
        f"{built_line}"
        "target: aarch64-apple-darwin\\n'",
    )


class TestParseBuildTimestamp:
    @pytest.mark.parametrize(
        ("text", "instant"),
        [
            (
                "2026-12-26T19:30:21Z",
                datetime(2026, 12, 26, 19, 30, 21, tzinfo=UTC),
            ),
            (
                "2026-12-26T19:30:21.5Z",
                datetime(2026, 12, 26, 19, 30, 21, 500000, tzinfo=UTC),
            ),
            (
                "2026-12-26T19:30:21.123456Z",
                datetime(2026, 12, 26, 19, 30, 21, 123456, tzinfo=UTC),
            ),
            (
                "2026-12-26T19:30:21.1234567Z",
                datetime(2026, 12, 26, 19, 30, 21, 123456, tzinfo=UTC),
            ),
            (
                "2026-12-26T19:30:21.123456789Z",
                datetime(2026, 12, 26, 19, 30, 21, 123456, tzinfo=UTC),
            ),
        ],
        ids=["whole-second", "1-digit", "6-digit", "7-digit", "9-digit"],
    )
    def test_reads_a_stamp_to_its_utc_instant(self, text, instant):
        assert parse_build_timestamp(text) == instant

    @pytest.mark.parametrize(
        "text",
        [
            "2026-13-45T99:00:00Z",
            "0000-00-00T00:00:00Z",
            "2026-12-26T19:30:21+00:00",
            "2026-12-26T19:30:21.1234567890Z",
        ],
        ids=["invalid-calendar", "zero", "offset", "ten-digit-fraction"],
    )
    def test_is_none_for_text_that_is_no_build_timestamp(self, text):
        assert parse_build_timestamp(text) is None


class TestBuildTimestampsIn:
    def test_finds_a_stamp_packed_between_other_bytes(self):
        contents = b"\x00c90" + b"2026-12-26T19:30:21.5Z" + b"x86_64\x00"

        assert build_timestamps_in(contents) == [
            datetime(2026, 12, 26, 19, 30, 21, 500000, tzinfo=UTC)
        ]

    def test_finds_a_stamp_preceded_by_a_digit(self):
        assert build_timestamps_in(b"92026-12-26T19:30:21Z") == [
            datetime(2026, 12, 26, 19, 30, 21, tzinfo=UTC)
        ]

    def test_skips_a_match_that_is_no_calendar_instant(self):
        contents = b"2026-13-45T99:00:00Z\x002026-12-26T19:30:21Z"

        assert build_timestamps_in(contents) == [
            datetime(2026, 12, 26, 19, 30, 21, tzinfo=UTC)
        ]


COMMITTED = datetime(2026, 12, 26, 19, 0, 0, tzinfo=UTC)
NOW = datetime(2026, 12, 26, 20, 0, 0, tzinfo=UTC)
ONE_MICROSECOND = timedelta(microseconds=1)


class TestBuildWindow:
    def test_opens_five_minutes_before_the_commit_and_closes_five_after_now(
        self,
    ):
        window = BuildWindow.since_commit(COMMITTED, NOW)

        assert window.earliest == COMMITTED - timedelta(minutes=5)
        assert window.latest == NOW + timedelta(minutes=5)

    def test_admits_its_inclusive_edges(self):
        window = BuildWindow.since_commit(COMMITTED, NOW)

        assert window.admits(window.earliest)
        assert window.admits(window.latest)

    def test_admits_nothing_one_microsecond_outside_either_edge(self):
        window = BuildWindow.since_commit(COMMITTED, NOW)

        assert not window.admits(window.earliest - ONE_MICROSECOND)
        assert not window.admits(window.latest + ONE_MICROSECOND)

    @pytest.mark.parametrize(
        ("committed", "now"),
        [
            (COMMITTED.replace(tzinfo=None), NOW),
            (COMMITTED, NOW.replace(tzinfo=None)),
        ],
        ids=["naive-commit", "naive-now"],
    )
    def test_refuses_a_naive_bound(self, committed, now):
        with pytest.raises(ValueError, match="time zone"):
            BuildWindow.since_commit(committed, now)

    def test_names_both_bounds(self):
        window = BuildWindow.since_commit(COMMITTED, NOW)

        assert str(window) == (
            "between 2026-12-26T18:55:00Z and 2026-12-26T20:05:00Z"
        )


class TestStampRefusalCause:
    def test_no_stamp_points_to_the_build_profile(self):
        assert stamp_refusal_cause(None) == (
            "only a release-profile build without VERGEN_IDEMPOTENT or "
            "SOURCE_DATE_EPOCH is stamped with its build time"
        )

    def test_an_out_of_window_stamp_points_to_a_stale_build_or_skew(self):
        assert stamp_refusal_cause(COMMITTED) == (
            "the launcher is left from an earlier build, or the committer's "
            "clock runs ahead of the runner's"
        )


class TestLauncherVersionReport:
    def test_reads_the_built_value_of_the_rendered_report(self, tmp_path):
        launcher = reporting(tmp_path, "built:  2026-12-26T19:30:21Z\\n")

        report = LauncherVersionReport.read(launcher)

        assert report.built == "2026-12-26T19:30:21Z"

    def test_refuses_a_report_with_no_built_line(self, tmp_path):
        launcher = reporting(tmp_path, "")

        with pytest.raises(RuntimeError, match="no built line") as refusal:
            LauncherVersionReport.read(launcher)

        assert str(launcher) in str(refusal.value)
        assert "target: aarch64-apple-darwin" in str(refusal.value)

    def test_refuses_a_launcher_that_exits_non_zero(self, tmp_path):
        launcher = fake_launcher(tmp_path, "echo broken >&2; exit 3")

        with pytest.raises(RuntimeError, match="exited 3") as refusal:
            LauncherVersionReport.read(launcher)

        assert str(launcher) in str(refusal.value)
        assert "broken" in str(refusal.value)

    def test_refuses_a_launcher_that_outlives_the_timeout(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(
            launcher_build_stamp,
            "_VERSION_REPORT_TIMEOUT",
            timedelta(milliseconds=200),
        )
        launcher = fake_launcher(tmp_path, "echo started; exec sleep 30")

        with pytest.raises(RuntimeError, match="did not report") as refusal:
            LauncherVersionReport.read(launcher)

        assert str(launcher) in str(refusal.value)
        assert "started" in str(refusal.value)

    def test_runs_without_job_tokens_or_start_up_variables_in_its_own_cache(
        self, tmp_path, monkeypatch
    ):
        for variable in (*JOB_TOKEN_VARIABLES, *LAUNCHER_START_UP_VARIABLES):
            monkeypatch.setenv(variable, "inherited")
        launcher = fake_launcher(
            tmp_path,
            "python3 -c 'import json, os; print(json.dumps("
            '{"environment": dict(os.environ), "cwd": os.getcwd()}'
            '))\' > "$(dirname "$0")/observed.json"\n'
            "printf 'accelerator 1.21.0-pre.4\\nbuilt:  unknown\\n'",
        )

        LauncherVersionReport.read(launcher)

        observed = json.loads((tmp_path / "observed.json").read_text())
        environment = observed["environment"]
        working_directory = Path(observed["cwd"]).resolve()
        assert not {
            *JOB_TOKEN_VARIABLES,
            *LAUNCHER_START_UP_VARIABLES,
        } & set(environment)
        assert Path(environment["ACCELERATOR_CACHE_DIR"]).resolve() == (
            working_directory
        )
        assert REPO_ROOT not in (working_directory, *working_directory.parents)

    def test_runs_without_the_jobs_oidc_or_any_other_secret_variable(
        self, tmp_path, monkeypatch
    ):
        secrets_bearing = (
            "ACTIONS_ID_TOKEN_REQUEST_URL",
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN",
            "ACTIONS_RUNTIME_TOKEN",
            "ACTIONS_RESULTS_URL",
            "ACCELERATOR_RELEASE_SECRET_KEY",
            "RELEASER_TOKEN",
            "AN_UNFORESEEN_SECRET",
        )
        for variable in secrets_bearing:
            monkeypatch.setenv(variable, "inherited")
        launcher = fake_launcher(
            tmp_path,
            "python3 -c 'import json, os; print(json.dumps("
            'dict(os.environ)))\' > "$(dirname "$0")/observed.json"\n'
            "printf 'accelerator 1.21.0-pre.4\\nbuilt:  unknown\\n'",
        )

        LauncherVersionReport.read(launcher)

        observed = json.loads((tmp_path / "observed.json").read_text())
        assert not set(secrets_bearing) & set(observed)


LAUNCHER_BUILD_METADATA = (
    REPO_ROOT / "cli/launcher/src/version/outbound/build_metadata.rs"
)
GREPPABLE_IS_OPAQUE_TO_THE_OPTIMISER = re.compile(
    r"fn greppable\([^)]*\)[^{]*\{[^}]*std::hint::black_box\(value\)"
)


@pytest.mark.parametrize("fact", ["VERGEN_GIT_SHA", "VERGEN_BUILD_TIMESTAMP"])
def test_the_launcher_keeps_each_fact_the_release_checks_grep_for_greppable(
    fact,
):
    source = LAUNCHER_BUILD_METADATA.read_text()

    assert f'greppable(option_env!("{fact}"))' in source
    assert GREPPABLE_IS_OPAQUE_TO_THE_OPTIMISER.search(source)
