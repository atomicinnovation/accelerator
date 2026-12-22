---
type: "pr-review"
id: "327-review-1"
title: "[PP-1049] Check CI coverage against the baseline inventory"
date: "2026-12-22T10:55:51+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:327"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "standards", "usability", "documentation"]
review_number: 1
pr_number: 327
tags: []
last_updated: "2026-12-22T10:55:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #327 - [PP-1049] Check CI coverage against the baseline inventory

**Verdict:** COMMENT

`measure:check-coverage` is a well-built, carefully tested addition. Its core has no I/O and judges through an injected `CommitHistory`. `wiring.py` is the only place that builds the live pieces. The text report is rendered from the same versioned document `--json` prints. Refusals name their remedy and happen before any request. Tracing the judgement end to end found no logic error that lets coverage silently hold. The findings are about structure and robustness. Some judgement rules hang on free-text subject strings. Places are fixed to `main.yml` or a scheduled workflow. One counted-run rule has no test. The ledger parser reacts badly to small formatting slips. The `--removed`/`--renamed` help text says less than the README and the refusal message.

### Cross-Cutting Themes

- **`--removed`/`--renamed` are under-described at the point of use** (flagged by: usability, documentation, standards). `--help` gives only `<reference>=<commit>`. It says nothing of the `<leaf>|<os>|<identity>` form, the full SHA or the quoting `|` needs. Nothing says how a rename differs from a removal: only a removal lowers the expected lane count.
- **Inventory knowledge is re-derived in several modules** (flagged by: architecture, code-quality, standards). The runs the inventory drew from, the order of places, a reference's lane, the `_PIPELINES` phrase and the checkout-history adapter are each written out more than once. A change to the inventory's shape has to be found and made in several places.

### Strengths

- ✅ The core does no I/O. `judge_coverage` takes records, the parsed ledger and a `CommitHistory` protocol. `wiring.py` is the only place that builds the live pieces, and `test_imports.py` enforces that.
- ✅ The text report and `--json` both render the same versioned `CoverageDocument`, so they cannot drift apart.
- ✅ The Gate change template can now be parsed, and a test checks that its examples parse with no malformed finding, so the template and the parser stay in step.
- ✅ The judgement rules hold up: expected counts use sets, replacements that are already baseline references are not added, only accepted removals lower a count (renames do not), `has_commit` is checked before any ancestry query, and `Coverage.holds` matches the documented exit contract.
- ✅ The tests assert exact values. Named-commit judgement runs against real jj and git repositories. Each refusal test asserts `API requests: 0`. The report is pinned by golden fixtures. The fence guards and the README test were extended alongside the task.
- ✅ Every refusal and malformed-item message names its remedy. The flags match `measure:compare-ci`'s, and every empty report section prints `none`.

### Additional Findings

- 🟡 `tasks/shared/baseline_coverage/places.py:64` — Queries about the inventory and a second `Place` model live outside the shared inventory model (architecture)
- 🔵 `tasks/shared/baseline_coverage/wiring.py:10` — The checkout-history adapter and its refusal duplicate `baseline_inventory/wiring.py`'s (architecture)
- 🔵 `tasks/shared/baseline_coverage/coverage_document.py:226` — The runs the inventory drew from are rebuilt in two modules, and partly in a third (code-quality)
- 🔵 `tasks/shared/baseline_coverage/references.py:52` — The order of places is written out in three modules (code-quality)
- 🔵 `tasks/shared/baseline_coverage/references.py:172` — `LaneKey(leaf=reference.leaf, os=reference.os)` is repeated; a `reference.lane` would name it (code-quality)
- 🔵 `tasks/shared/baseline_coverage/gate_changes.py:258` — `_replacement` also parses the baseline reference, so its name misleads (code-quality)
- 🔵 `tasks/shared/baseline_coverage/gate_changes.py:405` — `_shape_problem` nests conditional expressions; guard clauses would read better (code-quality)
- 🔵 `tasks/shared/baseline_coverage/gate_changes.py:511` — Malformed entries are gathered by appending to a list shared across a comprehension (code-quality)
- 🔵 `tasks/shared/baseline_coverage/runs.py:113` — Two unrelated private `_Baseline` classes in one package (code-quality, standards)
- 🔵 `tasks/shared/baseline_coverage/places.py:26` — `_PIPELINES` is defined in both `places.py` and `gate_changes.py` (standards)
- 🔵 `tasks/measure.py:4224` — `_measurement` returns a path, not a measurement (standards)
- 🔵 `tasks/shared/baseline_coverage/observations.py:127` — No test covers reading a pipeline run's jobs that did not complete (test-coverage)
- 🔵 `tasks/shared/baseline_coverage/gate_changes.py:326` — No test reaches the lane-removal `on` guard, and the no-OS case's assertion cannot tell its two messages apart (test-coverage)
- 🔵 `tasks/measure.py:4423` — No task-level test uses the default checkout (`REPO_ROOT`) (test-coverage)
- 🔵 `tasks/shared/baseline_coverage/references.py:75` — A rejected named commit's reason appears under Missing references without saying it is about the commit (usability)
- 🔵 `tasks/shared/baseline_coverage/coverage_report.py:207` — With `--mapping`, the verdict line sits in the middle of the output, not at the end (usability)
- 🔵 `tasks/shared/baseline_coverage/runs.py:32` — The fetch remedy points at the whole README, not its "Fetching pull-request heads" section (usability)
- 🔵 `tasks/README.md:1316` — The synopsis uses `<run-ref>` without defining it (documentation)


