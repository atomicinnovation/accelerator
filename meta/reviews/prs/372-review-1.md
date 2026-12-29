---
type: "pr-review"
id: "372-review-1"
title: "[PP-1109] Capture the first round of orchestration-skills feedback as work"
date: "2026-12-29T21:14:07+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:372"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["documentation", "correctness", "standards", "architecture"]
review_number: 1
pr_number: 372
tags: []
last_updated: "2026-12-29T21:14:07+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #372 - [PP-1109] Capture the first round of orchestration-skills feedback as work

**Verdict:** COMMENT

The two work items capture the four feedback rules faithfully, cite real sections of the skills, and PP-1103's split into outcome gates plus a reviewed plan is sound. The main gaps are in PP-1109's R2 and R4 design traced against how `run_state.py` and the pipeline behave today: the re-key ignores `created_as`, the promotion commit has no legal home, deferral leaves items dispatchable, and `W4` already names a document under the draft ID. The review artefacts also drift from the review template.

### Cross-Cutting Themes

- **Identity model for draft items** (flagged by: architecture, correctness) — `created_as`, the draft ID and the tracker key form three identities; the re-key, the workspace naming and event attribution each handle a different one.
- **Deferral semantics** (flagged by: architecture, correctness) — a deferral flag does not change the dispatch or finished predicates, which live in two scripts.
- **Where the promotion lands** (flagged by: architecture, correctness) — committing on the base branch conflicts with section 7's branch rules.
- **Glossary accuracy** (flagged by: documentation, correctness) — PP-1103 names glossary terms that do not exist.

### Tradeoff Analysis

- **Completeness vs maintainability (R3)**: documentation wants every restatement listed; architecture wants one definition referenced everywhere. Recommend the single definition in the glossary, restated only in `questions.md` and `briefs.md`.

### Strengths

- ✅ The section names, step IDs, the glossary's current wording and `run_state.py`'s `W(\d+)(?:\.\d+)?` preparation grammar all match the code.
- ✅ R1 separates the work-item status (`/update-work-item`) from the run item status (`run_state.py`).
- ✅ The re-key has explicit idempotency and failure semantics, and is owned by the coordinator, not a step subagent.
- ✅ `land-pr`'s `L1 Raise` guard backs up `W1.1`, so the draft-ID invariant holds even if a step plan is wrong.
- ✅ PP-1103 separates outcome gates from evidence procedures, and its review history explains the rewrite honestly.
- ✅ Frontmatter links between PP-1109 and PP-1103 agree, and the PR description maps each feedback point to R1–R4.

### General Findings

- 🔵 **Architecture**: events logged before a re-key are no longer attributed to the item by `render_progress.py`, and the W1/W1.1 step reports keep draft-ID paths; PP-1103's R2 exemption would accept the split identity rather than surface it.
- 🔵 **Standards**: `meta/prs/372-description.md` has `tags: []`; the work items are tagged `skills`, `orchestration`.
- 🔵 **Standards**: both first reviews carry the round `date` 2026-12-29T20:00:00+00:00, unlike every other review artefact's second-precision timestamp.

### Additional Findings

- 🔵 `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:112` — W1.1 overloads the W9.n sub-step notation; make preparation membership explicit in run_state.py rather than relying on the regex (architecture)
- 🔵 `meta/reviews/work/PP-1103-trial-the-orchestration-skills-end-to-end-review-1.md:46` — Findings omit the template's Location and summary lines (also review-2) (standards)
- 🔵 `meta/reviews/work/PP-1103-trial-the-orchestration-skills-end-to-end-review-1.md:69` — Seventeen re-review passes merged into one section (standards)
- 🔵 `meta/reviews/work/PP-1103-trial-the-orchestration-skills-end-to-end-review-2.md:71` — Re-review sections lack an Assessment and share one timestamp (standards)
- 🔵 `meta/work/PP-1103-trial-the-orchestration-skills-end-to-end.md:17` — Frontmatter has no relates_to for PP-916, PP-1097 and PP-1086 to PP-1094 (standards)


