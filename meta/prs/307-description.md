---
type: "pr-description"
id: "307"
title: "[PP-159] Add arXiv preprint evidence to the refactoring research"
date: "2026-12-18T15:03:29+00:00"
author: "Toby Clemson"
producer: "describe-pr"
status: "complete"
work_item_id: "PP-159"
parent: "work-item:PP-159"
relates_to: ["pr:305"]
pr_url: "https://github.com/atomicinnovation/accelerator/pull/307"
pr_number: 307
tags: ["research", "topic-research"]
revision: "599ff3b68c85679a63c3cdc441ce95606461dbd3"
repository: "accelerator"
last_updated: "2026-12-18T15:03:29+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# [PP-159] Add arXiv preprint evidence to the refactoring research

## Summary

PR #305 added a topic-research set on which static-analysis signals should
drive the PP-159 refactoring workflow. That set drew on the peer-reviewed
literature and on practitioner sources. This PR adds arXiv preprints as a
third source for all seven research questions, and updates the synthesis
to include them. The conclusions and the recommended workflow do not
change. The preprints add caveats and some detail.

## Changes

- Add `arxiv` to the source profiles in `brief.md` and to every question
  in `outline.md`.
- Add seven `arxiv` findings, one for each question, researched at depth 2.
  Each finding was composed from 5 level notes, and all 35 notes are
  included.
- Update `synthesis.md` to include the new findings. The additions are:
  - Summing method metrics up to file level inflates the correlation
    between size and complexity. Method-level bug labels are noisy.
  - Defect models built on change history lose accuracy as a project
    evolves. Step 2 of the recommended workflow now recomputes the history
    signals at regular intervals.
  - In one FindBugs dataset, developers acted on about 18% of warnings.
    LLM filters for false alarms do worse on datasets they have not seen.
  - Recommenders rank by one signal only. Developers mostly reject
    suggestions that do not match how they would refactor. Tracy, a
    business-value ranking method, has one 5-month industrial case study.
  - Refactoring engines and refactoring detectors have bugs and cover few
    languages. Tests that an LLM writes can lock in faulty behaviour.
  - The Extract Method figures are now exact: up to 76.3% of suggestions
    were hallucinations, of which 57.4% were invalid and 18.9% were not
    useful.
- The synthesis now cites 467 distinct sources, merged from 564 citations
  under the citing-once rule.
- Update `manifest.md`: 17 findings in 1 round, status `complete`.

## Context

- Work item: `meta/work/PP-159-refactoring-workflow.md`
- Follows PR #305, which added the set.
- Start with `synthesis.md`. The new findings are the
  `findings/*-arxiv.md` files.

## Testing

- [x] Every document in the set passes
  `accelerator corpus frontmatter validate` (0 failures).
- [x] `accelerator research topic counts static-analysis-driven-refactoring`
  reports the set fresh: 1 round, 17 findings, and the synthesis covers
  round 1.
- [ ] `mise run` was not run. The PR changes only Markdown under `meta/`,
  which no build, lint or test lane reads.

## Notes for Reviewers

- The arXiv evidence is thin. In most researchers' runs, 2 of their 3
  searches returned no records, and the fetch tool cut every abstract short
  before the results. Most level-2 notes therefore record gaps and mark
  claims as "unsupported" rather than add new figures.
- The level-1 note for question 11 contains two statements that its own
  researcher said its sources do not support: claims about the overlap and
  precision of six static-analysis tools, and an estimate that 70 to 90
  percent of warnings are not acted on. The composed finding marks both as
  unsupported. The note itself still contains them.
- The `arxiv` finding for question 07 describes about three-quarters of
  Extract Method suggestions as invalid. The exact split, used in the
  synthesis, is 76.3% hallucinations, of which 57.4% were invalid.
- Two level-2 researchers made 4 searches against the profile's limit of 3:
  question 08 follow-up 2-2 and question 10 follow-up 2-3. The extra
  searches returned nothing.
- Every researcher and composer prompt carried one extra instruction that
  the skill does not require: state only what the sources support, and
  mark everything else as unsupported.
