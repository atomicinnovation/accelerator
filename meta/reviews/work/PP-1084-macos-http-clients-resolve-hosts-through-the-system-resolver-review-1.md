---
type: "work-item-review"
id: "PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver-review-1"
title: "Work Item Review: macOS HTTP Clients Resolve Hosts Through the System Resolver"
date: "2026-12-30T02:14:56+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-860"
target: "work-item:PP-1084"
relates_to: ["work-item-review:draft-gkyqkm-macos-http-clients-resolve-hosts-through-the-system-resolver-review-1"]
work_item_id: "PP-1084"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-30T02:18:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: macOS HTTP Clients Resolve Hosts Through the System Resolver

**Verdict:** REVISE

The problem, the affected clients and the exclusions are precise, and the
criteria are unusually verifiable. The pass ran after the refinement had
brought the Acceptance Criteria, Dependencies and Technical Notes into line
with the user's choice of a `dns_sd` resolver, and before the other sections
were, so all five lenses found the item describing two designs. An earlier
review, made under the item's draft ID, ended at COMMENT with the shutdown
mechanism open; the user's decision closes it.

### Cross-Cutting Themes

- **Decided or undecided mechanism** (flagged by: clarity, completeness,
  dependency, scope, testability) — the criteria assume `dns_sd`; the
  Requirements and the first Open Question do not name it.
- **Hung system DNS daemon** (flagged by: clarity, completeness, dependency,
  testability) — the Technical Notes describe a wait of up to 60 s and point to
  an assumption that is missing.
- **Stale statements** (flagged by: clarity, completeness, dependency,
  testability) — PP-1081's release state, and a reference to a criterion by its
  old number.

### Findings

#### Major

- 🟡 **Clarity**: The macOS lookup mechanism is both undecided and decided
  **Location**: Open Questions
  The Requirements call the teardown mechanism 'a planning choice among the
  options in the first Open Question', and that question lists a detached
  getaddrinfo thread, runtime shutdown, accepting the risk, or another
  approach, to be confirmed by the user. dns_sd is not among the named options,
  yet the Acceptance Criteria define 'the macOS resolver' as 'the `dns_sd`
  resolver the policy installs on macOS', and the Dependencies and Technical
  Notes (including the size) also assume it.
- 🟡 **Clarity**: A possible 60 s blocking exchange conflicts with the teardown requirement and cites a missing assumption
  **Location**: Technical Notes
  The Technical Notes say Apple's client library can wait up to 60 s in a
  synchronous exchange with a hung daemon, and point to 'see Assumptions'. The
  Assumptions section says nothing about this, while the Requirements state
  without exception that 'No system lookup can delay teardown'.
- 🟡 **Completeness**: The dns_sd macOS resolver has no requirement
  **Location**: Requirements
  The Acceptance Criteria define "the macOS resolver" as the `dns_sd` resolver
  the policy installs, and test its lookup bound (at most 10 s), its handling
  of the two address families, IPv6-first ordering, scope id preservation,
  `localhost` without the DNS daemon and its `unsafe` blocks. The Requirements
  never mention `dns_sd` or any of this behaviour: they say only that clients
  use "the system resolver" and that the teardown mechanism "is a planning
  choice".
- 🟡 **Completeness**: The shutdown mechanism is listed as open but treated as decided
  **Location**: Open Questions
  The first Open Question still asks how the shutdown risk is bounded and
  requires the user's confirmation before implementation starts. None of its
  named options is the `dns_sd` resolver that the Acceptance Criteria,
  Dependencies and Technical Notes already assume, and no section records that
  choice or why it was made.
- 🟡 **Dependency**: Pre-implementation gates are missing from 'Blocked by: none'
  **Location**: Dependencies
  Dependencies says 'Blocked by: none', but Open Questions requires two things
  before implementation starts: the user's confirmation of how the shutdown
  risk is bounded, and a check on `macos-latest` that a `.local` name resolves.
  The state of the first gate is also contradictory: the Acceptance Criteria
  and Dependencies already assume a `dns_sd` resolver, while the Open Question
  still offers other options and never names `dns_sd`.
- 🟡 **Scope**: Acceptance Criteria commit to a dns_sd resolver that the Requirements never scope
  **Location**: Acceptance Criteria
  The Acceptance Criteria define the macOS resolver as "the `dns_sd` resolver
  the policy installs" and require address-family completion and ordering,
  scope id preservation, a lookup bound of at most 10 s and a `localhost`
  fallback when the DNS daemon is unreachable. The Requirements contain none of
  this and call the mechanism "a planning choice".
- 🟡 **Testability**: Criteria test a dns_sd resolver that the rest of the item leaves undecided
  **Location**: Acceptance Criteria
  The Acceptance Criteria define 'the macOS resolver' as the `dns_sd` resolver
  the policy installs, and several criteria depend on it (per-family answers,
  daemon unreachable, the `cli/Cargo.toml` comment, `unsafe` blocks). The
  Requirements still call the mechanism 'a planning choice', and the first Open
  Question offers a detached `getaddrinfo` thread, `shutdown_background` or
  accepting the risk, without listing `dns_sd`.
- 🟡 **Testability**: Teardown is not verified when the DNS daemon itself hangs
  **Location**: Acceptance Criteria
  The Requirements say no system lookup can delay teardown, but the teardown
  criterion exercises only a nonexistent `.local` name, where the daemon is
  healthy and simply never answers. The Technical Notes say Apple's client
  library waits synchronously for up to 60 s when the daemon is hung, and point
  to the Assumptions for this, but the Assumptions do not mention it.

#### Minor

