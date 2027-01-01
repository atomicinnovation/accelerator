---
type: "pr-description"
id: "433"
title: "[PP-1150] Build the visualiser server once per target"
date: "2027-01-01T20:16:11+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1150"
parent: "work-item:PP-1150"
relates_to: ["work-item:PP-1148", "work-item:PP-1026"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/433"
pr_number: 433
tags: ["ci", "performance", "release", "build-system"]
revision: "408fc9dc4270774a42afb8c1c55f938b5bcb4e3b"
repository: "accelerator"
last_updated: "2027-01-01T20:16:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1150] Build the visualiser server once per target

## Summary

"Create prerelease" compiled the visualiser server twice for each of its four
targets, and shipped the first. This pull request removes the first build and ships
the server of the second, which builds the whole `cli/` workspace. Prepare takes
899 s today (run 53150640227), and should take about 340 s less. A stable release
runs prepare twice, so it gains twice.

**The shipped server changes a little.** Cargo gives a library every feature that
any program in the same build asks for. So 24 of the server's 179 libraries gain
features, seven small libraries are new, and nothing is lost. The server grows by
6%, or 0.5 MB, and so does its download. In every comparison below it behaves as
before. The maintainer hears this before the merge.

**It stands on #425** and must merge after it. #425 merged into `main` on 1 January
2027 at 18:46 UTC, and this branch starts from that merge.

## Changes

- `cli_cross_compile` stages the server with the other twelve programs. Every one
  of them now also passes the check for the `dev-frontend` bypass, and the Linux
  server the check that it is static.
- `server_cross_compile` and `mise run build:server:cross-compile` are gone.
  `build:cli:cross-compile` builds the frontend first.
- `mise tasks` is read for this checkout only. A workspace inside another checkout
  also got the tasks of the outer one, so a removed task still seemed to exist.
- `tasks/README.md` and `RELEASING.md` describe one cross-compile.

File names, signing, checksums, manifest, attestation, order of publishing,
permissions, environments and triggers do not change.

## Why this option

| Option | Features that change | Saving per prepare |
| --- | --- | --- |
| **Ship the server of the workspace build** | The server gains some | About 340 s |
| Server alone, then only the shipped programs of the workspace (`--bin`) | None | About 70 s, scaled from local CPU times |
| Server alone, then the workspace with `--exclude` | 11 other programs lose some | Not measured |
| All targets in one cargo call | As the first | No more than the first |

The second changes nothing, but the server is a small part of the workspace build.
Most of the time of its own build goes to crates that both builds compile.

## What the new features are

"Not called" means that the server's code, and the libraries it uses, do not ask for
that part. The comparison below is the proof.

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

Features of macros and build scripts change too, and run at build time only.
`serde_json`, `axum`, `tower-http`, `rust-embed` and `tracing-subscriber`, which
decide the JSON, the routes, the compression, the embedded files and the log, keep
theirs. The published licence notices already name the seven new libraries.

## Proof

- **Old against new server**, six runs of each on one copy of `meta/` with 2,429
  documents: 801 of 808 requests give the same bytes, headers and status. The other
  seven vary from run to run in the old server too, and both servers give the same
  variants. `--version`, `--help`, `start`, `status` and `stop` say the same.
- **Frontend**: all 15 built files come back byte for byte.
- **The server's own tests** with every shipped feature, in the release profile:
  512 pass, and one is ignored, as always.
- **Debug logs**: 2,184 lines from each server, the same number of each kind.
- **All four targets** were cross-compiled here and pass the staging checks. Both
  Linux servers are static. The macOS server for Intel also answers the same
  requests. The Linux servers were not run.
- **Tests first**: each new test failed before the change. Three mutations that a
  review found to survive now fail too.
- `mise run fix`, `mise run check` and `mise run` exit 0.

## What only a real prerelease can prove

The seconds saved on the runner, and that the four servers arrive signed, in the
manifest and attested.

## To undo it

Revert the commit "Build the visualiser server once per target in the release
jobs". No published name or format changes, so nothing else has to follow.

## Notes for reviewers

CI tests the server with the features of a server built alone, as before. It did not
test the exact shipped features before this change either, because the integration
tests use the `dev-frontend` build.
