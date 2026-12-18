---
type: "pr-description"
id: "305"
title: "[PP-159] Research which signals should drive the refactoring workflow"
date: "2026-12-18T00:49:14+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-159"
parent: "work-item:PP-159"
pr_url: "https://github.com/atomicinnovation/accelerator/pull/305"
pr_number: 305
tags: ["research", "topic-research"]
revision: "906abcf7ea1b5b6e9cba8048cbfe13639cd5d2b5"
repository: "accelerator"
last_updated: "2026-12-18T00:49:14+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-159] Research which signals should drive the refactoring workflow

## Summary

PP-159 proposes a refactoring workflow that finds and ranks refactoring
opportunities from objective signals. Its open questions are which
static analyses and metrics it should use, and whether it should propose,
plan or apply refactorings. This PR adds a finalised topic-research set
that answers both questions from the empirical literature and from
industry practice.

## Changes

- Add the research set
  `meta/research/topics/static-analysis-driven-refactoring/`: a brief, an
  outline of seven focus areas, ten findings researched at depth 2 with
  their level notes, a synthesis and a manifest marked `complete`.
- The synthesis ranks the candidate signals by the strength of their
  evidence. Cleaned change history that is adjusted for file size comes
  first. Size, coupling and architectural smells that use change history
  follow. Complexity metrics, smells about how work is split between
  classes, cohesion metrics and tool debt scores add little once size is
  known.
- The synthesis recommends a workflow shape for PP-159. Static analysis
  finds the problems. Cleaned change history ranks them. Small proposals
  appear at review time on code the developer is already changing. The
  workflow applies a refactoring only through a refactoring engine, or
  through an LLM edit that must pass layered checks before a human
  reviews it.
- The Sources section cites 335 distinct sources, merged from 390
  citations under the citing-once rule.

## Context

- Work item: `meta/work/PP-159-refactoring-workflow.md`
- Start with `synthesis.md`. Each finding answers one focus area from one
  source profile: `openalex` for the peer-reviewed literature, `web` for
  practice and tooling.

## Testing

- [x] Every document in the set passes
  `accelerator corpus frontmatter validate` (64 files, 0 failures).
- [x] `accelerator research topic counts static-analysis-driven-refactoring`
  reports the set fresh: 1 round, 10 findings, and the synthesis covers
  round 1.
- [ ] `mise run` was not run. The PR changes only Markdown under `meta/`,
  which no build, lint or test lane reads.

## Notes for Reviewers

- The findings quote web pages and paper abstracts. Some figures come
  from the full papers rather than the indexed abstracts, and the findings
  flag these. Check them against the papers before you quote them as
  exact numbers.
- Several figures come from vendors and have no independent replication.
  Examples are CodeScene's hotspot, code-health and LLM-correctness
  figures, Semgrep's agreement rates and Moderne's recipe comparison. The
  synthesis marks them as vendor figures.
- The main limit of the evidence is causal. No controlled study shows that
  refactoring code chosen by any of these signals reduces later defects or
  effort. The recommended workflow therefore includes a step that measures
  its own outcomes.
- The Open Threads section of the synthesis lists the questions a later
  round could pursue. Examples are the hotspot score against its parts,
  history filtering, and engine-backed against free-form LLM edits.
