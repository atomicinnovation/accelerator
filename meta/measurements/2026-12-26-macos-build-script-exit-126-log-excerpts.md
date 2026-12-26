# macOS build-script exit 126: CI job log excerpts

Excerpts from three `macos-latest` jobs that ran `mise run test:integration`
on 2026-12-26, for work item draft-0j2f3y. Each excerpt keeps the runner
image, the Rust cache restore, the job's `CARGO_INCREMENTAL`, every task's
start, cargo's build-directory lock waits, each dev build's finish and cache
guard, every line `build:server:dev` printed except package-cache lock waits,
and the job's result. Lines are filtered, not contiguous. Times are UTC
(`HH:MM:SS.ss`), ANSI colour codes are stripped, the checkout path
`/Users/runner/work/accelerator/accelerator/` is shortened to `…/`, and token
variables were already masked by GitHub. The full logs are not kept; GitHub
holds them until about 2027-03-26.

Read side by side: in the failed run `build:cli:dev` took the
build-directory lock first, so `build:server:dev` compiled the visualiser
about 3.4 s after `build:cli:dev` released it. In both comparison runs
`build:server:dev` took the lock first and `build:cli:dev` waited, and the
visualiser's build script ran without error. All three restored the same
Rust cache entry with a full match.

## Failed run 51871102351

`e1-release-guard-macos-4`, candidate, repetition 1.
https://github.com/atomicinnovation/accelerator/actions/runs/51871102351

```text
00:30:56.99 Image: macos-26-arm64
00:30:56.99 Version: 20261215.0569.1
00:32:00.42   key: c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e
00:32:00.42   workspaces: cli
cli -> target/release-guard
00:32:00.42   cache-workspace-crates: false
00:32:01.90 Cache hit for: v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2
00:32:24.71 Restored from cache key "v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2" full match: true.
00:32:30.12 ##[group]Run mise run test:integration
00:32:30.12   CARGO_INCREMENTAL: 0
00:32:31.99 [build:server:dev] $ invoke build.server-dev
00:32:31.99 [build:cli:dev] $ invoke build.cli-dev
00:32:36.90 [test:integration:dev] $ invoke test.integration.dev ${usage_filter+--filter="$usage_filter"}
00:32:36.90 [build:cli:fixture-size] $ invoke build.cli-fixture-size-check
00:32:36.90 [test:integration:release-guard] $ invoke test.integration.release-guard
00:32:36.91 [test:integration:tasks] $ invoke test.integration.tasks ${usage_filter+--filter="$usage_filter"}
00:32:47.15 [test:integration:deny] $ invoke test.integration.deny
00:32:47.81 [build:server:dev]     Blocking waiting for file lock on build directory
00:34:26.20 [build:cli:fixture-size]     Finished `release` profile [optimized] target(s) in 1m 47s
00:34:26.77 [build:cli:fixture-size] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:34:29.52 [build:cli:fixture-size] Finished in 112.62s
00:35:11.65 [build:cli:dev]     Finished `dev` profile [unoptimized + debuginfo] target(s) in 2m 36s
00:35:11.99 [build:server:dev]    Compiling kernel v1.24.0-pre.141 (…/cli/kernel)
00:35:12.07 [build:cli:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:35:12.16 [build:server:dev]    Compiling document v1.24.0-pre.141 (…/cli/document)
00:35:12.17 [build:server:dev]    Compiling remote-projection v1.24.0-pre.141 (…/cli/remote-projection)
00:35:13.11 [build:server:dev]    Compiling store v1.24.0-pre.141 (…/cli/store)
00:35:13.45 [build:server:dev]    Compiling vcs v1.24.0-pre.141 (…/cli/vcs)
00:35:13.76 [build:cli:dev] Finished in 161.77s
00:35:13.80 [test:integration:skill-invocation] $ invoke test.integration.skill-invocation
00:35:13.81 [test:integration:conformance] $ invoke test.integration.conformance
00:35:13.82 [test:integration:evals] $ invoke test.integration.evals ${usage_filter+--filter="$usage_filter"}
00:35:13.83 [test:integration:entrypoint] $ invoke test.integration.entrypoint ${usage_filter+--filter="$usage_filter"}
00:35:14.34 [build:server:dev]    Compiling corpus v1.24.0-pre.141 (…/cli/corpus)
00:35:14.78 [build:server:dev]    Compiling config v1.24.0-pre.141 (…/cli/config)
00:35:15.04 [build:server:dev]    Compiling accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)
00:35:15.41 [build:server:dev] error: failed to run custom build command for `accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)`
00:35:15.43 [build:server:dev] Caused by:
00:35:15.44 [build:server:dev]   process didn't exit successfully: `…/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build` (exit status: 126)
00:35:15.45 [build:server:dev]   --- stderr
00:35:15.46 [build:server:dev]   …/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build: …/cli/target/debug/build/accelerator-visualiser-810b309f653ba0ba/build-script-build: cannot execute binary file
00:35:15.47 [build:server:dev] warning: build failed, waiting for other jobs to finish...
00:35:18.48 [test:integration:eval-fixtures] $ invoke test.integration.eval-fixtures ${usage_filter+--filter="$usage_filter"}
00:35:21.08 [build:server:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:35:22.38 [build:server:dev] ERROR task failed
00:35:22.42 ##[error]Process completed with exit code 101.
```