- 🔵 **Clarity**: 'The sixth criterion' points to the wrong criterion
  **Location**: Assumptions
  The Assumptions say 'the sixth criterion verifies' that macOS's system
  resolver answers through a zoned link-local nameserver. The sixth criterion
  now covers address-family handling with test-supplied answers; the zoned-only
  network check is the ninth.
- 🔵 **Clarity**: Sections disagree on what the Cargo.toml comment should say
  **Location**: Requirements
  The Requirements say the `cli/Cargo.toml` comment must state that macOS
  builds 'turn it off per client'. The matching criterion says hickory-dns is
  'replaced per client by the `dns_sd` resolver', and the Technical Notes say
  `no_hickory_dns()` is not needed.
- 🔵 **Clarity**: Assumptions describe an unbounded lookup, but a criterion requires a bound
  **Location**: Assumptions
  The Assumptions accept 'losing hickory's time bound on the resolution
  itself', and the Summary groups these clients as not needing a bounded
  lookup. The fifth criterion nevertheless requires the macOS resolver to
  enforce a lookup bound, with a production constant of at most 10 s, which no
  requirement mentions.
- 🔵 **Clarity**: Statements about PP-1081's status and release contradict each other
  **Location**: Drafting Notes
  The Dependencies say PP-1081 is done, `main` carries hickory-resolver 0.26.4,
  and it has shipped in prereleases since v1.24.0-pre.144. The Drafting Notes
  say PP-1081 'has not been released, so no released build exhibits it' and
  discuss what happens 'if PP-1081 ships first', while the Summary says 'once'
  0.26.4 is in the build.
- 🔵 **Completeness**: The hung or absent daemon assumption is referenced but missing
  **Location**: Assumptions
  Technical Notes say Apple's client library waits up to 60 s for a hung DNS
  daemon and retries with a 1 s sleep when the daemon is absent, then point to
  "see Assumptions". The Assumptions section says nothing about the daemon,
  that wait or whether it is accepted.
- 🔵 **Completeness**: Several sections still describe an earlier state of the work item
  **Location**: Context
  Some content has not kept up with later edits. Context describes PP-1081
  through PR #355 as "open when this item was drafted" and Drafting Notes still
  discuss "if PP-1081 ships first", while Dependencies says it is done and in
  prereleases.
- 🔵 **Dependency**: Hung or absent mDNSResponder is not recorded as an availability risk
  **Location**: Dependencies
  Dependencies names the mDNSResponder daemon but not what happens when it is
  unavailable. Technical Notes says Apple's client library waits up to 60 s in
  a synchronous exchange for a hung daemon and retries with a 1 s sleep when it
  is absent, then points to 'see Assumptions', where no such entry exists.
- 🔵 **Dependency**: Release cross-build toolchain is not listed as a dependency
  **Location**: Dependencies
  The acceptance criteria require both darwin release triples to link under
  `cargo zigbuild`, and Technical Notes explains that this works because the
  zig toolchain's own `libSystem.tbd` exports `DNSServiceGetAddrInfo`.
  Dependencies lists the Apple API but not zig or `cargo zigbuild`.
- 🔵 **Dependency**: PP-1081's state is described inconsistently across sections
  **Location**: Drafting Notes
  Dependencies says PP-1081 is done and that hickory-resolver 0.26.4 has
  shipped in prereleases since v1.24.0-pre.144. Context still describes its PR
  as open when drafted, and Drafting Notes says PP-1081 'has not been released,
  so no released build exhibits' the defect and discusses what happens 'if
  PP-1081 ships first'.
- 🔵 **Scope**: The lookup policy guard is separable from the resolver change
  **Location**: Requirements
  The lookup policy guard has its own mechanism choice (clippy bans or a source
  analyser), scoping rules, exemption handling and fixture suite, and it
  changes no runtime behaviour. It could land or be rolled back after the
  resolver change without affecting it.
- 🔵 **Testability**: The Linux hickory criterion leaves its observation open
  **Location**: Acceptance Criteria
  The criterion that a policy-built client on `ubuntu-latest` resolves through
  hickory-dns is 'shown by an observation planning chooses', either a name the
  two resolvers answer differently or a seam reporting the installed lookup.
  These differ in strength: a seam that repeats the policy's own named value
  proves no more than the preceding criterion does.
- 🔵 **Testability**: The unreachable-daemon criterion has no time limit
  **Location**: Acceptance Criteria
  When the DNS daemon cannot be reached, the criterion requires `localhost` to
  work and other names to fail with a connection failure, but sets no time for
  either. The Technical Notes say a denied socket fails at once, while an
  absent daemon makes Apple's library retry with a 1 s sleep.
- 🔵 **Testability**: No criterion covers the guard's blind spot for macOS-only code
  **Location**: Acceptance Criteria
  The Requirements say the lookup policy guard fails for any non-policy client
  in production code and runs in CI on every pull request. The Technical Notes
  say `cli:check` runs only on `ubuntu-latest`, so a clippy ban would not see a
  client built in macOS-only code.
- 🔵 **Testability**: The assumption about zoned nameservers points to the wrong criterion
  **Location**: Assumptions
  The assumption that macOS's resolver answers through a zoned link-local
  nameserver says 'the sixth criterion verifies this'. The sixth criterion now
  covers answers supplied by the test in place of the daemon's; the zoned-only
  network run is the ninth.

#### Suggestions

- 🔵 **Clarity**: 'Zone', 'scope', 'scope id' and 'scoped DNS' are used without being related
  **Location**: Context
  The work item uses 'zoned' address, 'strips the zone', 'scope id' and
  'keeping its scope' for the interface suffix in `fe80::1%en0`, without saying
  they mean the same thing. The Summary also uses 'scoped, VPN and split DNS',
  where 'scoped' has a different meaning.
