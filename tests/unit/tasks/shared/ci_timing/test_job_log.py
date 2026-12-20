"""Job logs read as stamped lines, each attributed to the step that ran it.

The step-attribution fixtures are trimmed excerpts of real job logs, each
beside its job's API entry trimmed to its id, name, times and steps:

- ``rejected-push``: job 137252798247 of run 45032281846, whose
  ``Finalise prerelease`` was rejected, from
  ``gh api --allow-escape-sequences
  repos/atomicinnovation/accelerator/actions/jobs/137252798247/logs``
  (lines 1 and 1276-1350) and ``gh api
  repos/atomicinnovation/accelerator/actions/runs/45032281846/jobs``;
- ``shared-second``: job 153718138102 (``Check architecture``) of run
  49881498629, from that run attempt's logs zip (lines 1, 290-322 and
  415-435) and its jobs page;
- ``composite-action``: job 149014168829 of run 48501144593, around its
  ``actions/attest-build-provenance`` step, from
  ``gh api --allow-escape-sequences
  repos/atomicinnovation/accelerator/actions/jobs/149014168829/logs``
  (lines 1, 1195-1254 and 1295-1328) and ``gh api
  repos/atomicinnovation/accelerator/actions/jobs/149014168829``.
"""

import json
from datetime import UTC, datetime

import pytest

from tasks.shared.build_measurement.timeline import StampedLine
from tasks.shared.ci_timing.job_log import (
    POST_STEP_OPENING,
    LoggedStep,
    lines_by_step,
    read_job_log,
)
from tasks.shared.paths import REPO_ROOT

FIXTURES = REPO_ROOT / "tests/unit/tasks/fixtures/ci-timing/step-attribution"
STARTED_AT = datetime(2026, 12, 16, 19, 13, 0, tzinfo=UTC)

INNER_ATTEST_HEADER = (
    "##[group]Run actions/attest@a1948c3f048ba23858d222213b7c278aabede763"
)
CREATE_TOKEN = (
    "actions/create-github-app-token@bcd2ba49218906704ab6c1aa796996da409d3eb1"
)
PRERELEASE_OPENINGS = {
    "Get releaser token": CREATE_TOKEN,
    "Checkout code": (
        "actions/checkout@9c091bb21b7c1c1d1991bb908d89e4e9dddfe3e0"
    ),
    "Install dependencies": (
        "jdx/mise-action@e6a8b3978addb5a52f2b4cd9d91eafa7f0ab959d"
    ),
    "Cache cargo build": (
        "Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4"
    ),
    "Download assembled runtime": (
        "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093"
    ),
    "Prepare prerelease": "mise run prerelease:prepare",
    "Sign prerelease": "mise run prerelease:sign",
    "Attest binary provenance": (
        "actions/attest-build-provenance@"
        "0f67c3f4856b2e3261c31976d6725780e5e4c373"
    ),
    "Refresh releaser token for the push": CREATE_TOKEN,
    "Finalise prerelease": "mise run prerelease:finalise",
}
ARCHITECTURE_OPENINGS = {
    **PRERELEASE_OPENINGS,
    "Route the rust toolchain into the cached mise data dir": (
        'echo "RUSTUP_HOME=$HOME/.local/share/mise/rustup" >> "$GITHUB_ENV"'
    ),
    "Run architecture check (self-provisions the nightly lane)": (
        "mise run pup:check"
    ),
    "Run cargo-pup behavioural regression": ("mise run test:integration:pup"),
    "Pin each named crate's public API": "mise run public-api:check",
}


def _ran(
    name: str, started_at: int, completed_at: int, opened_by: str | None
) -> LoggedStep:
    return LoggedStep(
        name=name,
        ran=True,
        started_at=started_at,
        completed_at=completed_at,
        opened_by=opened_by,
    )


def _instant(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp)


