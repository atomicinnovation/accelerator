---
type: "codebase-research"
id: "2026-12-29-PP-1096-naming-each-asset-the-prerelease-scan-checks"
title: "What naming each scanned asset and covering the visualiser servers needs"
date: "2026-12-29T23:40:39+00:00"
author: "Toby Clemson"
producer: "research-codebase"
status: "complete"
work_item_id: "PP-1096"
parent: "work-item:PP-1096"
relates_to: ["codebase-research:2026-12-25-PP-1022-release-guard-redesign-candidates", "work-item:PP-1022", "work-item:PP-1014"]
topic: "What naming each scanned asset and covering the visualiser servers needs"
tags: ["research", "codebase", "build-system", "release-guard", "test-loopback", "visualiser"]
revision: "42308d8c6753e4aca7848a36d7b3aaedb33548e4"
repository: "accelerator"
last_updated: "2026-12-29T23:40:39+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What naming each scanned asset and covering the visualiser servers needs

**Date**: 2026-12-29 23:40 UTC
**Author**: Toby Clemson
**Git Commit**: 42308d8c (empty working copy on `main` at `a753c6e7`)
**Branch**: jj workspace `prerelease-scan-assets`, on `main`
**Repository**: accelerator

## Research Question

For PP-1096: where does the test-loopback scan run and what does it report
today, how do assets reach it, which tests cover it, what would each
acceptance criterion need, and which claims in the item does the code
contradict?

## Summary

- The scan is one byte search, `_assert_no_test_loopback`
  (`tasks/build.py:367`), called from one place in the release path: the
  staging loop of `cli_cross_compile` (`tasks/build.py:521`). It checks 12
  binaries on 4 triples, 48 in all, and prints nothing when they pass.
- The visualiser server is built and staged by a different task,
  `server_cross_compile` (`tasks/build.py:446`), which runs first. That task
  searches for another marker, `ACCELERATOR_VISUALISER_E2E_INSECURE`, also
  silently. It never searches for the test-loopback one.
- **The server needs no marker of its own.** It has no `test-loopback`
  feature and no dependency on the seam. The scan matches the shared suffix
  `TEST_LOOPBACK_MARKER`, so it would catch the server if it ever took the
  seam. This answers the item's open question.
- **Do not scan the server from `cli_cross_compile`'s target directory.**
  That task's workspace build compiles the server a second time and
  overwrites the file, after the shipped copy was staged. Scan it in
  `server_cross_compile`, or scan the staged file.
- **Print from the staging callers, not inside `_assert_no_test_loopback`.**
  The canary proof and the release-guard lane call that function too, so a
  line printed there would name binaries that never ship.
- With both changes a prerelease log would name 52 binaries. The release
  attaches 48 unarchived ones. The 4 `accelerator-verify` shims are the
  whole difference.
- The second criterion cannot be met as literally worded: no visualiser
  server can be built with the marker today. It needs a reading (see Open
  Questions).

## Detailed Findings

### Where the scan runs

`prerelease_prepare` and `release_prepare` (`tasks/release.py:229`, `:261`)
run the same sequence:

1. `build.frontend`
2. `build.server_cross_compile` (`:237`, `:273`)
3. `build.cli_cross_compile` (`:238`, `:274`), the only step that scans
4. the staged-launcher checks, the tree-archive pin gate, the debug archives
   and the notices

Signing, attestation and publishing are later workflow steps
(`.github/workflows/main.yml:1228-1262`), so a failure in prepare stops all
three. The stable release job runs prepare twice, once for the release and
once for the post-stable prerelease (`main.yml:1425`, `:1462`). Both tasks
are also standalone leaves, `build:server:cross-compile` and
`build:cli:cross-compile` (`mise.toml:240`, `:245`).

No pull-request lane runs either cross-compile. The release-guard lane runs
the scan function, but only on canary builds.

### What the scan does

