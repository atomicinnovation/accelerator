from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar, Final, Protocol

from tasks.shared.ci_timing.baseline_inventory import TestReference


@dataclass(frozen=True, slots=True)
class CandidateTestFiles:
    paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DoesNotFit:
    reason: str


type LayoutAnswer = CandidateTestFiles | DoesNotFit


class TestLayout(Protocol):
    @property
    def name(self) -> str: ...

    def candidate_files(self, identity: str) -> LayoutAnswer: ...


@dataclass(frozen=True, slots=True)
class NoKnownLayout:
    pass


@dataclass(frozen=True, slots=True)
class LaneWithoutLayout:
    lane: str


@dataclass(frozen=True, slots=True)
class UnfitTestIdentity:
    layout: str
    lane: str
    reason: str


type TestFileLookup = CandidateTestFiles | LaneWithoutLayout | UnfitTestIdentity


@dataclass(frozen=True, slots=True)
class TestLayouts:
    __test__: ClassVar[bool] = False

    by_lane: Mapping[str, TestLayout | NoKnownLayout]

    def lookup(self, reference: TestReference) -> TestFileLookup:
        layout = self.by_lane.get(reference.leaf, NoKnownLayout())
        if isinstance(layout, NoKnownLayout):
            return LaneWithoutLayout(reference.leaf)
        answer = layout.candidate_files(reference.test.name)
        if isinstance(answer, DoesNotFit):
            return UnfitTestIdentity(layout.name, reference.leaf, answer.reason)
        return answer


@dataclass(frozen=True, slots=True)
class FileBeforeSeparator:
    name: str
    root: str
    separator: str

    def candidate_files(self, identity: str) -> LayoutAnswer:
        file, separator, _ = identity.partition(self.separator)
        if not separator:
            return DoesNotFit(f"it holds no {self.separator.strip()!r}")
        return CandidateTestFiles((f"{self.root}{file}",))


PYTEST: Final = FileBeforeSeparator("pytest", root="", separator="::")
VITEST: Final = FileBeforeSeparator(
    "Vitest", root="cli/visualiser/frontend/", separator=" > "
)

_PYTEST_LANES: Final = (
    "test:unit:tasks",
    "test:unit:vcs",
    "test:unit:frontend-licenses",
    "test:integration:dev",
    "test:integration:entrypoint",
    "test:integration:tasks",
    "test:integration:release-guard",
    "test:integration:skill-invocation",
    "test:integration:eval-fixtures",
    "test:integration:evals",
    "test:integration:hooks",
    "test:integration:research",
    "test:integration:conformance",
    "test:integration:deny",
    "test:integration:pup",
)
_LANES_WITH_NO_KNOWN_LAYOUT: Final = (
    "test:unit:cli",
    "test:unit:visualiser",
    "test:integration:visualiser",
    "test:unit:design-automation",
    "test:integration:design-automation",
    "test:integration:fixture-size",
    "test:integration:measure",
    "test:e2e:visualiser",
    "test:e2e:visualiser:docker",
)


def repository_test_layouts() -> TestLayouts:
    return TestLayouts(
        MappingProxyType(
            {
                **dict.fromkeys(_PYTEST_LANES, PYTEST),
                "test:unit:frontend": VITEST,
                **dict.fromkeys(_LANES_WITH_NO_KNOWN_LAYOUT, NoKnownLayout()),
            }
        )
    )