## Inline Comments

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:116` — Re-key ignores the created_as identity W1 already records
**Severity**: major | **Confidence**: high | **Lens**: architecture, correctness

🟡 **Architecture / Correctness**

The re-key moves the `items/<id>` record and every `depends_on`, `stacked_on` and wait that names the *draft ID*. But a run-created item is recorded before it exists: `scheduling.md` records it as `items/<id>` at scope resolution, and `W1` (`advance-work-item/reference/steps.md`) stores the new ID in `items/<id>/created_as`. The record key, and every dependent, therefore names the coordinator's provisional key, not the draft ID, so the re-key as specified would exit non-zero in exactly the case R2 targets, and the design ends up with two identity mechanisms (`created_as` and the recorded draft ID). Separately, `_released` in `run_state.py` skips dependencies missing from `items`, so a dependent left naming a re-keyed-away key would be released early. *(Architecture)* The re-key also lives only in coordinator prose: a compaction between the `W1.1` result and the re-key leaves a dispatchable record under the stale key.

**Suggestion**: Pick one identity model: either stable run-local record keys with the item's current work-item ID as an attribute W1 sets and W1.1 updates (no re-key at all), or a re-key from the record's current key that keeps every prior identity as an alias, replacing `created_as`. Pin the W1-created case, a dependent of a re-keyed-away key staying held, and the post-compaction case with `run_state.py` tests.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:125` — Promotion commit on the base branch conflicts with the branch rules
**Severity**: major | **Confidence**: medium | **Lens**: architecture, correctness

🟡 **Architecture / Correctness**

`W1.1` commits the promotion "on the base branch the item's branch is created from". For an unstacked item that base is the default branch, and section 7 of `orchestrate-work/SKILL.md` says "Never push to the default branch"; `advance-work-item` also keeps all of an item's work in its item workspace. The item gives no route by which the commit reaches the base, parallel items would each add local commits to it, and a stacked item's base is another item's branch.

**Suggestion**: Make the promotion the first commit on the item's own branch, in its item workspace, created at `W1.1`, so it ships with the item's pull request; or name the carrier (for example the journal PR) and how stacked bases are handled. Reword the matching criterion.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:159` — A deferred item stays dispatchable
**Severity**: major | **Confidence**: high | **Lens**: architecture, correctness

🟡 **Architecture / Correctness**

Deferral is a flag beside the run item status. `plan_tick` dispatches any item whose status is in `DISPATCHABLE = {"ready", "landed"}`, and `render_progress.py`'s `flow_state` keeps its own copy of `SETTLED`. A deferred `ready` item would still be dispatched, and the finished rule would have to be added separately to two scripts. The criteria pin that a deferred item's dependents are held, but not the item itself.

**Suggestion**: Model deferral as a terminal run item status (for example `deferred`), outside `DISPATCHABLE` and outside `SETTLED` for dependency release, with one shared "closed for this run" predicate both scripts use. Add a criterion and test that a deferred item is never dispatched or watched.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:106` — 'W5 onward' misses W4, which names a review after the item
**Severity**: major | **Confidence**: high | **Lens**: correctness

🟡 **Correctness**

`W1.1` must come before every step that names a meta document after the item, "(`W5` onward)", and the criterion only checks that it comes before `W5`. But `W4` runs `/review-work-item`, which writes `meta/reviews/work/<id>-…-review-N.md`; this PR's own `draft-8nw3ds-…-review-1.md` is an example. A plan W1, W3, W4, W1.1, W5 would pass every criterion and still file a review under the draft ID.

**Suggestion**: Make the boundary "before any step after `W1`" (W2–W4 included) in the requirement and the criterion, or drop the parenthetical and keep only the immediately-after-W1 / first-step rule.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:135` — R3 misses two restatements and multiplies the copies
**Severity**: major | **Confidence**: high | **Lens**: documentation, architecture

🟡 **Documentation**

R3 lists every document that "defines or restates" the decision protocol, but two more restate it: section 5, "The questions file", of `advance-work-item/SKILL.md`, and the glossary's "Questions file" entry. Neither contains the word "decision", so the contradiction sweep would not find them.

🔵 **Architecture**

Requiring all five elements to be listed in seven documents (plus `questions.md`) makes the next protocol change an eight-file edit with no automated check.

**Suggestion**: Define the protocol once, in the glossary, and have the other documents refer to it; keep `questions.md` (structure) and `briefs.md` (subagents cannot see the glossary) as the only restatements. If the restatements stay, add the two missing ones and add "trade-off" and "recommendation" to the sweep's terms.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:89` — W14's done is the run-state status
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The R1 mapping sends `W14`'s `done` to `/update-work-item` as a work-item status change. In the skills, `advance-work-item/SKILL.md` §6 records run-state `status` as "`done` only at `W14`", and the glossary defines run item status `done` as "landed, synced and cleaned up"; the frontmatter `done` is already set at `W11`.

