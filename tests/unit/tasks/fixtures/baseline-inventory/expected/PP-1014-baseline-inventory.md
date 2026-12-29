# PP-1014 baseline inventory

Inventory format version 2, index format version 3.

Generated, with the inventory file `PP-1014-baseline-inventory.json` and its per-leaf test files under `PP-1014-baseline-inventory/tests/`, by `mise run measure:baseline-inventory` from the saved copies and the recorded choices; never edit it by hand. With `--check` the task confirms that all of them still regenerate.

Repository: atomicinnovation/accelerator.

## Runs

Baseline commit: `1111111111111111111111111111111111111111`.

Baseline `main` run: 103/2.

### Runs in the set

| Run | Pipeline | Commit | Attempt time |
|---|---|---|---|
| 101/1 | push to main | `3333333333333333333333333333333333333333` | 2026-12-14T09:00:00Z |
| 102/1 | pull request | `2222222222222222222222222222222222222222` | 2026-12-14T09:30:00Z |
| 103/2 | push to main | `1111111111111111111111111111111111111111` | 2026-12-14T12:00:00Z |
| 106/1 | pull request | `6666666666666666666666666666666666666666` | 2026-12-14T13:00:00Z |
| 107/1 | push to main | `7777777777777777777777777777777777777777` | 2026-12-14T14:00:00Z |

### Runs left out

| Run | Reason |
|---|---|
| 103/1 | does-not-qualify |
| 104/1 | before-opening-marker |
| 105/1 | does-not-qualify |

### The `runtime-pin-guard.yml` run

| Run | Event | Commit |
|---|---|---|
| 100/1 | schedule | `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb` |

### Window

The window opens with run 101/1, the first to contain PP-1045, at 2026-12-14T09:00:00Z.

### Cut-off

The cut-off is 2026-12-14T14:00:00Z. The runs were listed at 2026-12-15T09:20:04Z.

Listings read: all-runs-1, main-runs-1, runtime-pin-guard-runs-1. Contending workflows: `ci-experiment.yml`.

### Listing slices

| Slice | Scope | Created | Read at |
|---|---|---|---|
| all-runs-1 | every workflow | 2026-11-14..2026-12-15 | 2026-12-15T09:19:03Z |
| main-runs-1 | `main.yml` | 2026-11-14..2026-12-14 | 2026-12-15T09:20:04Z |
| runtime-pin-guard-runs-1 | `runtime-pin-guard.yml` | 2026-12-12..2026-12-14 | 2026-12-15T09:19:31Z |

### First improvement merge

| Item | Commit | Merged at |
|---|---|---|
| PP-1015 | `cccccccccccccccccccccccccccccccccccccccc` | 2026-12-15T08:00:00Z |

Children checked at 2026-12-15T09:30:00Z: PP-1015, PP-1024, PP-1029.

### Improvements checked

| Number | Item | Pull request |
|---|---|---|
| 3 | PP-1015 | #260 |
| 16 | PP-1024 | none |

### Experiment, probe and harness runs

| Run | Kind | Started | Ended |
|---|---|---|---|
| 900/1 | probe | 2026-12-14T13:00:30Z | 2026-12-14T13:05:00Z |

### Overlaps

| Run | Overlapped by |
|---|---|
| 101/1 | none |
| 102/1 | none |
| 103/2 | none |
| 106/1 | 900/1 (probe) |
| 107/1 | none |

### Pull-request evidence

| Run | Pull request | Evidence |
|---|---|---|
| 102/1 | #250 | PR #250 merged after this run passed |
| 104/1 | #248 | PR #248 merged before PP-1045 |
| 106/1 | #253 | PR #253 merged after this run passed |

### Improvement patterns

Each pull-request run's saved pull request, head branch and commit messages were checked for these patterns, case-insensitively.

| Run | Pull request | Checked for |
|---|---|---|
| 102/1 | #250 | `PP-1015`, `[3]`, `PP-1024`, `[16]` |
| 106/1 | #253 | `PP-1015`, `[3]`, `PP-1024`, `[16]` |

### Ancestry markers

| Marker | Standing | Commit | Merged at |
|---|---|---|---|
| PP-1033 | not merged by the cut-off, checked 2026-12-15T09:30:00Z |  |  |
| PP-1045 | merged | `dddddddddddddddddddddddddddddddddddddddd` | 2026-12-14T08:55:00Z |

### Ancestry

| Run | Recorded at | Marker | Contains it |
|---|---|---|---|
| 101/1 | 2026-12-15T09:40:00Z | PP-1033 | no |
| 101/1 | 2026-12-15T09:40:00Z | PP-1045 | yes |
| 102/1 | 2026-12-15T09:40:00Z | PP-1033 | no |
| 102/1 | 2026-12-15T09:40:00Z | PP-1045 | yes |
| 103/2 | 2026-12-15T09:41:00Z | PP-1033 | no |
| 103/2 | 2026-12-15T09:41:00Z | PP-1045 | yes |
| 104/1 | 2026-12-15T09:41:00Z | PP-1033 | no |
| 104/1 | 2026-12-15T09:41:00Z | PP-1045 | no |
| 106/1 | 2026-12-15T09:41:00Z | PP-1033 | no |
| 106/1 | 2026-12-15T09:41:00Z | PP-1045 | yes |
| 107/1 | 2026-12-15T09:42:00Z | PP-1033 | no |
| 107/1 | 2026-12-15T09:42:00Z | PP-1045 | yes |

### Contract fixes

| Commit | Caused by run | Summary |
|---|---|---|
| `dddddddddddddddddddddddddddddddddddddddd` | 104/1 | print the CPU count before the first task |

### Contract bugs

| Bug | Run | Leaf | OS | Summary |
|---|---|---|---|---|
| PP-1062 | 102/1 | `test:unit:tasks` | macos | pytest printed no summary line |
| PP-1061 | 107/1 | `test:unit:tasks` | ubuntu | a passing test's line is missing from the verbose output |

### Identities misread on the runner

| Run | Leaf | OS | As read | As ran | Cause |
|---|---|---|---|---|---|
| 103/2 | `test:unit:frontend` | ubuntu | `src/lane.test.ts > a lane � passes` | `src/lane.test.ts > a lane > passes` | the runner's log replaced the '>' with U+FFFD |