- 🔵 **Completeness**: References omit the sources for the dns_sd behaviour
  **Location**: References
  Technical Notes base the resolver's behaviour on the macOS SDK's `dns_sd.h`,
  Apple's published mDNSResponder source and throwaway probes, but References
  lists only the hickory, reqwest and tokio sources.
- 🔵 **Dependency**: Possible overlap with sibling items under PP-860 is not mentioned
  **Location**: Dependencies
  This item adds macOS-only code and changes the tracker clients' construction.
  Its parent PP-860 lists siblings that appear to touch the same areas: 0224
  (consistent platform-gating of Unix-specific code across the CLI crates) and
  0271 (unify Surface, RemoteTracker and Client interfaces).
- 🔵 **Scope**: The task kind may understate the work if the FFI resolver stays
  **Location**: Frontmatter: kind
  The item is filed as a `task` but sized L, covering a new crate, the
  repository's first hand-declared FFI, six client call sites across five
  crates, a guard with fixtures and manual verification on a special network.
  The Drafting Notes explain why it is not a `bug`, but not why this breadth
  suits a single task.
- 🔵 **Testability**: The zoned-only network check does not state its Linear precondition
  **Location**: Acceptance Criteria
  The zoned-only network criterion expects `accelerator work sync --preview` to
  list the Linear team's issues, but does not say what state the team and local
  work items must be in. If a preview shows only pending changes, a fully
  synchronised workspace might list nothing.

### Strengths

- ✅ The Context table names each affected client with its builder file, so
  'each client in the Context table' has one unambiguous referent throughout.
- ✅ The Summary names the change, the affected clients, the one exception and
  the main risk, so the intent is clear without reading further.
- ✅ The release-order constraint against stable 1.24.0 is explicit, with its
  rationale and the accepted consequence if the order is missed.
- ✅ All six client changes serve one outcome through one shared policy, so
  handling them together is more coherent than one item per client or crate.
- ✅ The criteria define what 'red' means and name the wrong implementation that
  must fail (for example `no_hickory_dns()` for teardown, or hickory turned off
  on every target), so the tests cannot pass vacuously.

### Recommended Changes

1. **Record the `dns_sd` decision and state the resolver's behaviour in the
  Requirements** (addresses: the mechanism findings of every lens) Close the
  first Open Question and rewrite the Summary, Context and Assumptions to
  match.
2. **State the hung-daemon assumption and narrow the teardown requirement**
  (addresses: the hung-daemon findings) Say who accepts it.
3. **Tighten three criteria** (addresses: the Linux observation,
  unreachable-daemon and Linear precondition findings) Name what a seam must
  observe, set a time limit, and define the pass.
4. **State the guard's blind spot and when it splits off** (addresses: the
  guard findings of scope and testability) Clippy in CI does not see macOS-only
  code.
5. **Correct the PP-1081 statements and name criteria by subject** (addresses:
  the stale-statement findings) Prereleases carry the regression; no stable
  release does.
6. **Add the zig toolchain and the sibling items to the Dependencies**
  (addresses: the two dependency findings) PP-754 and PP-801 are both drafts.

---
*Review generated by /review-work-item*

## Per-Lens Results

### Clarity

**Summary**: The problem, affected clients and exclusions are stated precisely,
and most referents resolve cleanly. The main weakness is internal consistency:
the Acceptance Criteria, Dependencies and Technical Notes assume a decided
dns_sd resolver, while the Requirements, Assumptions and Open Questions still
describe a getaddrinfo-based design whose mechanism is undecided. Several
cross-references and release-status statements are also stale.

**Strengths**:

- The Context table names each affected client with its builder file, so 'each
  client in the Context table' has one unambiguous referent throughout.
- The Acceptance Criteria define 'Red' and 'the macOS resolver' before using
  them, and criteria that use a different baseline say so.
- The web page fetcher exception is stated consistently in the Summary,
  Context, Requirements, Out of scope and Acceptance Criteria, with the reason
  given.
- Key coined terms such as 'host lookup policy', 'lookup policy guard',
  'request deadline' and 'production code' are defined where they are
  introduced.

**Findings**:

- **The macOS lookup mechanism is both undecided and decided** (major, high
  confidence; Open Questions): The Requirements call the teardown mechanism 'a
  planning choice among the options in the first Open Question', and that
  question lists a detached getaddrinfo thread, runtime shutdown, accepting the
  risk, or another approach, to be confirmed by the user. dns_sd is not among
  the named options, yet the Acceptance Criteria define 'the macOS resolver' as
  'the `dns_sd` resolver the policy installs on macOS', and the Dependencies
  and Technical Notes (including the size) also assume it. **Impact**: An
  implementer cannot tell whether dns_sd is mandated or merely one candidate;
  choosing any listed option would make several criteria impossible to meet.
  **Suggestion**: If dns_sd has been chosen, record the decision and who made
  it, state it in the Requirements, and close the first Open Question.
  Otherwise, make the criteria independent of the mechanism.
- **A possible 60 s blocking exchange conflicts with the teardown requirement
  and cites a missing assumption** (major, high confidence; Technical Notes):
  The Technical Notes say Apple's client library can wait up to 60 s in a
  synchronous exchange with a hung daemon, and point to 'see Assumptions'. The
  Assumptions section says nothing about this, while the Requirements state
  without exception that 'No system lookup can delay teardown'. **Impact**: The
  reader cannot tell whether the hung-daemon wait is an accepted exception or a
  case the design must prevent. **Suggestion**: Add the missing assumption
  stating whether this wait is accepted and by whom, and qualify the teardown
  requirement if it is an exception.
