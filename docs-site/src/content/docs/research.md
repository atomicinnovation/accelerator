---
title: Research CLI
---

`accelerator research` is the sub-binary `/accelerator:research-topic` uses
to reach the scholarly literature. `research fetch` queries OpenAlex, arXiv
and Crossref. Its OpenAlex and arXiv calls return normalised records, each
carrying a reputation tier the CLI derives; through `web metadata` it reads
the metadata a public page declares about itself, and through
`doi metadata` it reports the venue and publisher Crossref holds for a DOI,
never a tier. `research guard` is a `PreToolUse` hook
that confines the researcher agent to that fetch and to writing its own
finding. `research topic` reads a topic's set on disk. Each is plumbing: the
source profiles invoke `research fetch` through fenced command blocks (see
[Anatomy of a skill invocation](internals.md#anatomy-of-a-skill-invocation));
`conduct` calls `research topic outstanding`; `report` calls `research topic
report-path`; `conduct`, `synthesise`, `finalise` and `report` call `research
topic counts`; `ask` and `report` call `research topic consultable`; and Claude
Code runs `research guard` on every tool call that could run a command or write
a file.
Running `fetch` by hand is mainly useful for reproducing what a researcher saw.

| Verb                | What it does                                                         |
|---------------------|----------------------------------------------------------------------|
| `fetch`             | Search or look up scholarly records, tiered, read a page's declared metadata, or report a DOI's venue and publisher, within a 100 s deadline |
| `topic outstanding` | List a round's outstanding (focus area, profile) pairs as JSON       |
| `topic report-path` | Print the path a new report on a question takes                      |
| `topic counts`      | Print the counts a set's files give beside those it records, as JSON |
| `topic consultable` | Print whether `ask` and `report` may consult a set, as JSON          |
| `guard`             | Judge one hook call, blocking a researcher outside its confinement   |

See [Internals](internals.md#terminal-invocation) for how to reach
`accelerator` at all from a terminal; everything below assumes that's set up.

## `fetch`

```bash
accelerator research fetch openalex search 'graph neural networks' --limit 3
accelerator research fetch openalex lookup W2741809807
accelerator research fetch openalex lookup 10.1038/nature14539
accelerator research fetch arxiv search 'attention heads specialise'
accelerator research fetch arxiv lookup 2608.21129
accelerator research fetch web metadata 'https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0000308'
accelerator research fetch doi metadata 'https://doi.org/10.1145/371920.372066'
```

| Family     | `search`                                  | `lookup` accepts                                                   | `metadata` accepts |
|------------|-------------------------------------------|--------------------------------------------------------------------|--------------------|
| `openalex` | Title-and-abstract search over every work | `W123`, `https://openalex.org/W123`, or a DOI (bare, `doi:`, `DOI: `, or a `doi.org` or `dx.doi.org` URL) | — |
| `arxiv`    | Relevance-sorted search over preprints    | A new-style (`2608.21129`) or old-style (`hep-th/9901001`) ID, with or without a version | — |
| `web`      | —                                         | —                                                                  | One `http` or `https` page URL; see [`web metadata`](#web-metadata) |
| `doi`      | —                                         | —                                                                  | One DOI, bare, after `doi:`, or in a `doi.org` or `dx.doi.org` URL; see [`doi metadata`](#doi-metadata) |

Several search terms are joined with single spaces. Characters a source
reserves for its own query syntax become spaces (`,`, `|`, `!`, and `:` for
OpenAlex; parentheses, quotes, and the `AND`, `OR`, and `ANDNOT` operators for
arXiv, which then requires every remaining word), and the query is
percent-encoded as one value, so it cannot smuggle an operator or a second
parameter. A query empty once they are removed is a usage error. `--limit`
takes 1–25 and defaults to 10; a `web` or `doi` call refuses it. `--ticket`
re-presents the ticket a `waiting` arXiv or DOI call printed (see
[Output](#output)); an OpenAlex or `web` call refuses it.

**Every call finishes within 100 s of the process starting**, `web metadata`
included, whatever it is waiting on: the credential command, pacing, retries,
name lookups, and each request's own 30 s timeout all draw on that one budget. Give the call a Bash timeout of at
least 120 s. An arXiv or DOI call that prints `waiting` keeps its place across
re-presentations instead, so its result can take up to about 1,000 s from the
first call to settle.

### Output

On stdout, one line of compact JSON. An academic source that answered:

```json
{"status":"ok","records":[{"title":"…","authors":["…"],"url":"https://doi.org/10.1038/nature14539","venue":"Nature","venue_signals":{"source_type":"journal","version":"publishedVersion","is_core":true,"listed_in":["doaj"],"type":"article","is_retracted":false},"abstract":"…","tier":"tier-1","retracted":false,"withdrawn":false,"metadata":{"doi":"10.1038/nature14539","openalex_id":"W2919115771","published":"2015-05-26","accessed":"2026-10-25"}}]}
```

- `url` is `https://doi.org/<doi>` when the work has a valid DOI, else its
  OpenAlex ID; an arXiv record's is `https://arxiv.org/abs/<id>`, version
  stripped.
- `abstract` is capped at 600 characters on a word boundary.
- `venue_signals` holds the raw evidence behind the tier: the six keys above
  for OpenAlex, `journal_ref` and `doi` for arXiv.
- `metadata` maps the core keys the source supplies to their values: `doi`,
  `openalex_id`, `published` and `accessed` for OpenAlex, which has no
  `updated`, and `doi`, `arxiv_id`, `published`, `updated` and `accessed` for
  arXiv. Values take the forms in [Sources metadata](#sources-metadata), and
  `accessed` is the UTC date of the request. Its keys come in canonical
  order, which only the raw stdout bytes preserve: a JSON parser may reorder
  them.
- A `lookup` that finds nothing is `ok` with no records.
- Record fields are only ever added, so ignore any you do not know.

A source that cannot answer now:

```json
{"status":"unavailable","source":"openalex","reason":"budget_exhausted","authenticated":false}
```

| `reason`           | Means                                                                  |
|--------------------|------------------------------------------------------------------------|
| `budget_exhausted` | OpenAlex's daily budget is spent; `authenticated` says whether a key was sent |
| `rate_limited`     | Throttled past every retry; `"cause":"lock_contention"` when a queued arXiv or DOI fetch passed its 900 s cap, or a fresh one ran out of budget while the queue was unusable (a re-presented one keeps its place and waits). Either way, a call that ran out mid-retry reports that retry's reason instead |
| `upstream_error`   | Server errors, connection failures, or timeouts past every retry       |

`authenticated` appears only for OpenAlex, which is how `conduct` tells a
missing key from a spent one. A failed or unavailable call also writes one
line to stderr naming the source, verb, final status, and attempt count; a
waiting call writes one naming its position and the `--ticket` to re-present.
Neither line ever names the key.

An arXiv or DOI call that could not be served in time keeps its place in its
service's queue (see [Pacing](#pacing)); a DOI call's `source` is `crossref`:

```json
{"status":"waiting","source":"arxiv","ticket":"42-9f1c2a","position":3}
```

Re-present the same call with `--ticket 42-9f1c2a`, and repeat until the
status is no longer `waiting`.

A caller should treat any status other than `ok`, `unavailable` or `waiting`
as `unavailable`, reporting the status verbatim as its reason.

### Exit codes

| Exit | Meaning                                                          |
|------|------------------------------------------------------------------|
| 0    | `ok`, `unavailable` or `waiting` from an academic family or from `doi metadata` — the call worked; the source may not have. `ok` from `web metadata` |
| 1    | A credential refusal or a rejected request, with one `E_*` line, or a page `web metadata` could not read, with one `E_WEB_*` line; for any family, a fault before the request: no enclosing project, a configuration file that cannot be read, or an HTTP client that cannot start |
| 2    | Usage error, refused ticket, unfetchable URL or unparseable DOI, before any request is sent; only `E_<FAMILY>_TICKET_LIVE` (`E_ARXIV_TICKET_LIVE` or `E_DOI_TICKET_LIVE`) can clear without changing the call |

| Code                              | Exit | Cause                                                        |
|-----------------------------------|------|--------------------------------------------------------------|
| `E_RESEARCH_USAGE`                | 2    | Unknown family, a verb the family does not support (named with the verbs it does, as in `unknown verb 'search' (web supports metadata)`), `--limit` outside 1–25, a missing or empty query, `--ticket` on an OpenAlex or `web` call, a `web metadata` call with no URL, more than one term, or `--limit`, or a `doi metadata` call with no DOI or more than one term (`metadata needs exactly one DOI`), or `--limit`, or `--page` on any call but `doi metadata` |
| `E_WEB_URL_MALFORMED`             | 2    | A `web metadata` URL that is not a fetchable `http(s)` URL; see [`web metadata`](#web-metadata) |
| `E_OPENALEX_ID_MALFORMED`         | 2    | A `lookup` ID that is neither a `W…` ID nor a DOI            |
| `E_ARXIV_ID_MALFORMED`            | 2    | A `lookup` ID that is not an arXiv ID                        |
| `E_DOI_MALFORMED`                 | 2    | A `doi metadata` term that is not a DOI in any accepted form |
| `E_DOI_PAGE_MALFORMED`            | 2    | A `--page` that is not a fetchable `http(s)` URL             |
| `E_ARXIV_TICKET_MALFORMED`        | 2    | A `--ticket` that is not a ticket such as `42-9f1c2a`        |
| `E_ARXIV_TICKET_MISMATCH`         | 2    | A ticket presented with other arguments than it was issued for, naming that call and which arguments differ; or a ticket another family's fetch or an earlier plugin version issued |
| `E_ARXIV_TICKET_LIVE`             | 2    | A ticket another call is presenting right now; clears once that call returns |
| `E_DOI_TICKET_MALFORMED`, `E_DOI_TICKET_MISMATCH`, `E_DOI_TICKET_LIVE` | 2 | As the `E_ARXIV_TICKET_*` codes, for a ticket presented to `doi metadata` |
| `E_OPENALEX_KEY_REJECTED`         | 1    | OpenAlex refused the key; names the rung that supplied it    |
| `E_OPENALEX_UNAUTHENTICATED`      | 1    | OpenAlex refused a keyless request                           |
| `E_RESEARCH_CLIENT_ERROR`         | 1    | Any other `4xx`, an unfollowed redirect, or an arXiv error feed; for a DOI call, a `4xx` other than `404` and `429`, or an unfollowed redirect, is `unavailable` instead |
| `E_RESEARCH_UNDECODABLE`          | 1    | A response the CLI could not parse                           |
| `E_RESEARCH_TRANSPORT`            | 1    | The HTTP client could not start                              |
| `E_TOKEN_*`, `E_COMMAND_*`, `E_CONSENT_KEY_*`, `E_LOCAL_PERMS_INSECURE` | 1 | The key could not be resolved safely; see [Credentials](#credentials) |
| Any other `E_WEB_*`               | 1    | A page `web metadata` could not read; see [`web metadata`](#web-metadata) |

### Retries and deadlines

These apply to the academic families and `doi metadata`; `web metadata`
never retries, and follows its own [fetch rules](#fetch-rules).

A retryable response waits 3 s, 6 s, then 12 s between attempts, or the
server's `Retry-After` capped at 30 s. When the deadline would not admit the
next wait, an arXiv or DOI call stops early with `waiting` and an OpenAlex call
with `unavailable`. OpenAlex budget
exhaustion (`409`, or a `429` whose remaining budget is below the cost of the
request) is not retried.

An academic call follows redirects at most three times, and only within the
original `https` origin; any other redirect is a client error, so the key
never reaches a second host. A DOI call's unfollowed redirect is `unavailable`
with `upstream_error` instead.

No call reads a response body over 8 MiB. An OpenAlex or arXiv call then
fails as undecodable; a DOI call is `unavailable` with `upstream_error`, and
writes one diagnostic naming the DOI and the 8 MiB cap.

### `web metadata`

```bash
accelerator research fetch web metadata 'https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0000308'
```

reads the metadata a public page declares about itself, from its Highwire
Press `citation_*` meta tags, schema.org JSON-LD, Dublin Core and OpenGraph,
and prints one line:

```json
{"status":"ok","metadata":{"doi":"10.1371/journal.pone.0000308","published":"2007-03-21","accessed":"2026-10-25"}}
```

A page supplies only `doi`, `published` and `updated`, in the forms and order
of [Sources metadata](#sources-metadata). `accessed`, the UTC date of the
call, is always present, so a page declaring nothing prints a map holding
only `accessed`.

For each key, the first usable declaration wins. Schemes are tried in the
order Highwire, JSON-LD, Dublin Core, OpenGraph; within a scheme, each field
in the order below, and each declaration of a field in document order. A
date instead takes the most precise usable value within the first scheme
that declares one, so a scheme's day-precise date beats its own month, but
never a more precise date from a later scheme:

| Key         | Declarations, in precedence order                                                                                                  |
|-------------|------------------------------------------------------------------------------------------------------------------------------------|
| `doi`       | `citation_doi`; JSON-LD `identifier` (text, or a `PropertyValue` whose `propertyID` is `doi`), then `sameAs`; `dc.identifier`, then `dcterms.identifier` |
| `published` | `citation_publication_date`, `citation_date`, then `citation_online_date`; JSON-LD `datePublished`; `dcterms.issued`, then `dc.date`; `article:published_time` |
| `updated`   | JSON-LD `dateModified`; `dcterms.modified`; `article:modified_time`                                                                |

- Meta tag names match case-insensitively. JSON-LD is read from one node,
  top-level, inside `@graph`, or a top-level node's `mainEntity`: the one
  whose type comes earliest in `ScholarlyArticle`, `Article`, `NewsArticle`,
  `BlogPosting`, `Report`, `Thesis`, `Book`, `Chapter`, `Dataset`,
  `CreativeWork`, `WebPage`, the first declared on a tie. A type may be
  named bare, by its `https://schema.org/` IRI, or as `schema:`.
- Line breaks collapse to single spaces and surrounding whitespace is
  trimmed before a value is judged. An unusable value is skipped for the
  next declaration.
- A DOI is usable bare, after `doi:`, or in a `doi.org` or `dx.doi.org` URL,
  when it is printable ASCII of at most 256 characters.
- A date is usable as ISO 8601, a date or a datetime (its time after `T`
  or, as RFC 3339 allows, a space), whose local date is kept and offset
  discarded; as a year-first slash date (`2010/5/12`,
  `2010/5`); or with an English month name, full or abbreviated
  (`May 12, 2010`, `Mar. 21 2007`, `21 March 2007`, `March 2007`). A numeric
  day-first date such as `12/05/2010` is refused, since its day and month
  order cannot be known.
- Declared values are inert text: the command never fetches or follows
  them, nor a page's `<link rel=canonical>` or `<meta http-equiv=refresh>`.

#### Fetch rules

- **URL.** Only `http` and `https`. A URL with no host, with user
  information, with a numerically encoded host such as `0x7f000001`, with a
  port outside 1–65535, or with whitespace, a control character or a
  backslash anywhere is refused with `E_WEB_URL_MALFORMED`. Any fragment is
  dropped.
- **Admission.** Each hop's host is resolved, `localhost` included, exactly
  as written: no search domain is appended. It is admitted only when every
  address it resolves to is public. A loopback, private, link-local,
  reserved or unspecified address is rejected before any request, and the
  request connects only to the addresses admitted.
- **Redirects.** A `301`, `302`, `303`, `307` or `308` is followed, at most
  5 times, each hop re-admitted as its own. Any other `3xx` fails as
  `E_WEB_STATUS`.
- **Response.** Only a `2xx` whose content type is `text/html` or
  `application/xhtml+xml` is read. At most 2 MiB of the body is read, and a
  longer body is truncated rather than refused, since the declarations sit
  in its head.
- **No proxy.** `HTTP_PROXY`, `HTTPS_PROXY` and `ALL_PROXY` are ignored: a
  proxy would resolve the host itself and could connect to an address
  admission never checked. Where outbound traffic must go through a proxy,
  the call fails with `E_WEB_HOST_UNRESOLVED`, `E_WEB_CONNECTION_FAILED` or
  `E_WEB_TIMED_OUT`, while `openalex`, `arxiv` and `doi`, which honour the
  proxy variables, still work.
- **Time.** The call runs within the 100 s deadline every `fetch` shares.
  Each DNS resolution is capped at 5 s and each request at 30 s, both clipped to
  the time remaining. Nothing is retried.

#### Errors

A page that cannot be read exits 1 with one line on stderr and nothing on
stdout. No message carries the URL, the host or an address.

| Code                              | Message                                                                                          |
|-----------------------------------|--------------------------------------------------------------------------------------------------|
| `E_WEB_URL_MALFORMED` (exit 2)    | `the URL is not a fetchable http(s) URL: {rule}`, naming the rule the URL broke                  |
| `E_WEB_HOST_REJECTED`             | `the page's host is {a loopback, a private, a link-local, a reserved or an unspecified} address` |
| `E_WEB_HOST_UNRESOLVED`           | `the page's host did not resolve`                                                                |
| `E_WEB_TOO_MANY_REDIRECTS`        | `the page redirected more than 5 times`                                                          |
| `E_WEB_REDIRECT_WITHOUT_LOCATION` | `the page redirected without a Location`                                                         |
| `E_WEB_REDIRECT_UNFOLLOWABLE`     | `the page redirected to a URL that cannot be fetched`                                            |
| `E_WEB_REFUSED`                   | `the page's address could not be fetched safely`, as its host would not be read as admitted      |
| `E_WEB_CONNECTION_FAILED`         | `the page could not be reached`                                                                  |
| `E_RESEARCH_TRANSPORT`            | `the HTTP client could not be initialised`; nothing was sent                                     |
| `E_WEB_TIMED_OUT`                 | `the page did not answer within the time allowed`                                                |
| `E_WEB_STATUS`                    | `the page answered HTTP {status}`                                                                |
| `E_WEB_NOT_HTML`                  | `the page is not HTML`                                                                           |

### `doi metadata`

```bash
accelerator research fetch doi metadata '10.1145/371920.372066'
```

asks Crossref's `https://api.crossref.org/works/{doi}` for what it holds
about one DOI, with no key and no query, and prints one line:

```json
{"status":"ok","metadata":{"publisher":"ACM"},"venue":"Proceedings of the 10th international conference on World Wide Web"}
```

- `venue` is the first of the record's container titles, its runs of
  whitespace collapsed, and only for a `journal-article` or a
  `proceedings-article`. Any other type has no `venue`: a chapter's container
  is its book.
- `metadata` maps `publisher`, whose key follows every key `web metadata`
  prints in [Sources metadata](#sources-metadata) order, so the `web
  metadata` map followed by this one is in canonical order.
- A DOI Crossref holds no record for, such as arXiv's DataCite DOIs, prints
  `{"status":"ok","metadata":{}}`.
- A work a retraction, withdrawal or removal notice updates prints
  `"retracted":true`, its venue still beside it. A correction or an
  expression of concern does not.
- It reports a venue, never a tier.

#### Tying a page to its DOI

A page that declares a DOI only says so; `--page` asks whether the DOI's
registrant agrees:

```bash
accelerator research fetch doi metadata '10.1016/j.cell.2020.02.052' --page 'https://www.sciencedirect.com/science/article/pii/S0092867420302294'
```

The page is **tied** when its registrable domain, from the Public Suffix
List, is one the record's `content-domain` names as serving the work, or,
failing that, one `https://doi.org/{doi}`'s redirects lead to. The redirects
are followed only when the record names none of the page's, each hop admitted
as `web metadata`'s are, and no body is read. A tied call adds `"tied":true`
to its output; an untied one prints neither venue nor publisher:

```json
{"status":"ok","metadata":{},"tied":false}
```

`--page` applies only to `doi metadata` (`E_RESEARCH_USAGE` elsewhere), and a
value that is not a fetchable `http(s)` URL exits 2 with
`E_DOI_PAGE_MALFORMED`. A call Crossref did not serve prints no `tied`.

When Crossref cannot answer:

```json
{"status":"unavailable","source":"crossref","reason":"upstream_error"}
```

The reason is the last attempt's: `rate_limited` after a `429`, and
`upstream_error` after a `5xx`, a connection failure, a timeout, any other
`4xx` or a redirect, or a record that cannot be read. An unreadable record
also writes one `warning:` line naming the DOI. Calls wait their turn in
Crossref's queue like arXiv's, so one that cannot be served in time prints
`waiting` with `"source":"crossref"`.

## Reputation tiers

The CLI assigns every record's tier, so a model never judges a venue's
standing. The first matching rule wins; "source" and "version" mean the
OpenAlex work's primary location's.

| Order | Tier     | When                                                                         |
|-------|----------|------------------------------------------------------------------------------|
| 1     | `tier-3` | An OpenAlex work with `is_retracted`, or a withdrawn arXiv entry             |
| 2     | `tier-1` | A non-`preprint` OpenAlex work whose source is a `journal` or `conference` with a published or accepted version, or whose source is core or `medline`-listed |
| 3     | `tier-2` | An OpenAlex `preprint`, a work in a `repository`, a `journal` or `conference` work with a submitted version, and every arXiv entry |
| 4     | `tier-3` | Anything else, such as a work with no primary source                         |

An arXiv entry stays `tier-2` even when its `journal_ref` or `doi` names a
journal: both are author-supplied and unvalidated, so they are reported in
`venue_signals` and never raise the tier. A finding cites a retracted source
as `tier-3 (retracted)` and a withdrawn one as `tier-3 (withdrawn)`.

### Withdrawal detection

An arXiv entry is withdrawn only when both hold:

1. its comment starts, case-insensitively, with "withdrawn" or "this paper
   (article, submission, manuscript) has been (is) withdrawn";
2. its OAI-PMH `arXivRaw` record shows the latest version at `0kb` with
   source type `I`.

The comment alone produces false positives, so the second request confirms
every candidate. Verdicts are cached in
`<paths.tmp>/research/arxiv-withdrawals.json`, keyed by the ID and its latest
version, so a new version is re-checked. If a confirmation cannot be made, the
whole call is `unavailable`: an unconfirmed withdrawal is never cited as
`tier-2`.

## Pacing

Each queued service keeps its pacing state under
`<paths.tmp>/research/services/<service>/` (`paths.tmp` defaults to
`.accelerator/tmp`): arXiv's under `services/arxiv/`, and Crossref's pools'
under `services/crossref-public/` and `services/crossref-polite/`. OpenAlex
is not paced; its budget is enforced server-side.

arXiv admits one request every three seconds, one connection at a time. A
service serves as many calls at once as it has serving slots, each an
exclusive file lock, `serving-<i>.lock`; arXiv has one, `serving-0.lock`. A
call's turn holds its slot from its first request to its last. Its pacing
state, in `pacing-v1`, is read and written only under the short-lived
`pacing.lock`, which no call holds while it waits. A call that cannot take
`pacing.lock` before its budget runs out stops with `waiting`, so a stuck
holder delays callers but never blocks them past their deadline.

Before each request a call reserves a send time, waits for it outside
`pacing.lock`, then confirms it against the last request actually sent and
any deferral. arXiv spaces each request at least 3 s from the end of the
previous request's response. When a call was killed before its response
ended, the next request is spaced 3.1 s from the killed request's send
instead, since its arrival was never seen. A `429` or `403` defers every
waiting process together, by up to 30 s; a deferral written while a call
waits holds that call too. The locks do not coordinate across repositories
on one machine.

Crossref's public pool admits five requests a second, one in flight at a
time, so a DOI call takes its pool's one serving slot and spaces each
request 210 ms from the start of the previous one, whenever that one ended.
As arXiv's, each send is confirmed against the last request actually sent,
and a `429` defers every waiting process by its `Retry-After`. The two
services never wait on each other's slots or deferrals.

### Crossref pools

A DOI call uses one of two Crossref pools, each with its own queue, pacing
and state directory:

| Pool   | Spacing between request starts | In flight | State directory              |
|--------|--------------------------------|-----------|------------------------------|
| public | 210 ms                         | 1         | `services/crossref-public/`  |
| polite | 110 ms                         | up to 3   | `services/crossref-polite/`  |

A call uses the polite pool when `crossref.mailto`, or its override
`ACCELERATOR_CROSSREF_MAILTO`, holds a plausible contact address, which it
sends in the `User-Agent`. Otherwise it uses the public pool anonymously. The
two pools never wait on each other. Crossref advertises its limits on each
response; when they are tighter than a pool is paced to, the call writes one
diagnostic saying so, and its pacing stays as the table gives it. The
`crossref` section of
[`/accelerator:configure`](reference/skills/config/configure.md) gives how
the address is resolved and checked.

### The fetch queue

arXiv and DOI calls take turns, each service's in its own first-in,
first-out queue of tickets under `services/<service>/queue/`:

- **Whole-call admission.** A ticket is admitted once fewer tickets ahead of
  it are still running than the service has slots, a slot is free, and its
  budget still covers its service's spacing and one 30 s request: for arXiv,
  at least 33 s of its 100 s, and for Crossref's public and polite pools
  30.21 s and 30.11 s. It then holds its slot for every request, retry and
  backoff it makes, including arXiv's withdrawal confirmations, and checks
  the same serving window before each attempt. A DOI call sleeps no more
  than the 3 s, 6 s and 12 s backoff while it holds its slot: a longer
  `Retry-After` on a `5xx` defers every caller of its pool instead, as a
  `429` does.
- **`waiting`.** A call that runs out of budget, before or after admission,
  prints its ticket and position and keeps its place. Re-presenting the same
  call with `--ticket` resumes it; the researcher does this until the call
  settles. A ticket presented with other arguments exits 2 with
  `E_ARXIV_TICKET_MISMATCH` or `E_DOI_TICKET_MISMATCH`, named for the
  command it was presented to, as does a ticket another family's fetch or an
  earlier plugin version issued, and one another call is presenting exits 2
  with `E_ARXIV_TICKET_LIVE` or `E_DOI_TICKET_LIVE`. A DOI ticket
  re-presented after `crossref.mailto` changed which Crossref pool serves
  the call joins that pool afresh, with a diagnostic naming the pool that
  issued it.
- **Expiry and the cap.** A ticket keeps its place for 300 s after its last
  call ended; after that it rejoins at the back with a fresh ticket. More than
  900 s after issue, a re-presentation ends `rate_limited` with
  `cause: lock_contention`, unless its last call ran out mid-retry, which
  reports that retry's reason instead. A ticket issued more than 1000 s ago
  is treated as abandoned, whatever its lock says.
- **Killed calls.** A killed call releases its ticket's lock, so the tickets
  behind it stop waiting on it at once. The ticket keeps its place for
  re-presentation until 300 s after the call could last have ended.

### Logs

Each service's `requests.log` records one timestamped line per request sent.
Its `contention.log` records one line per call that ended in
`lock_contention` with no upstream failure behind it, in the form
`<wall ms> <kind>[ <ticket>]`.

| Kind              | Means                                      | Next step                                                                                                   |
|-------------------|--------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| `ticket_past_cap` | The ticket waited past its 900 s cap       | Avoid overlapping `conduct` runs in one project, or re-run once the other run has finished                  |
| `queue_unusable`  | The call ran out of budget with no place to keep | Check that the service's `services/<service>/queue/` (for arXiv, `services/arxiv/queue/`; for DOI calls, `services/crossref-public/queue/` or `services/crossref-polite/queue/`) is a writable directory on a filesystem with working `flock`. While no `conduct` run is active, remove it; it is rebuilt on demand |

### Limits

- When a serving slot or `pacing.lock` cannot be locked, on a filesystem
  without working `flock` or after a per-call lock error, pacing runs
  unlocked. Neither the slot count nor the spacing is then guaranteed, and
  only a `warning:` line on stderr records it.
- When the queue itself cannot be used, a call is served without a place, and
  ends in `lock_contention` rather than `waiting` if its budget runs out. A
  re-presented call keeps the place its ticket already holds and still ends
  in `waiting`.
- Earlier plugin versions kept arXiv's state directly under
  `<paths.tmp>/research/`. While a session of one still runs, every arXiv
  call also takes that version's `arxiv.lock`, so the two versions keep one
  arXiv connection at a time. Their pacing state is separate, so expect
  occasional throttling until older sessions end.
- A later release that stores pacing state in another shape keeps it in its
  own `pacing-v<N>` file, so releases running side by side never overwrite
  each other's state, but pace separately.
- Once no earlier version runs in the project, `arxiv-pacing`,
  `arxiv-queue/`, `arxiv-requests.log` and `arxiv-contention.log` under
  `<paths.tmp>/research/` can be deleted. `arxiv.lock` stays: every arXiv
  call recreates it, empty, until a later release stops taking it.
- Crossref's limits apply per IP address, but pacing is coordinated only
  within one project, so research running in several projects at once can
  draw `429`s, which the retries absorb. Setting `crossref.mailto` moves
  calls to the polite pool, whose higher limits (3 in flight) reduce that
  contention.
- A ticket that has just found itself admitted takes its slot a moment
  later. An earlier ticket re-presented in that moment can be passed for one
  turn; spacing is unaffected.
- Wall-clock steps, and a host that sleeps mid-run, can delay or hasten
  expiry, abandonment and the cap. That costs fairness or an occasional node,
  never spacing, which every request confirms against the last one sent.

## Credentials

An OpenAlex API key is optional. Without one, requests run on OpenAlex's
keyless daily allowance, which a research round can spend quickly; with one,
it is sent as `Authorization: Bearer`, never in a URL, and never appears in
output or errors. The key resolves through the same ladder as the tracker
tokens. The first rung that yields a usable value wins; a failed command or
refused value is reported as a `warning:` and the chain continues:

1. `ACCELERATOR_OPENALEX_API_KEY`
2. `ACCELERATOR_OPENALEX_API_KEY_CMD`, run in a fresh temporary directory
   outside the repository, with a scrubbed environment and a filtered `PATH`,
   its output capped at 65,536 bytes and its stdout trimmed — see the
   command runner in [`/accelerator:configure`](reference/skills/config/configure.md)
3. `openalex.api_key` in `.accelerator/config.local.md`
4. `openalex.api_key_cmd` in `.accelerator/config.local.md`
5. `openalex.api_key` in `.accelerator/config.md`, only when
   `config.local.md` does not exist

The key command runs under whatever remains of the 100 s deadline. Each
refusal is a `warning:` when a later rung supplies a key. When none does, the
first refusal exits `1` before any request, and the rest are printed as
warnings:

| Code                             | Refuses                                                        |
|----------------------------------|----------------------------------------------------------------|
| `E_CONSENT_KEY_TEAM_LEVEL`       | `openalex.api_key_cmd` in the shared `config.md`               |
| `E_TOKEN_FROM_TRACKED_FILE`      | `openalex.api_key` in a `config.local.md` tracked by version control, or whose tracking status cannot be determined |
| `E_CONSENT_KEY_TRACKED`          | `openalex.api_key_cmd` in a tracked `config.local.md`          |
| `E_CONSENT_KEY_TRACKING_UNKNOWN` | `openalex.api_key_cmd` in a `config.local.md` whose tracking status cannot be determined |
| `E_LOCAL_PERMS_INSECURE`         | A `config.local.md` looser than `0600` or a symlink — not read, with a warning; fatal only when nothing usable remains |
| `E_TOKEN_CMD_FAILED`             | A key command that could not start or exited non-zero          |
| `E_COMMAND_TIMED_OUT`            | A key command that outlasted the deadline                      |
| `E_COMMAND_OUTPUT_EXCEEDED`      | A key command that printed more than 65,536 bytes across stdout and stderr |
| `E_TOKEN_MALFORMED`              | A key carrying a control character                             |

The [consent keys](reference/skills/config/configure.md#consent-keys)
reference gives each code's remedy.

A tracked `config.local.md` that supplies neither key leaves the call
keyless. A shared `openalex.api_key_cmd` does not: beside a `config.local.md`
that sets no key, the call fails with `E_CONSENT_KEY_TEAM_LEVEL` rather than
going keyless. `accelerator config dump` hides both keys. See
[`/accelerator:configure`](reference/skills/config/configure.md) for the
settings reference.

## `guard`

```bash
accelerator research guard --fail-safe --non-blocking < hook-input.json
```

`hooks/hooks.json` registers the guard under `PreToolUse` for `Bash` and for
`Write|Edit|MultiEdit|NotebookEdit`, so it runs on every such call in every
session. It judges only a subagent confined to one of two roles: the
researcher, whose type is `accelerator:researcher` or the name configured as
`agents.researcher`, and the composer, whose type is `accelerator:composer` or
the name configured as `agents.composer`. A name configured for both roles is
confined as the researcher. Every other call passes untouched, before any
config is read. For the researcher the guard blocks, by exiting `2`:

- a command other than `accelerator research fetch …`,
  `accelerator research topic node …` or, exactly as written,
  `accelerator config template topic-research --kind finding` or
  `accelerator config template topic-research --kind level-note`; or a fetch
  or node query carrying shell syntax that could run anything else;
- a write anywhere but an indexed finding,
  `<research_topics>/<set>/findings/<nn>-<name>.md`, or a level note,
  `<research_topics>/<set>/findings/<nn>-<name>.levels/<lineage>.md`,
  including through a `..` component or a symlink;
- a call whose command or path cannot be read.

For the composer it blocks every command, the fetch included, every write but
an indexed finding, and a call whose command or path cannot be read. A
finding's `<nn>-<name>` stem is ASCII digits, a `-`, then lowercase ASCII
letters, digits and `-`.

:::caution
The guard keys on the agent type, not on who spawned it. Every subagent of the
configured researcher type, wherever it is spawned, may only run
`accelerator research fetch`, the node query and its two template commands,
and write findings. Point `agents.researcher` at
a dedicated agent, never at one you use for other work.
:::

### Command matching

The guard matches the command the way Claude Code itself matches a
`Bash(accelerator research fetch *)` allow rule, so it refuses nothing Claude
Code would accept except two constructs:

| Construct                                        | Why the guard blocks it                                                                   |
|--------------------------------------------------|-------------------------------------------------------------------------------------------|
| Any unescaped `$` outside single quotes and comments | Claude Code accepts `$HOME`, which lets a researcher read an environment secret back through a usage error's echo |
| Any unquoted `<` outside comments                | Claude Code accepts `< file`, which includes bash's `</dev/tcp/…` and so sends data to an arbitrary host |

No command the researcher may run needs either: their arguments are literal
and none reads stdin.
Everything else follows Claude Code's measured behaviour, including globs, `~`,
comments, a quoted separator, and discarding output to `/dev/null`. The
separators, pipes, background operators, substitutions, braces, other
redirections, and newlines Claude Code denies, the guard denies too. The
researcher's unconfined `Read` remains an accepted residual path for
disclosure.

The measured behaviour lives in `cli/research/tests/fixtures/claude-bash-baseline.tsv`,
one row per construct and one column per Claude Code release, measured on
2.1.281 and 2.1.144. The guard follows the latest column, and its tests fail
if it disagrees with it anywhere but those two constructs. On each new Claude
Code release, re-probe and add its column:

```bash
uv run --frozen python -m tasks.probe.claude_permissions \
    --claude "$(command -v claude)" --config-dir ~/.claude-probe --update
```

It spends one headless session per row, and runs outside every `mise` task. A
moved verdict moves the guard with it, except that a re-probe never loosens
the two constructs above.

### Block messages

| Code                          | Cause                                                              |
|-------------------------------|--------------------------------------------------------------------|
| `E_RESEARCH_GUARD_COMMAND`    | A researcher command other than `accelerator research fetch …`, `accelerator research topic node …` or its two template commands, or any composer command |
| `E_RESEARCH_GUARD_SYNTAX`     | A construct that could run anything else, named in the message     |
| `E_RESEARCH_GUARD_WRITE`      | A write outside the role's scope, with its cause: an indexed finding for both roles, plus a level note for the researcher |
| `E_RESEARCH_GUARD_UNREADABLE` | A confined agent's call with no readable command or path           |
| `E_RESEARCH_GUARD_INTERNAL`   | The guard itself failed while judging a confined agent's call      |
| `E_RESEARCH_GUARD_UNJUDGED`   | A subagent's call the guard cannot tell is unconfined: there is no working directory, or the configuration cannot be read and the agent is not `accelerator:researcher` or `accelerator:composer` |

Each message names the matched agent type, adding `(agents.researcher)` or
`(agents.composer)` when it matched a configured name. A confined agent reads
a block as a call to correct, not the end of its work.

### Granting the commands

The guard never allows anything; it only blocks. The fetch, the node query
and the template commands must each be granted by a permission rule that
reaches the researcher subagent. Spawns inherit the spawning skill's grants,
and `research-topic`'s `allowed-tools` covers all of them:

- `Bash(accelerator research fetch *)` covers the fetch. The academic
  profiles search and look up through it, and `web-profile` uses it for
  `fetch web metadata` and `fetch doi metadata`. Any other skill that
  injects any profile must grant the same rule, and a contract test
  enforces this for skills in this repository.
- `Bash(accelerator research topic node *)` covers the node query.
- `Bash(accelerator config template *)` covers both template commands.

A researcher reads the finding and level-note outputters rather than
invoking them as skills, so they grant nothing: each template command runs
under the grant the spawn inherits.

`research-topic` grants only the config reads and `research topic`
subcommands it runs, each by name, so no spawn inherits a grant for
`accelerator config set` or for a subcommand added later. The orchestrator
itself runs `research topic end-run` and `outstanding --start`, so its spawns
inherit those grants too: one `allowed-tools` list serves both, and Claude
Code gives a spawn no narrower one. The research guard is what narrows a
spawn to its listed commands, and it fails open when it cannot run (see
[Failure signatures](#failure-signatures)). The exact rules below are the
least-privilege option.

Where those grants do not reach the researcher, add the rules to the
project's allow rules:

```json
{
  "permissions": {
    "allow": [
      "Bash(accelerator research fetch *)",
      "Bash(accelerator research topic node *)",
      "Bash(accelerator config template topic-research --kind finding)",
      "Bash(accelerator config template topic-research --kind level-note)"
    ]
  }
}
```

For a headless run, add every rule `research-topic` grants instead. Claude
Code can drop the skill's grants once the orchestrator's turn ends while
researchers are still running. Every node researcher runs its node query and
template command before it writes anything, so a dropped grant fails each
node of the batch, and every command the orchestrator runs after that turn,
from its next plan to `end-run`, `counts` and the corpus commands, waits for
an approval no one gives:

```json
{
  "permissions": {
    "allow": [
      "Bash(accelerator config agent *)",
      "Bash(accelerator config agents *)",
      "Bash(accelerator config context *)",
      "Bash(accelerator config get *)",
      "Bash(accelerator config instructions *)",
      "Bash(accelerator config path *)",
      "Bash(accelerator config template *)",
      "Bash(accelerator corpus resolve *)",
      "Bash(accelerator corpus metadata derive)",
      "Bash(accelerator corpus frontmatter validate *)",
      "Bash(accelerator research fetch *)",
      "Bash(accelerator research topic consultable *)",
      "Bash(accelerator research topic counts *)",
      "Bash(accelerator research topic end-run *)",
      "Bash(accelerator research topic node *)",
      "Bash(accelerator research topic outstanding *)",
      "Bash(accelerator research topic report-path *)"
    ]
  }
}
```

:::caution
Project allow rules apply to every session, including the main conversation
and any agent the guard does not confine. There, Claude Code's own wildcard
matching accepts `$VAR` expansion and `<` redirection (see [Command
matching](#command-matching)), so a wildcard rule such as the fetch or node
query rule can echo an environment secret back through a usage error without
asking. Prefer a grant in the spawning skill's `allowed-tools`, and add these
rules only where no skill's grant reaches the researcher.
:::

A `deny` or `ask` rule covering `accelerator research fetch` overrides the
grant. For an academic researcher, `conduct` reports either case as "fetch
denied by permissions". A web researcher whose metadata fetch is denied
still writes its document, leaving that entry without a metadata block.

### Failure signatures

The guard dispatches with `--fail-safe --non-blocking`, so a failure to run
the guard binary never blocks a call. A guard block is exit `2` with an
`E_RESEARCH_GUARD_*` line; anything else is the launcher failing to run the
guard.

| Symptom                                         | Cause                                       | Recovery                                                  |
|-------------------------------------------------|---------------------------------------------|-----------------------------------------------------------|
| Nothing; the researcher runs unconfined         | The `research` binary could not be fetched   | Restore network access to the release host                |
| A non-blocking hook error (exit `1`) on every `Bash` and write call | The cached binary failed its signature check | Delete the named cached binary and its `.minisig`, or set `ACCELERATOR_RESEARCH_BIN` |

In both cases Claude Code's own permission rules still apply, and a confined
agent's call can no longer write outside `findings/` to induce either failure. A
guard panic on a crafted command blocks instead, with
`E_RESEARCH_GUARD_INTERNAL`.

Once the guard runs, it blocks a subagent's call it cannot judge rather than
let it through. An unreadable configuration hides which agents
`agents.researcher` and `agents.composer` name, so every subagent's `Bash`
and write call is blocked with `E_RESEARCH_GUARD_UNJUDGED` until the
configuration is fixed. The plugin's own two agent names are confined
without it, and the main conversation is never judged.

## Academic profiles in `research-topic`

[`research-topic`](reference/skills/research/research-topic.md) reaches each
source through a **source profile**, a skill
the researcher agent follows: `web-profile` (web search and fetch, and
`research fetch` for citation metadata), `openalex-profile`, and
`arxiv-profile` (each through `research fetch`).

- **`brief`** offers all three and records the chosen subset as the brief's
  `source_profiles`, defaulting to `["web"]`. It suggests the academic
  profiles for a scholarly subject and recommends an OpenAlex key when
  `openalex` is chosen.
- **`outline`** assigns each focus area one or more profiles drawn from the
  brief, as a suffix:

  ```markdown
  - [ ] How do attention heads specialise? — profiles: web, openalex
  - [ ] What limits long-context attention? — profiles: arxiv
  ```

  An item with no suffix is researched through `web` alone. `breadth` caps
  focus areas, not profiles.
- **`conduct`** spawns one researcher per outstanding (focus area, profile)
  pair, and ticks an item only once every one of its eligible pairs has a
  valid finding. A pair whose profile is not in the brief, or not installed,
  is skipped and reported. At `depth` above 1, a pair is researched as a tree
  of level notes under `findings/<stem>.levels/`, each node recording the
  follow-up questions the next level researches, and the `composer` agent
  then writes the pair's one finding from those notes. Each web researcher
  gets a per-level `WebSearch` budget, and `conduct` halts its web
  researchers when the session's search quota runs out; see
  [Web search quota](#web-search-quota).

Each pair's finding lives at `findings/<nn>-<question-slug>-<profile>.md`,
where every profile of one focus area shares its `<nn>`.

#### Question slugs

A question slug lowercases the question, keeps its ASCII letters and digits,
and joins each run of them with `-`. A slug longer than 60 characters is cut
before the word that would pass 60, or at 60 when that cut would leave 40
characters or fewer; a cut never ends in `-`. Finding stems and report names
share the rule. A question with no ASCII letter or digit slugs to `focus-area`
in a stem.

The finding's
`question` and `source_profile` frontmatter, not its filename, identify the
pair: sets written before profiles existed hold one `findings/<nn>-<slug>.md`
per focus area, and still count as their `web` pair. Consumers group findings
by frontmatter, never by parsing the filename. A finding is a visible
`<nn>-*.md` directly in `findings/`, as [`research topic
counts`](#research-topic-counts) counts it: a `<stem>.levels/` directory holds
working notes, never findings.

## `topic`

`research topic` reads a topic's set on disk for `research-topic`, so the
skill never derives a path or a plan by hand. Every subcommand takes the set
by its slug, its directory, or a path inside it.

**Permissions after a reply.** Claude Code grants a skill's commands only
until your next reply. After you confirm a research proposal or accept a
report, `ask` and `report` re-run `research topic consultable` before their
first write, then derive metadata and validate what they write, and `report`
also runs `research topic counts`, so those commands prompt for permission,
and a headless session denies them. Add these four rules to your project's
allow rules to avoid the prompt; they cover only the commands that run after
a reply:

```json
{
  "permissions": {
    "allow": [
      "Bash(accelerator corpus metadata derive)",
      "Bash(accelerator corpus frontmatter validate *)",
      "Bash(accelerator research topic consultable *)",
      "Bash(accelerator research topic counts *)"
    ]
  }
}
```

### `research topic outstanding`

`conduct` asks the research CLI which pairs are outstanding and where their
findings go, rather than allocating paths itself:

```bash
accelerator research topic outstanding SLUG
```

It reads the installed profiles from `skills/research/profiles` under
`ACCELERATOR_PLUGIN_ROOT`, which the `accelerator` launcher sets, as
`consultable` does.

It reads `brief.md` and `outline.md` only when each is recognised: named
exactly so, with a lower-case `.md` extension, and naming its own `kind`. A
brief or outline that is present, in any letter case of its name, but not
recognised is not read. An unread brief is reported in `warnings` and on
stderr, naming its fix, and only `web` is then researched; an unread
outline stops the plan with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`. A finding,
level note or report named right but for its extension's case stops it with
`E_TOPIC_RESEARCH_MISNAMED_EXTENSION`. Either stop comes before the run's
ledger is written, so nothing is spawned and the set is left as it was.

A question asked again in a later round is planned once, under the index
its first asking holds: a profile only the later asking names becomes one
more pair of that focus area, and a skip only it names is reported too.

It prints JSON whose fields are listed below: `items` (each outline item's
`line`, `question`, and `complete`), `pairs` (each outstanding pair's
`question`, `profile`, and absolute `path`), `skipped` (with a `reason`),
`warnings`, `concurrency` (the most spawns this plan offers, after the clamp),
`remaining` (the spawns held back by the concurrency), `subagent_cap` (its
`slots`, and the `source` they came from: the variable's name, or `default`)
and `search_cap` (its `searches`, and the `source` they came from, in the same
form).
From the first stable release the JSON is additive-only: fields may be added,
never renamed or removed, and consumers ignore fields they do not know. It
exits `1` with `E_TOPIC_RESEARCH_UNRESOLVED` for an unknown set, and with
`E_TOPIC_RESEARCH_PLUGIN_ROOT` when `ACCELERATOR_PLUGIN_ROOT` is not set.

`--depth N` researches each pair as a tree of level notes under
`findings/<stem>.levels/`, to `N` levels from 1 to 10. It defaults to `1`
and is never read from `research.topic.depth`, so a hand run must pass the
depth `conduct` resolved.
Every plan also carries these fields, whether or not `--depth` is given:

- `depth`, the depth planned for, `1` unless `--depth` says otherwise;
- each pair's `stage`: `single_pass` (one researcher writes the finding),
  `research_nodes` (its missing `nodes`, each with `lineage`, `level`,
  `cap`, `id`, absolute `path`, and a `rejected` reason when the note on disk
  was refused; a node's question and known questions are read with
  `research topic node`) or `compose` (the `notes` the composer reads, as
  absolute paths in lineage order);
- on a run plan, a `search_budget` on every `web` `single_pass` pair and
  every node of a `web` pair: the most `WebSearch` calls its researcher may
  make;
- a `spawn` ref on every `single_pass` or `compose` pair and every node;
- `trims`, one `{stem, lineage, recorded, cap}` per note that recorded more
  follow-ups than its cap, each also printed to stderr as a `warning:` line;
- `shallow`, each retained finding researched below `--depth`, which is
  not deepened again;
- `unfinished`, each `{spawn, rejected}` a run attempted that is still
  outstanding;
- `unanswered`, each outstanding pair as `{stem, question, profile, stage}`:
  the full outstanding set, which `pairs` narrows to the spawns offered now.

`--concurrency N` falls back to `research.topic.concurrency` and is reported
as `concurrency`. A value that is not a positive integer clamps to 1, and one
above the subagent cap clamps to the cap, each with a warning; only an empty
value exits 1, with `E_TOPIC_RESEARCH_CONCURRENCY`. Each diagnostic names the
flag, or the config file that set the value. The cap is
read from `ACCELERATOR_SUBAGENT_CAP`, then
`CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`, each read as Claude Code reads its own
setting, else 20, so a hand run in the same shell sees the cap `conduct` does.
A set `ACCELERATOR_SUBAGENT_CAP` Claude Code would not honour is ignored with a
warning.
Every plan is bounded, a plain query included. The
reported `concurrency` is the clamped value, so it can differ from the
configured knob; the reason appears in `warnings` on `--start` only.

The search cap is Claude Code's limit on `WebSearch` calls per session. It is
read from `CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` as Claude Code reads it,
else 200. A set value Claude Code would not honour is ignored, with a warning
on `--start` when the run has web pairs. There is no `ACCELERATOR_*`
counterpart.

On `--start`, a `templates.topic-research-finding` or
`templates.topic-research-level-note` path that does not exist gives a
warning naming the template; `conduct`'s spawns then fill the template it
falls back to. `conduct` reads the finding template once, before its first
plan, and passes that copy to each composer, while each researcher fetches
its template when it starts. A template edited during a run therefore
reaches the researchers spawned after the edit but not the composers.
`conduct` checks the finding template again before each batch that holds a
compose pair, and when it has changed, its summary warns which findings
follow which template.

A run sizes per-level search budgets once, on its `--start` plan, and stores
them in its ledger with the cap they were sized against, so later plans keep
them rather than resize to what remains. A run begun before budgets existed
gets 1 search per node rather than a sizing against the full cap mid-run, and
a level the sizing did not cover, such as one a deeper `--depth` adds, gets 1
too; each case is warned about.
Sizing keeps back a twentieth of the cap, rounded up, then shares the rest
over the worst-case tree of every outstanding web pair: each unresearched
node is assumed to record its level's full follow-up cap. Budgets shrink, or
stay level, with depth. When even budgets of 1 do not fit, every budget is 1
and the sizing plan warns, naming the worst-case demand and the cap. Expect a
halt, then run `/clear`, then re-run `conduct`; for later runs, raise
`CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` and restart Claude Code, or lower
the depth.

The run flags exist for `conduct`. `--start` begins a run and returns its
`run` id; `--run ID` continues it, and `--spawned N` acknowledges batch `N`
as spawned. `--withhold-profile P`, which needs `--run` and may be repeated,
withholds researcher spawns of profile `P` for the rest of the run; the run
ledger keeps each withheld profile until `end-run`, so a later `--run` need
not repeat the flag. A profile the plugin installs no skill for exits 1 with
`E_TOPIC_RESEARCH_WITHHOLD_PROFILE`. Compositions are still offered. During a
run the JSON also carries `run`, `batch` (the number the next `--spawned` must
pass), `withheld` (the profiles the run withholds, sorted) and `unexpected` (the
spawn refs of notes or findings nobody was asked to write, or whose content
changed). When the run has web pairs, it also carries `search_budgets`: its
`levels`, each `level` with its `budget`; its `demand`, the searches the
worst-case tree would make spending every budget; and the `cap` the budgets
were sized against.
`--start` over another run's readable ledger also carries `replaced_run`: that
run's `run`, its last offered batch split into `valid`, `invalid`, `unwritten`
and `unasked`, each entry a `spawn` ref with the outline `question` and
`profile` that own its stem (or, for an unasked finding, the pair it names; both
are `null` when neither exists), the absolute `quarantine` paths of its invalid
findings, and `owed`, the stems of findings an earlier `--start` listed for
quarantine that are still on disk, whose paths `quarantine` also holds. That
plan is drawn as if each `quarantine` finding were already renamed to its
`.<name>.invalid` marker. A `warning:` line on stderr names the replaced run
and, when `quarantine` is non-empty, asks for those renames; no `warnings` entry
accompanies it. The run's ledger owes each rename whose path the plan does not
offer again: until each is done, `--run` exits 1 with
`E_TOPIC_RESEARCH_QUARANTINE_OWED`, and a later `--start` lists them again in
`owed`. A corrupt ledger yields a `warnings` entry alone.
`accelerator research topic end-run SLUG --run ID` removes the run's
ledger when the run finishes.

It is read-only unless `--start` or `--run` is given; a run records its ledger
in `<set>/.conduct-run.json`, which `end-run` removes. A leftover ledger means a
run did not end. If its session showed an agent usage limit, wait until the
reset time in the message, or raise the limit when it gives none. Then re-run
`conduct`, which reports what that run left of its last batch and quarantines
the invalid findings it wrote. Deleting the ledger instead skips both and leaves
those findings counted. If that run is still going, an agent it spawned can
finish a finding after `--start` judged it; the rename then quarantines it
anyway, and a write after the rename to a path the plan does not offer again
stops the next `--run` with `E_TOPIC_RESEARCH_QUARANTINE_OWED`. No finding is
deleted either way. Consider ignoring `**/.conduct-run.json`.

#### Web search quota

A web researcher whose search returns Claude Code's search-limit notice
writes nothing and reports "web search quota exhausted". `conduct` then
halts: it passes `--withhold-profile web` so no later plan offers a web
researcher, still runs the run's other researchers and composers, ends the
run, and opens its summary with the halt and the web pairs left unfinished.
To recover, run `/clear`, then re-run `conduct`; for later runs, raise
`CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` and restart Claude Code, or lower the
depth. The quota belongs to the Claude Code session, and `/clear` starts a new
session with a full quota. Waiting for it to refill is not enough: a re-run in
the same session sizes its budgets against the full cap, so it would halt
again.

#### Exit codes

Each exit code below exits `1`:

| Code | Cause | Recovery |
|---|---|---|
| `E_TOPIC_RESEARCH_DEPTH` | `--depth` is not 1 to 10 | pass 1 to 10 |
| `E_TOPIC_RESEARCH_CONCURRENCY` | `--concurrency` or `research.topic.concurrency` is empty | pass a positive integer, or, in the config file the error names, set the value to one or remove it |
| `E_TOPIC_RESEARCH_RUN` | a malformed `--run`, or `--start` with `--run` | pass the id `--start` returned |
| `E_TOPIC_RESEARCH_SPAWNED` | a malformed `--spawned`, or one without `--run` | pass the `batch` last printed |
| `E_TOPIC_RESEARCH_WITHHOLD_PROFILE` | an empty `--withhold-profile`, or one without `--run` | pass a profile name, with `--run` |
| `E_TOPIC_RESEARCH_RUN_SUPERSEDED` | another run owns the set's ledger | let that run finish |
| `E_TOPIC_RESEARCH_RUN_LEDGER` | the ledger is missing or corrupt, or cannot be read or written | re-run `conduct` to start a fresh run |
| `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` | `outline.md` is present but not recognised: it names no `kind` or another one, its frontmatter cannot be parsed, or it is not named exactly `outline.md` | follow the fix the line names, then re-run `conduct` |
| `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` | a finding, level note or report has an extension that is not lower-case `.md` | rename each entry the line names, or remove it or merge it into the lower-case name it says is taken, then re-run `conduct` |
| `E_TOPIC_RESEARCH_QUARANTINE_OWED` | a finding the run's `--start` listed in `replaced_run.quarantine` is still on disk | rename each path the error names to `.<name>.invalid` beside it, then re-run `conduct` |
| `E_TOPIC_RESEARCH_PLUGIN_ROOT` | `ACCELERATOR_PLUGIN_ROOT` is not set | run `accelerator` through its launcher, which sets it |
| `E_TOPIC_RESEARCH_PROFILES` | the plugin root holds no `skills/research/profiles` | reinstall the plugin |

### `research topic node`

A researcher `conduct` spawns for one node of a pair's tree reads that node's
context from the run, rather than from its prompt:

```bash
accelerator research topic node SLUG --run RUN --node STEM:LINEAGE
```

It prints one JSON object with the context the node was offered with:

| Key | Value |
|---|---|
| `question` | the node's question, a follow-up its parent's note recorded |
| `lineage` | the node's lineage, such as `2-1` |
| `level` | the node's level in the tree |
| `cap` | the most follow-ups the node's note may record |
| `known_questions` | the questions already asked above the node, which its follow-ups must not repeat |
| `id` | the level note's id, scoped by the set's directory name |
| `path` | the level note's absolute path |
| `search_budget` | the node's `WebSearch` allowance, for a `web` node only |

From the first stable release the JSON is additive-only: keys may be added,
never renamed or removed, and consumers ignore keys they do not know.

The context is the snapshot the run's ledger took when the node was first
offered, so a sibling's note written mid-batch never changes it. The command
answers only for a node in the run's current offered batch, and writes
nothing. A node of an earlier batch, or one withheld, is refused. A
malformed snapshot is discarded rather than failing the run: the query
refuses every node of its batch, and the next `--run` plan names the
discard in its `warnings`.

The level-note outputter, which every node researcher is handed, says how to
run the query and names its two failures, "node query denied by permissions"
and "node query failed", so an `agents.researcher` override that follows its
outputter reports them in words `conduct`'s troubleshooting rows match.

The web profile resolves `{search budget}`, which the level-note outputter
stamps: the query's `search_budget` when it prints one, else a search budget
injected into the prompt, else none, and then as many `WebSearch` calls as
the question needs. The rule lives in the profile every researcher is handed,
so an `agents.researcher` override that follows its profile keeps to the
run's search quota.

#### Exit codes

Each exit code below exits `1`:

| Code | Cause | Recovery |
|---|---|---|
| `E_TOPIC_RESEARCH_NODE` | `--node` is not a node's spawn ref, `<stem>:<lineage>` | pass the node's `spawn` from the plan |
| `E_TOPIC_RESEARCH_NODE_NOT_OFFERED` | the run's current offered batch holds no context for the node, and the message says why: `conduct` moved past its batch before the query ran, the run never offered it, the ledger discarded its context as malformed, or the node was offered before its ledger kept offered contexts | re-run `conduct`, whose fresh run offers the node again; for a node `conduct` moved past, first check that it waits for every spawn of a batch, and for one never offered, that the spawn ref is passed unchanged |
| `E_TOPIC_RESEARCH_RUN` | a malformed `--run` | pass the run id `conduct` injected |
| `E_TOPIC_RESEARCH_RUN_SUPERSEDED` | another run owns the set's ledger | let that run finish |
| `E_TOPIC_RESEARCH_RUN_LEDGER` | the ledger is missing, corrupt or unreadable | re-run `conduct` to start a fresh run |
| `E_TOPIC_RESEARCH_UNRESOLVED` | no topic-research set has that slug | pass the slug of a set under the configured topics directory |
| `E_TOPIC_RESEARCH_PROJECT` | the project or its configuration cannot be read | fix the fault the message names, then re-run `conduct` |

### `research topic report-path`

`report` asks the research CLI where a new report goes, rather than slugging
the question itself:

```bash
accelerator research topic report-path SLUG 'QUESTION'
```

It prints one line, the absolute path `reports/<question-slug>.md` under the
set. The slug follows the [question slug rule](#question-slugs), and a
question with no ASCII letter or digit slugs to `report`. When any entry in
`reports/` already holds that name, compared without regard to case, the
path takes the first free `-2`, `-3`, … suffix. The question may be one
quoted argument or separate words, which are joined with single spaces. The
command writes nothing, and creates no `reports/`.

#### Exit codes

Each exit code below exits `1`:

| Code | Cause | Recovery |
|---|---|---|
| `E_TOPIC_RESEARCH_QUESTION` | the question is missing or blank | pass the question |
| `E_TOPIC_RESEARCH_UNRESOLVED` | no topic-research set has that slug | pass the slug of a set under the configured topics directory |

### `research topic counts`

`conduct`, `synthesise`, `finalise` and `report` ask the research CLI for a
set's counts, rather than counting its files themselves:

```bash
accelerator research topic counts SLUG
```

The counts derive from disk by one rule:

- `finding_count` counts each visible `<nn>-*.md` file directly in
  `findings/`, with a lower-case `.md` extension. A directory, whatever its name, a
  dot-prefixed `.invalid` quarantine marker and an unnumbered name never
  count.
- `round_count` is the highest `round` those findings record, or `0` when
  none does.
- `report_count` counts each visible `*.md` file directly in `reports/`,
  with a lower-case `.md` extension.

It prints JSON beside the values the set records:

```json
{
  "derived": { "round_count": 2, "finding_count": 10, "report_count": 0 },
  "stored": {
    "round_count": 3,
    "finding_count": 10,
    "report_count": null,
    "rounds_covered": 3
  },
  "fresh": false,
  "mismatches": ["manifest.md records round_count 3 but the findings reach round 2"],
  "notices": []
}
```

`stored` holds the manifest's `round_count`, `finding_count` and
`report_count` and `synthesis.md`'s `rounds_covered`, each a whole number,
bare or quoted, or `null` when it is missing or not a whole number. The set
is `fresh` when the manifest's round and finding counts equal `derived` and
`rounds_covered` reaches the derived round; a missing `rounds_covered`
covers round 0. Freshness asks whether any finding lies beyond what the
synthesis covers, so a `rounds_covered` ahead of the derived round, which
leaves no finding uncovered, is still fresh. `report_count` never bears on
freshness, since a report is not evidence a synthesis draws on: read
`derived.report_count` for how many reports a set holds. A recorded
`report_count` that disagrees with it, or is not a whole number, is one
sentence in `notices`, such as `manifest.md records report_count 4 but 3
reports are on disk`; a missing one is no notice, since the field is
optional. Each disagreement that bears on freshness is one sentence in
`mismatches`:

| Mismatch | Sentence |
|---|---|
| a stored count is missing | `manifest.md records no finding_count` |
| a stored value is not a whole number | `manifest.md records round_count 'three', which is not a whole number` |
| the round count disagrees | `manifest.md records round_count 3 but the findings reach round 2` |
| the finding count disagrees | `manifest.md records finding_count 9 but 3 findings are on disk` |
| the synthesis is behind | `the findings reach round 2 but synthesis.md covers up to round 1` |

The command writes nothing, and its JSON only ever gains fields. It exits
`0` whatever the counts, a missing or unreadable stored value included. It
refuses a set holding a finding, level note or report named right but for
its extension's case, since no count could include it: `synthesise` would
otherwise write a dossier and counts without it.

#### Exit codes

Each exit code below exits `1`:

| Code | Cause | Recovery |
|---|---|---|
| `E_TOPIC_RESEARCH_UNRESOLVED` | no topic-research set has that slug | pass the slug of a set under the configured topics directory |
| `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` | a finding, level note or report has an extension that is not lower-case `.md` | rename each entry the line names, or remove it or merge it into the lower-case name it says is taken, then re-run |
| none; the message names the path | a directory or file of the set cannot be read | make it readable, then re-run |

### `research topic consultable`

`ask` and `report` ask the research CLI whether a set may be consulted, and
which documents to read, rather than judging the gates themselves:

```bash
accelerator research topic consultable SLUG
```

It applies four gates in order and stops at the first that fails:

1. `status`: the manifest's `status` is `synthesised` or `complete`.
2. `freshness`: the set is `fresh`, as [`counts`](#research-topic-counts)
   judges it.
3. `documents`: the brief and the outline were read, as
   [`outstanding`](#research-topic-outstanding) reads them.
4. `conducted`: no outline pair is unanswered, and no item is held back:
   none asks a question whose every pair is skipped, and none is left
   without a finding index.

It prints one of:

```jsonc
{
  "consultable": true,
  "findings": ["<set>/findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md"],
  "reports": ["<set>/reports/how-do-llm-agents-plan-multi-step-tasks.md"],
  "level_notes": {
    "<set>/findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md": [
      "<set>/findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.levels/1.md"
    ]
  },
  "highest_round": 2
}
{ "consultable": false, "gate": "status", "status": "researching" }
{ "consultable": false, "gate": "freshness", "mismatches": ["…"] }
{
  "consultable": false,
  "gate": "documents",
  "unread": [
    {
      "path": "<set>/outline.md",
      "document": "outline",
      "code": "no-kind",
      "message": "outline.md was not read: it names no kind",
      "recovery": "add 'kind: outline' to its frontmatter"
    }
  ]
}
{
  "consultable": false,
  "gate": "conducted",
  "unanswered": [{ "question": "…", "profile": "openalex" }],
  "held_back": [{ "question": "…", "reasons": ["…"], "recoveries": ["…"] }],
  "warnings": ["…"]
}
```

`gate` is one of `status`, `freshness`, `documents` and `conducted`. An open set lists the
absolute paths of the findings `counts` counts and of the reports it counts,
as `outstanding` prints its paths, and `level_notes` maps each finding
composed from a `.levels/` tree to its notes in lineage order: `ask` and
`report` read them only before calling a part of the question a gap, since a
composed finding can leave out a source its notes hold. `highest_round` is
the number of the outline's highest `## Round N` heading, or `null` when it
has none; a proposal numbers its round after it, and a re-check that finds it
changed knows another session appended a round. `mismatches` reads as
`counts` prints it, and each `held_back` item's `reasons` read as
`outstanding`'s `skipped[].reason`, or say no finding index is left. Its
`recoveries` name the fix for each distinct reason: add a profile to the
brief, install its skill, or renumber what claims the highest index.
`warnings` reads as `outstanding` prints its warnings, and gates nothing.

Each `unread` entry names the brief or the outline, brief first, by its
absolute `path` and its `document`. Its `code` is the research domain's
kebab-case name for why it was not read: `unparseable`, `not-member-kind`,
`no-kind`, `misplaced`, `misnamed` or `orphaned`. `message` names the
document set-relatively, and `recovery` is the fix as a lower-case clause
that follows the message after a `; `, with values in single quotes, unlike
`held_back`'s `recoveries`, which are sentences of their own.

The command fails before any gate when the plugin holds no profiles
directory. It reads `synthesis.md`, `findings/` and `reports/` only past the
status gate, and the brief, the outline and the profiles only past the
freshness gate, where the documents gate judges the brief and the outline
before the conducted gate. It reads the listed findings' `.levels/` trees
only for an open set. It reads no
concurrency, depth or search cap, so a bad `research.topic.concurrency` never
refuses it.

The command writes nothing, and its JSON only ever gains fields. `gate` may
gain values, each with its own fields, so a consumer treats a gate it does
not know as a refusal. It exits
`0` for any verdict.

#### Exit codes

Each exit code below exits `1`:

| Code | Cause | Recovery |
|---|---|---|
| `E_TOPIC_RESEARCH_UNRESOLVED` | no topic-research set has that slug | pass the slug of a set under the configured topics directory |
| none; the message names `manifest.md` | the manifest is missing, records no `status`, or records one outside `briefed`, `outlined`, `researching`, `synthesised` and `complete` | restore the manifest's `status` |
| `E_TOPIC_RESEARCH_PLUGIN_ROOT` | `ACCELERATOR_PLUGIN_ROOT` is not set | run `accelerator` through its launcher, which sets it |
| `E_TOPIC_RESEARCH_PROFILES` | the plugin root holds no `skills/research/profiles`, checked before any gate | reinstall the plugin |
| `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` | a finding, level note or report has an extension that is not lower-case `.md`, checked before any gate | rename each entry the line names, or remove it or merge it into the lower-case name it says is taken, then re-run |
| none; the message names the path | a directory or file of the set cannot be read | make it readable, then re-run |

## Sources metadata

A Sources entry in a level note, finding or synthesis may carry a metadata
block: a nested `key: value` list directly under its line.

```markdown
- [The state of OA](https://doi.org/10.7717/peerj.4375) — tier-1 — PeerJ
  - doi: 10.7717/peerj.4375
  - openalex_id: W2741809807
  - published: 2018-02-13
  - accessed: 2026-10-24
```

- **Optional.** An entry without a block is valid, so findings written
  before the block existed stay one-line.
- **Produced by the CLI.** The researcher copies the `metadata` map of the
  record or page it cites, unchanged and in emitted order, and writes a
  block from nothing else. The composer and `synthesise` cite each source
  once, so a merged entry's block carries every key its citations carry.
- **Sources cited by DOI.** A web source is cited by DOI when its cited URL
  is a resolver URL (on `doi.org` or `dx.doi.org`), or when it is a page tied
  to the DOI it declares (`fetch doi metadata --page` printed
  `"tied":true`). For such a source, the block holds
  the `web metadata` entries, then the `doi metadata` entries. `publisher`
  comes from `doi metadata`. Every key `doi metadata` records ranks after
  every key `web metadata` records, so the emitted order is the table order.
- **Shape.** Keys are lowercase `snake_case`, values are single-line, and a
  key with no value is omitted. `url`, title and venue stay on the entry
  line and never appear in the block.
- **Order.** Keys come in the table's order; the CLI emits no other key. A
  block the composer or `synthesise` writes follows the
  [`citing-once`](reference/skills/internal/citing-once.md) rule's block
  order and keeps every value as recorded.

| Key                | Group           | Value form                                                                  |
|--------------------|-----------------|-----------------------------------------------------------------------------|
| `doi`              | identifier      | Bare and lowercase: `10.7717/peerj.4375`                                    |
| `arxiv_id`         | identifier      | Bare, with the version retrieved: `2305.12345v2`                            |
| `openalex_id`      | identifier      | The bare `W` ID: `W2741809807`                                              |
| `pmid`             | identifier      |                                                                             |
| `issn`             | identifier      |                                                                             |
| `published`        | date            | ISO 8601 at the precision the source declares: `2023`, `2023-05` or `2023-05-12` |
| `updated`          | date            | As `published`                                                              |
| `accessed`         | date            | The UTC date of the CLI call the map came from                              |
| `type`             | bibliographic   |                                                                             |
| `authors`          | bibliographic   |                                                                             |
| `publisher`        | bibliographic   | The name Crossref holds, runs of whitespace collapsed                       |
| `volume`           | bibliographic   |                                                                             |
| `issue`            | bibliographic   |                                                                             |
| `pages`            | bibliographic   |                                                                             |
| `license`          | bibliographic   |                                                                             |
| `journal_ref`      | source-specific |                                                                             |
| `primary_category` | source-specific |                                                                             |
| `oa_status`        | source-specific |                                                                             |
| `pdf_url`          | source-specific |                                                                             |

The CLI fills the core keys, those with a value form, wherever the source
provides them. Any other key is allowed; the recommended keys are the ones a
consumer can rely on when present.

## Citing a source once

A finding the composer writes, and the dossier `synthesise` writes, cite each
source once, however many notes or findings cite it. The entry takes the
source's weakest tier, where `tier-3` is weakest and `tier-1` strongest, so it
never claims more reputation than a citation gave the source. It lists the
other tiers in an `also` suffix, after any retraction mark, so a disagreement
between tiers stays visible: `tier-3 (also tier-2, tier-1)`,
`tier-3 (retracted; withdrawn; also tier-1)`.

At depth 1 the researcher writes the finding itself and no composer runs, so
a depth-1 finding, like one written before this rule, can cite a source
twice. `synthesise` merges those duplicates in the dossier.

A dossier can still list one source twice, because a merged entry keeps only
one URL and `synthesise` reads only the findings. If a composer kept a
`doi.org` URL and dropped the publisher URL that linked two citations, a
finding that cites only the publisher URL stays a separate source.

The [`citing-once`](reference/skills/internal/citing-once.md) rule decides
when two citations are one source, and which citation's title, venue, URL
and metadata the entry keeps.

## Local development

| Mechanism                  | Purpose                                                                                                                                             |
|----------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------|
| `ACCELERATOR_RESEARCH_BIN` | One-shot override pointing `accelerator research …` at a locally-built `accelerator-research` binary, bypassing the normal fetch-and-cache dispatch |

This mirrors `ACCELERATOR_CORPUS_BIN` and `ACCELERATOR_DESIGN_BIN`. Because
the guard runs on every `Bash` and write call, an override naming a missing
binary leaves every researcher unconfined, with a stderr diagnostic on each
call, until it is unset.
