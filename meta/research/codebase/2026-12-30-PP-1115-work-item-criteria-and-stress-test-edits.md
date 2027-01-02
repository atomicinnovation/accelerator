---
type: "codebase-research"
id: "2026-12-30-PP-1115-work-item-criteria-and-stress-test-edits"
title: "How work items are written, and what ticking, moving and wider stress-test edits need"
date: "2026-12-30T06:42:23+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1115"
parent: "work-item:PP-1115"
topic: "The write path of accelerator work update, two-file safety, and the skills, evals and guards PP-1115 changes"
tags: ["research", "codebase", "work-cli", "work-items", "skills", "evals"]
revision: "ce4b65a8d79eb7f7ecb8db0ccdbca8b78bfa2c06"
repository: "accelerator"
last_updated: "2026-12-30T06:42:23+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How work items are written, and what ticking, moving and wider stress-test edits need

**Date**: 2026-12-30T06:42:23+00:00
**Author**: Toby Clemson
**Git Commit**: ce4b65a8d79eb7f7ecb8db0ccdbca8b78bfa2c06
**Branch**: workspace `work-item-edits`, not pushed
**Repository**: accelerator

## Research Question

What must change, and where, for PP-1115: ticking, unticking and moving
acceptance criteria through `/update-work-item`, and letting
`/stress-test-work-item` change any part of an item? This document checks the
item against the code and adds what it leaves open. It does not restate it.

## Decision recorded

**2026-12-30.** "Any part of the work item" includes the frontmatter fields,
`status` among them, but never `id`. The coordinator settled this from the
user's own words. The item's open question is closed (7f93d121).

## Summary

- **Criterion operations belong in `accelerator work update`**, as flags. The
  item needs field and criterion changes in one call, all or nothing. A
  separate command could not give that without repeating the field flags.
- **A tick must not pass through `document::render`.** It re-serialises the
  whole frontmatter, so a tick would add quotes and drop comments in an item
  that is not in canonical form.
- **No type today holds a list item's position in the file.** The Markdown event
  stream does. Put the rules in the `work` crate and the reading of the events
  in `work-adapters`.
- **A move can copy the shape of ID retirement**: lock both files, check, write,
  and put back what was written on failure. Three details differ (below).
- **The `parent` rule the item reuses gives a value the corpus validator
  refuses.** The two parts of the item's requirement contradict each other.
- **CI never runs a skill eval.** It checks the recorded results. New runs need
  model usage that the user has to approve: about US$10 to US$25.
- **Four phases**: tick, move, `/update-work-item`, `/stress-test-work-item`.
  The last is independent of the others.

## Detailed Findings

### How `accelerator work update` writes an item

All of it is in `try_run` (`cli/work-cli/src/update.rs:441`):

1. Check every key, before any read (`:448`; the rules are in
   `cli/work/src/update.rs:25`).
2. Take a lock directory beside the file, `<file>.lockdir` (`:467`). It waits up
   to 300 s (`cli/store/src/lock.rs`, `LockOptions::default`).
3. Read, split and parse the file (`:473-477`).
4. Change the frontmatter tree (`:486-510`).
5. Render: new frontmatter plus the old body, byte for byte (`:520`;
   `cli/document/src/render.rs:20`).
6. One atomic write: a temporary file, fsync, rename, then a sync of the
   directory (`:532`; `cli/store/src/lib.rs`, `atomic_write`).

Facts that matter for this item:

- **It takes a path, not a work item reference** (`cli/work-cli/src/cli.rs:328`).
  The skill resolves both items with `accelerator work resolve`, which also
  finds drafts.
- **It always writes, even for a no-op, and normalises the frontmatter.** I ran
  the installed binary (1.24.0-pre.139) on scratch copies. Setting `status` to
  its own value left all 511 files of `meta/work/` unchanged, because they are
  already canonical. On the `weak-acs` eval fixture it quoted three scalars and
  every tag. `cli_update.rs` pins the loss of comments and CRLF in the
  frontmatter as expected behaviour.
