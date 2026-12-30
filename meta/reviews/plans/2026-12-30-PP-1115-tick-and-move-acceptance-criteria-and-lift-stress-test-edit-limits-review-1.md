---
type: "plan-review"
id: "2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits-review-1"
title: "Plan Review: Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits Implementation Plan"
date: "2026-12-30T07:03:02+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
target: "plan:2026-12-30-PP-1115-tick-and-move-acceptance-criteria-and-lift-stress-test-edit-limits"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "usability", "standards"]
review_number: 1
review_pass: 2
tags: []
last_updated: "2026-12-30T07:04:31+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: Tick and Move Acceptance Criteria, and Lift the Stress-Test Edit Limits

**Verdict:** REVISE

The core is sound: the crate split follows the rules, the follow-up is written
before the source, and an undo that stops at the first file it cannot restore
keeps a moved criterion in at least one file. Ten major findings need a change
first. Most concern what surrounds the core: the text the skill follows, the
advice in messages, the error path, and tests that could not prove what they
claim.

The plan had been stress-tested before this pass (02d7966b).

### Cross-Cutting Themes

- **Recovery advice can cost data** (flagged by: safety, usability, correctness)
  — `jj restore` in the skill, a deletion advised by the duplicate message, and a
  restore message that claims more than was checked.
- **The skill can change what the user did not see** (flagged by: usability,
  safety) — frontmatter repairs after a tick, and field values missing from the
  stress test's summary.
- **The code sketch and the prose disagree** (flagged by: code quality,
  correctness, architecture) — the `--push` branch, a request type that allows an
  impossible case, and a refusal that does not say which item it means.

### Tradeoff Analysis

- **Real commands vs simulated ones in evals**: test coverage wants a real file to
  compare; the existing evals simulate every call. The four stress-test evals that
  edit a file run the real commands on a scratch copy, the others stay as they are.

### Findings

#### Major

- 🟡 **Code Quality**: The refusal type does not say which item it concerns or
  how it reaches the exit code
  **Location**: Phase 1, Section 1 (`CriteriaRefusal`); Phase 1, Section 4
  (snippet); Phase 2, Section 1 (`move_criteria`)
  `CriteriaRefusal` is never written out; the plan says only that it carries
  what its message needs and that `work-cli` adds the item's name. In
  `move_criteria`, a missing section or a misplaced result can concern either
  the source or the follow-up, and `work-cli` cannot tell which from the
  returned error unless the variant says so.
- 🟡 **Code Quality**: `try_run` absorbs a seven-step move although it is already
  near the length limit
  **Location**: Phase 2, Section 3: The command
  Phase 2 says that with a `move`, `try_run` performs seven steps: request
  checks, follow-up existence, same-file detection, two locks, two reads,
  computing both changes and an undoable write. `try_run` in
  `cli/work-cli/src/update.rs` is already about 95 lines and handles key
  validation, `--accept-rewrite`, `--push`, locking, field edits and writing.
- 🟡 **Test Coverage**: The bare-file-name `--push` test cannot be written in
  `cli_update.rs`
  **Location**: Phase 1, Section 4: The request file and `--criteria` (tests in
  `cli_update.rs`)
  The plan puts a test in `cli_update.rs` that a bare file name with `--push`
  updates the remote and then the file. That suite runs the built binary, and
  the header of `cli/work-cli/tests/cli_update_push.rs` states that
  `accelerator-work` is bin-only, so `tracker.update`'s branches are unreachable
  from a subprocess.
- 🟡 **Test Coverage**: Evals 16, 17 and 21 have no stated oracle for 'nothing
  else changed'
  **Location**: Phase 4, Section 2: Fixtures and evals; Running the evals
  Evals 16, 17 and 21 must show that the agreed sections and fields changed and
  everything else stayed byte for byte. The running instructions say every
  `accelerator` call is simulated, so `work update` changes no field in the
  scratch file and the validator's verdict is invented.
- 🟡 **Test Coverage**: No deterministic test that a move locks the follow-up
  before reading it
  **Location**: Phase 2, Section 3: The command
  The recording-lock test covers only the order inside `lock_in_order`. The only
  test of the command's own locking is two opposite moves run at the same time.
- 🟡 **Safety**: The skill still advises `jj restore`, which can erase a moved
  criterion from both items
  **Location**: Phase 3, Section 1: The skill text (Step 5)
  Step 5 of `/update-work-item` tells the user, when a label or H1 Edit fails,
  "To revert, run: jj restore <filename>"
  (`skills/work/update-work-item/SKILL.md:273-276`). The plan rejects a VCS
  restore for the CLI's duplicate message because it loses uncommitted edits,
  but its list of skill changes leaves this sentence in place.
- 🟡 **Safety**: The duplicate message can tell users to delete content that is
  not a copy
  **Location**: Phase 2, Section 2: Changing two files together
  (E_CRITERION_DUPLICATE message)
  `E_CRITERION_DUPLICATE` advises deleting the criterion from the follow-up and
  running the move again, since an interrupted move can be the cause. The
  refusal compares only the text up to the first nested list or code block, and
  ignores the box.
- 🟡 **Safety**: The US$25 stop has no shared record across the two phases
  **Location**: Running the evals, step 5
  The limit covers phases 3 and 4 together, and the plan lets phase 4 run in
  parallel with the others and land as its own pull request. It asks for "a
  running total" but names no place to keep it.
- 🟡 **Usability**: A tick or move can trigger frontmatter repairs the user never
  saw
  **Location**: Phase 3, Section 1: The skill text (Step 5, validation)
  `/update-work-item` ends by validating the file, and on any violation it is
  told to "fix the frontmatter before completing"
  (`skills/work/update-work-item/SKILL.md:284-292`). Phase 3 keeps that rule and
  extends validation to the follow-up of a move.
- 🟡 **Usability**: The plan does not say the skill shows the request file's
  format
  **Location**: Phase 3, Section 1: The skill text (Step 5, the request file)
  The planned Step 5 tells the model to "write the request to a scratch file",
  copying entries from the listing. It never says that the skill text shows the
  request object: the keys `tick`, `untick` and `move`, with `to` and `criteria`
  inside `move`.

#### Minor

- 🔵 **Architecture**: The write order that prevents losing a criterion is owned
  by the command layer and not pinned by a test
  **Location**: Phase 2, Sections 2 and 3: Changing two files together / The
  command
  The plan says the follow-up must be written before the source, because the
  other order could lose a criterion. But `apply_in_order` takes a generic slice
  of changes, so the order is chosen by `try_run` in `work-cli`, which also
  holds the rest of the seven-step move workflow.
- 🔵 **Architecture**: Phase 4 is listed as needing nothing, but takes two rules
  from phase 3
  **Location**: Phase 4, Section 1: The skill text; Implementation Approach:
  Phases, order and landing
  Phase 4 is said to need nothing, to run in parallel and possibly to land
  first. Yet its skill text defines the `parent` rule and the shell-quoting rule
  only by reference: "with the rule of phase 3" and "as phase 3 does".
- 🔵 **Architecture**: `change_criteria` can be given moves it cannot carry out
  **Location**: Phase 2, Section 1: The rules of a move
  Phase 2 adds `moves` to `CriteriaRequest`, but `change_criteria` from phase 1
  still accepts that type and returns a single document. A request with moves
  can therefore be passed to the function that has nowhere to put them, and the
  plan does not say what happens then.
- 🔵 **Code Quality**: The `try_run` snippet omits the push branch and
  contradicts the `apply_fields` signature
  **Location**: Phase 1, Section 4: The request file and `--criteria` (code
  snippet)
  The snippet returns `write(&args.path, ...)` whenever there is no criteria
  request. Today that path must first collect `PushedFields` from the mapping
  and call `push_update` when `--push` is set, and the snippet shows no such
  step.
- 🔵 **Code Quality**: `change_criteria` accepts a request whose moves it cannot
  carry out
  **Location**: Phase 2, Section 1: The rules of a move
  Phase 2 adds `moves` to `CriteriaRequest`, but `change_criteria`, which
  returns a single document, still takes that whole type. A request with moves
  passed to it can only be ignored or fail at run time, and the plan does not
  say which.
- 🔵 **Code Quality**: Several names need comments because they do not say what
  they hold
  **Location**: Phase 1, Section 1: The criteria rules (types)
  `Criterion::lines` is a `Range<usize>` of byte offsets, not line numbers, and
  `BoxMark::at` needs a doc comment to say it is the byte between the brackets.
  One concept also has four names: `TickBox` for the state, `BoxMark` for the
  box, `mark` for the field and `box` in the JSON.
- 🔵 **Code Quality**: The new `write` helper repeats `store_beside` and
  `work_dir_of`
  **Location**: Phase 1, Section 4: The request file and `--criteria` (the
  `write` helper)
  The plan adds a helper to `update.rs` that opens a store at the file's
  directory. `cli/work-cli/src/sync_author.rs` already has private
  `work_dir_of(path)` and `store_beside(path)`, which do exactly this.
- 🔵 **Test Coverage**: `E_MOVE_RESTORE_INCOMPLETE` is never tested as the user
  sees it
  **Location**: Phase 2, Sections 2 and 3: Changing two files together; The
  command
  The adapter tests prove that `apply_in_order` returns `RestoreIncomplete`, but
  no listed test covers its translation into the exit code, the code word, the
  names of the files left changed and the recovery advice. The command tests
  cover 'every remaining refusal, with both files unchanged', which excludes
  this case by definition.
- 🔵 **Test Coverage**: The listing contract test can pass without finding any
  listing
  **Location**: Phase 3, Section 3: The contract test
  The new test holds 'a prompt that quotes a criteria listing' to the CLI's keys
  and `box` values. The plan does not say how a listing is recognised or require
  that at least one is found.
- 🔵 **Test Coverage**: No eval covers unticking or the skill's handling of a
  changed criterion
  **Location**: Phase 3, Section 2: Evals
  Unticking is one of the three abilities the skill gains, yet evals 5 to 11
  only tick, move or set `parent`. The new rule after `E_CRITERION_CHANGED`
  (offer to list and preview again, never retry unasked) has no eval either, and
  the plan notes that no eval quotes a refusal.
- 🔵 **Test Coverage**: The stated precedence of refusals has no test
  **Location**: Refusals; Phase 1, Section 4; Phase 2, Section 3
  The plan promises that when several refusals apply, the first in the table is
  reported, and that existing errors such as a bad `--set` key come before any
  criterion is looked at. The listed tests trigger each refusal alone, or check
  only that the file is unchanged.
