---
type: "adr"
id: "ADR-0082"
title: "Research Documents Are Recognised Only at Their Exact Names"
date: "2026-12-13T09:02:11+00:00"
author: "Toby Clemson"
producer: "create-adr"
status: "accepted"
decision_makers: ["Toby Clemson"]
parent: "work-item:PP-1002"
relates_to: ["adr:ADR-0077", "adr:ADR-0078", "adr:ADR-0081"]
tags: ["research", "topic-research", "naming", "conduct"]
last_updated: "2026-12-15T21:30:00+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# ADR-0082: Research Documents Are Recognised Only at Their Exact Names

**Date**: 2026-12-13
**Status**: Accepted
**Author**: Toby Clemson

## Context

A topic-research set's documents are read by three parts of the research
domain:
- the topic reading, which the visualiser's topic page presents (ADR-0081);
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

ADR-0077 makes the set shape the contract for every reader except the
owner, and puts a file that fits no slot outside the set. The research
domain is the owner, so it may judge its own directory by stricter rules,
but the visualiser only ever sees the shape's members.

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
3. **Recognise every name in any letter case.** `Outline.md` would be the
   outline. On a case-sensitive volume `outline.md` and `Outline.md` can
   both exist, so which one is read would depend on the platform, and a
   writer that allocates lower-case names could still write beside, or
   over, a document it did not recognise.
4. **One exact-name recognition, shared by every reader** (chosen).

## Decision

We will recognise a research document only at its exact name, with a
lower-case `.md` extension, through one recognition in the `research`
crate that the topic reading, `conduct` and the consultation gate share.

- **Where each kind lives:**
  - the brief, the outline and the synthesis at `brief.md`, `outline.md`
    and `synthesis.md`;
  - a finding at `findings/<name>.md`, where `<name>` is a numbered
    finding entry;
  - a level note at `findings/<name>.levels/<lineage>.md`;
  - a report at any visible `<name>.md` directly in `reports/`.
- **The topic reading** lists every other member as unrecognised, with one
  of six reasons:
  - `unparseable`: its frontmatter does not parse;
  - `not-member-kind`: its `kind` names no member kind;
  - `no-kind`: it has no frontmatter, or no `kind`;
  - `misplaced`: it is outside its kind's home, the top level,
    `findings/` or `reports/`;
  - `misnamed`: it is in its kind's home, but not at a name its kind
    takes;
  - `orphaned`: it is a level note whose finding is not recognised.
- **The brief and the outline.** A brief or outline is present when a
  top-level entry is named as it in any letter case, so `outline.MD` and
  `Outline.md` are both present as the outline. A present brief or outline
  that is not recognised reads as absent:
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
  - a brief or outline without `kind`, or named in another letter case
    (such as `outline.MD`, or an `Outline.md` that macOS read as
    `outline.md`), now warns, stops or is refused, naming the rename.
- The topic page cannot show a stem in another case. The set shape admits
  `outline.MD` but not `Outline.md`, so the visualiser never indexes an
  `Outline.md`. The topic page shows the outline as absent, saying that
  one named in another case cannot be shown, while `conduct` names it.
- `research topic counts` refuses a set holding a `.MD` finding, level
  note or report, with `E_TOPIC_RESEARCH_MISNAMED_EXTENSION`, so
  `synthesise`, `finalise` and `report` stop until it is renamed.

### Neutral

- The gate's freshness check reads `manifest.md` and `synthesis.md` only
  when the set root's listing holds that exact name, whatever their
  `kind`, so a case-insensitive volume reads no `Synthesis.md` as the
  synthesis.
- A finding, level note or report whose extension is the wrong case
  stops `conduct`, `counts` and the gate alike, each naming the entry and
  its fix.
- The skill's `conduct` precondition accepts an `outline.md` in any
  letter case, so on every filesystem the CLI judges an `Outline.md` and
  stops `conduct`, naming the rename.
- The any-letter-case presence rule covers only the brief and the
  outline. A synthesis in another letter case is not named: `conduct`
  does not read the synthesis, the gate's freshness check reads only an
  exact `synthesis.md`, and the visualiser cannot see a stem in another
  case.
- Skill-written sets are unaffected.

## References

- `meta/work/PP-1002-derived-set-response-for-topic-research.md`
- `meta/plans/2026-12-12-PP-1002-topic-view-for-topic-research-sets.md`
- `meta/decisions/ADR-0077-generic-set-model-for-directory-doc-types.md`
- `meta/decisions/ADR-0078-doc-types-as-declared-data.md`
- `meta/decisions/ADR-0081-a-sets-owning-context-presents-it-as-a-set-page-document.md`