- **One existing test fixes that behaviour.** `add_tag_duplicate_is_a_no_op`
  expects unquoted tags to come back quoted. Leave field-only calls as they are,
  and keep the original frontmatter bytes only when a call has criterion
  operations and the field tree did not change.
- **Without `--push` it takes no identity lock**, so it does not refuse during a
  re-key. Ticks and moves would behave the same.
- **Refusals exit 1** through `RunOutcome::Failed`; clap usage errors exit 2.

### Where the new code belongs

| Part | Crate | Why |
|---|---|---|
| Criterion, box, selection, refusals, the plan of a request, the text edits | `work`, a new module such as `criteria` | Pure rules. It may import only std, `kernel::Error`, `corpus` and `tracker` (`cli/pup.ron:168`) |
| Finding criteria and their byte ranges in Markdown | `work-adapters` | It already depends on `document`. The domain may not |
| Locking, writing and undoing a move | `work-adapters`, taking `ExclusiveLock` and `AtomicWrite` as ports | This lets a test make the second write fail |
| Flags, messages, exit codes | `work-cli` | It is the composition root |

- **`corpus::body` is not enough.** `Body::sections()` finds the section, but
  `ListItem` holds no byte range (`cli/corpus/src/body.rs:68`). Only top-level
  blocks do. Adding ranges there would change a pinned API and many tests.
- **`document::markdown::events` is enough** (`cli/document/src/markdown.rs:59`).
  It gives a byte range for each item, box marker, nested list and code block.
  I checked this with pulldown-cmark 0.13.6, the pinned version, in a scratch
  crate.
- **`work-adapters` may not depend on `corpus-adapters`**: the crate-dependency
  lint forbids one context's adapter using another's
  (`tasks/lint/crate_dependencies.py`, `Rule.INJECTION`). Read the events
  directly, or inject a parser from `work-cli`.

What the parser does that the plan must handle:

- An item's range **includes the blank lines after it** when more items or text
  follow. Trim them before a move.
- `- [ ]two`, with no space, has no box. `[X]` is a ticked box; one item in the
  corpus has it. Ticking it is a no-op.
- A fenced block that is not indented ends the list. The next item starts a new
  top-level list, so number items across lists.
- Items inside an HTML comment are not criteria.

The corpus agrees with the item, apart from small differences in counts. Of 511
items, 477 have the section and none has two. They hold 4,342 criteria. 8 have
subheadings and 5 have no box at all, one of them with no criteria. I count 37
with a nested list or code block, where the item says 41. Another 8 mix criteria
with and without boxes. No file has CRLF endings or lacks a final newline, so
only tests will cover those.

### Gaps in the move rules

The item does not cover these. Each has a recommended answer for the plan.

- **An indented criterion can become a nested one.** A top-level item may be
  indented by up to three spaces. Placed after `- a`, it nests. After building
  the new text, read it again and check that the criteria are the expected ones
  with the same texts; refuse if not. That also catches an unclosed fence.
- **The follow-up may end without a newline.** Add one before the moved lines.
- **Line endings may differ.** Move the lines unchanged, as the item says.
- **The two paths may name one file** through a link or another spelling.
  Compare canonical paths before locking; otherwise the command waits 300 s for
  its own lock.
- **Taking a lock creates a missing parent directory**
  (`cli/corpus-adapters/src/lock.rs`). Check that the follow-up exists first,
  and read it again under the lock.
- **`--push` with criterion operations** has no defined meaning for the
  follow-up. Make them conflict, and add the new flags to the conflict list of
  `--accept-rewrite` (`cli/work-cli/src/cli.rs:361`).

### How other commands write several files safely

ID retirement is the model (`cli/work-adapters/src/retirement.rs`):

- `lock_touched_files` (`:283`) locks every path in sorted order, so two holders
  cannot wait on each other (`touched_paths`, `:212`). The global order is in
  `cli/corpus/src/lock.rs:3`.
- `verify_unchanged` (`:297`) compares the files with what was planned from.
- `apply_retirement` (`:425`) writes in turn. On failure `roll_back` (`:386`)
  undoes the earlier steps, and leaves a file alone if someone else has changed
  it since.
