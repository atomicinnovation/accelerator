"""Scenarios played on the launcher cache lock through ACCELERATOR_LOCK_SEAM.

Tests describe a scenario as rules: an action on the lock path and the hook
run that triggers it. `LockSeam` writes the rules down, and this same module,
run as a program by the bootstrap with a hook index, plays them. Run that way
its own directory is on `sys.path`, not the repository root, so it imports only
the standard library.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any

POLL_START = 0


@dataclass(frozen=True)
class PollStart:
    poll: int


@dataclass(frozen=True)
class BeforeObservation:
    observation: int


@dataclass(frozen=True)
class PollsAfter:
    rule: Rule
    polls: int


@dataclass(frozen=True)
class Release:
    pass


@dataclass(frozen=True)
class MakeUnclaimed:
    pass


@dataclass(frozen=True)
class ClaimFor:
    pid: int


@dataclass(frozen=True)
class EmptyClaim:
    pass


Trigger = PollStart | BeforeObservation | PollsAfter
Action = Release | MakeUnclaimed | ClaimFor | EmptyClaim


@dataclass(frozen=True)
class Rule:
    action: Action
    at: Trigger
    must_fire: bool = True


class Scenario:
    def __init__(self, rules: list[Rule]) -> None:
        self.rules = rules

    def number_of(self, rule: Rule) -> int:
        return next(i for i, known in enumerate(self.rules) if known is rule)

    def encode(self) -> list[dict[str, Any]]:
        return [self._encode_rule(rule) for rule in self.rules]

    def _encode_rule(self, rule: Rule) -> dict[str, Any]:
        return {
            "action": _encode_action(rule.action),
            "at": self._encode_trigger(rule.at),
            "must_fire": rule.must_fire,
        }

    def _encode_trigger(self, trigger: Trigger) -> dict[str, Any]:
        match trigger:
            case PollStart(poll):
                return {"poll_start": poll}
            case BeforeObservation(observation):
                return {"before_observation": observation}
            case PollsAfter(rule, polls):
                return {"polls_after": self.number_of(rule), "polls": polls}

    @classmethod
    def decode(cls, encoded: list[dict[str, Any]]) -> Scenario:
        decoded: dict[int, Rule] = {}

        def rule_numbered(number: int) -> Rule:
            if number not in decoded:
                entry = encoded[number]
                decoded[number] = Rule(
                    _decode_action(entry["action"]),
                    trigger_from(entry["at"]),
                    entry["must_fire"],
                )
            return decoded[number]

        def trigger_from(entry: dict[str, Any]) -> Trigger:
            if "poll_start" in entry:
                return PollStart(entry["poll_start"])
            if "before_observation" in entry:
                return BeforeObservation(entry["before_observation"])
            return PollsAfter(
                rule_numbered(entry["polls_after"]), entry["polls"]
            )

        return cls([rule_numbered(n) for n in range(len(encoded))])


def _encode_action(action: Action) -> dict[str, Any]:
    match action:
        case Release():
            return {"release": True}
        case MakeUnclaimed():
            return {"make_unclaimed": True}
        case ClaimFor(pid):
            return {"claim_for": pid}
        case EmptyClaim():
            return {"empty_claim": True}


def _decode_action(entry: dict[str, Any]) -> Action:
    if "release" in entry:
        return Release()
    if "make_unclaimed" in entry:
        return MakeUnclaimed()
    if "claim_for" in entry:
        return ClaimFor(entry["claim_for"])
    return EmptyClaim()


def _perform(action: Action, lock: Path) -> None:
    pid_file = lock / "pid"
    match action:
        case Release():
            pid_file.unlink(missing_ok=True)
            lock.rmdir()
        case MakeUnclaimed():
            lock.mkdir()
            pid_file.write_text("")
        case ClaimFor(pid):
            pid_file.write_text(f"{pid}\n")
        case EmptyClaim():
            pid_file.write_text("")


class SeamRecord:
    """The files a scenario's hook runs leave in its state directory."""

    def __init__(self, state: Path) -> None:
        self.state = state
        self.scenario_file = state / "scenario.json"
        self.hooks_file = state / "hooks"
        self.fired_file = state / "fired"
        self.errors_file = state / "errors"
        self.started_file = state / "started"

    def hook_indices(self) -> list[int]:
        if not self.hooks_file.exists():
            return []
        return [int(line) for line in self.hooks_file.read_text().split()]

    def fired(self) -> dict[int, int]:
        if not self.fired_file.exists():
            return {}
        entries = [
            json.loads(line)
            for line in self.fired_file.read_text().splitlines()
        ]
        return {entry["rule"]: entry["poll"] for entry in entries}

    def errors(self) -> str:
        if not self.errors_file.exists():
            return ""
        return self.errors_file.read_text()

    def record_hook(self, index: int) -> None:
        with self.hooks_file.open("a") as hooks:
            hooks.write(f"{index}\n")

    def record_fired(self, number: int, poll: int) -> None:
        with self.fired_file.open("a") as fired:
            fired.write(json.dumps({"rule": number, "poll": poll}) + "\n")

    def record_error(self, error: str) -> None:
        with self.errors_file.open("a") as errors:
            errors.write(error)


