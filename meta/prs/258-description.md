---
type: "pr-description"
id: "258"
title: "[PP-891] Tier DOI-cited web sources by their Crossref venue, not by doi.org"
date: "2026-11-23T01:34:16+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-891"
parent: "work-item:PP-891"
relates_to: ["work-item:PP-888", "work-item:PP-897", "work-item:PP-936", "work-item:PP-1013"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/258"
pr_number: 258
tags: ["research", "research-cli", "queue", "crossref", "web-profile", "config"]
revision: "fcd5752db3bb3284eed3744998236db9ecf59ee1"
repository: "accelerator"
last_updated: "2026-12-10T02:10:28+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-891] Tier DOI-cited web sources by their Crossref venue, not by doi.org

## Summary

The web profile tiered a `https://doi.org/…` link by its domain, so
peer-reviewed papers were recorded with the venue `doi.org`. This PR adds
`accelerator research fetch doi metadata '<DOI>'`, which reports the venue,
publisher and any retraction Crossref holds for a DOI, and can say whether
the DOI is tied to the page that cites it. The web profile tiers any source
cited by DOI by that venue, never by the resolver. To pace the new Crossref
calls, the arXiv-only fetch queue becomes an engine shared by every queued
service.

## Changes

### CLI: `fetch doi metadata`

- **Command.** `fetch doi metadata` accepts a bare DOI, a `doi:` DOI, or a
  `doi.org` or `dx.doi.org` URL.
- **Output for a journal or proceedings article.**
  `{"status":"ok","metadata":{"publisher":…},"venue":…}`, where `venue` is
  the first container title. A first title that is not text is no venue.
- **Output for other records.** Any other Crossref type prints no `venue`.
  A DOI Crossref holds no record for (a 404) prints
  `{"status":"ok","metadata":{}}`.
- **Retractions.** A work a retraction, withdrawal or removal notice updates
  (Crossref's `updated-by`, Retraction Watch's among them) also prints
  `"retracted":true`.
- **`--page 'URL'`.** Ties the DOI to the page citing it when the page's
  registrable domain, from the Public Suffix List, is one the record's
  `content-domain` names or, failing that, one `doi.org`'s redirects lead
  to, each hop admitted as a `web metadata` hop is. The output then carries
  `"tied":true`; an untied page prints neither venue nor publisher. This
  ties PLOS, Elsevier, ACM and Nature pages to their own DOIs.
- **Crossref's responses.**
  - A `429` is retried, honouring `Retry-After` for every process in the
    project; so is a `5xx`'s `Retry-After`, as a deferral every caller
    honours, while the call itself sleeps no more than the 3/6/12 s backoff
    in its serving slot.
  - A `5xx` or a transport failure is retried.
  - Any other `4xx`, an unfollowed redirect, or a body that cannot be read
    ends as `unavailable` with `upstream_error`. An unreadable body writes
    one warning naming the DOI and why, including a body past the 8 MiB cap.
  - When Crossref advertises tighter limits than a pool is paced to
    (`x-rate-limit-*`, `x-concurrency-limit`), the call writes one warning.
- **Exit codes.** No upstream answer exits non-zero. Exit 2 is a usage
  error before any request: `E_DOI_MALFORMED`, `E_DOI_PAGE_MALFORMED`,
  `E_DOI_TICKET_*`, or `E_RESEARCH_USAGE` (such as `--limit`, or `--page` on
  another family). Exit 1 is a local fault before the request: no enclosing
  project, a configuration file that cannot be read, or an HTTP client that
  cannot start.
- **Tickets.** A DOI ticket matches its call whatever the DOI's letter case.
  A ticket re-presented after `crossref.mailto` changed which pool serves
  the call joins that pool afresh, with one warning naming the pool that
  issued it.
- **Warnings.** Every degraded but survivable condition (pacing without
  the lock, an unreadable state or record, a ticket from the other pool, a
  stricter advertised limit) is now a `warning:` line, which the web
  profile relays to the person running the research; the per-call
  summaries are unchanged.

### Queue engine (`research`, `research-adapters`)

- **Services.** `Service` is `Arxiv | Crossref(Public | Polite)`. Each
  service declares its pacing (`Pacing { interval, spaced_from }`), its
  `source`, its ticket family, its `state_directory` and the `label` its
  diagnostics open with. The queue path and retry loop are a shared
  `queued` engine returning `Queued<T, B>`.
- **Bindings.** What a ticket was issued for is now a `Binding` trait each
  family's request implements (`ArxivRequest`, `Doi`), with its own
  arguments. The queue, its rejections and `Queued` are generic over it, so
  a DOI queue cannot be handed an arXiv call, and each family stores its
  call in a ticket's record in the same fields as before.
- **Turns.** A family's turn answers `Answered<T>` (served or unavailable)
  or runs out of budget; `Verdict` and `Settled` take the failure type, and
  Crossref's is `Infallible`.
- **Serving slots.** A ticket is served while fewer than `slots` unended
  tickets are ahead of it. Each slot is a `serving-<i>.lock`. A ticket whose
  own lock or record fails is served without the front rule, bounded still
  by its slot and pacing, at a cost only to fairness.
- **Pacing.** A short-lived `pacing.lock` guards the state; a caller
  reserves a send time, sleeps outside the lock, then confirms against the
  last actual send and any deferral. The lock is polled, never blocked on,
  within the call's deadline. Only a pool of more than one slot keeps a
  reservation cursor. The state is kept in `pacing-v1`, so a release that
  stores another shape keeps its own file.
- **Spacing per service.**
  - arXiv keeps 3 s from the previous finish.
  - Crossref spaces from the previous start: 210 ms with one slot (the
    public pool, 5/s) or 110 ms with three (the polite pool, at most 10/s,
    leaving each gap 10 ms for the work between stamping a send and its
    leaving).
- **Admission.** A waiting call lists its queue again only when the
  directory changed or its listing is a second old.
- **State location.** All queue and pacing state is under
  `<paths.tmp>/research/services/<service>/`.
- **Upgrade overlap.** A ticket from the previous release, or one another
  family issued, is rejected with `E_<FAMILY>_TICKET_MISMATCH`. While
  serving, the arXiv gate also takes the legacy `arxiv.lock` as a companion
  lock. PP-1013 retires both after the next stable release.
- **Ports and dependencies.** The engine's ports, the decoders and
  `RegistrableDomains` among them, live in `sources::ports`. A `cli/pup.ron`
  rule, `research_never_reaches_the_fetch_workflow`, refuses any research
  module an import of `fetch`, and `super::` imports, which pup cannot
  resolve.

### Config: `crossref.mailto`

- **Polite pool.** The open setting `crossref.mailto` moves calls to
  Crossref's polite pool. The address travels only in the `User-Agent`.
- **Resolution.** `ACCELERATOR_CROSSREF_MAILTO`, then `config.local.md`,
  then `config.md`; the first non-blank value wins, through a generic
  `open_value` ladder in `config`.
- **Implausible value.** The call goes to the public pool with one
  `warning:`. It never falls through to a lower rung: the highest non-blank
  rung is the address the user chose, and a blank value is how a rung
  defers. The warning quotes at most 80 characters, each outside visible
  ASCII escaped.
- **Unreadable file.** Fails the call, as it fails every other setting.
- **Credential marker.** A plaintext credential is `Trust::Credential`, and
  consent is asked of the trust directly, so a credential can never reach
  the open ladder.

### Skills and docs

- **Web profile.**
  - A resolver URL is `WebFetch`ed for its landing host, then runs
    `fetch doi metadata` on itself. A refused fetch leaves the landing host
    unknown, never the node denied.
  - A page that declares a DOI runs `fetch doi metadata 'DOI' --page 'URL'`
    and takes the DOI's venue only when it prints `"tied":true`.
  - Tiering: a retracted work is cited `tier-3 (retracted)`; a venue is
    tier-1 (an article in a journal or proceedings its registrant names,
    unvetted for review); a publisher alone tier-2; otherwise the landing
    host by the domain rules; with none known, no venue at tier-3.
  - Waiting, warnings, every `E_*` exit and the combined metadata block
    each have their handling, with six worked examples.
- **`research-topic` and the finding outputter.** Recovery rows cover DOI
  tickets and the `crossref.mailto` warnings; a metadata block may come
  from several CLI commands.
- **Docs.** `research.md` documents `doi metadata`, `--page`, retractions,
  the pacing, the exit codes and the limits; `/configure` documents
  `crossref`; `CHANGELOG.md` records the command, the setting, the tiering
  and the state move.

### Tests and tooling

- **arXiv characterisation first.** arXiv's queue behaviour was pinned in
  black-box CLI tests, with a fixture from the previous release's queue,
  before the engine refactor.
- **Real-time proof.** Rate and spread are separate tests. The per-second
  limits, exact on the gate's recorded sends, are never retried; the
  spread and prompt-resume bounds run alone with two retries, and a failed
  spread lists every gap. A unit test fails when a nextest override names
  a test that does not exist, or retries a rate check.
- **Dependencies.** `psl` (the Public Suffix List, compiled in) is new, and
  `serde_json` moves to 1.0.157 for RUSTSEC-2026-0649 and -0650.

## Context

- Work item: `meta/work/PP-891-tier-doi-links-by-venue-not-resolver.md`
- Plan: `meta/plans/2026-11-21-PP-891-tier-doi-links-by-venue-not-resolver.md`
- Validation:
  `meta/validations/2026-11-21-PP-891-tier-doi-links-by-venue-not-resolver-validation.md`
- Research:
  `meta/research/codebase/2026-11-20-PP-891-tier-doi-links-by-venue-not-resolver.md`
- Follow-up: `meta/work/PP-1013-retire-the-previous-release-s-arxiv-lock-and-queue-listing.md`

## Testing

- [x] After the review-deck response: `mise run check` exits 0, and
      `mise run test:unit` passes every lane: 8848 of 8848 CLI tests (CLI
      line coverage 94.51% after `cargo llvm-cov clean --workspace`), 6168
      task tests. The bare `mise run` was not rerun.
- [x] On the tip with the second review's response, the bare `mise run`
      exits 0: 8844 of 8844 CLI tests, CLI line coverage 94.52%.
- [x] Live, `fetch doi metadata --page` tied PLOS, ScienceDirect, ACM and
      Nature pages to their own DOIs and refused a Nature DOI on a Wikipedia
      page; a 1998 Lancet page, whose record names no content domain, did
      not tie (recorded in the work item).
- [x] A live web-profile run on this branch's build (recorded in the work
      item) cited Wakefield 1998 as `tier-3 (retracted) — The Lancet`, took
      Crossref venues for The Lancet and BMJ, tied PubMed Central pages
      whose DOIs resolve there, and left an untied PubMed Central copy at
      its own domain.
