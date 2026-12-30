---
name: create-decision-journal
description: Create a decision journal — a journal document of kind
  decision in meta/journals/ — or append a dated entry to one, recording a
  decision, the options considered, who decided and why. Use when an
  orchestration run starts (one journal per run), whenever a decision in
  the run is made, or when the user wants a running record of decisions
  that are too small or too many for ADRs.
argument-hint: "[title or run id] | append [journal path]"
allowed-tools:
  - Bash(accelerator config *)
  - Bash(accelerator corpus metadata derive)
---

# Create Decision Journal

!`accelerator config context --skill create-decision-journal --fail-safe`

**Decision journals directory**: `meta/journals`
**Decision records directory**: !`accelerator config path decisions --fail-safe`
**Skill directory**: `${CLAUDE_SKILL_DIR}`

!`accelerator corpus metadata derive`

**IMPORTANT**: Wherever `{journals directory}`, `{skill dir}` or
`{decisions directory}` appears below, substitute the resolved path. Take
every time from `accelerator corpus metadata derive`; never guess it.

A journal is a document of type `journal`; this skill writes journals of
kind `decision`. A decision journal is a running, dated record of the many
decisions a piece of work makes. It is not an ADR: an architecture
decision that deserves a record of its own still goes to
`{decisions directory}` through `/create-adr`, and the journal entry links
to it.

The journals directory has no configuration key yet; use
`{journals directory}` as shown.

## Where the journal lives

For an orchestration run, the journal lives in the run's journal workspace
(the caller names it), never in an item workspace, and reaches the default
branch only through the run's journal PR. Every create and every append is
committed there at once, through the session's VCS, following the
project's commit rules and the user's attribution rule, with a message
such as `Record <the decision, briefly> in the <run id> journal`. Do not
push: the coordinator publishes the journal PR. Outside a run, write the
journal in the current working copy and commit it only if the user asks.

## Create a journal

1. Take the title from the argument, or ask for one in a sentence. For an
   orchestration run, the title names the run's scope, and the run id is
   the argument.
2. The file name is `{journals directory}/<YYYY-MM-DD>-<slug>.md`: the UTC
   date from the metadata above and a short kebab-case slug of the title.
   If that file exists, add `-2`, `-3`, … to the slug.
3. Fill `{skill dir}/templates/decision-journal.md`:
   - `date`, `last_updated`, `revision`, `repository`, `author` and
     `last_updated_by` from the metadata above;
   - `scope`, `involvement` and `run_id` from the caller, or empty;
   - `relates_to` with a `work-item:<id>` reference for each item in scope
     that has a confirmed ID, never a draft ID;
   - `status: "open"`;
   - keep the `## Entries` heading, and remove the placeholder entry.
4. Write the file, commit it as "Where the journal lives" says, and
   report its path in one line.

## Append an entry

Given a journal's path and a decision:

1. Take the time from `accelerator corpus metadata derive`.
2. Append an entry under `## Entries`, in the shape the template shows:
   the timestamp and the decision as its heading, then who decided, the
   options considered with their trade-offs, the decision, the reason, and
   what it affects. Entries are append-only: never edit an earlier entry. A
   changed decision is a new entry that names the one it replaces. An item
   deferred to a future run is an ordinary entry that names the item, quotes the
   user's words and gives the reason.
3. Update `last_updated` and `last_updated_by` in the frontmatter, and
   commit the entry as "Where the journal lives" says.
4. To close a journal, append a closing entry (for an orchestration run, what
   landed and each item the run added, with its outcome or its deferral), add to `relates_to` the items
   that joined or got their tracker key later, and set `status: "closed"`.

Keep personal details, real network addresses and secrets out of the
journal.

!`accelerator config instructions create-decision-journal --fail-safe`
