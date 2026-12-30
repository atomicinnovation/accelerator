import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import ClassVar, Final, Protocol

from tasks.shared.baseline_coverage.commit_history import (
    CommitHistory,
    CommitTree,
)
from tasks.shared.baseline_coverage.workspace import (
    CrateDirectory,
    NotInTheWorkspace,
    TreeWorkspace,
    WorkspaceUnreadable,
)
from tasks.shared.ci_timing.baseline_inventory import CommitSha, TestReference
from tasks.shared.ci_timing.runner_reports import PLAYWRIGHT_TITLE_SEPARATOR
from tasks.shared.paths import FRONTEND, REPO_ROOT, SERVER

_FRONTEND: Final = f"{FRONTEND.relative_to(REPO_ROOT).as_posix()}/"
_VISUALISER_SERVER: Final = SERVER.relative_to(REPO_ROOT).as_posix()


@dataclass(frozen=True, slots=True)
class TestFile:
    __test__: ClassVar[bool] = False

    path: str


@dataclass(frozen=True, slots=True)
class DoesNotFit:
    reason: str


@dataclass(frozen=True, slots=True)
class CannotLocate:
    reason: str


type LayoutAnswer = TestFile | DoesNotFit | CannotLocate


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


@dataclass(frozen=True, slots=True)
class TestFileNotLocatable:
    __test__: ClassVar[bool] = False

    layout: str
    lane: str
    reason: str


type TestFileLookup = (
    TestFile | LaneWithoutLayout | UnfitTestIdentity | TestFileNotLocatable
)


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
        match answer:
            case DoesNotFit(reason=reason):
                return UnfitTestIdentity(layout.name, reference.leaf, reason)
            case CannotLocate(reason=reason):
                return TestFileNotLocatable(layout.name, reference.leaf, reason)
            case TestFile():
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


@dataclass(frozen=True, slots=True)
class CrateRoot:
    file: str
    module_directory: str

    def files_of(self, module: Sequence[str]) -> tuple[str, ...]:
        if not module:
            return (self.file,)
        path = "/".join((self.module_directory, *module))
        return (f"{path}.rs", f"{path}/mod.rs")


def _files_along(
    roots: Sequence[CrateRoot], modules: Sequence[str]
) -> tuple[str, ...]:
    return tuple(
        file
        for depth in range(len(modules) + 1)
        for root in roots
        for file in root.files_of(modules[:depth])
    )


@dataclass(frozen=True, slots=True)
class LibraryTarget:
    def roots(self, crate: str) -> tuple[CrateRoot, ...]:
        return (CrateRoot(f"{crate}/src/lib.rs", f"{crate}/src"),)


@dataclass(frozen=True, slots=True)
class BinaryTarget:
    binary: str

    def roots(self, crate: str) -> tuple[CrateRoot, ...]:
        binaries = f"{crate}/src/bin"
        return (
            CrateRoot(f"{crate}/src/main.rs", f"{crate}/src"),
            CrateRoot(f"{binaries}/{self.binary}.rs", binaries),
            CrateRoot(
                f"{binaries}/{self.binary}/main.rs", f"{binaries}/{self.binary}"
            ),
        )


@dataclass(frozen=True, slots=True)
class IntegrationTestTarget:
    test: str

    def roots(self, crate: str) -> tuple[CrateRoot, ...]:
        tests = f"{crate}/tests"
        return (
            CrateRoot(f"{tests}/{self.test}.rs", tests),
            CrateRoot(f"{tests}/{self.test}/main.rs", f"{tests}/{self.test}"),
        )


@dataclass(frozen=True, slots=True)
class RustTestPath:
    modules: tuple[str, ...]
    test: str

    @classmethod
    def parse(cls, text: str) -> RustTestPath:
        *modules, test = text.split("::")
        return cls(tuple(modules), test)

    def is_named_in(self, source: str) -> bool:
        return bool(re.search(rf"\b{re.escape(self.test)}\b", source))


type NextestTarget = LibraryTarget | BinaryTarget | IntegrationTestTarget


@dataclass(frozen=True, slots=True)
class NextestIdentity:
    package: str
    target: NextestTarget
    test_path: RustTestPath

    @classmethod
    def parse(cls, identity: str) -> NextestIdentity | DoesNotFit:
        binary, _, test_path = identity.partition(" ")
        if not binary or not test_path:
            return DoesNotFit("it names no binary and test")
        package, _, target_name = binary.partition("::")
        target = cls._target(target_name)
        if target is None:
            return DoesNotFit(
                f"{binary!r} is no library, binary or integration test"
            )
        return cls(package, target, RustTestPath.parse(test_path))

    @staticmethod
    def _target(name: str) -> NextestTarget | None:
        match name.split("/"):
            case [""]:
                return LibraryTarget()
            case [test]:
                return IntegrationTestTarget(test)
            case ["bin", binary]:
                return BinaryTarget(binary)
            case _:
                return None


