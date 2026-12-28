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

FAILED_ATTEMPT = 0


@dataclass(frozen=True)
class AfterFailedAttempt:
    attempt: int


@dataclass(frozen=True)
class BeforeObservation:
    observation: int


@dataclass(frozen=True)
class AttemptsAfter:
    rule: Rule
    attempts: int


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


Trigger = AfterFailedAttempt | BeforeObservation | AttemptsAfter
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
        for number, known in enumerate(self.rules):
            if known is rule:
                return number
        raise ValueError(f"{rule!r} is not a rule of this scenario")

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
            case AfterFailedAttempt(attempt):
                return {"after_failed_attempt": attempt}
            case BeforeObservation(observation):
                return {"before_observation": observation}
            case AttemptsAfter(rule, attempts):
                return {
                    "attempts_after": self.number_of(rule),
                    "attempts": attempts,
                }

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
            match entry:
                case {"after_failed_attempt": attempt}:
                    return AfterFailedAttempt(attempt)
                case {"before_observation": observation}:
                    return BeforeObservation(observation)
                case {"attempts_after": number, "attempts": attempts}:
                    return AttemptsAfter(rule_numbered(number), attempts)
                case _:
                    raise ValueError(f"unknown lock seam trigger: {entry!r}")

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
    match entry:
        case {"release": True}:
            return Release()
        case {"make_unclaimed": True}:
            return MakeUnclaimed()
        case {"claim_for": pid}:
            return ClaimFor(pid)
        case {"empty_claim": True}:
            return EmptyClaim()
        case _:
            raise ValueError(f"unknown lock seam action: {entry!r}")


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
        return {entry["rule"]: entry["attempt"] for entry in entries}

    def errors(self) -> str:
        if not self.errors_file.exists():
            return ""
        return self.errors_file.read_text()

    def record_hook(self, index: int) -> None:
        with self.hooks_file.open("a") as hooks:
            hooks.write(f"{index}\n")

    def record_fired(self, number: int, attempt: int) -> None:
        with self.fired_file.open("a") as fired:
            fired.write(json.dumps({"rule": number, "attempt": attempt}) + "\n")

    def record_error(self, error: str) -> None:
        with self.errors_file.open("a") as errors:
            errors.write(error)


def _triggered(
    trigger: Trigger,
    index: int,
    attempt: int,
    scenario: Scenario,
    fired: dict[int, int],
) -> bool:
    match trigger:
        case AfterFailedAttempt(target):
            return index == FAILED_ATTEMPT and attempt == target
        case BeforeObservation(observation):
            return index == observation
        case AttemptsAfter(rule, attempts):
            fired_in = fired.get(scenario.number_of(rule))
            return (
                index == FAILED_ATTEMPT
                and fired_in is not None
                and attempt == fired_in + attempts
            )


def play_hook(record: SeamRecord, lock: Path, index: int) -> None:
    record.record_hook(index)
    attempt = record.hook_indices().count(FAILED_ATTEMPT)
    scenario = Scenario.decode(json.loads(record.scenario_file.read_text()))
    fired = record.fired()
    for number, rule in enumerate(scenario.rules):
        if number in fired:
            continue
        if _triggered(rule.at, index, attempt, scenario, fired):
            _perform(rule.action, lock)
            record.record_fired(number, attempt)
            fired[number] = attempt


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

    def failed_attempts(self) -> int:
        return self.hook_indices().count(FAILED_ATTEMPT)

    def reached_observation(self, observation: int) -> bool:
        return observation in self.hook_indices()

    def last_observation(self) -> int:
        return max(self.hook_indices(), default=FAILED_ATTEMPT)

    def describe(self) -> str:
        fired = {
            repr(self.scenario.rules[number]): attempt
            for number, attempt in self.record.fired().items()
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
