---
type: "pr-description"
id: "356"
title: "[PP-1084] Raise the macOS system resolver follow-up to PP-1081"
date: "2026-12-28T02:10:00+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-1084"
parent: "work-item:PP-1084"
relates_to: ["work-item:PP-1081", "work-item:PP-860"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/356"
pr_number: 356
tags: ["work-items", "dns", "macos"]
revision: "84bb86566fa3eba8716b6a23834211e6c785e5d8"
repository: "accelerator"
last_updated: "2026-12-28T02:10:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-1084] Raise the macOS system resolver follow-up to PP-1081

## Summary

This PR adds work item PP-1084 and its review. It plans no code and
implements none. PP-1084 is the follow-up raised in review of PR #355
(PP-1081), as decided on 2026-12-28. On macOS, the reqwest clients that
do not need a bounded lookup should resolve through the system resolver,
not hickory-dns. Only the web page fetcher keeps hickory, through
`DnsHostResolver` and `PinnedResolver`.

The reason: hickory-resolver 0.26.4, which PR #355 brings in, keeps a
zoned link-local IPv6 nameserver as a bare `fe80::…` address, with its
zone removed, and macOS cannot route to that. On a network where that is
the only nameserver, the system configuration now loads, so reqwest
0.13.5 never falls back to Google public DNS. The Linear, Jira and
Shortcut clients, Linear uploads, the scholarly `HttpTransport` and the
launcher's binary fetcher then fail to resolve anything. Under 0.26.3
they still resolved.

## Changes

- `meta/work/PP-1084-macos-http-clients-resolve-hosts-through-the-system-resolver.md`:
  the task, parented under PP-860 (Rust CLI Consolidation and Hardening)
  and related to PP-1081. It records:
  - the probe evidence, using documentation addresses only
    (`fe80::1%en0`, `198.51.100.1`)
  - the six affected builders
  - a macOS-only shared host lookup policy keyed on
    `target_os = "macos"`, so the musl builds keep hickory
  - a lookup policy guard over `cli/` production code
  - the release order relative to PP-1081
  - the shutdown risk: `getaddrinfo` on a tokio blocking thread is not
    cancelled, and dropping a runtime waits for it, so a stalled system
    lookup could delay the command's exit past every request deadline.
    The item requires the design to bound teardown and leaves the
    mechanism to planning and the user as an open question
  - that the web page fetcher stays unable to resolve on zoned-only
    networks until upstream hickory #3713 lands
- `meta/reviews/work/draft-gkyqkm-…-review-1.md`: the five-lens review
  across three passes. Pass 1 and pass 2 returned REVISE. Pass 3 returned
  COMMENT, with one major finding that was then fixed. The PR review
  (review 6524671234) then corrected the request-deadline assumption at
  teardown and tightened the lookup policy guard: overrides rejected
  before or after the policy, `ClientBuilder::default()` covered, every
  construction site accounted for, the non-macOS branch pinned
  behaviourally, and clippy `disallowed-methods` recorded as the
  preferred mechanism. The file keeps its
  draft-ID name; its `target` and `work_item_id` point at PP-1084.
- `.accelerator/state/integrations/linear/last-sync.json`: records the
  push that promoted `draft-gkyqkm` to PP-1084. The only change is the
  new PP-1084 entry; no other item's state changes.

## Context

- Follow-up to PR #355 / PP-1081 (Host Lookups Fail When a System
  Nameserver Is a Zoned Link-Local IPv6 Address).
- Upstream: hickory-dns issue #3713 (keep the scope id of a link-local
  nameserver).
- The `cli/Cargo.toml` reqwest comment explains that `hickory-dns` was
  chosen so DNS resolves under musl. That is why the change is limited
  to macOS.

## Testing

- [x] `accelerator corpus frontmatter validate` passes for the review.
- [ ] `accelerator corpus frontmatter validate` for the work item reports
  one `DANGLING-REF`: `relates_to: work-item:PP-1081`. PP-1081 exists only
  on PR #355's branch, so the reference resolves once #355 merges.
- [x] The Linear push preview, then the push, promoted the draft to
  PP-1084. The promotion rewrote only the ID, the `external_id`, the
  `aliases` and the H1, so no quoted prose needed restoring (PP-1077).
- [x] `last-sync.json` gains the PP-1084 entry and nothing else.

## Notes for Reviewers

- Merge #355 first, or with this PR, so that the `relates_to` reference
  to PP-1081 resolves.
- PP-1084 records the release order as prose, not as a `blocks` edge: it
  should ship in the same release as PP-1081, or before it. A matching
  note on PR #355 would make that order visible to whoever releases
  PP-1081.
- The item's status stays `draft`. Moving it to `ready` is a separate
  decision.
