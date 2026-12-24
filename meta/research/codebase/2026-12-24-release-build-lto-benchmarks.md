---
type: "codebase-research"
id: "2026-12-24-release-build-lto-benchmarks"
title: "What thin LTO costs release builds, and what removing it changes"
date: "2026-12-24T12:24:35+00:00"
author: "Phil Helm"
producer: "research-codebase"
status: "complete"
topic: "What thin LTO costs release builds, and what removing it changes"
tags: ["research", "codebase", "ci", "rust", "build-time", "benchmarks"]
revision: "6105c3f50369bfe7cdc4e67224d2b75dd0f33a8f"
repository: "accelerator"
last_updated: "2026-12-24T12:24:35+00:00"
last_updated_by: "Phil Helm"
schema_version: 1
---

# What thin LTO costs release builds, and what removing it changes

## Summary

Removing `lto = "thin"` from the release profile in `cli/Cargo.toml`, which
leaves Cargo's default (`lto = false`), gives:

| | Thin LTO | Default | Change |
|---|---|---|---|
| Full release build, dependencies cached, Linux | 377 s | 63 s | 6.0× faster |
| Full release build, dependencies cached, macOS | 612 s | 95 s | 6.4× faster |
| Full release build, nothing cached, Linux | 460 s | 173 s | 2.7× faster |
| Full release build, nothing cached, macOS | 644 s | 250 s | 2.6× faster |
| Total binary size, four release targets | | | 1.0–2.3% smaller |
| Binary speed | | | no meaningful difference |

`lto = "off"` builds faster still, but makes the signature check that runs on
every call about 30% slower, so it was rejected.