def _logged_steps(job: dict, openings: dict[str, str]) -> list[LoggedStep]:
    started = _instant(job["started_at"])

    def offset(stamp: str) -> int:
        return int((_instant(stamp) - started).total_seconds())

    def opening(name: str) -> str | None:
        if name.startswith("Post "):
            return POST_STEP_OPENING
        if name in openings:
            return f"##[group]Run {openings[name]}"
        return None

    return [
        LoggedStep(
            name=step["name"],
            ran=step["conclusion"] != "skipped",
            started_at=offset(step["started_at"]),
            completed_at=offset(step["completed_at"]),
            opened_by=opening(step["name"]),
        )
        for step in job["steps"]
    ]


def _attributed(
    fixture: str, openings: dict[str, str], **retimed: tuple[int, int]
) -> dict[str, list[str]]:
    job = json.loads((FIXTURES / f"{fixture}.job.json").read_text())
    steps = [
        (
            LoggedStep(
                step.name,
                step.ran,
                *retimed[step.name],
                step.opened_by,
            )
            if step.name in retimed
            else step
        )
        for step in _logged_steps(job, openings)
    ]
    lines = read_job_log(
        (FIXTURES / f"{fixture}.log").read_text(encoding="utf-8"),
        _instant(job["started_at"]),
    )
    return {
        each.step.name: [line.text for line in each.lines]
        for each in lines_by_step(lines, steps)
    }


class TestReadJobLog:
    def test_a_line_is_stamped_in_seconds_since_the_job_started(self):
        [line] = read_job_log(
            "﻿2026-12-16T19:13:00.5228489Z Current runner version\n",
            STARTED_AT,
        )

        assert line == StampedLine(at=0.5228489, text="Current runner version")

    def test_a_stamp_without_a_fraction_is_read(self):
        [line] = read_job_log("2026-12-16T19:14:02Z done\n", STARTED_AT)

        assert line == StampedLine(at=62.0, text="done")

    def test_an_unstamped_line_continues_the_line_before_it(self):
        lines = read_job_log(
            "2026-12-16T19:13:01.5Z   subject-path: a\n"
            "dist/release/manifest.json\n"
            "\n"
            "2026-12-16T19:13:02.25Z done\n",
            STARTED_AT,
        )

        assert lines == (
            StampedLine(at=1.5, text="  subject-path: a"),
            StampedLine(at=1.5, text="dist/release/manifest.json"),
            StampedLine(at=1.5, text=""),
            StampedLine(at=2.25, text="done"),
        )

    def test_a_byte_order_mark_opening_a_later_line_is_stripped(self):
        lines = read_job_log(
            "﻿2026-12-16T19:13:00Z first\n"
            "﻿2026-12-16T19:13:01.7050515Z         PASS [   0.006s]\n",
            STARTED_AT,
        )

        assert lines[1] == StampedLine(
            at=1.7050515, text="        PASS [   0.006s]"
        )

    def test_carriage_returns_inside_a_line_are_kept(self):
        [line] = read_job_log("2026-12-16T19:13:01Z a\rb\r\n", STARTED_AT)

        assert line.text == "a\rb"


class TestAFailingStepThenPostStepsSharingASecond:
    @pytest.fixture
    def attributed(self):
        return _attributed("rejected-push", PRERELEASE_OPENINGS)

    def test_the_failing_step_keeps_its_error_lines(self, attributed):
        finalise = attributed["Finalise prerelease"]

        assert " ! [rejected]            HEAD -> main (fetch first)" in finalise
        assert finalise[-1] == "##[error]Process completed with exit code 1."

    def test_a_skipped_step_receives_no_line(self, attributed):
        assert attributed["Post Cache cargo build"] == []

    def test_each_post_step_opens_at_its_own_opening_line(self, attributed):
        assert attributed["Post Refresh releaser token for the push"] == [
            "Post job cleanup.",
            "Token revoked",
        ]
        assert attributed["Post Checkout code"][0] == "Post job cleanup."
        assert attributed["Post Get releaser token"][:2] == [
            "Post job cleanup.",
            "Token expired, skipping token revocation",
        ]

    def test_lines_before_the_excerpt_window_stay_with_their_steps(
        self, attributed
    ):
        assert attributed["Set up job"] == ["Current runner version: '2.338.2'"]
        assert any(
            line.startswith(
                "##[end-action id=__actions_attest-build-provenance.attest"
            )
            for line in attributed["Attest binary provenance"]
        )


