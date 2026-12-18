---
type: "topic-research"
id: "brief"
title: "Static-Analysis-Driven Refactoring Workflow"
date: "2026-12-17T15:49:59+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "brief"
source_profiles: ["web", "openalex", "arxiv"]
parent: "work-item:PP-159"
tags: ["research", "topic-research", "brief"]
last_updated: "2026-12-17T15:49:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Static-Analysis-Driven Refactoring Workflow

## Subject

Which static analyses and code-quality metrics best identify and prioritise
refactoring opportunities, and what shape a workflow built on those signals
should take: whether it proposes, plans or applies refactorings.

## Motivation

Work item PP-159 proposes a refactoring workflow for the Accelerator plugin
that surfaces and prioritises refactoring opportunities from objective
signals rather than from intuition. The epic's open questions are which
static-analysis tools and metrics feed the workflow, and whether the
workflow proposes, plans or applies refactorings. This research informs the
workflow's design: which signals it consumes, how it ranks refactoring
targets, and how far an LLM-driven workflow should go towards changing code
itself.

## Scope

In scope:

- Code-quality metrics and static analyses as refactoring signals:
  complexity measures, code smells, duplication, coupling and cohesion,
  architectural smells, and technical-debt indicators.
- Combining static signals with change history (churn, hotspots, change
  coupling) to prioritise where refactoring pays off.
- The empirical evidence that each signal predicts defects, maintenance
  effort, or developer-perceived refactoring value.
- Workflow shapes and degrees of automation: detection, recommendation,
  planning and application of refactorings, including LLM-driven
  refactoring and how its safety is assured.

Out of scope:

- Comparisons of commercial products or editions as a shopping list.
- Tools or analyses that serve a single programming language; the research
  stays language-agnostic.

## Questions

1. Which static-analysis signals and code-quality metrics have empirical
   evidence that they identify code worth refactoring, and how strong is
   that evidence for each?
2. How should static signals combine with version-control history to rank
   refactoring targets, and what does the evidence say about hotspot-style
   prioritisation?
3. How well do metric-flagged refactoring candidates agree with what
   developers judge worth refactoring, and what false-positive rates do the
   signals show?
4. What workflow shapes exist for refactoring driven by these signals, from
   detection through recommendation and planning to application?
5. How far should an LLM-driven workflow go towards applying refactorings
   itself, and what does the evidence say about the correctness and
   behaviour preservation of LLM-applied refactorings?

## Success Criteria

The dossier ranks the candidate signals by the strength of the empirical
evidence behind each, names the evidence for every rank, and recommends a
workflow shape — the signals it consumes, how it prioritises, and whether
it proposes, plans or applies refactorings — with the evidence for that
recommendation and the risks it carries.
