---
title: Set member API
type: spec
status: draft
date: "2026-11-24"
last_updated: "2026-12-15"
author: Toby Clemson
slug: set-member-api
---

# Set member API

## Purpose

Serve a set's root and every member in one response, so the set page,
member routes, Sources rendering and screenshot rendering read a set
without walking its directory, and state how members appear in the
visualiser's other responses, and serve a set's views: set page
documents that the set's owning context presents and the visualiser
renders without knowing the set's type, under ADR-0081. The set model is
ADR-0077, and set shapes and presentations are declared under ADR-0078.
This document is the visualiser's contract.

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
        "href": "/api/sets/topic-research/prompt-caching-economics/views/topic"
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
- `set.views` is `{ name: string; href: string }[]`: the views the set's
  owning context presents of it, ordered by `name`. It is always present,
  and `[]` for a set type with no registered view. An `href` carries the
  `setId` percent-encoded as one path segment. A set type presents at most
  one view, and the set page renders it; a second view needs a decision on
  which one the set page renders.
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

- **Titles.** A document member whose frontmatter is absent or malformed
  is titled by its filename, extension included (`doc.md`), on every
  response that carries its title. Its body's first heading and its
  filename stem are not used. A member whose frontmatter is readable but
  has no `title` keeps the cascade below, so its first body heading, then
  its humanised filename stem, titles it. Roots and non-set documents keep
  the title cascade: frontmatter `title`, then the first body heading, then a
  humanised name. A non-set document falls back to its humanised filename
  stem. A root falls back to its humanised set directory name, so
  `topics/broken-set/manifest.md` is titled `Broken Set`.
- **Type listing, counts, facets and lifecycle clusters** hold roots only.
  A member has an index record but is never counted, listed or clustered
  as an item.
- **Search** returns member documents, matched on their own title,
  filename stem and first paragraph. A member's row carries the set's
  slug and `setId` as its link keys, and its own `setRelativePath`. The
  link keys are never matched against a query, and no member ranks as an
  exact match for its set's slug. Assets are never search results. Every
  row carries `status`: a listed document's frontmatter `status`, `null`
  when it has none, and always `null` for a member, whose status is in a
  vocabulary of its own rather than its set's ramp.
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
- **The library's latest document** for a set type is a root, and its
  `latest` on `/api/library/structure` carries that root's frontmatter
  `status`, `null` when absent.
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

- **Structured sources.** A document member's structured sources are
  served by a set view, as a `sources` block in that member's
  `body.replacements` (see "A block" below). A document object on the set
  endpoint carries no `sources` field.

## Set views

A set view is a page the set's owning context presents of one set: a
**set page document**, which describes the set page's layout and
presentation as data. The visualiser serves it without knowing the set's
type, and the frontend renders it with one generic renderer (ADR-0081).
The document's model and the port a context implements live in
`corpus::set::page`. Topic research presents one view, `topic`, whose
contents are PP-1002's: the topic page, a set page document that
`research-views` lays out from the research domain's topic reading. The
topic reading itself is never served.

### Route

`GET /api/sets/{type}/{setId}/views/{name}`

- `type` and `setId` are decoded and matched as on the set endpoint, and
  `name` is a view's name from `set.views`.
- `400` when `type` is not a known wire token.
- `404`, with the body `{ "error": "<message>" }`, when the type is not a
  set type, no set matches `setId`, or the type has no view called
  `name`.

### The set page document

```json
{
  "header": {
    "title": "LLM agent planning",
    "marks": [
      { "tone": "stage-3", "pip": null, "text": "Researching",
        "detail": null, "href": null },
      { "tone": "strong", "pip": null, "text": "reopened",
        "detail": null, "href": null }
    ],
    "meta": [{ "kind": "plain", "text": "2 rounds · 10 findings" }]
  },
  "banner": null,
  "defaultMember": "synthesis.md",
  "sections": [
    { "title": "Findings", "count": 10, "note": null, "empty": null,
      "groups": [
        { "tag": "Q1", "heading": "How do agents plan?",
          "subheading": "round 1", "empty": null,
          "entries": [
            { "href": "findings/01-how-do-agents-plan-web.md",
              "label": null, "path": null, "tag": null,
              "tokens": [
                { "style": "emphasis", "text": "web" },
                { "style": "muted", "text": "depth 2" },
                { "style": "muted", "text": "round 1" } ],
              "marks": [], "notes": [], "details": null,
              "reveal": "while-open",
              "children": [
                { "href": "findings/01-how-do-agents-plan-web.levels/1.md",
                  "label": [{ "kind": "plain", "text": "What is a plan?" }],
                  "path": null,
                  "tag": "1",
                  "tokens": [{ "style": "muted", "text": "level 1" }],
                  "marks": [], "notes": [],
                  "details": { "heading": "follow-ups",
                    "items": [[{ "kind": "plain",
                                 "text": "How deep do plans go?" }]] },
                  "reveal": "always", "children": [] } ] } ] } ],
      "entries": null }
  ],
  "members": [
    { "path": "synthesis.md", "title": null,
      "marks": [
        { "tone": "amber", "pip": null, "text": "stale",
          "detail": "covers 1 of 2 rounds", "href": null } ],
      "notes": [],
      "body": {
        "replacements": [
          { "firstLine": 24, "lastLine": 28,
            "block": {
              "kind": "sources", "heading": "Sources",
              "entries": [
                { "title": "Planning survey",
                  "url": "https://blog.example/planning",
                  "tier": {
                    "kind": "tiered",
                    "base": { "tone": "strong", "pip": "hollow",
                      "text": "tier-2", "detail": "reputable secondary",
                      "href": null },
                    "retracted": null, "withdrawn": null,
                    "also": [
                      { "tone": "quiet", "pip": null,
                        "text": "also tier-1", "detail": null,
                        "href": null } ] },
                  "venue": "blog.example",
                  "metadata": [{ "key": "accessed", "value": "2026-12-01" }] },
                { "title": "Agent notes", "url": null,
                  "tier": { "kind": "rejected",
                    "label": "unrecognised tier", "text": "tier-4" },
                  "venue": null, "metadata": [] } ],
              "emptyState": null,
              "unread": {
                "summary": "1 line in this section could not be read",
                "lines": ["See the appendix for more."] },
              "linkOpensInNewTab": "opens in a new tab" } } ],
        "unreadable": null,
        "etag": "sha256-1f2e3d4c" } }
  ]
}
```