- **'The sixth criterion' points to the wrong criterion** (minor, high
  confidence; Assumptions): The Assumptions say 'the sixth criterion verifies'
  that macOS's system resolver answers through a zoned link-local nameserver.
  The sixth criterion now covers address-family handling with test-supplied
  answers; the zoned-only network check is the ninth. **Impact**: A reader
  following the reference would conclude that a test with supplied answers
  verifies real behaviour on a zoned network. **Suggestion**: Refer to the
  criterion by its content, for example the zoned-only network criterion,
  rather than by position.
- **Sections disagree on what the Cargo.toml comment should say** (minor, high
  confidence; Requirements): The Requirements say the `cli/Cargo.toml` comment
  must state that macOS builds 'turn it off per client'. The matching criterion
  says hickory-dns is 'replaced per client by the `dns_sd` resolver', and the
  Technical Notes say `no_hickory_dns()` is not needed. **Impact**: The
  requirement suggests a `no_hickory_dns()` implementation that the other
  sections rule out, so the comment could be written to satisfy one statement
  and not the other. **Suggestion**: Use the same description of the per-client
  change in the requirement and the criterion.
- **Assumptions describe an unbounded lookup, but a criterion requires a
  bound** (minor, high confidence; Assumptions): The Assumptions accept 'losing
  hickory's time bound on the resolution itself', and the Summary groups these
  clients as not needing a bounded lookup. The fifth criterion nevertheless
  requires the macOS resolver to enforce a lookup bound, with a production
  constant of at most 10 s, which no requirement mentions. **Impact**: The
  reader cannot tell whether bounding the lookup is intended behaviour or a
  leftover from one design option. **Suggestion**: State in the Requirements
  whether the macOS lookup is bounded, and revise the assumption and the
  Summary's bounded/unbounded distinction to match.
- **Statements about PP-1081's status and release contradict each other**
  (minor, high confidence; Drafting Notes): The Dependencies say PP-1081 is
  done, `main` carries hickory-resolver 0.26.4, and it has shipped in
  prereleases since v1.24.0-pre.144. The Drafting Notes say PP-1081 'has not
  been released, so no released build exhibits it' and discuss what happens 'if
  PP-1081 ships first', while the Summary says 'once' 0.26.4 is in the build.
  **Impact**: A reader may think the regression is still hypothetical when
  prerelease users already have it, and the reason for classing this as a task
  rests on the outdated statement. **Suggestion**: Bring the Summary and
  Drafting Notes in line with the Dependencies, distinguishing prereleases from
  stable releases.
- **'Zone', 'scope', 'scope id' and 'scoped DNS' are used without being
  related** (suggestion, medium confidence; Context): The work item uses
  'zoned' address, 'strips the zone', 'scope id' and 'keeping its scope' for
  the interface suffix in `fe80::1%en0`, without saying they mean the same
  thing. The Summary also uses 'scoped, VPN and split DNS', where 'scoped' has
  a different meaning. **Impact**: A developer unfamiliar with IPv6 scoping may
  read these as separate properties and misjudge what hickory loses.
  **Suggestion**: Define the term once in the Context using the `%en0` example,
  use it consistently, and briefly gloss 'split DNS'.

### Completeness

**Summary**: The work item is structurally complete for a task: every expected
section is present and densely populated, the motivation is well evidenced, and
the frontmatter is sound. The main gap is that the Acceptance Criteria,
Dependencies and Technical Notes assume a chosen design (a dns_sd-based macOS
resolver), while the Requirements, Context and Open Questions still describe
the earlier, undecided state. An implementer would have to reconstruct the
central deliverable from the criteria and ask whether the mechanism is settled.

**Strengths**:

- The Summary names the change, the affected clients, the one exception and the
  main risk, so the intent is clear without reading further.
- The Context explains why the work is needed with probe evidence, a comparison
  of the two hickory versions and a table of every affected client and its
  source file.
- The Acceptance Criteria are numerous and specific, and define which baseline
  each test must fail against.
- Out-of-scope items are listed explicitly, including the web page fetcher's
  remaining limitation and the upstream issue it waits on.
- Dependencies, Assumptions, Technical Notes and Drafting Notes all hold
  substantive content, including an owner for the verification that needs a
  special network.
- Frontmatter is complete: kind, status, priority, parent, relates_to and tags
  are present with recognised values, and match the body header.

**Findings**:

- **The dns_sd macOS resolver has no requirement** (major, high confidence;
  Requirements): The Acceptance Criteria define "the macOS resolver" as the
  `dns_sd` resolver the policy installs, and test its lookup bound (at most 10
  s), its handling of the two address families, IPv6-first ordering, scope id
  preservation, `localhost` without the DNS daemon and its `unsafe` blocks. The
  Requirements never mention `dns_sd` or any of this behaviour: they say only
  that clients use "the system resolver" and that the teardown mechanism "is a
  planning choice". **Impact**: The largest piece of the work, a hand-written
  FFI resolver, is absent from the section that defines the work, so an
  implementer must reverse-engineer it from the criteria and Technical Notes.
  **Suggestion**: Add a requirement for the macOS resolver that names
  `DNSServiceGetAddrInfo` as the mechanism and states its bound, completion
  rule, address order, scope id handling, `localhost` behaviour without the
  daemon and cancellation on drop. Remove the "planning choice" wording from
  the teardown requirement.