- Recovery copies are kept for uncommitted files.

For a move, copy the sorted locks, the re-read under lock and the undo. Do not
copy the recovery directory: both originals are in memory, and the change is
small. Three details need care:

1. **Write the follow-up first, then the source.** A crash between them leaves
   the criterion in both files, not in neither. A re-run then refuses, because
   the follow-up holds the text; the message should say to check the source.
2. **A write can fail after it has replaced the file.** `StoreError::NotDurable`
   means the new content is in place but may not survive a crash. `roll_back`
   does not undo the failing step itself. A move must read that file back and
   restore it, or the item's "both files are as they were" fails.
3. **`FileCorpusStore` accepts writes only under its root**, and `update` roots
   it at the file's own directory. A draft follow-up is in `drafts/`, so use one
   store per file or one rooted at the work directory.

**Testing the failed second write.** `tests/retirement.rs` in `work-adapters` has
a store that fails on the nth write (`Faulty`, `:114`). A read-only directory
does not work for a command-level test, since the lock fails first. A source
that is a symlink to a file outside its directory does: the lock and read
succeed and the write is refused. I confirmed this with the installed binary.

### Passing the previewed text

- **Shell quoting is a real danger.** Criteria often hold backticks, `$` and
  quotes. Inside double quotes the shell runs what is in backticks.
  `/create-work-item` already avoids this by using a file for bodies
  (`--body-file`) and single quotes for IDs.
- **Recommendation:** name each operation on the command line by number or text
  (`--tick`, `--untick`, `--move` with `--move-to`), and pass the previewed texts
  and boxes in a JSON file, as `create-batch --manifest` does
  (`cli/work-cli/src/cli.rs:461`). A number and a text need separate forms,
  since a text can be `100`.
- **The skill also has to count criteria.** Asking the model to skip fences and
  join wrapped lines is the kind of work ADR-0045 gives to the CLI. A read-only
  listing of number, box and text would remove it. The item does not mention
  one, and says the skill "calls no command" when nothing would change. See Q3.

### Rules a Rust change has to meet

- **Public API.** `work` and `corpus` are pinned; `work-adapters` and `work-cli`
  are exempt (`tasks/public_api.py`). A new `work` module changes
  `cli/work/tests/fixtures/public-api.txt`: run `mise run public-api:update` and
  read the diff.
- **pup.** No rule needs changing if the split above is kept. `work-adapters`
  must not spawn processes or name `markdown::linear` (`cli/pup.ron:529,546`).
- **Help surface.** `cli/work-cli/tests/fixtures/cli_surface.golden` changes with
  any flag. A new subcommand also needs a line in `SUBCOMMANDS`
  (`cli_surface.rs`).
- **Exit codes.** The table in `cli/work-cli/src/exit_codes.rs` describes every
  refusal. `Error: E_CRITERION_…` codes exiting 1 match its neighbours.
- **Existing tests** in `update.rs` build `UpdateArgs` field by field in seven
  places, so new fields touch them all.

### `/stress-test-work-item`: the text that changes

| `SKILL.md` line | Now | Change |
|---|---|---|
| 3-6 | Description does not say it edits | Say it applies agreed changes to any part except the ID |
| 8-10 | No `accelerator work` rule | Add `accelerator work update *` and `accelerator work id canonicalise *` |
| 160-161 | "to the work item body" | "to the work item" |
| 166-168 | Four sections "ONLY" | Any section, title or field agreed in the conversation |
| 169-172 | No frontmatter field or label | The field rules, with `id` refused |
| 173-176 | Edit only what was agreed; report a missing target | Keep |
| 195-198 | Never rewrite Requirements for another approach | Allow it only when the user has agreed the change |

- **Order of writes.** Do fields first, then read the file again, then make all
  the text edits. The Edit tool refuses a file that changed since it was read.
- **Adding a missing section needs the template.** The usual way is
  `accelerator config template work-item`. `test_skill_frontmatter_population.py`
  finds skills by that text, so add this one to its
  `NON_EMITTER_TEMPLATE_CONSUMERS`.
