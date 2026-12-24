---
type: "pr-review"
id: "329-review-1"
title: "[PP-1027] Record the CI baseline inventory with each test stored once per leaf"
date: "2026-12-23T00:18:05+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:329"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "compatibility", "documentation"]
review_number: 1
pr_number: 329
tags: []
last_updated: "2026-12-23T00:18:05+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #329 - [PP-1027] Record the CI baseline inventory with each test stored once per leaf

**Verdict:** COMMENT

This is a carefully built, well-tested PR. Storage format 2 is kept apart from the in-memory `BaselineInventory`, the vouching checks are small pure functions collected in two declarative tuples, and every refusal type has to name its remedy kind. The tests cover the format-2 reader's refusals, the file-name codec and the order of writes thoroughly. Nothing blocks merging. The findings are at the seams: a jj gotcha documented only in the PR description, byte-compared files not protected in `.gitattributes`, a remedy-kind guarantee that some refusals escape, checks that depend on their order, a cached derived value that `model_copy` can leave stale, an unchecked listing repository, and silent skips on the guards of the committed inventory.

### Cross-Cutting Themes

- **The remedy-kind contract has holes** (flagged by: architecture, standards). Refusals from `ci_timing` raised during regeneration, such as `UnwritableBaselineInventoryError` and the `BaselineInventory` validator errors, reach the operator without `(remedy: <kind>)`. Translating once at the `inventory_files` boundary would close the gap.
- **Checks depend on their order without saying so** (flagged by: code-quality, architecture). `_saved_pull_request_of` and `_request_of` raise a bare `ValueError` that only the order of `INPUTS_CHECKS`/`RUNS_CHECKS` prevents.
- **Operator knowledge lives outside the repository's docs** (flagged by: documentation, compatibility, standards). The jj snapshot limit, where the sealed copies root is kept and when its originals expire, and the operator script that remedies name are all found only in the PR description or the plan, not in `tasks/README.md`.
- **`saved_evidence.py` holds too much** (flagged by: code-quality, architecture). At about 620 lines it mixes the copies-root layout, the listing-request grammar, GitHub payload models, the readers and domain value types (`ListingScope`, `DateRange`, `PullRequest`). As a result `window.py` and `index_document.py` depend on the I/O module for value types. Splitting out a layout module and a listings value-type module would narrow the blast radius.

### Tradeoff Analysis

- **One self-describing file vs. a smaller, digest-checked layout**: format 2 cuts the inventory from 23.5 MB to 5.76 MB, but ties the inventory to its file name and its `<stem>/tests/` directory. The README and the refusal message both say so, and it is a fair price. Even so, the stored `file` field can only hold its derived value (see Additional Findings).

### Strengths

- ✅ `BaselineInventoryRefusedError.__init_subclass__` requires every refusal type to declare its `RemedyKind`, so the operator's recovery is part of the type rather than the message text.
- ✅ `INPUTS_CHECKS`/`RUNS_CHECKS` list every guarantee in one place, and `window_rules.py` maps each `LeftOutReason` to its confirmation through a table.
- ✅ Storage is kept apart from the domain: `InventoryDocument`/`LeafTestsDocument` describe the stored files, while `BaselineInventory` keeps its flat `tests`, so `baseline_coverage` needs no change beyond reading through `read_inventory`.
- ✅ Test files are written before the inventory and every read checks digests, so a write cut short refuses itself rather than leaving a silently inconsistent pair.
- ✅ The leaf file-name encoding is ASCII-only and cannot collide on case-insensitive filesystems. Its 251-byte limit leaves exactly room for `atomic_write_bytes`'s `.tmp` suffix. Code-point sweeps and boundary tests cover it.
- ✅ The format-1 pinning test, together with new pins in `format-digests.toml`, gives test-enforced evidence that format 2 loses no reference (45,555 references, same digest).
- ✅ `tasks/shared/ci_timing` still imports nothing from `baseline_inventory`; the macOS CPU rule reuses `macos_cpu_reason` without changing `measure:ci-run`.
- ✅ No new comment restates code or names a work item; the only one added (`.gitattributes`) records a real constraint. The figures in the PR description that can be checked (24 test files, 5 + 11 runs, 64 left out, 323 requests in the busiest hour) match the recorded data.