- **The shutdown mechanism is listed as open but treated as decided** (major,
  high confidence; Open Questions): The first Open Question still asks how the
  shutdown risk is bounded and requires the user's confirmation before
  implementation starts. None of its named options is the `dns_sd` resolver
  that the Acceptance Criteria, Dependencies and Technical Notes already
  assume, and no section records that choice or why it was made. **Impact**: A
  reader cannot tell whether the design is approved, so work either stalls
  waiting for a confirmation or proceeds without one. **Suggestion**: If the
  choice is made, remove the question and record the decision in Drafting
  Notes, with who made it, when, and why the detached-thread, runtime-shutdown
  and accept-the-risk options were rejected. If it is not, add `dns_sd` as an
  option and mark the criteria that depend on it as provisional.
- **The hung or absent daemon assumption is referenced but missing** (minor,
  high confidence; Assumptions): Technical Notes say Apple's client library
  waits up to 60 s for a hung DNS daemon and retries with a 1 s sleep when the
  daemon is absent, then point to "see Assumptions". The Assumptions section
  says nothing about the daemon, that wait or whether it is accepted.
  **Impact**: The reader cannot tell whether a 60 s synchronous wait is an
  accepted risk or something the resolver must prevent. **Suggestion**: Add the
  missing assumption, stating whether the synchronous wait is accepted and why,
  or state the required handling in Requirements.
- **Several sections still describe an earlier state of the work item** (minor,
  high confidence; Context): Some content has not kept up with later edits.
  Context describes PP-1081 through PR #355 as "open when this item was
  drafted" and Drafting Notes still discuss "if PP-1081 ships first", while
  Dependencies says it is done and in prereleases. Assumptions says the "sixth
  criterion" verifies the zoned nameserver behaviour, but that is now the
  ninth. The second Open Question asks which host name the first criterion
  uses, although that criterion already names `<hostname>.local`. **Impact**:
  Readers must work out which section is current, and the wrong criterion
  reference points them to an unrelated test. **Suggestion**: Update the
  PP-1081 statements to its done state, refer to the criterion by subject
  instead of number, and either close the host name question or reduce it to
  the outstanding `macos-latest` confirmation.
- **References omit the sources for the dns_sd behaviour** (suggestion, medium
  confidence; References): Technical Notes base the resolver's behaviour on the
  macOS SDK's `dns_sd.h`, Apple's published mDNSResponder source and throwaway
  probes, but References lists only the hickory, reqwest and tokio sources.
  **Impact**: An implementer writing the FFI has no direct pointer to the
  material its rules came from. **Suggestion**: Add `dns_sd.h` and the
  mDNSResponder source, with the version consulted, to References.

### Dependency

**Summary**: Dependency capture is strong: the Dependencies section names the
predecessor, release order, external libraries, the system daemon, CI runners,
and the owner of the hard-to-obtain verification environment. The main gap is
that 'Blocked by: none' sits beside Open Questions that must be settled before
implementation starts, one of them by the user, while other sections already
treat the answer as decided. The remaining gaps are smaller: an availability
risk with a dangling pointer, an unlisted build toolchain coupling, stale
statements about PP-1081, and unmentioned overlap with sibling items.

**Strengths**:

- The release-order constraint against stable 1.24.0 is explicit, with its
  rationale and the accepted consequence if the order is missed.
- Upstream hickory issue #3713 is recorded with its status (open, no owner), a
  statement that this item does not wait for it, and why its fix would not
  remove the need for this work.
- The zoned-only network verification lists its environment, Linear credentials
  and Linear API availability, and has a named owner.
- The reliance on the macos-latest image answering its own .local name is
  captured, including what happens if an image update breaks it.

**Findings**:

- **Pre-implementation gates are missing from 'Blocked by: none'** (major, high
  confidence; Dependencies): Dependencies says 'Blocked by: none', but Open
  Questions requires two things before implementation starts: the user's
  confirmation of how the shutdown risk is bounded, and a check on
  `macos-latest` that a `.local` name resolves. The state of the first gate is
  also contradictory: the Acceptance Criteria and Dependencies already assume a
  `dns_sd` resolver, while the Open Question still offers other options and
  never names `dns_sd`. **Impact**: An implementer reading Dependencies could
  start before the user's decision is made, or stall on one already taken, and
  the choice determines the external API, the FFI work and most of the
  criteria. **Suggestion**: If `dns_sd` has been confirmed, close the Open
  Question and record who decided and when. Otherwise list the user's
  confirmation under 'Blocked by'. Either way, list the `macos-latest` name
  check as a pre-implementation gate unless it is already done, in which case
  record its result.
- **Hung or absent mDNSResponder is not recorded as an availability risk**
  (minor, high confidence; Dependencies): Dependencies names the mDNSResponder
  daemon but not what happens when it is unavailable. Technical Notes says
  Apple's client library waits up to 60 s in a synchronous exchange for a hung
  daemon and retries with a 1 s sleep when it is absent, then points to 'see
  Assumptions', where no such entry exists. **Impact**: A stall of up to 60 s
  in the coupled daemon could defeat the prompt-teardown requirement and the
  lookup bound of at most 10 s, and nothing records whether that is accepted or
  must be handled. **Suggestion**: Add the hung-daemon and absent-daemon
  behaviour to the mDNSResponder entry in Dependencies, and add the missing
  Assumption stating whether the risk is accepted or mitigated.