def _triggered(
    trigger: Trigger,
    index: int,
    poll: int,
    scenario: Scenario,
    fired: dict[int, int],
) -> bool:
    match trigger:
        case PollStart(start):
            return index == POLL_START and poll == start
        case BeforeObservation(observation):
            return index == observation
        case PollsAfter(rule, polls):
            fired_in = fired.get(scenario.number_of(rule))
            return (
                index == POLL_START
                and fired_in is not None
                and poll == fired_in + polls
            )


def play_hook(record: SeamRecord, lock: Path, index: int) -> None:
    record.record_hook(index)
    poll = record.hook_indices().count(POLL_START)
    scenario = Scenario.decode(json.loads(record.scenario_file.read_text()))
    fired = record.fired()
    for number, rule in enumerate(scenario.rules):
        if number in fired:
            continue
        if _triggered(rule.at, index, poll, scenario, fired):
            _perform(rule.action, lock)
            record.record_fired(number, poll)
            fired[number] = poll


def main(argv: list[str]) -> int:
    record = SeamRecord(Path(os.environ["LOCK_SEAM_STATE"]))
    try:
        if argv[1] == "--self-check":
            record.started_file.write_text("")
        else:
            play_hook(record, Path(os.environ["LOCK_SEAM_LOCK"]), int(argv[1]))
    except Exception:  # noqa: BLE001
        record.record_error(traceback.format_exc())
    return 0


class LockSeam:
    def __init__(self, state: Path, lock: Path, rules: list[Rule]) -> None:
        state.mkdir(parents=True)
        self.lock = lock
        self.scenario = Scenario(rules)
        self.record = SeamRecord(state)
        self.record.scenario_file.write_text(json.dumps(self.scenario.encode()))
        self.stub = state / "lock-seam"
        self.stub.write_text(
            "#!/bin/sh\n"
            f"exec {shlex.quote(sys.executable)} -S "
            f'{shlex.quote(str(Path(__file__).resolve()))} "$@"\n'
        )
        self.stub.chmod(0o755)
        self._check_the_stub_starts()

    def _check_the_stub_starts(self) -> None:
        subprocess.run(
            [str(self.stub), "--self-check"],
            env={**os.environ, **self.env},
            check=False,
            timeout=30,
        )
        assert self.record.started_file.exists(), (
            f"the lock seam stub did not start: {self.describe()}"
        )

    @property
    def env(self) -> dict[str, str]:
        return {
            "ACCELERATOR_LOCK_SEAM": str(self.stub),
            "LOCK_SEAM_STATE": str(self.record.state),
            "LOCK_SEAM_LOCK": str(self.lock),
        }

    def hook_indices(self) -> list[int]:
        return self.record.hook_indices()

    def polls(self) -> int:
        return self.hook_indices().count(POLL_START)

    def reached_observation(self, observation: int) -> bool:
        return observation in self.hook_indices()

    def last_observation(self) -> int:
        return max(self.hook_indices(), default=POLL_START)

    def describe(self) -> str:
        fired = {
            repr(self.scenario.rules[number]): poll
            for number, poll in self.record.fired().items()
        }
        return (
            f"hooks={self.hook_indices()} fired={fired} "
            f"errors={self.record.errors()!r}"
        )

    def assert_played(self) -> None:
        assert not self.record.errors(), self.describe()
        fired = self.record.fired()
        unfired = [
            rule
            for number, rule in enumerate(self.scenario.rules)
            if rule.must_fire and number not in fired
        ]
        assert not unfired, (unfired, self.describe())


if __name__ == "__main__":
    sys.exit(main(sys.argv))