These are local results. **No CI run has used the change yet**; see
[Results from CI](#results-from-ci).

## Where CI time goes today

Six CI runs from 23 December 2026, all with thin LTO. Minutes are runner time
summed over jobs, not elapsed time. Compile time is the time cargo reports, plus
the whole of `release-guard`, which spends nearly all its time building.

| Run | Branch | Runner min | Compiling | Share |
|---|---|---|---|---|
| [51243057710](https://github.com/atomicinnovation/accelerator/actions/runs/51243057710) | PR | 100.5 | 57.2 | 57% |
| [51243502067](https://github.com/atomicinnovation/accelerator/actions/runs/51243502067) | PR | 104.2 | 58.3 | 56% |
| [51303439140](https://github.com/atomicinnovation/accelerator/actions/runs/51303439140) | PR | 118.2 | 53.8 | 45% |
| [51331432786](https://github.com/atomicinnovation/accelerator/actions/runs/51331432786) | PR | 103.2 | 51.4 | 50% |
| [51457043287](https://github.com/atomicinnovation/accelerator/actions/runs/51457043287) | PR | 99.8 | 46.6 | 47% |
| **PR average** | | **105.2** | **53.5** | **51%** |
| [51356904161](https://github.com/atomicinnovation/accelerator/actions/runs/51356904161) | `main` | 223.2 | 139.9 | 63% |

The `main` run leaves out one cancelled job. Two places build with the release
profile, so they are where the change should show:

- **`release-guard`**, inside the integration test jobs. It averages 24.9
  minutes on macOS and 17.7 on Linux.
- **`Create prerelease`**, on `main` only. It compiled for 84.5 of its 98.9
  minutes, building the four release targets.

The unit test jobs build with other profiles, so they should not change.

## Local results

### Build time

Seconds to build the visualiser server and then the CLI workspace. "Cached"
means dependencies were already built and only this repository's crates were
rebuilt, which is what CI's cache normally provides.

| Environment | State | Thin | Default | Off |
|---|---|---|---|---|
| Linux arm64, 4 CPUs | nothing cached, 1 run | 460 | 173 | 142 |
| Linux arm64, 4 CPUs | cached, 2 runs | 384, 370 | 59, 68 | 46, 46 |
| macOS arm64, 3 jobs | nothing cached, 1 run | 644 | 250 | not run |
| macOS arm64, 3 jobs | cached, 2 runs | 578, 646 | 85, 105 | not run |

Peak memory was at most 2.1 GB for every setting.

An earlier test of three binaries (`vcs`, `jira` and `research`) on macOS, with
dependencies cached, averaged 113 s with thin, 22 s with the default and 16 s
with off. Off with 256 codegen units took 18 s and made the binaries 14–16%
larger than thin.

### Binary size

The four release targets were built with the default setting, using this
repository's own cross-compile tasks and binary checks, and compared with the
published thin LTO release of the same version (1.24.0-pre.137). Totals cover 12
binaries per target.

| Target | Thin | Default | Change |
|---|---|---|---|
| macOS arm64 | 186.0 MB | 181.7 MB | −2.3% |
| macOS x64 | 196.5 MB | 192.3 MB | −2.1% |
| Linux arm64 | 182.4 MB | 180.6 MB | −1.0% |
| Linux x64 | 205.2 MB | 202.7 MB | −1.2% |

The largest increase in any one binary was 0.3% (`migrate`, Linux arm64). In the
Linux build above, off made the binaries 4.7% larger than thin.

### Binary speed

Median milliseconds over 100 runs, measured twice; each cell shows both medians.
The signature checks used the published, signed 1.24.0-pre.137 files.

| Linux arm64 | Thin | Default | Off |
|---|---|---|---|
| Signature check of the 17 MB launcher | 15.81, 15.46 | 15.78, 15.51 | 20.85, 20.15 |
| Launcher start-up | 0.56, 0.55 | 0.57, 0.59 | 0.61, 0.61 |
| Launcher, hash and check 12 MB `vcs`, run | 16.04, 15.22 | 16.07, 15.23 | 19.48, 18.58 |
| Launcher, hash and check 22 MB `work`, run | 28.10, 28.95 | 27.99, 28.92 | 34.18, 35.39 |

| macOS arm64 | Thin | Default |
|---|---|---|
| Signature check of the 17 MB launcher | 16.90, 16.98 | 16.89, 17.13 |
| Launcher start-up | 5.26, 5.38 | 5.51, 5.42 |
| Launcher, hash and check 12 MB `vcs`, run | 24.32, 23.62 | 24.10, 23.68 |
| Launcher, hash and check 22 MB `work`, run | 35.43, 35.34 | 35.36, 35.39 |

### Tests

With the change on 1.24.0-pre.139, `release-guard` passed (16 of 16 tests) and
so did `mise run check`. The full `mise run` has not been run.

## Results from CI

Not available yet. The "before" figures are the averages and ranges of the runs
above.

| | Before | After |
|---|---|---|
| Runner minutes per PR run | 105.2 (99.8–118.2) | pending |
| Compile minutes per PR run | 53.5 (46.6–58.3) | pending |
| `release-guard`, macOS | 24.9 (17.1–30.7) | pending |
| `release-guard`, Linux | 17.7 (14.5–22.4) | pending |
| Integration tests job, macOS | 26.8 (18.5–32.9) | pending |
| Integration tests job, Linux | 19.1 (15.6–24.4) | pending |
| `Create prerelease` job | 98.9 (1 run) | pending |
| Compiling within `Create prerelease` | 84.5 (1 run) | pending |

When filling this in:

- **Leave out the first run.** Changing `cli/Cargo.toml` changes the cache key,
  so that run rebuilds the dependencies. Record it separately.
- **Use several runs.** `release-guard` on macOS varied from 17 to 31 minutes
  with no change to the setting, so one run proves little.
- **The prerelease figures come only after merging**, because that job runs only
  on `main`. Its first run may also have to rebuild the dependencies.

## Limits of these results

- Few repeats: two cached builds and one uncached build per setting.
- The Mac was in use during its builds, and the second cached run of each
  setting was slower than the first (thin by 12%, default by 24%).
- The build time tests used the standard linker and a placeholder visualiser
  page. The release target builds used the real release linker (zig) and page,
  but had no thin LTO build timed alongside them.
- The cross-compile on macOS 27 needed
  `CARGO_PROFILE_RELEASE_BUILD_OVERRIDE_STRIP=none`, because that version of
  macOS refuses to load some stripped proc-macro libraries. It happens with and
  without thin LTO.

## How it was measured

- **Machine:** Apple M5 Max, 18 cores, 64 GB, macOS 27.0, Rust 1.90.0. Linux ran
  in Colima with 4 CPUs and 16 GB, in the `rust:1.90-bookworm` image.
- **Source:** 1.24.0-pre.137 (`0d70dc604`) for all builds and speed tests.
- **Switching settings:** `CARGO_PROFILE_RELEASE_LTO` set to `thin`, `false` or
  `off`, with a separate target directory for each.
- **Cached builds:** `cargo clean --release` for this repository's packages
  only, then a rebuild with `CARGO_INCREMENTAL=0`.
- **Build commands:** `cargo build --release --locked` for
  `cli/visualiser/server/Cargo.toml` and then `cli/Cargo.toml`.
- **Release targets:** `mise run build:server:cross-compile` and
  `mise run build:cli:cross-compile`.