- **The validation step can break the safeguard.** It says to fix any violation.
  In an old item that would change fields nobody agreed to. Limit the fix to what
  this run wrote, and report the rest.
- The skill resolves a number by reading the directory, not with `work resolve`.
  That can stay.

### `/update-work-item`: the text that changes

- **Description and introduction** (`SKILL.md:3-6`, `:34-36`): say it also ticks,
  unticks and moves criteria.
- **Step 3**: a section for criterion operations, before the natural-language
  rule.
- **No-op detection and Step 4**: the preview of texts and boxes, and the
  criteria without a box.
- **Step 5** (`:269`): "`work update` only ever touches frontmatter" stops being
  true. After a move, validate both files.
- `allowed-tools` already permits `accelerator work *`.

### The `parent` rule contradicts the validator

- `/update-work-item` runs `work id canonicalise` and writes its output, such as
  `"PROJ-0042"`. The schema wants `"work-item:PROJ-0042"`. All 314 `parent`
  values in the corpus have that form.
- I set `parent` to `PP-1109` on a scratch copy. The validator refused it:
  `BAD-LINKAGE-SHAPE`.
- The item asks the stress-test skill for this rule and then for a valid
  frontmatter. It cannot have both. Write `work-item:<canonical id>` in both
  skills. See Q4.
- In this repository, `work.id_pattern` is `{tracker}` and a bare number comes
  back unchanged (`1109` gives `1109`). The eval for "a bare number" must
  simulate a `{key}` or number pattern.

### Evals and guards

**What CI does.** `test:unit` runs `test_evals_structure.py` and
`test_work_skill_benchmarks.py`; `test:integration` runs
`test_work_skill_eval_contract.py` (`.github/workflows/main.yml:105,211`). None
calls a model. No `eval:*` task covers the work skills. Past runs were made by
hand: one agent runs the skill with every `accelerator` call simulated, and
another grades the outputs. The benchmark notes describe this.

**Adding the stress-test skill to the two guards:**

- `DIGEST_GUARDED` (`test_work_skill_benchmarks.py:24`): one entry. The benchmark
  then needs `metadata.skill_digest`, a hash of `SKILL.md` and `evals.json`, and
  at least one run recorded under it. No old run has one, so this needs a paid
  run.
- `SKILLS` (`test_work_skill_eval_contract.py:31`): one entry. It passes at once,
  because no stress-test prompt quotes a refusal code. If a new prompt in either
  skill quotes an `E_…` code, `_elicited` must produce it from the real binary.

Points to know before writing evals:

- **The guards do not enforce the item's last eval criterion.** Per-eval passes
  at 1.0 are checked only for `create-work-item` (`failing_runs`). For these two
  skills the digest needs one current run and the mean must be 0.9. Check the
  rest by reading, or extend the guard.
- **Any later edit to `SKILL.md` makes the digest stale**, the description
  included. Finish all skill text before the runs.
- **The two eval files differ in form.** `/update-work-item` has ids from 0 and
  `assertions`; the stress-test skill has ids from 1 and `expectations`.
- **The stress-test fixtures are old.** They use `work_item_id` and have no
  `type`, so validation exits 1. New evals that edit fields and validate need
  fixtures in the current schema.
- **The stress-test benchmark is weak.** It dates from April, names no model, and
  claims three runs per eval but holds one. The digest will not vouch for the
  evals that are not re-run.

**Likely number of evals and cost** (an estimate):

| Skill | New | Changed | Worth re-running | Total |
|---|---|---|---|---|
| `/update-work-item` | 6 | 0 | 2 (0 and 2) | 8 |
| `/stress-test-work-item` | 6 | 2 (12 and 15) | 3 (10, 11 and 13) | 11 |