- 🔵 **Correctness**: The 'same check' does not refuse a follow-up without
  frontmatter
  **Location**: The command's interface / Refusals; Phase 2, Section 3: The
  command (step 5)
  The plan holds the follow-up's frontmatter 'to the same check' as the source,
  'so a move never writes into a file that is not a work item'. That check
  accepts a file with no frontmatter: `document::split` returns it as all body,
  and `parse_frontmatter` turns empty frontmatter into an empty `Mapping`.
- 🔵 **Correctness**: The try_run snippet drops the --push branch
  **Location**: Phase 1, Section 4: The request file and --criteria (try_run
  snippet)
  In the snippet, a call without a criteria request returns straight away with
  `write(&args.path, &document::render(...)?)`. Today `try_run` first collects
  `pushed_fields` from the edited mapping and, with `--push`, returns through
  `push_update`, which updates the remote before writing locally.
- 🔵 **Correctness**: The read-back check misses content absorbed after a nested
  list
  **Location**: Phase 2, Section 1: The rules of a move (Reading back)
  The read-back compares each criterion's text and box and the section's end. A
  criterion's text stops at its first nested list or code block, so content that
  becomes part of a criterion after that point goes unseen.
- 🔵 **Correctness**: An undone move can carry the wording the skill reads as
  'the change is in place'
  **Location**: Phase 3, Section 1: The skill text; Phase 2, Section 2: Changing
  two files together
  The skill treats a message that the file 'was replaced but may not survive a
  crash' as an exception to 'a non-zero exit means nothing was written'.
  `ItemChangeFailure::Undone` carries the `StoreError` as its cause, and for a
  move that cause can be `NotDurable`, whose text is that same sentence.
- 🔵 **Correctness**: The restore-incomplete message states something that is not
  always true
  **Location**: Phase 2, Section 2: Changing two files together (message of
  E_MOVE_RESTORE_INCOMPLETE)
  The message of `E_MOVE_RESTORE_INCOMPLETE` always says that the follow-up
  holds the criterion and that the source is to be compared with it. Undo rule 3
  also yields this failure when the follow-up was changed by another process, is
  gone or cannot be read.
- 🔵 **Safety**: A non-durable undo of the source counts as restored, so a power
  loss can remove the criterion from both files
  **Location**: Phase 2, Section 2: Changing two files together (Undo, step 2)
  The undo treats a file as restored when it reads back as the original,
  "whatever the write returned". If the source's write and its undo both return
  NotDurable, the source's directory entry may not be on disk.
- 🔵 **Safety**: The incomplete-restore message states that the follow-up holds
  the criterion when it may not
  **Location**: Phase 2, Section 2: Changing two files together
  (E_MOVE_RESTORE_INCOMPLETE message)
  The message always says that the follow-up holds the criterion. Undo step 3
  also leaves a file that another process changed, that is gone or that cannot
  be read.
- 🔵 **Safety**: After a 'replaced but may not survive a crash' failure, labels
  and H1 are left out of step
  **Location**: Phase 3, Section 1 (Step 5) and Phase 4, Section 1 (rule 2)
  `work update` can exit non-zero with the new content in place (NotDurable).
  Phase 3 says to relay the message and stop.
- 🔵 **Safety**: The stress-test confirmation does not show exact field changes
  or check for a changed file
  **Location**: Phase 4, Section 1: The skill text (Capturing Changes)
  The skill may now change the title, status, parent and every section, but its
  confirmation still follows a free-form list of issues. The plan does not
  require old and new field values in that summary.
- 🔵 **Safety**: A field change drops frontmatter comments, despite the 'byte for
  byte' promise
  **Location**: Phase 4, Section 1: The skill text (rule 1)
  The new stress-test rules say that everything not agreed "stays byte for
  byte". Any field change goes through `accelerator work update`, which
  re-serialises the frontmatter: the research records that this drops comments
  and adds quotes, and that `cli_update.rs` pins the loss.
- 🔵 **Usability**: Refusals the listing already reveals would come only after
  the user confirms
  **Location**: Phase 3, Section 1: Criterion operations (3.5)
  The skill's rules cover a text that matches nothing and boxless criteria under
  "all". They do not say what to do when the user names a boxless criterion
  directly, gives a number that does not exist, moves and ticks one criterion,
  or moves to a follow-up that is the source, lacks the section or already holds
  the text.
- 🔵 **Usability**: Running the skill without an operation still offers only
  fields
  **Location**: Phase 3, Section 1: The skill text (Step 3 and section 3.5)
  Step 3 of `/update-work-item` says that with no operation given, it shows the
  frontmatter and asks "which field(s) to change" (`SKILL.md:90-92`). The plan
  does not change that text.
- 🔵 **Usability**: The existing "jj restore" advice becomes wrong once criteria
  are in the same call
  **Location**: Phase 3, Section 1: Step 5 (failed body sync)
  When a label or H1 edit fails, `/update-work-item` prints "frontmatter updated
  but body sync failed … To revert, run: jj restore <filename>"
  (`SKILL.md:273-276`). The plan keeps this message, although the same call can
  now have ticked criteria or moved one to another file.
- 🔵 **Usability**: Most refusals have a cause but no planned remedy
  **Location**: The command's interface: Refusals
  The refusal table gives a code and a condition, and asks each message to name
  the item and the cause. Only `E_CRITERION_DUPLICATE` and
  `E_MOVE_RESTORE_INCOMPLETE` have planned advice, yet a manual check expects
  every message to say "what to do without reading the source".
- 🔵 **Usability**: The help text for the request file is not specified
  **Location**: Phase 1, Section 5 and Phase 2, Section 4: Pinned surfaces and
  changelog
  The plan updates the help golden file but does not say what `--criteria` help
  must contain. `create-batch --manifest` documents its whole JSON format in
  help (`cli/work-cli/src/cli.rs:454-459`).
- 🔵 **Usability**: A criterion the user named can disappear from the preview
  without a word
  **Location**: Phase 3, Section 1: Criterion operations (3.5), rule 5
  Rule 5 leaves out ticks already in the wanted state and speaks only when
  nothing is left. For fields, the skill already says so when it skips one of
  several: "status is already 'ready' — skipping" (`SKILL.md:182-185`).
- 🔵 **Standards**: Exit 1 for collisions, stale previews and incomplete restores
  departs from the exit-code taxonomy
  **Location**: Implementation Approach: Refusals
  The plan gives exit 1 to `E_CRITERION_DUPLICATE`, `E_CRITERION_CHANGED` and
  `E_MOVE_RESTORE_INCOMPLETE`. `cli/work-cli/src/exit_codes.rs` says
  `E_ID_TAKEN` exits 4 "as every other collision does", and gives 4 to
  `E_REKEY_PREVIEW_STALE` and `E_REKEY_RESTORE_INCOMPLETE`;
  `retirement-incomplete` exits 71.
- 🔵 **Standards**: The exit-code reference and help text updates are incomplete
  **Location**: Phase 1, Section 5: Pinned surfaces and changelog
  The plan adds the refusals to `exit_codes.rs` and updates the help golden, but
  leaves out neighbouring text that the change makes incomplete or wrong.
  `exit_codes.rs` lists the commands that never read the ID scheme (`show`,
  `diff`, `update`, `template-hints`, `link-external-id`), and `criteria`
  belongs there.
- 🔵 **Standards**: Eval 15's name still states the removed limit, and the new
  evals have no names
  **Location**: Phase 4, Section 2: Fixtures and evals
  Every eval in the stress-test skill's `evals.json` has a descriptive `name`.
  Eval 15 is called `edit-targets-only-owned-sections`, which is the limit this
  phase removes.
- 🔵 **Standards**: Adding the template makes a guard's description of this skill
  untrue
  **Location**: Phase 4, Section 3: Guards, tests first
  The docstring of `tests/unit/tasks/test_skill_frontmatter_validation.py` says
  seven in-scope skills, `stress-test-*` among them, "carry no emission marker"
  and are held only by the closed list. One of its markers is `accelerator
  config template `, which phase 4 adds to `stress-test-work-item`.
- 🔵 **Standards**: `/refine-work-item` cites the old `parent` rule as shared
  with `/update-work-item`
  **Location**: Phase 3, Section 1: The skill text (the `parent` rule)
  `skills/work/refine-work-item/SKILL.md:516-517` says to canonicalise `parent`
  to a zero-padded string "(same as `/update-work-item`), e.g. `"1"` →
  `"0001"`".

#### Suggestions

- 🔵 **Architecture**: A second undo mechanism with different guarantees in the
  same crate
  **Location**: Phase 2, Section 2: Changing two files together
  `item_changes.rs` adds a second all-or-nothing file mechanism to
  `work-adapters` beside `retirement.rs`. The two differ on purpose: the new one
  also restores the write that failed, which matters for
  `StoreError::NotDurable`, and it stops at the first unrestored file.
- 🔵 **Code Quality**: Use the existing rollback vocabulary for the new failure
  type
  **Location**: Phase 2, Section 2: Changing two files together
  `ItemChangeFailure { Undone, RestoreIncomplete }` describes the same two
  outcomes as the existing `RetirementFailure { RolledBack, RestoreIncomplete }`
  in the retirement code, with one of the two names changed. The undo rules
  differ on purpose: the new code also examines the failed write and stops at
  the first file it cannot restore.
- 🔵 **Code Quality**: Collapse the repeated `UpdateArgs` test literals instead
  of adding a field to each
  **Location**: Phase 1, Section 4: The request file and `--criteria`
  (`UpdateArgs`)
  The plan says the seven places in `update.rs` that build `UpdateArgs` gain the
  `criteria` field. Two of them, `pushing_nothing_else` and `accepting`, use
  `..update_args(...)` and need no change.
- 🔵 **Test Coverage**: Use exact binary matchers in the filters
  **Location**: Phase 2: Success Criteria, Automated Verification
  The filters use `binary(criteria)`, `binary(item_changes)` and similar.
  `tasks/README.md` and `cli/.config/nextest.toml` describe the bare form as a
  substring match and use `binary(=name)` throughout.
- 🔵 **Correctness**: An empty `- [ ]` at the end of a file without a newline has
  no box
  **Location**: Current State Analysis (pulldown-cmark facts); Phase 1, Section
  2: Reading criteria from Markdown
  The plan says that `- [ ]` with nothing after it is a criterion with a box and
  an empty text. In pulldown-cmark 0.13.6, `scan_task_list_marker` needs a
  whitespace byte after `]` and returns no marker at the end of the input.
