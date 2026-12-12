---
title: Set member API
type: spec
status: draft
date: "2026-11-24"
last_updated: "2026-12-12"
author: Toby Clemson
slug: set-member-api
---

# Set member API

## Purpose

Serve a set's root and every member in one response, so the set page,
member routes, Sources rendering and screenshot rendering read a set
without walking its directory, and state how members appear in the
visualiser's other responses, and serve the topic view: the research
domain's reading of a topic-research set, hosted by the visualiser under
ADR-0081. The set model is ADR-0077, and set shapes and presentations are
declared under ADR-0078. This document is the visualiser's contract.

## Endpoint

`GET /api/sets/{type}/{setId}`

- `type` is a doc type's wire token.
- `setId` is decoded once, by the router's path extractor, and matched
  against the `setId` of the type's roots. A set's `id` is its root's
  frontmatter `id`, or else its directory's name. When two sets of one
  type share an `id`, each set's `id` is its directory's name, the same
  `id` the library links it by. The shared `id` then matches no set.
- `400` when `type` is not a known wire token.
- `404` when the type is not a set type, or no set matches `setId`.

## Response

```json
{
  "set": {
    "type": "topic-research",
    "id": "prompt-caching-economics",
    "directory": "meta/research/topics/prompt-caching-economics",
    "presentation": "set-page",
    "views": [
      {
        "name": "topic",
        "href": "/api/research/topics/prompt-caching-economics"
      }
    ]
  },
  "root": {
    "kind": "document",
    "setRelativePath": "manifest.md",
    "title": "Prompt caching economics",
    "frontmatter": {},
    "frontmatterState": "parsed",
    "mtimeMs": 0,
    "etag": "sha256-…"
  },
  "members": [
    {
      "kind": "document",
      "setRelativePath": "findings/01-cost-model.md",
      "title": "Cost model",
      "frontmatter": {},
      "frontmatterState": "parsed",
      "mtimeMs": 0,
      "etag": "sha256-…"
    },
    {
      "kind": "asset",
      "setRelativePath": "screenshots/Some File (v2).png",
      "size": 1234,
      "mtimeMs": 0
    }
  ]
}
```

- `set.presentation` is `set-page` or `entry-point`.
- `set.views` is `{ name: string; href: string }[]`: the views a bounded
  context hosts of the set, ordered by `name`. It is always present, and
  `[]` for a set type with no registered view. An `href` carries the
  `setId` percent-encoded as one path segment.
- A document's `frontmatterState` is `parsed`, `malformed` or `absent`.
  The root is served whatever its state, and so are its members.
- An asset carries its byte `size` and `mtimeMs`, and no `etag`.

## Paths

- Each `setRelativePath` is a plain, `/`-separated string relative to the
  set directory, never percent-encoded. It carries the same name as the
  `setRelativePath` field on index entries and search rows.
- `set.directory` is relative to the project root, as an entry's `relPath`
  is. When the type's doc root lies outside the project, it is absolute,
  as `relPath` is.
- Members are sorted by `setRelativePath`.
- Every member is in one response, with no paging. The largest real
  inventory held 35 screenshots.
- The response holds no document body. A body comes from
  `/api/docs/{directory}/{setRelativePath}`. A consumer building that URL
  percent-encodes each path segment, because file names may hold `?`, `#`
  or `%`.

## Members in other responses

- **Type listing, counts, facets and lifecycle clusters** hold roots only.
  A member has an index record but is never counted, listed or clustered
  as an item.
- **Search** returns member documents, matched on their own title,
  filename stem and first paragraph. A member's row carries the set's
  slug and `setId` as its link keys, and its own `setRelativePath`. The
  link keys are never matched against a query, and no member ranks as an
  exact match for its set's slug. Assets are never search results.
- **Related items.** A member document's declared linkage belongs to that
  member, not to its root or its set. Members take no part in inferred
  related items. A related item that is a member carries `setId`.
- **Activity** keeps one row per set, identified by the root's path. The
  row's action is the root's latest own action, and its time is the
  latest change to the root or any member. A row carries the
  `documentId` of the document at its path when the feed is read, so a
  set's row carries the set's `id`; it is `null` once that document is
  gone.
