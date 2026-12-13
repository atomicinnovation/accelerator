---
type: "adr"
id: "ADR-0082"
title: "Research Documents Are Recognised Only at Their Exact Names"
date: "2026-12-13T09:02:11+00:00"
author: "Toby Clemson"
producer: "create-adr"
status: "proposed"
parent: "work-item:PP-1002"
relates_to: ["adr:ADR-0078", "adr:ADR-0081"]
tags: ["research", "topic-research", "naming", "conduct"]
last_updated: "2026-12-13T09:02:11+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# ADR-0082: Research Documents Are Recognised Only at Their Exact Names

**Date**: 2026-12-13
**Status**: Proposed
**Author**: Toby Clemson

## Context

A topic-research set's documents are read by three parts of the research
domain:
- the topic view, which the visualiser's topic page presents (ADR-0081);
- `conduct`'s planner, which decides what to research next;
- the consultation gate, which decides whether `ask` and `report` may
  answer from the set.

Today they disagree about names:
- **The set shape.** Under ADR-0078 a slot matches a file's extension in
  any case, so `outline.MD` is a member.
- **`conduct` and the gate.** They read `brief.md` and `outline.md` by
  path, whatever the document's `kind`.
- **On macOS.** The default APFS volume is case-insensitive, so
  `Outline.md` resolves as `outline.md`.
- **Findings and reports.** Their entry rules accept `.md` in any case.

A page that judged names one way, while `conduct` and the gate judged them
another, would show a set differently from how the workflow reads it. A
finding named `.MD` could be overwritten by a writer that allocates the
lower-case name. The skill's templates always write exact lower-case
names with a `kind`, so only hand-made or hand-renamed documents differ.

## Decision Drivers

- Every reader in the research domain reads a set alike.
- No document is silently read around, or written over.
- A breaking change is visible, named and fixable by the user.
- The set shape stays as ADR-0078 decided.

## Considered Options

1. **Read any extension case, as the set shape admits.** This keeps
   today's behaviour, and leaves the readers' disagreement and the
   overwrite risk.
2. **Each reader keeps its own naming rule.** The page and the workflow
   then disagree about which documents a set holds.
3. **One exact-name recognition, shared by every reader** (chosen).

## Decision

We will recognise a research document only at its exact name, with a
lower-case `.md` extension, through one recognition in the `research`
crate that the topic view, `conduct` and the consultation gate share.

- **Where each kind lives:**
  - the brief, the outline and the synthesis at `brief.md`, `outline.md`
    and `synthesis.md`;
  - a finding at `findings/<name>.md`, where `<name>` is a numbered
    finding entry;
  - a level note at `findings/<name>.levels/<lineage>.md`;
  - a report at any visible `<name>.md` directly in `reports/`.
- **The topic view** lists every other member as unrecognised, with one
  of six reasons:
  - `unparseable`;
  - `not-member-kind`;
  - `no-kind`;
  - `misplaced`;
  - `misnamed`;
  - `orphaned`.
- **The brief and the outline.** A brief or outline that is present but
  unrecognised reads as absent:
  - `conduct` warns about an unrecognised brief, and researches only
    `web`;
  - `conduct` stops with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ` on an
    unrecognised outline, before any spawn or manifest edit;
  - the gate refuses `ask` and `report` at a documents gate on either.
- **Misnamed extensions.** A finding, level note or report named right
  apart from its extension's case is never read and never written over.
  `conduct` stops with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` before any
  spawn, naming each entry and its remedy: rename it, or remove or merge
  it when the lower-case name is taken.
- **The set shape stands.** ADR-0078's case-insensitive extension rule
  still decides what the corpus indexes. Recognition, not the shape,
  decides what the research domain reads.

## Consequences

### Positive

- The page, `conduct` and the gate agree on which documents a set holds.
- A wrong-case finding, level note or report can no longer be overwritten
  or silently dropped. `conduct` names it and its fix.
- Every unrecognised member is shown on the page with its reason.

### Negative

- It is a breaking change for hand-renamed documents:
  - a `.MD` finding, level note or report now stops `conduct`;
  - a brief or outline without `kind`, or with a wrong-case extension,
    now warns, stops or is refused;
  - an `Outline.md` that macOS read as `outline.md` is now absent, with
    no warning.
- `research topic counts` no longer counts a `.MD` finding, so a manifest
  count that included it reads as stale.

### Neutral

- The gate's freshness check still reads `manifest.md` and `synthesis.md`
  by path, whatever their `kind`. This is a known divergence, left for a
  follow-up.
- The skill's own reading of `outline.md` is unchanged. A hand-renamed
  `Outline.md` resolves for the skill on macOS but is absent to the CLI,
  so `conduct` plans nothing.
- Skill-written sets are unaffected.

## References

- `meta/work/PP-1002-derived-set-response-for-topic-research.md`
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
- `meta/decisions/ADR-0078-doc-types-as-declared-data.md`
- `meta/decisions/ADR-0081-a-sets-owning-context-presents-it-as-a-set-page-document.md`