@dataclass(frozen=True, slots=True)
class RememberedTree:
    tree: CommitTree
    _texts: dict[str, str | None] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    def holds(self, path: str) -> bool:
        return self.tree.holds(path)

    def text_of(self, path: str) -> str | None:
        if path not in self._texts:
            self._texts[path] = self.tree.text_of(path)
        return self._texts[path]


@dataclass(frozen=True, slots=True)
class ParentWorkspaces:
    history: CommitHistory
    _by_commit: dict[CommitSha, TreeWorkspace] = field(
        default_factory=dict, init=False, repr=False, compare=False
    )

    def before(self, commit: CommitSha) -> TreeWorkspace:
        if commit not in self._by_commit:
            self._by_commit[commit] = TreeWorkspace(
                RememberedTree(self.history.tree_before(commit))
            )
        return self._by_commit[commit]


@dataclass(frozen=True, slots=True)
class NextestModulePath:
    workspaces: ParentWorkspaces
    name: str = "nextest"

    def file_of(self, identity: str, commit: CommitSha) -> LayoutAnswer:
        parsed = NextestIdentity.parse(identity)
        if isinstance(parsed, DoesNotFit):
            return parsed
        workspace = self.workspaces.before(commit)
        lookup = workspace.directory_of(parsed.package)
        match lookup:
            case WorkspaceUnreadable(reason=reason):
                return CannotLocate(reason)
            case NotInTheWorkspace(package=package):
                return DoesNotFit(
                    f"{package} names no crate of the parent tree's "
                    f"cli/ workspace, so the recorded commit may be later than "
                    f"the one that renamed or removed the crate"
                )
            case CrateDirectory(path=crate):
                return _file_holding(
                    parsed.test_path, parsed.target.roots(crate), workspace.tree
                )


@dataclass(frozen=True, slots=True)
class LibtestIdentity:
    root_file: PurePosixPath
    test_path: RustTestPath

    @classmethod
    def parse(cls, identity: str) -> LibtestIdentity | DoesNotFit:
        root_file, _, test_path = identity.partition(" ")
        if not root_file or not test_path:
            return DoesNotFit("it names no root file and test")
        if not root_file.endswith(".rs"):
            return DoesNotFit(f"{root_file!r} is no Rust source file")
        return cls(PurePosixPath(root_file), RustTestPath.parse(test_path))

    def root(self, crate: str) -> CrateRoot:
        file = PurePosixPath(crate) / self.root_file
        return CrateRoot(str(file), str(file.parent))


@dataclass(frozen=True, slots=True)
class LibtestModulePath:
    workspaces: ParentWorkspaces
    crate: str
    name: str = "libtest"

    def file_of(self, identity: str, commit: CommitSha) -> LayoutAnswer:
        parsed = LibtestIdentity.parse(identity)
        if isinstance(parsed, DoesNotFit):
            return parsed
        return _file_holding(
            parsed.test_path,
            (parsed.root(self.crate),),
            self.workspaces.before(commit).tree,
        )


def _file_holding(
    test_path: RustTestPath, roots: Sequence[CrateRoot], tree: CommitTree
) -> LayoutAnswer:
    files = _files_along(_roots_to_search(roots, tree), test_path.modules)
    file = _deepest_held(files, tree)
    if file is None:
        return CannotLocate(f"the parent tree holds none of {', '.join(files)}")
    if not test_path.is_named_in(tree.text_of(file) or ""):
        return CannotLocate(
            f"{file}, the deepest of the test's files that the parent tree "
            f"holds, does not name {test_path.test}"
        )
    return TestFile(file)


def _roots_to_search(
    roots: Sequence[CrateRoot], tree: CommitTree
) -> Sequence[CrateRoot]:
    for root in reversed(roots):
        if tree.holds(root.file):
            return (root,)
    return roots


def _deepest_held(files: Sequence[str], tree: CommitTree) -> str | None:
    for file in reversed(files):
        if tree.holds(file):
            return file
    return None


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
_LIBTEST_LANES: Final = (
    "test:unit:visualiser",
    "test:integration:visualiser",
)
_LANES_WITH_NO_KNOWN_LAYOUT: Final = (
    "test:unit:design-automation",
    "test:integration:design-automation",
    "test:integration:fixture-size",
    "test:integration:measure",
)


def repository_test_layouts(history: CommitHistory) -> TestLayouts:
    workspaces = ParentWorkspaces(history)
    return TestLayouts(
        MappingProxyType(
            {
                **dict.fromkeys(_PYTEST_LANES, PYTEST),
                "test:unit:frontend": VITEST,
                **dict.fromkeys(_PLAYWRIGHT_LANES, PLAYWRIGHT),
                "test:unit:cli": NextestModulePath(workspaces),
                **dict.fromkeys(
                    _LIBTEST_LANES,
                    LibtestModulePath(workspaces, crate=_VISUALISER_SERVER),
                ),
                **dict.fromkeys(_LANES_WITH_NO_KNOWN_LAYOUT, NoKnownLayout()),
            }
        )
    )