## Comparison run 51867993066

`e1-release-guard-macos-3`, candidate, repetition 2. It failed later on a
design-automation runtime test, a different flake.
https://github.com/atomicinnovation/accelerator/actions/runs/51867993066

```text
00:07:34.54 Image: macos-26-arm64
00:07:34.54 Version: 20261215.0569.1
00:08:40.84   key: c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e
00:08:40.84   workspaces: cli
cli -> target/release-guard
00:08:40.84   cache-workspace-crates: false
00:08:45.40 Cache hit for: v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2
00:09:07.63 Restored from cache key "v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2" full match: true.
00:09:10.39 ##[group]Run mise run test:integration
00:09:10.40   CARGO_INCREMENTAL: 0
00:09:10.91 [build:cli:dev] $ invoke build.cli-dev
00:09:10.91 [build:server:dev] $ invoke build.server-dev
00:09:13.40 [test:integration:dev] $ invoke test.integration.dev ${usage_filter+--filter="$usage_filter"}
00:09:13.40 [test:integration:tasks] $ invoke test.integration.tasks ${usage_filter+--filter="$usage_filter"}
00:09:13.41 [test:integration:release-guard] $ invoke test.integration.release-guard
00:09:13.41 [build:cli:fixture-size] $ invoke build.cli-fixture-size-check
00:09:22.79 [test:integration:deny] $ invoke test.integration.deny
00:09:23.60 [build:cli:dev]     Blocking waiting for file lock on build directory
00:09:23.81 [build:server:dev]    Compiling kernel v1.24.0-pre.141 (…/cli/kernel)
00:09:23.82 [build:server:dev]    Compiling document v1.24.0-pre.141 (…/cli/document)
00:09:23.83 [build:server:dev]    Compiling tracker v1.24.0-pre.141 (…/cli/tracker)
00:09:25.76 [build:server:dev]    Compiling store v1.24.0-pre.141 (…/cli/store)
00:09:26.11 [build:server:dev]    Compiling vcs v1.24.0-pre.141 (…/cli/vcs)
00:09:27.54 [build:server:dev]    Compiling corpus v1.24.0-pre.141 (…/cli/corpus)
00:09:27.72 [build:server:dev]    Compiling config v1.24.0-pre.141 (…/cli/config)
00:09:27.79 [build:server:dev]    Compiling remote-projection v1.24.0-pre.141 (…/cli/remote-projection)
00:09:29.28 [build:server:dev]    Compiling accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)
00:09:33.59 [build:server:dev]    Compiling config-adapters v1.24.0-pre.141 (…/cli/config-adapters)
00:09:36.64 [build:server:dev]    Compiling work v1.24.0-pre.141 (…/cli/work)
00:09:37.87 [build:server:dev]    Compiling corpus-adapters v1.24.0-pre.141 (…/cli/corpus-adapters)
00:09:40.78 [build:server:dev]    Compiling process v1.24.0-pre.141 (…/cli/process)
00:09:53.67 [build:server:dev]    Compiling work-adapters v1.24.0-pre.141 (…/cli/work-adapters)
00:10:57.19 [build:cli:fixture-size]     Finished `release` profile [optimized] target(s) in 1m 41s
00:10:57.42 [build:cli:fixture-size] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:10:58.79 [build:cli:fixture-size] Finished in 105.38s
00:11:00.78 [build:server:dev]     Finished `dev` profile [unoptimized + debuginfo] target(s) in 1m 48s
00:11:00.92 [build:server:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:11:02.63 [build:server:dev] Finished in 111.71s
00:12:15.94 [build:cli:dev]     Finished `dev` profile [unoptimized + debuginfo] target(s) in 3m 03s
00:12:16.20 [build:cli:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
00:12:16.61 [build:cli:dev] Finished in 185.69s
00:12:16.65 [test:integration:entrypoint] $ invoke test.integration.entrypoint ${usage_filter+--filter="$usage_filter"}
00:12:16.65 [test:integration:evals] $ invoke test.integration.evals ${usage_filter+--filter="$usage_filter"}
00:12:16.66 [test:integration:eval-fixtures] $ invoke test.integration.eval-fixtures ${usage_filter+--filter="$usage_filter"}
00:12:16.67 [test:integration:conformance] $ invoke test.integration.conformance
00:12:16.68 [test:integration:skill-invocation] $ invoke test.integration.skill-invocation
00:12:16.69 [test:integration:visualiser] $ invoke test.integration.visualiser ${usage_filter+--filter="$usage_filter"}
00:12:31.44 [test:integration:design-automation] $ invoke test.integration.design-automation ${usage_filter+--filter="$usage_filter"}
00:12:44.96 [test:integration:hooks] $ invoke test.integration.hooks ${usage_filter+--filter="$usage_filter"}
00:13:09.93 [test:integration:research] $ invoke test.integration.research ${usage_filter+--filter="$usage_filter"}
00:14:53.45 [test:integration:design-automation] 1 design-automation runtime test(s) failed
00:14:56.24 ##[error]Process completed with exit code 1.
```