- `_carries_test_loopback_marker` (`tasks/build.py:386`) reads the whole file
  and looks for `TEST_LOOPBACK_MARKER_SUFFIX` (`:108`).
- `_assert_no_test_loopback` (`:367`) raises `RuntimeError` with the path it
  was given, or returns nothing.
- `_guard_refuses` (`:390`) wraps that function for
  `_prove_scan_sees_cross_compiled_canary` (`:426`), added by PP-1022. The
  proof runs after each triple's staging loop.

The scan reads `cli/target/<triple>/release/<name>` **before** the copy into
`dist/release/`. A refusal therefore names the target path, for example
`.../aarch64-apple-darwin/release/accelerator-linear`. That gives the binary
and the triple but not the asset name, `accelerator-linear-darwin-arm64`.

### What the log shows today

The `v1.24.0-pre.146` job log (job 161770384775) has four lines from the
scan's proof and none from the scan:

```
test-loopback scan: sees the canary's marker on aarch64-apple-darwin
```

It has one such line per triple, each stamped when printed because the call
passes `flush=True` (`tasks/build.py:440`). The staged-launcher checks also
print and flush (`:706`, `:736`). These are the wording and flushing patterns
to follow.

### How assets reach the scan, and the release

| Binaries | Built by | Staged as | Marker scan | Attached |
|---|---|---|---|---|
| launcher | `cli_cross_compile` | `accelerator-<platform>` | yes | yes, 4 |
| 10 cli sub-binaries | `cli_cross_compile` | `accelerator-<token>-<platform>` | yes | yes, 40 |
| `accelerator-verify` | `cli_cross_compile` | `accelerator-verify-<platform>` | yes | no |
| visualiser server | `server_cross_compile` | `accelerator-visualiser-<platform>` | **no** | yes, 4 |

- `_CLI_RELEASE_BINARIES` (`tasks/build.py:55`) lists the 12 scanned names.
- `DISPATCHED_SUBBINARIES` (`tasks/shared/paths.py:40`) lists the 11
  sub-binaries, the visualiser first.
- `_release_uploads` (`tasks/github.py:274`) builds the attached set from the
  launcher plus `DISPATCHED_SUBBINARIES`. `sign_staged_binaries`
  (`tasks/signing.py:65`) signs the same set.
- `TARGETS` (`tasks/shared/targets.py:8`) pairs each triple with its platform
  alias. Asset names carry the alias, so a line that also gives the triple
  must take both from here.

`v1.24.0-pre.146` attaches 135 assets, and 48 are unarchived binaries. The
rest are 48 binary signatures, 32 tree-archive files, 4 debug archives, the
manifest and its signature, and the notices. The 4 debug archives hold the
staged visualiser binary itself (`tasks/build.py:759-803`), so scanning that
binary covers them too.

### The server is compiled twice

`cli_cross_compile` runs `cargo zigbuild` on the workspace manifest, which
has `visualiser/server` as a member and no `default-members`
(`cli/Cargo.toml:4`). It therefore builds the server again, into the same
`cli/target/<triple>/release/accelerator-visualiser` that
`server_cross_compile` staged from. The pre.146 log shows it: eight
`Compiling accelerator-visualiser` lines, four in each stage.

The shipped bytes are those of the first build. Two shortcuts are therefore
wrong:

- Scanning that target path from `cli_cross_compile` checks a binary that
  does not ship.
- Adding `accelerator-visualiser` to `_CLI_RELEASE_BINARIES` overwrites the
  staged server with the second build. It also skips
  `_assert_no_e2e_insecure`, which only `server_cross_compile` calls.

### The server and the test-loopback seam

- `cli/visualiser/server/Cargo.toml` has three features: `default`,
  `embed-dist` and `dev-frontend`. Asking cargo for `test-loopback` there is
  an unknown-feature error.
- Five packages declare the feature: the launcher, `jira`, `linear`,
  `research` and `shortcut`, plus the canary, which never ships.
