---
type: "pr-review"
id: "334-review-1"
title: "[PP-1063] Add single-core and memory parts to the runner speed probe after a failed first calibration"
date: "2026-12-24T00:47:20+00:00"
author: "Toby Clemson"
producer: "review-pr"
status: "complete"
target: "pr:334"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "performance", "documentation"]
review_number: 1
pr_number: 334
tags: ["runner-speed", "probe", "calibration"]
last_updated: "2026-12-24T00:47:20+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Code Review: #334 - [PP-1063] Add single-core and memory parts to the runner speed probe after a failed first calibration

**Verdict:** COMMENT

The PR does what the plan's fails path asks, and the code is well shaped. Units are frozen, hashable values that run themselves. The pool's methods are named for the domain (`run_on_every_cpu` / `run_on_one_cpu`). The parent digest is computed once per distinct unit, outside the timed region. Nothing downstream needed to change. The ledger entry's derived figures all check out against its table.

The concerns are about the instrument, not the code. Both are worth settling before `speed-calibration-ubuntu-2`, because that is the last calibration before the failure path. First, the shorter SHA-256 unit cannot improve the compute parts' separation multiple, and it probably makes it worse. Second, the memory part times allocation and page-fault work as well as memory movement.

### Cross-Cutting Themes

- **The measurement is shaped by fixed-length noise** (flagged by: performance, correctness). The guard band is set by one stalled repeat, and stalls do not scale with the unit. Halving `UNIT_ROUNDS` shrinks the signal, and the memory part adds per-call fault cost to a short figure. Both lower the chance that the second calibration separates the groups for the reason it is meant to.
- **A part's definition lives in two places** (flagged by: architecture, code quality). `unit_of` and `_runner_of` each fall through to a default, where the old table failed loudly on an unknown part.

### Tradeoff Analysis

- **Step budget vs measurement signal**: the settled 20 s budget forces shorter units. The suggestion is not to change the budget. It is to spend it unevenly: keep the single-core unit long and shorten the all-core unit, which has already failed. That costs the shared parent digest (D42).

### Strengths

- ✅ `Sha256Chain` and `MemorySweep` are frozen dataclasses. Dataclass equality checks the class, so the two never collide as `_ParentDigests` keys, and all-core and single-core correctly share one cached digest.
- ✅ The parent's digest is computed after `elapsed` is taken, so the parent's own unit run never enters a timed repeat.
- ✅ `_rotate` assigns memoryview slices into a separate bytearray, which is one memmove per half with no intermediate copy. Two 64 MiB buffers are larger than an EPYC CCD's L3.
- ✅ All three parts run under one `_Deadline`, so the 60 s hang guarantee extends to the new parts without a second mechanism.
- ✅ `test_the_shipped_workload_has_the_pinned_checksum` protects the sweep's internals without asserting on them. `test_the_task_computes_each_distinct_unit_once_to_check_the_workers` would catch a missing cache or one keyed wrongly.
- ✅ The ledger entry fills the calibration template. Its group spans, its 0.049 gap, its 0.2905 guard band, the 0.17 multiple and the 0.532 shortfall all match the table.
- ✅ The 20 s budget, the unit sizes, the part order and the checksum agree across README, plan, work item and code.

### General Findings

- 🔵 **Test Coverage**: the failure paths are reached only through the first (all-core) part. Every disagreement, timeout and failing-repeat test fails on the all-core warm-up. Add one test where all-core agrees and the memory unit disagrees or stalls, so that a per-part refactor cannot skip the check or reset the deadline on the one-CPU path.
- 🔵 **Correctness**: a part's figure is `median_low`, which ignores one stalled repeat, but the guard band is set by one. When reading `speed-calibration-ubuntu-2`, record whether each part's guard band comes from a single outlier repeat, as both widest spreads in the first experiment did.
- 🔵 **Architecture**: the pinned checksum covers only unit digests. Now that all-core and single-core share a unit, swapping their order or changing a part's spread leaves the checksum unchanged. Either fold each part's name and spread into the checksum input, or record that they are deliberately left out.
- 🔵 **Code Quality**: `_PartRepeats._agreed_digest` caches what `_ParentDigests` already holds, and it also doubles as a "has a repeat run" flag. Give each piece of state a single meaning.
- 🔵 **Documentation**: planning decision 10 (plan line 307) now cites the 20 s budget (D44) but still says a repeat takes "about 0.5 s". Either update it consistently, or leave the planning decisions as history and let D43 and D44 supersede them.