- 🔵 **Usability**: The final question does not show the field values it will
  write
  **Location**: Phase 4, Section 1: The skill text (Capturing Changes)
  `/stress-test-work-item` can now change the title, the status and any other
  field, but its summary keeps the form "[Issue]: [What needs to change]". The
  refusal of an `id` change and the warning about `date` are among the edit
  rules, so they come after the user has said yes.
- 🔵 **Standards**: A doc comment in the sample code stands in for a clearer name
  **Location**: Phase 1, Section 1: The criteria rules
  The sample code has `pub at: usize` with the comment "The byte between the
  brackets." CLAUDE.md treats comments as a last resort and asks for them to be
  actively removed from plans where a better name would do.

### Strengths

- ✅ The layering needs no new crate edge and no change to `cli/pup.ron`.
- ✅ The follow-up is written first, and a failed write is undone as well.
- ✅ Frontmatter that is not canonical keeps its bytes when only criteria change.
- ✅ No criterion text appears on a command line.
- ✅ Phases 1 and 2 need no eval run, and phases 3 and 4 land with theirs.

### Recommended Changes

1. **Make every recovery message say only what is known** (addresses: the `jj
   restore`, duplicate and restore findings)
2. **Limit frontmatter repairs to what the run caused** (addresses: repairs the
   user never saw)