- `tests/unit/tasks/test_test_loopback_seam.py:105` fails any package that
  depends on the seam outside the seamed set. That set excludes the
  visualiser, because `tasks/shared/dev_builds.py:16` leaves the server out
  of `SUBBINARIES`. A pull request that gave the server the shared seam would
  fail today.
- That test does not look for a hand-copied marker in an unseamed crate. The
  new scan would be the only check that catches one in the server.

So the server cannot carry the marker by a normal route now. The new scan
guards against future change.

### Where the change could go

**Option 1: scan inside each staging loop (recommended).** Add a small helper
that takes the source, the asset path and the triple, runs
`_assert_no_test_loopback`, and prints the line. Call it from both loops.

- It covers prerelease, release and both standalone leaves without touching
  `tasks/release.py`.
- It keeps the item's assumption that no job or step is added.
- It refuses before the copy, so a marked binary is never staged.
- The server's lines come first, before any canary proof has run. This does
  not weaken the result: a failed proof still stops prepare.

**Option 2: scan `dist/release/` once, after both cross-compiles.** Drive it
from the launcher plus `DISPATCHED_SUBBINARIES`.

- It checks the exact files that get signed, and its set equals the attached
  set by construction.
- It needs a new call in both prepare tasks, and mocks for it in
  `tests/integration/tasks/test_release.py`.
- It drops the scan from the standalone leaves unless the loop scan stays.
- A marked binary would already be in `dist/release/` when it failed.

With option 1, a unit test comparing the named set with the unarchived
binaries in `_release_uploads()` would give option 2's main benefit: an
attached binary that nobody scans would fail on the pull request.

### Tests that cover this code

| Test | Covers | Effect of the change |
|---|---|---|
| `tests/unit/tasks/test_build.py:460` `TestAssertNoTestLoopback` | pass and refusal on byte strings | unchanged if the signature stays |
| `test_build.py:942` server cross-compile | cargo arguments | must keep passing; its fixture already stubs the scan |
| `test_build.py:962`, `:1002` cli cross-compile | cargo arguments; stop on an unproven canary | same |
| `test_build.py:1024` `TestProveScanSeesCrossCompiledCanary` | canary proof, its line and its flush | unchanged if printing stays in the callers |
| `tests/integration/release_guard/test_release_guard.py:165-205` | the scan on real canary builds | unchanged |
| `tests/integration/tasks/test_release.py:124`, `:207` | the order of prepare's steps | unchanged under option 1 |

No test shows `server_cross_compile` refusing a binary for either marker, or
shows either loop scanning real files. The `staging_nothing` fixture
(`test_build.py:864`) stubs every check and the copy.

Three traps for new tests:

- `cli_binary_path` and `subbinary_asset_path` bind `RELEASE_STAGING` as a
  default argument (`tasks/shared/paths.py:119-135`). Patching
  `tb.RELEASE_STAGING` does not redirect them, so an unstubbed copy writes
  into the real `dist/release/`. Existing tests patch `tb.cli_binary_path`
  itself (`test_build.py:195`).
- Several tests replace `_assert_no_test_loopback` with a one-argument
  function (`:874`, `:1009`, `:1090`). Adding a required argument breaks them.
- `_delivered_through_a_pipe` (`:55`) already proves that a line is flushed.
  Reuse it.

The inner loop is `mise run test:unit:tasks --filter <expression>`.

### What each acceptance criterion needs

1. **The log names every scanned asset.** Print one flushed line per asset
   from both loops, with the asset name and the triple. Test both tasks: 48
   lines from the cli, 4 from the server, and delivery through a pipe. Using
   the exact attached file name makes criterion 3 a plain set comparison.
2. **A marked server fails, and is named.** Call the scan in
   `server_cross_compile`. Test it with a file that has valid magic bytes and
   contains the marker, and assert that the error names the server and that
   nothing was staged for it. To name the *asset*, the message must change or
   the helper must add the name. See Open Questions on "built with".