### API reads

| Started | Ended | Request | Outcome | Requests | Counted by | Fetched | Detail |
|---|---|---|---|---|---|---|---|
| 2026-12-15T09:10:00Z | 2026-12-15T09:12:00Z | `measure:ci-run 101/1` | succeeded | 7 | copy-manifest | 101/1 | a bound: its copy's 5 saved responses and 2 lookups, between the copy times |
| 2026-12-15T09:19:00Z | 2026-12-15T09:19:03Z | `listing all-runs-1 repos/atomicinnovation/accelerator/actions/runs?created=2026-11-14..2026-12-15&per_page=100` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:19:30Z | 2026-12-15T09:19:31Z | `listing runtime-pin-guard-runs-1 repos/atomicinnovation/accelerator/actions/workflows/runtime-pin-guard.yml/runs?created=2026-12-12..2026-12-14&per_page=100` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:20:00Z | 2026-12-15T09:20:04Z | `listing main-runs-1 repos/atomicinnovation/accelerator/actions/workflows/main.yml/runs?created=2026-11-14..2026-12-14&per_page=100` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:20:30Z | 2026-12-15T09:20:40Z | `measure:ci-run 100/1` | succeeded | 4 | tool | 100/1 |  |
| 2026-12-15T09:21:00Z | 2026-12-15T09:21:40Z | `measure:ci-run 103/2` | succeeded | 31 | tool | 103/2 |  |
| 2026-12-15T09:22:00Z | 2026-12-15T09:22:30Z | `measure:ci-run 106/1` | succeeded | 29 | rate-limit | 106/1 | the tool printed no count; rate limit used 40 before and 69 after |
| 2026-12-15T09:22:40Z | 2026-12-15T09:22:50Z | `measure:ci-run 102/1` | succeeded | 5 | tool | 102/1 |  |
| 2026-12-15T09:23:00Z | 2026-12-15T09:23:01Z | `pull request 253` | succeeded | 1 | single-request |  |  |
| 2026-12-15T09:23:02Z | 2026-12-15T09:23:03Z | `pull request 253 commits` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:23:10Z | 2026-12-15T09:23:11Z | `pull request 250` | succeeded | 1 | single-request |  |  |
| 2026-12-15T09:23:12Z | 2026-12-15T09:23:13Z | `pull request 250 commits` | succeeded | 2 | pages |  |  |
| 2026-12-15T09:23:20Z | 2026-12-15T09:23:21Z | `pull request 248` | succeeded | 1 | single-request |  |  |
| 2026-12-15T09:23:22Z | 2026-12-15T09:23:23Z | `pull request 248 commits` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:23:30Z | 2026-12-15T09:23:31Z | `pull request 260` | succeeded | 1 | single-request |  |  |
| 2026-12-15T09:23:32Z | 2026-12-15T09:23:33Z | `pull request 260 commits` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:24:00Z | 2026-12-15T09:24:02Z | `jobs of 900/1` | succeeded | 1 | pages |  |  |
| 2026-12-15T09:25:00Z | 2026-12-15T09:25:03Z | `measure:ci-run 99/1` | failed | 3 | tool | 99/1 | HTTP 410: the logs have expired |
| 2026-12-15T09:26:00Z | 2026-12-15T09:26:30Z | `measure:ci-run 103/1` | succeeded | 30 | tool | 103/1 |  |
| 2026-12-15T09:27:00Z | 2026-12-15T09:27:10Z | `measure:ci-run 104/1` | succeeded | 5 | tool | 104/1 |  |
| 2026-12-15T09:28:00Z | 2026-12-15T09:28:30Z | `measure:ci-run 105/1` | succeeded | 30 | tool | 105/1 |  |
| 2026-12-15T09:29:00Z | 2026-12-15T09:29:30Z | `measure:ci-run 107/1` | succeeded | 30 | tool | 107/1 |  |

### Busiest hour

The busiest hour, from 2026-12-15T09:12:00Z, holds 187 requests of the 1,000 allowed.

### Copy digests

| Run | Copy digest |
|---|---|
| 101/1 | `sha256:f44c8984cb67a3bb83099984934ba8363b2d25775803eec9e2600c04516317b6` |
| 102/1 | `sha256:16e7d11770559907bad290b528c1114c59d6e389d07b7bfe8e2e1ae47048215d` |
| 103/2 | `sha256:8046d7e57e6bdaa974ad6bc82bcbf2dcf4a7eafa622a9f078d170561437990e0` |
| 106/1 | `sha256:66a58eaa68b2d26c3eb5fea1cc06d9febe1e98d0dbb8f1820307813a4ced84c3` |
| 107/1 | `sha256:296ff98ead2e4fd3c6fb2ccc85fa8ade2aa5f13196f434d809dfe96a1333e8a3` |
| 103/1 | `sha256:d2af917c8d8b99fedf5ddfaf415ad21283d70fd918bab645264fea2e7ecb7251` |
| 104/1 | `sha256:c4cffebd6eae5d17c3eda088334dfaf15627eaa11c873b80372077c37e5202aa` |
| 105/1 | `sha256:515d682837451748f439a2188524024b1b7fe07051782e9e4de80c77f7bc3a9b` |
| 100/1 | `sha256:0a592277af1663bdf55019b653a3573bf542e2441c5a9fa1d5c39a22db7e8c24` |

### Saved evidence digests