3. **Show the request format in the skill, and run it through the binary**
   (addresses: the request file's format)
4. **Write out the refusals and split `try_run`** (addresses: the code-quality
   majors)
5. **Give the evals an expected file, the move's lock a test without chance, and
   the push test a place where it can run** (addresses: the test majors)
6. **Keep one spending record** (addresses: the US$25 stop)

## Per-Lens Results

### Architecture

**Summary**: The crate split is sound. Rules sit in `work` behind a
`CriteriaReader` port, Markdown reading sits in `work-adapters`, and wiring sits
in `work-cli`. It needs no new crate edge and no change to pup.ron. The phase
order and the pull request split work with the digest guards as they stand. The
weaker points are the move's main safety rule, which lives in the command layer
where no planned test pins it, and wording shared by phases 3 and 4, which the
plan treats as fully independent.

**Strengths**:

- The `CriteriaReader` port lets `work` reason about byte ranges without
  importing `document`. This satisfies `work_domain_imports_only_permitted` in
  cli/pup.ron and ADR-0069 rule 1, and `work-adapters` already depends on
  `document`, so the crate-dependency lint sees no new edge.
- Numbering, matching, box state and layout move from skill prose into the CLI,
  as ADR-0045 asks. The listing's output is also the request's input, and a
  round-trip test covers that contract.
- The two-file change uses the existing `ExclusiveLock`, `FileReader` and
  `AtomicWrite` ports, so failures can be injected without a real filesystem. It
  keeps the global lock order of cli/corpus/src/lock.rs.
- Writing the follow-up first, stopping the undo at the first unrestored file,
  and handling `NotDurable` are explicit failure-mode decisions, with a table of
  what each interruption leaves on disk.
- Phases 1 and 2 touch no guarded skill file, so they stay green without paid
  runs. Phases 3 and 4 each land skill text, evals, benchmark and guard entries
  in one commit, which matches how `stale_digest` and `test_evals_structure.py`
  work. Phases 1 and 2 remain useful by hand if the eval budget runs out.

**Findings**:

- 🔵 **The write order that prevents losing a criterion is owned by the command
  layer and not pinned by a test** (minor, high confidence; Phase 2, Sections 2
  and 3: Changing two files together / The command)

  The plan says the follow-up must be written before the source, because the
  other order could lose a criterion. But `apply_in_order` takes a generic slice
  of changes, so the order is chosen by `try_run` in `work-cli`, which also
  holds the rest of the seven-step move workflow. The planned `item_changes`
  tests only prove that a given slice is applied in its given order. The command
  test with a symlinked source also passes with the order reversed: the source
  write is then refused first and both files are still unchanged. In the
  retirement model, the adapter builds and orders the steps itself (`steps` in
  `cli/work-adapters/src/retirement.rs`), and ADR-0053 wants the command layer
  thin.

  **Impact**: A later edit could swap the two entries with every planned test
  still green, and an interrupted move could then leave the criterion in neither
  file.

  **Suggestion**: Give `work-adapters` a move-specific entry point with named
  `source` and `follow_up` arguments that fixes the write order (and ideally
  does the lock, read and write sequence) over the injected ports. Have the
  recording-store test assert, through that entry point, that the follow-up is
  written first.

- 🔵 **Phase 4 is listed as needing nothing, but takes two rules from phase 3**
  (minor, high confidence; Phase 4, Section 1: The skill text; Implementation
  Approach: Phases, order and landing)

  Phase 4 is said to need nothing, to run in parallel and possibly to land
  first. Yet its skill text defines the `parent` rule and the shell-quoting rule
  only by reference: "with the rule of phase 3" and "as phase 3 does". The two
  `SKILL.md` files will hold separate copies of rules that are still open to
  correction by phase 3's eval 11 and phase 4's eval 17. Both phases also edit
  `tests/integration/evals/test_work_skill_eval_contract.py`, which the list of
  shared files leaves out.

  **Impact**: If one phase's runs show that a shared rule needs rewording after
  the other phase is frozen, the plan's own rule requires every new or changed
  eval of that other phase again, at US$6 to US$8. Otherwise the two skills
  diverge.

  **Suggestion**: Write the exact shared wording for `parent` and quoting into
  the plan, or settle it as a step before either phase's runs. Run evals 11 and
  17 before the rest of either phase, and add the contract test to the
  shared-file list.

- 🔵 **`change_criteria` can be given moves it cannot carry out** (minor, high
  confidence; Phase 2, Section 1: The rules of a move)

  Phase 2 adds `moves` to `CriteriaRequest`, but `change_criteria` from phase 1
  still accepts that type and returns a single document. A request with moves
  can therefore be passed to the function that has nowhere to put them, and the
  plan does not say what happens then. Only the dispatch in `work-cli` keeps the
  two cases apart.

  **Impact**: The pinned public API of `work` allows an invalid combination,
  where a caller could have moves dropped silently instead of getting a compile
  error.

  **Suggestion**: Keep `CriteriaRequest` as ticks and unticks only. Give
  `move_criteria` its own type, for example `MoveRequest { changes:
  CriteriaRequest, moves: Vec<CriterionReference> }`. Phase 1's type and
  signature then stay unchanged in phase 2.

- 🔵 **A second undo mechanism with different guarantees in the same crate**
  (suggestion, medium confidence; Phase 2, Section 2: Changing two files
  together)

  `item_changes.rs` adds a second all-or-nothing file mechanism to
  `work-adapters` beside `retirement.rs`. The two differ on purpose: the new one
  also restores the write that failed, which matters for
  `StoreError::NotDurable`, and it stops at the first unrestored file.
  `roll_back` in retirement undoes only the steps before the failure and carries
  on past unrestored files. The plan calls retirement the model but does not
  record these differences or say whether retirement should gain the
  `NotDurable` handling.

  **Impact**: A maintainer may merge the two and lose a guarantee, or assume
  retirement already handles a replaced-but-not-durable write.

  **Suggestion**: Add a sentence to the plan saying why the two stay separate,
  and record the retirement gap as a follow-up work item. Do not widen this item
  to fix it.

### Code Quality

**Summary**: The layering is sound: pure rules in `work`, Markdown reading in
`work-adapters`, wiring in `work-cli`. The weak spots are where the pieces meet.
The refusal type has no specified way to say which of two items it concerns or
to reach the exit-code path, `try_run` is asked to absorb a second workflow when
it is already near clippy's length limit, and the phase 1 snippet does not fit
the function it changes. The remaining findings are about type shape, naming and
reuse.

**Strengths**:

- The criteria rules are pure functions over strings with an injected
  `CriteriaReader`, so they can be tested without files or a Markdown parser.
- `CriterionReference` models the three ways of naming a criterion as an enum,
  so mixed forms cannot be represented after parsing.
- Extracting the field edits from `try_run` is planned as a separate refactoring
  with existing tests green, before any behaviour is added.
- The two-file change takes `FileReader`, `AtomicWrite` and `ExclusiveLock` as
  ports, so every failed write can be simulated without a real file system.
- The plan forbids work item and phase references in tests and comments, in line
  with the repository's rules.

**Findings**:

- 🟡 **The refusal type does not say which item it concerns or how it reaches the
  exit code** (major, high confidence; Phase 1, Section 1 (`CriteriaRefusal`);
  Phase 1, Section 4 (snippet); Phase 2, Section 1 (`move_criteria`))

  `CriteriaRefusal` is never written out; the plan says only that it carries
  what its message needs and that `work-cli` adds the item's name. In
  `move_criteria`, a missing section or a misplaced result can concern either
  the source or the follow-up, and `work-cli` cannot tell which from the
  returned error unless the variant says so. The snippet's
  `change_criteria(...)?` also cannot add the name: a `From<CriteriaRefusal> for
  TryRunError` conversion has no access to the path. The existing `From<String>`
  route ends in `RunOutcome::Failed`, which always exits 1, so
  `E_CRITERIA_REQUEST` (exit 2) needs `TryRunError::Refused(Refusal)`, which the
  plan does not mention.

  **Impact**: A refused move can name the wrong file, and the implementer has to
  design the error path during implementation, with a risk of losing the exit
  code 2.

  **Suggestion**: Write out the `CriteriaRefusal` variants in the plan. Give
  those that can concern either document a field such as `item: MovedItem {
  Source, FollowUp }`. State one explicit mapping in `work-cli`, for example
  `criteria_refusal(&refusal, source, follow_up) -> Refusal`, used through
  `map_err` and returned as `TryRunError::Refused`. Reword the doc comment on
  `RunOutcome::Refused`, which today describes only the identity run of
  `--push`.

- 🟡 **`try_run` absorbs a seven-step move although it is already near the length
  limit** (major, high confidence; Phase 2, Section 3: The command)

  Phase 2 says that with a `move`, `try_run` performs seven steps: request
  checks, follow-up existence, same-file detection, two locks, two reads,
  computing both changes and an undoable write. `try_run` in
  `cli/work-cli/src/update.rs` is already about 95 lines and handles key
  validation, `--accept-rewrite`, `--push`, locking, field edits and writing.
  The `cli` workspace enables clippy's `pedantic` group, whose `too_many_lines`
  lint defaults to 100 lines. Only the field edits are planned for extraction.

  **Impact**: One function would hold four workflows with different locking and
  writing rules, which is hard to follow and likely to fail `cli:check`, forcing
  an unplanned restructuring late in phase 2.

  **Suggestion**: Plan the split now. Keep `try_run` as validation plus
  dispatch, and give each workflow its own function, for example `update_item`
  (today's path plus ticks) and `move_to_follow_up` (the seven steps). Both can
  share `apply_fields` and one helper that reads an item and checks its
  frontmatter.

- 🔵 **The `try_run` snippet omits the push branch and contradicts the
  `apply_fields` signature** (minor, high confidence; Phase 1, Section 4: The
  request file and `--criteria` (code snippet))

  The snippet returns `write(&args.path, ...)` whenever there is no criteria
  request. Today that path must first collect `PushedFields` from the mapping
  and call `push_update` when `--push` is set, and the snippet shows no such
  step. The text also introduces `apply_fields(mapping, args, raw)`, while the
  snippet passes `&mut yaml`, which is a `Yaml` and not a `Mapping`. That leaves
  open where the `frontmatter is not a mapping` check goes.

  **Impact**: Followed literally, `work update --push` would write locally and
  never push. The existing push tests should catch this, but the snippet is the
  part an implementer will copy.

  **Suggestion**: Show the push branch in the snippet, or say explicitly that it
  stays between the field edits and the write. Settle on one signature, for
  example `apply_fields(&mut Mapping, &UpdateArgs, String)`, with the mapping
  check left in the caller.

- 🔵 **`change_criteria` accepts a request whose moves it cannot carry out**
  (minor, high confidence; Phase 2, Section 1: The rules of a move)

  Phase 2 adds `moves` to `CriteriaRequest`, but `change_criteria`, which
  returns a single document, still takes that whole type. A request with moves
  passed to it can only be ignored or fail at run time, and the plan does not
  say which. The request's `to` path has no place in any proposed type, so moves
  and their destination can also drift apart.

  **Impact**: A wrong dispatch in `work-cli` would silently drop a move while
  reporting success, and the compiler would not help.

  **Suggestion**: Keep `CriteriaRequest` for ticks and unticks, and pass the
  moves separately: `move_criteria(before, moves, request, reader)`. Let
  `criteria_request::read` return a type holding the request and an `Option` of
  a move, which carries `to` and its criteria together.

- 🔵 **Several names need comments because they do not say what they hold**
  (minor, high confidence; Phase 1, Section 1: The criteria rules (types))

  `Criterion::lines` is a `Range<usize>` of byte offsets, not line numbers, and
  `BoxMark::at` needs a doc comment to say it is the byte between the brackets.
  One concept also has four names: `TickBox` for the state, `BoxMark` for the
  box, `mark` for the field and `box` in the JSON. `document::markdown` already
  calls its byte ranges spans in the code that builds them.

  **Impact**: `lines` invites an off-by-kind error in the removal and insertion
  code, and the comments make up for names in a repository that treats comments
  as a last resort.

  **Suggestion**: Use one vocabulary, for example `BoxState { Ticked, Unticked
  }` and `TickBox { state, mark_offset }`, with `Criterion { text, tick_box,
  span }` and `CriteriaSection { span, criteria }`. The comment on `at` can then
  go. Keep only the note that a criterion's span excludes the blank lines after
  it.

- 🔵 **The new `write` helper repeats `store_beside` and `work_dir_of`** (minor,
  high confidence; Phase 1, Section 4: The request file and `--criteria` (the
  `write` helper))

  The plan adds a helper to `update.rs` that opens a store at the file's
  directory. `cli/work-cli/src/sync_author.rs` already has private
  `work_dir_of(path)` and `store_beside(path)`, which do exactly this. They also
  contain the same `parent().unwrap_or_else(|| Path::new("."))` fallback, which
  does not handle a bare file name because `parent()` returns an empty path
  there.

  **Impact**: The rule for where an item's store is rooted would live in two
  modules, and the bare file name fix would apply to only one of them.

  **Suggestion**: Move `work_dir_of` and `store_beside` to a small shared module
  in `work-cli` and use them from both. Put the `./<name>` normalisation next to
  them, so the rule has one home.

- 🔵 **Use the existing rollback vocabulary for the new failure type**
  (suggestion, medium confidence; Phase 2, Section 2: Changing two files
  together)

  `ItemChangeFailure { Undone, RestoreIncomplete }` describes the same two
  outcomes as the existing `RetirementFailure { RolledBack, RestoreIncomplete }`
  in the retirement code, with one of the two names changed. The undo rules
  differ on purpose: the new code also examines the failed write and stops at
  the first file it cannot restore.

  **Impact**: Two names for one outcome in neighbouring modules make a reader
  look for a difference that is not there, while the real difference in undo
  rules stays easy to miss.

  **Suggestion**: Name the variant `RolledBack`. Keep the two implementations
  separate, and let the test names state why this one stops at the first
  unrestored file.

- 🔵 **Collapse the repeated `UpdateArgs` test literals instead of adding a field
  to each** (suggestion, high confidence; Phase 1, Section 4: The request file
  and `--criteria` (`UpdateArgs`))

  The plan says the seven places in `update.rs` that build `UpdateArgs` gain the
  `criteria` field. Two of them, `pushing_nothing_else` and `accepting`, use
  `..update_args(...)` and need no change. Of the other five, one is the
  `update_args` helper itself and four are full literals in tests with the same
  values as `pushing_nothing_else(path)`.

  **Impact**: Editing each literal keeps duplication that every future flag will
  have to touch again.

  **Suggestion**: As a first refactoring step, replace the four full literals
  with `pushing_nothing_else(item)`. The new field is then added in one place,
  `update_args`.

### Test Coverage

**Summary**: The testing strategy is strong for the CLI half. Criteria 1 to 10
each map to named scenarios at a sensible level, and the undo logic has a
thorough fault-injection list. The main gaps are one regression test that cannot
be written where the plan puts it, no deterministic proof that a move holds the
follow-up's lock, and no stated oracle for the stress-test evals that claim
'nothing else changed'. The verification filters select the intended tests, and
the benchmark guards behave as the plan describes.

**Strengths**:

- Rules are tested in `work` without files, layout in `work-adapters` against
  real Markdown, and exit codes and messages through the built binary. A failure
  points quickly at its layer.
- The undo tests cover each failing write, `NotDurable` after replacement, a
  failing undo write, another process's edit and a deleted source. They share
  one invariant: the moved criterion is in at least one file.
- The failed second write (criterion 9) is reproduced deterministically through
  the real binary with a symlink that leaves its directory.
  `store::ensure_contained` canonicalises the leaf and refuses it.
- A recording lock proves the acquisition order deterministically, so deadlock
  freedom does not rest on the concurrent test alone.
- Byte-for-byte comparisons, a modification-time check for no-ops and a
  listing-to-request round trip with backticks, `$(…)` and quotes would catch
  subtle mutations.
- The one-off jq check closes a gap the digest guard leaves open: the guard is
  satisfied by a single run under the digest, not one per changed eval.

**Findings**:

- 🟡 **The bare-file-name `--push` test cannot be written in `cli_update.rs`**
  (major, high confidence; Phase 1, Section 4: The request file and `--criteria`
  (tests in `cli_update.rs`))

  The plan puts a test in `cli_update.rs` that a bare file name with `--push`
  updates the remote and then the file. That suite runs the built binary, and
  the header of `cli/work-cli/tests/cli_update_push.rs` states that
  `accelerator-work` is bin-only, so `tracker.update`'s branches are unreachable
  from a subprocess. Successful pushes are tested only in the unit tests of
  `cli/work-cli/src/update.rs`, through `run(...)` with an injected registry.
  The plan also makes `./<name>` 'where the arguments are read'. If that is
  outside `run`, those unit tests would bypass the fix.

  **Impact**: This is the worst form of the bug being fixed, because the remote
  is updated and the local write then fails. As planned, its regression test
  cannot be implemented, so it would be dropped or reworked.

  **Suggestion**: Keep the plain field-change test in `cli_update.rs`. Put the
  push case in the `update.rs` unit tests with `RecordingTracker` or
  `real_trackers`, and do the path normalisation inside `run`/`try_run` or in a
  separately tested function. A bare name is relative to the working directory,
  so either test the normalised path and the `write` helper directly, or say how
  the test sets the directory safely.

- 🟡 **Evals 16, 17 and 21 have no stated oracle for 'nothing else changed'**
  (major, medium confidence; Phase 4, Section 2: Fixtures and evals; Running the
  evals)

  Evals 16, 17 and 21 must show that the agreed sections and fields changed and
  everything else stayed byte for byte. The running instructions say every
  `accelerator` call is simulated, so `work update` changes no field in the
  scratch file and the validator's verdict is invented. The plan does not say
  what the scratch file should contain after a simulated update. It also adds no
  expected result for the two new fixtures, although
  `files/scenario-15/expected-target.md` already sets that pattern.

  **Impact**: Criteria 13, 14 and 16 would rest on a grader's reading of the
  agent's own account. An unintended edit, or a `parent` the real check refuses,
  could still be recorded as a pass. Finding this after the runs means paying to
  repeat the phase's evals.

  **Suggestion**: For the evals that edit a file, run the real `accelerator work
  update` and `corpus frontmatter validate` on the scratch copy. Otherwise, have
  the prompt give the exact file state after the simulated call. Commit an
  expected target for each new fixture where the edits are dictated word for
  word, and have the grader diff against it. For eval 21, diff the Requirements
  section against the fixture. Settle this before the first paid run.

- 🟡 **No deterministic test that a move locks the follow-up before reading it**
  (major, medium confidence; Phase 2, Section 3: The command)

  The recording-lock test covers only the order inside `lock_in_order`. The only
  test of the command's own locking is two opposite moves run at the same time.
  That test passes whenever the processes happen not to overlap, so it would
  often stay green if `try_run` locked only the source, or read the follow-up
  before taking its lock. The case in step 5, a follow-up that goes missing
  after step 2, has no listed test either.

  **Impact**: A regression here would silently overwrite another process's edit
  to the follow-up, and the suite would notice only sometimes.

  **Suggestion**: Add a test that holds the follow-up's lock with `LockdirLock`
  and starts the move. It should confirm the move has not finished, edit the
  follow-up, release the lock, and then assert that both the edit and the moved
  criterion are present. A variant that deletes the follow-up while the lock is
  held covers step 5.
  `update_push_takes_the_identity_run_lock_before_the_file_lock` in `update.rs`
  is a similar pattern. Keep the opposite-moves test as a smoke test, and assert
  both files' final content in it, not only that both commands finish.

- 🔵 **`E_MOVE_RESTORE_INCOMPLETE` is never tested as the user sees it** (minor,
  high confidence; Phase 2, Sections 2 and 3: Changing two files together; The
  command)

  The adapter tests prove that `apply_in_order` returns `RestoreIncomplete`, but
  no listed test covers its translation into the exit code, the code word, the
  names of the files left changed and the recovery advice. The command tests
  cover 'every remaining refusal, with both files unchanged', which excludes
  this case by definition. The message is checked only by hand.

  **Impact**: This is the one failure that leaves files changed. A wrong file
  name or a swapped `E_MOVE_UNDONE` message would go unnoticed, and the skill
  relays this text as is.

  **Suggestion**: Add a unit test in `work-cli` that builds an
  `ItemChangeFailure::RestoreIncomplete` and asserts the printed message and
  exit code, with one and with two unrestored files.

- 🔵 **The listing contract test can pass without finding any listing** (minor,
  high confidence; Phase 3, Section 3: The contract test)

  The new test holds 'a prompt that quotes a criteria listing' to the CLI's keys
  and `box` values. The plan does not say how a listing is recognised or require
  that at least one is found. The neighbouring tests guard against this with
  `assert quoted, "the evals quote no refusal"` and the verdict equivalent. The
  contract test is also described after the evals that would make it fail or
  pass.

  **Impact**: A listing quoted in a form the matcher misses would leave the test
  green while it checks nothing, so the evals could drift from the CLI's output.

  **Suggestion**: Require at least one quoted listing, and add a small unit test
  of the recogniser, including a listing with a wrong key that must be rejected.
  Write the test before the eval prompts, so that it first fails on 'the evals
  quote no listing'.

- 🔵 **No eval covers unticking or the skill's handling of a changed criterion**
  (minor, high confidence; Phase 3, Section 2: Evals)

  Unticking is one of the three abilities the skill gains, yet evals 5 to 11
  only tick, move or set `parent`. The new rule after `E_CRITERION_CHANGED`
  (offer to list and preview again, never retry unasked) has no eval either, and
  the plan notes that no eval quotes a refusal.

  **Impact**: The CLI tests keep the files safe, but a skill text that maps
  'untick' wrongly, or retries a refused change without asking, would pass every
  recorded eval.

  **Suggestion**: Stay within the approved 19 evals by adding an untick of
  another criterion to eval 8. If the refusal is worth covering, let one
  existing scenario's command return `E_CRITERION_CHANGED` and add that code to
  `_elicited`. Otherwise, record it as a known gap checked by hand.

- 🔵 **The stated precedence of refusals has no test** (minor, high confidence;
  Refusals; Phase 1, Section 4; Phase 2, Section 3)

  The plan promises that when several refusals apply, the first in the table is
  reported, and that existing errors such as a bad `--set` key come before any
  criterion is looked at. The listed tests trigger each refusal alone, or check
  only that the file is unchanged.

  **Impact**: The checks are spread over the request reader, `try_run` and
  `change_criteria`, so the promised order could be wrong from the start, or
  change later, without a failing test.

  **Suggestion**: Add a few table-driven cases with two causes at once. Examples
  are a missing criterion together with a boxless one, a conflict on a boxless
  criterion, and a bad `--set` key with an unknown criterion. Assert the
  reported code. If the order does not matter to users, drop the promise
  instead.

- 🔵 **Use exact binary matchers in the filters** (suggestion, medium confidence;
  Phase 2: Success Criteria, Automated Verification)

  The filters use `binary(criteria)`, `binary(item_changes)` and similar.
  `tasks/README.md` and `cli/.config/nextest.toml` describe the bare form as a
  substring match and use `binary(=name)` throughout. Read that way,
  `binary(criteria)` in phase 2 also selects `cli_criteria` and
  `cli_update_criteria`.

  **Impact**: No intended test is missed, but the 'move rules' step may also run
  the command suites, so a failure there points less clearly at the rules.

  **Suggestion**: Write `binary(=criteria)`, `binary(=item_changes)`,
  `binary(=cli_update_criteria)` and `binary(=cli_surface)`.

### Correctness

**Summary**: The core logic is sound. Writing the follow-up first, undoing in
reverse and stopping at the first unrestored file never leaves a criterion in
neither file. The byte ranges the plan relies on match the pulldown-cmark 0.13.6
source, apart from one end-of-file case. The findings are places where the
prose, a snippet or a message rule does not deliver what the plan states
elsewhere. None causes data loss.

**Strengths**:

- The order of writes and the undo rules hold when traced through each failure:
  first write, second write, NotDurable after replacement, a failing undo write,
  and a concurrent change or deletion. In every case the moved criterion stays
  in at least one file the command controls.
- The undo covers the failing step itself. `roll_back` in retirement.rs does
  not, and `StoreError::NotDurable` makes it necessary.
- Comparing the frontmatter tree before and after the field edits correctly
  keeps the bytes of non-canonical frontmatter, because `Yaml` equality ignores
  quoting and comments. A duplicate tag or list value leaves the tree equal.
- Resolving every reference against the original document and removing the last
  criterion first makes numbers and offsets independent of the request's order.
  The blank-line rule also gives the right result for neighbouring criteria in a
  loose list.
- Reading the text back catches the realistic layout hazards: an indented
  criterion that nests, an ordered item that becomes paragraph text, and prose
  followed by `---` that turns into a heading and shortens the section.
- Comparing device and inode before locking avoids waiting on the command's own
  lock. Sorting by canonical path while locking the given path keeps one
  consistent order and still excludes older binaries.

**Findings**:

- 🔵 **The 'same check' does not refuse a follow-up without frontmatter** (minor,
  high confidence; The command's interface / Refusals; Phase 2, Section 3: The
  command (step 5))

  The plan holds the follow-up's frontmatter 'to the same check' as the source,
  'so a move never writes into a file that is not a work item'. That check
  accepts a file with no frontmatter: `document::split` returns it as all body,
  and `parse_frontmatter` turns empty frontmatter into an empty `Mapping`. Phase
  2 also lists a test, 'A follow-up without frontmatter is refused', which this
  check cannot satisfy, and the refusal table has no code for the case.

  **Impact**: Implemented as described, a move can write into any Markdown file
  that has an `## Acceptance Criteria` heading. The implementer must invent the
  rule, code and message when the test fails, and it stays unclear whether a
  source without frontmatter is refused too.

  **Suggestion**: State a separate rule for the follow-up: refuse when
  `document::fence_offsets` gives `None` or the mapping is empty. Give it a code
  and a place in the refusal order, and say whether it also applies to the
  source when `--criteria` is given.

- 🔵 **The try_run snippet drops the --push branch** (minor, high confidence;
  Phase 1, Section 4: The request file and --criteria (try_run snippet))

  In the snippet, a call without a criteria request returns straight away with
  `write(&args.path, &document::render(...)?)`. Today `try_run` first collects
  `pushed_fields` from the edited mapping and, with `--push`, returns through
  `push_update`, which updates the remote before writing locally. The snippet
  has no such branch, although the prose says a call without `--criteria` keeps
  today's behaviour.

  **Impact**: Copied as written, `work update --push` would write the file,
  never contact the tracker and exit 0. The existing push tests should catch it,
  but the snippet contradicts the prose.

  **Suggestion**: Show the branch in the `else` arm: render, then call
  `push_update` when `args.push` is set, otherwise `write`. Note that
  `external_id`, `id` and `title` must be read after `apply_fields`.

- 🔵 **The read-back check misses content absorbed after a nested list** (minor,
  high confidence; Phase 2, Section 1: The rules of a move (Reading back))

  The read-back compares each criterion's text and box and the section's end. A
  criterion's text stops at its first nested list or code block, so content that
  becomes part of a criterion after that point goes unseen. Example: the
  follow-up holds `1. a`, a blank line, then ` Note` (two spaces, so outside the
  ordered item). Moving in `- b` with a nested list puts it directly after `1.
  a`, and ` Note` then parses as a paragraph of `b`. Texts, boxes and section
  end are all as expected, so the move is accepted.

  **Impact**: Unrelated prose silently becomes part of a criterion, and a later
  move of that criterion would carry it along. The layout is rare, but the check
  exists to catch this kind of case.

  **Suggestion**: Also compare the source text of each criterion's `lines`
  before and after, allowing for the box byte and any added final newline.
  `Criterion.lines` already holds what is needed.

- 🔵 **An undone move can carry the wording the skill reads as 'the change is in
  place'** (minor, medium confidence; Phase 3, Section 1: The skill text; Phase
  2, Section 2: Changing two files together)

  The skill treats a message that the file 'was replaced but may not survive a
  crash' as an exception to 'a non-zero exit means nothing was written'.
  `ItemChangeFailure::Undone` carries the `StoreError` as its cause, and for a
  move that cause can be `NotDurable`, whose text is that same sentence. If
  `E_MOVE_UNDONE` prints its cause, one message says both that the files were
  put back and that a file was replaced.

  **Impact**: After a fully undone move, the skill or the user can conclude that
  the change was made, which is the opposite of the state on disk.

  **Suggestion**: Make the skill decide by code first: `E_MOVE_UNDONE` always
  means nothing changed, and the crash wording is an exception only without an
  `E_MOVE_` code. In `E_MOVE_UNDONE`, phrase a `NotDurable` cause as 'the
  directory could not be synced'.

- 🔵 **The restore-incomplete message states something that is not always true**
  (minor, high confidence; Phase 2, Section 2: Changing two files together
  (message of E_MOVE_RESTORE_INCOMPLETE))

  The message of `E_MOVE_RESTORE_INCOMPLETE` always says that the follow-up
  holds the criterion and that the source is to be compared with it. Undo rule 3
  also yields this failure when the follow-up was changed by another process, is
  gone or cannot be read. Then the source has its original content and the
  follow-up may not hold the criterion at all.

  **Impact**: In the listed test case 'the follow-up is changed by another
  process before the undo', the user is pointed at the intact source and told
  something about the follow-up that the command has not checked.

  **Suggestion**: Choose the message by which file is unrestored. If the source
  is in `unrestored`, keep the planned text. If only the follow-up is, say that
  the source is as it was, and that the follow-up is to be checked for a
  leftover copy of the criterion.

- 🔵 **An empty `- [ ]` at the end of a file without a newline has no box**
  (suggestion, high confidence; Current State Analysis (pulldown-cmark facts);
  Phase 1, Section 2: Reading criteria from Markdown)

  The plan says that `- [ ]` with nothing after it is a criterion with a box and
  an empty text. In pulldown-cmark 0.13.6, `scan_task_list_marker` needs a
  whitespace byte after `]` and returns no marker at the end of the input. As
  the last bytes of a file without a final newline, the item therefore reads as
  having no box and the text `[ ]`.

  **Impact**: When a move adds the missing newline after such an item, it reads
  back with a box and an empty text. The move is then refused as
  `E_CRITERION_MISPLACED`, with a cause that misleads. The case is very rare and
  nothing is written.

  **Suggestion**: Give the parser the body with a newline appended when it has
  none, and clamp the ranges to the real length. Alternatively, record the limit
  and fix it with a test that combines the two listed cases.

### Safety

**Summary**: The core of the move is sound: writing the follow-up first, locking
both files, reading back before any write and undoing in reverse keep the
criterion in at least one file on every ordinary failure. The remaining risks
are in recovery advice. A `jj restore` instruction left in the skill can erase a
moved criterion from both items, and the duplicate message can lead a user to
delete content that exists nowhere else. The US$25 stop also has no shared
record across the two phases it covers.

**Strengths**:

- The follow-up is written before the source, and the plan tabulates each point
  where a process can stop. A killed process leaves the criterion in both files,
  never in neither.
- The undo stops at the first file it cannot restore and puts the source back
  before touching the follow-up. It never overwrites content another process has
  written.
- A NotDurable result is recognised as 'the new content is in place' and is
  included in the undo rules and their tests.
- Existence and same-file checks run before the locks, so a move cannot create a
  missing directory or wait 300 s on its own lock. The dead-holder reclaim in
  cli/store/src/lock.rs clears locks left by a killed process.
- Criterion text travels in a request file and never on a command line.
  Previewed text and box are checked again at the write, so a stale preview
  cannot change the wrong criterion.

**Findings**:

- 🟡 **The skill still advises `jj restore`, which can erase a moved criterion
  from both items** (major, high confidence; Phase 3, Section 1: The skill text
  (Step 5))

  Step 5 of `/update-work-item` tells the user, when a label or H1 Edit fails,
  "To revert, run: jj restore <filename>"
  (`skills/work/update-work-item/SKILL.md:273-276`). The plan rejects a VCS
  restore for the CLI's duplicate message because it loses uncommitted edits,
  but its list of skill changes leaves this sentence in place.

  **Impact**: `jj restore` discards every uncommitted change to the file, not
  only the failed request. If a criterion was moved into this item earlier and
  not committed, following the advice removes it from the follow-up when the
  source no longer has it. After a request that also moved a criterion out, it
  brings the criterion back in the source and leaves a duplicate.

  **Suggestion**: Add this sentence to the Phase 3 changes. Replace the restore
  advice with the exact label or H1 line to correct by hand, or the field's
  previous value to set again. State that the frontmatter and any criterion
  changes are in place.

- 🟡 **The duplicate message can tell users to delete content that is not a
  copy** (major, high confidence; Phase 2, Section 2: Changing two files
  together (E_CRITERION_DUPLICATE message))

  `E_CRITERION_DUPLICATE` advises deleting the criterion from the follow-up and
  running the move again, since an interrupted move can be the cause. The
  refusal compares only the text up to the first nested list or code block, and
  ignores the box. It therefore also fires when the follow-up holds its own
  criterion with different nested lines or a tick. The same code also covers two
  moved criteria with the same text, where the advice does not apply at all.

  **Impact**: A user or model following the message can delete nested lines or a
  tick that exist only in the follow-up, possibly in a draft that was never
  committed. The message comes from the tool, so it is likely to be followed.

  **Suggestion**: Compare the full lines and box of both criteria. Give the
  delete advice only when they are identical, and list every duplicate in the
  request. When they differ, say so and tell the user to merge by hand. Give the
  two-moved-criteria case its own message. In the skill, say to relay this
  refusal and stop, not to edit the follow-up.

- 🟡 **The US$25 stop has no shared record across the two phases** (major, medium
  confidence; Running the evals, step 5)

  The limit covers phases 3 and 4 together, and the plan lets phase 4 run in
  parallel with the others and land as its own pull request. It asks for "a
  running total" but names no place to keep it. Step 4 records tokens per run,
  not cost, and failed runs appear only in the benchmark's notes.

  **Impact**: Two sessions, or one resumed later, can each start from zero and
  together pass the amount the user approved without stopping to ask. One round
  of all 19 evals is already estimated at US$15 to US$19, so little overspend is
  needed.

  **Suggestion**: Name one ledger file outside both workspaces. Before each
  session starts, add a line reserving its cost, and replace that with the
  actual cost afterwards, failed runs included. Alternatively, give each phase a
  fixed share of the US$25, or do not run the two phases' evals at the same
  time.

- 🔵 **A non-durable undo of the source counts as restored, so a power loss can
  remove the criterion from both files** (minor, high confidence; Phase 2,
  Section 2: Changing two files together (Undo, step 2))

  The undo treats a file as restored when it reads back as the original,
  "whatever the write returned". If the source's write and its undo both return
  NotDurable, the source's directory entry may not be on disk. The undo still
  goes on to take the criterion out of the follow-up.

  **Impact**: If power is lost soon after, the source can come back without the
  criterion while the follow-up's undo has persisted, leaving it in neither
  file. This needs repeated directory-sync failures and a crash, so it is rare.
  It does break the plan's statement that every line is on disk at each point of
  a move.

  **Suggestion**: When the source's undo write returns NotDurable, stop there,
  leave the follow-up as it is and report the restore as incomplete. The worst
  result is then a duplicate. Change the "undo write reports NotDurable" test to
  expect this for the source.

- 🔵 **The incomplete-restore message states that the follow-up holds the
  criterion when it may not** (minor, high confidence; Phase 2, Section 2:
  Changing two files together (E_MOVE_RESTORE_INCOMPLETE message))

  The message always says that the follow-up holds the criterion. Undo step 3
  also leaves a file that another process changed, that is gone or that cannot
  be read. In those cases the follow-up may not hold the criterion, and the
  source may be the only copy.

  **Impact**: A user who trusts the message could delete the criterion from the
  source as the supposed duplicate, and lose the last copy.

  **Suggestion**: Carry the state found for each file (still has the new
  content, changed by someone else, missing, unreadable) in `RestoreIncomplete`,
  and build the message from it. Tell the user to confirm that the criterion is
  in one file before deleting it from the other.

- 🔵 **After a 'replaced but may not survive a crash' failure, labels and H1 are
  left out of step** (minor, high confidence; Phase 3, Section 1 (Step 5) and
  Phase 4, Section 1 (rule 2))

  `work update` can exit non-zero with the new content in place (NotDurable).
  Phase 3 says to relay the message and stop. Phase 4 says that if the call
  fails, no label or H1 is changed and the other edits go on. In both, the
  frontmatter has changed while the matching body label and H1 have not.

  **Impact**: The item contradicts itself, for example `status: done` beside
  `**Status**: Ready`. The stress-test skill would also report the field change
  as failed when it was applied.

  **Suggestion**: In both skills, treat this message as applied with a warning:
  read the file again, make the label and H1 edits, validate, and pass the
  warning on. Keep the stop for real failures.

- 🔵 **The stress-test confirmation does not show exact field changes or check
  for a changed file** (minor, medium confidence; Phase 4, Section 1: The skill
  text (Capturing Changes))

  The skill may now change the title, status, parent and every section, but its
  confirmation still follows a free-form list of issues. The plan does not
  require old and new field values in that summary. It also has the skill read
  the file again only after the fields are written, although the conversation
  may have been long.

  **Impact**: The user can approve without seeing the exact title or canonical
  parent that will be written. A field that someone else changed during the
  conversation is overwritten without notice.

  **Suggestion**: Read the file again just before the summary. List each field
  as old → new, with the canonical parent already resolved, and each section to
  be edited. Point out any field that has changed since the conversation began.

- 🔵 **A field change drops frontmatter comments, despite the 'byte for byte'
  promise** (minor, high confidence; Phase 4, Section 1: The skill text (rule
  1))

  The new stress-test rules say that everything not agreed "stays byte for
  byte". Any field change goes through `accelerator work update`, which
  re-serialises the frontmatter: the research records that this drops comments
  and adds quotes, and that `cli_update.rs` pins the loss.

  **Impact**: An agreed status change on an item with commented frontmatter
  silently deletes the comments, and the skill tells the user that nothing else
  changed.

  **Suggestion**: Limit the promise to the body and the other fields' values. If
  the frontmatter holds comments, have the skill say before the confirmation
  that they will be lost.

### Usability

**Summary**: The command's interface is well shaped: one request file, one write
call, stable code words and three clear ways to name a criterion. The weak point
is the text of `/update-work-item`. As planned, it can lead the model to repair
frontmatter nobody agreed to change, and it does not say that the skill must
show the request file's format. The other findings are minor gaps in refusal
messages, help text, prompts and recovery advice.

**Strengths**:

- The listing's entries are the same objects the request accepts, so the
  preview, the request and the check at the write share one vocabulary.
- No criterion text appears on a command line, and the reason (backticks and `$`
  in a shell) is stated. Field values get an explicit single-quote rule.
- Each refusal has its own code word, a fixed order of precedence and the
  promise that nothing was written, with the exceptions named.
- Ambiguous matches are listed with their numbers, so the user can answer the
  question at once.
- The recovery from an interrupted move is worked out, and the plan avoids
  advising a VCS restore that would lose uncommitted edits.
- Ticks, moves and field changes share one preview and one confirmation.

**Findings**:

- 🟡 **A tick or move can trigger frontmatter repairs the user never saw**
  (major, high confidence; Phase 3, Section 1: The skill text (Step 5,
  validation))

  `/update-work-item` ends by validating the file, and on any violation it is
  told to "fix the frontmatter before completing"
  (`skills/work/update-work-item/SKILL.md:284-292`). Phase 3 keeps that rule and
  extends validation to the follow-up of a move. Phase 4 limits the same rule in
  `/stress-test-work-item` to violations that were not there before, but phase 3
  has no such limit. Any item whose `parent` this skill set earlier holds a bare
  ID, which the validator refuses with `BAD-LINKAGE-SHAPE`.

  **Impact**: A user who confirms one tick on such an item, or a move into an
  older follow-up, can get frontmatter edits in one or both files that the
  preview never showed. That breaks the promise that a tick changes only the
  box.

  **Suggestion**: Use phase 4's rule here too. Validate each file before the
  write, fix only violations this run introduced, and report older ones without
  changing them. Add an older violation to the fixture of eval 5 or 8 and assert
  that it is reported and left alone.

- 🟡 **The plan does not say the skill shows the request file's format** (major,
  high confidence; Phase 3, Section 1: The skill text (Step 5, the request
  file))

  The planned Step 5 tells the model to "write the request to a scratch file",
  copying entries from the listing. It never says that the skill text shows the
  request object: the keys `tick`, `untick` and `move`, with `to` and `criteria`
  inside `move`. That format appears only in the plan's interface section.
  `/extract-work-items` shows a full JSON example for its manifest
  (`SKILL.md:584-593`).

  **Impact**: Built from this list, the skill leaves the model to guess the
  keys, and the command refuses unknown ones after the user has already said
  yes. The evals simulate every `accelerator` call, and the contract test checks
  only quoted listing entries, so neither is sure to catch a wrong format.

  **Suggestion**: Require a complete JSON example in Step 5 with a tick, an
  untick and a move, and with `to` set to the absolute path that `work resolve`
  printed. Have the contract test pass that example to the built binary, and
  have evals 5 and 8 assert the exact top-level keys.

