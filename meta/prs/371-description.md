---
type: "pr-description"
id: "371"
title: "[PP-1104] Decode a command's streamed output whole across invoke's reads"
date: "2026-12-29T19:59:31+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1104"
parent: "work-item:PP-1104"
relates_to: ["work-item:PP-1095", "work-item:PP-1045"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/371"
pr_number: 371
tags: ["build-system", "invoke", "ci"]
revision: "799c84c1aa593a01d8b42d1bf93083ee7b6cdf3a"
repository: "accelerator"
last_updated: "2026-12-30T07:14:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1104] Decode a command's streamed output whole across invoke's reads

## Summary

Invoke 3.0.3 decodes each 1000-byte read of a command's output on its own, so a multi-byte UTF-8 character split between two reads comes out as two or three U+FFFD characters, in both the streamed output and `result.stdout`/`result.stderr`. This PR gives every task in the namespace a runner that decodes each stream with decoder state that carries across reads, so a split character is decoded whole. It also corrects the two docstrings that blamed the defect on something else.

## Changes

- **`WholeCharacterRunner`** (`tasks/shared/streamed_output.py`): a subclass of invoke's `Local` runner whose `read_proc_output` decodes through an incremental decoder for the run's encoding, with `"replace"` errors. A read that holds only part of a character yields no text until the rest arrives, and a character cut off by the end of the stream is flushed as one U+FFFD rather than dropped. Each stream gets its own decoder, so stdout and stderr never share a partial character.
- **Registered once on the namespace** (`tasks/__init__.py`): `ns.configure({"runners": {"local": WholeCharacterRunner}})`, so every task's `context.run` uses it with no change at any call site. The probe tests cover `tasks.ns` and the copy invoke's CLI builds with `Collection.from_module(tasks)`, at the root and in a sub-collection.
- **A guard against bypassing it** (`tests/unit/tasks/test_task_namespace_runner.py`): an AST scan fails if any module under `tasks/` builds its own `Context`, calls `invoke.run`, or imports `run` from invoke, since each would run on the stock runner. The scanner, `runner_bypasses`, lives with the other source scanners in `tests/unit/tasks/task_source_scan.py`, resolves aliased imports, and has a snippet test for each form it catches and for forms it must not flag. Like the other scans, it reads the shared syntax tree and is memoised through `per_source` (#374), so it adds no parse of its own and `forget_per_source_memos()` resets it; the one-parse and own-list tests now cover it.
- **A rule in `tasks/CLAUDE.md`**: every command run through invoke goes through the task's `context`, and code in `tasks/` never builds its own `Context` or calls `invoke.run`. Direct `subprocess` use stays allowed, since it does not decode each read on its own. The rule notes that collection-level configuration has invoke's lowest precedence, so a personal invoke config that sets `runners` overrides it. A test checks the rule names the runner the namespace registers.
- **Docstrings**: `notices.py` `_generated` drops its paragraph on invoke's chunked decode; the generators keep writing to files. `runner_reports.py` `runner_report` no longer blames mise, and says that a saved log copy may carry U+FFFD in place of a split glyph. Its split-glyph tests now cover a glyph split after one byte (three U+FFFD) as well as after two (two U+FFFD).
- **Invoke bounded to its tested major** (`pyproject.toml`): `invoke>=3.0.3,<4`, in place of `invoke>=2.2.1`. The floor is the locked version the runner was tested against, and the ceiling is the next major, because the runner overrides invoke's internal `Runner.read_proc_output`. `uv.lock` still locks invoke 3.0.3; only its recorded specifier changed.
- **Work item, research, plan, reviews and validation** for PP-1104 under `meta/`.
- **Linear sync records** (`.accelerator/state/integrations/linear/last-sync.json`): this PR carries the records of five items. PP-1104 is its own. PP-1106, PP-1109 and PP-1112 are already on `main` without a record, and PP-1103's record on `main` is out of date, so this PR, the next to merge, brings those up to date too. Each PR carries its own record update, because a sync from a checkout without an item's record could create a duplicate issue in Linear. The records of PP-1104, PP-1106 and PP-1112 come from a sync on 2026-12-30 that pushed their latest text to Linear, so each item's last sync is in this PR before it merges. Every other record is as on `main`.

## Context

- Work item: `meta/work/PP-1104-decode-a-command-s-streamed-output-across-invoke-s-read.md`
- Research: `meta/research/codebase/2026-12-29-PP-1104-invoke-streamed-output-decoding.md`
- Plan: `meta/plans/2026-12-29-PP-1104-decode-streamed-output-across-reads.md`
- Validation: `meta/validations/2026-12-29-PP-1104-decode-streamed-output-across-reads-validation.md` (result: pass)
- PP-1045's merged record of the cause is left untouched, as the user decided; PP-1104 records the true cause and links back to it.

The user's decisions of 2026-12-29 are recorded as dated lines in the work item: leave PP-1045's record as it is; land the inventory correction (PP-1095) before or with this fix; word the boundary input as writing the bytes before and after the split as separate writes; add the `tasks/CLAUDE.md` rule; narrow that rule to commands run through invoke; bound invoke as `>=3.0.3,<4`. Following the third decision, the coordinator reworded the invalid-bytes, cut-off and both-streams criteria the same way, each recorded as a dated line.

## Testing

- [x] Subprocess tests run a command that writes the bytes before and after a split `→` as separate writes, through `context.run`, on stdout, stderr and a real pty (`pty=True, fallback=False`), checking both the captured and the streamed text. Each ends with `→` and holds no U+FFFD.
- [x] One command splitting `→` on both stdout and stderr keeps each whole.
- [x] The bypass scanner flags each way round the runner (`Context()`, `invoke.Context()`, an aliased `Context`, `invoke.run`, an aliased `invoke`, `from invoke import run`, aliased or not) and does not flag `context.run`, `subprocess.run`, a type import or another invoke call.
- [x] Invalid bytes still decode as a whole-buffer `decode("utf-8", "replace")` would, and a character cut off by the end of a stream is exactly one U+FFFD, on stdout, stderr and a pty.
- [x] The same cases on invoke's stock `Local` runner show the breakage (`���` for a split, `��` for a cut-off), which shows the inputs really do straddle a read.
- [x] Output is decoded in the encoding the run names (a `latin-1` case).
- [x] A task registered in `tasks.ns`, run through invoke's `Program` as `mise run` does, captures the split character whole.
- [x] On the head rebased onto `main` after #378, `mise run fix && mise run check` exit 0. The full `test:unit:tasks` lane passed (13298 passed, 1 skipped) on the earlier rebase after #370 and #374, and the bare `mise run` exited 0 before the rebases.
- [x] A sync preview (`accelerator work sync --preview`) of the five items whose records this PR carries showed no creation or promotion, only changed text to push for PP-1104, PP-1106 and PP-1112. After those three were synced, a second preview finds them in sync; PP-1103 and PP-1109 already were.
- [x] `measure:baseline-inventory --check` passes against the sealed copies, with #370's corrected `→` entry intact.
- [ ] After the merge: fetch the logs of both `test-unit` legs (ubuntu and macOS) of the first `main` run and confirm the `code-syntax.test.ts` line for `.hljs-diff-deleted → var(--tk-ddel)` holds the `→` intact. This is the one criterion left open; it corroborates the fix, and any other U+FFFD found there goes in a separate work item.

## Notes for Reviewers

- **#370 has merged.** Its correction of the damaged inventory entry is on `main`, and this branch is rebased onto it, so the merge order the user decided is met.
- **Precedence.** The runner is registered at collection level, invoke's lowest configuration precedence. A personal invoke config that sets `runners` overrides it; the `tasks/CLAUDE.md` rule says so.
- **Stdin is out of scope.** Invoke's decoding of keyboard input in `Runner.handle_stdin` is unchanged; no task feeds multi-byte input through it.
- **Saved logs are not corrected here.** The damaged ubuntu entry in `meta/measurements/PP-1014-baseline-inventory.md` was corrected by #370, and sealed log copies stay read-only.
- **The first review is answered in follow-up commits.** The bypass guard moved into the shared scanners with snippet tests and alias resolution, the whole-split case now runs on every run path, and two test helpers were simplified. Moving the rule's detail into a README section and dropping the phrase checks on `tasks/CLAUDE.md` were declined, with the reasons in their threads. The user decided to narrow the rule to commands run through invoke, as recorded in the plan's D10 and in the work item. The user decided to bound invoke as `>=3.0.3,<4`, recorded as the plan's D16 and in the work item, and that thread is resolved.
- **The tests sleep between writes.** Each piece is flushed and followed by a 0.3 s sleep so the kernel delivers the pieces as separate reads, which the stock-runner tests confirm.
