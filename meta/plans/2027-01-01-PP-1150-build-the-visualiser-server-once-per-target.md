---
type: "plan"
id: "2027-01-01-PP-1150-build-the-visualiser-server-once-per-target"
title: "Build the Visualiser Server Once per Target Implementation Plan"
date: "2027-01-01T18:43:22+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1150"
parent: "work-item:PP-1150"
tags: ["ci", "performance", "release", "build-system"]
revision: "ff5eb3e1ac5bae0f8617a7411d14617e75aee5ba"
repository: "accelerator"
last_updated: "2027-01-01T18:43:22+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Build the Visualiser Server Once per Target Implementation Plan

## Overview

Both prepare tasks build the server alone, and then build the whole `cli/`
workspace, which compiles the server again. This plan ships the server of the
workspace build and removes the first build. That changes some features of the
shipped server. The plan says which, and how the result is checked.

## Current State Analysis

- `server_cross_compile` in `tasks/build.py` runs `cargo zigbuild` on the
  server's own manifest for each of four targets, and stages the result.
- `cli_cross_compile` runs `cargo zigbuild` on the workspace for the same targets
  and stages twelve programs. Its server lands in the same path and is not used.
- The two builds cannot share the server's compiled code, because Cargo gives
  libraries different features in each.
- In run 53150640227 the first four builds took 338 s and the second four 500 s.

## The options

Measured on one computer, with three build jobs, warm libraries and every
workspace crate to compile, as in the job. CPU seconds are used because other work
ran on the computer. `cargo build --unit-graph` gave the features, and it gives the
same answer for all four targets.

| Option | Features that change | CPU, macOS on ARM | CPU, Linux on x64 |
| --- | --- | --- | --- |
| Today: the server alone, then the workspace | None | 96 + 323 | 89 + 291 |
| (a) Take the server from the workspace build | Server: more in 24 of 179 libraries, 7 more libraries, nothing lost | 323 | 291 |
| (b) All four targets in one cargo call | As (a) | As (a) | As (a) |
| (c1) The server alone, then `--workspace --exclude` it | 11 of the 12 other programs lose some, such as tokio's `signal` and `fs` | Not measured | Not measured |
| (c2) The server alone, then the workspace with `--bin` for each shipped program | None | 96 + 297 | 89 + 238 |
| (d) Cargo's `feature-unification` setting | Those of every program | Not measured: it is not in stable Cargo | |

A second pair of Linux runs, under more load, gave 341 and 270.

**(c2) is the only one that changes nothing, and it saves about half of what
(a) saves, at most**: 25 of 96 CPU seconds on macOS, and 53 to 71 of 89 on Linux. The server
is a small part of the workspace build. Most of its first build is the crates that
it shares with the others. Scaled to the times of the runner, (c2) saves about 70 s
and (a) 338 s. The work item takes an option without changes only if it saves four
fifths of the fastest. So this plan takes (a).

(b) saves nothing more, as one call already uses every processor of the runner. It
would also make every check wait for the last target.

## What changes in the shipped server

The server gains features in 24 of its 179 libraries, or 180 on Linux, gains
seven libraries and loses nothing. "Not called" means
that the server's code, and the libraries it uses, do not ask for that part.