## Inline Comments

### `tasks/shared/runner_speed_probe.py:29` — A shorter SHA-256 unit can hold or shrink the gap-to-guard-band ratio, but never grow it
**Severity**: major | **Confidence**: medium | **Lens**: Performance + Correctness

🟡 **Performance + Correctness**

The first calibration's two widest spreads came from one repeat each that ran about 0.26 to 0.29 s slower than the others. Baseline rep 4 ran 1.1621 to 1.4526 with a figure of 1.1958. Candidate rep 6 ran 1.1362 to 1.4238. Most other repetitions stayed within 1 to 3%. That pattern looks like stalls of a fixed length, such as CPU steal or a neighbour burst on one core, not a slowdown in proportion. An all-core repeat ends only when its slowest worker ends, so a stall on any core adds its whole length.

`guard_band` is the widest single-repetition spread, so one stall sets it, and a stall does not shrink with the unit. The gap does. At 1.0M rounds the gap scales by about 0.56, from 0.049 s to about 0.027 s. If the band stays near 0.29 s, the multiple falls from 0.17 to about 0.09. If the noise is in proportion, the multiple stays the same. Either way, the shorter unit cannot help the all-core part separate. The single-core part uses the same 1.0M-round unit, and it is now one of the two new candidates.

The 20 s budget and the separation rule are settled. This finding is about how the budget is spent across the parts.

**Suggestion**: Before `speed-calibration-ubuntu-2`, think about sizing the compute units separately: keep the single-core unit long and shorten only the all-core unit, since that part has already failed. This costs the shared parent digest. At the least, record this expectation, so that an all-core fail in the second experiment is not read as new evidence. When reading it, compare `highest - figure` with `figure` for each repetition. A constant excess points to fixed-length stalls.

---

### `tasks/shared/runner_speed_probe.py:73-81` — The memory part also times three fresh 64 MiB allocations and their first-touch page faults
**Severity**: major | **Confidence**: medium | **Lens**: Correctness + Performance

🟡 **Correctness + Performance**

The parent times the whole `MemorySweep()` call, and that call does more than the 24 rotations:

- `block * copies` builds a temporary 64 MiB `bytes`.
- `bytearray(...)` copies it into a second 64 MiB buffer.
- `bytearray(len(source))` mallocs a third buffer and zero-fills it.

All three are freed when the call returns. glibc serves allocations above its 32 MiB mmap-threshold cap with `mmap` and frees them with `munmap`. So on Linux every repeat, not only the warm-up, takes about 49k first-touch 4 KiB page faults. Under a hypervisor these cost more and vary with the host's memory state. The setup moves about 256 MiB, against roughly 3 GiB moved by the passes, and then the faults come on top.

A local check on macOS (16 KiB pages) put setup at about 2.5 ms of a 52 ms call, and the first pass was barely slower than the rest. That says little about a 4 KiB-page Linux VM, where faults could plausibly be 10 to 30% of the figure. That share depends on the kernel and hypervisor, not on memory speed, which is what D41 says sets the time. A slow fault can also widen this part's guard band.

So, to the question asked: the rotations do move memory beyond the last-level cache, since 2 × 64 MiB is larger than an EPYC CCD's 32 MiB L3, and the rotation is a straight memmove with no extra copy. But the figure is not only memory movement.

**Suggestion**: Measure the share on `ubuntu-latest` by comparing `MemorySweep(passes=0)` with the shipped sweep. If the share is material, time only the pass loop inside the unit and return that time with the digest, so the parent's wall time is used only for the deadline. Per-worker buffer caches help less, because `map_async` can send the warm-up and the timed repeats to different workers. A cheap partial fix is `bytearray(block) * copies`, which removes the temporary and one 64 MiB alloc, fault and free per call. This changes the checksum only if the bytes change, and they do not.

---

