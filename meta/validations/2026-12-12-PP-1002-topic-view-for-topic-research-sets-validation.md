---
type: "plan-validation"
id: "2026-12-12-PP-1002-topic-view-for-topic-research-sets-validation"
title: "Validation Report: Topic View for Topic-Research Sets Implementation Plan"
date: "2026-12-14T23:28:37+00:00"
author: "Toby Clemson"
producer: "validate-plan"
status: "complete"
result: "pass"
target: "plan:2026-12-12-PP-1002-topic-view-for-topic-research-sets"
tags: ["research", "visualiser", "research-crate", "topic-research"]
last_updated: "2026-12-14T23:28:37+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Validation Report: Topic View for Topic-Research Sets Implementation Plan

Validated at revision `e2d8577dcbb1` ("Record PP-1002's Phase 10 manual
checks as passed and the plan as done"). The plan's 57 checklist items
are all ticked, and none is unticked. Each phase was compared against the
code by an independent read. The full local CI mirror was then re-run
from a clean working copy.

### Implementation Status

✓ Phase 1: Decisions on Record - Fully implemented (ADR-0081 and ADR-0082
are `accepted`)
✓ Phase 2: The `unicode-text` Utility Crate - Fully implemented
✓ Phase 3: The `research-views` Crate and the Fence - Fully implemented
✓ Phase 4: Layout and Shape, Both Ways - Fully implemented
✓ Phase 5: Stored Values and Manifest Rules - Fully implemented
✓ Phase 6: Recognition - Fully implemented
✓ Phase 7: Outline, Focus Areas and Pairs - Fully implemented
✓ Phase 8: `conduct` and the Consultation Gate Follow Recognition - Fully
implemented
✓ Phase 9: The Topic Reading, the Set Page Document and the Topic Page -
Fully implemented
✓ Phase 10: Serving Set Views - Fully implemented

### Automated Verification Results

✓ `mise run` exits 0 (1032 s); the working copy is unchanged afterwards
  - `test:unit:cli`: 9343 run, 9343 passed, 2 skipped
  - `test:unit:tasks`: 6234 passed
  - `test:unit:frontend`: 2812 passed
  - `test:e2e:visualiser`: 361 passed
  - `test:integration:eval-fixtures`: 198 passed;
    `test:integration:skill-invocation`: 158 passed;
    `test:integration:conformance`: 32 passed
  - `public-api:check`, `pup:check`, `deny:check` and
    `lint:crate-dependencies:check` all pass within the run
✓ `mise run test:integration:pup`: 178 passed (this lane is not part of
the default task)
✓ `accelerator corpus frontmatter validate --file` passes for ADR-0081,
ADR-0082, PP-1001 and PP-1002

The live `mise run eval:ask-and-report` (125 sessions) and the Phase 8
headless `claude -p` checks were not re-run. The plan records them as
passed on 2026-12-14.

### Code Review Findings

#### Matches Plan:

- `unicode-text` holds the ICU facts. `research-adapters` and
  `research-views` delegate to it, and both public surfaces are as
  recorded.
- The fence: the visualiser server names no research crate.
  `doc_type_declarations_are_single_source` checks both its sources and
  its manifest. `views::presenters()` is the only route through which
  research presenters reach the server.
- `topic_set_shape` checks layout and shape in both directions.
- Recognition works by exact name and lower-case `.md`. Level notes are
  joined to their finding or marked orphaned. Misnamed extensions are
  judged by an exact sibling match (D45, D57).
- Manifest trust, staleness, round grouping, ticks, focus areas, finding
  order and pair states all match their phase text. Every named test is
  present.
- `conduct` stops right after reading its round inputs, before any ledger
  write or spawn, for an unread outline or a misnamed extension. An
  unread brief is only ever a warning. `ask` and `report` are refused at
  the documents gate after the status and freshness gates (D53).
- The eval harness accepts as findings exactly the files the CLI accepts.
- `TopicReading::of` only composes research's rules. Since D83 and D84,
  the finding count and the outline's presence are facts of the reading.
- `corpus::set::page` has no knowledge of research. The topic page's
  wording matches the approved export label for label.
- `GET /api/sets/{type}/{setId}/views/{name}` returns:
  - 400 for an unknown type token;
  - 404 for a non-set type, an unknown set or an unknown view.

  `set.views` is `[]` when a set has no presenter. The snapshot is taken
  under both index read locks. The spec's example document is compared
  whole against the serialised wire form.

#### Deviations from Plan:

Every deviation below is recorded in the plan's notes or Decision Log.

- `Frontmatter::Parsed` holds `Box<Fields>` (D21).
- `Manifest` gained `title`, and `Fields` gained six fields. Both came
  from Phase 9.
- `research-views` depends on `corpus` and `research-declarations` from
  Phase 3 onward, as Phase 9 plans.
- Some tests were split or renamed:
  - `each_standing_and_remedy_has_its_name` became two tests;
  - one task test was shortened to fit 80 columns;
  - some research-adapters tests were renamed.
- The Phase 8 filter used `package(accelerator-research)`, because that
  is `research-cli`'s package name.
- `topic_outstanding.rs`'s two unread-brief warning tests run in query
  mode, not `--start`. This change is not logged, but it does not change
  what is asserted.
- The frontend's page types are named `PageSection`, `PageGroup`,
  `PageEntry` and `PageText`. Only the names differ, and the wire shape
  is unaffected.

#### Potential Issues:

None of these blocks the plan. They are ordered by how likely a user is
to meet them.

1. **A stale doc comment.** `cli/visualiser/server/src/frontmatter.rs:13-14`
   says the JSON form "loses a non-finite float and the mapping's order".
   The plan's own 2026-12-14 correction says only the order is lost,
   because the corpus parser reads `.inf` and `.nan` as text.
2. **The SKILL.md stop rows overstate or misquote the CLI**
   (`skills/research/research-topic/SKILL.md:714-715`).
   - "Nothing was researched" is false when the stop comes on a continued
     run (`--run`) after earlier batches have spawned. The
     `a_continued_run_stops_when_its_outline_loses_its_kind` test
     exercises that path.
   - The misnamed row says "where it says that name is taken", but the
     CLI line says "remove it or merge it into X" and never says "taken".
3. **"Taken" is judged differently for reports than for findings.**
   `misnamed_reports` (`cli/research-adapters/src/topic.rs:200-209`)
   checks the name against files only. Findings check against every
   entry, directories included. So a `reports/cost.md/` directory would
   produce a rename remedy that cannot succeed.
4. **A titled round heading is not recognised.** `## Round 2 — Scoping`
   starts no group (`cli/research/src/topic/outline.rs:122-124`), so its
   items silently join the previous round. The template and every sample
   write a bare `## Round N`, so only a hand-edited outline is affected.
5. **A blank or padded `kind`** (`kind: ""` or `"finding "`) is reported
   as `NotAMemberKind` rather than `NoKind`. `kind` is not blank-filtered
   the way `question` and `title` are
   (`cli/research/src/topic/member.rs:91`).
6. **The source scanner has lexical gaps.** In
   `cli/cli-test-support/src/source_scan.rs`:
   - `'\''` ends one byte early (`:342-347`);
   - `br"…"` is not read as a raw string;
   - nested block comments end at the first `*/`.

   None of these has a test. The fence's source regex also needs
   `research::` written on one line.
7. **Pup rules allow more than the plan meant.**
   `research_views_reads_no_world` denies `fs`, `process`, `net` and
   `env`, but still permits `std::io`, `std::os`, `std::thread` and
   `std::time`. `unicode_text_reads_no_world` does not deny `std::env`.
   The rules are written exactly as the plan asked; the coverage is
   just weaker than the names suggest.
8. **The page counts single lists.** `topic_page.rs:270,291,303` word
   `counted(x.len())` for the unmatched findings, reports and
   unrecognised members. I read this as showing the size of a list the
   reading carries, which D83 allows, rather than working out a new
   fact. The author should confirm that reading.
9. **Some comments restate code**, against the repository's comment
   policy:
   - `set_snapshot.rs:11-12`, `set_views.rs:36-37`,
     `set_presenters.rs:21-23` and `tests/common/mod.rs:42-43,57` in the
     visualiser server;
   - `brief.rs:11-12`, `layout/entry.rs:68-69` and
     `outline.rs:37-38,100-101` in `research`;
   - `plan_wording.rs:162-163` and the `read_round_inputs` doc comment;
   - `tests/integration/pup/test_import_rule.py:2629-2631`.

### Manual Testing Required:

All of the plan's manual checks are recorded as done by the implementer
or the author. The one check still open belongs to the next work item:

1. Rendered set page (PP-1001):
   - [ ] Once PP-1001's renderer is built, open the eval sample's
     topic-research set in the browser and confirm the topic page
     renders: ten findings under six focus areas; the level notes
     `1.md` then `2-1.md`; the "Synthesised" mark; no stale mark.

### Recommendations:

2026-12-14 follow-up: Potential Issues 1, 2 and 3 were fixed after this
validation.
- The comment now names only the lost order.
- The two SKILL.md rows now say "Nothing further was spawned and the
  manifest was not edited" and quote the CLI's two remedies. Tests in
  `test_research_structure.py` pin both rows.
- A misnamed report is now judged against every entry in `reports/`,
  pinned by
  `a_misnamed_report_whose_lower_case_name_is_a_directory_is_to_be_removed_or_merged`.

The first three recommendations below are therefore done.

- Fix the stale comment at `frontmatter.rs:13-14` before merging.
- Reword SKILL.md's two stop rows:
  - say that no further research was done and the manifest was not
    edited;
  - match the CLI's "remove it or merge it into" wording.
- Judge a report's taken name against every entry, as findings are
  judged, and add a test.
- Run `/clean-comments` over the restating comments listed in
  Potential Issues 9.
- Move the PP-1002 work item (`meta/work/PP-1002-…`) off
  `status: "ready"`, now that the plan is done.
- Consider tests for:
  - a titled round heading;
  - a blank `kind`;
  - a set id containing `/` or non-ASCII characters, followed through
    axum;
  - the scanner's `'\''` case.