19 evals, each with a runner and a grader, is 38 agent sessions, or about 50 with
some repeats. Recorded costs here are about $0.40 to $0.50 a session: 36 sessions
for $16 (`meta/prs/173-description.md`), and 189 sessions and spawns for $76
(PP-867's validation). These evals are shorter. That gives **about US$10 to
US$25**. No work-skill benchmark records cost or tokens to compare with.

### Documentation

- `guides/which-skill.md:41,43`, `skills/work-items.md:73-76,82-84` and
  `reference/meta-directory.mdx:44,88-91`, all under
  `docs-site/src/content/docs/`. No page literally says "frontmatter only".
- `meta-directory.mdx:44` lists who writes `meta/work/` and leaves out
  `/stress-test-work-item`, which writes there today. `internals.md:84` has a
  similar list, but the item does not name that page.
- Skill reference pages are generated from the descriptions and not committed.
- `CHANGELOG.md`, Unreleased: the new abilities under `### Added` (`:376`), the
  lifted limits under `### Changed` (`:826`).

## Proposed phases

Each leaves the plugin working, because no skill uses a command before it
exists.

1. **Tick and untick in the CLI.** Criteria reading, selection, the preview
   check, no-ops, refusals, combination with fields, one atomic write. The
   read-only listing too, if Q3 is accepted. No skill change and no eval run.
2. **Move in the CLI.** Two locks, ordered writes, undo, the re-read check.
   Still no eval run.
3. **`/update-work-item`.** Skill text and description, evals, any refusal codes
   in the contract test, its documentation and changelog entry, then the paid
   runs and the digest.
4. **`/stress-test-work-item`.** Skill text and description, new fixtures and
   evals, both guard lists, its documentation and changelog entry, then the paid
   runs and the digest.

Phase 4 needs only today's command, so it can come first or run alongside.
Phases 3 and 4 cannot pass CI without eval runs: their digest guards go red with
the first edit. So the spending approval (Q2) is needed before either lands, not
before phases 1 and 2.

## Code References

- `cli/work-cli/src/update.rs:441-536` - the whole write path
- `cli/work-cli/src/cli.rs:326-368` - the flags of `work update`
- `cli/document/src/render.rs:20-43` - frontmatter re-serialised, body kept
- `cli/document/src/markdown.rs:59` - events with byte ranges
- `cli/corpus/src/body.rs:68` - `ListItem`, without a range
- `cli/work-adapters/src/retirement.rs:283-466` - the multi-file model
- `cli/work-adapters/tests/retirement.rs:114` - the store that fails on request
- `skills/work/stress-test-work-item/SKILL.md:158-198` - the limits
- `tests/unit/tasks/test_work_skill_benchmarks.py:24` - the digest guard's list
- `tests/integration/evals/test_work_skill_eval_contract.py:31` - the contract
  test's list

## Architecture Insights

- The CLI already owns every field change, and ADR-0045 gives exact work to the
  CLI. Criterion changes extend that rule to part of the body.
- Body label and H1 changes stay with the Edit tool. "All or nothing" therefore
  covers the command's changes only, as today: a failed label edit leaves the
  fields written and is reported.

## Historical Context

- `meta/decisions/ADR-0045-skills-vs-cli-division-of-labour.md` - exact work
  belongs in the CLI
- `meta/decisions/ADR-0053-thin-cli-over-a-hexagonal-ports-and-adapters-core.md`
  and ADR-0069 - the layering and crate rules used above
- `meta/reviews/work/draft-0ct2xa-tick-and-move-acceptance-criteria-and-lift-the-stress-test-review-1.md`
  - the review of this item

## Related Research

- `2026-12-30-PP-1109-orchestration-skills-user-feedback.md` (commit a6464a40,
  not in this workspace) - where the need was found

## Open Questions

These are with the user, in
`~/.local/share/accelerator/coordinator/skill-design/work-item-edits-questions.md`:

- **Q2.** May up to US$25 be spent on eval runs? Needed before phases 3 and 4
  land.
- **Q3.** May the CLI gain a read-only listing of criteria? Recommended: yes.
- **Q4.** Should `/update-work-item`'s `parent` rule be corrected here?
  Recommended: yes.

Q1 of that file is the question settled above.
