---
type: "work-item"
id: "PP-1151"
external_id: "PP-1151"
aliases: ["draft-g9by16"]
title: "The research pacing tests measure the machine, not the pacing"
date: "2027-01-01T18:35:38+00:00"
author: "Toby Clemson"
producer: "create-work-item"
status: "ready"
kind: "bug"
priority: "high"
parent: "work-item:PP-1024"
relates_to: ["work-item:PP-891", "work-item:PP-1120"]
tags: ["research", "tests", "flakes", "ci"]
last_updated: "2027-01-01T18:35:38+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1151: The research pacing tests measure the machine, not the pacing

**Kind**: Bug
**Status**: Ready
**Priority**: High
**Author**: Toby Clemson

## Summary

Tests of how `accelerator research fetch` spaces its requests fail now and
then although the spacing is right. They judge when a request arrived at the
mock server, or how soon a call woke up, and a busy machine changes both. A
known list of these tests is re-run on sight, so a red result no longer means
a wrong change. The tests should judge what the client decides: the send times
it records and the waits it asks for.

## Context

- **Latest failure.** `a_killed_calls_request_still_spaces_the_next` failed in
  the Ubuntu unit job 164664922985 of PR #426, which changes only Python: the
  two requests arrived 2.961716453 s apart, and the test demands 3 s.
- **The tests re-run on sight.** They are that test, in
  `cli/research-cli/tests/arxiv_pacing.rs`, and three in
  `cli/research-cli/tests/fetch_doi.rs`:
  `public_pool_calls_start_without_needless_waits`,
  `polite_pool_calls_start_no_more_than_ten_a_second` and
  `each_pool_keeps_to_its_own_limits_when_both_are_busy`.
- **How often.** They failed 11 unit jobs between 20 December 2026 and
  1 January 2027. The killed-call test failed five of them, on Ubuntu and
  macOS, with gaps of 2.65 s to 2.99 s. The public one failed one job, on
  three tries in a row. The other two failed five, all on macOS, and every
  time on a joined line in the request log; neither has failed since PP-1120
  was merged.
- **Retries hide it too.** `cli/.config/nextest.toml` retries four tests of
  `fetch_doi` twice, among them the public one above.

## Requirements

### Cause of each failure

| Test | Cause |
|------|-------|
| `a_killed_calls_request_still_spaces_the_next` | It measures the gap between two arrivals. The client spaces two sends, by 3.1 s. When the first request takes over 100 ms longer to arrive than the second, the gap between arrivals is under 3 s |
| `public_pool_calls_start_without_needless_waits` | It allows each send 100 ms beyond its interval for the hand-off to the next call. A busy machine needs longer, though no call asked to wait longer |
| `polite_pool_calls_start_no_more_than_ten_a_second` and `each_pool_keeps_to_its_own_limits_when_both_are_busy` | Already cured on `main`. They measured arrivals until PP-891 changed them to the recorded sends, and could read two joined lines of the request log until PP-1120. What they assert now follows exactly from the recorded sends |

### Whether the product is right

- **When a call ends normally, yes.** The next request is spaced from the
  moment the previous response had been read, which is later than its arrival.
  arXiv can therefore never see two requests less than 3 s apart, however
  slow the network is.
- **After a killed call, not strictly.** Nothing records that arXiv saw the
  killed call's request, so the next is spaced from the recorded send, plus a
  margin of 100 ms. If the lost request took over 100 ms longer to reach arXiv
  than the next one does, arXiv sees less than 3 s between them. Name lookup
  and the TLS handshake fall inside that time. The same holds for a call that
  could not record its finish before its deadline.
- This is a small, deliberate risk and is not changed here. The proposal is
  under Technical Notes.

### The fix must

- Judge the killed call's spacing by the last send in the stored pacing state,
  read before and after the next call, and demand the whole 3.1 s.
- Judge "no needless wait" by the waits each call asks for. A wait may be one
  admission poll; any other may not end after the moment its send was allowed.
  In the polite pool that moment is later by one interval for each other slot,
  whose holder may have reserved a send first.
- Make the same correction to the other tests in `arxiv_pacing.rs`,
  `arxiv_queue.rs` and `fetch_doi.rs` that set an upper limit on real time for
  a send. These three files are the real-time tests meant below.
  `arxiv_queue_stress.rs` is left out, for the reason under Technical Notes.
- Count the polite pool's requests in flight at the server, and answer none
  until three have met, rather than infer the count from arrival times.
- Hold each pool's requests to the earliest they may arrive after the calls are
  released. Delay can only make a request later than that.
- Remove the retries from `fetch_doi`. Add no retry, no skip and no wider
  tolerance, and remove no test.
- Leave what the released binary does unchanged.

## Acceptance Criteria

- [ ] Given a mock server that sees the first request 300 ms late, when the
      killed-call test runs, then it fails as it was and passes as fixed.
- [ ] Given a mock server that sees every request 300 ms late, when the two
      "without needless waits" tests and the two "resumes promptly" tests run,
      then `public_pool_calls_start_without_needless_waits` fails as it was,
      and all four pass as fixed.
- [ ] Given each of these faults in the product, one at a time, when the
      real-time tests of `research-cli` run, then at least one fails:
      - no margin after a killed call, and one that is 1 s too long;
      - an arXiv interval of 2.9 s;
      - a killed call's send not counted;
      - arXiv spaced from the send although the call finished;
      - sends recorded as spaced but sent at once;
      - Crossref's public pool spaced from the finish;
      - an interval of 260 ms and of 150 ms for the public pool (210 ms today),
        and of 200 ms and of 90 ms for the polite pool (110 ms today);
      - four polite slots, and two;
      - a deferral 1 s too long, and one not shared with other calls;
      - a call that takes a free turn only after three more admission polls.
- [ ] Given 200 busy processes on the machine, when the tests of `research-cli`
      run 20 times through `mise run test:unit:cli`, each run limited to 10
      minutes, then none fails and none is retried.
- [ ] `cli/.config/nextest.toml` retries no test of `research-cli`.
- [ ] No file that is compiled into the released binary changes what it does:
      the only source changed is behind the `test-loopback` feature.
- [ ] `mise run fix` changes nothing, and `mise run check` and the bare
      `mise run` exit 0.

## Open Questions

None.

## Dependencies

- Blocked by: none.
- Blocks: none. The list of tests that are re-run on sight is kept outside the
  repository, in the coordinator's merge script. The coordinator removes these
  four from it once this is on `main`.

## Assumptions

- The wall clock is not stepped during a test. Pacing works on the wall clock,
  because calls in separate processes share it.

## Technical Notes

- **Proposal for a killed call.** The next call holds the serving lock, which
  the system frees only when the killed call is gone. Counting the 3 s from
  the moment the next call takes that lock, rather than from the recorded
  send, would leave only the last packets' travel time uncertain. It costs up
  to 3 s more, and only after a killed call.
- Arrival times stay in the tests whose lower limit follows from them: the
  next request cannot be sent before the previous response was read, and the
  response cannot leave before the request arrived.
- `arxiv_queue_stress.rs` still limits how long arXiv may stand idle in real
  time. It takes minutes, runs only when asked for, and is in no CI lane.

## Drafting Notes

- One item for all the tests, because they share one cause: a limit on time
  that the machine, not the client, decides.

## References

- CI: job 164664922985 (PR #426)
- Related: PP-891, PP-1120
