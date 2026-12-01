---
type: "pr-description"
id: "246"
title: "[PP-886] Always write tags on new work items and backfill missing ones"
date: "2026-11-19T10:33:18+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-886"
parent: "work-item:PP-886"
relates_to: ["work-item:PP-885"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/246"
pr_number: 246
tags: ["work", "work-cli", "migrate", "frontmatter"]
revision: "331bc8776350cfccbf8a92af21156701e45b51e3"
repository: "accelerator"
last_updated: "2026-11-30T00:07:33+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-886] Always write tags on new work items and backfill missing ones

## Summary

`tags` is a required base field, but `work create`, `work create-batch` and
the sync importer left it out of any work item that had no tags. Every such
item failed `accelerator corpus frontmatter validate` with
`MISSING-BASE-FIELD`. This PR makes the shared writer always emit `tags`
(as `[]` when empty) and adds migration `0012-backfill-work-item-tags` to
repair items already written without it.

## Changes

### Writers always emit `tags`

- `compose_frontmatter` (`cli/work/src/create.rs`) now pushes `tags`
  unconditionally, on the line directly before `last_updated`. Every
  writer reaches it through `render_frontmatter`, so this one-line change
  fixes `/create-work-item`, `/extract-work-items` and `/sync-work-items`
  together. The omit-when-empty fields (`parent`, `blocks`, `blocked_by`,
  `derived_from`, `relates_to`, `source`, `external_id`) are unchanged.
- A unit test reads the required set from the `corpus` schema
  (`BASE_FIELDS` plus the work-item row's `required_extras`). Any required
  field added there later will fail at the writer, not in the corpus.
- Each of the three writer paths (`work create`, `create-batch`, a sync
  pull) has a test that pins `tags: []` before `last_updated`, the absence
  of empty linkage keys, and a clean `validate_text`. The written-item
  helpers exist once and take the omit-when-empty keys from the schema.

### Migration 0012 backfills existing items

- `cli/migrate/src/migrations/m0012.rs` inserts exactly one `tags: []`
  line into every `type: "work-item"` file under `paths.work` (including
  `drafts/`) that lacks the key. The line goes before `last_updated`, or
  at the end of the frontmatter when there is none. The insertion works on
  byte offsets, so CRLF endings and a missing final newline survive and
  every other byte is unchanged.
- Key presence and document type come from the live
  `corpus::frontmatter_validation` scanner, so the migration repairs
  exactly what `MISSING-BASE-FIELD` reports.
- That scanner reads only bare column-0 keys, so each repair is also
  checked against a YAML parse. A file is left byte-identical, and named on
  stderr with the fix it needs, when it:
  - is not UTF-8;
  - has frontmatter that doesn't parse;
  - has frontmatter that parses but isn't a mapping;
  - already has a `tags` key spelled in a form the scanner misses (e.g.
    `"tags":`);
  - would have another field's value changed by the insertion.
- It realigns the Jira, Linear and Shortcut `/sync-work-items` baselines,
  so synced items stay `Synced` instead of reading as `LocallyModified` on
  the next sync. Every item holding `tags: []` is offered for realignment
  as it was before that line. An entry advances only when it recorded
  exactly that text, so a run after a failed or interrupted one finishes
  the realignment that run started, and an item edited since its sync is
  left to read as modified.
- A failure keeps the repairs already made and reports the failed stage
  and its cause, as other migrations do (ADR-0023: recover with VCS revert,
  or fix the cause and re-run). There is no undo log.
- `paths.work` is resolved as the `work` commands resolve it, through
  `config::paths::doc_type_dirs`: an empty value means `meta/work`, and an
  unsafe one (absolute, or holding `..`) fails 0012 with the config
  layer's reason. The migration port gains `try_doc_type_dirs`, which
  passes that refusal through where `doc_type_dirs` resolves none. Like
  `read_text`, its default errors, so a context that hasn't implemented
  it cannot look like one that resolved no work directory. A work
  directory symlinked out of the repository fails at its first read, with
  the store's refusal.
- The migration port gains `read_text`, a strict UTF-8 read returning
  `TextFile::Utf8 | NotUtf8`. The existing `read` decodes lossily, so
  writing its result back would turn invalid bytes into U+FFFD. Its
  default errors rather than returning `Ok(None)`, so a context that
  hasn't implemented it fails loudly instead of looking like a missing
  file.
- 0012 is registered after 0011. Every migrate suite now builds its
  ledger from the registry, so registering the next migration touches no
  suite's ledger.

### Changes to shared code for 0012

- **0008 leaves missing `tags` on a work item to 0012.** 0008 validates
  every `meta/` file and stops the run on any violation, so an untagged
  work item (written by a 1.24.0 pre-release's `work create` after 0007
  was applied) stopped every run at 0008, before 0012 could repair it.
  0008 now passes over exactly that violation, on a work item under
  `paths.work`, where 0012 will repair it. It still refuses every other
  one, including missing `tags` on any other document type or on a work
  item outside `paths.work`.
- **Linear and Shortcut body rules have names.** `LinearBodyDialect` and
  `ShortcutBodyDialect` join `JiraBodyDialect`: each client answers
  through its own, and realignment uses the same types, so the two cannot
  drift apart.
- **Realignment counts entries.** 0008 and 0012 now report `N sync
  baseline entry(ies) realigned`, since one `last-sync.json` holds an
  entry per synced item.
- `cli/work-adapters/src/sync/realign.rs` is as on `main`, apart from its
  docs now describing any migration that rewrites work items.
- The stalling corpus in `vcs-test-support` now holds only the
  migrations up to 0007, the prefix its callers read, so registering a
  migration no longer edits it.

### Docs and meta

- The `/create-work-item` and `/extract-work-items` SKILL.md passages, and
  both Quality Guidelines bullets, now say `tags` is always written and
  list the keys that really are omitted when empty. The evals that pass
  through that text were re-run and their benchmarks re-recorded.
- CHANGELOG entries are under `Fixed` (the writer) and `Migrations`
  (0012). The migrate skill documents `--unapply`.
- The work item, codebase research, plan, plan review, validation report
  and both PR reviews for PP-886 are included. PP-886 is marked `done`.
- A draft follow-up work item,
  `meta/work/drafts/draft-m8c9pb-treat-empty-and-unsafe-paths-values-consistently-across.md`,
  captures making every other migration and `accelerator config path`
  treat empty and unsafe `paths.*` values the same way.

### Rebased onto the Linear re-key

This branch was rebased onto `main` after #245 re-keyed every work item
onto its Linear identifier. The code is unchanged by the rebase; only
`meta/` follows the new keys. The work item's edits moved onto the
re-keyed file, `meta/work/PP-886-…` (0333 is now an alias).

### Synced with Linear

- PP-886's refined content and `done` status are pushed to Linear.
- PP-926 and PP-968, which changed in the re-key merge, are pushed too.
- Remote edits to six unrelated items (PP-22, PP-865, PP-868, PP-87,
  PP-893 and PP-916) are deliberately not pulled here. PP-87's Linear
  copy already lists a `topic-research-report.md` template that isn't on
  `main` yet, and pulling it fails the corpus Schema Reference
  cross-check. Their baseline entries are left as they were, so the next
  sync after that work lands pulls them.

## Migration notes

- **Run `/accelerator:migrate`** to apply 0012. It inserts one line per
  item lacking `tags` and changes nothing else.
- **Upgrade everyone who writes work items before running it.** An
  unfixed writer can keep producing tag-less items after 0012 has run. To
  repair those stragglers, run
  `accelerator migrate --unapply 0012-backfill-work-item-tags` and then
  `/accelerator:migrate`.
- **An unsafe `paths.work` now fails 0012**, as it already fails every
  `work` command. Set a relative path inside the repository.
- No `schema_version` bump: adding `tags` brings items up to the existing
  v1 shape.

## Context

- Work item: `meta/work/PP-886-work-item-writers-omit-the-required-tags-field.md`
  (Linear PP-886)
- Plan: `meta/plans/2026-11-18-PP-886-work-item-writers-omit-the-required-tags-field.md`
- Validation:
  `meta/validations/2026-11-18-PP-886-work-item-writers-omit-the-required-tags-field-validation.md`
- Reviews: `meta/reviews/prs/246-review-1.md`, and the second review's
  notes in the PR conversation
- Decisions: ADR-0023 (migration framework, VCS revert as rollback),
  ADR-0033 (unified base frontmatter), ADR-0040 (omit-when-empty emission)

## Testing

After the final review fixes:

- [x] `mise run` exits 0. `test:unit:cli`: 8,560 run, 8,560 passed,
      2 skipped, lines 94.49%. `test:unit:tasks`: 6,049 passed.
- [x] `accelerator-migrate`: 216 passed, including 22 `migration_0012`
      end-to-end tests. New among them: a re-run after a failed write
      finishing the backfill and its baseline, an item an interrupted run
      repaired being realigned, an item edited since its sync keeping its
      baseline, `paths.work` outside the repository, symlinked out of it
      and empty, a document-end marker driving the YAML comparison, and
      the CHANGELOG's `--unapply` route over git.
- [x] `full_registry_over_git`: a synced, untagged item written after
      0007 is re-rendered and realigned by 0008, then repaired and
      realigned by 0012, in one run.
- [x] `migrate`: 334 passed, including an untagged work item outside
      `paths.work` still stopping 0008 and a context without strict
      doc-type lookups refusing; `migrate-adapters`: 54 passed;
      `work-adapters` `sync_realign`: 9 passed.

From earlier rounds, still valid:

- [x] Manual: in a scratch repository, a tag-less item written by the
      pre-fix `work create` gained only `tags: []` and then validated; a
      second migrate run reported no pending migrations.
- [x] Manual: on a scratch copy of this repository, whose work items all
      already carried `tags`, 0012 changed none of them.
- [x] Manual: PP-23 and PP-24 were pulled from Linear with
      `--pull-only --target`, so nothing was sent to Linear, and both
      lacked `tags`. After the migration both stayed `synced` under
      `--preview`. With the pre-migration `last-sync.json` put back, both
      read `locally-modified`.
- [x] `/create-work-item` evals 12, 40 and 49 re-run with_skill after the
      Step 5 rewording, graded separately: all pass in full.

## Notes for Reviewers

- **Where to focus:** `m0012.rs`'s `without_empty_tags`, the inverse of
  the insertion, and how its output reaches `realign_sync_baseline`. The
  realignment's digest check is what makes offering it safe: a candidate
  that the baseline never recorded advances nothing.
- **Then:** `yaml_obstacle`, which turns any disagreement between the
  line scanner and the YAML parser into "leave the file alone", and
  `m0008.rs`'s `is_left_for_0012`.
- **Known limitations, deliberately out of scope:**
  - Tracker labels are still not mapped to `tags`; the importer writes
    `tags: []`.
  - Items whose `tags` sits out of template order are not reordered.
  - An item repaired while its promotion is stalled under `pending-push/`
    will push unchanged content once on its next sync. That is a
    redundant push; no data is lost.
  - Realignment writes bypass the migrate run manifest, so after a failed
    run the pre-flight reports changed baselines as unowned: commit or
    revert them before re-running.
- `.accelerator/state/integrations/linear/last-sync.json` starts from
  `main`'s re-keyed baseline. Against `main`, only the PP-886, PP-926 and
  PP-968 entries change, and only in their local hashes.