| File | Digest |
|---|---|
| contending-runs/900/attempt-1/jobs.json | `sha256:c2da8b96743b6f15529914b358704387982c5969021f1be15c2d7578962e8962` |
| listings/all-runs-1.json | `sha256:6b1228b8060ed421c1bde4b8c6ef1dee0b4de0cdd62e51e509074bcb12966138` |
| listings/main-runs-1.json | `sha256:e3ae698f0f01e0d17f175422c622e24ebf4358805f84906201014ef7524a16e9` |
| listings/runtime-pin-guard-runs-1.json | `sha256:f819c9728fb394efb27f98d850b57b82f043dab514074b9df0671d957601189c` |
| pull-requests/248/commits.json | `sha256:1b892f004c563ddcc2c7fd82c80ef2404ef5aa6ad93b01230d6aee14b7fda8d3` |
| pull-requests/248/pull.json | `sha256:a218609e024530a10049033feebf4e2067473d9ce3773296a21ddae764df910f` |
| pull-requests/250/commits.json | `sha256:80b23528921b8964925eead50d0efff45e50ec7170186eef61e9b909b4ab8708` |
| pull-requests/250/pull.json | `sha256:24dede5c6c7ae0067b34b91551cee090fcd1b04e7f059d6ec5c708c295269f42` |
| pull-requests/253/commits.json | `sha256:c008ea7ced95fe82daae4b097a17f36370cbbc2276c1130feaa455e8ce0a5e02` |
| pull-requests/253/pull.json | `sha256:68b1148727818dcdc9c899a91cde797b37019553936e3216b1cd6940eb404e9b` |
| pull-requests/260/commits.json | `sha256:515083823288b58703ad8fa8be1666fb28c26e195d8d965e6f947e5d2b202f8f` |
| pull-requests/260/pull.json | `sha256:40743e720067d8d587672eb9432b7a132cb07ed00fb17aeee8719521a44faa3c` |
| reads/api-reads.jsonl | `sha256:08321a31e883e1866ef4939b3de620268536475ffd9b44807b2ea1dc8f254131` |

## Lanes

### Lanes run by pull request

| Leaf | OS | Baseline count | Lane source run | Ran only in |
|---|---|---|---|---|
| `test:e2e:visualiser:docker` | ubuntu | 3 | 101/1 | every run |
| `test:unit:cli` | ubuntu | 3 | 106/1 | every run |
| `test:unit:frontend` | ubuntu | 2 | 103/2 | every run |
| `test:unit:tasks` | ubuntu | 3 | 103/2 | every run |
| `test:unit:tasks` | macos | 4 | 103/2 | every run |

### Lanes run by push to main

| Leaf | OS | Baseline count | Lane source run | Ran only in |
|---|---|---|---|---|
| `test:e2e:visualiser:docker` | ubuntu | 3 | 101/1 | 101/1 |
| `test:integration:measure` | ubuntu | 1 | 103/2 | every run |
| `test:integration:measure` | macos | 1 | 103/2 | 101/1, 103/2 |
| `test:unit:frontend` | ubuntu | 2 | 103/2 | every run |
| `test:unit:tasks` | ubuntu | 3 | 103/2 | every run |
| `test:unit:tasks` | macos | 4 | 103/2 | every run |

### Lanes only one pipeline runs

| Leaf | OS | Pipeline |
|---|---|---|
| `test:unit:cli` | ubuntu | pull request |
| `test:integration:measure` | ubuntu | push to main |
| `test:integration:measure` | macos | push to main |

### Lane source runs

The baseline `main` run, 103/2, is the lane source run of every other lane.

| Lane source run | Leaf | OS |
|---|---|---|
| 101/1 | `test:e2e:visualiser:docker` | ubuntu |
| 106/1 | `test:unit:cli` | ubuntu |

### Tests per lane

| Leaf | OS | Tests |
|---|---|---|
| `test:e2e:visualiser:docker` | ubuntu | 3 |
| `test:integration:measure` | ubuntu | 1 |
| `test:integration:measure` | macos | 1 |
| `test:unit:cli` | ubuntu | 3 |
| `test:unit:frontend` | ubuntu | 2 |
| `test:unit:tasks` | ubuntu | 3 |
| `test:unit:tasks` | macos | 4 |

### Lane counts per run