- **Release cross-build toolchain is not listed as a dependency** (minor,
  medium confidence; Dependencies): The acceptance criteria require both darwin
  release triples to link under `cargo zigbuild`, and Technical Notes explains
  that this works because the zig toolchain's own `libSystem.tbd` exports
  `DNSServiceGetAddrInfo`. Dependencies lists the Apple API but not zig or
  `cargo zigbuild`. **Impact**: The new FFI makes macOS releases depend on
  symbols shipped with the zig toolchain, and the only stated check is a
  one-off before merge, so a later toolchain change could break the release
  build unexpectedly. **Suggestion**: Add the zig toolchain and `cargo
  zigbuild` to the External list, noting the reliance on `libSystem.tbd`
  exporting the `dns_sd` symbols.
- **PP-1081's state is described inconsistently across sections** (minor, high
  confidence; Drafting Notes): Dependencies says PP-1081 is done and that
  hickory-resolver 0.26.4 has shipped in prereleases since v1.24.0-pre.144.
  Context still describes its PR as open when drafted, and Drafting Notes says
  PP-1081 'has not been released, so no released build exhibits' the defect and
  discusses what happens 'if PP-1081 ships first'. **Impact**: A reader
  scheduling this work could conclude that the ordering against PP-1081 is
  still open and that no user is exposed, when prerelease users already are and
  the live constraint is the stable 1.24.0 release. **Suggestion**: Update
  Context and Drafting Notes to match Dependencies: PP-1081 is merged,
  prereleases carry the regression, and the remaining ordering constraint is
  stable 1.24.0.
- **Possible overlap with sibling items under PP-860 is not mentioned**
  (suggestion, low confidence; Dependencies): This item adds macOS-only code
  and changes the tracker clients' construction. Its parent PP-860 lists
  siblings that appear to touch the same areas: 0224 (consistent
  platform-gating of Unix-specific code across the CLI crates) and 0271 (unify
  Surface, RemoteTracker and Client interfaces). Dependencies mentions neither.
  **Impact**: If those items are active at the same time, they could cause
  merge conflicts or a platform-gating convention that this item's new code
  does not follow. **Suggestion**: Check whether 0224 and 0271 are still open
  and, if so, add a short note stating that there is no ordering constraint or
  which should land first.

### Scope

**Summary**: The item has one coherent purpose: moving the six macOS reqwest
clients onto the system resolver without regressing teardown, with a guard to
keep them there. Its exclusions are explicit. The main scope problem is that
sections describe different sizes of work: the Acceptance Criteria and size
estimate commit to a hand-written dns_sd FFI resolver, while the Summary,
Requirements and Open Questions still leave the mechanism open and never name
it. The lookup policy guard is also a separable piece, sharing a delivery unit
with a release-sensitive fix.

**Strengths**:

- All six client changes serve one outcome through one shared policy, so
  handling them together is more coherent than one item per client or crate.
- The Out of scope list is specific: it excludes Linux zoned nameservers, the
  web page fetcher on zoned-only networks, TLS setup consolidation, request
  timeouts and the GitHub client.
- The boundary with PP-1081 is clean: that item delivered the hickory upgrade
  and left the zoned-only network case as a follow-up decision, which this item
  picks up without reopening it.
- The tempting adjacent refactor (merging the duplicated TLS setup into the new
  crate) is excluded and backed by a criterion on the crate's public API
  snapshot.
- The teardown requirement belongs in this item, because the item's own change
  would introduce that regression.

**Findings**:

- **Acceptance Criteria commit to a dns_sd resolver that the Requirements never
  scope** (major, high confidence; Acceptance Criteria): The Acceptance
  Criteria define the macOS resolver as "the `dns_sd` resolver the policy
  installs" and require address-family completion and ordering, scope id
  preservation, a lookup bound of at most 10 s and a `localhost` fallback when
  the DNS daemon is unreachable. The Requirements contain none of this and call
  the mechanism "a planning choice". The first Open Question still offers a
  detached `getaddrinfo` thread, runtime shutdown calls or accepting the risk,
  and does not name `dns_sd`. The Assumptions also accept losing the lookup
  time bound that the criteria now demand. **Impact**: The item describes two
  materially different units of work: a modest policy plus a thread-based
  resolver, or the repository's first hand-declared FFI resolver with its own
  behavioural contract. A planner could choose an option the Open Question
  allows and be unable to meet the criteria, and the L size holds for only one
  reading. **Suggestion**: If `dns_sd` is decided, say so in the Summary, add
  its behaviours as Requirements, close the first Open Question and correct the
  time-bound assumption. If it is not decided, rewrite the criteria as
  mechanism-neutral outcomes and move the `dns_sd`-specific ones into planning.
- **The lookup policy guard is separable from the resolver change** (minor,
  medium confidence; Requirements): The lookup policy guard has its own
  mechanism choice (clippy bans or a source analyser), scoping rules, exemption
  handling and fixture suite, and it changes no runtime behaviour. It could
  land or be rolled back after the resolver change without affecting it. The
  Technical Notes already allow splitting it into its own task under PP-860 if
  it proves substantially larger than the per-client change. **Impact**: The
  resolver change should land before stable 1.24.0, so difficulty with guard
  fixtures could delay the user-facing fix. The split condition also gives no
  point at which the decision must be made. **Suggestion**: Either split the
  guard now into a follow-up task under PP-860, or keep it here only in its
  clippy form and state that needing a source analyser triggers the split. In
  either case, mark which criterion moves with it.
- **The task kind may understate the work if the FFI resolver stays**
  (suggestion, low confidence; Frontmatter: kind): The item is filed as a
  `task` but sized L, covering a new crate, the repository's first
  hand-declared FFI, six client call sites across five crates, a guard with
  fixtures and manual verification on a special network. The Drafting Notes
  explain why it is not a `bug`, but not why this breadth suits a single task.
  **Impact**: This is mainly a labelling matter, since the resolver, policy and
  client changes form one deliverable, but readers may underestimate the
  effort. **Suggestion**: Keep the kind if it matches team norms, and revisit
  the size once the resolver mechanism and the guard split are settled.

