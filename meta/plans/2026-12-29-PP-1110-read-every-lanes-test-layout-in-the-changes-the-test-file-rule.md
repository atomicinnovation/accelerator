---
type: "plan"
id: "2026-12-29-PP-1110-read-every-lanes-test-layout-in-the-changes-the-test-file-rule"
title: "Read Every Lane's Test Layout in the Changes-the-Test-File Rule Implementation Plan"
date: "2026-12-29T22:24:39+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1110"
parent: "work-item:PP-1110"
derived_from: ["codebase-research:2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes"]
relates_to: ["plan:2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline"]
tags: ["build-system", "baseline-coverage", "measurement"]
revision: "d5d9c5b8047e903cf07b0ab7be3dafaa7148bbf3"
repository: "accelerator"
last_updated: "2026-12-30T02:17:21+00:00"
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

The questions raised with the user during planning were decided on
2026-12-29 and are recorded in the Decision Log's preamble: a nextest
record's one test file, and its crate map, are read from the commit's
parent tree (Phase 3); a binary naming no crate of that workspace does not
fit the nextest layout, as the work item's Requirement 6 says; the
visualiser's `cargo test` lanes get a libtest layout (Phase 4); and the
unknown-layout remedy keeps this plan's wording.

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
- The judge receives one `TestLayouts` and knows nothing of Cargo; a Rust
  layout reads the record's commit's parent tree, only when one of its
  references is looked up, and a problem with it affects only those
  records.
- A record is accepted when its commit changes its one test file; a
  rejection names it in PP-1095's wording.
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

- No layout for the TAP lanes or the single checks; they have no known
  layout.
- No reading of file contents at the record's commit beyond its parent's
  `cli/` workspace manifests and, since D16, the one file found there, which
  is searched for the test's name but not parsed as Rust.
- No following of `[[bin]]`/`[[test]]` `path` settings or `#[path = …]`
  modules; a test whose file only those reach is rejected naming the
  default layout's file.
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
3. Add the nextest layout, reading the workspace and the test's one file
   from the record's commit's parent tree.
4. Add the libtest layout for the visualiser's `cargo test` lanes, reusing
   Phase 3's module-path search.

The domain terms: a **test layout** turns a lane's test id into its
**candidate test files**, or says the id **does not fit** it. Looking a
reference up through `TestLayouts` gives candidate test files, an
**unknown test layout** (the lane has **no known layout**), an **unfit
test id**, or a test file the layout **cannot locate** in the record's
commit's parent tree.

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
id; `CannotLocate` in Phase 3, with the first layout that reads a tree.
An unfit id is the record's fault; a test file that cannot be located is
the tree's, as when the parent's workspace cannot be read.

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
  phase, `test:unit:cli`, `test:e2e:visualiser`,
  `test:e2e:visualiser:docker`, `test:unit:visualiser` and
  `test:integration:visualiser`.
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
`test_layouts: TestLayouts` after `history`. `wiring.live_test_layouts()`
returns `repository_test_layouts()` in this phase, taking no argument until
Phase 3 gives it the history it reads trees from; `check_coverage` passes
it after `live_history(root)`. Test helpers default to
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

- [x] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or named_commit_judgement"`
- [x] `mise run test:unit:tasks` passes
- [x] `mise run build-system:check` passes

#### Manual Verification:

- [x] The README paragraph reads correctly against the code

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

- [x] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or named_commit_judgement"`
- [x] `mise run test:unit:tasks` passes
- [x] `mise run build-system:check` passes

#### Manual Verification:

- [x] The README list reads correctly against the code

---

## Phase 3: The nextest layout

### Overview

Read the record's commit's parent tree, map the binary's package to its
crate through the `cli/` workspace's manifests in that tree, and take the
deepest file on the test's module path that the tree holds as the test's
one file.

### Changes Required:

#### 1. The tree before a commit (red first)