- [x] Live checks against Crossref: a Cell article's record names
      `sciencedirect.com` in its content domains; the Wakefield 1998 record
      carries a Retraction Watch `retraction`; the public pool advertises
      `5` per `1s` with concurrency `1`.
- [x] Earlier: the bare `mise run` exited 0 at `a58a1203`, and the closing
      web-profile run recorded each ACM DOI's proceedings at tier-1,
      `arxiv.org` at tier-2 and `Nature` at tier-1.

## Notes for Reviewers

- **Reviews.** `meta/reviews/prs/258-review-1.md` (verdict `COMMENT`), then
  a second review whose findings the commits after `ff818d3` address, then
  a review deck at `f00264d` whose findings the commits after `46722f3`
  address: `RegistrableDomain` gets a module of its own so `ports` and
  `tie` no longer import each other (D-05); a partial retraction is pinned
  as leaving a work standing, since Crossref's schema has no reinstatement
  (P-doi-08); a send is logged after its request (P-pacing-04); a finish
  that cannot take the lock names its lost `Retry-After` (P-pacing-05);
  the override guard counts only `#[test]` functions (P-proof-06); and the
  doc comments, changelog, `Denied` outcome and work-item criteria are
  corrected (P-doi-07, P-profile-04, P-profile-09, P-proof-05, P-proof-07).
  P-doi-01 was already resolved: the decoder keeps a non-text first
  container title in place.