### `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md:1545-1546` — 9 of the 20 probe steps exceeded 10 s, not 8, and one is in the fast group
**Severity**: minor | **Confidence**: high | **Lens**: Documentation

🔵 **Documentation**

The ledger table this PR adds shows nine probe steps over 10 s: baseline reps 3, 4, 7 and 9, and candidate reps 3, 5, 6, 7 and 10. Candidate rep 10 has an all-core figure of 0.6207 and a release-guard time of 768.28, which puts it among the fastest group-1 repetitions, yet its step took 11 s. So the note's "all in the slower group or near it" is also wrong.

The same "8 of 20" appears in D44's Alternatives (line 3175), in `meta/prs/334-description.md` (line 53) and in the PR body.

**Suggestion**: Change the count to 9 in all four places, and drop or qualify "all in the slower group or near it". If the table cell is the error, fix the ledger instead.

---

### `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md:3158-3160` — The 16 s estimate assumes about 3 s of start-up, but the ledger implies 3 to 7 s
**Severity**: minor | **Confidence**: medium | **Lens**: Performance + Documentation

🔵 **Performance + Documentation**

The first experiment's own rows give the step's start-up overhead if you subtract the unit work: 6 pool runs at the figure, plus one parent run. Candidate rep 10 took an 11 s step with a 0.62 s figure, which leaves about 6.5 s of start-up. Baseline rep 1 leaves about 3.5 s. The steps are reported in whole seconds, so each of these is good to about ±1 s.

Now take a slow-group runner with 7 s of start-up: about 4.7 s of all-core (6 × 0.78), 0.6 s for the parent's SHA-256 unit, 3.6 s of single-core, and about 4.2 s for the memory part with its parent run. That comes to about 20 s, the whole budget, not 16 s.

The count is also a little off. Single-core runs 6 times, not 7, because its parent digest is shared with all-core.

**Suggestion**: Give the estimate as a range that uses the observed start-up spread, so the post-merge check ("every ubuntu probe step takes at most 20 s") has a stated margin to test against. Then decide in advance what happens if a slow runner goes over.

---

### `tasks/shared/runner_speed_probe.py:95-98` — What a part means is split across two dispatches that fall through to a default
**Severity**: minor | **Confidence**: high | **Lens**: Architecture + Code Quality

🔵 **Architecture + Code Quality**

`ProbeUnits.unit_of` sends every part except `MEMORY` to `compute`. `_runner_of` (line 243) sends every part except `ALL_CORE` to `run_on_one_cpu`. The `_REPEATS_OF_PART` table these replace raised `KeyError` for an unknown part. Now a new `ProbePart` member would quietly run the SHA-256 chain on one CPU and print a plausible figure under the new label. Making it right means editing two functions in step.

**Suggestion**: Give each part a single profile, such as a `match part:` with `assert_never`, or a `ProbePart -> (unit, spread)` mapping with an exhaustiveness test. Then an unhandled part fails type-checking or a test instead of measuring the wrong thing.

---

### `tasks/shared/runner_speed_probe.py:173-177` — Nothing checks how many workers the real WorkerPool sends each part to
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

`test_each_part_runs_its_unit_on_every_cpu_or_on_one` checks only which `RepeatPool` method `measure_workload` calls on `_RecordingPool`. If `run_on_one_cpu` mapped `[unit] * self._workers`, or `run_on_every_cpu` mapped `[unit]`, every test would still pass. The line still prints and the checksum does not change. Yet what the single-core and all-core figures mean depends entirely on this fan-out.

**Suggestion**: Add a small real-pool test with `psutil.cpu_count` patched to 2. It should check that `run_on_every_cpu(unit).get(...)` returns two digests and `run_on_one_cpu(unit).get(...)` returns one.

---

### `tests/unit/tasks/test_measure.py:1419-1421` — The README's example probe line is not held to the contract or the pin
**Severity**: minor | **Confidence**: medium | **Lens**: Test Coverage

🔵 **Test Coverage**

The docs test pins prose fragments, one of them as loose as "Its memory part". The README's example line, which this PR rewrote by hand for three parts and the new checksum, is not checked against `RUNNER_SPEED_LINE`, the order of `SHIPPED_WORKLOAD`, or `PINNED_CHECKSUM`. The next re-pin can leave it stale without anyone noticing, and this PR just changed it in both ways.

