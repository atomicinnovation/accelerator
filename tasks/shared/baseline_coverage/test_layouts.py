from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import ClassVar, Final, Protocol

from tasks.shared.ci_timing.baseline_inventory import CommitSha, TestReference
from tasks.shared.ci_timing.runner_reports import PLAYWRIGHT_TITLE_SEPARATOR

_FRONTEND: Final = "cli/visualiser/frontend/"


@dataclass(frozen=True, slots=True)
class TestFile:
    __test__: ClassVar[bool] = False

    path: str


@dataclass(frozen=True, slots=True)
class DoesNotFit:
    reason: str


type LayoutAnswer = TestFile | DoesNotFit


class TestLayout(Protocol):
    @property
    def name(self) -> str: ...

    def file_of(self, identity: str, commit: CommitSha) -> LayoutAnswer: ...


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


type TestFileLookup = TestFile | LaneWithoutLayout | UnfitTestIdentity


@dataclass(frozen=True, slots=True)
class TestLayouts:
    __test__: ClassVar[bool] = False

    by_lane: Mapping[str, TestLayout | NoKnownLayout]

    def lookup(
        self, reference: TestReference, commit: CommitSha
    ) -> TestFileLookup:
        layout = self.by_lane.get(reference.leaf, NoKnownLayout())
        if isinstance(layout, NoKnownLayout):
            return LaneWithoutLayout(reference.leaf)
        answer = layout.file_of(reference.test.name, commit)
        if isinstance(answer, DoesNotFit):
            return UnfitTestIdentity(layout.name, reference.leaf, answer.reason)
        return answer


@dataclass(frozen=True, slots=True)
class FileBeforeSeparator:
    name: str
    root: str
    separator: str

    def file_of(self, identity: str, commit: CommitSha) -> LayoutAnswer:
        file, separator, _ = identity.partition(self.separator)
        if not separator:
            return DoesNotFit(f"it holds no {self.separator.strip()!r}")
        return TestFile(f"{self.root}{file}")


@dataclass(frozen=True, slots=True)
class PlaywrightSpecFile:
    root: str
    name: str = "Playwright"

    def file_of(self, identity: str, commit: CommitSha) -> LayoutAnswer:
        match identity.split(PLAYWRIGHT_TITLE_SEPARATOR):
            case [_project, spec, _first_title, *_titles]:
                return TestFile(f"{self.root}{spec}")
            case _:
                return DoesNotFit("it names no project, spec and title")


PYTEST: Final = FileBeforeSeparator("pytest", root="", separator="::")
VITEST: Final = FileBeforeSeparator("Vitest", root=_FRONTEND, separator=" > ")
PLAYWRIGHT: Final = PlaywrightSpecFile(root=_FRONTEND)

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
_PLAYWRIGHT_LANES: Final = (
    "test:e2e:visualiser",
    "test:e2e:visualiser:docker",
)
_LANES_WITH_NO_KNOWN_LAYOUT: Final = (
    "test:unit:cli",
    "test:unit:visualiser",
    "test:integration:visualiser",
    "test:unit:design-automation",
    "test:integration:design-automation",
    "test:integration:fixture-size",
    "test:integration:measure",
)


def repository_test_layouts() -> TestLayouts:
    return TestLayouts(
        MappingProxyType(
            {
                **dict.fromkeys(_PYTEST_LANES, PYTEST),
                "test:unit:frontend": VITEST,
                **dict.fromkeys(_PLAYWRIGHT_LANES, PLAYWRIGHT),
                **dict.fromkeys(_LANES_WITH_NO_KNOWN_LAYOUT, NoKnownLayout()),
            }
        )
    )
