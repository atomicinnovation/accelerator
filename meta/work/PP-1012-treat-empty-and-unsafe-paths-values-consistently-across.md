---
type: "work-item"
id: "PP-1012"
external_id: "PP-1012"
aliases: ["draft-m8c9pb"]
title: "Treat empty and unsafe paths.* values consistently across migrations"
date: "2026-11-29T23:52:37+00:00"
author: "Toby Clemson"
producer: "accelerator-work"
status: "draft"
kind: "task"
priority: "medium"
relates_to: ["work-item:PP-886"]
tags: ["migrate", "config"]
last_updated: "2026-11-29T23:52:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# PP-1012: Treat empty and unsafe paths.* values consistently across migrations

**Kind**: Task
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

Make every migration, and `accelerator config path`, treat an empty or
unsafe `paths.*` value the way the `work` commands do: an empty value
means the catalogue default, and an unsafe one fails with the config
layer's reason.

## Context

The `work` commands, the visualiser and corpus validation resolve
doc-type directories through `config::paths::doc_type_dirs`, which falls
back to the default for a blank value and fails on an unsafe one
(absolute, or holding `..`). PR #246 moved migration 0012 onto that rule
through a new `MigrationContext::try_doc_type_dirs`, which passes the
config error through. The other consumers still differ:

- `FileMigrationContext::doc_type_dirs` turns an unsafe value into an
  empty list, so m0004's scan, m0007 and m0008 skip their work silently.
- m0005 fails on an empty or unsafe `paths.work`; m0006 and m0010 warn,
  skip and record themselves applied.
- m0001, m0004 and m0011 check nothing and rely on the store's
  containment backstop, or on nothing (m0011 builds `//*/<dir>/` ignore
  rules from an empty `paths.integrations`).
- `accelerator config path <key>` (`resolve_with_fallback`) prints an
  explicit empty value as `""` and accepts unsafe values.

## Requirements

- Every migration that reads a doc-type directory gets it from
  `try_doc_type_dirs` and fails with its refusal.
- `MigrationContext::doc_type_dirs`, which swallows the refusal, is
  removed once nothing uses it.
- Migrations that read a non-doc-type `paths.*` key (m0001, m0003,
  m0004, m0011) apply the same blank and unsafe rule.
- `accelerator config path` resolves a blank value to the default and
  refuses an unsafe one, as `doc_type_dirs` does.

## Acceptance Criteria

- [ ] Given an unsafe `paths.*` value, when any migration that reads it
      runs, then the run fails naming the key and the value, and no
      migration records itself applied over it.
- [ ] Given an empty `paths.*` value, when a migration or `accelerator
      config path` reads it, then it uses the catalogue default.
- [ ] `MigrationContext::doc_type_dirs` no longer exists.

## Open Questions

- Applied migrations are immutable history: should already-released
  migrations (m0001 to m0007) change behaviour here, or only the
  unreleased ones?

## Dependencies

- Blocked by: none
- Blocks: none

## Assumptions

- `paths.integrations` keeps its own rule (outside the repository is
  allowed from an untracked `config.local.md`), since sync decides that
  by who configured the value.

## References

- `meta/prs/246-description.md`
- `cli/config/src/paths.rs`
- `cli/migrate-adapters/src/context.rs`