| Libraries | New features | Meaning for the server |
| --- | --- | --- |
| `hyper`, `hyper-util` | `client`, `client-legacy`, `client-proxy` | An HTTP client. Not called |
| `tower`, `sync_wrapper` | `buffer`, `retry`, `timeout`, `tokio-util`, `futures` | More middleware. Not called |
| `futures`, `futures-util` | `executor`, `async-await`, default | More helpers. Not called |
| `tokio` | `io-util`, `bytes` | More reading and writing helpers. Not called |
| `tracing` | `log` | Sends events to the `log` library while no subscriber is set. The server sets one first, so nothing is logged twice |
| `regex-automata`, `regex-syntax` | `unicode`, `dfa-onepass` | Unicode tables and a faster engine. Here only the filter of `RUST_LOG` uses them, and a glob at build time |
| `jiff`, `jiff-core` | `tz-system`, `tz-fat`, `tzdb-*`, `perf-inline` | Time zones. The server reads only a length of time, such as `30m`, with it |
| `chrono` | `wasmbind` | Only for WebAssembly |
| `once_cell` | `critical-section` | Only for systems without an operating system |
| `serde`, `serde_core` | `rc` | More types can be read and written. Not used |
| `smallvec` | `union`, `serde`, `write` | Another layout in memory, same behaviour |
| `want`, `try-lock`, `ipnet`, `futures-executor`, `rand_core` 0.10, `critical-section`, `portable-atomic` | New in the server | What the features above need. Not called |
| `bstr`, `clap`, `clap_builder`, `crossbeam-utils`, `getrandom`, `num-traits`, `time` | default, `string`, `std`, `sys_rng`, `i128`, `macros` | More functions. Not called |

Features of macros and build scripts change too. They run at build time only.

No feature reaches `serde_json`, `axum`, `tower-http`, `rust-embed` or
`tracing-subscriber`. They decide the JSON, the routes, the compression, the
embedded files and the log.

This table is a reading of the features, not a proof. The comparison of the two
servers and the server's tests are the proof.

The server for macOS on ARM grows from 8.49 MB to 9.02 MB, by 6%. Its download grows
by as much, because the file is published as it is. The seven new libraries are in
the published licence notices already.

## Desired End State

- Each prepare makes one shipped `cargo zigbuild` for each target. The canary's
  small one stays.
- The server passes the same checks as today, and the static-link check that the
  other Linux programs already have.
- `mise run build:server:cross-compile` is gone, and `build:cli:cross-compile`
  builds the frontend first.

## What We're NOT Doing

- No parallel jobs for the targets (PP-1026).
- No narrower build of only the shipped programs.
- No change to signing, the published list, permissions, environments or triggers.
- No new test lane. The `test:*:visualiser` lanes build the server alone, as they
  did before, so CI does not test the exact features that ship. It did not
  before either: the integration tests use the `dev-frontend` build. The server's tests run once with the shipped features, as
  evidence for this change.

## Phase 1: One cross-compile ships every program

### Changes Required

1. `tasks/build.py`: `accelerator-visualiser` joins `_CLI_RELEASE_BINARIES`.
   `cli_cross_compile` runs `_assert_no_e2e_insecure` on every program.
   `server_cross_compile` goes.
2. `tasks/release.py`: both prepares lose that call. `build.frontend` still comes
   first.
3. `mise.toml`: `build:server:cross-compile` goes. `build:cli:cross-compile`
   depends on `build:frontend`, and `build:debug-archives` on
   `build:cli:cross-compile`.
4. `tasks/README.md` and `RELEASING.md` describe one cross-compile, and where the
   features come from.

### Tests, written first

- Either prepare, with a recorded cargo, compiles the server once for each target,
  after the frontend.
- A server for the wrong target, with the bypass on any target, or with a
  test-loopback marker on any target, stops the task and is not staged.
- Each target's own server is staged under that target's name.
- The staged files are still exactly those that the release check allows.
- `build:cli:cross-compile` depends on the frontend build.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks`
- [x] `mise run test:integration:tasks`
- [x] `mise run check`
- [x] `mise run`

#### Evidence for the pull request

- [x] The old and the new server answer the same requests in the same way.
- [x] The server's own tests pass with the features of the workspace build, in the
      release profile.
- [x] The Linux server of the workspace build is static.

## Performance Considerations

About 338 s less for each prepare. A stable release runs prepare twice, so it
saves that twice. The cargo cache of the job holds the libraries of both builds
until it is next saved, which does no harm.

## Migration Notes

To undo it, revert the one code commit. Nothing that is published changes its name
or its form, so an older launcher reads the new release as before.

## References

- Work item:
  `meta/work/PP-1150-build-the-visualiser-server-once-per-target-in-the-release.md`
- Run 53150640227
