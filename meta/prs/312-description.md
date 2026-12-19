---
type: "pr-description"
id: "312"
title: "[PP-1039] Raise the release's forensic alert as an annotation under mise"
date: "2026-12-19T22:17:04+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1039"
parent: "work-item:PP-1039"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/312"
pr_number: 312
tags: ["build-system", "ci", "release", "annotations"]
revision: "40feedc1240ebebc75b23046998b8dc556a14c6a"
repository: "accelerator"
last_updated: "2026-12-19T22:17:04+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1039] Raise the release's forensic alert as an annotation under mise

## Summary

A workflow command such as `::error` only becomes an annotation when it starts
a log line, and mise prefixes every line a task prints with `[<task>] `. So
`_emit_forensic_alert` in `tasks/github.py`, which printed `::error …` from
`mise run prerelease:finalise`, never raised an annotation: a release left in
a preserved draft-and-tag state was visible only by reading the job log. #309
solved the same problem for the cargo cache guard with a file that the job's
final step prints unprefixed. This PR shares that mechanism with every task
and routes the forensic alert through it.

## Changes

- **Shared annotations module** — the new
  `tasks/shared/workflow_annotations.py` holds `Annotation` (severity, title,
  message, with escaping), `annotations_file()` and `annotate()`. On a runner,
  `annotate()` appends the workflow command to
  `$RUNNER_TEMP/workflow-annotations` under an exclusive `flock`, so
  concurrent writers keep each command whole. Off a runner (no
  `RUNNER_TEMP`) it writes the command to stderr.
- **The cargo cache guard uses it** — `JobReport` in
  `tasks/shared/cargo_cache_guard.py` loses its private file handling and
  escaping and calls `annotate()`. Its file moves from
  `cargo-cache-guard-annotations` to `workflow-annotations`.
- **The forensic alert uses it** — `_emit_forensic_alert` prints a plain
  `"{track} release {tag}: {message}"` line to the log and raises the
  `::error` through `annotate()`.
- **Workflow step renamed** — in every job that had it, the final `always()`
  step "Raise the cargo guard's annotations" becomes "Raise the job's
  annotations" and prints `$RUNNER_TEMP/workflow-annotations`.
- **Wider workflow rule** — `GUARD_ANNOTATIONS_NOT_RAISED` becomes
  `ANNOTATIONS_NOT_RAISED`. It now covers any job that runs a task whose call
  graph reaches `annotate()` (via the new `reaches_annotate` in
  `tests/unit/tasks/task_call_graph.py`), not just jobs that run the cargo
  guard. An uncached job that finalises a release without the step is now a
  finding.
- **Plan record** — the PP-1039 plan marks the release annotations follow-up
  as fixed.

## Context

- Work item: PP-1039 (make the cargo cache self-correcting). This closes the
  follow-up recorded in
  `meta/plans/2026-12-17-PP-1039-make-the-cargo-cache-self-correcting.md`.
- Follows #309, which added the cargo cache guard and its annotations file.
- #310 (meta-only records) is open separately and also edits the PP-1039
  plan, in a different section.

## Testing

- [x] `mise run test:unit:tasks --filter 'annotat or rust_cache_workflow or
  cargo_cache_guard'` — 117 passed. This includes the new
  `test_workflow_annotations.py`: appending, escaping, no `::` command in the
  job log on a runner, stderr off a runner, and 8 concurrent processes
  writing 100 KiB annotations that all stay whole.
- [x] `mise run test:integration:tasks --filter annotation` — 2 passed: a
  reverify failure and a generic failure in `upload_and_verify_release` each
  write one `::error` to the annotations file and print no `::error` to
  stdout or stderr.
- [x] `mise run build-system:check` passes.
- [x] The workflow rule is tested against a new broken fixture: a
  `prerelease:finalise` step added to the uncached `check-build-system` job.
- [ ] End-to-end: the annotation can only be seen on GitHub when a
  release-path `prerelease:finalise` hits the forensic alert (a draft and tag
  preserved for triage). Ordinary CI runs on this PR will not show it.

## Notes for Reviewers

- The rename of the annotations file and the step lands in one change, so
  the guard and the workflow never disagree about the path.
- `ANNOTATIONS_NOT_RAISED` finds annotating jobs by the static call graph
  from each job's mise tasks to `annotate()`. A new task that annotates
  therefore makes the rule require the final step in its job, with no list
  to keep up to date by hand.