## Inline Comments

### `tasks/shared/baseline_coverage/runs.py:80-90`

🟡 **Architecture**: Places are only `main.yml` or schedule-triggered workflows, which blocks experiments that restructure the pipeline

A run counts as a pipeline run only when its workflow path is exactly `.github/workflows/main.yml` with a `push`/`pull_request` event. Any other run that is not a `schedule`/`workflow_dispatch` run is listed apart. `Place` and `CheckMove.destination` share this two-way model. The baseline inventory assigns pipelines by event alone and records no workflow path for pipeline runs. So the fixed path is a rule this consumer applies that neither the inventory nor the shared model states.

**Impact**: Suppose a CI-speed experiment moves jobs into a separate `pull_request`/`push` workflow, or renames `main.yml`, which is the kind of change this tool exists to judge. That gate change cannot be written in the ledger. The new workflow's runs are never counted, so every moved check is reported missing. The failure is safe, but it blocks that whole class of experiment until `runs.py`, `places.py` and the ledger grammar are reworked.

**Suggestion**: Make the set of pipeline workflows data rather than a constant: either record it in the inventory, or let a gate change name additional pipeline workflows. Classify runs against that set. At minimum, state this limitation in the README.

---

### `tasks/shared/baseline_coverage/references.py:130-140`

🟡 **Test Coverage**: No test pins that a replacement must be found in a counted run

`_counted_sightings` deliberately ignores the inventory's source runs when it decides whether a gate change's replacement ran. No test has a replacement seen only in a source run. Every replacement test in `test_references.py` uses `LATER` commits, and in the task-level test the replacement is a new test absent from the baseline runs. If `_replacement_sighting`/`_replacement_not_found` called `self.shown.sightings_of_reference(...)` instead, the suite would stay green.

**Impact**: Take an entry `A by B` where B is itself a baseline reference that ran in a lane-source run before the baseline. That regression would accept the replacement on the evidence of the pre-baseline run alone and report `holds` while A is lost, which is exactly the failure this tool exists to catch. Check moves already have this guard (`test_a_moved_check_seen_only_in_a_source_run_is_not_moved`); references have no counterpart.

**Suggestion**: Add a counterpart to `test_references.py`. Use a lane-source run before the baseline that contains the replacement, and a ledger entry replacing another reference in that lane by it. Assert `MISSING`, with the reason `replacement ... not found in a counted run of push to main`.

---

### `tasks/shared/baseline_coverage/observations.py:43-49`

🟡 **Code Quality**: Whether a reading could hide something is decided by matching its display text

`ReadingNotReported.subject` is free text that `observations.py` builds for display: `"os"`, `"lanes"`, `"tasks"`, `f"lane {leaf} identities"`, `f"step {name} command"`. Three other modules then compare against copies of that text to decide whether a reading could hide a test or check:
- `checks._could_hide` uses the constants `_TASKS_READING = "tasks"` and `_STEP_COMMAND_READING = "step "` with `startswith`;
- `lane_counts._READINGS_HIDING_A_LANE` is `{"os", "lanes"}`;
- `references._readings_hiding` rebuilds `f"lane {lane.leaf} identities"`.

**Impact**: Rewording one description in `observations.py` would silently change which missing references and checks are explained. Nothing in the types would flag it, and only a test that covers that exact subject would notice.