- 🔵 **Refusals the listing already reveals would come only after the user
  confirms** (minor, high confidence; Phase 3, Section 1: Criterion operations
  (3.5))

  The skill's rules cover a text that matches nothing and boxless criteria under
  "all". They do not say what to do when the user names a boxless criterion
  directly, gives a number that does not exist, moves and ticks one criterion,
  or moves to a follow-up that is the source, lacks the section or already holds
  the text. The skill can see all of these before the preview by listing both
  items.

  **Impact**: The user can approve a preview and then see the whole request
  refused, field changes included. For a boxless criterion named directly, the
  model has to guess whether to drop it or stop.

  **Suggestion**: Add a rule to check these cases against the listings of the
  source and the follow-up before the preview. State one behaviour for a named
  criterion that cannot be changed: say why and ask whether to go on with the
  rest.

- 🔵 **Running the skill without an operation still offers only fields** (minor,
  high confidence; Phase 3, Section 1: The skill text (Step 3 and section 3.5))

  Step 3 of `/update-work-item` says that with no operation given, it shows the
  frontmatter and asks "which field(s) to change" (`SKILL.md:90-92`). The plan
  does not change that text. Section 3.5 also gives no argument forms, although
  the sections beside it do (`add tag <value>`), so `tick 2 3 status done` and
  `move 4 to 0007` have no stated reading.

  **Impact**: A user who runs `/update-work-item 0042` to see what is possible
  never learns about ticking or moving, and the model must work out where a
  criterion's name ends and a field operation begins.

  **Suggestion**: Change the Step 3 prompt to show the numbered criteria and
  offer both kinds of change. Add the forms `tick <n…|all|"text">`, `untick …`
  and `move <n…|"text"> to <ref>` to 3.5, and say that a bare integer is a
  number and quoted text is part of a criterion.