### Testability

**Summary**: The Acceptance Criteria are unusually verifiable: most name a
runner, an input, a time threshold and the baseline on which the test must be
red. Two problems weaken them. The criteria presuppose a `dns_sd` resolver that
the Requirements and Open Questions still treat as undecided, and the teardown
requirement is not tested for the hung-daemon stall that the Technical Notes
describe. The remaining findings are smaller gaps in thresholds, observations
and guard coverage.

**Strengths**:

- The criteria define what 'red' means and name the wrong implementation that
  must fail (for example `no_hickory_dns()` for teardown, or hickory turned off
  on every target), so the tests cannot pass vacuously.
- The lookup policy test takes its expectation from `RUNNER_OS` rather than the
  build's `cfg`, with explicit skip and fail behaviour, so a wrong predicate is
  detectable.
- The teardown and lookup-bound criteria give concrete numbers (500 ms
  deadline, 1 s drop, a production bound of at most 10 s) and a named error
  classification (`is_connect()`).
- The guard criterion lists failing and passing fixtures, runs against the
  pre-change source, and requires proof that every construction site was seen.
- The zoned-only network criterion compares builds with and without the change,
  names the evidence to attach and has a named owner.

**Findings**:

- **Criteria test a dns_sd resolver that the rest of the item leaves
  undecided** (major, high confidence; Acceptance Criteria): The Acceptance
  Criteria define 'the macOS resolver' as the `dns_sd` resolver the policy
  installs, and several criteria depend on it (per-family answers, daemon
  unreachable, the `cli/Cargo.toml` comment, `unsafe` blocks). The Requirements
  still call the mechanism 'a planning choice', and the first Open Question
  offers a detached `getaddrinfo` thread, `shutdown_background` or accepting
  the risk, without listing `dns_sd`. The fallback wording for the first
  criterion also expects the addresses 'those `getaddrinfo` returns'.
  **Impact**: An implementation that satisfies every Requirement using a listed
  option would fail or be unable to run several criteria, so a verifier cannot
  tell whether the work is done. **Suggestion**: If `dns_sd` is the decision,
  state it in the Requirements, close the first Open Question and rewrite the
  first criterion's fallback to match. If it is not decided, restate the
  affected criteria as outcomes that hold for any mechanism.
- **Teardown is not verified when the DNS daemon itself hangs** (major, high
  confidence; Acceptance Criteria): The Requirements say no system lookup can
  delay teardown, but the teardown criterion exercises only a nonexistent
  `.local` name, where the daemon is healthy and simply never answers. The
  Technical Notes say Apple's client library waits synchronously for up to 60 s
  when the daemon is hung, and point to the Assumptions for this, but the
  Assumptions do not mention it. **Impact**: Every criterion could pass while a
  hung daemon still holds up a client's drop for up to 60 s, which contradicts
  the requirement as written. **Suggestion**: Either add a criterion that uses
  a stand-in for a daemon that accepts the connection and never replies, and
  requires the drop to return within 1 s, or narrow the requirement to
  unanswered lookups and record the hung-daemon case as an accepted, explicitly
  untested risk in the Assumptions.
- **The Linux hickory criterion leaves its observation open** (minor, high
  confidence; Acceptance Criteria): The criterion that a policy-built client on
  `ubuntu-latest` resolves through hickory-dns is 'shown by an observation
  planning chooses', either a name the two resolvers answer differently or a
  seam reporting the installed lookup. These differ in strength: a seam that
  repeats the policy's own named value proves no more than the preceding
  criterion does. **Impact**: The criterion could be claimed as met by a
  self-report that does not show which resolver handled the request.
  **Suggestion**: Name the observation, or require that any seam reports the
  lookup from the built client or an actual resolution, not from the policy's
  value.
- **The unreachable-daemon criterion has no time limit** (minor, high
  confidence; Acceptance Criteria): When the DNS daemon cannot be reached, the
  criterion requires `localhost` to work and other names to fail with a
  connection failure, but sets no time for either. The Technical Notes say a
  denied socket fails at once, while an absent daemon makes Apple's library
  retry with a 1 s sleep. **Impact**: A slow fallback or a failure that arrives
  only at the lookup bound would still pass. **Suggestion**: Add a threshold,
  for example that both outcomes arrive within 1 s under the socket-denying
  sandbox, and say whether the absent-daemon case is covered.
- **No criterion covers the guard's blind spot for macOS-only code** (minor,
  medium confidence; Acceptance Criteria): The Requirements say the lookup
  policy guard fails for any non-policy client in production code and runs in
  CI on every pull request. The Technical Notes say `cli:check` runs only on
  `ubuntu-latest`, so a clippy ban would not see a client built in macOS-only
  code. The guard criterion has no fixture for that case, and the only macOS
  check is a manual `mise run`. **Impact**: The guard criterion can pass in
  full while a later macOS-only client bypasses the policy unnoticed in CI, on
  the one platform this item is about. **Suggestion**: Add a criterion that a
  non-compliant client under `#[cfg(target_os = "macos")]` fails a CI lane, or
  state in the Requirements that such code is outside the guard's CI coverage.
- **The assumption about zoned nameservers points to the wrong criterion**
  (minor, high confidence; Assumptions): The assumption that macOS's resolver
  answers through a zoned link-local nameserver says 'the sixth criterion
  verifies this'. The sixth criterion now covers answers supplied by the test
  in place of the daemon's; the zoned-only network run is the ninth.
  **Impact**: A verifier following the reference could treat a unit test with
  supplied answers as proof of the assumption the whole item rests on.
  **Suggestion**: Refer to the criterion by content, for example 'the
  zoned-only network criterion', so that reordering cannot break the link.