**Suggestion**: Map `W14` to `run_state.py`, and require `steps.md` to say which record it changes.

---

### `meta/work/PP-1103-trial-the-orchestration-skills-end-to-end.md:44` — Glossary list names terms the glossary lacks
**Severity**: minor | **Confidence**: high | **Lens**: documentation, correctness

🔵 **Documentation / Correctness**

The Context says the glossary defines "scope resolution" and "set-up interview"; `orchestrate-work/reference/glossary.md` has neither (the nearest is "Scope"). It also says "gating hook" arrives with PP-1098, but the glossary already has that entry.

**Suggestion**: Point those two terms to `scheduling.md` ("Resolving the scope") and `reference/set-up-interview.md`, and move "gating hook" to the already-defined list.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:102` — Workspace and run-directory paths are named at W1, before W1.1
**Severity**: minor | **Confidence**: medium | **Lens**: correctness

🔵 **Correctness**

`advance-work-item` creates the item workspace at an item's first step, named for the item; for a created item that is `W1`, before `W1.1`, and with git worktrees it usually creates a branch too. `items/<id>/steps/`, `questions/` and events-log subjects also use the pre-sync ID, and the re-key moves only the state record.

**Suggestion**: Require that `W1` and `W1.1` create no item workspace (or that it is created after `W1.1`), and say whether the re-key moves run-directory paths or report lookups follow the recorded aliases.

---

### `meta/work/PP-1109-apply-the-first-round-of-user-feedback-to-the-orchestration.md:319` — Tracker outage at W1.1 has no defined outcome
**Severity**: minor | **Confidence**: medium | **Lens**: architecture

🔵 **Architecture**

`W1.1` puts the tracker on every draft item's critical path, but the item defines `needs-user` only for a sync that stops for the user or meets a conflict. Under R4, `needs-user` or `failed` go to the user, so a transient outage would escalate.

**Suggestion**: Have an unreachable tracker return `blocked` with a wait whose trigger is "the tracker is reachable", so the waits register and `check` ticks retry it.

---

### `meta/reviews/work/PP-1103-trial-the-orchestration-skills-end-to-end-review-1.md:64` — Per-lens results collapsed; generator footer missing
**Severity**: minor | **Confidence**: high | **Lens**: standards

🔵 **Standards**

The review template and recent reviews give each lens its own `### <Lens>` subsection with a `**Summary**:` line, and close the first pass with `---` and `*Review generated by /accelerator:review-work-item*`. This file, `PP-1103-…-review-2.md` and `draft-8nw3ds-…-review-1.md` replace the per-lens subsections with one count line and have no footer.

**Suggestion**: Add a `### <Lens>` subsection with a one-line summary per lens, and the footer, in all three files.

---

## Per-Lens Results

### Documentation

**Summary**: Most claims about the skills hold; R3 misses two restatements, W14's `done` is the run-state status, and PP-1103's glossary list is inaccurate.

### Correctness

**Summary**: Section names, step IDs and the preparation grammar check out; R2 and R4 have logic gaps against `run_state.py` (W4 boundary, `created_as`, deferred items dispatchable, promotion on the default branch, workspace naming).

### Standards

**Summary**: The work items match the template; the three review artefacts drift from the review template (per-lens results, footer, Location lines, merged passes, placeholder dates), and PP-1103 lacks `relates_to`.

### Architecture

**Summary**: Ownership boundaries are kept and PP-1103's gates-plus-plan split is sound; the identity model, deferral modelling and promotion placement need redesign, and R3's restatements should collapse to one definition.

---
*Review generated by /accelerator:review-pr*
