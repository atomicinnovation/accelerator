#!/usr/bin/env python3
"""Watch a GitHub pull request's checks until it can merge, and merge it.

Usage: watch_pr.py PR [--repo OWNER/NAME] [--merge] [--method METHOD]
       [--transient REGEX]... [--transient-log REGEX]... [--max-reruns N]
       [--hold-while-busy] [--interval SECONDS] [--timeout SECONDS]
       [--events PATH] [--subject ID] [--run RUN_DIR]
       [--ignore-prefix PREFIX]...

Prints one line per change of state and nothing else. A failed check is
rerun when it failed on infrastructure, when its name matches a
--transient pattern, or when its failed log matches a --transient-log
pattern, at most --max-reruns times. With --merge the head that passed is
merged; without it the watch ends when the pull request is ready.

Only the checks the base branch's protection and rulesets require block
the merge; a failure of any other check is reported once and does not
block. When the base requires no check at all, nothing waits for any
check. When the required set cannot be read, every check is treated as
required.

With --run, the watch reads the record of the item named by --subject at
each poll and again just before it merges or says that the pull request is
ready, and ends once that record no longer allows the merge. When the item
needs the user's approval, only the approved commit is merged. The record is
locked from that last reading until GitHub has answered, so a withdrawal comes
either before the reading or after the answer. The merge command holds the
lock too, also when the watch is stopped before GitHub has answered.

With --run, and when a check is required, the watches of a run take turns to
merge. A watch whose turn it is looks for pull requests of other items that
merged into the same base since this one's CI run was created, and ends when one
of them changed the same path. A merge that the branch already holds does not
count, and neither do paths under an --ignore-prefix.

Exit status: 0 merged or ready, 1 checks failing, 2 merge refused,
3 branch needs updating, 4 closed, 5 timed out, 6 changes requested,
7 the watch itself failed, 8 merge withheld by the item's record,
9 the head is not the approved commit, 10 stale: a merge since
the CI run changed the same files.
"""

import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager, nullcontext, suppress
from dataclasses import dataclass
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from urllib.parse import quote

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[2] / "orchestrate-work" / "scripts"),
)

from item_status import (
    ANOTHER_HEAD,
    STALE,
    approval_of,
    commit_to_merge,
    requires_approval,
    what_ends_the_watch,
)
from run_state import locked
from staleness import (
    ChangedPaths,
    PullRequest,
    RelatedMerge,
    changed_paths,
    merged_since,
    related_merges,
)

MERGED = 0
READY = 0
CHECKS_FAILED = 1
MERGE_REFUSED = 2
NEEDS_UPDATE = 3
CLOSED = 4
TIMED_OUT = 5
CHANGES_REQUESTED = 6
WATCH_ERROR = 7
WITHHELD = 8
NOT_THE_APPROVED_COMMIT = 9
STALE_RESULT = 10
TURN = "merge-turn"
PATIENCE_WITH_THE_RECORD = 10.0
SECONDS_TO_MERGE = 60.0
SECONDS_TO_ANSWER = 60.0
SECONDS_TO_DOWNLOAD = 300.0
UNKNOWN_TIME = "unknown-time"
WATCH_FAULTS = (
    OSError,
    subprocess.SubprocessError,
    ValueError,
    LookupError,
    TypeError,
)

PASSED = {"SUCCESS", "NEUTRAL", "SKIPPED"}
FAILED = {
    "FAILURE",
    "ERROR",
    "TIMED_OUT",
    "CANCELLED",
    "STARTUP_FAILURE",
    "ACTION_REQUIRED",
}
INFRASTRUCTURE_FAILURES = {"TIMED_OUT", "CANCELLED", "STARTUP_FAILURE"}
MERGEABLE = {"CLEAN", "HAS_HOOKS", "UNSTABLE"}
LINE_BREAKS = re.compile(r"[\t\r\n\v\f\x1c-\x1e\x85\u2028\u2029]+")
UNREQUIRED_ANSWERS = ("not protected", "not enabled")
BUSY_RUN_STATES = {"in_progress", "queued", "waiting", "pending", "requested"}
VIEW_FIELDS = (
    "state,mergeStateStatus,reviewDecision,headRefOid,baseRefName,"
    "statusCheckRollup"
)
MERGE_FIELDS = "mergedAt,mergeCommit,baseRefName,changedFiles"


class HostError(OSError):
    pass


