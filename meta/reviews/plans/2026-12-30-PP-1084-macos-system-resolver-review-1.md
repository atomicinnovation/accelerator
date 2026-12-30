---
type: "plan-review"
id: "2026-12-30-PP-1084-macos-system-resolver-review-1"
title: "Plan Review: macOS HTTP Clients Resolve Hosts Through the System Resolver Implementation Plan"
date: "2026-12-30T02:53:19+00:00"
author: "Toby Clemson"
producer: "review-plan"
status: "complete"
parent: "plan:2026-12-30-PP-1084-macos-system-resolver"
target: "plan:2026-12-30-PP-1084-macos-system-resolver"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["architecture", "code-quality", "test-coverage", "correctness", "safety", "compatibility", "standards"]
review_number: 1
review_pass: 2
tags: ["cli", "dns", "macos", "http", "reqwest", "clippy"]
last_updated: "2026-12-30T02:58:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Plan Review: macOS HTTP Clients Resolve Hosts Through the System Resolver Implementation Plan

**Verdict:** COMMENT

The design is sound: the lookup policy has a legal home, the binding's ownership
makes the teardown order hold by construction, and the waiting rules are tested
without FFI. No lens found a critical or major problem. The minor findings
cluster on the read loop after the daemon goes away, code that is dead on one
target only, the rollback, and tests that could pass for the wrong reason.

### Stress Test Before This Review

The plan was first put through the questions of `/accelerator:stress-test-plan`,
answered from the code, the locked sources, Apple's published source and
throwaway probes. These findings went into the plan before the lenses ran:

- A daemon error after one family had answered discarded the address already
  found. The work item fails a lookup only when neither family has one.
- The 1 s grace period ended just as the daemon's first repeat of a lost query
  is answered. It is now 2 s.
- The runner helper reported "no such record" and silence alike, although Phase 1
  exists to tell them apart.
- A daemon that closes its socket might be missed until the bound, and a failure
  left in the inbox would have waited for a wake-up that never comes.
- The guard's fixtures could not run with the lane's `--locked`, and the two
  clippy `fix` tasks would have reported the bans in test code.
- One address reported on two interfaces was returned twice, which shortens
  reqwest's connection timeout for each address.
- Q3 did not mention that a daemon stopping partway through a message also
  blocks the thread.
- The largest phase mixed new unsafe code with the change of behaviour. It is
  now two phases: Phase 3 builds the resolver and Phase 4 switches it on.

Checked and found sound: CNAME steps never reach the callback, killing `dns-sd`
loses no output, and a module-wide `expect(dead_code)` works for an unused
resolver.

### Cross-Cutting Themes

- **Code that is dead on one target** (flagged by: architecture, code quality,
  compatibility, correctness): the plan handled `Answer` alone, but
  `LookupFailure` had variants only macOS constructs. Linux CI would fail after
  a green run on a Mac.
- **The rollback** (flagged by: architecture, safety): Phase 5's tests need the
  system resolver, so Phase 4 cannot be reverted alone.
- **The read loop after the daemon goes away** (flagged by: correctness, safety):
  the stated stop condition never holds on a closed socket, so the loop would
  spin on the runtime thread.
- **The switch ships before its hard cases are proven** (flagged by:
  architecture, safety): every push to `main` publishes a prerelease.

### Findings

#### Critical

None.

#### Major

None.

#### Minor

- 🔵 **Architecture**: Reverting Phase 4 alone stops working once Phase 5 has merged
  **Location**: Decisions, item 7; Migration Notes
  The plan says reverting Phase 4 alone restores hickory on macOS. Phase 5 then adds macOS tests that require the system resolver: `denied_daemon.rs` expects a request to `example.com` to fail while a hickory lookup in the same process succeeds.
- 🔵 **Architecture**: The behaviour change ships before the denied-daemon and transport teardown proofs
  **Location**: Phase 4 and Phase 5 ordering
  Phase 4 switches all six macOS clients, but the end-to-end proof that `localhost` works with the daemon denied (AC9) and that dropping `HttpTransport` is prompt (second half of AC4) arrives in Phase 5. Each phase is meant to merge alone, and every push to `main` runs the `prerelease` job in `.github/workflows/main.yml`.
- 🔵 **Architecture**: LookupFailure has macOS-only variants that Linux will report as dead code
  **Location**: Phase 3, sections 1 and 2; Phase 4, section 1
  The plan handles Linux dead code for the `Answer` enum only. `LookupFailure` lives in the cross-platform `answers.rs`, yet in the plan's code `LookupFailure::Unwatchable` is constructed only in the macOS-only `daemon.rs`.
- 🔵 **Architecture**: The defining check runs last, in a phase that has no pull request
  **Location**: Phase 7: Zoned-only network and closing checks
  Phase 7 changes no code, yet its evidence is to be attached to "the pull request". The plan does not say whether the phases are one pull request or several.