| Run | Commit | Leaf | OS | Leg | Count | Runner count | Identity count | Contract bugs |
|---|---|---|---|---|---|---|---|---|
| 101/1 | `3333333333333333333333333333333333333333` | `test:e2e:visualiser:docker` | ubuntu | Test visualiser in Docker | 3 | 3 | 3 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:integration:measure` | ubuntu | Check measurement harness (ubuntu-latest) | 1 | 1 | 1 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:integration:measure` | macos | Check measurement harness (macos-latest) | 1 | 1 | 1 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-latest) | 2 | 2 | 2 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-24.04-arm) | 2 | 2 | 2 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:unit:tasks` | ubuntu | Run unit tests (ubuntu-latest) | 3 | 3 | 3 |  |
| 101/1 | `3333333333333333333333333333333333333333` | `test:unit:tasks` | macos | Run unit tests (macos-latest) | 4 | 4 | 4 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:e2e:visualiser:docker` | ubuntu | Test visualiser in Docker | 3 | 3 | 3 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:unit:cli` | ubuntu | Check cli | 3 | 3 | 3 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-latest) | 2 | 2 | 2 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-24.04-arm) | 2 | 2 | 2 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:unit:tasks` | ubuntu | Run unit tests (ubuntu-latest) | 3 | 3 | 3 |  |
| 102/1 | `2222222222222222222222222222222222222222` | `test:unit:tasks` | macos | Run unit tests (macos-latest) | 4 | not reported (the lane's runner printed no summary of the tests run) | 4 | PP-1062 |
| 103/2 | `1111111111111111111111111111111111111111` | `test:integration:measure` | ubuntu | Check measurement harness (ubuntu-latest) | 1 | 1 | 1 |  |
| 103/2 | `1111111111111111111111111111111111111111` | `test:integration:measure` | macos | Check measurement harness (macos-latest) | 1 | 1 | 1 |  |
| 103/2 | `1111111111111111111111111111111111111111` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-latest) | 2 | 2 | 2 |  |
| 103/2 | `1111111111111111111111111111111111111111` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-24.04-arm) | 2 | 2 | 2 |  |
| 103/2 | `1111111111111111111111111111111111111111` | `test:unit:tasks` | ubuntu | Run unit tests (ubuntu-latest) | 3 | 3 | 3 |  |
| 103/2 | `1111111111111111111111111111111111111111` | `test:unit:tasks` | macos | Run unit tests (macos-latest) | 4 | 4 | 4 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:e2e:visualiser:docker` | ubuntu | Test visualiser in Docker | 3 | 3 | 3 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:unit:cli` | ubuntu | Check cli | 3 | 3 | 3 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-latest) | 2 | 2 | 2 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-24.04-arm) | 2 | 2 | 2 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:unit:tasks` | ubuntu | Run unit tests (ubuntu-latest) | 3 | 3 | 3 |  |
| 106/1 | `6666666666666666666666666666666666666666` | `test:unit:tasks` | macos | Run unit tests (macos-latest) | 4 | 4 | 4 |  |
| 107/1 | `7777777777777777777777777777777777777777` | `test:integration:measure` | ubuntu | Check measurement harness (ubuntu-latest) | 1 | 1 | 1 |  |
| 107/1 | `7777777777777777777777777777777777777777` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-latest) | 2 | 2 | 2 |  |
| 107/1 | `7777777777777777777777777777777777777777` | `test:unit:frontend` | ubuntu | Test frontend (ubuntu-24.04-arm) | 2 | 2 | 2 |  |
| 107/1 | `7777777777777777777777777777777777777777` | `test:unit:tasks` | ubuntu | Run unit tests (ubuntu-latest) | 3 | 3 | not reported (the tests the lane's runner names disagree with its summary) | PP-1061 |
| 107/1 | `7777777777777777777777777777777777777777` | `test:unit:tasks` | macos | Run unit tests (macos-latest) | 4 | 4 | 4 |  |

### Identities found on one OS only

| Leaf | OS | Test |
|---|---|---|
| `test:unit:tasks` | macos | `test_lane.py::test_a_macos_only_test` |

### Identities found in only some legs

None.

## Jobs and checks

### Jobs and checks of pull request

Check source run of pull request: 106/1.

#### Jobs of pull request

| Job | OS | Run | CPU count | Rust cache |
|---|---|---|---|---|
| Check cli | ubuntu | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check cli | ubuntu | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (ubuntu-latest) | ubuntu | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (ubuntu-latest) | ubuntu | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (macos-latest) | macos | 102/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (macos-latest) | macos | 106/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Test frontend (ubuntu-latest) | ubuntu | 102/1 | 4 | `v0-rust-frontend-Linux-x64` restored from `v0-rust-frontend-Linux-x64` (full match); not saved |
| Test frontend (ubuntu-latest) | ubuntu | 106/1 | 4 | `v0-rust-frontend-Linux-x64` restored from `v0-rust-frontend-Linux-x64` (full match); not saved |
| Test frontend (ubuntu-24.04-arm) | ubuntu | 102/1 | 4 | `v0-rust-frontend-Linux-arm64-102` restored from `v0-rust-frontend-Linux-arm64-102` (full match); not saved |
| Test frontend (ubuntu-24.04-arm) | ubuntu | 106/1 | 2 | `v0-rust-frontend-Linux-arm64-106` not restored; saved |
| Test visualiser in Docker | ubuntu | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Test visualiser in Docker | ubuntu | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (ubuntu-latest) | ubuntu | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (ubuntu-latest) | ubuntu | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (macos-15-intel) | macos-intel | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (macos-15-intel) | macos-intel | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| CI passed | ubuntu | 102/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| CI passed | ubuntu | 106/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |

#### Steps of pull request

| Job | Step | Command | Tasks | Command check |
|---|---|---|---|---|
| Check cli | Set up job | not reported (GitHub supplies the step; the workflow has none) |  |  |
| Check cli | Checkout code | `actions/checkout@v4` |  | `actions/checkout@v4` |
| Check cli | Run cli checks | `mise run cli:check` | `format:cli` (as a dependency), `lint:cli` (as a dependency) |  |
| Check cli | Run cli unit tests | `mise run test:unit` | `test:unit:cli` (as a dependency) |  |
| Check cli | Check licences | `mise run deny:check && cargo tree` | `deny:check` | `mise run deny:check && cargo tree` |
| Run unit tests (ubuntu-latest) | Run unit tests | `mise run test:unit:tasks` | `deps:install:python` (as a dependency), `test:unit:tasks` |  |
| Run unit tests (macos-latest) | Run unit tests | `mise run test:unit:tasks` | `deps:install:python` (as a dependency), `test:unit:tasks` |  |
| Test frontend (ubuntu-latest) | Restore the Rust cache | `Swatinem/rust-cache@v2` |  | `Swatinem/rust-cache@v2` |
| Test frontend (ubuntu-latest) | Run frontend tests | `mise run test:unit:frontend` | `test:unit:frontend` |  |
| Test frontend (ubuntu-24.04-arm) | Restore the Rust cache | `Swatinem/rust-cache@v2` |  | `Swatinem/rust-cache@v2` |
| Test frontend (ubuntu-24.04-arm) | Run frontend tests | `mise run test:unit:frontend` | `test:unit:frontend` |  |
| Test visualiser in Docker | Run end-to-end tests | `mise run test:e2e:visualiser:docker` | `build:visualiser:docker` (as a dependency), `test:e2e:visualiser:docker` |  |
| Smoke runtime (ubuntu-latest) | Smoke the runtime | `mise run smoke:runtime` | `smoke:runtime` |  |
| Smoke runtime (macos-15-intel) | Smoke the runtime | `mise run smoke:runtime` | `smoke:runtime` |  |
| CI passed | Run echo passed | `echo passed` |  | `echo passed` |

#### Jobs not run in pull request

| Job | Reason | Condition | Needs |
|---|---|---|---|
| Check measurement harness (ubuntu-latest) | its if: condition was not met | `github.event_name == 'push'` |  |
| Check measurement harness (macos-latest) | its if: condition was not met | `github.event_name == 'push'` |  |
| Create prerelease | its if: condition was not met | `github.event_name == 'push'` |  |
| Approve release | a job it needs did not succeed |  | prerelease |
| Create release | a job it needs did not succeed |  | approve-release |

#### Checks from other runs of pull request

None.

### Jobs and checks of push to main

Check source run of push to main: 103/2.

#### Jobs of push to main

| Job | OS | Run | CPU count | Rust cache |
|---|---|---|---|---|
| Check cli | ubuntu | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check cli | ubuntu | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check cli | ubuntu | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (ubuntu-latest) | ubuntu | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (ubuntu-latest) | ubuntu | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (ubuntu-latest) | ubuntu | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (macos-latest) | macos | 101/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (macos-latest) | macos | 103/2 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Run unit tests (macos-latest) | macos | 107/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Test frontend (ubuntu-latest) | ubuntu | 101/1 | 4 | `v0-rust-frontend-Linux-x64` restored from `v0-rust-frontend-Linux-x64` (full match); not saved |
| Test frontend (ubuntu-latest) | ubuntu | 103/2 | 4 | `v0-rust-frontend-Linux-x64` restored from `v0-rust-frontend-Linux-x64` (full match); not saved |
| Test frontend (ubuntu-latest) | ubuntu | 107/1 | 4 | `v0-rust-frontend-Linux-x64` restored from `v0-rust-frontend-Linux-x64` (full match); not saved |
| Test frontend (ubuntu-24.04-arm) | ubuntu | 101/1 | 2 | `v0-rust-frontend-Linux-arm64-101` restored from `v0-rust-frontend` (partial match); saved |
| Test frontend (ubuntu-24.04-arm) | ubuntu | 103/2 | 2 | `v0-rust-frontend-Linux-arm64-103` not restored; saved |
| Test frontend (ubuntu-24.04-arm) | ubuntu | 107/1 | 4 | `v0-rust-frontend-Linux-arm64-107` restored from `v0-rust-frontend-Linux-arm64-107` (full match); not saved |
| Smoke runtime (ubuntu-latest) | ubuntu | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (ubuntu-latest) | ubuntu | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (ubuntu-latest) | ubuntu | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (macos-15-intel) | macos-intel | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (macos-15-intel) | macos-intel | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Smoke runtime (macos-15-intel) | macos-intel | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (ubuntu-latest) | ubuntu | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (ubuntu-latest) | ubuntu | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (ubuntu-latest) | ubuntu | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (macos-latest) | macos | 101/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (macos-latest) | macos | 103/2 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Check measurement harness (macos-latest) | macos | 107/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| CI passed | ubuntu | 101/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| CI passed | ubuntu | 103/2 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| CI passed | ubuntu | 107/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |
| Create prerelease | macos | 101/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Create prerelease | macos | 103/2 | 3 | not reported (the job's log shows no rust-cache restore or save) |
| Create prerelease | macos | 107/1 | 3 | not reported (the job's log shows no rust-cache restore or save) |

#### Steps of push to main

| Job | Step | Command | Tasks | Command check |
|---|---|---|---|---|
| Check cli | Set up job | not reported (GitHub supplies the step; the workflow has none) |  |  |
| Check cli | Checkout code | `actions/checkout@v4` |  | `actions/checkout@v4` |
| Check cli | Run cli checks | `mise run cli:check` | `format:cli` (as a dependency), `lint:cli` (as a dependency) |  |
| Check cli | Run cli unit tests | `mise run test:unit` |  |  |
| Check cli | Check licences | `mise run deny:check && cargo tree` | `deny:check` | `mise run deny:check && cargo tree` |
| Run unit tests (ubuntu-latest) | Run unit tests | `mise run test:unit:tasks` | `deps:install:python` (as a dependency), `test:unit:tasks` |  |
| Run unit tests (macos-latest) | Run unit tests | `mise run test:unit:tasks` | `deps:install:python` (as a dependency), `test:unit:tasks` |  |
| Test frontend (ubuntu-latest) | Restore the Rust cache | `Swatinem/rust-cache@v2` |  | `Swatinem/rust-cache@v2` |
| Test frontend (ubuntu-latest) | Run frontend tests | `mise run test:unit:frontend` | `test:unit:frontend` |  |
| Test frontend (ubuntu-24.04-arm) | Restore the Rust cache | `Swatinem/rust-cache@v2` |  | `Swatinem/rust-cache@v2` |
| Test frontend (ubuntu-24.04-arm) | Run frontend tests | `mise run test:unit:frontend` | `test:unit:frontend` |  |
| Smoke runtime (ubuntu-latest) | Smoke the runtime | `mise run smoke:runtime` | `smoke:runtime` |  |
| Smoke runtime (macos-15-intel) | Smoke the runtime | `mise run smoke:runtime` | `smoke:runtime` |  |
| Check measurement harness (ubuntu-latest) | Check the harness | `mise run test:integration:measure` | `test:integration:measure` |  |
| Check measurement harness (macos-latest) | Check the harness | `mise run test:integration:measure` | `test:integration:measure` |  |
| CI passed | Run echo passed | `echo passed` |  | `echo passed` |
| Create prerelease | Prepare prerelease | `mise run prerelease:prepare` | `prerelease:prepare` |  |

#### Jobs not run in push to main

| Job | Reason | Condition | Needs |
|---|---|---|---|
| Test visualiser in Docker | its if: condition was not met | `github.event_name%20==%20'pull_request'%20%7C%7C%20vars.E2E_ON_MAIN%20==%20'true'` |  |
| Approve release | its if: condition was not met | `github.event_name == 'push' && vars.RELEASE_READY == 'true'` |  |
| Create release | a job it needs did not succeed |  | approve-release |

#### Checks from other runs of push to main

| OS | Check | Runs | Jobs |
|---|---|---|---|
| ubuntu | task `build:visualiser:docker` | 101/1 | Test visualiser in Docker |

### Baseline checks

| OS | Check | Pipelines | Scheduled workflows | Jobs | Not run |
|---|---|---|---|---|---|
| macos-intel | task `smoke:runtime` | pull request, push to main |  | Smoke runtime (macos-15-intel) |  |
| macos | task `deps:install:python` | pull request, push to main |  | Run unit tests (macos-latest) |  |
| macos | task `prerelease:prepare` | push to main |  | Create prerelease | pull request: Create prerelease, its if: condition was not met (`github.event_name == 'push'`) |
| macos | task `release:publish` |  |  | Create release | pull request: Create release, a job it needs did not succeed (needs approve-release); push to main: Create release, a job it needs did not succeed (needs approve-release) |
| ubuntu | step `Swatinem/rust-cache@v2` | pull request, push to main |  | Test frontend (ubuntu-24.04-arm), Test frontend (ubuntu-latest) |  |
| ubuntu | step `actions/checkout@v4` | pull request, push to main |  | Check cli |  |
| ubuntu | step `echo approved` |  |  | Approve release | pull request: Approve release, a job it needs did not succeed (needs prerelease); push to main: Approve release, its if: condition was not met (`github.event_name == 'push' && vars.RELEASE_READY == 'true'`) |
| ubuntu | step `echo passed` | pull request, push to main |  | CI passed |  |
| ubuntu | step `mise run deny:check && cargo tree` | pull request, push to main |  | Check cli |  |
| ubuntu | task `build:visualiser:docker` | pull request, push to main |  | Test visualiser in Docker |  |
| ubuntu | task `deny:check` | pull request, push to main |  | Check cli |  |
| ubuntu | task `deps:install:python` | pull request, push to main |  | Run unit tests (ubuntu-latest) |  |
| ubuntu | task `format:cli` | pull request, push to main |  | Check cli |  |
| ubuntu | task `lint:cli` | pull request, push to main |  | Check cli |  |
| ubuntu | task `smoke:runtime` | pull request, push to main |  | Smoke runtime (ubuntu-latest) |  |
| ubuntu | task `vendor:guard-pins` |  | runtime-pin-guard.yml | Guard vendored runtime pins |  |
| ubuntu | task `vendor:open-issues` |  |  | Guard vendored runtime pins | runtime-pin-guard.yml: Guard vendored runtime pins, step Open finding issues, its if: condition was not met (`steps.guard.outputs.findings != '0'`) |
| ubuntu | task `vendor:report` |  |  | Report | runtime-pin-guard.yml: Report, its if: condition was not met (`failure()`) |

## The scheduled workflow `runtime-pin-guard.yml`

Run: 100/1.

### Jobs of `runtime-pin-guard.yml`

| Job | OS | Run | CPU count | Rust cache |
|---|---|---|---|---|
| Guard vendored runtime pins | ubuntu | 100/1 | 4 | not reported (the job's log shows no rust-cache restore or save) |

### Steps of `runtime-pin-guard.yml`

| Job | Step | Command | Tasks | Command check |
|---|---|---|---|---|
| Guard vendored runtime pins | Set up job | not reported (GitHub supplies the step; the workflow has none) |  |  |
| Guard vendored runtime pins | Guard pins | `mise run vendor:guard-pins` | `vendor:guard-pins` |  |
| Guard vendored runtime pins | Open finding issues | `mise run vendor:open-issues` |  |  |
| Guard vendored runtime pins | Post Guard pins | not reported (GitHub supplies the step; the workflow has none) |  |  |

### Jobs and steps not run in `runtime-pin-guard.yml`

| Job | Step | Reason | Condition | Needs |
|---|---|---|---|---|
| Report |  | its if: condition was not met | `failure()` |  |
| Guard vendored runtime pins | Open finding issues | its if: condition was not met | `steps.guard.outputs.findings != '0'` |  |

## Figures

### pull request, stratum ubuntu

Jobs on `ubuntu-24.04-arm` runners are read as ubuntu and join this stratum.

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Check cli/deny:check` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Check cli/format:cli` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Check cli/lint:cli` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Check cli/test:unit:cli` | third-party crates | 1 | 1 | 1 | 2 |
| `crates:Run unit tests (ubuntu-latest)/deps:install:python` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Run unit tests (ubuntu-latest)/test:unit:tasks` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Smoke runtime (ubuntu-latest)/smoke:runtime` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Test frontend (ubuntu-24.04-arm)/test:unit:frontend` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Test frontend (ubuntu-latest)/test:unit:frontend` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Test visualiser in Docker/build:visualiser:docker` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Test visualiser in Docker/test:e2e:visualiser:docker` | third-party crates | 0 | 0 | 0 | 2 |
| `job:CI passed` | seconds | 10 | 10 | 10 | 2 |
| `job:Check cli` | seconds | 50 | 50 | 50 | 2 |
| `job:Run unit tests (ubuntu-latest)` | seconds | 10 | 10 | 10 | 2 |
| `job:Smoke runtime (ubuntu-latest)` | seconds | 10 | 10 | 10 | 2 |
| `job:Test frontend (ubuntu-24.04-arm)` | seconds | 85 | 70 | 100 | 2 |
| `job:Test frontend (ubuntu-latest)` | seconds | 45 | 40 | 50 | 2 |
| `job:Test visualiser in Docker` | seconds | 10 | 10 | 10 | 2 |
| `task:Check cli/deny:check` | seconds | 1 | 1 | 1 | 2 |
| `task:Check cli/format:cli` | seconds | 12.875 | 12.5 | 13.25 | 2 |
| `task:Check cli/lint:cli` | seconds | 1 | 1 | 1 | 1 |
| `task:Check cli/test:unit:cli` | seconds | 1 | 1 | 1 | 2 |
| `task:Run unit tests (ubuntu-latest)/deps:install:python` | seconds | 1 | 1 | 1 | 2 |
| `task:Run unit tests (ubuntu-latest)/test:unit:tasks` | seconds | 1 | 1 | 1 | 2 |
| `task:Smoke runtime (ubuntu-latest)/smoke:runtime` | seconds | 1 | 1 | 1 | 2 |
| `task:Test frontend (ubuntu-24.04-arm)/test:unit:frontend` | seconds | 1 | 1 | 1 | 2 |
| `task:Test frontend (ubuntu-latest)/test:unit:frontend` | seconds | 1 | 1 | 1 | 2 |
| `task:Test visualiser in Docker/build:visualiser:docker` | seconds | 1 | 1 | 1 | 2 |
| `task:Test visualiser in Docker/test:e2e:visualiser:docker` | seconds | 1 | 1 | 1 | 2 |

#### Queue of pull request, stratum ubuntu

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| CI passed | 5 | 5 | 5 | 2 |
| Check cli | 0 | 0 | 0 | 2 |
| Run unit tests (ubuntu-latest) | 0 | 0 | 0 | 2 |
| Smoke runtime (ubuntu-latest) | 0 | 0 | 0 | 2 |
| Test frontend (ubuntu-24.04-arm) | 0 | 0 | 0 | 2 |
| Test frontend (ubuntu-latest) | 0 | 0 | 0 | 2 |
| Test visualiser in Docker | 0 | 0 | 0 | 2 |

#### Left out of pull request, stratum ubuntu

| Run | Figure | Job | Reason |
|---|---|---|---|
| 102/1 | `job:Check measurement harness` | Check measurement harness | the job did not complete |
| 102/1 | `job:Create prerelease` | Create prerelease | the job did not complete |
| 102/1 | `job:Approve release` | Approve release | the job did not complete |
| 102/1 | `job:Create release` | Create release | the job did not complete |
| 106/1 | `job:Check measurement harness` | Check measurement harness | the job did not complete |
| 106/1 | `job:Create prerelease` | Create prerelease | the job did not complete |
| 106/1 | `job:Approve release` | Approve release | the job did not complete |
| 106/1 | `job:Create release` | Create release | the job did not complete |
| 102/1 | `task:Check cli/lint:cli` | Check cli | the run does not report the value: not reported (mise printed no Finished in line for the task) |
| 102/1 | queue | Check measurement harness | the job did not complete |
| 102/1 | queue | Create prerelease | the job did not complete |
| 102/1 | queue | Approve release | the job did not complete |
| 102/1 | queue | Create release | the job did not complete |
| 106/1 | queue | Check measurement harness | the job did not complete |
| 106/1 | queue | Create prerelease | the job did not complete |
| 106/1 | queue | Approve release | the job did not complete |
| 106/1 | queue | Create release | the job did not complete |

### pull request, stratum macos on 3 CPUs

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Run unit tests (macos-latest)/deps:install:python` | third-party crates | 0 | 0 | 0 | 2 |
| `crates:Run unit tests (macos-latest)/test:unit:tasks` | third-party crates | 0 | 0 | 0 | 2 |
| `job:Run unit tests (macos-latest)` | seconds | 10 | 10 | 10 | 2 |
| `task:Run unit tests (macos-latest)/deps:install:python` | seconds | 1 | 1 | 1 | 2 |
| `task:Run unit tests (macos-latest)/test:unit:tasks` | seconds | 1 | 1 | 1 | 2 |