def _time_of(text: str | None) -> datetime:
    time = datetime.fromisoformat(text) if text else None
    if time is None or time.year == 1:
        raise HostError("GitHub gave a check no time")
    return time


@dataclass(frozen=True)
class Check:
    name: str
    outcome: str
    conclusion: str
    run_id: int | None
    recorded_at: str | None

    @classmethod
    def from_rollup(cls, entry: dict) -> Check:
        if entry.get("__typename") == "StatusContext":
            state = entry.get("state", "")
            return cls(
                entry["context"],
                _outcome_of(state),
                state,
                None,
                entry.get("startedAt"),
            )
        conclusion = entry.get("conclusion") or ""
        if entry.get("status") != "COMPLETED":
            conclusion = ""
        run = re.search(r"/actions/runs/(\d+)", entry.get("detailsUrl") or "")
        return cls(
            entry["name"],
            _outcome_of(conclusion),
            conclusion,
            int(run.group(1)) if run else None,
            entry.get("startedAt"),
        )


def checks_of(pr: dict) -> list[Check]:
    return [Check.from_rollup(entry) for entry in pr["statusCheckRollup"]]


def _outcome_of(conclusion: str) -> str:
    if conclusion in PASSED:
        return "passed"
    if conclusion in FAILED:
        return "failed"
    return "pending"


def required_checks_from(
    protection: tuple[bool, str], rules: tuple[bool, str]
) -> set[str] | None:
    protection_read, protection_text = protection
    rules_read, rules_text = rules
    if not rules_read:
        return None
    required: set[str] = set()
    if protection_read:
        body = json.loads(protection_text)
        required |= set(body.get("contexts", []))
        required |= {check["context"] for check in body.get("checks", [])}
    elif not any(a in protection_text.lower() for a in UNREQUIRED_ANSWERS):
        return None
    for rule in json.loads(rules_text):
        if rule.get("type") == "required_status_checks":
            parameters = rule.get("parameters", {})
            required |= {
                check["context"]
                for check in parameters.get("required_status_checks", [])
            }
    return required