### General Findings

- 🔵 **Documentation**: The PR description says `tasks/measure.py` and `tasks/README.md` were "updated for the new options and checks". `measure:baseline-inventory` still takes the same four options; only the help text and docstring changed.
- 🔵 **Code Quality**: `write_inventory` in `ci_timing/baseline_inventory.py` is now called only by tests (and `baseline_coverage/saved_sets.py`'s test support), since production writes go through `inventory_texts` + `write_inventory_texts`.

### Additional Findings

- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:1074` — An unreadable inventory file reports its path twice, because the `except UnreadableBaselineInventoryError` re-wraps `_read_bytes`'s own refusal (code-quality)
- 🔵 `tasks/measure.py:4252` — The `--check` help text does not mention the stray-test-file refusal that the docstring and README describe (documentation)
- 🔵 `tasks/README.md:1246` — The README does not say that the committed inventory's sealed copies root is kept outside the repository, or that its GitHub originals expire from about late March 2027 (documentation)
- 🔵 `meta/measurements/PP-1014-baseline-inventory.md:1` — The generated index never names its generating task, its `--check` mode or where the per-leaf tests live (documentation)
- 🔵 `tasks/shared/baseline_inventory/verification.py:62` — The four-argument `RunsCheck` signature is a data clump that many checks only partly use; `_RuleEvidence` already bundles the same four values (code-quality)
- 🔵 `tasks/shared/baseline_inventory/window.py:156` — The merged-marker lookup is rebuilt in three places while `RecordedChoices._merged_markers()` stays private (code-quality)
- 🔵 `tasks/shared/baseline_inventory/window_rules.py:39` — "Does the run's ancestry contain the marker" is an inline comprehension in two modules rather than a `RunAncestry` query (code-quality)
- 🔵 `tasks/shared/baseline_inventory/copied_runs.py:72` — `CopiedRuns` carries a live `CommitAncestry` port, so `refuse_earlier_opening_runs` queries git from what reads as a pure check (architecture)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:1092` — The stored `file` field is fully derived yet must match exactly, so it adds no information (architecture)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:1019` — `write_inventory_texts` takes an inventory path whose name it ignores (architecture)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:925` — `InventoryTexts`/`texts()` now carry bytes, not text (standards)
- 🔵 `tasks/shared/ci_timing/baseline_inventory.py:979` — Leaves are paired with files by zipping against the dict's insertion order (code-quality)
- 🔵 `tasks/shared/baseline_inventory/window.py:139` — A positional `(fix, name, merge)` tuple indexed as `each[2]`, and a `CommitAncestry` named `port` (code-quality, standards)
- 🔵 `tasks/shared/baseline_inventory/window_rules.py:124` — `_RuleEvidence` is bound to `facts` and holds a field named `evidence`, which clashes with `SavedEvidence` (standards)
- 🔵 `tasks/shared/baseline_inventory/index_document.py:277` — `_improvement` also renders the cut-off, the listings and the slices (code-quality)
- 🔵 `tasks/README.md:1297` — The recorded-choices format is one paragraph of about 31 lines; a field table would read more easily (documentation)

---
*Review generated by /accelerator:review-pr*

## Inline Comments

### `tasks/README.md:1288-1295` — jj's 2 MiB snapshot limit is documented only in the PR description
**Severity**: major | **Confidence**: high | **Lens**: documentation, compatibility

🟡 **Documentation / Compatibility**

The largest per-leaf test file (about 2.2 MiB) is over jj's default `snapshot.max-new-file-size` of 2 MiB. Snapshotting it anew therefore needs `--config snapshot.max-new-file-size=32MiB`. Only the PR description and the plan say this. Nothing under `tasks/`, including this format-2 section, mentions it.

**Impact**: jj does not snapshot a new file over the limit; it only prints a warning. So someone who re-records the inventory into a revision that does not yet hold that test file can commit the inventory without it. Locally `--check` still passes, because the file is on disk, but a fresh checkout fails the digest read. The PR description will not be to hand when this happens.

**Suggestion**: Add a sentence to this paragraph saying that some test files exceed jj's default `snapshot.max-new-file-size`, so a regenerated inventory must be snapshotted with `--config snapshot.max-new-file-size=32MiB`. Alternatively, have the generator warn when it writes a test file over 2 MiB.

---

### `.gitattributes:6-12` — Two byte-compared files are not protected from line-ending conversion
**Severity**: minor | **Confidence**: high | **Lens**: compatibility

🔵 **Compatibility**

The new rules mark the inventory, its test files and the expected fixtures `-text`. Two other files whose bytes the code compares are left out:
- `meta/measurements/PP-1014-baseline-inventory.md`: `check_inventory_files` compares the index's bytes under `--check` (it is among `files.texts()`), just as it compares the inventory's.
- `tests/unit/tasks/fixtures/baseline-inventory/format-1-references.txt`: `test_format_1_references.py` compares `references_listing(...).encode()` with `read_bytes()`.

**Impact**: In a clone with `core.autocrlf=true`, `--check` reports the committed index as stale and the format-1 pinning test fails, although the inventory itself reads correctly. That undercuts the PR's claim that a fresh checkout regenerates the committed files byte for byte.

**Suggestion**: Cover every file the code byte-compares, not only the digest-checked ones. Consider `text eol=lf`, matching the notices rule above it: unlike `-text`, it also normalises a CRLF version that an editor might commit.

---

### `tasks/shared/baseline_inventory/regeneration.py:76-80` — Not every refusal carries the remedy kind the README promises
**Severity**: minor | **Confidence**: high | **Lens**: architecture, standards

🔵 **Architecture / Standards**

`tasks/README.md` says "Every refusal ends with what to do next, then `(remedy: <kind>)`". Only `BaselineInventoryRefusedError` subclasses add that ending. `_assembled` translates just `UnreadableRunnerOsError`, and `_read_as_named_run` in `copied_runs.py` is the only other translation point. Several other `ci_timing` refusals reachable from `inventory_files` escape unchanged and carry no remedy kind:
- `UnwritableBaselineInventoryError`, raised by `inventory_texts` → `leaf_file_name` (line 107);
- `DuplicateReferenceError`, `ReferencesDoNotSumError` and `UnreadableBaselineInventoryError`, raised by `BaselineInventory`'s validators during `assemble`.

The task handler then prints them as they are.

**Impact**: The remedy contract depends on every call site remembering to wrap, so each new `ci_timing` dependency is another gap in a guarantee the operator relies on.

**Suggestion**: Translate once, at the boundary. Wrap the body of `inventory_files` so that any `CiTimingRefusedError` that is not already a `BaselineInventoryRefusedError` maps to a default kind (STOP, say), and keep the specific wrappers only where another kind is meant. Alternatively, narrow the README's wording.

---

### `tasks/shared/baseline_inventory/pull_requests.py:177-184` — Helpers rely on the order of the check tuples and raise a bare ValueError otherwise
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, architecture

🔵 **Code Quality / Architecture**

`_saved_pull_request_of` raises a bare `ValueError` when a run has no `pull_request_evidence`. That cannot happen only because `refuse_unattributed_pull_request_runs` comes earlier in `RUNS_CHECKS`. `listing_completeness._request_of` likewise relies on `refuse_unlogged_evidence` running first in `INPUTS_CHECKS`. By contrast, `window_rules._naming_an_improvement` treats the same missing evidence as a domain refusal. Nothing in `verification.py` says that the order of the checks matters.

**Impact**: If the tuples are reordered, or a check is run on its own, a refusal that names its remedy turns into an unexplained `ValueError` traceback.

**Suggestion**: Have these helpers raise the domain refusal the earlier check would raise (for example `UnattributedPullRequestRunError`), so each check stands alone. Alternatively, make the phase boundary a type: after `INPUTS_CHECKS`, build a vouched evidence value whose listings have a non-optional `read` and whose pull-request runs map to their saved pull request.

---

### `tasks/shared/ci_timing/baseline_inventory.py:672-680` — Derived references cached in a PrivateAttr go stale on model_copy
**Severity**: minor | **Confidence**: high | **Lens**: architecture

🔵 **Architecture**

`references()` used to compute its result from `tests` on every call. It now returns `_references`, which the after-validator fills in once, and assigning it needs `pyrefly: ignore[read-only]`. Pydantic's `model_copy(update=...)` does not run validators again but does copy the private attributes. A copy with new `tests` or `lanes` therefore keeps the old references.

**Impact**: Every `baseline_coverage` module consumes this model. The tests already use the idiom (`_with_test` in `test_baseline_inventory.py` does `example.model_copy(update={"tests": ...})`). The first production use of it would judge coverage against the wrong references, and nothing would refuse.

**Suggestion**: Derive the references on demand; `_derived_references` is linear. Otherwise, make updates of `tests` or `lanes` through `model_copy` revalidate, or refuse them.

---

### `tasks/shared/baseline_inventory/saved_evidence.py:194` — A listing request's repository is parsed but never checked against the recorded repository
**Severity**: minor | **Confidence**: high | **Lens**: correctness

🔵 **Correctness**

`ListingRequest._parsed` captures the `repos/<owner>/<repo>` part of a listing read, but no check compares it with `choices.repository`. In `tasks/shared/baseline_inventory/`, `choices.repository` is used only to address run copies (`copied_runs.py`) and in the index text. `refuse_uncovered_listing_ranges`, `refuse_incomplete_listings` and the run-accounting checks look only at a slice's scope and its `created` range. The saved `_WorkflowRun` payload does not carry a repository either.

**Impact**: Suppose a slice lists another repository's runs, because of a fork or a mistyped repository in the operator script. It still counts as covering the required dates for its scope. `refuse_unfetched_listed_runs` and `refuse_unaccounted_listed_runs` would then pass without ever seeing this repository's runs.

**Suggestion**: Refuse any listing whose `ListingRequest.parse(read.request).repository != choices.repository`, either in `refuse_uncovered_listing_ranges` or in a small inputs check, with an EVIDENCE remedy.

---

### `tests/unit/tasks/shared/baseline_inventory/test_format_1_references.py:35-38` — The guards on the committed inventory skip silently if it goes missing
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

The pin on the real inventory's 45,555 references is wrapped in `skipif(not COMMITTED_INVENTORY.exists(), reason="no baseline inventory is committed ...")`. So are `test_the_committed_inventory_is_readable` and `test_the_committed_test_directory_holds_only_listed_files` (`test_baseline_inventory_task.py:365,374`), and `test_the_committed_choices_are_readable` (`test_choices.py:131`). This PR commits the inventory, so the reason for the skip no longer holds. `--check` against the sealed copies cannot run in CI, which leaves these tests as the only automated guards on the committed baseline.

**Impact**: If the inventory or the choices file is moved or deleted, or if `INVENTORY_FILE_NAME` or `MEASUREMENTS_RELATIVE` is renamed, these tests report as skipped instead of failing. The pin the PR description relies on would then guard nothing, and no one would be told.

**Suggestion**: Drop the `skipif` guards now that the files are committed, so a missing file fails the tests.

---

### `tasks/shared/ci_timing/baseline_inventory.py:901-902` — Three refusals in the format-2 reader and file-name codec have no test demanding them
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

None of these refusals is triggered by any test. A grep of `tests/` finds none of their messages:
- `it does not list its test files in leaf order` (here). `read_inventory` joins the leaf files in `test_files` order, so the order of the derived references depends on this guard. The parametrised `test_a_test_file_listing_out_of_step_with_the_lanes_is_refused` covers repeated, missing and unlaned leaves, but not order.
- `lists a test file for a leaf that cannot name one` (`_expected_test_file`, lines 1080-1087). This is the translation of a writer-side `UnwritableBaselineInventoryError` into a reader-side refusal.
- `it is longer than ... bytes` in `leaf_of_file_name` (line 214). Only the writer-side limit is tested. `leaf_of_file_name` also has no production caller.

**Impact**: Deleting or inverting any of these checks leaves the suite green, which falls short of the repository's strict-TDD rule.

**Suggestion**: Add three cases: an `edit_inventory` that reverses `test_files`, a lane and its `test_files` entry renamed to an over-long leaf, and an over-long name in the decoder's refusal cases. Separately, decide whether a decoder with no production caller should stay.

---

### `tasks/shared/baseline_inventory/saved_evidence.py:44-48` — Refusal remedies name an operator script that only a plan defines
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

Several remedies tell the operator to use "the operator script's reopened root", the operator script's `fetch_run`, `save_contending_jobs` or `save_pull_request`, or to restore from "the sealed root". They appear here and in `contending_runs.py`, `listing_completeness.py`, `run_accounting.py`, `scheduled_run.py` and `read_log_audit.py`. `tasks/README.md`, where this task's refusal vocabulary is documented, never mentions the operator script or the sealed and reopened roots. They are defined only in the PP-1027 plan under `meta/plans/`.

**Impact**: An operator who knows only the README cannot act on these refusals, and shipped messages come to depend on a planning document that may go stale.

**Suggestion**: Define the operator script and the sealed and reopened roots in the README's baseline-inventory section, or say where they are kept. Alternatively, reword the remedies in terms the README already defines: the copies root, the read log, `gh api --paginate --slurp`.

---

### `tasks/shared/baseline_inventory/choices.py:403-404` — The unreadable-choices message starts its remedy line with "; "
**Severity**: minor | **Confidence**: high | **Lens**: code-quality, standards

🔵 **Code Quality / Standards**

The problem list ends with `\n` and is followed by `f"; {_REMEDY}"`, so the rendered remedy line begins with a stray `; `, and the base class then appends ` (remedy: choices)`. Every other refusal in the package uses the one-line `<problem>; <what to do next>` form.

**Impact**: This is the main refusal an operator sees for malformed choices, and it reads as a formatting slip.

**Suggestion**: Drop the separator when the problems are on lines of their own, for example `f"{source} is not readable recorded choices:\n{problems}\n{_REMEDY}"`.

---

## Per-Lens Results

### Architecture

**Summary**: The structure holds up. Storage format 2 is kept apart from the in-memory BaselineInventory, the vouching checks are pure functions in a two-phase registry, and ci_timing does not depend on baseline_inventory. The weak points are seams: the remedy-kind translation is applied at scattered points, the registry depends on its order, CopiedRuns carries a live git port, and derived references are cached in a PrivateAttr.

**Comments**: regeneration.py:76-80 (minor) remedy-kind spot-wrapping; verification.py:78 (minor) the check registry depends on tuple order; copied_runs.py:72 (minor, medium) a live ancestry port in the snapshot; ci_timing/baseline_inventory.py:672-680 (minor) the PrivateAttr goes stale on model_copy; ci_timing/baseline_inventory.py:1019 (suggestion) write_inventory_texts ignores the name of the path it is given; ci_timing/baseline_inventory.py:1092 (suggestion) the stored `file` field is derived.

**General Findings**: saved_evidence.py mixes layout, GitHub DTOs and domain value types.

### Code Quality

**Summary**: Small, well-named modules, declarative check registration and enforced remedy kinds. Risks: a data clump in the check signature, an order dependency between checks, duplicated domain queries, and a 619-line saved_evidence.py.

**Comments**: verification.py:62-64 (minor) data clump; pull_requests.py:177-184 (minor) order dependency with a bare ValueError; window.py:156-160 (minor) merged-marker lookup duplicated; window_rules.py:39-43 (minor) contains-marker predicate duplicated; saved_evidence.py:1 (minor, medium) too many responsibilities; index_document.py:277 (suggestion) `_improvement` renders more than improvements; window.py:139-150 (suggestion) positional tuple and the name `port`; ci_timing/baseline_inventory.py:1074-1077 (minor) path reported twice; ci_timing/baseline_inventory.py:979-986 (suggestion) pairing relies on dict order; choices.py:403-404 (suggestion) "; " at the start of the remedy line.

**General Findings**: write_inventory is used only by tests.

### Test Coverage

**Summary**: Unusually thorough coverage: per-module unit tests, task-level tests over saved copies, and format-2 reader refusals, the codec and write order all tested. Gaps: three untested refusal branches, and silent skips on the guards of the committed inventory.

**Comments**: ci_timing/baseline_inventory.py:901-902 (minor) leaf-order refusal untested; :1080-1087 (minor) "cannot name one" untested; :214-215 (minor) decoder length limit untested; test_format_1_references.py:35-38 (minor) skipif on the committed inventory.

### Correctness

**Summary**: Writer, loader, naming, digests and every new check traced through their callers; the logic is sound, and the check order guarantees preconditions. One gap: a listing request's repository is never compared with the recorded repository.

**Comments**: saved_evidence.py:194 (minor) listing repository unchecked.

### Standards

**Summary**: Conventions followed closely (domain naming, `refuse_*` checks, no explanatory comments, format digests bumped). Small issues: remedies name an operator script defined only in a plan, some refusals lack the remedy ending, and a few naming and message-format inconsistencies.

**Comments**: saved_evidence.py:44-48 (minor) operator-script remedies; regeneration.py:107 (minor, medium) refusals without a remedy kind; choices.py:403-404 (minor) "; " at the start of the remedy line; ci_timing/baseline_inventory.py:925 (suggestion) InventoryTexts holds bytes; window.py:202 (suggestion) `port`; window_rules.py:124 (suggestion) `_RuleEvidence`/`facts`.

### Compatibility

**Summary**: Format bumps are sound: no format-1 file was ever committed, newer formats are refused with guidance, the names are ASCII-only and safe on case-insensitive filesystems, and output is written as bytes. Gaps: `.gitattributes` coverage, the inventory's coupling to its file name, and the jj snapshot limit.

**Comments**: .gitattributes:6-12 (minor) the index and the format-1 fixture are not `-text`; ci_timing/baseline_inventory.py:1090-1099 (minor) a copied or renamed inventory cannot be read (dropped: by design, see below); README.md:1276 (minor, medium) jj limit.

### Documentation

**Summary**: The README's format-2 description, remedy kinds, left-out reasons and digest notes are accurate against the code. Gaps: the jj snapshot limit and the sealed copies root's location and expiry are missing; the `--check` help text is stale; the index has no preamble; the PR description claims "new options".

**Comments**: README.md:1288-1295 (major) jj gotcha; README.md:1246-1250 (minor) copies root location and expiry; README.md:1297-1327 (suggestion) choices paragraph as a table; measure.py:4251 (minor) `--check` help; PP-1014-baseline-inventory.md:1-5 (minor) index preamble.

**General Findings**: the PR description claims new options.

### Findings dropped on verification

- Compatibility, `ci_timing/baseline_inventory.py:1090-1099`, "a copied or renamed inventory cannot be read": dropped as a defect. The coupling is deliberate and documented. `tasks/README.md` says "A copy of the inventory keeps its file name and its `<stem>/tests/` directory beside it", and the refusal message says the same. Only the architecture lens's narrower point, that the `file` field is redundant, is kept, as an additional finding.

---
*Review generated by /accelerator:review-pr*