#### Queue of pull request, stratum macos on 3 CPUs

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| Run unit tests (macos-latest) | 0 | 0 | 0 | 2 |

#### Left out of pull request, stratum macos on 3 CPUs

None.

#### Critical path of pull request

| Run | Path | Execution | Runner queue | Release-lock wait |
|---|---|---|---|---|
| 102/1 | Test frontend (ubuntu-24.04-arm) → CI passed | 110 | 5 | 0 |
| 106/1 | Test frontend (ubuntu-24.04-arm) → CI passed | 80 | 5 | 0 |

#### Critical-path spreads of pull request

| Figure | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| path execution | 95 | 80 | 110 | 2 |
| runner queue | 5 | 5 | 5 | 2 |
| release-lock wait | 0 | 0 | 0 | 2 |
| wall time to CI passed | 215 | 215 | 215 | 2 |

#### Walls not reported of pull request

None.

### pull request, stratum macos-intel

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Smoke runtime (macos-15-intel)/smoke:runtime` | third-party crates | 0 | 0 | 0 | 2 |
| `job:Smoke runtime (macos-15-intel)` | seconds | 10 | 10 | 10 | 2 |
| `task:Smoke runtime (macos-15-intel)/smoke:runtime` | seconds | 1 | 1 | 1 | 2 |

#### Queue of pull request, stratum macos-intel

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| Smoke runtime (macos-15-intel) | 0 | 0 | 0 | 2 |

#### Left out of pull request, stratum macos-intel

None.

### push to main, stratum ubuntu

Jobs on `ubuntu-24.04-arm` runners are read as ubuntu and join this stratum.

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Check cli/deny:check` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Check cli/format:cli` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Check cli/lint:cli` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Check measurement harness (ubuntu-latest)/test:integration:measure` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Run unit tests (ubuntu-latest)/deps:install:python` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Run unit tests (ubuntu-latest)/test:unit:tasks` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Smoke runtime (ubuntu-latest)/smoke:runtime` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Test frontend (ubuntu-24.04-arm)/test:unit:frontend` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Test frontend (ubuntu-latest)/test:unit:frontend` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Test visualiser in Docker/build:visualiser:docker` | third-party crates | 0 | 0 | 0 | 1 |
| `crates:Test visualiser in Docker/test:e2e:visualiser:docker` | third-party crates | 0 | 0 | 0 | 1 |
| `job:CI passed` | seconds | 10 | 10 | 10 | 3 |
| `job:Check cli` | seconds | 50 | 50 | 50 | 3 |
| `job:Check measurement harness (ubuntu-latest)` | seconds | 10 | 10 | 10 | 3 |
| `job:Run unit tests (ubuntu-latest)` | seconds | 10 | 10 | 10 | 3 |
| `job:Smoke runtime (ubuntu-latest)` | seconds | 10 | 10 | 10 | 3 |
| `job:Test frontend (ubuntu-24.04-arm)` | seconds | 80 | 60 | 90 | 3 |
| `job:Test frontend (ubuntu-latest)` | seconds | 40 | 40 | 50 | 3 |
| `job:Test visualiser in Docker` | seconds | 10 | 10 | 10 | 1 |
| `task:Check cli/deny:check` | seconds | 1 | 1 | 1 | 3 |
| `task:Check cli/format:cli` | seconds | 12 | 12 | 12 | 3 |
| `task:Check cli/lint:cli` | seconds | 1 | 1 | 1 | 3 |
| `task:Check measurement harness (ubuntu-latest)/test:integration:measure` | seconds | 1 | 1 | 1 | 3 |
| `task:Run unit tests (ubuntu-latest)/deps:install:python` | seconds | 1 | 1 | 1 | 3 |
| `task:Run unit tests (ubuntu-latest)/test:unit:tasks` | seconds | 1 | 1 | 1 | 3 |
| `task:Smoke runtime (ubuntu-latest)/smoke:runtime` | seconds | 1 | 1 | 1 | 3 |
| `task:Test frontend (ubuntu-24.04-arm)/test:unit:frontend` | seconds | 1 | 1 | 1 | 3 |
| `task:Test frontend (ubuntu-latest)/test:unit:frontend` | seconds | 1 | 1 | 1 | 3 |
| `task:Test visualiser in Docker/build:visualiser:docker` | seconds | 1 | 1 | 1 | 1 |
| `task:Test visualiser in Docker/test:e2e:visualiser:docker` | seconds | 1 | 1 | 1 | 1 |

#### Queue of push to main, stratum ubuntu

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| CI passed | 5 | 5 | 5 | 3 |
| Check cli | 0 | 0 | 0 | 3 |
| Check measurement harness (ubuntu-latest) | 0 | 0 | 0 | 3 |
| Run unit tests (ubuntu-latest) | 0 | 0 | 0 | 3 |
| Smoke runtime (ubuntu-latest) | 0 | 0 | 0 | 3 |
| Test frontend (ubuntu-24.04-arm) | 0 | 0 | 0 | 3 |
| Test frontend (ubuntu-latest) | 0 | 0 | 0 | 3 |
| Test visualiser in Docker | 0 | 0 | 0 | 1 |

#### Left out of push to main, stratum ubuntu

| Run | Figure | Job | Reason |
|---|---|---|---|
| 101/1 | `job:Approve release` | Approve release | the job did not complete |
| 101/1 | `job:Create release` | Create release | the job did not complete |
| 103/2 | `job:Test visualiser in Docker` | Test visualiser in Docker | the job did not complete |
| 103/2 | `job:Approve release` | Approve release | the job did not complete |
| 103/2 | `job:Create release` | Create release | the job did not complete |
| 107/1 | `job:Test visualiser in Docker` | Test visualiser in Docker | the job did not complete |
| 107/1 | `job:Approve release` | Approve release | the job did not complete |
| 107/1 | `job:Create release` | Create release | the job did not complete |
| 101/1 | queue | Approve release | the job did not complete |
| 101/1 | queue | Create release | the job did not complete |
| 103/2 | queue | Test visualiser in Docker | the job did not complete |
| 103/2 | queue | Approve release | the job did not complete |
| 103/2 | queue | Create release | the job did not complete |
| 107/1 | queue | Test visualiser in Docker | the job did not complete |
| 107/1 | queue | Approve release | the job did not complete |
| 107/1 | queue | Create release | the job did not complete |

### push to main, stratum macos on 3 CPUs

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Check measurement harness (macos-latest)/test:integration:measure` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Create prerelease/prerelease:prepare` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Run unit tests (macos-latest)/deps:install:python` | third-party crates | 0 | 0 | 0 | 3 |
| `crates:Run unit tests (macos-latest)/test:unit:tasks` | third-party crates | 0 | 0 | 0 | 3 |
| `job:Check measurement harness (macos-latest)` | seconds | 10 | 10 | 10 | 3 |
| `job:Create prerelease` | seconds | 40 | 30 | 60 | 3 |
| `job:Run unit tests (macos-latest)` | seconds | 10 | 10 | 10 | 3 |
| `task:Check measurement harness (macos-latest)/test:integration:measure` | seconds | 1 | 1 | 1 | 2 |
| `task:Create prerelease/prerelease:prepare` | seconds | 1 | 1 | 1 | 3 |
| `task:Run unit tests (macos-latest)/deps:install:python` | seconds | 1 | 1 | 1 | 3 |
| `task:Run unit tests (macos-latest)/test:unit:tasks` | seconds | 1 | 1 | 1 | 3 |