- 🔵 **The existing "jj restore" advice becomes wrong once criteria are in the
  same call** (minor, high confidence; Phase 3, Section 1: Step 5 (failed body
  sync))

  When a label or H1 edit fails, `/update-work-item` prints "frontmatter updated
  but body sync failed … To revert, run: jj restore <filename>"
  (`SKILL.md:273-276`). The plan keeps this message, although the same call can
  now have ticked criteria or moved one to another file.

  **Impact**: After a move, restoring the source alone puts the criterion in
  both items. The restore also discards other uncommitted edits, which the plan
  itself gives as the reason not to suggest it for `E_CRITERION_DUPLICATE`.

  **Suggestion**: Reword the warning to say what was written, criteria included,
  and which label or heading to correct by hand. Drop the restore advice, at
  least when the request held criterion operations.

- 🔵 **Most refusals have a cause but no planned remedy** (minor, high
  confidence; The command's interface: Refusals)

  The refusal table gives a code and a condition, and asks each message to name
  the item and the cause. Only `E_CRITERION_DUPLICATE` and
  `E_MOVE_RESTORE_INCOMPLETE` have planned advice, yet a manual check expects
  every message to say "what to do without reading the source".
  `E_CRITERION_MISPLACED` ("would not read back as the expected criteria") is
  the hardest to act on. `E_CRITERION_CHANGED` also appears when the model
  miscopied a long text, although the item did not change.

  **Impact**: The skill relays these messages as they are, so a user can be
  stopped with no way forward, or told that an unchanged item has changed.

  **Suggestion**: Add a remedy column to the table, in the `<what>. <remedy>.`
  form `work rekey` uses. `E_CRITERION_MISPLACED` should name the criterion and
  the likely causes, such as its indentation or an unclosed fence.
  `E_CRITERION_CHANGED` should show the text and box now at that number.

- 🔵 **The help text for the request file is not specified** (minor, high
  confidence; Phase 1, Section 5 and Phase 2, Section 4: Pinned surfaces and
  changelog)

  The plan updates the help golden file but does not say what `--criteria` help
  must contain. `create-batch --manifest` documents its whole JSON format in
  help (`cli/work-cli/src/cli.rs:454-459`). The summary of `work update`, "apply
  field/tag/list-field edits to an existing work item's frontmatter"
  (`cli.rs:75-76`), also stops being true. A relative `to` resolves against the
  working directory, while a manifest's `body_file` resolves against the
  manifest's own directory.

  **Impact**: The plan counts on phases 1 and 2 being "usable by hand", but a
  user at the terminal could not learn the request format or how `to` is
  resolved.

  **Suggestion**: List the required help content: the three keys, the three ways
  to name a criterion, how `to` is resolved, that entries come from `work
  criteria`, and the conflict with `--push`. Correct the summary of `update` in
  the same commit.

- 🔵 **A criterion the user named can disappear from the preview without a word**
  (minor, medium confidence; Phase 3, Section 1: Criterion operations (3.5),
  rule 5)

  Rule 5 leaves out ticks already in the wanted state and speaks only when
  nothing is left. For fields, the skill already says so when it skips one of
  several: "status is already 'ready' — skipping" (`SKILL.md:182-185`). The plan
  does not say whether that applies to criteria.

  **Impact**: A user who asks to tick 2 and 3 and sees only 2 in the preview
  cannot tell whether 3 was already ticked or was misread.

  **Suggestion**: Keep no-ops out of the diff, but name any that the user listed
  explicitly in one line above it, as the field rule does. For "all", a count is
  enough.

- 🔵 **The final question does not show the field values it will write**
  (suggestion, medium confidence; Phase 4, Section 1: The skill text (Capturing
  Changes))

  `/stress-test-work-item` can now change the title, the status and any other
  field, but its summary keeps the form "[Issue]: [What needs to change]". The
  refusal of an `id` change and the warning about `date` are among the edit
  rules, so they come after the user has said yes.

  **Impact**: The user approves without seeing the exact values, and can then
  get a second question or a refusal about something they thought was settled.

  **Suggestion**: List agreed field and title changes in the summary as `field:
  old → new`. Refuse an `id` change and give the `date` warning before the final
  question.

### Standards

**Summary**: The plan follows the project's conventions closely. Its layering,
public API snapshot, help golden, digest guards, contract test, changelog
headings and mise commands all match the repository. The gaps are small: several
exit codes depart from the documented taxonomy, the exit-code and help text
updates are incomplete, and a few names and statements would become untrue. None
of these blocks the plan.

**Strengths**:

- New code sits where the crate rules require: rules in `work`, whose allowed
  imports in `cli/pup.ron` are std, kernel::Error, corpus and tracker; Markdown
  reading in `work-adapters`, which already depends on `document`; exit codes
  and messages in `work-cli`.
- It names the pinned surfaces that would fail: `public-api.txt`,
  `cli_surface.golden` with `SUBCOMMANDS`, `DIGEST_GUARDED`, the contract test's
  `SKILLS`, and `NON_EMITTER_TEMPLATE_CONSUMERS`. The injection census needs no
  change, because it counts context and instructions lines, not templates.
- It keeps each skill's own evals.json form (ids from 0 with `assertions`, ids
  from 1 with `expectations`) and never lands a skill change without its
  recorded runs.