def _run(
    command: list[str], timeout: float = SECONDS_TO_ANSWER
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise HostError(str(error)) from error


def _answer_to(command: list[str]) -> object:
    result = _run(command)
    if result.returncode:
        raise HostError(result.stderr.strip() or "gh gave no reason")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise HostError(f"gh gave no JSON: {error}") from error


class GitHub:
    def __init__(self, repo: str | None) -> None:
        self.repo_arguments = ["--repo", repo] if repo else []
        self.repo_path = f"repos/{repo}" if repo else "repos/{owner}/{repo}"

    def _api(self, path: str) -> tuple[bool, str]:
        try:
            result = _run(["gh", "api", f"{self.repo_path}/{path}"])
        except HostError as error:
            return False, str(error)
        if result.returncode == 0:
            return True, result.stdout
        return False, f"{result.stderr} {result.stdout}"

    def required_checks(self, base: str) -> set[str] | None:
        branch = quote(base, safe="")
        return required_checks_from(
            self._api(f"branches/{branch}/protection/required_status_checks"),
            self._api(f"rules/branches/{branch}"),
        )

    def view(self, pr: str) -> dict:
        return self._view(pr, VIEW_FIELDS)

    def pull_request(self, number: str) -> PullRequest:
        answer = self._view(number, MERGE_FIELDS)
        merged_at = answer["mergedAt"]
        merge_commit = answer["mergeCommit"]
        return PullRequest(
            number,
            answer["baseRefName"],
            datetime.fromisoformat(merged_at) if merged_at else None,
            answer["changedFiles"],
            merge_commit["oid"] if merge_commit else None,
        )

    def _view(self, pr: str, fields: str) -> dict:
        return _answer_to(
            ["gh", "pr", "view", pr, "--json", fields, *self.repo_arguments]
        )

    def changed_files(self, number: str) -> list[dict]:
        files = f"{self.repo_path}/pulls/{number}/files?per_page=100"
        pages = _answer_to(["gh", "api", "--paginate", "--slurp", files])
        return [file for page in pages for file in page]

    def run_created_at(self, run_id: int) -> str:
        run = f"{self.repo_path}/actions/runs/{run_id}"
        return _answer_to(["gh", "api", run])["created_at"]

    def holds(self, head: str, commit: str) -> bool:
        comparison = f"{self.repo_path}/compare/{commit}...{head}?per_page=1"
        return _answer_to(["gh", "api", comparison])["behind_by"] == 0

    def rerun(self, run_id: int) -> None:
        _run(
            [
                *("gh", "run", "rerun", str(run_id), "--failed"),
                *self.repo_arguments,
            ]
        )

    def failed_log(self, run_id: int) -> str:
        return _run(
            [
                *("gh", "run", "view", str(run_id), "--log-failed"),
                *self.repo_arguments,
            ],
            timeout=SECONDS_TO_DOWNLOAD,
        ).stdout

    def base_busy(self, base: str) -> bool:
        runs = _answer_to(
            [
                *("gh", "run", "list", "--branch", base),
                *("--limit", "20", "--json", "status"),
                *self.repo_arguments,
            ]
        )
        return any(run["status"] in BUSY_RUN_STATES for run in runs)

    def merge(
        self, pr: str, method: str, head: str, lock: int | None
    ) -> tuple[bool, str]:
        result = subprocess.run(
            [
                "gh",
                "pr",
                "merge",
                pr,
                f"--{method}",
                "--match-head-commit",
                head,
                *self.repo_arguments,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=SECONDS_TO_MERGE,
            pass_fds=[] if lock is None else [lock],
        )
        return result.returncode == 0, result.stderr.strip()


class SystemClock:
    @staticmethod
    def monotonic() -> float:
        return time.monotonic()

    @staticmethod
    def sleep(seconds: float) -> None:
        time.sleep(seconds)


def derived_utc_time() -> str:
    try:
        derived = subprocess.run(
            ["accelerator", "corpus", "metadata", "derive"],
            capture_output=True,
            text=True,
            check=True,
            timeout=SECONDS_TO_ANSWER,
        ).stdout
    except OSError, subprocess.SubprocessError:
        return UNKNOWN_TIME
    for line in derived.splitlines():
        label, _, value = line.partition(": ")
        if label == "Current Date/Time (UTC)":
            return value.strip()
    return UNKNOWN_TIME


class Reporter:
    def __init__(
        self,
        pr: str,
        events: Path | None,
        subject: str,
        stamp: Callable[[], str],
    ) -> None:
        self.pr = pr
        self.events = events
        self.subject = subject
        self.stamp = stamp
        self.last = ""

    def say(self, text: str) -> None:
        line = LINE_BREAKS.sub(" ", text)
        if line == self.last:
            return
        self.last = line
        print(line, flush=True)
        if self.events:
            entry = f"PR #{self.pr} {line}"
            with self.events.open("a") as log:
                log.write(f"{self.stamp()}\t{self.subject}\t{entry}\n")


@dataclass(frozen=True)
class Permission:
    withheld_because: str | None = None
    approved_commit: str | None = None

    def allows(self, head: str) -> bool:
        return not self.withheld_because and self.approved_commit in {
            None,
            head,
        }


def permission_from(run_dir: Path, key: str, merging: bool) -> Permission:
    state = json.loads((run_dir / "state.json").read_text())
    settings = state["settings"]
    if merging and settings.get("merge_authority") is not True:
        return Permission("the run has no merge authority")
    item = state["items"][key]
    reason = what_ends_the_watch(key, item, settings)
    if reason:
        return Permission(reason)
    return Permission(approved_commit=commit_to_merge(key, item, settings))


def approved_commit_in(run_dir: Path, key: str) -> str | None:
    try:
        state = json.loads((run_dir / "state.json").read_text())
        item = state["items"][key]
        if not requires_approval(key, item, state["settings"]):
            return None
    except OSError, ValueError, LookupError:
        return None
    approval = approval_of(item)
    return approval["commit"] if approval else None


def other_pull_requests_in(run_dir: Path, key: str) -> list[str]:
    items = json.loads((run_dir / "state.json").read_text())["items"]
    return [
        str(int(item["pr"]))
        for other, item in items.items()
        if other != key and item.get("pr")
    ]


class MergeTurn:
    def __init__(self, run_dir: Path) -> None:
        self.file = run_dir / TURN
        self.held: int | None = None

    def take(self) -> bool:
        if self.held is not None:
            return True
        descriptor = os.open(self.file, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            return False
        self.held = descriptor
        return True

    def give_up(self) -> None:
        if self.held is not None:
            os.close(self.held)
            self.held = None


class Judgement(Enum):
    MERGEABLE = auto()


class Watch:
    def __init__(
        self,
        args: argparse.Namespace,
        github: GitHub,
        clock: SystemClock,
        reporter: Reporter,
    ) -> None:
        self.args = args
        self.github = github
        self.clock = clock
        self.reporter = reporter
        self.reruns: Counter[str] = Counter()
        self.merge_requested = False
        self.merge_unanswered = False
        self.turn = MergeTurn(args.run) if args.run else None
        self.required_by_base: dict[str, set[str] | None] = {}
        self.reported_optional_failures: list[str] = []

    def run(self) -> int:
        try:
            return self.watch()
        finally:
            self.give_up_the_turn()

    def give_up_the_turn(self) -> None:
        if self.turn:
            self.turn.give_up()

    def watch(self) -> int:
        deadline = self.clock.monotonic() + self.args.timeout
        while True:
            outcome = self.poll()
            if outcome is not None:
                return outcome
            if self.clock.monotonic() >= deadline:
                self.reporter.say(f"timed out with {self.reporter.last}")
                return TIMED_OUT
            self.clock.sleep(self.args.interval)

    def poll(self) -> int | Judgement | None:
        try:
            pr = self.github.view(self.args.pr)
        except OSError as error:
            self.reporter.say(f"GitHub unreachable: {error}")
            return None
        try:
            judgement = self.judge(pr)
            self.merge_unanswered = False
            if judgement is Judgement.MERGEABLE:
                judgement = self.merge_when_allowed(pr)
        except HostError as error:
            self.reporter.say(f"GitHub unreachable: {error}")
            judgement = None
        if not self.a_merge_may_be_happening:
            self.give_up_the_turn()
        return judgement

    @property
    def a_merge_may_be_happening(self) -> bool:
        return self.merge_requested or self.merge_unanswered

    def judge(self, pr: dict) -> int | Judgement | None:
        if pr["state"] == "MERGED":
            self.report_a_merge_of_another_commit(pr["headRefOid"])
            self.reporter.say("merged")
            return MERGED
        if pr["state"] == "CLOSED":
            self.reporter.say("closed without merging")
            return CLOSED
        refusal = self.refusal_of(self.permission(), pr["headRefOid"])
        if refusal is not None:
            return refusal
        required = self.required_checks(pr["baseRefName"])
        checks = checks_of(pr)
        blocking = self.checks_that_block(pr)
        self.report_optional_failures(
            [c for c in checks if c not in blocking and c.outcome == "failed"]
        )
        failed = [check for check in blocking if check.outcome == "failed"]
        if failed:
            return self.handle_failures(failed)
        unreported = sorted(
            (required or set()) - {check.name for check in checks}
        )
        return self.handle_mergeability(pr, blocking, unreported)

    def report_a_merge_of_another_commit(self, head: str) -> None:
        if not self.args.run:
            return
        approved = approved_commit_in(self.args.run, self.args.subject)
        if approved not in {None, head}:
            self.reporter.say(
                f"somebody merged {head}, not the approved commit {approved}"
            )

    def permission(self) -> Permission:
        if self.merge_requested or not self.args.run:
            return Permission()
        return permission_from(
            self.args.run, self.args.subject, merging=self.args.merge
        )

    def refusal_of(self, permission: Permission, head: str) -> int | None:
        if permission.withheld_because:
            self.reporter.say(f"merge withheld: {permission.withheld_because}")
            return WITHHELD
        if permission.approved_commit not in {None, head}:
            self.reporter.say(
                ANOTHER_HEAD.format(head, permission.approved_commit)
            )
            return NOT_THE_APPROVED_COMMIT
        return None

    def required_checks(self, base: str) -> set[str] | None:
        if base not in self.required_by_base:
            required = self.github.required_checks(base)
            if required is None:
                self.reporter.say(
                    "required checks unknown: treating every check as required"
                )
            elif not required:
                self.reporter.say(
                    f"no checks required on {base}: not waiting for any check"
                )
            self.required_by_base[base] = required
        return self.required_by_base[base]

    def report_optional_failures(self, failures: list[Check]) -> None:
        names = sorted(check.name for check in failures)
        if names and names != self.reported_optional_failures:
            self.reporter.say(f"optional checks failing: {', '.join(names)}")
        self.reported_optional_failures = names

    def handle_failures(self, failed: list[Check]) -> int | None:
        hopeless = [check for check in failed if not self.rerunnable(check)]
        if hopeless:
            names = ", ".join(check.name for check in hopeless)
            self.reporter.say(f"checks failing: {names}")
            return CHECKS_FAILED
        rerun_ids = set()
        for check in failed:
            self.reruns[check.name] += 1
            if check.run_id not in rerun_ids:
                rerun_ids.add(check.run_id)
                self.github.rerun(check.run_id)
            self.reporter.say(
                f"rerunning {check.name} "
                f"({self.reruns[check.name]} of {self.args.max_reruns})"
            )
        return None

    def rerunnable(self, check: Check) -> bool:
        if check.run_id is None:
            return False
        if self.reruns[check.name] >= self.args.max_reruns:
            return False
        if check.conclusion in INFRASTRUCTURE_FAILURES:
            return True
        if any(re.search(p, check.name) for p in self.args.transient):
            return True
        if self.args.transient_log:
            log = self.github.failed_log(check.run_id)
            return any(re.search(p, log) for p in self.args.transient_log)
        return False

    def handle_mergeability(
        self, pr: dict, checks: list[Check], unreported: list[str]
    ) -> int | Judgement | None:
        merge_state = pr["mergeStateStatus"]
        review = pr.get("reviewDecision") or ""
        if merge_state == "BEHIND":
            self.reporter.say("behind its base")
            return NEEDS_UPDATE
        if merge_state == "DIRTY":
            self.reporter.say("conflicts with its base")
            return NEEDS_UPDATE
        if review == "CHANGES_REQUESTED":
            self.reporter.say("changes requested")
            return CHANGES_REQUESTED
        pending = [check.name for check in checks if check.outcome == "pending"]
        if pending:
            self.reporter.say(f"checks pending: {', '.join(pending)}")
            return None
        if unreported:
            self.reporter.say(
                "waiting for required checks to report: "
                f"{', '.join(unreported)}"
            )
            return None
        if merge_state == "BLOCKED" and review == "REVIEW_REQUIRED":
            self.reporter.say("waiting for a required review")
            return None
        if merge_state not in MERGEABLE:
            self.reporter.say(f"waiting: merge state {merge_state.lower()}")
            return None
        return Judgement.MERGEABLE

    def merge_when_allowed(self, pr: dict) -> int | Judgement | None:
        if self.merge_requested:
            return None
        base = pr["baseRefName"]
        if (
            self.args.merge
            and self.args.hold_while_busy
            and self.github.base_busy(base)
        ):
            self.reporter.say(f"holding: {base} has runs in progress")
            return None
        if self.turn and self.checks_that_block(pr):
            return self.merge_in_turn(self.turn)
        return self.merge_or_report_ready(pr)

    def merge_in_turn(self, turn: MergeTurn) -> int | Judgement | None:
        if not turn.take():
            self.reporter.say("waiting for its turn to merge")
            return None
        others = other_pull_requests_in(self.args.run, self.args.subject)
        try:
            pr = self.github.view(self.args.pr)
            judgement = self.judge(pr)
            if judgement is not Judgement.MERGEABLE:
                return judgement
            stale = self.merges_that_make_it_stale(pr, others)
        except HostError as error:
            self.reporter.say(f"staleness not checked: {error}")
            return None
        if stale:
            self.reporter.say(STALE.format("; ".join(map(str, stale))))
            return STALE_RESULT
        return self.merge_or_report_ready(pr)

    def merge_or_report_ready(self, pr: dict) -> int | Judgement | None:
        try:
            with self.record_held_still() as lock:
                permission = self.permission()
                commit = permission.approved_commit or pr["headRefOid"]
                if self.args.merge and permission.allows(pr["headRefOid"]):
                    merged, message = self.github.merge(
                        self.args.pr, self.args.method, commit, lock
                    )
        except TimeoutError as held:
            self.reporter.say(f"waiting: {held}")
            return None
        except subprocess.TimeoutExpired:
            return self.after_a_merge_without_an_answer()
        refusal = self.refusal_of(permission, pr["headRefOid"])
        if refusal is not None:
            return refusal
        if not self.args.merge:
            self.reporter.say("ready to merge")
            return READY
        return self.after_merging(permission, commit, merged, message)

    def checks_that_block(self, pr: dict) -> list[Check]:
        required = self.required_checks(pr["baseRefName"])
        return [
            check
            for check in checks_of(pr)
            if required is None or check.name in required
        ]

    def merges_that_make_it_stale(
        self, pr: dict, others: list[str]
    ) -> list[RelatedMerge]:
        blocking = self.checks_that_block(pr)
        if not blocking:
            return []
        merges = [
            merge
            for merge in merged_since(
                self.tested_at(blocking),
                pr["baseRefName"],
                [self.github.pull_request(number) for number in others],
            )
            if not self.branch_holds(pr["headRefOid"], merge)
        ]
        if not merges:
            return []
        own = self.github.pull_request(self.args.pr)
        return related_merges(
            self.paths_of(own), merges, self.paths_of, self.args.ignore_prefix
        )

    def branch_holds(self, head: str, merge: PullRequest) -> bool:
        return merge.merge_commit is not None and self.github.holds(
            head, merge.merge_commit
        )

    def paths_of(self, pull_request: PullRequest) -> ChangedPaths:
        return changed_paths(
            self.github.changed_files(pull_request.number),
            pull_request.changed_files,
        )

    def tested_at(self, checks: list[Check]) -> datetime:
        runs = {check.run_id for check in checks if check.run_id}
        times = [self.github.run_created_at(run) for run in runs] + [
            check.recorded_at for check in checks if not check.run_id
        ]
        return min(_time_of(time) for time in times)

    def after_a_merge_without_an_answer(self) -> int | Judgement | None:
        state = "is still open"
        try:
            pr = self.github.view(self.args.pr)
        except OSError:
            state = "cannot be read"
        else:
            if pr["state"] != "OPEN":
                return self.judge(pr)
        self.merge_unanswered = True
        self.reporter.say(
            "GitHub did not answer the merge in time, and the pull request "
            f"{state}: it may still merge"
        )
        return None

    def record_held_still(self) -> AbstractContextManager[int | None]:
        if not self.args.run:
            return nullcontext()
        return locked(self.args.run, PATIENCE_WITH_THE_RECORD)

    def after_merging(
        self, permission: Permission, commit: str, merged: bool, message: str
    ) -> int | None:
        if merged:
            self.merge_requested = True
            self.reporter.say("merge requested")
            return None
        refusal = self.refusal_of(permission, self.present_head() or commit)
        if refusal is not None:
            return refusal
        reason = message.splitlines()[0] if message else "no reason given"
        self.reporter.say(f"merge refused: {reason}")
        return MERGE_REFUSED

    def present_head(self) -> str | None:
        try:
            return self.github.view(self.args.pr)["headRefOid"]
        except OSError, ValueError, LookupError:
            return None


def _pull_request_number(text: str) -> str:
    if not text.isdigit():
        raise argparse.ArgumentTypeError(f"not a pull request number: {text}")
    return text


def _path_prefix(text: str) -> str:
    if not text:
        raise argparse.ArgumentTypeError("an empty prefix ignores every path")
    return text


def _repository(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", text):
        raise argparse.ArgumentTypeError(f"not OWNER/NAME: {text}")
    return text


def parse_arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Watch and merge a PR.")
    parser.add_argument("pr", type=_pull_request_number)
    parser.add_argument("--repo", type=_repository)
    parser.add_argument("--merge", action="store_true")
    parser.add_argument(
        "--method", choices=("merge", "squash", "rebase"), default="merge"
    )
    parser.add_argument("--transient", action="append", default=[])
    parser.add_argument("--transient-log", action="append", default=[])
    parser.add_argument("--max-reruns", type=int, default=2)
    parser.add_argument("--hold-while-busy", action="store_true")
    parser.add_argument("--interval", type=float, default=60)
    parser.add_argument("--timeout", type=float, default=6 * 60 * 60)
    parser.add_argument("--events", type=Path)
    parser.add_argument("--subject", default="run")
    parser.add_argument("--run", type=Path)
    parser.add_argument(
        "--ignore-prefix", type=_path_prefix, action="append", default=[]
    )
    return parser.parse_args(argv)


def main(
    argv: Sequence[str] | None = None,
    github: GitHub | None = None,
    clock: SystemClock | None = None,
    stamp: Callable[[], str] = derived_utc_time,
) -> int:
    args = parse_arguments(argv)
    reporter = Reporter(args.pr, args.events, args.subject, stamp)
    try:
        return Watch(
            args,
            github or GitHub(args.repo),
            clock or SystemClock(),
            reporter,
        ).run()
    except WATCH_FAULTS as error:
        with suppress(*WATCH_FAULTS):
            reporter.say(f"watch error: {error}")
        return WATCH_ERROR


if __name__ == "__main__":
    sys.exit(main())
