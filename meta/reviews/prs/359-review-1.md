---
type: "pr-review"
id: "359-review-1"
title: "[PP-1022] Record the release guard's post-merge evidence and flush its success lines"
date: "2026-12-28T18:00:21+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:359"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "code-quality", "documentation", "standards"]
review_number: 1
pr_number: 359
tags: ["build-system", "release-guard"]
last_updated: "2026-12-28T18:00:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #359 - [PP-1022] Record the release guard's post-merge evidence and flush its success lines

**Verdict:** COMMENT

The code change is small and correct. `flush=True` on the three release-path success lines follows the existing convention in `tasks/`, and each line has a behavioural test that was red before the change and green after it. The ledger's figures, IDs and counts were cross-checked and agree everywhere they appear. The main concern is in the records: the asset-scan criterion is ticked Met on evidence that differs from its literal wording, and a few status notes were not updated after the merge.

### Cross-Cutting Themes
- **Asset-scan criterion's evidence** (flagged by: documentation, correctness): the scan prints nothing when it passes and covers the staged CLI binaries, so 'shows the scan over each attached asset' is met by inference plus a manual download search. The Met note should say so.
- **Pipe helper's implicit contract** (flagged by: test-coverage, code-quality): the tests are meaningful only because the wrapper is block-buffered and is read before any flush. Make both visible in code.

### Strengths
- ✅ `flush=True` matches the established idiom (gate.py, github.py, cargo_cache_guard.py, filters.py), and the line texts are byte-for-byte unchanged.
- ✅ The tests assert observable delivery, not a mocked `print`. Each print site has its own test, and the red-to-green run is recorded.
- ✅ The ledger's arithmetic (2.52 s, 15.6 s, 22.6 s, 20.5→22.9 s, 1121/1261/2925/1221 s) and its claims about scan coverage check out against the code.
- ✅ The coverage result is recorded openly, with the 8 renames from #358 named and the criterion left open for the user's decision.
- ✅ The new code adds no comments, keeps to 80 columns, and uses the repo's naming style.

### General Findings
- 🔵 **Code Quality**: unflushed stdout keeps coming back. The `vcs reference artefact` print in `tasks/build.py` is still unflushed, but it is off the release path. Consider line-buffering stdout once where the tasks start.
- 🔵 **Documentation**: the macOS post-merge evidence lives in `release-guard-canary-ubuntu`'s notes. `-macos-3` could point to it.

### Additional Findings
- 🔵 `meta/measurements/PP-1014-experiment-ledger.md:1483` — Prerelease 1's falsifier verdict rests on distorted timestamps (correctness)
- 🔵 `tests/unit/tasks/test_build.py:278` — Pipe tests restate the success-line text (test-coverage)
- 🔵 `tests/unit/tasks/test_build.py:371` — Redundant parentheses around a one-line value (standards)


## Inline Comments

### `meta/work/PP-1022-redesign-or-remove-release-guard.md:588-600` — Asset-scan criterion ticked Met on evidence that differs from its wording
**Severity**: major | **Confidence**: high | **Lens**: documentation, correctness

🟡 **Documentation / Correctness**

The criterion asks that both prerelease runs "show the scan over each asset attached to their prerelease". The ledger records that the scan prints nothing when it passes, so the logs show it only by `prerelease:prepare` finishing. The step also covers `_CLI_RELEASE_BINARIES` (48 binaries, `accelerator-verify` among them but not attached), not every attached asset; the 4 visualiser servers are attached but never scanned. The 'no marker in any of the 48 attached binaries' evidence comes from a manual `gh release download` search, not from the step itself. Two different sets of 48 (scanned and attached) make the note easy to misread.

**Suggestion**: Say in the Met note that the scan is silent, so its coverage is inferred over the staged CLI binaries, and that the manual download search stands in for 'each attached asset', visualiser servers included. Alternatively, leave the box unticked until the user accepts that substitution.

---

### `meta/work/PP-1022-redesign-or-remove-release-guard.md:638-640` — Critical-path criterion still says the comparison 'waits for merge'
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

PR #358 is merged as `d66ee540`, but this note still says the pull-request comparison "waits for merge". Reword it to say what it now waits on: the next 8 qualifying pull-request runs after the merge.

---

### `meta/validations/2026-12-26-PP-1022-redesign-release-guard-validation.md:82-92` — Checklist ticked but status text and last_updated not updated
**Severity**: minor | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