**Suggestion**: Make the subject a small domain type: an enum of reading kinds (`OS`, `LANES`, `LANE_IDENTITIES`, `LANE_COUNT`, `TASKS`, `STEP_COMMAND`) plus an optional lane leaf or step name. Match on the type, and build the text only in `described` and the document.

---

### `tasks/measure.py:4341-4348`

🔵 **Usability / Documentation / Standards**: `--removed`/`--renamed` help gives less than the README and the refusal message

The help gives the syntax as `<reference>=<commit>`. The README and `UnreadableNamedCommitError` give `'<leaf>|<os>|<identity>=<commit>'`, require the full 40-character SHA, and say to quote the argument because of the `|`. An operator working only from `--help` will likely pass the value unquoted. The shell then reads the `|` as a pipe, so the error comes from the shell, not from the task's helpful refusal. `Repeatable.` also differs from the namespace's wording (`Repeat once per run.` / `Repeat for several.`).

**Suggestion**: Use the refusal's wording, e.g. `"A baseline reference an ordinary commit removed: '<leaf>|<os>|<identity>=<full commit SHA>' (quote it). Repeat for several."`, and the same for `renamed`.

---

### `tasks/measure.py:4316-4330`

🔵 **Correctness**: Repeating a `--run` judges that run twice and doubles the loss counts

`_records_and_unread` appends one record for each `--run` argument, and nothing in `run_standings` or `_compared_runs` removes repeats. With `--run 123/1 --run 123/1`, or `--run 123 --run 123/1` when attempt 1 is the latest, the run is classified and compared twice. Every fallen lane is then listed twice, and "Runs counted" and the JSON document's `losses.fallen_lane_counts` are doubled.

**Impact**: The exit status stays right, but the report and the versioned document overstate the losses.

**Suggestion**: Refuse repeated attempts the way `measure:compare-ci` does (`_refuse_repeated_runs`/`RepeatedRunError` in `ci_timing/comparison.py`), or remove duplicate records by `attempt_id_of` before `judge_coverage`.

---

### `tasks/shared/baseline_coverage/gate_changes.py:46`

🔵 **Correctness**: Ledger items are not trimmed, so a trailing space makes them malformed

`_fields_of` strips a field's text but passes item text from `_ITEM_LINE` (`(?P<item>.*)$`) unchanged, and the item readers split on single spaces. `  - ubuntu|task|lint:example in pull request ` (with a trailing space) is read with the scope `'pull request '` and rejected as no place. `... everywhere ` fails the same way.

**Impact**: An entry that looks valid is reported malformed, its item is dropped, and the run exits 1. The message is hard to act on because the offending space is barely visible, and editors and Markdown hard breaks commonly leave trailing spaces.

**Suggestion**: Strip each item when it is read (`_ItemLines(item["item"].strip())`), as field text already is.

---

### `tasks/shared/baseline_coverage/gate_changes.py:394-401`

🔵 **Correctness**: Prose after an entry's last field is reported as that field's last item continuing

Blank lines are skipped without resetting `current`, so any later unindented line that is not a bullet is attached to the last field. That covers a rationale paragraph, a note, or a `###` sub-heading. If the field has items, its last item is marked `continued`, dropped, and reported as continuing onto the next line. If the field is `none`, the prose is appended to its text and the field is reported as neither items nor none.

**Impact**: The entry is still flagged malformed, so coverage does not silently hold. But the message names the wrong item and the wrong cause, and a well-formed item is discarded.

**Suggestion**: End the current field at a blank line followed by an unindented line that is not a bullet, or report such text as its own problem (e.g. "text outside any field").

---

### `tasks/README.md:1352-1355`

🔵 **Documentation / Usability**: Nothing says how `--renamed` differs from `--removed`

This paragraph treats the two flags as interchangeable. The code does not. `lane_counts.py` lowers a lane's expected count only for accepted `REMOVED` commits, so a renamed test is still expected to count in its lane under its new name. Also, `--renamed` takes only the old reference, and nothing checks that the new name actually runs.

**Impact**: An operator who uses `--removed` for a rename lowers the expected count and could hide a real drop. An operator using `--renamed` may expect the new name to be checked, as the ledger's "references replaced" field checks a replacement.

**Suggestion**: Add a sentence such as: "A removal also lowers its lane's expected count; a rename does not, since the renamed test still runs in the lane, though its new name is not checked." Mirror it in the flags' help.

---

### `tasks/shared/baseline_coverage/named_commits.py:93-101`

🔵 **Usability**: A rejected named commit's reason gives no remedy, unlike every refusal