- **`header`**: `title`; `marks`, shown beside the title; `meta`, a line of
  text under it, or `null`. The set's glyph comes from its type, as in the
  library.
- **`banner`**: a notice shown above whichever member is open, or `null`.
- **`defaultMember`**: the member the set's own URL opens, or `null` to
  open none and show the banner alone.
- **`sections[]`**: the set navigation, in order. A section has `title`,
  `count` (a number shown beside the title, or `null`), `note` (text, or
  `null`) and `empty` (an empty state `{ title, body }`, its `title` a
  string and its `body` text, shown when it holds nothing, or `null`). It
  holds either
  `groups` or `entries`; the other is `null`.
- **A group** has `tag` (a short code, or `null`), `heading`,
  `subheading` (or `null`), `empty` (text shown when it holds no entry, or
  `null`) and `entries`.
- **An entry** is a link to a member when `href` holds that member's
  set-relative path, and a note in its place when `href` is `null`. A note
  entry is drawn as a boxed note, its `label`, if any, as a title above
  its `notes`; it is how a place in a section shows an empty state or a
  document it cannot link. It carries:
  - `label`, its main text, or `null`, in which case a link entry shows
    no main text and its tokens, marks and path carry it; `path`, a path
    shown in monospace, or `null`; and `tag`, a short code, or `null`;
  - `tokens`, short styled words (`emphasis`, `muted` or `mono`);
  - `marks`, and `notes`, a list of text;
  - `details`, a headed list of text, or `null`;
  - `children`, nested entries. With `"reveal": "while-open"`, the
    children show only while the entry, or one of its descendants, is the
    open member; with `"always"`, they always show.
- **`members[]`**: how a member presents when it is open, by `path`. A
  member the document does not list presents as the plain member view.
  Each has:
  - `title`, overriding the plain member view's title, or `null`;
  - `marks` beside the title, and `notes`, a list of text, under it;
  - `body`: `replacements`, each `{ firstLine, lastLine, block }`, puts a
    block in place of the member's own lines from `firstLine` to
    `lastLine` inclusive, counted from 1 in the file `/api/docs` serves,
    frontmatter included. A line ends at `\n`, and a `\r` just before it
    belongs to the line ending. The rest of the body renders as markdown,
    as in the plain member view.
    `unreadable`, when not `null`, is a notice shown in place of the whole
    body. Replacements never overlap, and are ordered by `firstLine`.
    `etag` is the etag of the body the replacements count lines in, as
    `/api/docs` sends it in its `ETag` header without the quotes, or `null`
    when the member has no replacements, whether or not the view read its
    body. A member with replacements always has an etag, because a view
    replaces lines only in a body it read. A renderer whose fetched
    body has another etag shows that body without the replacements, and
    `null` agrees with any fetched body. `etag` narrowed on purpose: a
    readable outline was once served its etag with no replacements, and a
    body with nothing to rewrite now gets none, so it is never held back.
    The cost is accepted: when a change removes a member's last
    replacement, a document that arrives before the new body can show the
    old body's lines as markdown, until the new body replaces it.