- It adds a request-file option in the style of `create-batch --manifest`, with
  `E_`-prefixed codes and exit 2 for a refused request, as the manifest has.
- The changelog entries are placed under the right Unreleased headings, and the
  documentation list also covers `internals.md`, which the work item does not
  name.

**Findings**:

- 🔵 **Exit 1 for collisions, stale previews and incomplete restores departs from
  the exit-code taxonomy** (minor, medium confidence; Implementation Approach:
  Refusals)

  The plan gives exit 1 to `E_CRITERION_DUPLICATE`, `E_CRITERION_CHANGED` and
  `E_MOVE_RESTORE_INCOMPLETE`. `cli/work-cli/src/exit_codes.rs` says
  `E_ID_TAKEN` exits 4 "as every other collision does", and gives 4 to
  `E_REKEY_PREVIEW_STALE` and `E_REKEY_RESTORE_INCOMPLETE`;
  `retirement-incomplete` exits 71. An incomplete move restore would share its
  exit code with refusals that wrote nothing.

  **Impact**: A caller that branches on the exit code cannot tell a partly
  applied move from a harmless refusal, and changing a published code later
  breaks callers.

  **Suggestion**: Use `UNRESOLVED` (4) for these three codes, keeping 1 for the
  argument-like refusals. Otherwise, state in the plan and in `exit_codes.rs`
  why they differ from the existing cases.

- 🔵 **The exit-code reference and help text updates are incomplete** (minor,
  high confidence; Phase 1, Section 5: Pinned surfaces and changelog)

  The plan adds the refusals to `exit_codes.rs` and updates the help golden, but
  leaves out neighbouring text that the change makes incomplete or wrong.
  `exit_codes.rs` lists the commands that never read the ID scheme (`show`,
  `diff`, `update`, `template-hints`, `link-external-id`), and `criteria`
  belongs there. The `Update` help says it edits "an existing work item's
  frontmatter", which stops being true. The plan gives no help text for
  `--criteria`, while `create-batch --manifest` documents its JSON keys in its
  help. The `cli.rs` unit test
  `accepting_a_rewrite_refuses_every_edit_beside_it` lists every conflicting
  flag, and `--criteria` is not added to it.

  **Impact**: `exit_codes.rs` calls itself the single authoritative source, and
  `--help` is where a user would learn the request format. Both would be
  incomplete with every check green.

  **Suggestion**: Name these four edits in part 5. Include `--criteria` help
  that gives the request's keys and the three ways to name a criterion, and
  extend it with `move` in phase 2.

- 🔵 **Eval 15's name still states the removed limit, and the new evals have no
  names** (minor, high confidence; Phase 4, Section 2: Fixtures and evals)

  Every eval in the stress-test skill's `evals.json` has a descriptive `name`.
  Eval 15 is called `edit-targets-only-owned-sections`, which is the limit this
  phase removes. The plan changes that eval's reason but not its name, and gives
  no names for evals 16 to 21.

  **Impact**: The suite would keep saying that the skill owns only certain
  sections. Renaming it after the runs would change the digest and require paid
  re-runs.

  **Suggestion**: Rename eval 15 before the runs, for example to
  `edit-targets-only-agreed-sections`, and add a `name` for each of 16 to 21 to
  the table.