#### Queue of push to main, stratum macos on 3 CPUs

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| Check measurement harness (macos-latest) | 0 | 0 | 0 | 3 |
| Create prerelease | 600 | 600 | 600 | 3 |
| Run unit tests (macos-latest) | 0 | 0 | 0 | 3 |

#### Left out of push to main, stratum macos on 3 CPUs

| Run | Figure | Job | Reason |
|---|---|---|---|
| 107/1 | `task:Check measurement harness (macos-latest)/test:integration:measure` | Check measurement harness (macos-latest) | the run does not report the value: not reported (mise printed no Finished in line for the task) |

#### Critical path of push to main

| Run | Path | Execution | Runner queue | Release-lock wait |
|---|---|---|---|---|
| 101/1 | Test frontend (ubuntu-24.04-arm) → CI passed → Create prerelease | 100 | 605 | 0 |
| 103/2 | Test frontend (ubuntu-24.04-arm) → CI passed → Create prerelease | 160 | 305 | 300 |
| 107/1 | Test frontend (ubuntu-24.04-arm) → CI passed → Create prerelease | 130 | 605 | 0 |

#### Critical-path spreads of push to main

| Figure | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| path execution | 130 | 100 | 160 | 3 |
| runner queue | 605 | 305 | 605 | 3 |
| release-lock wait | 0 | 0 | 300 | 3 |
| wall time to the published prerelease | 940 | 930 | 960 | 3 |