**Suggestion**: Pull the `text` block out of the section and assert `RUNNER_SPEED_LINE.fullmatch(example)`, the part order, and `example.endswith(f"checksum {PINNED_CHECKSUM}")`.

---

### `tasks/shared/runner_speed_probe.py:36` — Why the rotation is 4099 bytes is not stated anywhere
**Severity**: suggestion | **Confidence**: medium | **Lens**: Code Quality + Documentation

🔵 **Code Quality + Documentation**

`_ROTATION_BYTES = 4099` sits next to `_PAGE_BYTES = 4096`. It is presumably kept off a page multiple so that each pass moves different bytes onto the sampled offsets. Neither the name nor D41 says so. Someone re-tuning the sweep could round it to 4096, which would weaken the digest's ability to tell pass counts apart.

**Suggestion**: Let the name carry the reason, for example `_UNALIGNED_ROTATION_BYTES = _PAGE_BYTES + 3`. You could also add one clause to D41's Why. Both fit the comment policy better than a comment would.

---

## Per-Lens Results

### Architecture

**Summary**: The fails path is taken in a structurally sound way: units are values that run themselves, and the change stays inside the probe module and the checksum pin. Weaknesses: a part's definition is split across two dispatches that fall through to a default, and the checksum does not cover how a part is run.

**Comments**: `runner_speed_probe.py:90-98` a part's definition is split across two dispatches (minor, high; merged inline). `runner_speed_probe.py:243-248` the pinned checksum does not cover a part's spread (suggestion, medium; moved to General Findings).

### Code Quality

**Summary**: The code is well factored. It has two defaulting dispatches, a double cache of the parent digest, and an unexplained magic rotation size.

**Comments**: two defaulting dispatches (minor, high; merged inline). Double cache `_agreed_digest` (suggestion; General Findings). `_ROTATION_BYTES` magic number (suggestion; merged inline). The test script relies on dataclass repr (suggestion; dropped). `workload_checksum` and `measure_workload` get parent digests differently (suggestion; dropped).

### Test Coverage

**Summary**: The tests are strong goldens and well-aimed doubles. Gaps: the real WorkerPool's fan-out is unchecked, the README example line is not held to the contract, and the failure paths are reached only through the first part.

**Comments**: WorkerPool fan-out (minor, medium; inline, re-anchored from an invalid line 806 to 173-177). README example line (minor, medium; inline). Unit-mapping test name and order dependency (suggestion; dropped). Failure paths only through the first part (minor; General Findings).

### Correctness

**Summary**: The new code is internally correct: there are no key collisions, the parent digest stays outside the timed region, the checksum assembly is consistent, and the rotation makes no extra copy. Two instrument concerns: the shorter unit, and the setup cost inside the memory part's timed region.

**Comments**: `runner_speed_probe.py:29` the shorter unit against a stall-driven guard band (minor, medium; merged inline as major with performance). `runner_speed_probe.py:73-81` allocation and page faults in the memory timing (major, medium; merged inline). Guard band and figure respond differently to one stall (suggestion; General Findings).

### Performance

**Summary**: The step cost stays within the budget by the plan's arithmetic. Fidelity is weakened by the shorter SHA-256 unit and by per-call 64 MiB allocations in the memory part.

**Comments**: `runner_speed_probe.py:29` (major, medium; merged inline). `runner_speed_probe.py:73-81` (major, medium; merged inline). Spreads from the first experiment cannot set expectations for the new parts (minor; folded into the correctness general finding).

### Documentation

**Summary**: The ledger figures are internally consistent, and the README, plan, work item and code agree. There is one factual error, repeated: the count of steps over 10 s (9, not 8).

**Comments**: plan 1545-1546 the count of 9 vs 8 (merged inline, minor, high). PR description repeats the count (merged into the same inline). Plan "is not started" note (dropped). Ledger "the pinned checksum" wording (dropped). Planning decision 10 half-updated (General Findings). `_ROTATION_BYTES` why (merged inline). D43 "seven times" (merged into the start-up estimate inline).