## Comparison run 51947104194

`e1-release-guard-macos-5`, baseline, repetition 1. It failed later on a
design-automation runtime test, a different flake.
https://github.com/atomicinnovation/accelerator/actions/runs/51947104194

```text
12:23:12.91 Image: macos-26-arm64
12:23:12.91 Version: 20261215.0569.1
12:24:02.91   key: c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e
12:24:02.91   workspaces: cli
cli -> target/release-guard
12:24:02.91   cache-workspace-crates: false
12:24:04.29 Cache hit for: v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2
12:24:29.38 Restored from cache key "v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-e4753c4d-6f165db2" full match: true.
12:24:33.36 ##[group]Run mise run test:integration
12:24:33.36   CARGO_INCREMENTAL: 0
12:24:33.76 [build:cli:dev] $ invoke build.cli-dev
12:24:33.76 [build:server:dev] $ invoke build.server-dev
12:24:36.03 [test:integration:release-guard] $ invoke test.integration.release-guard
12:24:36.03 [test:integration:tasks] $ invoke test.integration.tasks ${usage_filter+--filter="$usage_filter"}
12:24:36.03 [test:integration:dev] $ invoke test.integration.dev ${usage_filter+--filter="$usage_filter"}
12:24:36.04 [build:cli:fixture-size] $ invoke build.cli-fixture-size-check
12:24:41.65 [test:integration:deny] $ invoke test.integration.deny
12:24:42.24 [build:cli:dev]     Blocking waiting for file lock on build directory
12:24:42.37 [build:server:dev]    Compiling kernel v1.24.0-pre.141 (…/cli/kernel)
12:24:42.40 [build:server:dev]    Compiling document v1.24.0-pre.141 (…/cli/document)
12:24:42.41 [build:server:dev]    Compiling tracker v1.24.0-pre.141 (…/cli/tracker)
12:24:43.53 [build:server:dev]    Compiling corpus v1.24.0-pre.141 (…/cli/corpus)
12:24:43.82 [build:server:dev]    Compiling store v1.24.0-pre.141 (…/cli/store)
12:24:44.99 [build:server:dev]    Compiling vcs v1.24.0-pre.141 (…/cli/vcs)
12:24:45.22 [build:server:dev]    Compiling config v1.24.0-pre.141 (…/cli/config)
12:24:46.21 [build:server:dev]    Compiling remote-projection v1.24.0-pre.141 (…/cli/remote-projection)
12:24:47.05 [build:server:dev]    Compiling accelerator-visualiser v1.24.0-pre.141 (…/cli/visualiser/server)
12:24:49.72 [build:server:dev]    Compiling work v1.24.0-pre.141 (…/cli/work)
12:24:51.02 [build:server:dev]    Compiling config-adapters v1.24.0-pre.141 (…/cli/config-adapters)
12:24:53.28 [build:server:dev]    Compiling corpus-adapters v1.24.0-pre.141 (…/cli/corpus-adapters)
12:24:54.83 [build:server:dev]    Compiling process v1.24.0-pre.141 (…/cli/process)
12:24:59.81 [build:server:dev]    Compiling work-adapters v1.24.0-pre.141 (…/cli/work-adapters)
12:26:03.54 [build:server:dev]     Finished `dev` profile [unoptimized + debuginfo] target(s) in 1m 28s
12:26:03.65 [build:server:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
12:26:05.04 [build:server:dev] Finished in 91.27s
12:26:06.08 [build:cli:fixture-size]     Finished `release` profile [optimized] target(s) in 1m 28s
12:26:06.19 [build:cli:fixture-size] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
12:26:07.41 [build:cli:fixture-size] Finished in 91.37s
12:26:59.39 [build:cli:dev]     Finished `dev` profile [unoptimized + debuginfo] target(s) in 2m 24s
12:26:59.52 [build:cli:dev] cargo cache guard: job cache prefix v0-rust-c261ba7c0c39e1db3c2f039e7feae8bb620f6d992ebd49dd2f2edb5e872ff99e-test-integration-Darwin-arm64-
12:26:59.82 [build:cli:dev] Finished in 146.06s
12:26:59.83 [test:integration:conformance] $ invoke test.integration.conformance
12:26:59.84 [test:integration:skill-invocation] $ invoke test.integration.skill-invocation
12:26:59.85 [test:integration:evals] $ invoke test.integration.evals ${usage_filter+--filter="$usage_filter"}
12:26:59.86 [test:integration:visualiser] $ invoke test.integration.visualiser ${usage_filter+--filter="$usage_filter"}
12:26:59.87 [test:integration:eval-fixtures] $ invoke test.integration.eval-fixtures ${usage_filter+--filter="$usage_filter"}
12:26:59.88 [test:integration:entrypoint] $ invoke test.integration.entrypoint ${usage_filter+--filter="$usage_filter"}
12:27:11.76 [test:integration:design-automation] $ invoke test.integration.design-automation ${usage_filter+--filter="$usage_filter"}
12:27:21.59 [test:integration:hooks] $ invoke test.integration.hooks ${usage_filter+--filter="$usage_filter"}
12:27:39.09 [test:integration:research] $ invoke test.integration.research ${usage_filter+--filter="$usage_filter"}
12:28:51.35 [test:integration:design-automation] 1 design-automation runtime test(s) failed
12:28:54.35 ##[error]Process completed with exit code 1.
```