- **A block** is a checklist or a sources block, told apart by `kind`.
  - `{ "kind": "checklist", summary, groups }`. `summary` is text or
    `null`. Each group has a `heading` (or `null`) and `items`. An item
    has `checked`, `tag` (or `null`), `text` (text), `meta` (a list of
    text) and `chips` (marks, which may link).
  - `{ "kind": "sources", heading, entries, emptyState, unread,
    linkOpensInNewTab }`, the
    sources a member cites. `heading` is a string. Each entry is
    `{ title, url, tier, venue, metadata }`: `title` is a string; `url`
    is the address as written when it begins `http://` or `https://`,
    in any case, and `null` otherwise, in which case the title is shown
    without a link; a linked title opens in a new tab, and
    `linkOpensInNewTab` is the string that tells a reader so; `venue` is a string or `null`; `metadata` is a list
    of `{ key, value }` strings in written order. `tier` is one of:
    - `{ "kind": "tiered", base, retracted, withdrawn, also }`: `base`
      is a mark; `retracted` and `withdrawn` are marks, or `null` when
      the source is not so marked; `also` is a list of marks, in written
      order;
    - `{ "kind": "rejected", label, text }`: a tier that could not be
      read, `label` naming it so and `text` the tier as written.

    `emptyState` is a line of text shown when the section lists no
    source, and `null` when it is not shown. `unread`, when not `null`,
    is `{ summary, lines }`: lines of the section that could not be read
    as a source, exactly as written and never rendered as markdown,
    behind a disclosure whose summary is `summary`. A section's state is
    reported only as far as the rendering needs it: a member with no
    Sources section has no `sources` block, and a section declared empty
    is a block with no entries and its `emptyState` set.
- **A mark** is `{ tone, pip, text, detail, href }`:
  - `tone` is `neutral`, `quiet`, `strong`, `accent`, `green`, `amber`,
    `red`, or `stage-1` to `stage-5`, an ordinal ramp;
  - `pip` is `filled`, `hollow`, `faded` or `null`, a dot before the text;
  - `detail` is a second part, shown split from `text`, or `null`; on a
    source's tier it is instead the tier's hover text;
  - `href` links the mark to a member, or is `null`.
- **A notice** is `{ tone, title, body, link }`: `tone` is `neutral`,
  `warn` or `error`, `title` is a heading or `null`, `body` is text, and
  `link` is `{ href, text }` to a member, or `null`. An `error` notice is
  announced as an alert.
- **Text** is a list of spans, each tagged by its `kind`, as a set member
  is: `{ "kind": "plain", "text": "…" }`, `{ "kind": "code", "text": "…" }`,
  shown in monospace, and `{ "kind": "link", "href": "…", "text": "…" }` to
  a member.

Conventions:

- **Absence.** Every key of a shape is always present. An absent value is
  `null`.
- **Wording.** Every label and line of text about the set's content is
  finished wording, chosen by the owning context. The frontend composes no
  such label. The page's own chrome is the renderer's, worded as the
  approved export words it, from the set's title and the member's path:
  - the removed state, and the toast that says a document was deleted;
  - the not-found state;
  - the link back to the set;
  - a checklist item's ticked and unticked text.
- **Paths.** Every `href` and `path` in a document is set-relative and
  never percent-encoded. It joins onto `root.setRelativePath` or
  `members[].setRelativePath` in the set response. This differs from
  `set.views[].href`, which is an API path with the `setId`
  percent-encoded.
- **Tolerance.** A renderer shows:
  - an unknown mark or notice `tone` as `neutral`;
  - an unknown `pip` as none;
  - an unknown `style` as plain text;
  - an unknown `reveal` as `always`;
  - an unknown span whose value is a string as that string; one whose
    value is an object as its `text`, when that is a string; and
    otherwise as nothing;
  - a section holding neither `groups` nor `entries` as its `empty`
    state;
  - a replacement with an unknown block as the lines it would replace;
  - a `sources` block holding a tier of an unknown `kind` as the lines it
    would replace.

  It ignores keys it does not know. The vocabulary only widens, apart
  from the deliberate narrowing of a member body's `etag`, and each value
  it gains has a fallback here.
- **No body.** The document holds no member body. A replacement names
  lines of the body instead, so the body is fetched, as for any member,
  from `/api/docs/{directory}/{setRelativePath}`. A replacement whose
  lines the fetched body no longer holds is dropped, and the next
  document, requested on the change event, corrects it.
- **Derivation.** A document is derived per request from the member index
  as it stands, and nothing is cached across requests. A consumer
  re-requests it when a change event arrives for the set; that is how
  derived state updates live. The owning context may read member bodies
  it names, after the snapshot, so a body removed in between reads as
  unreadable.
- **Snapshots.** The set response and a set view are separate snapshots,
  and may briefly disagree.

## Doc types response

Each entry of the doc types response gains a `set` field:

```ts
set: {
  root: string;
  documentSlots: string[];
  assetSlots: string[];
  presentation: "set-page" | "entry-point";
  statusRamp: string[] | null;
} | null
```

It is `null` for every doc type that is not a set.

`statusRamp` lists the statuses a set of the type moves through, in ramp
order, at most five; it is `null` when the type declares no ramp. A client
reading a response that omits it treats the type as declaring no ramp.