3. **The first prerelease after merge matches.** This can only be shown after
   merge. Compare the names in the job log with `gh release view --json
   assets`. Expect 52 named and 48 attached, the difference being the 4
   `accelerator-verify` shims. They ship inside the plugin from `bin/`, not
   as release assets (`tasks/signing.py:69-71`).
4. **`mise run` exits 0.** Nothing specific to this item was found that would
   prevent it. It was not run for this research.

### Documents to update with the code

- `RELEASING.md:117` calls the scan "the scan of every shipped artefact".
  That is untrue until the server is covered.
- `tasks/README.md:590` says only `build:cli:cross-compile` refuses the
  marker.
- The docstrings of `_assert_no_test_loopback` (a binary is "covered once it
  joins `_CLI_RELEASE_BINARIES`"), `server_cross_compile` and
  `cli_cross_compile`.

## Where the Item and the Code Disagree

1. **"A visualiser server built with the test-loopback marker"** (criterion
   2). No such build is possible: the crate has no such feature.
2. **"The scan runs over the staged assets"** (criterion 2). It runs over
   cargo's output before staging, and its error names that path.
3. **"The scan stays in `cli_cross_compile` (or the staging step)"**
   (Assumptions). The server is staged by `server_cross_compile`, so the scan
   has to be called there as well, or moved after both.
4. **"Archives that wrap scanned binaries are not scanned separately"**
   (Drafting Notes). This is right for the debug archives. The 8 attached
   `driver` and `browser` archives wrap third-party binaries that nothing
   scans for the marker. Their protection is the digest check
   `_assert_assembled_matches_pins` (`tasks/release.py:132`).
5. **An omission:** the item does not say that the server already has a
   scan of its own for `E2E_INSECURE`, which is just as silent. The item does
   not ask for lines from it.

The other factual claims checked hold: 48 scanned binaries, `accelerator-verify`
among them but unattached, 4 unscanned servers, 135 assets on pre.146, and a
silent pass. The item uses "48" for two different sets, as the PR #362 review
noted: the 48 scanned (44 attached, 4 shims) and the 48 attached (44 cli, 4
servers).

## Code References

- `tasks/build.py:55` - `_CLI_RELEASE_BINARIES`
- `tasks/build.py:367-395` - the scan, its predicate and the canary's wrapper
- `tasks/build.py:426-442` - the canary proof and its flushed line
- `tasks/build.py:446-461` - `server_cross_compile`
- `tasks/build.py:506-529` - `cli_cross_compile`
- `tasks/release.py:229-246`, `:261-282` - the prepare tasks
- `tasks/github.py:240-297` - the attached set
- `cli/test-loopback-seam/src/lib.rs` - the marker and the compile guard

## Historical Context

- `meta/work/PP-1022-redesign-or-remove-release-guard.md:589-610` - the
  criterion accepted on stand-in evidence, which led to this item.
- `meta/measurements/PP-1014-experiment-ledger.md:1801-1818` - that evidence:
  a manual search of all 48 attached binaries in pre.145 and pre.146 found no
  marker. The server is therefore not expected to fail the new scan.
- `meta/reviews/prs/362-review-1.md:125-136` - the review that asked for the
  note about new seamed crates and spotted the two sets of 48.

## Related Research

- `meta/research/codebase/2026-12-25-PP-1022-release-guard-redesign-candidates.md`

## Open Questions

Both are readings of a criterion for the user to confirm.

1. **What proves that a marked server is refused?** Recommended: a unit test
   that runs `server_cross_compile` over a file containing the marker. The
   release-guard lane already proves that the scan sees the marker in a real
   build. The alternative is to give the server the seam just to test it,
   which adds a test-only feature to a shipped binary.
2. **Does "attached binary asset" mean only the 48 unarchived binaries?**
   Recommended: yes, with the `driver` and `browser` archives recorded as out
   of scope because they are third-party and pinned by digest. The
   alternative is to unpack and scan them, which this item does not size.