The rejection reasons are diagnoses only: `not reachable: the repository does not hold it`, `reachable from the baseline commit`, `reachable from no run in the set`. None says what to do next, though the equivalent run-level message in `runs.py` does ("fetch it as tasks/README.md describes"). They also say "reachable" where the README says "contains", and `not reachable: the repository does not hold it` mixes the two ideas.

**Impact**: A rejection makes coverage lost, and the operator has to go to the README to choose between fetching the commit, passing `--checkout`, naming a later run, or recording a gate change.

**Suggestion**: Add the remedy to each reason in the README's terms, e.g. `the checkout does not hold it; fetch it, or name a checkout with --checkout`, `no run in the set contains it; name a later run with --run`, `a CI change (...); record a gate change instead`.

---

## Per-Lens Results

### Architecture
**Summary**: Well-structured package: a functional core over an injected `CommitHistory`, one composition root in `wiring.py`, a thin shell in `measure.py`, and an acyclic dependency graph whose import fences are tested. The main concern is evolutionary: places are fixed to `main.yml` or schedule-triggered workflows. Inventory queries and the history adapter are duplicated outside the shared model.
**Comments**: runs.py:80-90 (major, medium) places fixed to main.yml or scheduled workflows; places.py:64-78 (minor) inventory queries and a second Place model outside the shared model; wiring.py:10-19 (minor) checkout-history adapter duplicated from baseline_inventory/wiring.py.

### Code Quality
**Summary**: Small modules named in the domain's language. The largest problems are matching on reading-subject display strings and several pieces of knowledge written out in more than one module.
**Comments**: observations.py:43-49 (major) hiding logic matches display strings; checks.py:30-31 (minor) string-prefix constants copy observations.py's text (folded into the observations comment); coverage_document.py:226-241 (minor) inventory source runs rebuilt in two modules; references.py:52-54 (minor) place ordering written out three times; references.py:172 (minor) a reference's lane built by hand in several places; gate_changes.py:258-259 (minor) misleading `_replacement` name; gate_changes.py:405-425 (minor) nested conditionals in `_shape_problem`; gate_changes.py:511-521 (minor) shared mutable malformed list; runs.py:113 (suggestion) two `_Baseline` classes.
**General**: (suggestion) CheckJudgement/ReferenceJudgement are wide records whose fields apply only to some accountings.

### Test Coverage
**Summary**: Strong test-first coverage with exact assertions, real jj and git repositories, and golden fixtures. A few branches survive mutation.
**Comments**: references.py:130-140 (major, high) no test pins that a replacement must be found in a counted run; observations.py:127-133 (minor) pipeline runs' jobs that did not complete are untested; gate_changes.py:326-332 (minor) no test reaches the lane-removal `on` guard; measure.py:4423 (minor) the default checkout is never used at task level.

### Correctness
**Summary**: Traced end to end; found no logic error that lets coverage silently hold. Three minor robustness issues.
**Comments**: measure.py:4316-4330 (minor) a repeated --run is judged twice; gate_changes.py:46 (minor) items not trimmed; gate_changes.py:394-401 (minor) prose after an entry's last field is misreported as a continued item.

### Standards
**Summary**: Follows the project's conventions closely: the mise registration, the fences, the errors/wiring layout, no `__init__.py` in tests, no comments.
**Comments**: measure.py:4341-4348 (minor) the help syntax and wording differ from the README; measure.py:4224 (suggestion) `_measurement` names a path; runs.py:113 (suggestion) two `_Baseline` classes; places.py:26 (suggestion) `_PIPELINES` defined twice.

### Usability
**Summary**: Good operator ergonomics, matching `measure:compare-ci`'s flags and failing fast with remedies. The rough spots are in the report.
**Comments**: named_commits.py:94-101 (minor) rejection reasons give no remedy; references.py:75 (minor) a rejected commit's reason appears without saying it is about the commit; coverage_report.py:207-215 (minor) with --mapping the verdict sits mid-output; measure.py:4341-4348 (minor) help omits the syntax and quoting; measure.py:4345-4348 (suggestion) --renamed takes only the old name; runs.py:32 (suggestion) the fetch remedy points at the whole README.

### Documentation
**Summary**: The README section's claims were checked against the code and hold. Small gaps remain.
**Comments**: measure.py:4341-4348 (minor) help is vaguer than the README; README.md:1316 (suggestion) undefined `<run-ref>`; README.md:1352-1355 (minor) nothing says how --renamed differs from --removed.

---
*Review generated by /accelerator:review-pr*