**File**: `tests/unit/tasks/shared/build_measurement/test_history.py` (or
the history adapters' existing test module), against real jj and git
repositories:

- `test_the_tree_before_a_commit_lists_its_first_parents_paths` — after
  a commit adding `b.txt` over one holding `a.txt`, the tree before it
  holds `a.txt` and not `b.txt`; before a merge, its first parent's paths.
- `test_the_tree_before_a_commit_gives_a_files_text` — the parent's text
  of `cli/Cargo.toml`, and none for a path the parent lacks.
- `test_the_tree_before_a_root_commit_is_empty`.

**Files**: `tasks/shared/baseline_coverage/commit_history.py`,
`tasks/shared/build_measurement/history.py`,
`tasks/shared/baseline_coverage/history_refusals.py`
**Changes**: `CommitHistory` gains `tree_before(commit) -> CommitTree`,
where `CommitTree` gives `holds(path) -> bool` and
`text_of(path) -> str | None`. jj lists `jj file list -r <c>-` and shows
`jj file show -r <c>- <path>`; git uses `git ls-tree -r --name-only <c>^`
and `git show <c>^:<path>`. The path list is read once per tree, and
`RefusingHistory` refuses a failure as it refuses the other reads.

#### 2. The workspace in a tree (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_workspace.py`
(new)

Over fake trees:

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
- `test_the_workspace_is_read_only_when_a_package_is_looked_up` and
  `test_the_workspace_is_read_once_per_tree`.
- `test_the_repositorys_workspace_resolves_every_member_package` — the
  working copy as a tree: every member's package resolves to its
  directory, and the package names are unique.

**File**: `tasks/shared/baseline_coverage/workspace.py` (new) —
`CrateDirectory`, `NotInTheWorkspace`, `WorkspaceUnreadable` and
`TreeWorkspace(tree).directory_of(package) -> PackageLookup`, reading the
manifests through the tree's `text_of`, with `cli_member_manifests`'
member reading reused where it fits.

#### 3. The test's one file (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py`

With a fake tree whose workspace holds `accelerator → cli/launcher`,
`accelerator-work → cli/work-cli`, `accelerator-corpus → cli/corpus-cli`:

- `test_a_library_tests_file_is_the_deepest_module_file_the_tree_holds`,
  parametrised over trees holding the test in `src/lib.rs`, in
  `config_command/core/mod.rs` and in `config_command/core/context.rs`
  (each tree holding the files above it), for
  `accelerator config_command::core::context::tests::t`: the one file is
  the deepest of the nine files of the work item's Requirement 2 the tree
  holds.
- `test_a_binary_tests_file_is_found_across_its_roots` —
  `accelerator-work::bin/accelerator-work sync::t` over a tree holding
  `cli/work-cli/src/main.rs` and `cli/work-cli/src/sync.rs` gives
  `cli/work-cli/src/sync.rs`; over one holding only `src/main.rs`, that.
- `test_an_integration_tests_file_sits_beside_its_root` —
  `accelerator-work::cli_show t` gives `cli/work-cli/tests/cli_show.rs`,
  and `accelerator-corpus::adr_goldens m::t` over a tree holding
  `tests/adr_goldens.rs` and `tests/m.rs` gives `cli/corpus-cli/tests/m.rs`.
- `test_a_nextest_identity_that_does_not_fit`, parametrised: no binary
  (`a_test_with_no_binary`); a target kind the layout does not read
  (`accelerator::example/demo t`); a package the tree's workspace does not
  hold (`no-such-crate a::b`, its reason naming the package).
- `test_a_nextest_test_file_the_tree_cannot_locate`, parametrised: an
  unreadable workspace (its reason the workspace's); a tree holding none
  of the candidates (its reason naming them). Each gives
  `TestFileNotLocatable`.
- `test_an_unreadable_workspace_leaves_other_layouts_unaffected`.
- Move `test:unit:cli` from the unknown parametrisation and the expected
  mapping to the nextest layout. The inventory test covers its 8,850 ids
  through the identity's parse alone (binary, target and module path),
  which reads no tree, so a later crate rename does not fail it.

**File**: `tasks/shared/baseline_coverage/test_layouts.py`

`TestLayouts.lookup` and `TestLayout.candidate_files` gain the record's
commit, and `CandidateTestFiles` gives way to `TestFile(path)`. A pure
`NextestIdentity.parse(identity)` gives the package, a `NextestTarget`
(`LibraryTarget`, `BinaryTarget(binary)` or `IntegrationTestTarget(test)`;
a `<kind>/<name>` target other than `bin/` does not fit) and the module
path. Each target's `roots()` gives its `CrateRoot`s: `src/lib.rs` in
`src`; `src/main.rs` in `src`, `src/bin/<b>.rs` in `src/bin` and
`src/bin/<b>/main.rs` in `src/bin/<b>`; `tests/<t>.rs` in `tests` and
`tests/<t>/main.rs` in `tests/<t>`. `CrateRoot.files_along(modules)`
yields the root file, then `<module_directory>/<m1>/…/<mj>.rs` and
`…/<mj>/mod.rs` for each `j`. `NextestModulePath(history)` looks the
package up in `TreeWorkspace(history.tree_before(commit))` and gives the
deepest candidate the tree holds. `repository_test_layouts(history)` maps
`test:unit:cli` to it.

#### 4. The rule names the one file

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`

Red first, over real jj and git repositories whose parent commit holds a
`cli/` workspace with the three crates above:

- The library record is accepted when its commit changes the file that
  held the test, tried with the test in `src/lib.rs`, in an intermediate
  `mod.rs` and in the innermost module's file.
- It is rejected when the commit changes only
  `cli/launcher/src/config_command/core/get.rs`, naming the file that held
  the test in PP-1095's sentence.
- The binary record is accepted for `cli/work-cli/src/main.rs` or
  `cli/work-cli/src/sync.rs`, whichever held the test, and rejected for
  only `cli/work-cli/src/lib.rs`.
- The integration-test record is accepted for only
  `cli/work-cli/tests/cli_show.rs`, and rejected for only
  `cli/work-cli/tests/cli_list.rs`.
- A commit that deletes the whole crate the test sat in is accepted: the
  crate is read from its parent.
- A record with no binary, or naming `no-such-crate`, is rejected with a
  reason containing "does not fit the nextest layout" and `test:unit:cli`.
- A record whose parent's workspace cannot be read is rejected with the
  reason "the nextest layout of test:unit:cli cannot locate the
  reference's test file: <the workspace's reason>; correct the record's
  commit, or the cli/ workspace it reads".

**File**: `tasks/shared/baseline_coverage/named_commits.py` —
`_test_file_rule` gains the `TestFileNotLocatable` case.

#### 5. Wiring

**File**: `tasks/shared/baseline_coverage/wiring.py` —
`live_test_layouts(history)` returns `repository_test_layouts(history)`,
and `check_coverage` passes it the history it builds from the checkout.
A `test_check_coverage_task.py` test records a `test:unit:cli` removal
through the saved checkout and sees it "removed by a named commit".

#### 6. Documentation

**File**: `tasks/README.md` — add the nextest layout to the list: the
binary's package, found through the `cli/` workspace's manifests in the
recorded commit's parent, and the deepest file on the test path's modules
that the parent holds, with `[[bin]]`/`[[test]]` paths and `#[path]`
modules not followed. Add to the inputs paragraph that a nextest record's
commit's parent tree is read.

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or workspace or history or named_commit_judgement or wiring or check_coverage_task"`
- [x] `mise run test:unit:tasks` passes
- [x] `mise run build-system:check` passes

#### Manual Verification:

- [x] The README list reads correctly against the code

---

## Phase 4: The libtest layout

### Overview

Give `test:unit:visualiser` and `test:integration:visualiser` a libtest
layout: the id names its target's root file under
`cli/visualiser/server/`, and the module path is searched from that root
as in Phase 3, with no crate lookup.

### Changes Required:

#### 1. Lookup tests (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py`

- `test_a_libtest_tests_file_is_the_deepest_module_file_the_tree_holds`,
  parametrised over both lanes: `src/lib.rs activity_feed::tests::t` over
  a tree holding `cli/visualiser/server/src/lib.rs` and
  `cli/visualiser/server/src/activity_feed.rs` gives the latter;
  `tests/api_docs.rs doc_fetch_rejects_path_escape` gives
  `cli/visualiser/server/tests/api_docs.rs`.
- `test_a_libtest_identity_that_does_not_fit` — no root file
  (`a_test_with_no_root`), and a root file that is not `.rs`.
- Move both lanes from the unknown parametrisation and the expected
  mapping to the libtest layout; the inventory test covers their ids.

**File**: `tasks/shared/baseline_coverage/test_layouts.py` —
`LibtestModulePath(history, crate="cli/visualiser/server/")`, sharing
Phase 3's `CrateRoot` and deepest-candidate search.

#### 2. The rule (red first)

**File**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py`
— a `test:unit:visualiser` record is accepted when its commit changes the
file that held the test, and rejected naming it otherwise.

#### 3. Documentation

**File**: `tasks/README.md` — add the libtest layout to the list.

### Success Criteria:

#### Automated Verification:

- [x] The new tests fail before the code and pass after:
      `mise run test:unit:tasks --filter "test_layouts or named_commit_judgement"`
- [x] `mise run test:unit:tasks` passes
- [x] `mise run build-system:check` passes
- [x] `mise run` exits 0

#### Manual Verification:

- [x] `mise run measure:check-coverage` over the committed inventory and
      ledger reports the same outcome as before the change, since every
      record is a pytest record

---

## Testing Strategy

### Unit Tests:

- Each layout as a function of an id and a fake tree.
- The table against `LANE_RUNNERS` in both directions, each lane's
  decision against the work item's table, and every committed inventory id
  in a lane with a layout fitting it.
- The workspace over fake trees, every unreadable case, the lazy and
  single read, its effect confined to the Rust layouts, and the real
  checkout.

### Integration Tests:

- The tree before a commit over real jj and git repositories.
- The rule over real jj and git repositories, through
  `judge_named_commits`, for each layout's accept and reject paths, the
  move and rename cases, a deleted crate, and an argument in a lane with
  no known layout.
- One `measure:check-coverage` task test for a nextest record.

### Manual Testing Steps:

1. Run `mise run measure:check-coverage` and compare with a run before the
   change.

## Performance Considerations

Each Rust record reads its commit's parent's path list once, and the
parent's `cli/Cargo.toml` and member manifests once. Every ledger record
today is a pytest record, so no tree is read today. The inventory test
looks up about 12,000 ids, which is pure string work.

## Migration Notes

None. Every ledger record today is a pytest record, so verdicts do not
change.

## References

- Original work item: `meta/work/PP-1110-read-every-lane-s-test-layout-in-the-changes-the-test-file.md`
- Codebase research: `meta/research/codebase/2026-12-29-PP-1110-test-id-layouts-of-the-repositorys-lanes.md`
- The rule's origin: `meta/plans/2026-12-29-PP-1095-account-for-baseline-references-dropped-since-the-baseline.md`
- `tasks/shared/ci_timing/lanes.py:46-76`, `tasks/shared/ci_timing/runner_reports.py:95-113,274-313`, `tasks/shared/paths.py:107-116`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

The questions raised with the user during planning were settled before
implementation began:

- 2026-12-29: the coordinator decided (Q1, option B) that a nextest id is
  matched to the exact test file in the record's commit's parent tree, and
  that the crate map comes from that parent, not the current checkout.
- 2026-12-29: the coordinator decided (Q4, option A) that, with Q1's
  answer, only a genuinely wrong crate name reaches "does not fit the
  nextest layout", so Requirement 6 and its criterion stay as worded.
- 2026-12-29: the coordinator decided (Q2) that the visualiser's
  `cargo test` lanes get a libtest layout, in a phase of its own.
- 2026-12-29: the coordinator decided (Q3) that the unknown-layout remedy
  keeps this plan's wording.

One more was raised during Phase 3 and settled before Phase 4:

- 2026-12-30: the coordinator decided (Q5, option B) that only the modules
  of the target's own root file are searched, so that a module file of
  another target cannot be taken for the test's.

Three more were raised by the first review of PR #377:

- 2026-12-30: the coordinator decided that the file the lookup finds in the
  parent tree must also hold the test function's name, and that a record
  whose file does not is refused as one that cannot be located, so that a
  commit made after the test's file was deleted is not accepted (D16).
- 2026-12-30: the coordinator decided that an inline module taken for
  another target's file of the same name stays a documented limit unless
  D16 refuses it. D16 refuses such a record unless that file holds the
  test's name too; the test's correct record is refused with it.
- 2026-12-30: the coordinator decided that a crate missing from the parent
  tree still does not fit the nextest layout, as Q4 says, and that the
  reason adds that the recorded commit may be too late.

### D1: Decide a test layout for every lane in the lane runner table

- **Decided in**: plan
- **Status**: active
- **Alternatives**: keep a fallback layout for lanes the table omits, as
  PP-1095's pytest fallback did
- **Why**: a fallback reads an id in a layout it may not have, and names a
  file that does not exist; a table pinned to `LANE_RUNNERS` in both
  directions makes a new lane's author decide its layout.
- **Cost**: adding a lane to `LANE_RUNNERS` fails the guard tests until the
  layout table names it.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `def repository_test_layouts(history: CommitHistory) -> TestLayouts:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_every_lane_runner_has_a_layout_decision`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_every_layout_decision_is_for_a_lane_runner`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_each_lane_has_its_decided_test_layout`

### D2: Treat a lane absent from the table as having no known layout

- **Decided in**: plan
- **Status**: active
- **Alternatives**: refuse the whole check when a record's lane is absent
- **Why**: one record's lane should cost that record alone, and the guard
  tests keep every declared lane in the table.
- **Cost**: none while the guard tests hold.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `layout = self.by_lane.get(reference.leaf, NoKnownLayout())`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_lane_absent_from_the_table_has_an_unknown_test_layout`

### D3: Inject the test layouts into the judge through the composition root

- **Decided in**: plan
- **Status**: active
- **Alternatives**: let the judge find a reference's test file itself, as
  PP-1095's `test_file_of` did
- **Why**: the Rust layouts will read trees and manifests, which the judge
  must not know of; the judge sees only a lookup's answer.
- **Cost**: every caller of `judge_coverage` and `judge_named_commits`
  passes one more argument.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/named_commits.py` —
    `self.test_layouts.lookup(named.reference, commit), changed`
  - `tasks/shared/baseline_coverage/wiring.py` —
    `def live_test_layouts(history: CommitHistory) -> TestLayouts:`
  - `tasks/measure.py` — `baseline_coverage_wiring.live_test_layouts(history),`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_the_test_file_is_the_identitys_file_part_under_its_leafs_root`

### D4: Reject a record in a lane with no known layout under the test-file rule

- **Decided in**: plan, its remedy confirmed when the coordinator decided
  Q3 on 2026-12-29
- **Status**: active
- **Alternatives**:
  - a rule of its own for an unknown layout
  - pointing the author at `--removed` and `--renamed`, which the rule does
    not hold
- **Why**: no commit can be shown to change a file the layout cannot name,
  so the record breaks "changes the test file"; the report's rule names
  stay as PP-1095 left them, and the remedy keeps the ledger honest rather
  than advertising a route around the rule.
- **Cost**: an author whose removal sits in such a lane must give the lane
  a layout before recording it.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` —
  `f"{lane} has an unknown test layout, so no commit can be "`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_record_in_a_lane_with_no_known_layout_is_rejected_saying_so`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_an_argument_in_a_lane_with_no_known_layout_is_still_accepted`

### D5: Reject an identity that does not fit its lane's layout

- **Decided in**: plan
- **Status**: active
- **Alternatives**: read an identity with no separator as a file path, as
  PP-1095's rule did
- **Why**: such an identity names no test, so whatever file it seems to
  name is a guess; the reason names the layout and what the identity
  lacks, so the author knows to correct the record.
- **Cost**: a runner that reported a bare file as a test would need a
  layout of its own.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/test_layouts.py` —
    `case DoesNotFit(reason=reason):`
  - `tasks/shared/baseline_coverage/named_commits.py` —
    `case UnfitTestIdentity(layout=layout, lane=lane, reason=reason):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_an_identity_with_no_separator_does_not_fit`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_record_whose_identity_does_not_fit_its_lanes_layout_is_rejected`

### D6: Name every lookup outcome in the test-file rule

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: keep a catch-all case that accepts the record, as the
  rule first had
- **Why**: a catch-all accepts any outcome added to the lookup later, so a
  forgotten case would let a record through unseen; an `assert_never` fails
  the type check until the rule decides the new outcome.
- **Cost**: each new lookup outcome needs its own case.
- **Enforced at**: `tasks/shared/baseline_coverage/named_commits.py` —
  `assert_never(lookup)`
- **Pinned by**: the `build-system` type check

### D7: Read a Playwright identity with the separator its reader joins it with

- **Decided in**: plan
- **Status**: active
- **Alternatives**: hold a separate copy of the separator in the layout
- **Why**: the lane log reader builds the identities the layout splits, so
  one constant keeps the two from drifting apart.
- **Cost**: the layouts depend on the lane log reader's module.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/test_layouts.py` —
    `match identity.split(PLAYWRIGHT_TITLE_SEPARATOR):`
  - `tasks/shared/ci_timing/runner_reports.py` —
    `PLAYWRIGHT_TITLE_SEPARATOR = " `
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_playwright_identity_names_its_spec_under_the_frontend`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_every_inventory_identity_in_a_lane_with_a_layout_fits_it`

### D8: Refuse the whole workspace when any of its manifests cannot be read

- **Decided in**: plan
- **Status**: active
- **Alternatives**: skip a member whose manifest is missing or names no
  package, and look the package up among the rest
- **Why**: the skipped member may be the package looked up, and the lookup
  would then say that a correct record names no crate of the workspace.
- **Cost**: one broken member manifest in a commit's parent tree leaves
  every crate of that tree unfound.
- **Enforced at**: `tasks/shared/baseline_coverage/workspace.py` —
  `except _UnreadableManifestError as error:`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_workspace.py::test_an_unreadable_workspace_says_why`

### D9: Name the one file that held a nextest test, from the parent tree

- **Decided in**: plan, as the coordinator decided Q1 on 2026-12-29
- **Status**: active
- **Alternatives**: accept a commit that changes any file on the test's
  module path, which needs no tree
- **Why**: a commit touching only an ancestor module's file says nothing of
  the test; while the test's file is still there, the deepest file the
  parent tree holds is the one that held it. Paths alone do not hold a
  nextest record as strictly as a pytest one, as this entry first claimed:
  once the file is deleted the search finds an ancestor's, which D16
  refuses.
- **Cost**: the check reads the paths of each recorded commit's parent, and
  a test reached only by a `#[path]` module or a target's own `path` is
  looked for in the default layout.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `def _deepest_held(files: Sequence[str], tree: CommitTree) -> str | None:`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_library_tests_file_is_the_deepest_module_file_the_tree_holds`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_nextest_record_whose_commit_changes_another_file_is_rejected`

### D10: Map a package to its crate in the recorded commit's parent tree

- **Decided in**: plan, as the coordinator decided Q1 on 2026-12-29
- **Status**: active
- **Alternatives**: read the checkout's current manifests
- **Why**: a commit that deletes or renames a whole crate leaves it out of
  every later workspace, so its correct records would be refused.
- **Cost**: one history read for each member manifest of each recorded
  commit's parent, made once per commit however many of its references are
  looked up.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `self._by_commit[commit] = TreeWorkspace(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_nextest_record_at_a_commit_deleting_the_whole_crate_is_accepted`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_commits_tree_and_workspace_are_read_once_for_all_its_tests`

### D11: Prefer the target's own root file among equally deep files

- **Decided in**: implementation
- **Status**: superseded by D13
- **Alternatives**: prefer `src/main.rs`, or refuse an ambiguous tree
- **Why**: a crate can hold both `src/main.rs` and `src/bin/<name>.rs`, and
  Cargo builds the binary `<name>` from the file that bears its name.
- **Cost**: depth still decides first, so a module file beside one root is
  taken before a shallower root that bears the target's name.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `for file in reversed(files):`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_binary_tests_file_is_found_across_its_roots`

### D12: Tell a test file that cannot be located from an unfit identity

- **Decided in**: plan
- **Status**: active
- **Alternatives**: report both as an identity that does not fit
- **Why**: an unfit identity is the record's fault, while an unreadable
  workspace or a tree holding none of the test's files may be the commit's,
  so each reason names its own remedy.
- **Cost**: one more lookup outcome for the rule to decide.
- **Enforced at**:
  - `tasks/shared/baseline_coverage/test_layouts.py` —
    `case CannotLocate(reason=reason):`
  - `tasks/shared/baseline_coverage/named_commits.py` —
    `case TestFileNotLocatable(layout=layout, lane=lane, reason=reason):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_nextest_test_file_the_tree_does_not_hold_cannot_be_located`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_nextest_record_whose_parents_workspace_is_unreadable_is_rejected`

### D13: Search only the modules of the target's own root file

- **Decided in**: implementation, as the coordinator decided Q5 on
  2026-12-30
- **Status**: active
- **Supersedes**: D11
- **Alternatives**: compare depth across every root file the target could
  have, and prefer the one that bears the target's name only between
  equally deep files
- **Why**: Cargo builds a target from one root file, so a module file
  beside another target's root cannot hold the test, however deep it is.
- **Cost**: the tree's paths alone decide which root is the target's own; a
  tree that holds none of its root files is still searched across them all.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `def _roots_to_search(`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_module_file_of_another_target_does_not_hold_the_test`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_every_root_is_searched_when_the_tree_holds_none_of_them`

### D14: Search from the root file a libtest identity names

- **Decided in**: plan, as the coordinator decided Q2 on 2026-12-29
- **Status**: active
- **Alternatives**:
  - leave the `cargo test` lanes with no known layout
  - find the crate through the parent tree's manifests, as the nextest
    layout does
- **Why**: Cargo's `Running` line gives each target's root file, so the
  identity already says where its modules sit; only the crate's own
  directory is missing, and both lanes run one crate.
- **Cost**: the crate's directory is a constant, so a record at a commit
  whose parent held the visualiser's server elsewhere is rejected as not
  locatable.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `LibtestModulePath(workspaces, crate=_VISUALISER_SERVER),`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_libtest_tests_file_is_the_deepest_module_file_the_tree_holds`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_libtest_record_is_held_to_the_file_that_held_its_test`

### D15: Share each commit's parent tree between the Rust layouts

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: let each layout remember the trees it has read
- **Why**: a commit that removes tests from both Rust runners' lanes has one
  parent tree, and listing its paths is the lookup's only slow step.
- **Cost**: the libtest layout holds a workspace of which it uses only the
  tree; the workspace's manifests are not read until a package is looked up.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `workspaces = ParentWorkspaces(history)`
- **Pinned by**: `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_commits_tree_is_read_once_for_all_its_rust_lanes`

### D16: Hold the file a Rust search finds to the test function's name

- **Decided in**: review of PR #377, as the coordinator decided on
  2026-12-30
- **Status**: active
- **Alternatives**:
  - record the gap and leave it open
  - look the test up in the baseline commit's tree too, and refuse a record
    whose parent no longer holds that file, which also refuses a test whose
    module moved after the baseline
  - look for the function's definition, which a test made by a macro may not
    have
- **Why**: a commit made after the test's file was deleted leaves only an
  ancestor module's file to find, and changing that says nothing of the
  test. Every one of the baseline's 19,467 nextest and libtest references
  names a file that holds its name, so no baseline reference is refused.
- **Cost**: one more history read for each file found. The name is matched
  as a whole word, so an ancestor's file that holds the word for another
  reason is still accepted. A test in an inline module that shares its name
  with another target's file cannot be recorded, and nor can one whose name
  a macro builds.
- **Enforced at**: `tasks/shared/baseline_coverage/test_layouts.py` —
  `if not test_path.is_named_in(tree.text_of(file) or ""):`
- **Pinned by**:
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_a_test_whose_module_file_was_already_deleted_cannot_be_located`
  - `tests/unit/tasks/shared/baseline_coverage/test_test_layouts.py::test_an_inline_module_is_not_taken_for_a_neighbouring_targets_file`
  - `tests/unit/tasks/shared/baseline_coverage/test_named_commit_judgement.py::test_a_nextest_record_after_its_tests_file_was_deleted_is_rejected`
