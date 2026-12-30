---
type: "pr-description"
id: "378"
title: "[PP-1084] First phase: prove what system DNS tests can do on the macOS runner"
date: "2026-12-30T03:39:31+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1084"
parent: "work-item:PP-1084"
relates_to: ["work-item:PP-1081"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/378"
pr_number: 378
tags: ["cli", "dns", "macos", "http"]
revision: "97a0127257100a7b087cbde3ab21c1e38d23e94d"
repository: "accelerator"
last_updated: "2026-12-30T06:05:45+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1084] First phase: prove what system DNS tests can do on the macOS runner

## Summary

PP-1084 moves the CLI's HTTP clients on macOS from hickory-dns to the system's
own name lookup, in seven phases. This PR is the first: it adds test helpers,
and tests which show that a `.local` name registered on a Mac is answered there
and that a sandbox can cut a program off from the system's DNS daemon. It also
carries the refined work item, the research, the plan and their reviews. No
product code changes, and **PP-1084 stays open** until its last phase.

## Results on `macos-latest`

The later tests depend on both checks working on GitHub's runner, not only on a
developer's Mac. This PR's own CI is that evidence. **Both checks passed on two
runs of the job**, so Phase 3, which builds the resolver, can start.

| Check | [Run 1][run-1] | [Run 2][run-2] |
|---|---|---|
| A registered `.local` name is answered | passed | passed |
| A sandboxed program is refused by the DNS daemon | passed | passed |

The two runs are attempts 2 and 3 of the same workflow run, both at `97a01272`.
In each, all 18 `system_dns` tests ran and passed, and none was skipped. The
runner's configuration is unchanged and no retries were added.

[run-1]: https://github.com/atomicinnovation/accelerator/actions/runs/52676941488/job/163047489388
[run-2]: https://github.com/atomicinnovation/accelerator/actions/runs/52676941488/job/163056173903

## Changes

- **Test helpers** (`cli/http-test-support/src/system_dns.rs`, macOS only):
  - `system_lookup` asks the system for a name through `/usr/bin/dns-sd` and
    reports each address family as addresses, "no such record" or silence, or
    the whole lookup as refused. Silence counts only when a control lookup of a
    `.invalid` name, over the same wait, was answered.
  - `RegisteredHost` registers a unique `.local` name, on this machine only,
    until it is dropped. If the name is not answered within 10 s, it fails with
    the last lookup and what the registering `dns-sd` printed.
  - `denied_the_daemon` runs a program under a `sandbox-exec` profile that
    blocks only the DNS daemon's socket.
- **Tests** (`cli/http-test-support/tests/system_dns.rs`, macOS only): nine
  tests against the real daemon. Besides the two checks above, they cover the
  answers the later phases rely on: an unregistered `.local` name is met with
  silence, a nonexistent name elsewhere gets "no such record", and a name with
  only an IPv4 address gets silence for IPv6. Nine unit tests cover how `dns-sd`
  output is read, a lookup that never asks the daemon, and the pause between
  refused lookups.
- **`cli/.config/nextest.toml`**: nextest ends any test in the `system_dns`
  binary after 60 s, because a call into the daemon can block where the test
  cannot interrupt it.
- **Documents**: PP-1084 is refined around Apple's `dns_sd` API and marked
  ready, with new codebase research, a seven-phase plan, and reviews of the item
  and the plan that both ended at COMMENT.

## Context

- Work item:
  `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`
- Plan: `meta/plans/2026-12-30-PP-1084-macos-system-resolver.md`
- Research: `meta/research/codebase/2026-12-30-PP-1084-macos-system-resolver.md`
- The problem: since PP-1081, hickory drops the zone from a link-local IPv6
  nameserver such as `fe80::1%en0`. On a network with no other nameserver, these
  clients cannot resolve any host.

## Testing

Run on a Mac, after the changes from the first review:

- [x] `mise run fix` exits 0 and changes nothing
- [x] `mise run check` exits 0
- [x] `mise run test:unit:cli --filter 'package(http-test-support)'`: 38 passed,
  none skipped, five times in a row
- [x] Both checks pass in the `test-unit` job on `macos-latest`, on two runs

The full `mise run` was not repeated after the rebase or the review changes. The
plan records it as passing before them.

## Notes for Reviewers

- **Failing instead of passing by accident**: the tests assert silence, so
  `system_lookup` panics on any `dns-sd` answer it cannot read, and on silence
  when its control lookup was not answered. The sandbox test first makes the
  same lookup without the sandbox, as a control.
- **What the control cannot show**: it runs in a second `dns-sd`. If only the
  first one stalls, the lookup still reads as silence.
- **Sandbox skips**: `sandbox-exec` does not work inside another sandbox. The
  helper then skips on a developer's machine, printing the reason, and panics
  when `CI` is set.
- **Sandbox path**: the profile must name `/private/var/run/mDNSResponder`. A
  rule for `/var/run/mDNSResponder` is accepted and blocks nothing.
- **Decisions still open in the plan**: three questions are the user's, and the
  plan follows a default for each: whether the web page fetcher also moves
  (no), whether a hung DNS daemon is an accepted risk (yes), and what to do when
  one address family stays silent (wait 2 s, then use what was found). None
  affects this phase.
- **Linear sync record**: this PR does not touch
  `.accelerator/state/integrations/linear/last-sync.json`. A later PR updates it
  for all open PRs together.