- **The zoned-only network check does not state its Linear precondition**
  (suggestion, low confidence; Acceptance Criteria): The zoned-only network
  criterion expects `accelerator work sync --preview` to list the Linear team's
  issues, but does not say what state the team and local work items must be in.
  If a preview shows only pending changes, a fully synchronised workspace might
  list nothing. **Impact**: A successful resolution could produce output that
  does not clearly meet the criterion, on a network setup that is awkward to
  recreate. **Suggestion**: State the precondition (for example, at least one
  remote issue not yet synchronised), or define the pass as exit 0 with output
  that shows a response from Linear.

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity, Completeness, Dependency, Scope, Testability**: mechanism both
  undecided and decided, and the `dns_sd` resolver without a requirement —
  Resolved: the decision is recorded and the Requirements describe the resolver
- 🟡 **Clarity, Testability**: hung daemon against the teardown requirement —
  Resolved: the requirement covers lookups waiting for an answer, and the hung
  daemon is a stated assumption and an open question with a default
- 🔵 **Clarity, Completeness, Dependency, Testability**: stale PP-1081
  statements and criterion numbers — Resolved
- 🔵 **Clarity**: `cli/Cargo.toml` comment wording, bounded or unbounded
  lookup, and zone terminology — Resolved
- 🔵 **Dependency**: zig toolchain and sibling items — Resolved
- 🔵 **Testability**: unreachable-daemon time limit and Linear precondition —
  Resolved
- 🔵 **Testability**: Linux observation left open — Partially resolved: the
  observation must come from a lookup, but no record is named
- 🔵 **Scope, Testability**: guard separable, and blind to macOS-only code —
  Partially resolved: the blind spot is stated, and the split is conditional

### New Issues Introduced

- 🟡 **Clarity**: The "decorates" option contradicts the guard's ban on making
  a builder
- 🟡 **Testability**: Deferring the guard removes the only proof that all six
  clients use the policy
- 🔵 **Clarity, Scope**: Whether the guard is in scope depends on a planning
  result
- 🔵 **Clarity**: "Every reqwest client" is contradicted by the page fetcher;
  "the user" and "Toby Clemson" both name the decision-maker
- 🔵 **Clarity, Completeness**: `last_updated` predates the body
- 🔵 **Completeness**: Probe findings have no retained source (suggestion)
- 🔵 **Dependency**: The two checks that come before implementation, and the
  follow-on work, are missing from the Dependencies
- 🔵 **Scope**: No delivery sequence; the crate is named for a wider purpose;
  the parent epic's themes do not mention DNS (suggestions)
- 🔵 **Testability**: "Saw every construction site" has no defined check; no
  check that the exemption is the only one; the teardown and lookup-bound
  tests can pass without a waiting lookup; the denied-socket test names no
  runner; the first criterion does not cover both client kinds

### Assessment

The two designs are gone and one major finding remains in each of clarity and
testability, both about the guard. A fixture check with clippy settles them:
its method and type bans together flag every rejected form, so the guard can
stay in this item without a condition. Another pass is needed after the fixes.

## Re-Review (Pass 3) — 2026-12-30

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Clarity**: "decorates" option against the guard's ban — Resolved: the
  policy hands out the builder
- 🟡 **Testability**: deferring the guard removes the proof for all six
  clients — Resolved: the guard stays, and a separate criterion covers the six
- 🔵 **Clarity, Scope**: guard conditional on a planning result — Resolved: a
  fixture check settled the mechanism
- 🔵 **Clarity**: "every reqwest client", and who "the user" is — Resolved
- 🔵 **Clarity, Completeness**: `last_updated` predates the body — Still
  present: it changes with the status, through `/update-work-item`
- 🔵 **Completeness**: probes without a source — Resolved: the Technical Notes
  say how they were run
- 🔵 **Dependency**: early checks and follow-on work — Resolved
- 🔵 **Scope**: delivery sequence — Resolved. Crate name and parent epic: kept
- 🔵 **Testability**: vacuous passes, runner for the denied-socket test, both
  client kinds, the single exemption — Resolved

### New Issues Introduced

- 🟡 **Testability**: No criterion checks that the real daemon reports absent
  names and families
- 🔵 **Testability**: The no-fallback check can pass with a fallback; no
  fixture for `default()` on the policy's own client name; one-off checks name
  no evidence; no alternative if hickory logs no event; split DNS is claimed
  and not verified; no criterion for "no new dependency"
- 🔵 **Clarity**: The policy's definition omits the client type name; "exactly
  one place" has two readings; the absent daemon and the first criterion's
  fallback name are not covered where they are referred to; "shutdown risk"
  and the daemon's name are not introduced
- 🔵 **Completeness**: The `default()` question is missing from the Open
  Questions
- 🔵 **Dependency**: `sandbox-exec` is not listed; the zoned-only network's
  availability is unknown; users affected by the search-domain change are not
  named
- 🔵 **Scope**: The guard could be delivered separately; kind and parent
  (suggestions)

### Assessment

One major finding is below the threshold of two, so the item is acceptable. The
major finding is worth fixing all the same: an implementation that left out the
flag for negative answers would pass every criterion and fail for every
IPv4-only host. It and the minor findings were addressed after this pass,
except the guard's separate delivery, the kind and the parent, which stay as
they are. Those last edits have not had a further pass.
