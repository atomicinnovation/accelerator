---
type: "adr"
id: "ADR-0081"
title: "A Set's Owning Context Presents It as a Set Page Document"
date: "2026-12-13T09:02:11+00:00"
author: "Toby Clemson"
producer: "create-adr"
status: "accepted"
decision_makers: ["Toby Clemson"]
parent: "work-item:PP-1002"
relates_to: ["adr:ADR-0069", "adr:ADR-0077", "adr:ADR-0078", "adr:ADR-0080", "adr:ADR-0082"]
tags: ["visualiser", "server", "frontend", "set-model", "corpus", "architecture"]
last_updated: "2026-12-15T21:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# ADR-0081: A Set's Owning Context Presents It as a Set Page Document

**Date**: 2026-12-13
**Status**: Accepted
**Author**: Toby Clemson

## Context

ADR-0077 gives the visualiser a generic set model. The set response lists
a set's root and members, each with its frontmatter, and derives nothing
from them. ADR-0078 makes doc types declared data. One of its consequences
is that the visualiser holds no knowledge of any named doc type, which a
boundary test keeps true. It also puts a set's `Presentation` (set page
or entry point) in the corpus. ADR-0080 gives each context a declarations
crate, and a declarations assembly that hands every declaration to the
composition roots.

A topic-research set page needs more than the member listing:
- which findings answer which outline item;
- what state each pair is in;
- whether the synthesis is stale;
- which members are not recognised, and why;
- which member the set opens on.

Those rules belong to the `research` crate. The approved design also
words every mark and state in research's own vocabulary.

The visualiser server is a single crate that is its own composition root.
ADR-0069's crate rules let an adapter depend on its own context and on
platform contexts, but never on a composition root. The `corpus` crate is
a pure platform domain, with no serde.

Planning first put a research module inside the server, serving the
research domain's reading of a set as JSON at its own route, for a
research-specific page in the frontend. That kept the rules in research,
but the server and the frontend would both have known topic research by
name.

## Decision Drivers

- The visualiser's server, and the set page in its frontend, stay
  doc-type-agnostic: they hold no route, model, component or label of any
  one set type. The frontend's static list of doc types, which ADR-0078
  allows for glyphs and status chips, is not widened.
- The domain that owns a set's rules owns how the set is presented,
  wording included.
- Adding a view for another set type needs no change to the visualiser.
- ADR-0069's crate rules, as extended by ADR-0080, hold.

## Considered Options

1. **A research context inside the server**, serving the topic reading as
   JSON at `/api/research/topics/{setId}`, rendered by a research page in
   the frontend.
2. **A generic route serving the semantic view**, rendered by
   research-specific frontend components behind a generic view slot. The
   server stays agnostic, but the frontend does not.
3. **The view's rules declared as data** in the declarations, for the
   server to interpret. Only member recognition is close to data. Question
   folding, the outline grammar, pair states and staleness would become a
   rule language in the corpus, with an interpreter in the server.
4. **Markup rendered by the owning context**, as HTML or markdown that the
   frontend inserts. The frontend would stay agnostic, but the owner would
   own markup and styling, the page's interactions (the open member, links
   revealed under it, live update) would have no structure to act on, and
   the frontend would have to sanitise what it inserts.
5. **A set page document, presented by the owning context and rendered
   generically** (chosen).

The rejected `GET /api/sets/{type}/{setId}/derived` would have served one
set type's facts from a generic resource, and fits none of these.

## Decision

We will let a set's owning context present the set as a **set page
document**: the page's layout and presentation as data. The visualiser
serves the document and renders it without knowing whose it is.

- **The model and the port.** The document's model and the
  `SetPresenter` port live in `corpus::set::page`, as plain Rust beside
  `Presentation`. A presenter names the set declaration it presents and
  its view's name. It names the member bodies it needs, then presents the
  set from a snapshot of its members and those bodies.
- **Identity.** A presenter is matched to its set type by pointer equality
  with its `static` declaration. Building the catalogue refuses a
  declaration paired with two set types.
- **The views assembly.** A `views` crate, with a new `views-assembly`
  role, assembles every context's presenters, as the declarations
  assembly assembles declarations. It depends only on platform domains
  and adapters, and only composition roots depend on it. This extends
  ADR-0069's role table, following the precedent ADR-0080 set.
- **Routes and links.** Every view is served at
  `GET /api/sets/{type}/{setId}/views/{name}`. The set response
  advertises a set's views as `set.views: [{ name, href }]`, ordered by
  name, and `[]` for a set type with none.
- **One view per set type.** A set type presents at most one view, the
  one its set page renders; the views assembly's tests enforce it. A
  second view needs a decision on which one the page renders.
- **Built-in set pages have views.** Every built-in set type presented as
  a set page has a presenter, which the views assembly's tests enforce. A
  declared set type with no view is still served, and its page lists its
  members plainly.
- **One generic renderer.** The frontend renders every document with the
  same components. Every label arrives as finished wording, and an
  unknown value renders by stated tolerance rules.
- **No member body.** A document holds no member body. Where a member's
  page replaces part of its body, it names the lines to replace.
- **Only the document goes on the wire.** A context's domain model stays
  in Rust. A consumer of its structured facts would be a separately named
  view, with a deliberate decision to widen the port.
- **The fence.** No source in the server names a set-owning context's
  crate, with no exemption, and a source scan keeps it so. This keeps
  ADR-0078's consequence whole, and extends it to the set page.

Topic research is the first context to present a view. Its `topic` view
is built by `research-views`, an adapter of the research context, from
the research domain's topic reading. The wire contract is specified in
`meta/specs/2026-11-24-set-member-api.md` under "Set views".

## Consequences

### Positive

- The research domain's rules and wording live once, in research, and the
  page shows exactly what research presents.
- The server and the frontend name no set type, and need no change when
  another context presents a view.
- The set page document is typed in Rust and serialised by one generic
  wire module in the server, so its shape is tested where it is served.
- The page's own decisions become research rules, such as the member the
  set opens on and the default depth, and are tested there.

### Negative

- The page document's vocabulary must stay generic and stable, and it is
  first shaped by a single page. Each new need of a presenter widens it
  deliberately.
- The approved design's wording moves from the export into Rust, and is
  kept equal to the export by tests rather than by sharing code.
- A generic renderer must reproduce the approved look from generic
  components, measured against the visual baselines.
- The crate model gains a role, and a crate to register for the assembly.
- A presenter is matched by pointer equality with a `static`
  declaration, so an equal but distinct declaration finds no presenter.
- The set response and a view are separate snapshots, and a line
  replacement can briefly name lines a changed body no longer holds.

### Neutral

- `corpus` gains a presentation vocabulary that only the visualiser
  renders, beside the `Presentation` it already declares.
- Design inventories, presented as entry points, have no view.
- The research naming rule the topic reading applies is recorded separately,
  in ADR-0082.

## References

- `meta/work/PP-1002-derived-set-response-for-topic-research.md`: the
  story that adds the topic page
- `meta/work/PP-1001-topic-research-set-page.md`: the generic set page
  renderer
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`:
  the implementation plan
- `meta/specs/2026-11-24-set-member-api.md`: the wire contract
- `meta/decisions/ADR-0069-crate-dependency-rules-for-the-hexagonal-cli-workspace.md`
- `meta/decisions/ADR-0077-generic-set-model-for-directory-doc-types.md`
- `meta/decisions/ADR-0078-doc-types-as-declared-data.md`
- `meta/decisions/ADR-0080-domain-declarations-crates.md`