class TestAStepCompletingInTheSecondTheNextStarts:
    @pytest.fixture
    def attributed(self):
        return _attributed("shared-second", ARCHITECTURE_OPENINGS)

    def test_the_completing_step_keeps_its_last_line(self, attributed):
        assert attributed["Install dependencies"][-1] == "##[endgroup]"

    def test_the_next_step_takes_its_header_and_the_lines_after_it(
        self, attributed
    ):
        cache = attributed["Cache cargo build"]

        assert cache[0] == (
            "##[group]Run "
            "Swatinem/rust-cache@c19371144df3bb44fab255c43d04cbc2ab54d1c4"
        )
        assert cache[-1].startswith("Restored from cache key")

    def test_a_mise_step_takes_its_header_and_first_command_line(
        self, attributed
    ):
        check = attributed[
            "Run architecture check (self-provisions the nightly lane)"
        ]

        assert check[0] == "##[group]Run mise run pup:check"
        assert any("$ invoke deps.install-nightly" in line for line in check)


def test_a_step_with_no_lines_ending_in_the_same_second_is_passed_over():
    steps = [
        _ran("Install", 0, 5, "##[group]Run mise install"),
        _ran("Route", 5, 5, "##[group]Run echo route"),
        _ran("Build", 5, 9, "##[group]Run mise run build"),
    ]
    lines = (
        StampedLine(4.2, "##[group]Run mise install"),
        StampedLine(5.1, "installed"),
        StampedLine(5.6, "##[group]Run mise run build"),
        StampedLine(5.7, "built"),
    )

    attributed = {
        each.step.name: [line.text for line in each.lines]
        for each in lines_by_step(lines, steps)
    }

    assert attributed == {
        "Install": ["##[group]Run mise install", "installed"],
        "Route": [],
        "Build": ["##[group]Run mise run build", "built"],
    }


def test_a_line_after_a_steps_last_second_moves_to_the_next_step():
    steps = [
        _ran("Set up job", 0, 2, None),
        _ran("Build", 2, 9, "##[group]Run mise run build"),
        _ran("Complete job", 9, 10, None),
    ]
    lines = (
        StampedLine(0.1, "runner"),
        StampedLine(2.5, "##[group]Run mise run build"),
        StampedLine(9.0, "built"),
        StampedLine(10.2, "Cleaning up orphan processes"),
    )

    attributed = {
        each.step.name: [line.text for line in each.lines]
        for each in lines_by_step(lines, steps)
    }

    assert attributed == {
        "Set up job": ["runner"],
        "Build": ["##[group]Run mise run build", "built"],
        "Complete job": ["Cleaning up orphan processes"],
    }


class TestACompositeActionsInnerHeaders:
    def test_an_inner_header_stays_with_the_composite_step(self):
        attributed = _attributed("composite-action", PRERELEASE_OPENINGS)

        attest = attributed["Attest binary provenance"]
        assert attest[0].startswith(
            "##[group]Run actions/attest-build-provenance@"
        )
        assert INNER_ATTEST_HEADER in attest
        assert attributed["Refresh releaser token for the push"][0] == (
            f"##[group]Run {CREATE_TOKEN}"
        )

    def test_an_inner_header_in_the_next_steps_first_second_does_not_open_it(
        self,
    ):
        attest_starts = 5734
        attributed = _attributed(
            "composite-action",
            PRERELEASE_OPENINGS,
            **{
                "Attest binary provenance": (attest_starts, attest_starts),
                "Refresh releaser token for the push": (
                    attest_starts,
                    attest_starts + 5,
                ),
            },
        )

        assert INNER_ATTEST_HEADER in attributed["Attest binary provenance"]