#### Walls not reported of push to main

None.

### push to main, stratum macos-intel

| Figure | Unit | Median | Minimum | Maximum | Values |
|---|---|---|---|---|---|
| `crates:Smoke runtime (macos-15-intel)/smoke:runtime` | third-party crates | 0 | 0 | 0 | 3 |
| `job:Smoke runtime (macos-15-intel)` | seconds | 10 | 10 | 10 | 3 |
| `task:Smoke runtime (macos-15-intel)/smoke:runtime` | seconds | 1 | 1 | 1 | 3 |

#### Queue of push to main, stratum macos-intel

| Job | Median | Minimum | Maximum | Values |
|---|---|---|---|---|
| Smoke runtime (macos-15-intel) | 0 | 0 | 0 | 3 |

#### Left out of push to main, stratum macos-intel

None.

## macOS on 5 CPUs

| Run | Job | CPU count | Queue | Execution |
|---|---|---|---|---|
| 103/1 | Run unit tests (macos-latest) | 5 | 0 | 10 |
| 103/1 | Check measurement harness (macos-latest) | 3 | 0 | 10 |
| 103/1 | Create prerelease | 3 | 600 | 60 |
| 105/1 | Run unit tests (macos-latest) | 5 | 0 | 10 |
| 105/1 | Check measurement harness (macos-latest) | 3 | 0 | 10 |
| 105/1 | Create prerelease | 3 | 600 | 30 |

### Critical paths on 5 CPUs

| Run | Path | Execution | Runner queue | Release-lock wait | Wall |
|---|---|---|---|---|---|
| 103/1 | Test frontend (ubuntu-24.04-arm) → CI passed → Create prerelease | 160 | 605 | 0 | 960 |
| 105/1 | Test frontend (ubuntu-24.04-arm) → CI passed → Create prerelease | 100 | 605 | 0 | 930 |
