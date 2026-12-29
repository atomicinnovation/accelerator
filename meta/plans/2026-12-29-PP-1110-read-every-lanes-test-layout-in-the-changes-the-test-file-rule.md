---
type: "plan"
id: "2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule"
title: "Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan"
date: "2026-12-29T22:24:39+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:PP-1110"
parent: "work-item:PP-1110"
derived_from: ["codebase-research:2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes"]
relates_to: ["plan:2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"]
tags: ["build-system", "baseline-coverage", "measurement"]
revision: "d5d9c5b8047e903cf07b0ab7be3dafaa7148bbf3"
repository: "accelerator"
last_updated: "2026-12-29T23:05:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan

## Overview

The "changes the test file" rule in `measure:check-coverage` finds a
recorded reference's test file from its test id, but reads every lane other
than `test:unit:frontend` as pytest. This plan gives every lane in
`LANE_RUNNERS` an explicit test layout or an explicit "no known layout",
teaches the rule the Playwright and nextest layouts, and makes it refuse a
lane with no known layout, or an id that does not fit its lane's layout,
with a reason that says so.

The work is stacked on PR #370's bookmark `pp-1095-baseline-references`,
which adds the rule; it lands after that PR.

Two decisions are open with the user (how exactly a nextest record's file
is found, and whether the visualiser's `cargo test` lanes get a layout).
This plan follows the work item's reviewed defaults; the decisions and how
each answer would change the plan are raised in the work item's Open
Questions and with the user.

One departure from the work item is also raised with the user: its
Requirement 6 and the matching criterion count "a binary naming no
workspace crate" as an id that does not fit. A correct record whose
commit removed or renamed the crate also lands there, and "correct the
record" would be wrong advice, so this plan rejects that case as a test
file the checkout cannot locate, with a remedy naming the checkout. The
reason still contains the lane and names the package.

## Current State Analysis

- `test_file_of` (`tasks/shared/baseline_coverage/named_commits.py:25-42`)
  looks the leaf up in `_TEST_FILE_LAYOUTS`, which holds only
  `test:unit:frontend`, and otherwise partitions the id at `::` from the
  repository root.
- `_NamedCommitJudge.broken_rule` (`named_commits.py:205-245`) applies the
  rule last, to `FromRecord` named commits only, with one fixed reason
  naming one file.
- `CommitHistory` (`commit_history.py`) offers `has_commit`,
  `is_ancestor` and `changed_paths`; a moved file appears under both paths.
- `judge_coverage` (`coverage.py:105-139`) receives the history built by
  `live_history(root)` from the `--checkout` root
  (`tasks/measure.py:4768-4777`).
- `LANE_RUNNERS` (`tasks/shared/ci_timing/lanes.py:46-76`) lists every lane
  with the runner its ids come from.
- `cli_member_manifests` (`tasks/shared/paths.py:107-116`) already resolves
  the `cli/` workspace's member manifests.
- The research checked every id in the baseline inventory against the tree:
  the pytest, Vitest and Playwright files all exist under their roots, and
  the nextest derivation finds, for all 8,850 `test:unit:cli` ids, a module
  file defining the test function.

## Desired End State

- `tasks/shared/baseline_coverage/test_layouts.py` holds the lane-to-layout
  table, one decision per `LANE_RUNNERS` lane, and `TestLayouts`, which
  looks a reference up to the files that could hold its test.
- The judge receives one `TestLayouts` and knows nothing of Cargo; the
  checkout's workspace is read lazily, only when a nextest reference is
  looked up, and a problem with it affects only those records.
- A record is accepted when its commit changes any of its candidate test
  files; a rejection names them all, keeping PP-1095's wording for one.
- A record in a lane with no known layout, or absent from the table, is
  rejected by "changes the test file" with a reason containing "unknown
  test layout" and the lane.
- A record whose id does not fit its lane's layout is rejected with a
  reason containing "does not fit the <layout> layout" and the lane.
- `--removed` and `--renamed` arguments are judged exactly as today.
- `tasks/README.md` describes the rule's layouts in their own paragraph.
- `mise run` exits 0.

### Key Discoveries:

- The lane runner table is the right key set; guard tests keep the layout
  table equal to it and pin each lane's decision (`lanes.py:46-76`).
- A Playwright id is `[<project>] › <spec> › <titles>`, the spec relative
  to `cli/visualiser/frontend/` (`runner_reports.py:274-313`).
- A nextest id is `<binary> <test path>`; the binary is `<package>`,
  `<package>::bin/<name>` or `<package>::<name>`, and nextest also names
  `example/`, `bench/` and `proc-macro/` targets
  (`runner_reports.py:95-113`).
- Package names differ from directories (`accelerator` is
  `cli/launcher`).
- A crate root's child modules sit in the root's own directory; a non-root
  `a.rs` or `a/mod.rs` keeps its children in `a/`.

## What We're NOT Doing

- No layout for the visualiser's `cargo test` lanes, the TAP lanes or the
  single checks; they have no known layout.
- No reading of any tree at the record's commit: the nextest layout accepts
  any file on the test's module path, and the workspace's crates come from
  the checkout's working copy.
- No following of `[[bin]]`/`[[test]]` `path` settings or `#[path = …]`
  modules; a test whose file only those reach is rejected with the default
  layout's candidates.
- No handling of a crate whose directory moved after the record's commit;
  its record is rejected naming the new directory's files.
- No change to the `--removed` and `--renamed` arguments.
- No new rule name, and no new refusal of the whole check; every new
  outcome is a reason of "changes the test file" for one record.

## Implementation Approach

Each phase is red-green-refactor and leaves the rule honest and the suite
green, so each can merge alone:

1. Inject `TestLayouts` into the judge, make the table explicit, and
   refuse lanes with no known layout. Nextest and Playwright records move
   from a misleading refusal to an honest "unknown test layout".
2. Add the Playwright layout and the "does not fit" refusal.
3. Add the nextest layout, reading the checkout's workspace lazily.

The domain terms: a **test layout** turns a lane's test id into its
**candidate test files**, or says the id **does not fit** it. Looking a
reference up through `TestLayouts` gives candidate test files, an
**unknown test layout** (the lane has **no known layout**), an **unfit
test id**, or a test file the layout **cannot locate** in the checkout.

The shape every phase builds on:

```python
@dataclass(frozen=True, slots=True)
class CandidateTestFiles:
    paths: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DoesNotFit:
    reason: str


@dataclass(frozen=True, slots=True)
class CannotLocate:
    reason: str


type LayoutAnswer = CandidateTestFiles | DoesNotFit | CannotLocate


class TestLayout(Protocol):
    __test__: ClassVar[bool] = False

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


@dataclass(frozen=True, slots=True)
class TestFileNotLocatable:
    layout: str
    lane: str
    reason: str


type TestFileLookup = (
    CandidateTestFiles | LaneWithoutLayout | UnfitTestIdentity | TestFileNotLocatable
)


@dataclass(frozen=True, slots=True)
class TestLayouts:
    __test__: ClassVar[bool] = False

    by_lane: Mapping[str, TestLayout | NoKnownLayout]

    def lookup(self, reference: TestReference) -> TestFileLookup:
        match self.by_lane.get(reference.leaf, NoKnownLayout()):
            case NoKnownLayout():
                return LaneWithoutLayout(reference.leaf)
            case layout:
                match layout.candidate_files(reference.test.name):
                    case DoesNotFit(reason=reason):
                        return UnfitTestIdentity(
                            layout.name, reference.leaf, reason
                        )
                    case CannotLocate(reason=reason):
                        return TestFileNotLocatable(
                            layout.name, reference.leaf, reason
                        )
                    case files:
                        return files
```

`DoesNotFit` enters in Phase 2, with the first layout that can refuse an
id; `CannotLocate` in Phase 3, with the first layout that depends on the
checkout. An unfit id is the record's fault; a test file that cannot be
located is the checkout's.

## Phase 1: An explicit layout decision for every lane

### Overview

Inject `TestLayouts` into the judge, replace the pytest fallback with a
table covering every `LANE_RUNNERS` lane, and refuse a record whose lane
has no known layout.

### Changes Required:

#### 1. Lookup tests (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py`
(new)

Each test is written and seen failing before the code that passes it:

- `test_a_pytest_identity_names_its_file_from_the_repository_root`,
  parametrised over all 15 pytest lanes, with
  `tests/unit/test_a.py::test_a[a::b > c]` giving
  `CandidateTestFiles(("tests/unit/test_a.py",))`.
- `test_a_vitest_identity_names_its_file_under_the_frontend` —
  `src/a.test.ts > a suite > it::works` gives
  `("cli/visualiser/frontend/src/a.test.ts",)`.
- `test_a_lane_with_no_known_layout_has_an_unknown_test_layout`,
  parametrised over every lane Requirement 1 marks unknown plus, for this
  phase, `test:unit:cli`, `test:e2e:visualiser` and
  `test:e2e:visualiser:docker`.
- `test_a_lane_absent_from_the_table_has_an_unknown_test_layout` with
  `test:unit:no-such-lane`.
- `test_every_lane_runner_has_a_layout_decision` and
  `test_every_layout_decision_is_for_a_lane_runner`, each failing with the
  lanes found on one side only.
- `test_each_lane_has_its_decided_test_layout` — each lane's layout
  `name`, or `NoKnownLayout`, equals a literal expected mapping in the
  test, updated by each later phase; the roots are pinned by the
  per-layout lookup tests.

#### 2. The layout table and `TestLayouts`

**File**: `tasks/shared/baseline_coverage/test_layouts.py` (new)

The shape above without `DoesNotFit`, plus:

```python
@dataclass(frozen=True, slots=True)
class FileBeforeSeparator:
    name: str
    root: str
    separator: str

    def candidate_files(self, identity: str) -> CandidateTestFiles:
        file, _, _ = identity.partition(self.separator)
        return CandidateTestFiles((f"{self.root}{file}",))


PYTEST: Final = FileBeforeSeparator("pytest", root="", separator="::")
VITEST: Final = FileBeforeSeparator(
    "Vitest", root="cli/visualiser/frontend/", separator=" > "
)


def repository_test_layouts() -> TestLayouts: ...
```

`repository_test_layouts` maps the 15 pytest lanes to `PYTEST`,
`test:unit:frontend` to `VITEST`, and the other nine `LANE_RUNNERS` lanes
to `NoKnownLayout()`.

#### 3. The judge takes `TestLayouts`

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`

Red first:

- `test_a_record_in_a_lane_with_no_known_layout_is_rejected_saying_so` — a
  `test:unit:design-automation` record is rejected by
  `CHANGES_THE_TEST_FILE` with the reason "test:unit:design-automation
  has an unknown test layout, so no commit can be shown to change the
  reference's test file; give the lane a test layout before recording its
  references".
- The same for `test:unit:no-such-lane`.
- `test_an_argument_in_a_lane_with_no_known_layout_is_still_accepted` — a
  `FromArgument` for the same `test:unit:design-automation` reference, at
  an otherwise acceptable commit, is accepted.
- The existing pytest and Vitest cases, the exact single-file reason and
  the move case pass unchanged.

`_judge` takes `test_layouts=None`, meaning `repository_test_layouts()`.

**File**: `tasks/shared/baseline_coverage/named_commits.py`

Remove `_TestFileLayout`, `_PYTEST_AT_THE_ROOT`, `_TEST_FILE_LAYOUTS` and
`test_file_of`. `_NamedCommitJudge` gains `test_layouts: TestLayouts`, and
`broken_rule` ends:

```python
        if not isinstance(named.origin, FromRecord):
            return None
        return _test_file_rule(self.test_layouts.lookup(named.reference), changed)
```

with the module-level, pure:

```python
def _test_file_rule(
    lookup: TestFileLookup, changed: Sequence[str]
) -> BrokenRule | None:
    match lookup:
        case LaneWithoutLayout(lane=lane):
            return _not_changing_the_test_file(
                f"{lane} has an unknown test layout, so no commit can be "
                f"shown to change the reference's test file; give the "
                f"lane a test layout before recording its references"
            )
        case CandidateTestFiles(paths=(path,)) if path not in changed:
            return _not_changing_the_test_file(
                f"the recorded commit does not change {path}, the "
                f"reference's test file; record the commit that removed or "
                f"renamed the test"
            )
        case _:
            return None
```

`_not_changing_the_test_file(reason)` builds the `BrokenRule` for
`CHANGES_THE_TEST_FILE`.

**Files**: `named_commits.py`, `coverage.py`, `wiring.py`,
`tasks/measure.py`, and the test helpers in `coverages.py`,
`test_coverage.py` and `test_coverage_document.py`
**Changes**: `judge_named_commits` and `judge_coverage` take
`test_layouts: TestLayouts` after `history`. `wiring.live_test_layouts(root)`
returns `repository_test_layouts()` in this phase; `check_coverage` names
the checkout root once and passes `live_history(root)` and
`live_test_layouts(root)`. Test helpers default to
`repository_test_layouts()`.

#### 4. Documentation

**File**: `tasks/README.md`
**Changes**: move the test-file rule out of the commit-rules paragraph
(lines 1904-1915) into its own paragraph. It lists each layout (pytest,
Vitest) by how it finds its candidate test file and which runner's lanes
use it, says every other lane has no known layout, and points at
`tasks/shared/baseline_coverage/test_layouts.py` for the per-lane table
rather than listing lanes. It says such a record is *rejected* by
"changes the test file" with "unknown test layout"; "refusal" stays the
word for a whole-check exit.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or named_commit_judgement"`
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run build-system:check` passes

#### Manual Verification:

- [ ] The README paragraph reads correctly against the code

---

## Phase 2: The Playwright layout

### Overview

Give both Playwright lanes a layout, and refuse an id that does not fit
its lane's layout, including a pytest or Vitest id with no separator.

### Changes Required:

#### 1. Lookup tests (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py`

- `test_a_playwright_identity_names_its_spec_under_the_frontend`,
  parametrised over `test:e2e:visualiser` with
  `[chromium] › e2e/cross-refs.spec.ts › a › b` and
  `test:e2e:visualiser:docker` with
  `[visual-regression] › tests/visual-regression/tokens.spec.ts › c`,
  giving `cli/visualiser/frontend/e2e/cross-refs.spec.ts` and
  `cli/visualiser/frontend/tests/visual-regression/tokens.spec.ts`.
- `test_a_playwright_identity_with_no_title_does_not_fit` —
  `[chromium] › e2e/a.spec.ts` gives `UnfitTestIdentity("Playwright",
  "test:e2e:visualiser", …)`.
- `test_an_identity_with_no_separator_does_not_fit`, parametrised over a
  pytest lane with `tests/test_a.py` and `test:unit:frontend` with
  `src/a.test.ts`, naming the pytest and Vitest layouts.
- Move both Playwright lanes from the unknown parametrisation and the
  expected mapping to the Playwright layout.
- `test_every_inventory_identity_in_a_lane_with_a_layout_fits_it` — for
  every reference in the committed baseline inventory whose lane has a
  layout, the lookup gives no `UnfitTestIdentity`. It reads the inventory
  through `read_inventory`, as other tests of the committed inventory do.

#### 2. The layout

**File**: `tasks/shared/baseline_coverage/test_layouts.py`

Add `DoesNotFit`, the inner `match` in `TestLayouts.lookup`, and:

```python
@dataclass(frozen=True, slots=True)
class PlaywrightSpecFile:
    root: str
    name: str = "Playwright"

    def candidate_files(self, identity: str) -> LayoutAnswer:
        match identity.split(PLAYWRIGHT_TITLE_SEPARATOR):
            case [_project, spec, _first_title, *_titles]:
                return CandidateTestFiles((f"{self.root}{spec}",))
            case _:
                return DoesNotFit("it names no project, spec and title")
```

`FileBeforeSeparator.candidate_files` returns
`DoesNotFit(f"it holds no {self.separator.strip()!r}")` when the separator
is absent. `PLAYWRIGHT_TITLE_SEPARATOR` is the separator
`runner_reports.py` already joins ids with, made public there.

#### 3. The rule refuses an unfit id

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`

Red first, against real jj and git repositories, parametrised over
`test:e2e:visualiser` (`e2e/cross-refs.spec.ts`) and
`test:e2e:visualiser:docker` (`tests/visual-regression/tokens.spec.ts`):

- A record is accepted when its commit changes the spec under
  `cli/visualiser/frontend/`, and rejected naming that path when it
  changes only the spec's path at the repository root.
- A rename record of `[chromium] › e2e/cross-refs.spec.ts › a` whose
  commit changes only `cli/visualiser/frontend/e2e/navigation.spec.ts` is
  rejected naming `cli/visualiser/frontend/e2e/cross-refs.spec.ts`.
- A record of `[chromium] › e2e/a.spec.ts` is rejected with the reason
  "the reference's identity does not fit the Playwright layout of
  test:e2e:visualiser: it names no project, spec and title; correct the
  record".

**File**: `tasks/shared/baseline_coverage/named_commits.py`

`_test_file_rule` gains:

```python
        case UnfitTestIdentity(layout=layout, lane=lane, reason=reason):
            return _not_changing_the_test_file(
                f"the reference's identity does not fit the {layout} "
                f"layout of {lane}: {reason}; correct the record"
            )
```

#### 4. Documentation

**File**: `tasks/README.md` — add the Playwright layout to the list and
the "does not fit" rejection.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or named_commit_judgement"`
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run build-system:check` passes

#### Manual Verification:

- [ ] The README list reads correctly against the code

---

## Phase 3: The nextest layout

### Overview

Read the checkout's workspace lazily, derive a nextest test's module-path
files, and name every candidate in a rejection.

### Changes Required:

#### 1. The checkout's workspace (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_workspace.py`
(new)

Over `tmp_path` checkouts:

- `test_a_package_is_found_at_its_member_directory` — `cli/Cargo.toml`
  listing `launcher` and `visualiser/server`, whose manifests name
  `accelerator` and `accelerator-visualiser`, gives `cli/launcher` and
  `cli/visualiser/server`.
- `test_a_package_no_member_names_is_not_in_the_workspace` gives
  `NotInTheWorkspace("no-such-crate")`.
- `test_an_unreadable_workspace_says_why`, parametrised over: no
  `cli/Cargo.toml`; a root manifest that is not TOML; one with no
  `workspace.members`; a listed member with no `Cargo.toml`; a member
  manifest that is not TOML; one naming no package. Each gives
  `WorkspaceUnreadable` whose reason names the manifest or the member.
- `test_the_workspace_is_read_only_when_a_package_is_looked_up` — a
  `CheckoutWorkspace` over a checkout with an unreadable root manifest is
  built without error.
- `test_the_workspace_is_read_once` — after a first lookup, the root
  manifest is made unreadable, and a second lookup gives the same
  `CrateDirectory`.
- `test_the_repositorys_workspace_resolves_every_member_package` — the
  real checkout: every member's package resolves to its directory, and the
  package names are unique.

**File**: `tasks/shared/baseline_coverage/workspace.py` (new)

```python
@dataclass(frozen=True, slots=True)
class CrateDirectory:
    path: str


@dataclass(frozen=True, slots=True)
class NotInTheWorkspace:
    package: str


@dataclass(frozen=True, slots=True)
class WorkspaceUnreadable:
    reason: str


type PackageLookup = CrateDirectory | NotInTheWorkspace | WorkspaceUnreadable


class CheckoutWorkspace:
    def __init__(self, checkout: Path) -> None: ...

    def directory_of(self, package: str) -> PackageLookup: ...
```

It reads the member manifests through `cli_member_manifests` once, on the
first lookup, and keeps the result, readable or not.

#### 2. Module-path files (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py`

With a workspace of `accelerator → cli/launcher`,
`accelerator-work → cli/work-cli`, `accelerator-corpus → cli/corpus-cli`,
each asserting the exact candidate list in order:

- `test_a_library_test_names_every_file_on_its_module_path` —
  `accelerator config_command::core::context::tests::t` gives the nine
  files of the work item's Requirement 2.
- `test_a_binary_test_names_each_root_and_its_module_files` —
  `accelerator-work::bin/accelerator-work sync::t` gives, under
  `cli/work-cli/`: `src/main.rs`, `src/sync.rs`, `src/sync/mod.rs`,
  `src/bin/accelerator-work.rs`, `src/bin/sync.rs`, `src/bin/sync/mod.rs`,
  `src/bin/accelerator-work/main.rs`, `src/bin/accelerator-work/sync.rs`,
  `src/bin/accelerator-work/sync/mod.rs`.
- `test_a_flat_integration_test_names_its_root_files` —
  `accelerator-work::cli_show t` gives `cli/work-cli/tests/cli_show.rs`
  and `cli/work-cli/tests/cli_show/main.rs`.
- `test_an_integration_test_module_sits_beside_its_root` —
  `accelerator-corpus::adr_goldens m::t` gives, under `cli/corpus-cli/`:
  `tests/adr_goldens.rs`, `tests/m.rs`, `tests/m/mod.rs`,
  `tests/adr_goldens/main.rs`, `tests/adr_goldens/m.rs`,
  `tests/adr_goldens/m/mod.rs`.
- `test_a_crate_root_test_names_only_its_root_files`, parametrised:
  `accelerator t` gives `cli/launcher/src/lib.rs`;
  `accelerator-work::bin/accelerator-work t` gives the three binary roots.
- `test_a_nextest_identity_that_does_not_fit`, parametrised: no binary
  (`a_test_with_no_binary`); a target kind the layout does not read
  (`accelerator::example/demo t`).
- `test_a_nextest_test_file_the_checkout_cannot_locate`, parametrised: a
  package not in the workspace (`no-such-crate a::b`, its reason naming
  the package and that the checkout's workspace does not hold it); an
  unreadable workspace (its reason the workspace's). Each gives
  `TestFileNotLocatable`.
- `test_an_unreadable_workspace_leaves_other_layouts_unaffected` — with a
  `CheckoutWorkspace` over an unreadable checkout, a pytest reference still
  gives its `CandidateTestFiles`.
- Move `test:unit:cli` from the unknown parametrisation and the expected
  mapping to the nextest layout; the inventory test now covers its 8,850
  ids against the real workspace, and a package that has since left the
  workspace gives `TestFileNotLocatable`, not an unfit id, so a later crate
  rename does not fail it.

**File**: `tasks/shared/baseline_coverage/test_layouts.py`

```python
@dataclass(frozen=True, slots=True)
class CrateRoot:
    file: str
    module_directory: str

    def files_along(self, modules: Sequence[str]) -> Iterator[str]: ...


@dataclass(frozen=True, slots=True)
class LibraryTarget: ...


@dataclass(frozen=True, slots=True)
class BinaryTarget:
    binary: str


@dataclass(frozen=True, slots=True)
class IntegrationTestTarget:
    test: str


type NextestTarget = LibraryTarget | BinaryTarget | IntegrationTestTarget
```

Each target's `roots()` gives its `CrateRoot`s: `src/lib.rs` in `src`;
`src/main.rs` in `src`, `src/bin/<b>.rs` in `src/bin` and
`src/bin/<b>/main.rs` in `src/bin/<b>`; `tests/<t>.rs` in `tests` and
`tests/<t>/main.rs` in `tests/<t>`. `files_along` yields the root file,
then `<module_directory>/<m1>/…/<mj>.rs` and `…/<mj>/mod.rs` for each `j`.

```python
@dataclass(frozen=True, slots=True)
class NextestModulePath:
    workspace: Workspace
    name: str = "nextest"

    def candidate_files(self, identity: str) -> LayoutAnswer: ...
```

It splits the binary from the test path at the first space, parses the
binary into a package and a `NextestTarget` (a `<kind>/<name>` target
other than `bin/` does not fit), looks the package up (a package the
workspace does not hold, or an unreadable workspace, cannot be located),
and joins the
crate directory to each root's `files_along` the test path's modules.
`Workspace` is the protocol `CheckoutWorkspace` satisfies;
`repository_test_layouts(workspace)` maps `test:unit:cli` to
`NextestModulePath(workspace)`. From this phase the test helpers' default
is `repository_test_layouts(EMPTY_WORKSPACE)`, a fake holding no crates;
only the inventory test and the real-workspace test read
`CheckoutWorkspace(REPO_ROOT)`.

#### 3. The rule names every candidate

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`

Red first, with a fake workspace holding the three crates above:

- The library record is accepted when its commit changes only one of the
  nine files, parametrised over all nine.
- It is rejected when the commit changes only
  `cli/launcher/src/config_command/core/get.rs`, with the reason "the
  recorded commit changes none of <the nine files, comma-separated>, the
  files that could hold the reference's test; record the commit that
  removed or renamed the test".
- The binary record is accepted for only `cli/work-cli/src/main.rs` or
  only `cli/work-cli/src/sync.rs`, and rejected for only
  `cli/work-cli/src/lib.rs`.
- The integration-test record is accepted for only
  `cli/work-cli/tests/cli_show.rs`, and rejected for only
  `cli/work-cli/tests/cli_list.rs`.
- A record with no binary is rejected with a reason containing "does not
  fit the nextest layout" and `test:unit:cli`.
- A record naming a package the workspace does not hold is rejected with
  the reason "the nextest layout of test:unit:cli cannot locate the
  reference's test file: the checkout's workspace holds no package
  no-such-crate; fix the checkout's cli/ workspace, or name a --checkout
  whose workspace holds the crate".

**File**: `tasks/shared/baseline_coverage/named_commits.py`

`_test_file_rule` gains the `TestFileNotLocatable` case, giving the reason
above, and its candidate case becomes:

```python
        case CandidateTestFiles(paths=paths) if not set(paths) & set(changed):
            return _not_changing_the_test_file(_changes_none_of(paths))
```

where `_changes_none_of` gives PP-1095's sentence for one path and the
sentence above for several.

#### 4. Wiring

**File**: `tests/unit/tasks/shared/baseline_coverage/test_wiring.py`

- `test_the_live_test_layouts_read_the_checkouts_workspace` — over a
  `tmp_path` checkout with a one-crate workspace, `live_test_layouts(root)`
  looks a `test:unit:cli` reference of that crate up to its files.

**File**: `tests/unit/tasks/shared/baseline_coverage/test_check_coverage_task.py`

- `test_a_recorded_nextest_removal_is_judged_against_the_checkouts_workspace`
  — the saved checkout gains a one-crate `cli/` workspace and a commit
  removing a test from that crate's `src/lib.rs`; with a `test:unit:cli`
  reference for it added to the saved inventory and recorded in the
  ledger, and `--checkout` naming that checkout, the record is reported
  "removed by a named commit".

**File**: `tasks/shared/baseline_coverage/wiring.py`
**Changes**: `live_test_layouts(root)` returns
`repository_test_layouts(CheckoutWorkspace(root))`.

#### 5. Documentation

**File**: `tasks/README.md`
**Changes**: add the nextest layout to the list: the binary's package,
found through the checkout's workspace manifests, and any file on the test
path's modules from each target root, with `[[bin]]`/`[[test]]` paths and
`#[path]` modules not followed. Add to the inputs paragraph (lines
1842-1854) that the checkout's working copy also gives the `cli/`
workspace's manifests, read only for a nextest record. Say that a
correct record is still rejected when its crate has left the checkout's
workspace, or its test sits in a module only `#[path]` or an explicit
target `path` reaches, and that the remedy is a `--checkout` whose
workspace holds the crate.

### Success Criteria:

#### Automated Verification:

- [ ] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or workspace or named_commit_judgement or wiring or check_coverage_task"`
- [ ] `mise run test:unit:tasks` passes
- [ ] `mise run build-system:check` passes
- [ ] `mise run` exits 0

#### Manual Verification:

- [ ] `mise run measure:check-coverage` over the committed inventory and
      ledger reports the same outcome as before the change, since every
      record is a pytest record

---

## Testing Strategy

### Unit Tests:

- Each layout as a pure function of an id, with a fake workspace.
- The table against `LANE_RUNNERS` in both directions, each lane's
  decision against the work item's table, and every committed inventory id
  in a lane with a layout looking up to candidate files.
- The workspace over `tmp_path` checkouts, every unreadable case, the lazy
  and single read, its effect confined to nextest, and the real checkout.

### Integration Tests:

- The rule over real jj and git repositories, through
  `judge_named_commits`, for each layout's accept and reject paths, the
  move and rename cases, and an argument in a lane with no known layout.
- One `measure:check-coverage` task test for a nextest record through the
  `--checkout` workspace.

### Manual Testing Steps:

1. Run `mise run measure:check-coverage` and compare with a run before the
   change.

## Performance Considerations

The workspace is read at most once per check, and only when a nextest
record is judged: `cli/Cargo.toml` and about 60 member manifests. The
inventory test looks up about 12,000 ids, which is pure string work.

## Migration Notes

None. Every ledger record today is a pytest record, so verdicts do not
change.

## References

- Original work item: `meta/work/PP-1110-read-every-lane-s-test-layout-in-the-changes-the-test-file.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes.md`
- The rule's origin: `meta/plans/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline.md`
- `tasks/shared/ci_timing/lanes.py:46-76`, `tasks/shared/ci_timing/runner_reports.py:95-113,274-313`, `tasks/shared/paths.py:107-116`