- **The library's latest time** for a set counts its root, its members,
  its assets and the removals the server has observed. Removals are
  remembered in memory only, so after a restart the latest time falls
  back to the files' modification times, and can move backwards.
- **`/api/docs/{path}`** returns not-found for an asset, for a file in a
  set directory that fits no slot, for a file in a directory that has no
  root, and for a directory.
- **Symlinks.** Members are not found through a symlinked directory, and a
  member that resolves outside the configured doc roots is dropped.

## Change events

A `doc-changed` event may name an asset member. Its `etag` is absent for
an asset as well as for a deletion, so a missing `etag` alone does not
mean the path was deleted. Change events carry a path and no `id`.

## Extension points

- **Structured sources.** A document member's structured sources attach
  as an optional `sources` field on a document object. The field is
  absent until Sources rendering (PP-1000) defines it.

## Topic view

The topic view (called the derived set response in PP-868's work items) is
the research domain's reading of a topic-research set: which findings
answer which outline item, what state each pair is in, which documents are
stale, and which members are not recognised and why. The `research` crate
derives it, and the visualiser translates it to JSON (ADR-0081). A
topic-research set links to it from `set.views`, under the name `topic`.

### Route

`GET /api/research/topics/{setId}`

- `setId` is decoded and matched as on the set endpoint.
- `404`, with the body `{ "error": "<message>" }`, when the catalogue
  holds no topic-research set type, or no topic-research set matches
  `setId`.

### Response

A trusted manifest, mid-round on a reopened set:

```json
{
  "manifest": { "standing": "trusted", "setRelativePath": "manifest.md",
    "status": "researching", "reopened": true },
  "brief": { "standing": "recognised", "setRelativePath": "brief.md" },
  "outline": { "standing": "recognised", "setRelativePath": "outline.md",
    "readable": true },
  "summary": { "roundCount": 1, "itemCount": 2, "pairCount": 4,
    "researchedPairCount": 2 },
  "rounds": [
    { "round": 1, "items": [
      { "question": "How do agents plan?", "ticked": true,
        "focusAreaIndex": 0,
        "pairs": [
          { "profile": "web", "state": "researched",
            "findingPaths": ["findings/01-how-do-agents-plan-web.md"] },
          { "profile": "openalex", "state": "researched",
            "findingPaths": ["findings/01-how-do-agents-plan-openalex.md"] } ] },
      { "question": "What fails?", "ticked": false, "focusAreaIndex": 1,
        "pairs": [
          { "profile": "web", "state": "outstanding", "findingPaths": [] },
          { "profile": "openalex", "state": "outstanding",
            "findingPaths": [] } ] }
    ] }
  ],
  "focusAreas": [
    { "question": "How do agents plan?", "rounds": [1],
      "findings": [
        { "setRelativePath": "findings/01-how-do-agents-plan-openalex.md",
          "round": 1, "profile": "openalex", "unassignedProfile": false,
          "levelNotes": [] },
        { "setRelativePath": "findings/01-how-do-agents-plan-web.md",
          "round": 1, "profile": "web", "unassignedProfile": false,
          "levelNotes": ["findings/01-how-do-agents-plan-web.levels/1.md"] } ] },
    { "question": "What fails?", "rounds": [1], "findings": [] }
  ],
  "unmatchedFindings": [
    { "setRelativePath": "findings/02-why-x-web.md", "round": 1,
      "question": "Why X?", "levelNotes": [] }
  ],
  "unrecognisedMembers": [],
  "synthesis": { "setRelativePath": "synthesis.md",
    "staleness": { "stale": true, "causes": [
      { "code": "behind-rounds", "roundsCovered": 1,
        "manifestRoundCount": 2 },
      { "code": "written-before-reopening" } ] } },
  "reports": [
    { "setRelativePath": "reports/cost.md",
      "staleness": { "stale": true, "causes": [
        { "code": "behind-rounds", "roundsCovered": 1,
          "manifestRoundCount": 2 } ] } }
  ]
}
```

An untrusted manifest, for each of its two faults:

```json
"manifest": { "standing": "untrusted", "setRelativePath": "manifest.md",
  "code": "unparseable", "recordedStatus": null }
"manifest": { "standing": "untrusted", "setRelativePath": "manifest.md",
  "code": "bad-status", "recordedStatus": "bogus" }
```

Under an untrusted manifest, every `staleness` is `null`, and everything
else is derived as usual.

The brief and the outline, absent, unrecognised or unreadable:

```json
"brief": null
"brief": { "standing": "unrecognised", "setRelativePath": "brief.md",
  "reason": { "code": "no-kind" }, "exactNameTaken": false }
"outline": { "standing": "recognised", "setRelativePath": "outline.md",
  "readable": false }
"outline": { "standing": "unrecognised", "setRelativePath": "outline.MD",
  "reason": { "code": "misnamed", "kind": "outline" },
  "exactNameTaken": false }
```

Unrecognised members, one for each reason:

```json
{ "setRelativePath": "findings/x.md", "reason": { "code": "unparseable" } }
{ "setRelativePath": "findings/m.md",
  "reason": { "code": "not-member-kind", "kind": "manifest" } }
{ "setRelativePath": "findings/y.md", "reason": { "code": "no-kind" } }
{ "setRelativePath": "reports/f.md",
  "reason": { "code": "misplaced", "kind": "finding",
    "directory": "reports" } }
{ "setRelativePath": "findings/notes.md",
  "reason": { "code": "misnamed", "kind": "finding" } }
{ "setRelativePath": "reports/cost.MD",
  "reason": { "code": "misnamed", "kind": "report" } }
{ "setRelativePath": "findings/09-gone-web.levels/1.md",
  "reason": { "code": "orphaned",
    "findingPath": "findings/09-gone-web.md" } }
```

### Fields

- **`manifest`**, never `null`. `standing` is `trusted` or `untrusted`.
  - Trusted: `status` is one of `briefed`, `outlined`, `researching`,
    `synthesised` and `complete`. `reopened` is `true` exactly when
    `status` is `researching` and `primary` is `synthesis.md`.
  - Untrusted: `code` is `unparseable` (the frontmatter could not be
    parsed) or `bad-status` (the `status` is missing or outside the five).
    `recordedStatus` is the `status` the manifest records when it is not
    one of the five, or `null` when it records none or cannot be parsed.
- **`brief`**, `null` when absent. `standing` is `recognised` or
  `unrecognised`. An unrecognised brief carries `reason`, as an
  unrecognised member's, and `exactNameTaken`.
- **`outline`**, `null` when absent. As the brief, and a recognised
  outline carries `readable`: `false` when its body could not be read.
- **`summary`**: `roundCount` counts the distinct round numbers;
  `itemCount` every outline item; `pairCount` every pair, once each;
  `researchedPairCount` the pairs in state `researched`.
- **`rounds[]`**: `round` is a number, or `null` for a leading group of
  items written before the first `## Round N` heading. Each of `items[]`
  carries `question`, `ticked` (its checkbox is `x` or `X`),
  `focusAreaIndex`, and `pairs[]`. A pair carries `profile`, `state` and
  `findingPaths`, the findings that answer it.
- **`state`** is `researched` when a finding answers the pair, in
  whichever round; otherwise `skipped` when the brief's `source_profiles`
  omits the profile; otherwise `outstanding`.
- **`focusAreas[]`**: `question`, as first written; `rounds`, the rounds
  that ask it; and `findings[]`. A finding carries `setRelativePath`,
  `round` (`null` when missing or unreadable), `profile` (its
  `source_profile`, or `null`), `unassignedProfile` (`true` when no item
  of its focus area assigns its profile, or it names none), and
  `levelNotes`.
- **`unmatchedFindings[]`**: findings that belong to no focus area, each
  with `setRelativePath`, `round`, `question` (or `null`) and
  `levelNotes`.
- **`unrecognisedMembers[]`**: `setRelativePath` and `reason`.
- **`synthesis`**, `null` when absent, and **`reports[]`**: each with
  `setRelativePath` and `staleness`.
- **`staleness`**: `{ stale, causes }`, `null` exactly when the manifest is
  untrusted. A cause's `code` is `behind-rounds`, with `roundsCovered` and
  the manifest's stored `round_count` as `manifestRoundCount`; or
  `written-before-reopening`, which applies to the synthesis only. A
  missing or unreadable count reads as 0.

### Conventions

- **Absence.** Every key of a shape is always present. An absent value is
  `null`.
- **Status.** `status` appears only on a trusted manifest. An untrusted
  manifest carries `recordedStatus`.
- **Staleness.** A fresh document has `{ "stale": false, "causes": [] }`.
- **Paths.** Every path is set-relative and never percent-encoded. It joins
  onto `root.setRelativePath` or `members[].setRelativePath` in the set
  response.
- **`directory`.** A misplaced member's parent path, or `null` at the top
  level.
- **Tags.** Every tagged value uses `code`. The manifest, the brief and the
  outline use `standing` instead.
- **Pairs.** A pair is a focus area with one of its profiles. Each item
  lists the pairs for its own profiles, so a question asked in two rounds
  may list one pair under both items.
- **`focusAreaIndex`** is a zero-based index into `focusAreas`, valid
  within one response.
- **Orders:**
  - rounds and items as written;
  - an item's pairs in its profiles' written order;
  - focus areas by first appearance;
  - a focus area's `rounds` as distinct numbers, ascending;
  - findings and `findingPaths` by round, then by path, with a missing or
    unreadable round last;
  - causes with `behind-rounds` first;
  - unmatched findings, reports and unrecognised members by path;
  - level notes by lineage: by level, then by position, as numbers.
- **Tolerance.** Consumers must tolerate values they do not know of
  `state`, `code`, `status`, `standing`, `kind` and `views[].name`, and
  keys they do not know.

### Recognition

Each document kind is recognised only at its exact name, with a
lower-case `.md` extension:

| Kind         | Recognised at                                      |
|--------------|----------------------------------------------------|
| `brief`      | `brief.md`                                         |
| `outline`    | `outline.md`                                       |
| `synthesis`  | `synthesis.md`                                     |
| `finding`    | `findings/<name>.md`, a numbered finding entry     |
| `level-note` | `findings/<name>.levels/<lineage>.md`              |
| `report`     | any visible `<name>.md` directly in `reports/`     |

A level note's `<name>.md` must be a finding entry and its `<lineage>`
must parse. Every member that is not recognised is listed in
`unrecognisedMembers` with one of six reasons:

- **`unparseable`**: its frontmatter could not be parsed.
- **`not-member-kind`**: its `kind` is not one of the six member kinds,
  `manifest` included. `kind` names it.
- **`no-kind`**: it declares no `kind`, or has no frontmatter.
- **`misplaced`**: its `kind` is a member kind, but it sits outside that
  kind's directory (the top level, `findings/` or `reports/`).
- **`misnamed`**: it sits inside its kind's directory, at a name,
  extension or depth its kind does not accept.
- **`orphaned`**: it is a level note whose `<name>` is no recognised
  finding's file name without its extension. `findingPath` names the
  finding it would belong to.

The brief and the outline:

- **Presence.** A document is present when a top-level member's stem
  equals its stem and its extension is `.md` in any case. `null` means no
  member is present at its name.
- **Unrecognised.** A present document is unrecognised only when no present
  member is recognised as it. When several are, the first by path is
  named. `exactNameTaken` is `true` when another present member holds the
  document's exact name. An unrecognised brief or outline is also listed
  in `unrecognisedMembers`.
- **Reading around them.** An unrecognised brief lists only `web`. An
  unreadable or unrecognised outline leaves the rounds and focus areas
  empty, and every finding unmatched.

A finding with no `source_profile` belongs to its focus area, answers no
pair, and is marked unassigned. A finding with no `question` is
unmatched. A finding is counted without validating its schema.

### Derivation

- The response holds no document body. A member body comes from
  `/api/docs/{directory}/{setRelativePath}`, using `set.directory` from the
  set response.
- It is derived per request from the member index as it stands, and
  nothing is cached across requests. A consumer re-requests it when a
  change event arrives for the set; that is how derived state updates
  live.
- The members come from the index snapshot. The outline's body is read
  from disk after that snapshot, so an outline removed in between reads as
  `"readable": false`.
- The set response and the topic view are separate snapshots, and may
  briefly disagree.

## Doc types response

Each entry of the doc types response gains a `set` field:

```ts
set: {
  root: string;
  documentSlots: string[];
  assetSlots: string[];
  presentation: "set-page" | "entry-point";
} | null
```

It is `null` for every doc type that is not a set.
