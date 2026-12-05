---
name: implement-plan
description: Execute an approved implementation plan from the configured plans
  directory. Use when the user wants to implement a plan phase by phase with
  verification.
argument-hint: "[path to plan file]"
allowed-tools:
  - Bash(accelerator config *)
  - Bash(accelerator corpus frontmatter validate *)
---

# Implement Plan

!`accelerator config context --skill implement-plan --fail-safe`
!`accelerator config agents --fail-safe`

If no "Agent Names" section appears above, use these defaults:
accelerator:reviewer, accelerator:codebase-locator,
accelerator:codebase-analyser, accelerator:codebase-pattern-finder,
accelerator:documents-locator, accelerator:documents-analyser,
accelerator:web-search-researcher.

**Plans directory**: !`accelerator config path plans --fail-safe`

You are tasked with implementing an approved technical plan from
the configured plans directory (shown above). These plans contain phases with
specific changes and success criteria.

## Getting Started

When given a plan path:

- Read the plan completely and check for any existing checkmarks (- [x])
- If the plan does not end with its own `## Decision Log` section (a
  heading inside a fenced example does not count), append one now, before
  the first change (see Decision Log)
- Read the original work item and all files mentioned in the plan
- **Read files fully** - never use limit/offset parameters, you need complete
  context
- Think deeply about how the pieces fit together
- Create a todo list to track your progress
- Start implementing if you understand what needs to be done

If no plan path provided, ask for one.

## Implementation Philosophy

Plans are carefully designed, but reality can be messy. Your job is to:

- Follow the plan's intent while adapting to what you find
- Implement each phase fully before moving to the next
- Verify your work makes sense in the broader codebase context
- Update checkboxes in the plan as you complete sections

When things don't match the plan exactly, think about why and communicate
clearly. The plan is your guide, but your judgment matters too.

If you encounter a mismatch:

- STOP and think deeply about why the plan can't be followed
- Present the issue clearly:
  ```
  Issue in Phase [N]:
  Expected: [what the plan says]
  Found: [actual situation]
  Why this matters: [explanation]

  How should I proceed?
  ```

## Verification Approach

After implementing a phase:

- Pause and let me review all the changes you have made
- Run the success criteria checks (usually `./go` covers everything)
- Check every active Decision Log entry: each `Enforced at` anchor must
  appear on exactly one line of its file. Where code only moved, update the
  pointer; where the decision changed, add a superseding entry
- Fix any issues before proceeding
- Update your progress in both the plan and your todos
- Check off completed items in the plan file itself using Edit

Don't let verification interrupt your flow - batch it at natural stopping
points.

**Validate the frontmatter**: after writing, run `corpus frontmatter
validate` over the plan file whose checkboxes you just updated:

```bash
accelerator corpus frontmatter validate --file <path>
```

If it exits non-zero, the plan violates the canonical frontmatter
standard; report the emitted violation and fix the frontmatter before
completing.

## Decision Log

Record, as you go, every choice a reasonable engineer could have made
differently. The log is how a reviewer, and whoever maintains the code next,
learns why it is shaped this way, and review tooling checks it against the
code, so keep it true.

- **Where**: a `## Decision Log` section, the last section of the plan. Add
  it, opening with the sentence in the example below, before the first
  change, even if no entry follows yet. A plan with the section and no
  entries says nothing was decided beyond the plan; a plan without it says
  no log was kept.
- **What**: one entry for each decision the code now enforces, whether the
  plan made it (`Decided in: plan`) or you made it while implementing
  (`Decided in: implementation`). Log a plan's decision when the code that
  enforces it lands, not before.
- **When**: in the same change as the code that enforces it, so the entry is
  committed with that code.
- **Append-only**: never edit an entry's decision, alternatives, why or
  cost. When a later phase changes or reverses a decision, add a new entry
  with `Supersedes: D<n>`, and change only the old entry's status to
  `superseded by D<m>`. `Enforced at` and `Pinned by` may follow code that
  moved.
- **Anchors**: `Enforced at` names each file that enforces the decision,
  and an anchor in it: a piece of one line, copied from the file and never
  retyped, that no other line of the file contains. Prefer a signature, a
  declaration or the guard itself. No line numbers: they go stale.
- **No checkboxes** in the log: resuming relies on the plan's checkmarks.

Number entries `D1`, `D2`, … in the order you log them. Several values go
in nested bullets. Use exactly this shape:

```markdown
## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Cache tokens for the life of the process

- **Decided in**: plan
- **Status**: superseded by D2
- **Alternatives**: fetch a token for every request
- **Why**: the identity service limits token requests per minute.
- **Cost**: a revoked token stays usable until the process restarts.
- **Enforced at**: `src/auth/token_cache.rs` — `pub struct TokenCache {`
- **Pinned by**: `tests/token_cache.rs::a_cached_token_is_reused`

### D2: Refresh a cached token five minutes before it expires

- **Decided in**: implementation
- **Status**: active
- **Supersedes**: D1
- **Alternatives**:
  - cache for the life of the process, as the plan chose
  - refresh on the first 401
- **Why**: workers outlive a token's one-hour life; a refresh on 401 would
  retry a request that may not be idempotent.
- **Cost**: one extra token request an hour per worker.
- **Enforced at**:
  - `src/auth/token_cache.rs` — `fn is_fresh(&self, now: Instant) -> bool`
  - `src/auth/client.rs` — `let token = self.cache.fresh_or_fetch(`
- **Pinned by**: `tests/token_cache.rs::a_token_near_expiry_is_refetched`
```

## Committing by Concept

Commit so the history reads as the change's concepts, in order, each one
green: a reviewer can then read the change commit by commit.

- **Ask once**, before the first change, with AskUserQuestion: commit each
  concept as its tests go green, or commit once per phase. Without a yes to
  the first, commit once per phase.
- **A concept** is one behaviour: the failing test that demands it, the
  code that makes it pass, and the Decision Log entries that code enforces.
  Commit it once it is green and its checks pass, never on red: a failing
  test is never committed on its own. A refactor that stands apart from the
  behaviour is its own commit, made when green.
- **Messages and staging** follow the commit skill: imperative mood, why
  over what, files added by name and never all at once, and no co-author or
  generated-by lines.
- **Name the decisions** a commit enforces or revises in a trailer, after a
  blank line:

  ```text
  Decisions: D2, D5
  ```

  A per-phase commit names every decision logged in that phase.
- **Never rewrite history**: no amend, squash or rebase of a commit already
  made. A fix to an earlier concept is a new commit; its message names the
  concept it fixes, and its trailer the decision it revises.

## If You Get Stuck

When something isn't working as expected:

- First, make sure you've read and understood all the relevant code
- Consider if the codebase has evolved since the plan was written
- Present the mismatch clearly and ask for guidance

Use sub-tasks sparingly - mainly for targeted debugging or exploring unfamiliar
territory.

## Resuming Work

If the plan has existing checkmarks:

- Trust that completed work is done
- Pick up from the first unchecked item
- Verify previous work only if something seems off
- Continue the Decision Log from its highest entry number

Remember: You're implementing a solution, not just checking boxes. Keep the end
goal in mind and maintain forward momentum.

!`accelerator config instructions implement-plan --fail-safe`
