---
type: "pr-description"
id: "264"
title: "[PP-906] Escape Markdown pushed to Linear and warn when Linear rewrites it"
date: "2026-11-24T18:57:20+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-906"
parent: "work-item:PP-906"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/264"
pr_number: 264
tags: []
revision: "6523c4d21cfe84921f61aae63b5a3e0ca13ff031"
repository: "accelerator"
last_updated: "2026-12-24T12:00:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-906] Escape Markdown pushed to Linear and warn when Linear rewrites it

## Summary

Linear's parser changes the meaning of two things our hard-wrapped work items
write all the time. It turns a bare dotted token such as `crates.io` or
`server.pid` into a link. It also turns a wrapped line holding only `0160.`
into an ordered list. Every description sent to Linear is now escaped so that
Linear reads both as plain text, and local files stay unchanged. Every body
push to any tracker now also compares what was stored with what was sent. A
push whose meaning changed is reported on stderr and marked in the sync
baseline until it is resolved, or accepted when Linear cannot store the
text.

The goal is that a local work item can be synced to and from Linear
repeatedly. Syntax Linear cannot represent at all gets no special handling.
Instead, the push reports the rewrite, and a pull adopts Linear's form.

## Changes

### Escaping (`markdown::linear`, `linear-client`)

- **New `cli/markdown/src/linear` module** with two rules, both probed against
  Linear's live parser.
  - **The digit rule** escapes a lone number on a continuation line.
  - **The dotted-token rule** escapes the `.` in tokens Linear would link,
    and in any token with a non-ASCII last label. It
    uses a pinned IANA root-zone snapshot (`tlds-alpha-by-domain.txt`) and
    reads labels the way Linear does, including combining marks and format
    characters (NFD or NFC). Tokens split by inline markup are never linked
    by Linear, so they are left alone.
- **`escape_for_push` never changes a body's meaning.** All escapes are applied
  in one pass. Only if that changes how the body reads are they added back one
  at a time, and only those that keep the meaning are kept.
- **`linear-client`'s new `Description` type** escapes every description on
  `issueCreate` and `issueUpdate`. This covers `linear create`, `linear
  update`, `work sync`, draft promotion, `work create --push`, `work
  create-batch --push` and `work update --push`. `--verbatim` on `linear
  create` and `linear update` sends the text exactly as given.
- **New `linear update --body-file <PATH>`**, matching `linear create` and
  the Jira and Shortcut commands. An unreadable file is refused with
  `E_UPDATE_NO_FILE` (exit 115).

### Reporting a rewritten push (`work-adapters`, `work-cli`)

- **`BodyComparison::push_fidelity`** judges each push's read-back with
  PP-880's equivalence: preserved, rewritten, or unjudgeable when the stored
  description has no Markdown form. A push that was not read back has no
  verdict. A rewrite always names at least one changed line and where it is
  in the file.
- **Every push site prints the warning**: `work sync`, `work promote`, `work
  create --push`, `work create-batch --push` and `work update --push`. It
  looks like this:

  ```text
  warning: meta/work/0001-a.md: rewritten on push: Notes
  note: meta/work/0001-a.md: Notes, lines 12-14: sent `a⏎⏎b`, stored `a⏎b`
  ```

  The push still succeeds, the baseline is recorded and exit codes are
  unchanged. Line breaks show as `⏎`, because a `\n` marker would be mistaken
  for one of the backslash escapes these lines are full of. Every command
  names the item by its path in the repository.
- **The rule is domain logic** (`work::sync::{push_fidelity, push_verdict,
  rewrite_mark}`). `work-adapters` judges the read-back and stores the JSON;
  `work` decides whether a write keeps, replaces or accepts the mark.
- **A verdict survives what follows it.** A push whose baseline write fails
  still warns. A promotion keeps its retitle's verdict when its last read
  fails, reports it whichever run finishes it, and does not judge a remote a
  person edited in between. A create resumed from its marker is judged too.
- **A conflict after a push that was never read back** warns `possibly
  rewritten on push`, since the remote may hold the tracker's own rewrite.
- **Warnings print through a testable seam.** `create`, `update` and
  `promote` print through `report(out, err) -> ExitCode`, so tests assert
  what reaches stdout and stderr and the exit code.
- **What the baseline records.** Each `last-sync.json` entry gains
  `rewritten_on_push`: `false` when the tracker kept the meaning,
  `"unjudgeable"`, or the rewrite. An entry without it is read and judged by
  the next `work sync`. That finds issues rewritten before this release,
  pushes never read back, and records an older release dropped.
  - All per-item writes go through `BaselineStore::record`. A lint and the
    featureless dev build keep the test-only `seed` out of production code.
  - Unknown keys, and a record this build cannot read, survive its writes.
  - A document that cannot be parsed is copied aside before it is replaced.
- **While a rewrite stands**, every sync and `work update --push` warns `still
  rewritten on push`, and `work list` shows `· rewritten on push`.
- **Rewrites Linear cannot avoid.** `BodyDialect::unstorable` lets a tracker
  say which characters it cannot store as text. Linear answers by parsing the
  body: an escaped `<` or `&`, or a `|` in a table cell. A rewrite those alone
  explain offers `accelerator work update <path> --accept-rewrite` instead of
  the backticks advice.
- **Accepting a rewrite** keeps the record and makes no tracker call. A
  SHA-256 over the whole rewrite identifies it, so any different rewrite
  warns again.

### Simulator and captures (`tracker-test-support`, fixtures)

- **The Linear simulator and the capture oracle share one model**,
  `linear_autolinker::linear_leaves_bare`, and a tokenizer apart from the
  escaper's. A test holds the simulator to every recorded probe but ten,
  each named with its reason.
