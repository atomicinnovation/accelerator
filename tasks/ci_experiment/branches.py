import dataclasses
import re
from collections.abc import Mapping
from enum import StrEnum, unique
from typing import Any, Self

from .refusals import ChangeRequiredError

EXPERIMENT_BRANCH_ROOT = "ci-experiment/"
SLUG_PATTERN = "[a-z0-9]+(-[a-z0-9]+)*"
PUSH = "push"
CREATE = "create"

_SLUG = re.compile(SLUG_PATTERN)
_BRANCH = re.compile(
    re.escape(EXPERIMENT_BRANCH_ROOT)
    + r"(?P<slug>[^/]*)/(?P<arm>[^/]*)/(?P<attempt>-?[0-9]+)"
)


class InvalidSlugError(ChangeRequiredError):
    def __init__(self, slug: str) -> None:
        super().__init__(
            f"the slug {slug!r} does not match the pattern {SLUG_PATTERN}"
        )


class UnknownArmError(ChangeRequiredError):
    def __init__(self, arm: str) -> None:
        super().__init__(
            f"the arm {arm!r} is neither {Arm.BASELINE} nor {Arm.CANDIDATE}"
        )


class InvalidAttemptError(ChangeRequiredError):
    def __init__(self, attempt: int) -> None:
        super().__init__(f"the attempt {attempt} is below 1")


class NotAnExperimentBranchError(ChangeRequiredError):
    def __init__(self, name: str) -> None:
        super().__init__(
            f"{name!r} is not {EXPERIMENT_BRANCH_ROOT}<slug>/<arm>/<attempt>"
        )


@unique
class Arm(StrEnum):
    BASELINE = "baseline"
    CANDIDATE = "candidate"

    @classmethod
    def named(cls, name: str) -> Self:
        try:
            return cls(name)
        except ValueError:
            raise UnknownArmError(name) from None


@dataclasses.dataclass(frozen=True)
class ExperimentBranch:
    slug: str
    arm: Arm
    attempt: int

    def __post_init__(self) -> None:
        if not _SLUG.fullmatch(self.slug):
            raise InvalidSlugError(self.slug)
        if self.attempt < 1:
            raise InvalidAttemptError(self.attempt)

    @classmethod
    def parse(cls, name: str) -> Self:
        parts = _BRANCH.fullmatch(name)
        if parts is None:
            raise NotAnExperimentBranchError(name)
        return cls(
            parts["slug"], Arm.named(parts["arm"]), int(parts["attempt"])
        )

    @property
    def name(self) -> str:
        return f"{EXPERIMENT_BRANCH_ROOT}{self.slug}/{self.arm}/{self.attempt}"


def events_of(triggers: object) -> Mapping[str, object]:
    if isinstance(triggers, str):
        return {triggers: None}
    if isinstance(triggers, list):
        return dict.fromkeys(map(str, triggers))
    if isinstance(triggers, Mapping):
        return {str(event): filters for event, filters in triggers.items()}
    return {}


def ref_patterns(filters: Mapping[str, Any], key: str) -> tuple[str, ...]:
    patterns = filters.get(key) or ()
    if isinstance(patterns, str):
        return (patterns,)
    return tuple(map(str, patterns))


def branch_patterns(filters: object) -> tuple[str, ...]:
    if not isinstance(filters, Mapping):
        return ()
    return (
        *ref_patterns(filters, "branches"),
        *ref_patterns(filters, "branches-ignore"),
    )


def run_by_experiment_pushes(triggers: object) -> bool:
    events = events_of(triggers)
    if CREATE in events:
        return True
    if PUSH not in events:
        return False
    filters = events[PUSH]
    if not isinstance(filters, Mapping):
        return True
    if "branches" in filters:
        return any(
            _admits_an_experiment_branch(pattern)
            for pattern in ref_patterns(filters, "branches")
        )
    if "branches-ignore" in filters:
        ignored = ref_patterns(filters, "branches-ignore")
        return any(
            not any(pattern_matches(pattern, branch) for pattern in ignored)
            for branch in _EXPERIMENT_BRANCH_SHAPES
        )
    return "tags" not in filters and "tags-ignore" not in filters


def _admits_an_experiment_branch(pattern: str) -> bool:
    return pattern.startswith(EXPERIMENT_BRANCH_ROOT) or any(
        pattern_matches(pattern, branch) for branch in _EXPERIMENT_BRANCH_SHAPES
    )


def push_filter_admits(triggers: object, branch: str) -> bool:
    events = events_of(triggers)
    if PUSH not in events:
        return False
    filters = events[PUSH]
    if not isinstance(filters, Mapping):
        return True
    if "branches" in filters:
        return _admitted_by_ordered_patterns(
            ref_patterns(filters, "branches"), branch
        )
    if "branches-ignore" in filters:
        return not any(
            pattern_matches(pattern, branch)
            for pattern in ref_patterns(filters, "branches-ignore")
        )
    return "tags" not in filters and "tags-ignore" not in filters


def _admitted_by_ordered_patterns(
    patterns: tuple[str, ...], branch: str
) -> bool:
    admitted = False
    for pattern in patterns:
        if pattern.startswith("!"):
            if pattern_matches(pattern[1:], branch):
                admitted = False
        elif pattern_matches(pattern, branch):
            admitted = True
    return admitted


def pattern_matches(pattern: str, branch: str) -> bool:
    return re.fullmatch(_regex_of(pattern), branch) is not None


def _regex_of(pattern: str) -> str:
    regex = ""
    index = 0
    while index < len(pattern):
        character = pattern[index]
        if pattern.startswith("**", index):
            regex += ".*"
            index += 2
            continue
        if character == "*":
            regex += "[^/]*"
        elif character in "?+":
            regex += character
        elif character == "[":
            closing = pattern.find("]", index)
            if closing == -1:
                regex += re.escape(character)
            else:
                regex += pattern[index : closing + 1]
                index = closing
        else:
            regex += re.escape(character)
        index += 1
    return regex


_EXPERIMENT_BRANCH_SHAPES = (
    f"{EXPERIMENT_BRANCH_ROOT}any-name",
    *(
        f"{EXPERIMENT_BRANCH_ROOT}any-name/{arm}/{attempt}"
        for arm in Arm
        for attempt in (1, 10)
    ),
)