- 🔵 **Code Quality**: The lookup's own error reaches no user or log at any of the six clients
  **Location**: Decisions, item 4 (8 s bound) and Phase 3, Section 2: Gathering answers
  Decision 4 justifies the 8 s bound partly because otherwise 'the lookup's own error is lost', but the call sites lose it anyway. reqwest 0.13.5's `Display` prints only 'error sending request for url (...)' and never its source chain (`src/error.rs:257-305`). The launcher uses `error.to_string()` (`fetcher.rs:315`), the Linear uploader does the same (`upload.rs:165`), the Linear, Jira and Shortcut transports format `{error}` behind a hint about the proxy and certificate chain (e.g.
- 🔵 **Code Quality**: The dead-code plan covers `Answer` but not the platform-only `LookupFailure` variants
  **Location**: Phase 3, Section 1: Module layout, and Phase 4, Section 1: The policy
  Phase 4 says `Answer` is what triggers `dead_code` on Linux and gives only that enum an `expect`. `LookupFailure` lives in the cross-platform `answers.rs`, yet `Unwatchable` is constructed only in the macOS-only `daemon.rs`, as is any variant carrying the daemon's code unless a test builds it.
- 🔵 **Code Quality**: `Unwatchable` discards the operating system error behind it
  **Location**: Phase 3, Section 3: The binding
  Both uses of `LookupFailure::Unwatchable` are `map_err(|_| ...)`: one drops the registration error in `Daemon::ask`, the other drops the readiness error in `next_batch`. The rule against wrapping an `io::Error` is sound, because reqwest's `is_timeout()` searches the source chain, but it does not require losing the cause.
- 🔵 **Code Quality**: The 'sandbox unavailable' rule has no place in the helper API
  **Location**: Phase 1, Section 1: Helpers over the system's `dns-sd` tool, and Phase 5, Section 2: The denied daemon
  Phase 1 requires a test to skip when `sandbox-exec` cannot run at all, and to fail instead when `CI` is set. But `system_lookup_without_the_daemon` returns `SystemLookup`, whose four variants cannot express 'the sandbox did not start'.
- 🔵 **Test Coverage**: The Phase 1 check cannot tell a silent IPv6 family from an absent one
  **Location**: Phase 1, Sections 1 and 2: `SystemLookup` and `a_name_registered_with_an_ipv4_address_alone_gets_no_ipv6_answer`
  `SystemLookup::Answered(Vec<IpAddr>)` drops a negative when the other family has an address: the plan returns `NoSuchRecord` only 'with no address at all'. So `a_name_registered_with_an_ipv4_address_alone_gets_no_ipv6_answer` passes both when the daemon stays silent about IPv6 and when it says 'No Such Record'.
- 🔵 **Test Coverage**: The `broadcasthost` half has no margin between pass and fail
  **Location**: Phase 3, Section 4, test 18: `absent_names_and_families_are_reported_within_two_seconds`
  Test 18 checks that `broadcasthost` answers within 2 s and is meant to be red without `kDNSServiceFlagsReturnIntermediates`. Without the flag, the IPv4 address still arrives and `gather` returns it when `SECOND_FAMILY_GRACE` ends, which is also 2 s.
- 🔵 **Test Coverage**: The callback's translation of daemon answers has no direct test
  **Location**: Phase 3, Sections 3 and 4: The binding, and tests 8, 10 and 16 to 18
  Several rules in the binding's 'What each part must get right' table live only in the `daemon.rs` callback: keeping `sin6_scope_id`, treating a null address or an unexpected error code as a failure, and turning a removed address into `Withdrawn`. The tests for scope ids, withdrawals and errors (8, 9 and 10) feed ready-made `Answer` values through the scripted trait, so they never reach that code.
- 🔵 **Test Coverage**: A misspelt method ban can hide behind the type ban
  **Location**: Phase 6, Section 4: Fixtures
  The plan relies on the fixtures to catch a misspelt path that `allow-invalid = true` hides, but does not say what 'rejected' asserts. For `Client::builder()`, `Client::new()` and `ClientBuilder::new()`, both lints fire on the same expression; the page fetcher's `#[expect]` names both for that reason.
- 🔵 **Test Coverage**: The timing limits in AC5 and AC8 are not written into their tests
  **Location**: Phase 3, test 17 (AC5) and Phase 4, test 3 (AC8)
  AC5 requires the lookup to fail no earlier than the bound and at most 1 s after it, and AC8 requires the request to arrive no earlier than the grace period and at most 1 s after it. The plan's description of test 17 lists only `is_connect()` and `is_timeout()`, and `an_ipv4_only_local_name_is_reached_after_the_grace_period` has no description beyond its name.
- 🔵 **Test Coverage**: New wall-clock tests have no place in the nextest real-time group
  **Location**: Phases 1, 3, 4 and 5: tests that measure real time
  The plan adds several macOS tests with limits of about 1 s of real time: the false wake-up, the bound, the grace period, two teardown tests and the denied daemon. They run in `test:unit:cli` beside the whole workspace under coverage instrumentation.
- 🔵 **Test Coverage**: The Phase 1 deny check needs the internet without having to
  **Location**: Phase 1, Section 2: `denying_the_daemons_socket_refuses_a_lookup`
  The control half of `denying_the_daemons_socket_refuses_a_lookup` needs a real answer for `example.com`, so the test fails on any Mac without working external DNS. The work item requires `example.com` only for AC9 in Phase 5.
- 🔵 **Correctness**: The stated stop condition for `read_answers` never holds after the daemon goes away
  **Location**: Phase 3, Section 3: The binding (trap table, `read_answers`)
  The trap table says `read_answers` polls before every `DNSServiceProcessResult` and "stops when it reports no event", and that any reported event, including `POLLHUP`, means "read". Once the daemon has closed the socket, `poll` reports the hang-up every time, so that condition is never met.
- 🔵 **Correctness**: A withdrawal on one interface discards an address still valid on another
  **Location**: Phase 3, Section 2: Gathering answers (`Found`)
  `Found` keeps one copy of an address because the daemon can report the same one on two interfaces, and a withdrawal removes that address. `Answer::Withdrawn(SocketAddr)` carries no interface, so the sequence add on interface 1, add on interface 2, withdraw on interface 1 removes the only copy although interface 2 still offers it.
- 🔵 **Correctness**: `Answer` is probably not the only type left unconstructed on Linux
  **Location**: Phase 4, Section 1: The policy (the `dead_code` rule on Linux)
  Phase 4 removes the module-wide `expect(dead_code)` and adds a Linux-only one to `Answer` alone. Other items appear to be built only in `daemon.rs`, which Linux does not compile: `LookupFailure::Unwatchable`, the variant carrying the daemon's error code, and possibly a `Daemon` stand-in in `unsupported.rs` that is never constructed because starting always fails.
- 🔵 **Safety**: The read loop's only stated stop condition never occurs after the daemon goes away
  **Location**: Phase 3, Section 3: The binding (trap table, false wake-up and POLLHUP rows)
  The plan says `read_answers` polls before every `DNSServiceProcessResult`, treats any reported event as "read", and "stops when it reports no event". A closed socket reports `POLLHUP` on every poll, so that condition is never met once the daemon has gone.
- 🔵 **Safety**: Reverting Phase 4 alone leaves Phase 5's tests failing, which blocks the rollback
  **Location**: Decisions, item 7; Migration Notes
  The plan's rollback is to revert Phase 4 alone. That restores hickory at run time, but Phase 5's `denied_daemon` test requires a request to `example.com` to fail when the daemon is denied, while its own step 2 shows hickory resolving that name there.
- 🔵 **Safety**: The switch is published to prerelease users before its hard cases are proven
  **Location**: Implementation Approach; Phase 4 and Phase 5
  Each phase "merges alone", and every push to `main` that passes CI runs the `prerelease` job with no reviewer (`main.yml:1099-1121`). Phase 4 switches all six clients, but the scholarly transport's teardown and the denied-daemon behaviour are proven only in Phase 5, which expects it may need production fixes.
- 🔵 **Safety**: A failed registration or a killed sandbox test can leave dns-sd processes running
  **Location**: Phase 1, Section 1: Helpers over the system's dns-sd tool; Phase 5, Section 2
  `RegisteredHost::at` starts `dns-sd -P` children, waits for the name, and panics after 10 s; cleanup is in `RegisteredHost`'s `Drop`. If the children are still local variables when it panics, no `RegisteredHost` exists to drop, and dropping a `std::process::Child` does not kill it.
- 🔵 **Safety**: Tests of blocking FFI have no backstop when their own limit fails
  **Location**: Current State Analysis; Implementation Approach, rules for every phase
  The plan notes that nextest has no kill timeout and that a hung test hangs the lane, then relies on each test limiting its own waits. `cli/.config/nextest.toml` sets no `slow-timeout`, and the `test-unit` job sets no job-level `timeout-minutes`.
- 🔵 **Safety**: Q3 asks the user to accept a hang without saying how long it lasts
  **Location**: Decisions, Pending the user's decision: Q3
  The Q3 row says that starting a lookup, and reading the rest of a message that has begun, are synchronous, but gives no duration. In Apple's published source the wait for the start's reply is limited to 60 s (`dnssd_clientstub.c:143`, `1156`), while the read of a partly received message has no limit (`1358`).
- 🔵 **Compatibility**: The resolver is only ever exercised on macOS 26 and arm64
  **Location**: Phase 3: The system resolver, built but not installed; Phase 4: Success Criteria
  All probe evidence comes from macOS 26.3, and CI's `macos-latest` is macOS 26 on arm64. The release also ships `x86_64-apple-darwin`, for which AC16 proves linking only, and I found no minimum macOS version in the README, CONTRIBUTING or docs-site.
- 🔵 **Compatibility**: Names under `.local` served by ordinary DNS may stop resolving, and the changelog does not mention it
  **Location**: Phase 4, Section 3: Documentation (CHANGELOG.md)
  The planned changelog entry names one behaviour change, partial host names of several labels. There may be a second.
- 🔵 **Compatibility**: `Answer` is not the only type with unused variants on Linux
  **Location**: Phase 3, Section 1: Module layout; Phase 4, Section 1: The policy
  The plan says the Linux `dead_code` lint needs handling for `Answer` alone. `LookupFailure` is also shared by every target, but its `Unwatchable` variant is constructed only in the macOS-only `daemon.rs`, and so is the variant that carries the daemon's error code.
- 🔵 **Standards**: tasks/lint/__init__.py is missing from the new task's file list
  **Location**: Phase 6, Section 2: The lane
  The plan lists the files for `lint:http-clients:check` as the new `tasks/lint/http_clients.py`, `tasks/lint/cli.py`, `tasks/lint/server.py`, `tasks/__init__.py`, `mise.toml` and `tasks/README.md`. Every lint module is also imported and listed in `__all__` in `tasks/lint/__init__.py`, which `tasks/__init__.py` relies on when it calls `Collection.from_module(lint.<module>)`.
- 🔵 **Standards**: Statements that cli lint is one clippy pass plus seven Python guards become untrue
  **Location**: Phase 6, Section 2: The lane
  The plan names `tasks/README.md` and `mise.toml` as changed files but not which existing statements change. The README says `cli:check` runs "**one workspace-wide** `cargo clippy --workspace` pass" and folds "seven Python guards".
- 🔵 **Standards**: test:integration:deny starts compiling, but its recorded descriptions say it does not
  **Location**: Phase 6, Section 4: Fixtures
  The new fixtures run real clippy over real reqwest inside `test:integration:deny`, and the plan's only stated change to that lane is a dependency on `deps:install:rust-components`. Three places describe the lane as non-compiling: `.github/workflows/main.yml` (the `test-integration` cache comment says it "only reads cli metadata (no build)"), the `mise.toml` description and task docstring ("cargo-deny native-tls/OpenSSL ban regression (offline fixtures)"), and its reason in `_LANES_NEEDING_NO_DEV_BUILD` in `tests/unit/tasks/test_mise.py` ("cargo-deny over offline fixtures").
- 🔵 **Standards**: The change is not the repository's first hand-written unsafe code
  **Location**: Decisions, Made in this plan, item 7
  Decision 7 justifies the phase order by calling the binding "the repository's first hand-written `unsafe`". Hand-written `unsafe` blocks already exist, for example in `cli/config-adapters/src/command_runner/interrupts.rs`, `cli/design-adapters/src/process.rs` and `cli/launcher/src/launch/outbound/resolve/ownership/accounts.rs`.
- 🔵 **Standards**: New network and sandbox-exec needs of the unit lane are not recorded as prerequisites
  **Location**: Phase 1, Section 2 and Phase 5, Section 2
  The Phase 1 and Phase 5 tests look up `example.com` for real and run `sandbox-exec`, both inside `test:unit:cli` on macOS. The plan says the Phase 5 test needs the network but does not update `tasks/README.md`, whose "System prerequisites" section is where lanes record needs that mise does not provision, including the lane that must download over the network.

#### Suggestions

- 🔵 **Architecture**: The guard depends only on Phase 2 and could land earlier
  **Location**: Phase 6: A guard keeps new clients on the policy
  The clippy guard needs only the policy crate and the six moved clients, all delivered in Phase 2. The plan places it after Phases 3 to 5, and Phase 3 may wait on the runner checks or on a user decision.
- 🔵 **Code Quality**: The one line that switches the lookup is not shown
  **Location**: Phase 4, Section 1: The policy
  Phase 4 shows `HostLookup::for_this_target()` and `installed_on`, but not the change to `Client::builder()` that joins them. The work item depends on that link: the builder must be driven only by the named value, so that a test of the value is also a test of the behaviour.
- 🔵 **Test Coverage**: `HttpTransport` gives the teardown test no way to call `no_proxy()`
  **Location**: Phase 5, Section 1: `dropping_the_transport_abandons_its_lookup`
  The plan's rule is that tests call `no_proxy()` unless a proxy is the subject. `HttpTransport::new` takes only a duration and builds its own client, so the Phase 5 teardown test cannot follow it.
- 🔵 **Correctness**: The doc-comment restriction contradicts the scan's exclusion of the policy crate
  **Location**: Phase 2, Sections 1 and 2: The crate, and the trust-roots guard
  Section 1 says a doc comment in `http-client` must not contain the text `Client::builder()` because the trust-roots scan reads comments. Section 2 excludes `cli/http-client/src` from that scan.
- 🔵 **Safety**: Forgetting the throwaway jj workspace can leave its commits in the shared repository
  **Location**: Phase 6, Section 5: Evidence
  The evidence steps edit files in throwaway jj workspaces and end with "Forget the workspace". jj snapshots working-copy edits into a commit in the shared repository, and forgetting a workspace does not abandon a commit that has changes. Step 1 leaves the copied `cli/clippy.toml` in place, so its commit is not empty.
- 🔵 **Compatibility**: The workspace's tokio requirement allows versions without the constructor the binding needs
  **Location**: Phase 3, Section 1: Module layout (Dependencies)
  The binding calls `AsyncFd::register_with_interest`, which tokio's changelog lists as added in 1.53.3 (and in the 1.51.6 maintenance release). The workspace declares `tokio = { version = "1" }`, and the plan does not raise it.
- 🔵 **Standards**: The README's list of pinned crates that expose third-party types needs http-client
  **Location**: Phase 2, Section 1: The crate
  The pinned `http-client` snapshot will name reqwest types through `builder()`, `From` and `Deref`. `tasks/README.md` prefers removing such exposure to accepting it, and says "Two crates make this live", naming `document` and `adf` with the reason for each.

### Strengths

- ✅ The crate role is right. broken_rules in tasks/lint/crate_dependencies.py lets adapters (linear-client, jira-client, shortcut-client, research-adapters) and the launcher depend on a technical library, and http-client itself needs no workspace crate as a normal dependency.
- ✅ The registration list covers everything in the tasks/README.md library-crate checklist, including the command-runner alternation at cli/pup.ron:646. It also extends the nine existing reqwest denials (count confirmed) and provider_isolation.rs, so the new crate does not become a way around the transport boundaries.
- ✅ `gather` works over an `Answers` trait, so waiting, ordering, withdrawal and failure rules can be tested in isolation with scripted answers and paused time on every target.
- ✅ `#![deny(unsafe_code)]` with one `#[allow]` on `mod daemon`, plus `undocumented_unsafe_blocks`, makes the compiler and clippy enforce the 'one module' rule instead of relying on review.
- ✅ The acceptance-criteria table gives each of the 18 criteria a phase. AC13, which no runner can verify, is an explicit, owned manual step and is not waived.
- ✅ Red baselines are specific edits (`no_hickory_dns()`, an inverted predicate, removing the `localhost` rule, dropping the intermediates flag), so tests written after the behaviour exists are still shown to fail.
- ✅ The gather loop terminates and keeps its invariants. `give_up` only ever moves earlier, the grace period cannot outlast the bound, and a failure after an address has been found still returns that address. `timeout_at` polls the answers before the deadline.
- ✅ The AsyncFd design matches tokio 1.53.3. `Drop` deregisters before it drops the owned `Query`, every safe constructor is deprecated, and `clear_ready` clears only readiness that predates the guard, so data arriving during the drain is not lost.
- ✅ The drop order holds by construction. tokio's AsyncFd deregisters in take_inner before it drops the owned Query (async_fd.rs:304-311 and 978-982), and a failed registration returns the Query inside the error, so it is still deallocated.
- ✅ Polling with a zero timeout before each DNSServiceProcessResult is the right guard. Apple's read_all uses a blocking recv, which neither the lookup bound nor a client drop could interrupt.
- ✅ The lookup choice is keyed on `target_os = "macos"`, so both musl triples take the same branch as the Linux build that CI tests. reqwest's hickory-dns feature stays enabled, as the launcher feature-graph test requires.
- ✅ The AC16 link step has a good basis. A cached ziglang `libSystem.tbd` exports `DNSServiceGetAddrInfo`, `DNSServiceRefSockFD`, `DNSServiceProcessResult` and `DNSServiceRefDeallocate`, and lists x86_64-macos and arm64e-macos targets.
- ✅ The Phase 2 checklist covers every item of tasks/README.md's "Registering a library crate": membership and lockfile through `cargo metadata`, inherited fields and `[lints]`, the role and its `_EXPECTED_DECLARATIONS` row, a pup rule, the command-runner alternation, a probe pair and a public-API classification. `deny:check` is in the phase's success criteria.
- ✅ It goes beyond the checklist where the code needs it. It denies `^http_client(::|$)` beside each `^reqwest(::|$)` entry (there are nine, as the plan says) and extends `PERMITTED_HTTP_CRATES` in cli/work-cli/tests/provider_isolation.rs.

### Recommended Changes

All were made in the plan after this pass.

1. **End the drain at the first read error** (addresses: the read loop findings)
   State both exits and test a socket that closes under a waiting lookup.
2. **Give `LookupFailure` variants every target constructs** (addresses: the
   dead-code findings) and keep the cause as text.
3. **Merge Phases 4 and 5 together, and roll them back together** (addresses:
   the rollback and shipping-order findings).
4. **Count address reports, so a withdrawal removes one** (addresses: the
   withdrawal finding).
5. **Test the callback directly, and state every timing limit** (addresses: the
   test coverage findings), and put real-time tests in the `real-time` group
   with a 60 s backstop.
6. **Assert the lint and path in each guard fixture** (addresses: the misspelt
   ban finding).
7. **Log a failed lookup with its cause** (addresses: the lost error finding).
8. **Complete the registration and documentation lists** (addresses: the
   standards findings), and record the `.local` change in the changelog.

## Per-Lens Results

### Architecture

**Summary**: The structure is sound. A technical-library crate holding the lookup policy satisfies ADR-0069 and the crate-dependency lint for all five consumers, and the FFI sits behind a narrow, platform-neutral port. The weaknesses are in the phase boundaries: the rollback claim stops holding once Phase 5 merges, the behaviour change ships before its hardest failure modes are proven, and the unused-code handling misses one type that Linux CI will reject. None needs a redesign.

**Strengths**:

- The crate role is right. broken_rules in tasks/lint/crate_dependencies.py lets adapters (linear-client, jira-client, shortcut-client, research-adapters) and the launcher depend on a technical library, and http-client itself needs no workspace crate as a normal dependency.
- The registration list covers everything in the tasks/README.md library-crate checklist, including the command-runner alternation at cli/pup.ron:646. It also extends the nine existing reqwest denials (count confirmed) and provider_isolation.rs, so the new crate does not become a way around the transport boundaries.
- The Answers trait separates the waiting and ordering rules from the dns_sd binding, so the core logic can be tested with scripted answers and paused time on every target.
- Lookup choice is one named value with one match, and both async and blocking builders come from one place. In reqwest 0.13.5 a custom dns_resolver replaces the hickory resolver (async_impl/client.rs:427-436), so the switch is a single wiring point.
- Moving the clients before changing behaviour, and building the unsafe code before installing it, keeps each review focused. Phase 1 tests the runner assumptions before the later tests depend on them, with a stated response to each failure.
- The 8 s lookup bound fits the callers' deadlines: 30 s per request for the trackers and scholarly sources, 60 s for uploads and 10 s to connect in the launcher. On the launcher's 3 s help path the shorter limit cancels the lookup, as the work item records.

**Findings**:

- 🔵 **Reverting Phase 4 alone stops working once Phase 5 has merged** (minor, confidence high)
  **Location**: Decisions, item 7; Migration Notes

  The plan says reverting Phase 4 alone restores hickory on macOS. Phase 5 then adds macOS tests that require the system resolver: `denied_daemon.rs` expects a request to `example.com` to fail while a hickory lookup in the same process succeeds. With Phase 4 reverted the clients use hickory, so that request resolves and the test fails.

  **Impact**: The documented rollback would leave the `macos-latest` unit-test leg red, and the prerelease job needs that leg, so the rollback could not ship as described.

  **Suggestion**: State the rollback as reverting Phase 5 and then Phase 4, in both Decisions item 7 and Migration Notes. Merging the two phases would also make it a single revert.

- 🔵 **The behaviour change ships before the denied-daemon and transport teardown proofs** (minor, confidence high)
  **Location**: Phase 4 and Phase 5 ordering

  Phase 4 switches all six macOS clients, but the end-to-end proof that `localhost` works with the daemon denied (AC9) and that dropping `HttpTransport` is prompt (second half of AC4) arrives in Phase 5. Each phase is meant to merge alone, and every push to `main` runs the `prerelease` job in `.github/workflows/main.yml`.

  **Impact**: If the phases are separate pull requests, prerelease users get the new resolver before its main failure modes are proven, and Phase 5 expects it may need to fix production code.

  **Suggestion**: Fold Phase 5 into Phase 4, or require the two to merge together. If the gap is acceptable, record it as a deliberate tradeoff.

- 🔵 **LookupFailure has macOS-only variants that Linux will report as dead code** (minor, confidence high)
  **Location**: Phase 3, sections 1 and 2; Phase 4, section 1

  The plan handles Linux dead code for the `Answer` enum only. `LookupFailure` lives in the cross-platform `answers.rs`, yet in the plan's code `LookupFailure::Unwatchable` is constructed only in the macOS-only `daemon.rs`. The variant carrying the daemon's code has the same problem in non-test builds, and a variant used only by `unsupported.rs` would have it on macOS.

  **Impact**: Warnings are denied, so once Phase 4 removes the module-level `expect(dead_code)`, `check-cli` fails on Ubuntu. Phase 3 can fail too, because that `expect` is off in test builds and no listed Linux test constructs `Unwatchable`. A Mac run does not show the Linux failures.

  **Suggestion**: Keep platform detail out of the shared type, for example with one start-or-read failure variant that both `daemon.rs` and `unsupported.rs` construct. Otherwise, extend the Phase 4 `cfg_attr` instruction to `LookupFailure` and cover the test build in Phase 3.

- 🔵 **The defining check runs last, in a phase that has no pull request** (minor, confidence medium)
  **Location**: Phase 7: Zoned-only network and closing checks

  Phase 7 changes no code, yet its evidence is to be attached to "the pull request". The plan does not say whether the phases are one pull request or several. The zoned-only network run (AC13), the defect this work exists to fix, is also scheduled last although it needs nothing after Phase 4.

  **Impact**: With one pull request per phase, the evidence has no home, and a failed AC13 would be found only after the resolver, its tests and the guard have merged.

  **Suggestion**: State the pull request structure. Make the AC13 steps runnable from the Phase 4 branch and name where the evidence goes. Run the `dscacheutil` check, which the work item already allows early, before Phase 3 if a suitable network is available.

- 🔵 **The guard depends only on Phase 2 and could land earlier** (suggestion, confidence high)
  **Location**: Phase 6: A guard keeps new clients on the policy

  The clippy guard needs only the policy crate and the six moved clients, all delivered in Phase 2. The plan places it after Phases 3 to 5, and Phase 3 may wait on the runner checks or on a user decision.

  **Impact**: Until Phase 6 merges, a new client can bypass the policy without any check failing, and that window grows if Phase 3 is blocked.

  **Suggestion**: Record that Phase 6 depends only on Phase 2, so it can run in parallel or move forward. The work item's order is only a suggestion.

### Code Quality

**Summary**: The design is maintainable: one policy crate, one `match` that decides the lookup, `unsafe` confined to a single module by the compiler, and answer-gathering rules written as a small FFI-free function. I found nothing that would lead an implementer to a wrong or unsafe result. The weaknesses are in diagnosability (the new failure type's text reaches no user or log) and in a few places where the plan's stated detail is incomplete. I read the code and library sources but ran no build or lint.

**Strengths**:

- `gather` works over an `Answers` trait, so waiting, ordering, withdrawal and failure rules can be tested in isolation with scripted answers and paused time on every target.
- `#![deny(unsafe_code)]` with one `#[allow]` on `mod daemon`, plus `undocumented_unsafe_blocks`, makes the compiler and clippy enforce the 'one module' rule instead of relying on review.
- `AsyncFd` owns a `Query` whose `Drop` frees the service, so the required teardown order follows from ownership. In tokio 1.53.3, `register_with_interest` also returns the owned value in its error, so a failed registration still frees the service.
- The newtype with no `Default` turns a gap in the lint into a compile error. The blocking builder derives from the async one, so there is one wiring for both kinds.
- The phases separate the call-site move, the unused resolver and the behaviour switch. Reverting Phase 4 alone restores hickory, and `expect(dead_code)` cannot outlive its reason.

**Findings**:

- 🔵 **The lookup's own error reaches no user or log at any of the six clients** (minor, confidence high)
  **Location**: Decisions, item 4 (8 s bound) and Phase 3, Section 2: Gathering answers

  Decision 4 justifies the 8 s bound partly because otherwise 'the lookup's own error is lost', but the call sites lose it anyway. reqwest 0.13.5's `Display` prints only 'error sending request for url (...)' and never its source chain (`src/error.rs:257-305`). The launcher uses `error.to_string()` (`fetcher.rs:315`), the Linear uploader does the same (`upload.rs:165`), the Linear, Jira and Shortcut transports format `{error}` behind a hint about the proxy and certificate chain (e.g. `linear-client/src/transport.rs:357-368`), and `HttpTransport` discards the error (`research-adapters/src/transport.rs:94`). The plan adds no logging in the resolver.

  **Impact**: A denied daemon, an absent name and a lookup that hit its bound all look the same to the user, and the tracker message points at certificates. The daemon's error code that `LookupFailure` carries cannot be seen in production.

  **Suggestion**: Emit one `tracing` event with the `LookupFailure` where `system_resolver.rs` returns a failure; `tracing` is already a workspace dependency and the tracker clients use it. Also correct the reason in decision 4: the bound gives a distinct failure kind, not a visible message.

- 🔵 **The dead-code plan covers `Answer` but not the platform-only `LookupFailure` variants** (minor, confidence medium)
  **Location**: Phase 3, Section 1: Module layout, and Phase 4, Section 1: The policy

  Phase 4 says `Answer` is what triggers `dead_code` on Linux and gives only that enum an `expect`. `LookupFailure` lives in the cross-platform `answers.rs`, yet `Unwatchable` is constructed only in the macOS-only `daemon.rs`, as is any variant carrying the daemon's code unless a test builds it. In the other direction, a variant used only by `unsupported.rs` is never constructed on macOS. Phase 3's module-level `expect` applies only under `not(test)`, so the `--all-targets` lint can already meet these variants in the test build. I inferred this from the plan's snippets and did not compile it.

  **Impact**: With `warnings = "deny"`, `check-cli` would fail on Ubuntu for code that passes on the author's Mac, and the likely response is a series of per-variant `cfg_attr` suppressions.

  **Suggestion**: Shape `LookupFailure` so every variant is constructed on every target. For example, use one variant for 'the lookup could not be made' carrying a code or reason, which `daemon.rs`, `unsupported.rs` and test 10 all construct. Otherwise, list the affected variants beside `Answer` in Phase 4.

- 🔵 **`Unwatchable` discards the operating system error behind it** (minor, confidence high)
  **Location**: Phase 3, Section 3: The binding

  Both uses of `LookupFailure::Unwatchable` are `map_err(|_| ...)`: one drops the registration error in `Daemon::ask`, the other drops the readiness error in `next_batch`. The rule against wrapping an `io::Error` is sound, because reqwest's `is_timeout()` searches the source chain, but it does not require losing the cause. The variant also merges two different failures.

  **Impact**: Running out of file descriptors, a missing reactor and a runtime shutting down all give the same message, so a rare field failure in the repository's first FFI code could not be traced.

  **Suggestion**: Keep the cause as plain data, for example the `raw_os_error()` code or the error's text, and print it in `Display` without exposing it through `source()`. Test 15, which walks the source chain, then still passes.

- 🔵 **The 'sandbox unavailable' rule has no place in the helper API** (minor, confidence high)
  **Location**: Phase 1, Section 1: Helpers over the system's `dns-sd` tool, and Phase 5, Section 2: The denied daemon

  Phase 1 requires a test to skip when `sandbox-exec` cannot run at all, and to fail instead when `CI` is set. But `system_lookup_without_the_daemon` returns `SystemLookup`, whose four variants cannot express 'the sandbox did not start'. Phase 5 needs the same rule for a different command, its own test binary, and refers to it only as 'the same rule as Phase 1'.

  **Impact**: The implementer must either misreport a sandbox failure as a lookup result or write the control check and the `CI` decision twice, where the copies can drift.

  **Suggestion**: Add one helper to `system_dns.rs` that both phases use, such as a function that returns a `sandbox-exec` command under `DAEMON_DENIED_PROFILE`, or a reason to skip, and that panics when `CI` is set. Build `system_lookup_without_the_daemon` on it.

- 🔵 **The one line that switches the lookup is not shown** (suggestion, confidence high)
  **Location**: Phase 4, Section 1: The policy

  Phase 4 shows `HostLookup::for_this_target()` and `installed_on`, but not the change to `Client::builder()` that joins them. The work item depends on that link: the builder must be driven only by the named value, so that a test of the value is also a test of the behaviour.

  **Impact**: An implementer could add a second `cfg!` in `builder()`, and `the_lookup_matches_the_ci_runner` would then check a value that nothing uses. The `.local` test would catch a wrong result on macOS, but not the duplicated decision.

  **Suggestion**: Show the body: `HostLookup::for_this_target().installed_on(reqwest::ClientBuilder::new())`, and state that it is the only caller of `installed_on`.

### Test Coverage

**Summary**: Every acceptance criterion maps to a named test or step in a sensible phase, and nearly every test has a concrete red baseline. The pure answer-gathering logic is well covered on every target with paused time. The gaps are narrower: two real-daemon tests cannot go red for the reason they state or do so with no margin, some guard fixtures can pass with a broken ban entry, and the callback that translates the daemon's answers is the least-tested new code. I found nothing critical or major.

**Strengths**:

- The acceptance-criteria table gives each of the 18 criteria a phase. AC13, which no runner can verify, is an explicit, owned manual step and is not waived.
- Red baselines are specific edits (`no_hickory_dns()`, an inverted predicate, removing the `localhost` rule, dropping the intermediates flag), so tests written after the behaviour exists are still shown to fail.
- Completion, ordering, grace, withdrawal and error rules sit behind a scripted `Answers` trait with paused time, so they are deterministic and run on both Linux and macOS.
- Phase 1 tests the runner's assumptions in the real CI lane before anything depends on them, and says what to do for each failure it anticipates.
- The denied-daemon test carries its own controls (a refused direct lookup and a working hickory lookup in the same process), so it cannot pass because the network is down.
- The trust-roots scan changes from 'at least six' to an exact file set in the same commit as the first client move, which closes a real hole in the existing guard.

**Findings**:

- 🔵 **The Phase 1 check cannot tell a silent IPv6 family from an absent one** (minor, confidence high)
  **Location**: Phase 1, Sections 1 and 2: `SystemLookup` and `a_name_registered_with_an_ipv4_address_alone_gets_no_ipv6_answer`

  `SystemLookup::Answered(Vec<IpAddr>)` drops a negative when the other family has an address: the plan returns `NoSuchRecord` only 'with no address at all'. So `a_name_registered_with_an_ipv4_address_alone_gets_no_ipv6_answer` passes both when the daemon stays silent about IPv6 and when it says 'No Such Record'. AC8 (reached no earlier than the grace period) depends on the silent case, and the 'If a check fails on the runner' table has no row for it.

  **Impact**: If `macos-latest` sends a negative, Phase 1 passes and the AC8 test first fails in Phase 4, after two more phases have merged. That is the late surprise Phase 1 exists to prevent.

  **Suggestion**: Have the helper report each family separately (addresses, no such record, or silent) and assert that IPv6 is silent. Add a table row for a runner that answers with a negative, saying AC8 then needs another name or a decision from the user.

- 🔵 **The `broadcasthost` half has no margin between pass and fail** (minor, confidence high)
  **Location**: Phase 3, Section 4, test 18: `absent_names_and_families_are_reported_within_two_seconds`

  Test 18 checks that `broadcasthost` answers within 2 s and is meant to be red without `kDNSServiceFlagsReturnIntermediates`. Without the flag, the IPv4 address still arrives and `gather` returns it when `SECOND_FAMILY_GRACE` ends, which is also 2 s. The broken case therefore finishes only milliseconds past the limit. The `.invalid` name shares the test and fails first, so the red run may never show the `broadcasthost` half failing.

  **Impact**: The one-family half of AC6 barely detects a lost flag, and any later cut to the grace period makes it pass without the flag.

  **Suggestion**: Split it into two tests. Limit `broadcasthost` to well under the grace period, for example 1 s (the planning probe took 3 ms), which still satisfies the criterion's 2 s. Record a red run for each.

- 🔵 **The callback's translation of daemon answers has no direct test** (minor, confidence high)
  **Location**: Phase 3, Sections 3 and 4: The binding, and tests 8, 10 and 16 to 18

  Several rules in the binding's 'What each part must get right' table live only in the `daemon.rs` callback: keeping `sin6_scope_id`, treating a null address or an unexpected error code as a failure, and turning a removed address into `Withdrawn`. The tests for scope ids, withdrawals and errors (8, 9 and 10) feed ready-made `Answer` values through the scripted trait, so they never reach that code. The real-daemon tests use loopback, absent or silent names.

  **Impact**: Dropping the scope id while copying the address, or ignoring the add/remove flag, would fail no test. This is the repository's first hand-written `unsafe`, and losing a scope id is the kind of defect this work item exists to fix.

  **Suggestion**: Add macOS unit tests in `daemon.rs` that call the callback directly with an `Inbox` and a constructed `sockaddr_in6` or `sockaddr_in`. Cover a scoped link-local address, a removal, a 'no such record' per family, a null address and an unexpected error code. None needs the daemon.

- 🔵 **A misspelt method ban can hide behind the type ban** (minor, confidence high)
  **Location**: Phase 6, Section 4: Fixtures

  The plan relies on the fixtures to catch a misspelt path that `allow-invalid = true` hides, but does not say what 'rejected' asserts. For `Client::builder()`, `Client::new()` and `ClientBuilder::new()`, both lints fire on the same expression; the page fetcher's `#[expect]` names both for that reason. A fixture that checks only for a non-zero exit still passes if the method entry is wrong. `test_every_ban_has_a_rejected_fixture` compares path lists, so it would not notice either.

  **Impact**: Method entries, especially the `reqwest::blocking` ones, could be dead while the suite reports them as covered.

  **Suggestion**: Run clippy with `--message-format=json` and have each rejected case assert the lint name and the banned path in the diagnostic. Build the 'exercised' set in `test_every_ban_has_a_rejected_fixture` from the paths clippy reported, not from a hand-kept list.

- 🔵 **The timing limits in AC5 and AC8 are not written into their tests** (minor, confidence high)
  **Location**: Phase 3, test 17 (AC5) and Phase 4, test 3 (AC8)

  AC5 requires the lookup to fail no earlier than the bound and at most 1 s after it, and AC8 requires the request to arrive no earlier than the grace period and at most 1 s after it. The plan's description of test 17 lists only `is_connect()` and `is_timeout()`, and `an_ipv4_only_local_name_is_reached_after_the_grace_period` has no description beyond its name. The AC8 test is in `cli/http-client/tests/`, where the private `SECOND_FAMILY_GRACE` constant is out of reach.

  **Impact**: An implementer following the plan could write tests that miss the lower limits, so an immediate failure would satisfy the AC5 test and a skipped grace period the AC8 test.

  **Suggestion**: State both limits in each test's description. Either put the AC8 test inside the crate so it can use the constant, or say that it repeats the 2 s value deliberately. Mark the AC8 limits as pending Q4.

- 🔵 **New wall-clock tests have no place in the nextest real-time group** (minor, confidence medium)
  **Location**: Phases 1, 3, 4 and 5: tests that measure real time

  The plan adds several macOS tests with limits of about 1 s of real time: the false wake-up, the bound, the grace period, two teardown tests and the denied daemon. They run in `test:unit:cli` beside the whole workspace under coverage instrumentation. `cli/.config/nextest.toml` already has a `real-time` group limited to two threads, because earlier timing tests had to be shielded from contention, but the plan does not mention that file. nextest also has no kill timeout here, as the plan notes.

  **Impact**: A busy `macos-latest` runner could push a healthy test past its limit, and the resulting flake would look like a resolver fault.

  **Suggestion**: Add these tests to the `real-time` group in the phase that introduces each one. Do not add retries, which would hide an intermittent hang.

- 🔵 **The Phase 1 deny check needs the internet without having to** (minor, confidence high)
  **Location**: Phase 1, Section 2: `denying_the_daemons_socket_refuses_a_lookup`

  The control half of `denying_the_daemons_socket_refuses_a_lookup` needs a real answer for `example.com`, so the test fails on any Mac without working external DNS. The work item requires `example.com` only for AC9 in Phase 5. The daemon also answers `localhost` and `broadcasthost` from the machine itself, and only while its socket is reachable.

  **Impact**: The unit lane, and so the bare `mise run`, gains a second test that fails offline, and a DNS outage on the runner could be mistaken for a failed sandbox check.

  **Suggestion**: Use `broadcasthost` or `localhost` for both halves of the Phase 1 test, and keep `example.com` for the Phase 5 test, where the criterion names it.

- 🔵 **`HttpTransport` gives the teardown test no way to call `no_proxy()`** (suggestion, confidence medium)
  **Location**: Phase 5, Section 1: `dropping_the_transport_abandons_its_lookup`

  The plan's rule is that tests call `no_proxy()` unless a proxy is the subject. `HttpTransport::new` takes only a duration and builds its own client, so the Phase 5 teardown test cannot follow it. With `HTTP_PROXY` set, the `.local` name would go to the proxy and never be looked up.

  **Impact**: On a machine or in a sandbox with a proxy configured, the test fails for a reason unrelated to teardown.

  **Suggestion**: Clear the proxy variables, or set `NO_PROXY`, in the test process before building the transport. Keep it the only test in its binary, as `cli/research-adapters/tests/page_transport_proxy.rs` does.

### Correctness

**Summary**: The core logic is sound. I traced the gather loop, the AsyncFd ownership and readiness order, the Send argument, the error classification and the guard's coverage against tokio 1.53.3, reqwest 0.13.5 and Apple's published client stub, and found no critical or major defect. This was a read-only review: I compiled and ran nothing. The findings are gaps in the plan's written rules: a drain-loop stop condition that never holds once the daemon has gone, an address withdrawn on one interface but still valid on another, an incomplete account of Linux dead code, and a stale note about the trust-roots scan.

**Strengths**:

- The gather loop terminates and keeps its invariants. `give_up` only ever moves earlier, the grace period cannot outlast the bound, and a failure after an address has been found still returns that address. `timeout_at` polls the answers before the deadline.
- The AsyncFd design matches tokio 1.53.3. `Drop` deregisters before it drops the owned `Query`, every safe constructor is deprecated, and `clear_ready` clears only readiness that predates the guard, so data arriving during the drain is not lost.
- Keeping the socket blocking and polling before each read is right. In Apple's stub, EWOULDBLOCK is tolerated only at the message header; in the message body it is reported as ServiceNotRunning and disables the reference.
- Keeping `io::Error` out of `LookupFailure` is necessary. reqwest's `is_timeout()` walks the source chain and matches any `io::Error` of kind `TimedOut`, and the tracker clients test `is_timeout()` before `is_connect()` when wording a failure.
- The guard covers the DNS-affecting builder methods I found in reqwest 0.13.5, in both the async and blocking builders. `--keep-going` can report all six files in the pre-change run, because neither the launcher nor research-adapters depends on a tracker client crate that would fail first.

**Findings**:

- 🔵 **The stated stop condition for `read_answers` never holds after the daemon goes away** (minor, confidence high)
  **Location**: Phase 3, Section 3: The binding (trap table, `read_answers`)

  The trap table says `read_answers` polls before every `DNSServiceProcessResult` and "stops when it reports no event", and that any reported event, including `POLLHUP`, means "read". Once the daemon has closed the socket, `poll` reports the hang-up every time, so that condition is never met. After the first failure Apple's stub clears `ProcessReply` (`dnssd_clientstub.c:1320`). Later calls return `kDNSServiceErr_BadReference`, and after 1000 of them each call also sleeps for 1 s (`:1296-1302`). The next table row says the error fails the lookup at once, which implies an exit on error, but the loop rule does not say so.

  **Impact**: Implemented literally, a daemon that exits during a lookup spins the runtime thread forever. Neither the lookup bound nor dropping the client could interrupt it, and none of the listed tests would catch it, because none makes the daemon disappear in mid-lookup.

  **Suggestion**: State both exits: `read_answers` stops when `poll` reports no event, or as soon as `DNSServiceProcessResult` returns an error, which it records in the inbox. Never call `DNSServiceProcessResult` again on that service.

- 🔵 **A withdrawal on one interface discards an address still valid on another** (minor, confidence medium)
  **Location**: Phase 3, Section 2: Gathering answers (`Found`)

  `Found` keeps one copy of an address because the daemon can report the same one on two interfaces, and a withdrawal removes that address. `Answer::Withdrawn(SocketAddr)` carries no interface, so the sequence add on interface 1, add on interface 2, withdraw on interface 1 removes the only copy although interface 2 still offers it. Only link-local IPv6 addresses avoid this, because their scope id differs per interface.

  **Impact**: The lookup can drop a reachable address. If it was the only one, the family counts as unanswered again while the wait stays shortened to the grace period, so the lookup can fail about 2 s in. It needs a multi-homed Mac and a withdrawal within the short lookup window, so it is rare.

  **Suggestion**: Either record each address with the callback's interface index and remove duplicates only in `into_addresses`, or count the reports per address and remove it when the count reaches zero. Add the add/add/withdraw case to test 9 or 11.

- 🔵 **`Answer` is probably not the only type left unconstructed on Linux** (minor, confidence medium)
  **Location**: Phase 4, Section 1: The policy (the `dead_code` rule on Linux)

  Phase 4 removes the module-wide `expect(dead_code)` and adds a Linux-only one to `Answer` alone. Other items appear to be built only in `daemon.rs`, which Linux does not compile: `LookupFailure::Unwatchable`, the variant carrying the daemon's error code, and possibly a `Daemon` stand-in in `unsupported.rs` that is never constructed because starting always fails. In the other direction, a failure variant built only by `unsupported.rs` would be dead on macOS. The Phase 3 attribute is also absent under `cfg(test)`, so a variant that no test constructs would be reported in the Linux test build as early as Phase 3.

  **Impact**: The workspace denies warnings, so each case fails the build or `check-cli`. The failure is loud, but Linux-only cases would first appear in CI after a green `mise run` on a Mac.

  **Suggestion**: Say that every item constructed only by one target's module needs the same treatment, naming `LookupFailure`'s variants. Prefer shapes that avoid the lint: an uninhabited `enum Daemon {}` in `unsupported.rs`, and one start-failure variant used by both targets. Check a Linux build in Phase 3 as well as Phase 4.

- 🔵 **The doc-comment restriction contradicts the scan's exclusion of the policy crate** (suggestion, confidence high)
  **Location**: Phase 2, Sections 1 and 2: The crate, and the trust-roots guard

  Section 1 says a doc comment in `http-client` must not contain the text `Client::builder()` because the trust-roots scan reads comments. Section 2 excludes `cli/http-client/src` from that scan. The exclusion is needed anyway, since `blocking.rs` calls `crate::Client::builder().into()` in code with no roots on the next line. With it in place the comment restriction has no effect.

  **Impact**: An implementer may doubt whether the exclusion is meant to be complete, or narrow it so that the policy's own code is reported.

  **Suggestion**: Delete the sentence about doc comments, or move it to the five client crates, where the scan does still read comments.

### Safety

**Summary**: The design is safe for a developer tool. Ownership of the FFI handle is sound, a failed lookup is reported as an unsent request, and the behaviour change is confined to one phase and one match. I found no critical or major issue. The remaining gaps are containment details: the read loop's stop condition after a daemon failure, a rollback that Phase 5's tests would block, test helpers that can leave processes behind, and a hung-daemon risk recorded without its duration.

**Strengths**:

- The drop order holds by construction. tokio's AsyncFd deregisters in take_inner before it drops the owned Query (async_fd.rs:304-311 and 978-982), and a failed registration returns the Query inside the error, so it is still deallocated.
- Polling with a zero timeout before each DNSServiceProcessResult is the right guard. Apple's read_all uses a blocking recv, which neither the lookup bound nor a client drop could interrupt.
- Every lookup failure fails safe. There is no silent fallback to hickory or public DNS, and the error is kept distinct from io::ErrorKind::TimedOut, so tracker writes are not misreported as possibly applied.
- Moving the clients, building the resolver and switching it on are separate phases, so the first hand-written unsafe code is reviewed before any client depends on it.
- The recovery path does not depend on the new resolver: bin/accelerator fetches the launcher with curl or wget (lines 155-167), so a faulty resolver in the launcher cannot stop a fixed launcher from being fetched.

**Findings**:

- 🔵 **The read loop's only stated stop condition never occurs after the daemon goes away** (minor, confidence high)
  **Location**: Phase 3, Section 3: The binding (trap table, false wake-up and POLLHUP rows)

  The plan says `read_answers` polls before every `DNSServiceProcessResult`, treats any reported event as "read", and "stops when it reports no event". A closed socket reports `POLLHUP` on every poll, so that condition is never met once the daemon has gone. The plan implies that an error ends the loop but does not say so, and no listed test covers a daemon that disappears mid-lookup.

  **Impact**: A loop written to the stated rule spins on the runtime thread, where neither the 8 s bound nor dropping the client can interrupt it. Apple's published source also starts sleeping 1 s per call after about 1,000 such calls (`dnssd_clientstub.c:1296-1302`).

  **Suggestion**: State that `read_answers` returns on the first non-zero result from `DNSServiceProcessResult`, or on any `poll` error other than `EINTR`, after recording the failure. Add a macOS test in `daemon.rs` that calls `libc::shutdown` on a running query's descriptor and requires a prompt failure, measured from another thread. This needs no fake daemon.

- 🔵 **Reverting Phase 4 alone leaves Phase 5's tests failing, which blocks the rollback** (minor, confidence high)
  **Location**: Decisions, item 7; Migration Notes

  The plan's rollback is to revert Phase 4 alone. That restores hickory at run time, but Phase 5's `denied_daemon` test requires a request to `example.com` to fail when the daemon is denied, while its own step 2 shows hickory resolving that name there. `lookup_teardown` also relies on an unregistered `.local` name staying silent, which hickory does not promise.

  **Impact**: Once Phase 5 has merged, the documented rollback turns `test-unit` red on macOS. The `prerelease` job in `main.yml` needs `test-unit`, so the rollback could not be published until someone worked out which tests to remove.

  **Suggestion**: Change both passages to say that a rollback reverts Phases 5 and 4 together, in that order, and that Phases 2, 3 and 6 can stay.

- 🔵 **The switch is published to prerelease users before its hard cases are proven** (minor, confidence high)
  **Location**: Implementation Approach; Phase 4 and Phase 5

  Each phase "merges alone", and every push to `main` that passes CI runs the `prerelease` job with no reviewer (`main.yml:1099-1121`). Phase 4 switches all six clients, but the scholarly transport's teardown and the denied-daemon behaviour are proven only in Phase 5, which expects it may need production fixes.

  **Impact**: macOS prerelease users would receive the new lookup for every tracker, the scholarly sources and the launcher's downloads while two acceptance criteria are still unproven.

  **Suggestion**: Keep the phases as separate commits for review, but merge Phases 4 and 5 in one pull request. Otherwise, state that this window is accepted.

- 🔵 **A failed registration or a killed sandbox test can leave dns-sd processes running** (minor, confidence high)
  **Location**: Phase 1, Section 1: Helpers over the system's dns-sd tool; Phase 5, Section 2

  `RegisteredHost::at` starts `dns-sd -P` children, waits for the name, and panics after 10 s; cleanup is in `RegisteredHost`'s `Drop`. If the children are still local variables when it panics, no `RegisteredHost` exists to drop, and dropping a `std::process::Child` does not kill it. Likewise, killing the timed-out sandboxed child in Phase 5 does not kill a `dns-sd -G` that it started.

  **Impact**: Neither `dns-sd` command exits by itself, so orphans stay on a developer's Mac, some still registering names. The leak would occur in exactly the failure Phase 1 exists to detect.

  **Suggestion**: Require `at` to put each child into the dropping guard as soon as it is spawned, before waiting. Start the sandboxed child in its own process group and kill the group on timeout.

- 🔵 **Tests of blocking FFI have no backstop when their own limit fails** (minor, confidence high)
  **Location**: Current State Analysis; Implementation Approach, rules for every phase

  The plan notes that nextest has no kill timeout and that a hung test hangs the lane, then relies on each test limiting its own waits. `cli/.config/nextest.toml` sets no `slow-timeout`, and the `test-unit` job sets no job-level `timeout-minutes`. The new tests exercise uninterruptible calls, and a blocking client's drop joins its runtime thread, so one missed limit is enough to hang.

  **Impact**: A hang would hold a macOS runner until GitHub's default job limit of six hours, or stall a developer's `mise run` indefinitely, without naming the test at fault.

  **Suggestion**: In Phase 1, add a nextest override for `http-test-support` and `http-client` with a `slow-timeout` and `terminate-after`, for example ending a test after 60 s. Extend it to the `lookup_teardown` binary in Phase 5.

- 🔵 **Q3 asks the user to accept a hang without saying how long it lasts** (minor, confidence high)
  **Location**: Decisions, Pending the user's decision: Q3

  The Q3 row says that starting a lookup, and reading the rest of a message that has begun, are synchronous, but gives no duration. In Apple's published source the wait for the start's reply is limited to 60 s (`dnssd_clientstub.c:143`, `1156`), while the read of a partly received message has no limit (`1358`). The work item mentions only the 60 s case.

  **Impact**: The runtime thread is blocked, so the lookup bound and connect timeout cannot fire, and dropping a blocking client waits for that thread. A launcher download could take about 3 minutes over its three attempts, and the help path's 5 s limit would be followed by a wait of up to 60 s. A daemon that stops mid-message would hang the command until it is killed.

  **Suggestion**: Add these figures to the Q3 row so the risk is accepted or rejected knowingly. The planned default can stay.

- 🔵 **Forgetting the throwaway jj workspace can leave its commits in the shared repository** (suggestion, confidence medium)
  **Location**: Phase 6, Section 5: Evidence

  The evidence steps edit files in throwaway jj workspaces and end with "Forget the workspace". jj snapshots working-copy edits into a commit in the shared repository, and forgetting a workspace does not abandon a commit that has changes. Step 1 leaves the copied `cli/clippy.toml` in place, so its commit is not empty.

  **Impact**: A stray head stays in the developer's log and could be mistaken for real work. It is recoverable, but easy to avoid.

  **Suggestion**: Say to run `jj abandon` on the workspace's working-copy commit before `jj workspace forget`, then delete the directory.

### Compatibility

**Summary**: The plan is sound on platform and dependency compatibility. Linux and musl keep today's hickory path, the reqwest and tokio behaviour it relies on matches the locked sources, and the zig library stub exports the dns_sd functions it calls for both darwin architectures. I found no critical or major issue. The remaining gaps are evidence from only one macOS release and no run on Intel, one user-visible change (unicast `.local` names) that is neither checked nor recorded, and two build details that would surface as compile errors.

**Strengths**:

- The lookup choice is keyed on `target_os = "macos"`, so both musl triples take the same branch as the Linux build that CI tests. reqwest's hickory-dns feature stays enabled, as the launcher feature-graph test requires.
- The AC16 link step has a good basis. A cached ziglang `libSystem.tbd` exports `DNSServiceGetAddrInfo`, `DNSServiceRefSockFD`, `DNSServiceProcessResult` and `DNSServiceRefDeallocate`, and lists x86_64-macos and arm64e-macos targets.
- The dependency claims hold. reqwest 0.13.5 converts an async builder to a blocking one with the default 30 s timeout, its blocking runtime enables IO and time, and tokio 1.53.3 deprecates the safe `AsyncFd` constructors in favour of the `unsafe` ones.
- Existing behaviour is deliberately preserved where users depend on it: IPv6-first ordering, `localhost` and its subdomains answered without the daemon (needed for sandbox proxies), unchanged request timeouts, and a lookup failure that is not reported as a request timeout.
- Moving the clients before switching the lookup means that reverting Phase 4 alone restores hickory on macOS without touching a call site.

**Findings**:

- 🔵 **The resolver is only ever exercised on macOS 26 and arm64** (minor, confidence medium)
  **Location**: Phase 3: The system resolver, built but not installed; Phase 4: Success Criteria

  All probe evidence comes from macOS 26.3, and CI's `macos-latest` is macOS 26 on arm64. The release also ships `x86_64-apple-darwin`, for which AC16 proves linking only, and I found no minimum macOS version in the README, CONTRIBUTING or docs-site. The research itself warns that the published Apple source is not proof of what a given macOS ships, and it cites reports of different `.local` behaviour on macOS 15.

  **Impact**: The rules that depend on daemon behaviour (negatives under `kDNSServiceFlagsReturnIntermediates`, `POLLHUP` on daemon loss, the error from a denied socket) could differ on an older macOS or on Intel, and users would find out first. If negatives did not arrive there, for example, every single-family host would cost the 2 s grace period per connection.

  **Suggestion**: Before Phase 4 merges, run the `http-test-support` and `http-client` tests once on `macos-15-intel`, a runner label the `smoke-runtime` job already uses, and attach the output. That covers the older release and the Intel binary together, and it is a test run, so it does not reopen the settled lint question. State in the plan which macOS versions were verified.

- 🔵 **Names under `.local` served by ordinary DNS may stop resolving, and the changelog does not mention it** (minor, confidence medium)
  **Location**: Phase 4, Section 3: Documentation (CHANGELOG.md)

  The planned changelog entry names one behaviour change, partial host names of several labels. There may be a second. Today hickory sends `.local` names to the configured nameserver as ordinary queries (hickory-resolver 0.26.4 `caching_client.rs:143-163`, and its test `test_no_error_on_dot_local_no_mdns`), whereas mDNSResponder treats `.local` as multicast. In the published source, `IsUnicastDotLocal` is set only when a search domain is applied (`ClientRequests.c:624-626`) or a CNAME is followed (`mDNS.c:668-673`). Comments there also describe parallel unicast queries for Active Directory sites, and that source may omit Apple-only code, so the shipped behaviour is unproven.

  **Impact**: A self-hosted Jira allowed through `jira.allowed_sites`, or a release mirror, on a corporate `.local` domain works today and could fail at the lookup bound, or gain the grace period on each connection, after the upgrade.

  **Suggestion**: Probe a `.local` name served only by a unicast nameserver, with two labels and with three. If either fails or slows down, add it to the `### Breaking` entry beside the partial-name change.

- 🔵 **`Answer` is not the only type with unused variants on Linux** (minor, confidence high)
  **Location**: Phase 3, Section 1: Module layout; Phase 4, Section 1: The policy

  The plan says the Linux `dead_code` lint needs handling for `Answer` alone. `LookupFailure` is also shared by every target, but its `Unwatchable` variant is constructed only in the macOS-only `daemon.rs`, and so is the variant that carries the daemon's error code. The workspace sets `warnings = "deny"`, so never-constructed variants are compile errors on Linux. In Phase 3 the module's `expect(dead_code)` is off under `cfg(test)`, so `Unwatchable` would already fail the Linux test build there unless a test constructs it.

  **Impact**: An implementer working on a Mac sees a green local run and then a failed Ubuntu build, in Phase 3 as well as Phase 4. CI catches it, so nothing broken ships.

  **Suggestion**: Keep the daemon-only failures in a type declared in `daemon.rs`, or gate those variants with `#[cfg(target_os = "macos")]` or a matching `expect`. Say in Phase 3, not only Phase 4, that the Linux test build must be checked.

- 🔵 **The workspace's tokio requirement allows versions without the constructor the binding needs** (suggestion, confidence high)
  **Location**: Phase 3, Section 1: Module layout (Dependencies)

  The binding calls `AsyncFd::register_with_interest`, which tokio's changelog lists as added in 1.53.3 (and in the 1.51.6 maintenance release). The workspace declares `tokio = { version = "1" }`, and the plan does not raise it.

  **Impact**: The lockfile protects normal builds, but the manifest claims support for tokio versions on which the macOS code does not compile. A lockfile regeneration or downgrade would fail on macOS only, away from the Linux lint lanes.

  **Suggestion**: Raise the workspace requirement to `1.53.3` in Phase 3. The locked version already satisfies it, so no package changes.

### Standards

**Summary**: The plan follows the project's conventions closely. Its library-crate registration covers all seven points of the README checklist, plus the provider-isolation allowlist the checklist omits, and the new lint task fits the task tree's naming and dual roll-up placement. I found no major problem. The remaining gaps are small: one missing registration file, several descriptions the change makes untrue that the plan does not name, and one factual error about existing `unsafe` code.

**Strengths**:

- The Phase 2 checklist covers every item of tasks/README.md's "Registering a library crate": membership and lockfile through `cargo metadata`, inherited fields and `[lints]`, the role and its `_EXPECTED_DECLARATIONS` row, a pup rule, the command-runner alternation, a probe pair and a public-API classification. `deny:check` is in the phase's success criteria.
- It goes beyond the checklist where the code needs it. It denies `^http_client(::|$)` beside each `^reqwest(::|$)` entry (there are nine, as the plan says) and extends `PERMITTED_HTTP_CRATES` in cli/work-cli/tests/provider_isolation.rs.
- `lint:http-clients:check` matches the existing `lint:<subject>:check` guard names. It joins both `cli:check` and `lint:check`, which is the placement tests/unit/tasks/test_mise.py pins for cli/ guards.
- The new clippy call goes through `run_cargo`, holds the frontend exchange lock and is added to `STUB_GATED_TASKS`, as the rules for compiling and stub-gated tasks require.
- The `technical-library` role matches the crate's dependencies: it needs no first-party crate, and adapters and the launcher may depend on that role.
- The breaking change has a planned entry under the existing `[Unreleased]` / `### Breaking` heading of CHANGELOG.md, and the stale dependency comments in cli/Cargo.toml are named for update.

**Findings**:

- 🔵 **tasks/lint/__init__.py is missing from the new task's file list** (minor, confidence high)
  **Location**: Phase 6, Section 2: The lane

  The plan lists the files for `lint:http-clients:check` as the new `tasks/lint/http_clients.py`, `tasks/lint/cli.py`, `tasks/lint/server.py`, `tasks/__init__.py`, `mise.toml` and `tasks/README.md`. Every lint module is also imported and listed in `__all__` in `tasks/lint/__init__.py`, which `tasks/__init__.py` relies on when it calls `Collection.from_module(lint.<module>)`.

  **Impact**: Following the list literally leaves `lint.http_clients` unresolved when the `tasks` package loads, which would break every invoke task until it is fixed.

  **Suggestion**: Add `tasks/lint/__init__.py` to the file list, with both the import and the `__all__` entry.

- 🔵 **Statements that cli lint is one clippy pass plus seven Python guards become untrue** (minor, confidence high)
  **Location**: Phase 6, Section 2: The lane

  The plan names `tasks/README.md` and `mise.toml` as changed files but not which existing statements change. The README says `cli:check` runs "**one workspace-wide** `cargo clippy --workspace` pass" and folds "seven Python guards". The `lint:cli:check` description in `mise.toml` says "one workspace-wide pass covering every member". The comment above `_CLI_CHECK_GATES` in `tests/unit/tasks/test_mise.py` calls its entries "cli/-scoped Python guards". The new gate is a second clippy call, not a Python guard, and `lint:cli:check` will now switch two lints off.

  **Impact**: A contributor whose reqwest client passes `lint:cli:check` but fails `cli:check` would find documentation saying there is only one clippy pass.

  **Suggestion**: List these edits in the phase. Describe the second pass and why it covers `--lib --bins` only, say in the `lint:cli:check` and `lint:server:check` descriptions that the client bans are enforced elsewhere, and reword the `_CLI_CHECK_GATES` comment.

- 🔵 **test:integration:deny starts compiling, but its recorded descriptions say it does not** (minor, confidence high)
  **Location**: Phase 6, Section 4: Fixtures

  The new fixtures run real clippy over real reqwest inside `test:integration:deny`, and the plan's only stated change to that lane is a dependency on `deps:install:rust-components`. Three places describe the lane as non-compiling: `.github/workflows/main.yml` (the `test-integration` cache comment says it "only reads cli metadata (no build)"), the `mise.toml` description and task docstring ("cargo-deny native-tls/OpenSSL ban regression (offline fixtures)"), and its reason in `_LANES_NEEDING_NO_DEV_BUILD` in `tests/unit/tasks/test_mise.py` ("cargo-deny over offline fixtures").

  **Impact**: The workflow comment explains how that job's cargo cache is configured, so leaving it wrong misleads the next person who tunes the cache. `mise tasks` also would not lead anyone to the client guard's fixtures.

  **Suggestion**: Add the three updates to the phase, and say in the workflow comment where the fixtures' shared target directory lives and whether it is cached.

- 🔵 **The change is not the repository's first hand-written unsafe code** (minor, confidence high)
  **Location**: Decisions, Made in this plan, item 7

  Decision 7 justifies the phase order by calling the binding "the repository's first hand-written `unsafe`". Hand-written `unsafe` blocks already exist, for example in `cli/config-adapters/src/command_runner/interrupts.rs`, `cli/design-adapters/src/process.rs` and `cli/launcher/src/launch/outbound/resolve/ownership/accounts.rs`. What is new is a hand-declared foreign interface: no `extern "C"` declaration was found in the Rust sources under `cli/`, and the work item words it that way.

  **Impact**: An implementer could conclude there is no in-house precedent and miss the `// SAFETY:` style in `accounts.rs`, which the work item names as one of the closest models.

  **Suggestion**: Say "first hand-declared FFI" and point Phase 3 at `accounts.rs` for the existing comment style.

- 🔵 **New network and sandbox-exec needs of the unit lane are not recorded as prerequisites** (minor, confidence medium)
  **Location**: Phase 1, Section 2 and Phase 5, Section 2

  The Phase 1 and Phase 5 tests look up `example.com` for real and run `sandbox-exec`, both inside `test:unit:cli` on macOS. The plan says the Phase 5 test needs the network but does not update `tasks/README.md`, whose "System prerequisites" section is where lanes record needs that mise does not provision, including the lane that must download over the network.

  **Impact**: A contributor working offline on a Mac gets a failing unit lane, with nothing in the documented prerequisites to explain it.

  **Suggestion**: Add an entry to "System prerequisites" in the phase that introduces each need, naming the network, `/usr/bin/dns-sd`, `sandbox-exec` and the rule for when the tests skip.

- 🔵 **The README's list of pinned crates that expose third-party types needs http-client** (suggestion, confidence medium)
  **Location**: Phase 2, Section 1: The crate

  The pinned `http-client` snapshot will name reqwest types through `builder()`, `From` and `Deref`. `tasks/README.md` prefers removing such exposure to accepting it, and says "Two crates make this live", naming `document` and `adf` with the reason for each. The plan does not mention this guidance.

  **Impact**: A future reqwest bump could change the snapshot with no first-party edit, and the README would not list this crate as an expected case.

  **Suggestion**: Add `http-client` to that passage in Phase 2, with the reason: handing out reqwest's builder is the crate's purpose, and reqwest is pinned exactly, so the snapshot moves only on a deliberate bump.

---
*Review generated by /accelerator:review-plan*

## Re-Review (Pass 2) — 2026-12-30T02:58:18+00:00

**Verdict:** COMMENT

Two reviewers read the revised plan afresh, one through correctness and safety
and one through test coverage and standards. The architecture, code quality and
compatibility findings were checked against the edits by the plan's reviewer and
not by a new lens run. No critical or major finding was made.

### Previously Identified Issues

- 🔵 **Correctness, Safety**: the read loop never stops after the daemon goes
  away — Resolved. A probe on a shut-down socket confirmed the behaviour.
- 🔵 **Correctness**: a withdrawal discards an address valid elsewhere — Resolved
- 🔵 **Architecture, Code Quality, Compatibility, Correctness**: dead code on one
  target — Resolved
- 🔵 **Architecture, Safety**: Phase 4 cannot be reverted alone, and ships before
  its hard cases are proven — Resolved: Phases 4 and 5 share a pull request
- 🔵 **Architecture**: the zoned-only check runs last with no pull request; the
  guard could land earlier — Resolved
- 🔵 **Code Quality**: the lookup's error reaches no log, its cause is discarded,
  the sandbox rule has no home, the switching line is not shown — Resolved
- 🔵 **Test Coverage**: silence told apart from absence, the callback, timing
  limits, the `broadcasthost` margin, misspelt bans, the network need of Phase 1,
  the proxy variables — Resolved
- 🔵 **Test Coverage, Safety**: the `real-time` group and a backstop for hangs —
  Partially resolved, then completed after this pass
- 🔵 **Safety**: orphaned `dns-sd` processes, the length of a hang in Q3, stray
  jj commits — Resolved
- 🔵 **Compatibility**: one macOS release only, `.local` names served by ordinary
  DNS, the tokio requirement — Resolved: a run on an Intel runner, a changelog
  sentence, and a raised requirement
- 🔵 **Standards**: the missing registration file, stale statements,
  prerequisites, "first unsafe" and the README passage — Resolved

### New Issues Introduced

All are minor or suggestions, and all were addressed in the plan after this
pass.

- 🔵 **Correctness**: two definitions of where a batch ends — `take_batch` now
  has one contract
- 🔵 **Correctness**: a failed `poll` was not clearly recorded, and a policy
  denial was a wrong example of a null address
- 🔵 **Correctness, Test Coverage**: Phase 7's evidence had no pull request, and
  the Q4 row counted two tests where three depend on it
- 🔵 **Safety**: the 60 s backstop covered only the timed tests, and the
  sandbox test's own limit had no value
- 🔵 **Safety**: the policy crate's suppression could have conflicted with a
  rollback
- 🔵 **Standards**: a named exemplar uses `unsafe`, which the work item forbids
  outside one module, and two dependency comments go stale in Phase 3
- 🔵 **Test Coverage**: the absent-name tests did not name the production bound,
  the runner test skips on a developer's Mac, and the suppression scan missed a
  group-level allow

### Assessment

The plan is ready to implement. Q1, Q3 and Q4 stay open with the user, and each
place that depends on them is marked.