- **Live captures from the `TES` team**, each passed through the standard
  allowlist and documented in the fixture READMEs:
  - `linear-rewrites/`: the unescaped and escaped fragments, and the comment
    read-back.
  - `linear-autolink-probes/`: dotted tokens and the TLD sweep, entities, the
    second push of pulled entities, and tokens split by markup or holding
    combining marks.

### Skills, evals and docs

- **Skills that pass on the warnings:** `/sync-work-items`,
  `/create-work-item` and `/extract-work-items` relay the rewrite warning.
  `/sync-work-items` and `/list-work-items` also relay the mark.
- **Skills that gain flags:** `/update-linear-issue` gains `--body-file`. It
  and `/create-linear-issue` say when not to use `--verbatim`.
- **Stored text is data.** The relaying skills follow no instruction in it.
- **Targeted evals re-run** under the new skill digests, one commit per skill,
  all passing in full:
  - `/sync-work-items`: 1–4
  - `/create-work-item`: 40, 48, 51, 62 and 66
  - `/extract-work-items`: 8–10
  - `/list-work-items`: 1
- **Evals that feed each skill a rewrite warning**, all passing in full. A
  Rust test holds each fed block to what the CLI prints:
  - `/sync-work-items` 5, 6 and 7: a rewritten push, a rewrite Linear cannot
    avoid, and an instruction planted in a stored line
  - `/list-work-items` 2: the rewritten and accepted labels
  - `/create-work-item` 76 and `/extract-work-items` 14: a rewritten push
  - `/update-linear-issue` 1: a `--body-file` update sent without `--verbatim`
- **CHANGELOG** entries under Breaking (the escaping), Added, Fixed and
  Migrations.

## Context

- Work item: `meta/work/PP-906-linear-push-corrupts-markdown-content.md`
- Plan: `meta/plans/2026-11-23-PP-906-escape-linear-bound-markdown-on-push.md`.
  Each phase's "As landed" notes record where the code departs from the plan.
- Research:
  `meta/research/codebase/2026-11-23-PP-906-linear-push-corrupts-markdown-content.md`
- Reviews: `meta/reviews/work/PP-906-…-review-1.md` and
  `meta/reviews/plans/2026-11-23-PP-906-…-review-1.md`
- Validation:
  `meta/validations/2026-11-23-PP-906-escape-linear-bound-markdown-on-push-validation.md`
- PR review: `meta/reviews/prs/264-review-1.md`. All 10 threads are answered;
  its two deferrals to PP-1005 were then done here.
- Follow-up: PP-1005, re-scoped to whether an older release should be kept
  from dropping an accepted rewrite.

## Testing

- [x] The full `mise run` exits 0 after the second review's fixes: 9,185
  `test:unit:cli` tests passed with 2 skipped, and `cli/` line coverage is
  94.61%.
- [x] Every behaviour change was written test-first. The probe and
  convergence tests were checked by mutation: breaking a recorded list made
  them fail and name the probe.
- [x] Live captures on `TES` (`TES-38` to `TES-41`). Every scratch issue was
  deleted and confirmed `trashed: true`, and `.accelerator/config.local.md`
  was restored and checked with `cmp`.
- [x] Settling across push → pull → push, measured live: every meaning-changing
  case settles after one cycle, except doubly-encoded `<` and `&` (`E004`,
  `E018`), which take two. A test pins this.
- [ ] Phase 12, post-merge verification. It runs by hand against the `PP` team
  once this release has reached everyone who pushes there, because an older
  build re-corrupts what it pushes. It audits and repairs affected items,
  checks the tables of `PP-87` and `PP-22` by hand, and checks the web UI.
  The plan stays `in-progress`, and PP-906's two post-merge acceptance
  criteria stay open until it is done.

## Notes for Reviewers

- **Stacked on #246** (`0333-always-write-work-item-tags`). Review against
  that base.
- **Edits to other work items.** The edits to PP-167, PP-876 and PP-907 are
  cross-references to PP-906.
- **⚠️ The first `work sync` after the upgrade reads every linked issue once**
  and reports each one a tracker had already rewritten.
- **⚠️ Upgrade together.** An earlier release still pushes unescaped, and a
  baseline write by one drops what this release recorded. The next sync here
  judges those items again, but an accepted rewrite must be accepted again.
- **Where to look first:**
  - `escape_for_push` in `cli/markdown/src/linear.rs`, for the rule that an
    escape never changes meaning.
  - `work::sync::rewrite_mark`, for the rule, and `push_fidelity.rs` in
    `work-adapters`, for the judgement.
  - `BaselineStore::record`, for the single route by which every per-item
    baseline write sets, keeps or clears the mark.
  - `judging_unjudged_entries` in `run.rs`, and `finish_promotion`.
- **What Linear cannot store, by decision:**
  - No form of `<`, `&` or a table cell's `|` survives as text, whether sent
    as an entity or behind a backslash. The push reports the rewrite, names
    the character, and offers `--accept-rewrite`; a pull adopts Linear's form.
  - Linear stores comments exactly as sent, so `comment add` does no escaping
    and has no `--verbatim`.
  - Linear leaves a non-ASCII last label bare unless the root zone lists it
    (`foo.café` bare, `foo.рф` linked). The escaper escapes both, and Linear
    drops the backslash.
- **Known limits:**
  - A literal `⏎` in a body looks the same as a line break in a warning.
  - On `/create-work-item` evals 48 and 66, the graders could check "the
    draft is unchanged" only from the response text. Both evals still pass.
  - The visualiser kanban end-to-end specs sometimes rewrite
    `cli/visualiser/server/tests/fixtures/meta/work/0001-first-work-item.md`
    (`draft` → `ready`). This flakiness predates this PR.
