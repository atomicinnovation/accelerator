---
type: "pr-review"
id: "381-review-1"
title: "[PP-1096] Name every binary the release marker scan checks, servers included"
date: "2026-12-30T07:39:51+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:381"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["correctness", "test-coverage", "safety", "architecture", "code-quality", "security", "documentation"]
review_number: 1
pr_number: 381
tags: ["build-system", "release", "testing"]
last_updated: "2026-12-30T07:39:51+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #381 - [PP-1096] Name every binary the release marker scan checks, servers included

**Verdict:** COMMENT

The change does what it says. No lens found a way for it to block a good release, let a marked binary through or stage the wrong build. The scan, its log line and the copy are one step, and the server is scanned on the build that ships. The findings are three minor ones and two suggestions: a gap in what the tests pin, two passages of documentation, the order of the refusal's messages, and an older untested check. None needs to block the merge.

This review read the code, ran the staging helper on a stand-in file and ran `test_build.py` against deliberate breaks on a scratch copy. It built and scanned no real release binary. Some CI checks were still running when it was written.

### Strengths

- ✅ `_stage_release_binary` scans, prints and then copies, so a refused binary is neither staged nor named as passing. Prepare then fails before anything is signed, attested, tagged or pushed.
- ✅ The server is scanned in its own task, before the CLI workspace build can write over the same path, so the scanned build is the shipped one.
- ✅ The static-linking check now runs before the scan, so no later check on a binary can refuse it once the log has named it.
- ✅ `test_every_attached_binary_is_scanned` takes the attached set from `_release_uploads`, and treats an unknown file suffix as a binary, so a new kind of attachment fails the test by default.
- ✅ Staging the server without the scan fails six tests.
- ✅ A false refusal of the server is unlikely: it does not depend on the seam crate, and the marker's text appears nowhere in its sources.
- ✅ `RELEASING.md` separates a marker refusal, which must not be re-run or removed, from the three checks that may be.

## Inline Comments

### `tests/unit/tasks/test_build.py:1034-1036` — No test checks which file is staged under each name
**Severity**: minor | **Confidence**: high | **Lens**: Test Coverage

`record` discards the source path, as do the other `copy2` stubs, and the tests that copy real files only assert that the refused file is absent. So nothing holds the file that is staged to the file that was scanned, or to its triple.

I tried two breaks on a scratch copy, and `test_build.py` caught neither:

- `_stage_release_binary` copies some other file instead of `built`.
- `cli_cross_compile` takes every `src` from `TARGETS[0][0]` instead of `triple`. The same break in `server_cross_compile` is caught.

**Impact**: the code is correct today, but a later change could stage an unscanned file, or an arm64 macOS build under the x64 name, with a clean log line beside it. The magic-byte check cannot tell the two macOS architectures apart. PP-1026 is about to rework these loops.

**Suggestion**: record the source here too, and expect `tb.CLI_DIR / "target" / triple / "release" / name`, or the server's equivalent, for every target. That catches both breaks.

---

### `RELEASING.md:105-108` — The marker-refusal diagnosis names a cause that cannot occur and omits the likely one
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

The seam crate reaching a binary cannot put the marker in it. The crate holds only macros, and both the constant in `declare!` and the read in `keep_marker!` are behind `#[cfg(feature = "test-loopback")]`, evaluated in the binary's own crate.

When the feature is the cause, the advised search does not find what enabled it. The Jira, Linear, Shortcut and research binaries never spell `TEST_LOOPBACK_MARKER` themselves, so for them it leads only to the seam's definition.

**Impact**: a maintainer with every release blocked is sent after a dependency that cannot be the cause.

**Suggestion**: for a binary without the feature, name only the marker's text appearing in its sources or dependencies. For a seamed binary, say to look for what enabled `test-loopback` and what turned `debug-assertions` on in the release build. Both are needed, because `declare!` otherwise stops the build with a `compile_error!`.