- 🔵 **Adding the template makes a guard's description of this skill untrue**
  (minor, high confidence; Phase 4, Section 3: Guards, tests first)

  The docstring of `tests/unit/tasks/test_skill_frontmatter_validation.py` says
  seven in-scope skills, `stress-test-*` among them, "carry no emission marker"
  and are held only by the closed list. One of its markers is `accelerator
  config template `, which phase 4 adds to `stress-test-work-item`. The test
  still passes, because the skill is already in `IN_SCOPE_PRODUCERS`, but the
  statement and the count of seven become wrong. The plan does not mention this
  file.

  **Impact**: The documented reasoning of a coverage guard goes stale, and
  nothing fails to show it.

  **Suggestion**: Add this docstring to part 3: six skills, with
  `stress-test-plan` in place of `stress-test-*`.

- 🔵 **`/refine-work-item` cites the old `parent` rule as shared with
  `/update-work-item`** (minor, high confidence; Phase 3, Section 1: The skill
  text (the `parent` rule))

  `skills/work/refine-work-item/SKILL.md:516-517` says to canonicalise `parent`
  to a zero-padded string "(same as `/update-work-item`), e.g. `"1"` →
  `"0001"`". Phase 3 changes the `/update-work-item` form to `work-item:0001`.
  The plan leaves `/refine-work-item` out of scope without noting that this
  reference becomes wrong.

  **Impact**: Two work skills would state different `parent` conventions, one of
  them claiming they agree, and the form it shows is the one the frontmatter
  validator refuses.

  **Suggestion**: Keep the skill out of scope, since editing it would trip its
  digest guard and need a paid run. Record the stale line under "What We're NOT
  Doing" with a follow-up item.

- 🔵 **A doc comment in the sample code stands in for a clearer name**
  (suggestion, medium confidence; Phase 1, Section 1: The criteria rules)

  The sample code has `pub at: usize` with the comment "The byte between the
  brackets." CLAUDE.md treats comments as a last resort and asks for them to be
  actively removed from plans where a better name would do.

  **Impact**: The snippet is likely to be copied as written, and `at` then goes
  into the pinned public API of `work`.

  **Suggestion**: Name the field for what it holds, for example `state_offset`,
  and drop the comment. The comments that explain a real constraint, such as the
  one on lock order, can stay.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** COMMENT

### Previously Identified Issues

- 🔵 **Architecture**: The write order that prevents losing a criterion is owned
  by the command layer and not pinned by a test — Resolved
- 🔵 **Architecture**: Phase 4 is listed as needing nothing, but takes two rules
  from phase 3 — Resolved
- 🔵 **Architecture**: `change_criteria` can be given moves it cannot carry out —
  Resolved
- 🔵 **Architecture**: A second undo mechanism with different guarantees in the
  same crate — Resolved
- 🟡 **Code Quality**: The refusal type does not say which item it concerns or
  how it reaches the exit code — Resolved
- 🟡 **Code Quality**: `try_run` absorbs a seven-step move although it is already
  near the length limit — Resolved
- 🔵 **Code Quality**: The `try_run` snippet omits the push branch and
  contradicts the `apply_fields` signature — Resolved
- 🔵 **Code Quality**: `change_criteria` accepts a request whose moves it cannot
  carry out — Partially resolved
- 🔵 **Code Quality**: Several names need comments because they do not say what
  they hold — Resolved
- 🔵 **Code Quality**: The new `write` helper repeats `store_beside` and
  `work_dir_of` — Resolved
- 🔵 **Code Quality**: Use the existing rollback vocabulary for the new failure
  type — Resolved
- 🔵 **Code Quality**: Collapse the repeated `UpdateArgs` test literals instead
  of adding a field to each — Resolved
- 🟡 **Test Coverage**: The bare-file-name `--push` test cannot be written in
  `cli_update.rs` — Resolved
- 🟡 **Test Coverage**: Evals 16, 17 and 21 have no stated oracle for 'nothing
  else changed' — Partially resolved
- 🟡 **Test Coverage**: No deterministic test that a move locks the follow-up
  before reading it — Partially resolved
- 🔵 **Test Coverage**: `E_MOVE_RESTORE_INCOMPLETE` is never tested as the user
  sees it — Resolved
- 🔵 **Test Coverage**: The listing contract test can pass without finding any
  listing — Resolved
- 🔵 **Test Coverage**: No eval covers unticking or the skill's handling of a
  changed criterion — Partially resolved
- 🔵 **Test Coverage**: The stated precedence of refusals has no test — Resolved
- 🔵 **Test Coverage**: Use exact binary matchers in the filters — Resolved
- 🔵 **Correctness**: The 'same check' does not refuse a follow-up without
  frontmatter — Resolved
- 🔵 **Correctness**: The try_run snippet drops the --push branch — Resolved
- 🔵 **Correctness**: The read-back check misses content absorbed after a nested
  list — Resolved
- 🔵 **Correctness**: An undone move can carry the wording the skill reads as
  'the change is in place' — Resolved
- 🔵 **Correctness**: The restore-incomplete message states something that is not
  always true — Resolved
- 🔵 **Correctness**: An empty `- [ ]` at the end of a file without a newline has
  no box — Resolved
- 🟡 **Safety**: The skill still advises `jj restore`, which can erase a moved
  criterion from both items — Resolved
- 🟡 **Safety**: The duplicate message can tell users to delete content that is
  not a copy — Resolved
- 🟡 **Safety**: The US$25 stop has no shared record across the two phases —
  Resolved
- 🔵 **Safety**: A non-durable undo of the source counts as restored, so a power
  loss can remove the criterion from both files — Resolved
- 🔵 **Safety**: The incomplete-restore message states that the follow-up holds
  the criterion when it may not — Resolved
- 🔵 **Safety**: After a 'replaced but may not survive a crash' failure, labels
  and H1 are left out of step — Resolved
- 🔵 **Safety**: The stress-test confirmation does not show exact field changes
  or check for a changed file — Resolved
- 🔵 **Safety**: A field change drops frontmatter comments, despite the 'byte for
  byte' promise — Resolved
- 🟡 **Usability**: A tick or move can trigger frontmatter repairs the user never
  saw — Resolved
- 🟡 **Usability**: The plan does not say the skill shows the request file's
  format — Resolved
- 🔵 **Usability**: Refusals the listing already reveals would come only after
  the user confirms — Partially resolved
- 🔵 **Usability**: Running the skill without an operation still offers only
  fields — Resolved
- 🔵 **Usability**: The existing "jj restore" advice becomes wrong once criteria
  are in the same call — Resolved
- 🔵 **Usability**: Most refusals have a cause but no planned remedy — Resolved
- 🔵 **Usability**: The help text for the request file is not specified —
  Resolved
- 🔵 **Usability**: A criterion the user named can disappear from the preview
  without a word — Resolved
- 🔵 **Usability**: The final question does not show the field values it will
  write — Resolved
- 🔵 **Standards**: Exit 1 for collisions, stale previews and incomplete restores
  departs from the exit-code taxonomy — Resolved
- 🔵 **Standards**: The exit-code reference and help text updates are incomplete
  — Resolved
- 🔵 **Standards**: Eval 15's name still states the removed limit, and the new
  evals have no names — Resolved
- 🔵 **Standards**: Adding the template makes a guard's description of this skill
  untrue — Resolved
- 🔵 **Standards**: `/refine-work-item` cites the old `parent` rule as shared
  with `/update-work-item` — Resolved
- 🔵 **Standards**: A doc comment in the sample code stands in for a clearer name
  — Resolved

### New Issues Introduced

- 🔵 **Code Quality** (suggestion): No type holds the follow-up path that a move
  request names — `MoveRequest` holds the moves and the ticks, but no proposed
  type holds the `to` path.
- 🔵 **Test Coverage** (minor): The held-lock tests need a signal that the move
  has reached the lock — The plan says the lock is 'proved without chance': a
  test holds the follow-up's lock, starts the move, checks that it waits, then
  edits or deletes the follow-up.
- 🔵 **Test Coverage** (minor): Eval 21 has no fixture or expected target
  assigned — The plan says evals 15, 16, 17 and 21 edit a real scratch copy and
  are diffed against an `expected-target.md` 'beside each fixture'.
- 🔵 **Test Coverage** (minor): The skill's new refusal rules are covered by
  neither an eval nor a manual check — The revised skill text has more behaviour
  around refusals: a check of the request against both listings before the
  preview (rule 6), and separate handling of `E_CRITERION_CHANGED`,
  `E_CRITERION_DUPLICATE`, `E_MOVE_UNDONE` and `E_MOVE_RESTORE_INCOMPLETE`.
- 🔵 **Correctness** (suggestion): The 'same in every line' comparison should
  ignore an added final newline — `AlreadyHeld` says whether the follow-up's
  copy is the same as the source's criterion 'in every line and in its box', and
  that decides the advice given after an interrupted move.
- 🔵 **Correctness** (suggestion): The item still names an interrupted process as
  the only exception to 'both or neither' — PP-1115 says that a move changes
  both items or neither, and that a process stopped between the two writes 'is
  the one exception'.
- 🔵 **Usability** (minor): The new pre-check hides the way out of an interrupted
  move — Rule 6 now has `/update-work-item` stop before the preview when the
  follow-up already holds the text.
- 🔵 **Usability** (minor): A wrong text stops the request, while a wrong number
  asks whether to go on — Rule 2 says that when a quoted text matches no
  criterion, the skill says so and stops.
- 🔵 **Usability** (suggestion): "Not found" now also covers a follow-up that
  exists — `E_FOLLOW_UP_NOT_FOUND` now also covers a file that exists but has no
  frontmatter.
- 🔵 **Standards** (minor): Eval 21 has no named fixture, and the expected-target
  files are missing from the file list — Evals 15, 16, 17 and 21 are now graded
  by a diff against an `expected-target.md` beside each fixture, as
  `files/scenario-15/` has.

### Assessment

No critical or major finding remains. Architecture and safety have none at all.
The minor findings and the suggestions were then addressed in the plan: a type for
the requested change, the duplicate advice in the skill's check, a signal that
proves the lock test, fixtures for eval 21, and two manual checks of refusals. The
item's Requirements name a failed undo; whether its criterion on a failed write
should too is question Q6. The plan is ready.