- **Where to start.** The pacing domain (`cli/research/src/sources/pacing.rs`)
  and the file gate (`cli/research-adapters/src/pacing.rs`) hold most of the
  risk; the tie is `cli/research/src/sources/tie.rs` with the redirect chain
  in `sources/web/fetch.rs`.
- **Accepted risks.**
  - Old and new releases keep separate pacing state during the overlap.
  - Crossref limits apply per IP, but pacing is coordinated only per
    project.
  - A filesystem that cannot `flock` paces without the lock, with a
    warning.
  - A Crossref venue is tier-1 without any vetting of peer review. Telling
    reviewed journals from predatory ones needs a journal-quality source,
    which is a feature of its own (P-profile-04).
  - The serving slot is held through a backoff with no `Retry-After`, so a
    hint-less 5xx or transport failure can hold the public pool's only
    slot for up to 21 s. Releasing it mid-call means leaving and retaking
    the queue place; `meta/notes/2026-11-23-release-the-serving-slot-during-backoff.md`
    leaves that to data (R1-12, R1-34).
  - A page is tied by registrable domain, so a user upload on a host the
    Public Suffix List does not split is tied to its host's DOIs. Exact
    landing URLs would untie the PLOS and ScienceDirect pages (P-doi-06).
  - A resolver URL's landing host is the first redirect, so one Crossref
    cannot serve can record a redirector such as `linkinghub.elsevier.com`
    under rule 4 (P-profile-02).
- **Left as they are.** `UnreadableContact` (`main.rs`) is reachable only
  if the config becomes unreadable between two reads; a unit test pins it
  over a fake (P-contact-04). Closing `Service::ALL`'s last gap needs a
  derive or a macro, out of proportion for three variants (P-services-01).
  The `# Errors` sections in `loopback.rs` are required by clippy's
  `missing_errors_doc` (R1-58).
- **Releases.** Phases 4–7 should ship in one release: the command is
  unused until the profile text calls it.
- **Incidental changes.** `.accelerator/state/integrations/linear/last-sync.json`
  is Linear sync state; `meta/reviews/` holds the work-item and plan reviews.