---

### `tasks/README.md:3198-3202` — Point 8 is tagged [release], but a pull request test now catches the usual mistake
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

`test_every_attached_binary_is_scanned` builds the attached set from `DISPATCHED_SUBBINARIES`, so a dispatched token missing from `_CLI_RELEASE_BINARIES` now fails on the pull request. I removed `accelerator-jira` on a scratch copy and the test named its four binaries.

This point still ends in **[release]**, and the paragraph after the checklist still says "only the 1↔7 pair is caught before the release job".

**Impact**: the checklist is wrong about where the mistake surfaces, and does not tell someone who sees this test fail that a missing `_CLI_RELEASE_BINARIES` entry is the usual cause.

**Suggestion**: tag the point **[PR]**, and say that a separate task left out of a prepare task, or without its musl check, still surfaces only at release or not at all. Add the 1↔8 pair to the closing paragraph.

---

### `tasks/build.py:386-389` — The refusal prints the message without the staged name first
**Severity**: suggestion | **Confidence**: high | **Lens**: Code Quality

An uncaught chained exception prints its cause first. I ran the helper on a marked stand-in file under `invoke`: the log shows the old message, which begins with the built path, then "The above exception was the direct cause...", and the message that begins with the staged name comes last.

**Impact**: small, since the last line is the right one. But `RELEASING.md` tells a maintainer to recognise this refusal by a message that begins with a staged file name, and the first error in the log does not.

**Suggestion**: `raise RuntimeError(f"{asset.name}: {refusal}") from None`. The new message already contains the whole of the old one.

---

### `tests/unit/tasks/test_build.py:1130-1142` — The magic-byte refusal of a shipped binary is untested
**Severity**: suggestion | **Confidence**: high | **Lens**: Test Coverage

This class pins the insecure-bypass and static-linking refusals but not the magic-byte one. On a scratch copy, removing `_assert_magic_bytes` from either cross-compile loop failed no test in `test_build.py`. The gap is older than this pull request, but the claim that nothing refuses a binary after its line is printed rests on this check's position too.

**Impact**: a later change could drop the check, or move it after staging, unnoticed.

**Suggestion**: for each task, write ELF magic for a macOS target, expect `unexpected magic bytes`, and assert that the binary is neither staged nor named.

---

## Per-Lens Results

### Correctness

**Summary**: Sound. Every dispatched sub-binary and the launcher pass through `_stage_release_binary` on all four targets, matching what `_release_uploads` attaches. Twelve CLI binaries and one server on four targets give the 52 lines the description states.

**Comments**: none.

### Test Coverage

**Summary**: The scan, its line and the refusals are well covered. Nothing checks which build is copied.

**Comments**: 

- `tests/unit/tasks/test_build.py:1034-1036` (minor): No test checks which file is staged under each name
- `tests/unit/tasks/test_build.py:1130-1142` (suggestion): The magic-byte refusal of a shipped binary is untested

### Safety

**Summary**: Fails closed before anything is staged, signed or pushed. The recovery steps match the workflow.

**Comments**: none.

### Architecture

**Summary**: One staging step serves both tasks, and the debug archives are built from the scanned servers.

**Comments**: none.

### Code Quality

**Summary**: Small and well factored. One suggestion on how the refusal reads in a log.

**Comments**: 

- `tasks/build.py:386-389` (suggestion): The refusal prints the message without the staged name first

### Security

**Summary**: Closes a real gap in a release control, with no new exposure of secrets or untrusted input.

**Comments**: none.

### Documentation

**Summary**: Largely accurate against the code. Two passages need correcting.

**Comments**: 

- `RELEASING.md:105-108` (minor): The marker-refusal diagnosis names a cause that cannot occur and omits the likely one
- `tasks/README.md:3198-3202` (minor): Point 8 is tagged [release], but a pull request test now catches the usual mistake

---
*Review generated by /accelerator:review-pr*