The Phase 7 Implementation Status line still says the user's approval and the follow-through 'wait for the merge', and `last_updated` is still the pre-merge time. Update the line (approval given, merged as `d66ee540`, remaining items pending) and bump `last_updated`.

---

### `tests/unit/tasks/test_build.py:1060-1062` — Canary flush test fails with IndexError rather than an assertion diff
**Severity**: minor | **Confidence**: high | **Lens**: test-coverage

🔵 **Test Coverage**

When the line is not delivered, `delivered` is empty and `splitlines()[-1]` raises `IndexError` before the assertion runs. Use `assert delivered.endswith(f"test-loopback scan: sees the canary's marker on {_CANARY_TRIPLE}\n")`, so a regression shows what was delivered.

---

### `meta/work/PP-1022-redesign-or-remove-release-guard.md:646-649` — Release-job checks cited although no post-merge release job has run
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The design note puts the release-path checks in both `prerelease:prepare` and `release:prepare`, but only the prerelease job has run since the merge. Say that the release job calls the same checks, so the prerelease job stands in for it, or say that the release job's own run is still to come.

---

### `meta/work/PP-1022-redesign-or-remove-release-guard.md:688-692` — Prerelease 1's 15.6 s given without its caveats
**Severity**: minor | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The ledger qualifies this reading: it was taken from buffered log lines, and the reading measured as 5.6 was gives 22.6 s, over the bound. Add a short qualifier here so a reader of the work item alone does not take prerelease 1 as a clear pass.

---

### `meta/measurements/PP-1014-experiment-ledger.md:1489` — Garbled phrase 'Measured instead as 5.6 measured locally'
**Severity**: suggestion | **Confidence**: high | **Lens**: documentation

🔵 **Documentation**

This reads as a drafting slip. The plan's version says "measured as 5.6 was"; use that wording here too.

---

### `meta/measurements/PP-1014-experiment-ledger.md:1506-1512` — The 2.5 s attribution falls within the pre-merge spread
**Severity**: suggestion | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

pre.143 (15.5 s) and pre.145 (20.5 s) differ by 5 s, so the +2.5 s difference cannot be separated from run-to-run variation. Mark the 2.5 s as indicative only.

---

### `meta/measurements/PP-1014-experiment-ledger.md:1462-1466` — Why attempt 2 skipped the prerelease is not stated
**Severity**: suggestion | **Confidence**: medium | **Lens**: documentation

🔵 **Documentation**

The named-run note cites the macOS integration job passing on attempt 2. Name the jobs (macOS unit and E2E) whose cancellation on attempt 2 failed `CI passed`.

---

### `tests/unit/tasks/test_build.py:55-59` — Pipe helper's block buffering relies on implicit TextIOWrapper defaults
**Severity**: suggestion | **Confidence**: medium | **Lens**: test-coverage, code-quality

🔵 **Test Coverage / Code Quality**

The helper models a pipe only because `TextIOWrapper` defaults to `line_buffering=False` and `write_through=False`, and because it reads the bytes inside the `redirect_stdout` block. If the helper were 'simplified' (for example to line buffering, or with the return moved after the block), the tests would pass whether or not the code flushes. Pass the two keywords explicitly, and consider binding the bytes read before any flush to a named local.

---


## Per-Lens Results

### Correctness
**Summary**: The flush change is correct, and the new tests check real delivery. The ledger's arithmetic and claims about scan coverage hold. Two judgement calls in the evidence records are worth tightening: the asset-scan tick, and prerelease 1's falsifier verdict resting on buffered timestamps.

### Test Coverage
**Summary**: Each print site has its own behavioural test, and the change is covered proportionately. Minor points: an IndexError instead of an assertion diff in the canary test, the helper's implicit buffering defaults, and message text repeated across tests.

### Code Quality
**Summary**: Small and well scoped, using the existing idiom. The helper's load-bearing read order is implicit. Unflushed stdout is a recurring class of bug, fixed one call at a time.

### Documentation
**Summary**: Figures and IDs agree across all records. The asset-scan criterion is ticked on evidence that differs from its wording. Several status notes (the critical-path note, the validation's Phase 7 line and its last_updated) are stale after the merge.

### Standards
**Summary**: Follows the project's conventions. There is one cosmetic issue: redundant parentheses in one assertion.

---
*Review generated by /accelerator:review-pr*
