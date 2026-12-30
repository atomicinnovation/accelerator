---
type: "work-item-review"
id: "draft-kqf9yp-give-the-release-jobs-their-own-cache-names-review-1"
title: "Work Item Review: Give the release jobs their own cache names"
date: "2026-12-30T12:34:38+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
target: "work-item:PP-1126"
work_item_id: "PP-1126"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 3
tags: []
last_updated: "2026-12-30T12:37:41+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Give the release jobs their own cache names

**Verdict:** REVISE

The item is a small, coherent task that says plainly what a separate name does
not protect. Its one weak part is the specification of the separation test:
the breakages could not be counted, one rule had an unclear subject, and a
release job that overrides its whole cache key was not covered. The other
points are missing couplings to later cache work and small wording conflicts.

### Cross-Cutting Themes

- **The separation test's rules** (flagged by: clarity, testability, scope) —
  requirement 3 bundles many breakages and leaves names with expressions
  undefined.
- **Links to other cache work** (flagged by: completeness, dependency) —
  PP-1028 is missing, and the frontmatter omits items the body relies on.

### Findings

#### Major

- 🟡 **Clarity**: 'Any of these names starts with an expression' has no clear referent
  **Location**: Requirements
  The last failure condition in requirement 3 covers 'any of these names', but the preceding bullets mention mise prefixes, `cache_key`, `shared-key`, `key` and `restore-keys` lines, and the requirement also defines 'the release names'. The condition speaks only of what a name starts with, while the `shared-key` rule asks whether the value contains a release job's id, so it is unclear what should happen when an expression appears later in a `shared-key`.
- 🟡 **Testability**: The set of breakage cases cannot be counted
  **Location**: Acceptance Criteria
  The third criterion says each breakage in requirement 3 has its own case, but the five bullets there bundle many distinct breakages. For example, one bullet covers `prefix-key`, `add-job-id-key`, a release job's `shared-key` and another job's `shared-key`, and another covers three `actions/cache` forms, two inputs and two protected prefixes.
- 🟡 **Testability**: A release job that sets `cache_key` is not a listed breakage
  **Location**: Requirements
  Requirement 3 checks `cache_key` only on other jobs' mise steps. For a release job it checks only the prefix, so a release job with the correct `cache_key_prefix` and a `cache_key` pointing at the shared `mise-v1` name matches none of the listed failures.

#### Minor

- 🔵 **Clarity**: Out of scope wording conflicts with Open Questions on stronger measures
  **Location**: Requirements
  The out-of-scope list excludes the stronger measures 'until the user chooses one', which implies that a chosen measure then enters this item. Open Questions says each measure 'would be its own item', and Drafting Notes says the three questions are not part of this item.
- 🔵 **Clarity**: 'The user' is never identified
  **Location**: Context
  'The user' makes the decisions throughout the item: choosing separate names, rejecting alternatives, changing the default token permission and approving releases. The item never says who this is, and Drafting Notes also refers to 'the request' and 'the brief' without a source.
- 🔵 **Clarity**: Install timings for the same two jobs look contradictory
  **Location**: Technical Notes
  Open question 2 says two `test-e2e` macOS jobs without an entry installed all 15 tools in 13 and 15 seconds. Technical Notes says the install step took 34 and 53 seconds in 'the two `test-e2e` macOS jobs without an entry', with saving included.
- 🔵 **Clarity**: Unclear whether the two post-merge criteria keep the item open
  **Location**: Acceptance Criteria
  The note after the criteria says the last two can be shown only by prereleases on `main` after the merge. It then says that reading the `release` log 'does not hold this item open', but it does not say directly whether the two `prerelease` criteria do.
- 🔵 **Completeness**: Requirements do not name the workflow file or the test's home
  **Location**: Requirements
  Requirement 1 does not say which workflow file holds the `prerelease` and `release` jobs, and requirement 3 asks for a unit test without saying where it belongs. The files, `main.yml` and `test_workflows.py`, are named together only in a merge-conflict note under Dependencies.
- 🔵 **Dependency**: PP-1028, which re-keys the mise cache, is not named
  **Location**: Dependencies
  PP-1028 ("Cache what every CI run downloads") plans to key the mise cache on tool pins rather than the whole `mise.toml`, and to add caches for Playwright, npm, uv and the Rust toolchain. This item sets the mise prefix on two of the steps that work may change, and its test constrains `cache_key`, `cache_key_prefix` and `actions/cache` keys, yet PP-1028 appears nowhere in it.
- 🔵 **Dependency**: The PP-1016 note misses its sccache option
  **Location**: Dependencies
  The Dependencies section says only that the test limits which `shared-key` PP-1016 can use. PP-1016 also plans to try sccache's GitHub Actions backend first for shared compiles, and requirement 3's test covers only `mise-action`, `rust-cache` and `actions/cache` steps.
- 🔵 **Dependency**: The need for a writable, retained Actions cache is not listed
  **Location**: Dependencies
  The last two acceptance criteria need GitHub Actions to accept a new mise entry and keep it until a later `prerelease` restores it. Technical Notes says the store is over its 250 GB limit and removes the least recently used entries, but Dependencies does not mention this.
- 🔵 **Scope**: The guard test is most of the work, but the item presents it as a small addition
  **Location**: Requirements
  The production change is two workflow lines, but requirement 3 asks for a test over every workflow file that covers mise prefixes and `cache_key`, three `rust-cache` settings, `actions/cache` keys and restore keys, and names that start with an expression, with a case for each breakage. The Summary calls this "a test that keeps every other job off the release jobs' names", does not say that it also guards the unchanged cargo names, and the measures table gives its cost as "One test".
- 🔵 **Testability**: The `shared-key` rule cannot be decided when an expression is not at the start
  **Location**: Requirements
  The test fails when a name starts with an expression, because it cannot read what the name starts with. The `shared-key` rule is about whether the value contains a release job's id, so a value such as `build-${{ matrix.name }}` is equally unreadable but is not a listed failure.
- 🔵 **Testability**: The test could pass when a release job or its mise step is missing
  **Location**: Requirements
  The release-side check is worded as a release job's mise step having another prefix or none. It does not say what happens when an expected release job, or its `jdx/mise-action` step, is not found.
- 🔵 **Testability**: No criterion proves the test reads workflow files other than `main.yml`
  **Location**: Acceptance Criteria
  Requirement 3 says the test reads every file in `.github/workflows`, but the failing cases in the third criterion are all copies of `main.yml`. The second criterion only shows the test passes on the current files, which it would also do if it read `main.yml` alone.
- 🔵 **Testability**: The restore check could fail through eviction rather than a fault
  **Location**: Acceptance Criteria
  The last criterion expects a later `prerelease` seeking the same mise key to restore the entry `prerelease` saved. Technical Notes say the repository was over its cache limit on 30 December, where GitHub removes the least recently used entries, so a correct change could still miss.

#### Suggestions

- 🔵 **Clarity**: Some project terms are used without explanation
  **Location**: Technical Notes
  Several terms assume knowledge the item does not give or link: 'PP-1014's tools' with its 'baseline inventory', 'coverage check' and 'timing tool' in Technical Notes, and the lint exception 'like the one for `queue`' in Open Questions. PP-1014 is described only later, in Drafting Notes, as the CI epic.
- 🔵 **Clarity**: 'The README' does not say which README
  **Location**: Summary
  The Summary says 'The README must say so' without naming a file. Only requirement 4 shows that `tasks/README.md` is meant.
- 🔵 **Completeness**: Frontmatter relations omit items the body lists as related
  **Location**: Frontmatter: relates_to
  `relates_to` lists PP-1039, PP-1017 and PP-1026, but the References section also lists PP-1116, PP-1119 and PP-1016 as related. PP-1116 is where the risk was first written down, and PP-1119 changes the same files.
- 🔵 **Dependency**: The effect on PP-1116's open question is not stated
  **Location**: Dependencies
  References says PP-1116's open question 1 is where this risk was first written down, and Context says the user chose not to leave the matter there. Dependencies does not say what this item changes for PP-1116, and `relates_to` lists none of PP-1116, PP-1119 or PP-1016, although the body relies on all three.
- 🔵 **Scope**: Follow-up measures and the remaining risk live only inside this item
  **Location**: Open Questions
  The item says its own gain is small and that names alone do not stop a harmful package from saving under a release name. The three measures that would add protection are described only under Open Questions, each noted as something that "would be its own item", and none has an item yet.

### Strengths

- ✅ The Summary, Requirements and Acceptance Criteria describe the same narrow change, and the criterion limiting the workflow diff to two added lines leaves no doubt about its extent.
- ✅ The Summary states the action directly (give the two release jobs their own mise cache name and add a test that guards it) and says at once that this is not a security barrier.
- ✅ The PP-1119 entry names the two shared files and says whichever merges second resolves the conflict, so neither item is wrongly shown as blocked.
- ✅ All four requirements serve one purpose. The prefix, the test that protects it and the README account of its limits would be merged and rolled back together, so bundling them is right.
- ✅ The separation test must be shown to fail on deliberately broken workflow copies as well as pass on the real files, so a test that always passes cannot meet the criteria.

### Recommended Changes

1. **List the test's breakages one by one** (addresses: the breakage cases,
   the expression rule, the `shared-key` rule, the missing job, the second
   workflow file)
2. **Forbid `cache_key` on a release job** (addresses: a release job that sets
   `cache_key`)
3. **Name PP-1028, the sccache option and the writable cache** (addresses: the
   dependency findings)
4. **Say when the item is done and how to treat an evicted entry** (addresses:
   the post-merge findings)
5. **Fix the small wording conflicts** (addresses: the remaining clarity,
   scope and completeness findings)

## Per-Lens Results

### Clarity

**Summary**: The item is clear about its intent: two release jobs get one new mise prefix, the cargo names stay, and a test and a README section hold the boundary. Summary, Requirements and Acceptance Criteria agree on that scope, and the limits of name separation are stated plainly. The main ambiguity is in requirement 3, where the last failure condition does not say which names it covers. The remaining findings are small wording conflicts and undefined references.

**Strengths**:

- The Summary, Requirements and Acceptance Criteria describe the same narrow change, and the criterion limiting the workflow diff to two added lines leaves no doubt about its extent.
- The paired 'It stops' and 'It does not stop' lists prevent the reader from mistaking name separation for a security barrier.
- The item explains why the cargo names stay unchanged although the request named both caches, so the apparent gap between request and requirements is resolved in the text.
- Requirement 3 defines 'overlap' explicitly (one name is the start of the other) and defines the release names before using them.
- The proof after the merge names its actor and trigger: ordinary prereleases started by pushes, with nobody running or approving a workflow for the purpose.

**Findings**:

- **'Any of these names starts with an expression' has no clear referent** (major, confidence medium, Requirements)

  The last failure condition in requirement 3 covers 'any of these names', but the preceding bullets mention mise prefixes, `cache_key`, `shared-key`, `key` and `restore-keys` lines, and the requirement also defines 'the release names'. The condition speaks only of what a name starts with, while the `shared-key` rule asks whether the value contains a release job's id, so it is unclear what should happen when an expression appears later in a `shared-key`.

  **Impact**: Two implementers could build tests that accept different workflows, and one reading leaves a `shared-key` with an embedded expression unchecked.

  **Suggestion**: List the inputs the expression rule applies to, and say whether an expression anywhere in a `shared-key` fails the test or only one at the start.
- **Out of scope wording conflicts with Open Questions on stronger measures** (minor, confidence high, Requirements)

  The out-of-scope list excludes the stronger measures 'until the user chooses one', which implies that a chosen measure then enters this item. Open Questions says each measure 'would be its own item', and Drafting Notes says the three questions are not part of this item.

  **Impact**: If the user answers one of the questions while this work is in progress, a reader could reasonably conclude that this item has grown to include it.

  **Suggestion**: State in the out-of-scope list that the measures stay outside this item whatever the user chooses.
- **'The user' is never identified** (minor, confidence medium, Context)

  'The user' makes the decisions throughout the item: choosing separate names, rejecting alternatives, changing the default token permission and approving releases. The item never says who this is, and Drafting Notes also refers to 'the request' and 'the brief' without a source.

  **Impact**: A reader who was not part of the drafting conversation cannot tell whose decision is recorded or who must answer the open questions, and could take 'the user' to mean a user of the plugin.

  **Suggestion**: Identify the decision maker by name or role at first use in Context, and say what 'the request' and 'the brief' refer to.
- **Install timings for the same two jobs look contradictory** (minor, confidence medium, Technical Notes)

  Open question 2 says two `test-e2e` macOS jobs without an entry installed all 15 tools in 13 and 15 seconds. Technical Notes says the install step took 34 and 53 seconds in 'the two `test-e2e` macOS jobs without an entry', with saving included. The item does not explain how the smaller figures relate to the larger ones.

  **Impact**: The recommendation in question 2 rests on fresh installs costing almost nothing, so a reader cannot weigh it without knowing which figure applies.

  **Suggestion**: Say what each figure measures and what fills the rest of the step, and refer to the same breakdown in both places.
- **Unclear whether the two post-merge criteria keep the item open** (minor, confidence medium, Acceptance Criteria)

  The note after the criteria says the last two can be shown only by prereleases on `main` after the merge. It then says that reading the `release` log 'does not hold this item open', but it does not say directly whether the two `prerelease` criteria do.

  **Impact**: One person could close the item at merge while another waits for two prerelease logs.

  **Suggestion**: State when the item counts as done relative to the merge and the two `prerelease` logs.
- **Some project terms are used without explanation** (suggestion, confidence medium, Technical Notes)

  Several terms assume knowledge the item does not give or link: 'PP-1014's tools' with its 'baseline inventory', 'coverage check' and 'timing tool' in Technical Notes, and the lint exception 'like the one for `queue`' in Open Questions. PP-1014 is described only later, in Drafting Notes, as the CI epic.

  **Impact**: A developer new to the CI work cannot check the claim that these tools are unaffected without looking elsewhere.

  **Suggestion**: Describe PP-1014 at its first mention, and add a short gloss or file path for each tool and for the existing `queue` exception.
- **'The README' does not say which README** (suggestion, confidence high, Summary)

  The Summary says 'The README must say so' without naming a file. Only requirement 4 shows that `tasks/README.md` is meant.

  **Impact**: Someone reading only the Summary could take it to mean the repository's root README.

  **Suggestion**: Name `tasks/README.md` in the Summary.

### Completeness

**Summary**: The work item is complete for a task: every expected section is present and substantive, the work is defined to the level of the exact key and value, and eight specific acceptance criteria define done. Context explains the risk, the user's decision and the rejected alternatives. Only two small gaps remain: the files to change are not named in the Requirements, and the frontmatter relations do not match the References.

**Strengths**:

- The Summary states the action directly (give the two release jobs their own mise cache name and add a test that guards it) and says at once that this is not a security barrier.
- Context explains why the work is needed, records the user's decision and the rejected alternatives, and tabulates what the release jobs restore today.
- Requirements are detailed enough to start work: the exact prefix value, an explicit list of conditions under which the test fails, and the required README content.
- Acceptance Criteria cover the workflow, the test, the documentation, the local build and the behaviour after merge, and say how the post-merge criteria are proved and what does not hold the item open.
- Open Questions, Dependencies, Assumptions and an explicit out-of-scope list are all populated. Each open question carries a cost and a recommendation and is marked as not blocking.
- Frontmatter has a recognised kind, a status suited to a draft, and a priority.

**Findings**:

- **Requirements do not name the workflow file or the test's home** (minor, confidence medium, Requirements)

  Requirement 1 does not say which workflow file holds the `prerelease` and `release` jobs, and requirement 3 asks for a unit test without saying where it belongs. The files, `main.yml` and `test_workflows.py`, are named together only in a merge-conflict note under Dependencies.

  **Impact**: An implementer working from the Requirements has to infer the test's location from an unrelated note, and could put it elsewhere.

  **Suggestion**: Name `.github/workflows/main.yml` in requirement 1 and `test_workflows.py` in requirement 3, or list both under "Where things are" in Technical Notes.
- **Frontmatter relations omit items the body lists as related** (suggestion, confidence medium, Frontmatter: relates_to)

  `relates_to` lists PP-1039, PP-1017 and PP-1026, but the References section also lists PP-1116, PP-1119 and PP-1016 as related. PP-1116 is where the risk was first written down, and PP-1119 changes the same files. The draft does not explain the omission.

  **Impact**: A reader or tool that follows the frontmatter links would miss the item that raised the risk and the one that overlaps this change.

  **Suggestion**: Add PP-1016 to `relates_to`, and add PP-1116 and PP-1119 too. If those two are left out because they are not on `main` yet, say so in Drafting Notes so that they are added later.

### Dependency

**Summary**: The item can start now, and its 'Blocked by: none' is credible. It records the merge overlap with PP-1119 and the later effect of PP-1026. The gaps are in couplings to other cache work: PP-1028, which will re-key the same mise caches, is not mentioned; the PP-1016 note covers only one of the ways that item may share compiles; and the writable Actions cache the last two acceptance criteria need is not listed as a dependency.

**Strengths**:

- The PP-1119 entry names the two shared files and says whichever merges second resolves the conflict, so neither item is wrongly shown as blocked.
- The PP-1026 entry says what must change in the test if prerelease is split into several jobs.
- The post-merge proof is tied to prereleases that pushes to main start anyway, and the release job's log is explicitly not a condition for closing the item, so no approval becomes a hidden blocker.
- The three stronger measures are marked as user decisions that do not block this item, and question 3 is paired with question 1.

**Findings**:

- **PP-1028, which re-keys the mise cache, is not named** (minor, confidence high, Dependencies)

  PP-1028 ("Cache what every CI run downloads") plans to key the mise cache on tool pins rather than the whole `mise.toml`, and to add caches for Playwright, npm, uv and the Rust toolchain. This item sets the mise prefix on two of the steps that work may change, and its test constrains `cache_key`, `cache_key_prefix` and `actions/cache` keys, yet PP-1028 appears nowhere in it.

  **Impact**: Whoever does PP-1028 may meet the separation test as an unexplained failure, or re-key the release jobs without knowing their prefix is deliberate.

  **Suggestion**: Add a Dependencies bullet such as: "PP-1028 will re-key the mise cache; it must keep the `mise-release-v1` prefix on the release jobs, and any new cache it adds must satisfy the separation test." Add PP-1028 to `relates_to`.
- **The PP-1016 note misses its sccache option** (minor, confidence medium, Dependencies)

  The Dependencies section says only that the test limits which `shared-key` PP-1016 can use. PP-1016 also plans to try sccache's GitHub Actions backend first for shared compiles, and requirement 3's test covers only `mise-action`, `rust-cache` and `actions/cache` steps.

  **Impact**: If the release jobs adopted a shared sccache store, they could restore compiled output that other jobs saved while the separation test still passed, and nothing recorded here would warn PP-1016's implementer.

  **Suggestion**: Extend the PP-1016 bullet: if it adds a cache mechanism the test does not read, it must keep the release jobs off the shared store or extend the test to cover it.
- **The need for a writable, retained Actions cache is not listed** (minor, confidence medium, Dependencies)

  The last two acceptance criteria need GitHub Actions to accept a new mise entry and keep it until a later `prerelease` restores it. Technical Notes says the store is over its 250 GB limit and removes the least recently used entries, but Dependencies does not mention this. PP-1017 and PP-1028 both list a writable Actions cache, kept by the user raising the organisation's budget, as a blocker.

  **Impact**: If the cache stops accepting writes or removes the entry early, the item cannot be closed for a reason its Dependencies section does not show.

  **Suggestion**: Add a bullet saying the post-merge proof needs a writable Actions cache, which depends on the organisation's budget, and that PP-1017 is the item that brings storage back under the limit. State that this does not block starting or merging.
- **The effect on PP-1116's open question is not stated** (suggestion, confidence medium, Dependencies)

  References says PP-1116's open question 1 is where this risk was first written down, and Context says the user chose not to leave the matter there. Dependencies does not say what this item changes for PP-1116, and `relates_to` lists none of PP-1116, PP-1119 or PP-1016, although the body relies on all three.

  **Impact**: PP-1116 could later be picked up with the question still open as first written, or be treated as fully answered when a separate name leaves deliberate cache writes possible.

  **Suggestion**: Add a bullet saying this item answers only the naming part of PP-1116's open question 1 and that the rest is in this item's Open Questions. Add the missing items to `relates_to`, waiting for PP-1116 and PP-1119 to reach main if links must resolve.

### Scope

**Summary**: This is one coherent, atomic task: two workflow lines, a test that holds the separation, and a README section, all serving the single purpose of keeping the release jobs' cache names apart. The kind fits, no service or team boundary is crossed, and the boundaries are explicit. The only scope concerns are minor: the guard test is wider than the Summary and cost table suggest, and the follow-up measures have no home outside this item.

**Strengths**:

- All four requirements serve one purpose. The prefix, the test that protects it and the README account of its limits would be merged and rolled back together, so bundling them is right.
- The Out of scope list is specific. It excludes removing the cache, PP-1116's automatic merging, the default token permission and repository cache size, and names the owner or reason for each.
- The scope was narrowed on evidence. The cargo names were found to be separate already, so requirement 2 leaves them alone and avoids an unneeded cold build.
- An acceptance criterion limits the workflow diff to the two added cache_key_prefix lines, which guards against scope drift during implementation.
- The three stronger measures are kept out as separate choices with their own costs, so undesigned work such as a dedicated saving job does not swell a small task.
- Task is a fitting kind for a small, internal CI change that one person can deliver without waiting for parallel work.

**Findings**:

- **The guard test is most of the work, but the item presents it as a small addition** (minor, confidence medium, Requirements)

  The production change is two workflow lines, but requirement 3 asks for a test over every workflow file that covers mise prefixes and `cache_key`, three `rust-cache` settings, `actions/cache` keys and restore keys, and names that start with an expression, with a case for each breakage. The Summary calls this "a test that keeps every other job off the release jobs' names", does not say that it also guards the unchanged cargo names, and the measures table gives its cost as "One test".

  **Impact**: A planner reading the Summary will underestimate the task, and an implementer may question whether the cargo and `actions/cache` rules belong in it.

  **Suggestion**: Keep the test in this item, since it is what makes the separation last. Say in the Summary that it guards both the new mise name and the existing cargo names, and change the table's cost to reflect a rule set with one case per breakage.
- **Follow-up measures and the remaining risk live only inside this item** (suggestion, confidence medium, Open Questions)

  The item says its own gain is small and that names alone do not stop a harmful package from saving under a release name. The three measures that would add protection are described only under Open Questions, each noted as something that "would be its own item", and none has an item yet.

  **Impact**: When this task closes, the analysis and the unresolved risk close with it, and the task may be read as having dealt with the wider risk.

  **Suggestion**: Keep the measures out of this task. Before it closes, ask the user which to pursue and record each chosen one as its own item, with questions 1 and 3 together as the draft recommends, then replace the detail here with links.

### Testability

**Summary**: The work item is highly testable: nearly every criterion names its input, a procedure and a definite pass or fail, and the post-merge proof is separated from what can be checked before the merge. The main weaknesses are in the separation test's specification. The set of breakage cases is not countable as written, and one way for a release job to leave its own cache name is not listed. The remaining points concern vacuous passes, unreadable expressions and a post-merge check that could fail for reasons outside the change.

**Strengths**:

- The separation test must be shown to fail on deliberately broken workflow copies as well as pass on the real files, so a test that always passes cannot meet the criteria.
- Overlap between cache names has an exact definition (one name is the start of the other), so the mise prefix rules can be decided mechanically.
- The diff criterion limits workflow changes to two added lines, which directly verifies that the cargo cache names and all other jobs are untouched.
- The post-merge criteria quote the exact key fragments to look for in the log, and state that nobody has to start or approve a run to obtain the proof.
- The README criterion points to two enumerated lists, so documentation completeness can be checked point by point.
- The Summary and Context say plainly what the separation does not stop, so no criterion claims a security outcome that could not be verified.

**Findings**:

- **The set of breakage cases cannot be counted** (major, confidence high, Acceptance Criteria)

  The third criterion says each breakage in requirement 3 has its own case, but the five bullets there bundle many distinct breakages. For example, one bullet covers `prefix-key`, `add-job-id-key`, a release job's `shared-key` and another job's `shared-key`, and another covers three `actions/cache` forms, two inputs and two protected prefixes.

  **Impact**: One tester could accept five cases and another could require well over ten, so the criterion has no definitive pass and some breakages could go unproven.

  **Suggestion**: List the required cases in requirement 3, one breakage per line, and have the criterion refer to that list. State whether both directions of overlap, both release jobs and each `actions/cache` form need separate cases.
- **A release job that sets `cache_key` is not a listed breakage** (major, confidence medium, Requirements)

  Requirement 3 checks `cache_key` only on other jobs' mise steps. For a release job it checks only the prefix, so a release job with the correct `cache_key_prefix` and a `cache_key` pointing at the shared `mise-v1` name matches none of the listed failures.

  **Impact**: If `cache_key` replaces the prefixed name, as its inclusion for other jobs suggests, every criterion could pass while a release job restores a test job's tools, which is the outcome this task exists to prevent.

  **Suggestion**: Add a breakage to requirement 3: a release job's mise step sets `cache_key` at all, or sets one that does not start with `mise-release-v1`. Give it its own failing case.
- **The `shared-key` rule cannot be decided when an expression is not at the start** (minor, confidence high, Requirements)

  The test fails when a name starts with an expression, because it cannot read what the name starts with. The `shared-key` rule is about whether the value contains a release job's id, so a value such as `build-${{ matrix.name }}` is equally unreadable but is not a listed failure.

  **Impact**: The expected result for such a value is undefined, and the test could pass on a name that resolves to one containing a release job's id.

  **Suggestion**: State that a `shared-key` with an expression anywhere in it fails the test, or name the expressions that are allowed. Add a case for it.
- **The test could pass when a release job or its mise step is missing** (minor, confidence medium, Requirements)

  The release-side check is worded as a release job's mise step having another prefix or none. It does not say what happens when an expected release job, or its `jdx/mise-action` step, is not found. The Dependencies section expects PP-1026 may split `prerelease` into several jobs.

  **Impact**: After a rename or split the test could find nothing to check and still pass, so the boundary would lapse without any failure.

  **Suggestion**: Add a breakage: the test fails when a named release job is absent from the workflow files or has no `jdx/mise-action` step. Cover each with a case.
- **No criterion proves the test reads workflow files other than `main.yml`** (minor, confidence high, Acceptance Criteria)

  Requirement 3 says the test reads every file in `.github/workflows`, but the failing cases in the third criterion are all copies of `main.yml`. The second criterion only shows the test passes on the current files, which it would also do if it read `main.yml` alone.

  **Impact**: A test limited to `main.yml` would meet every criterion while missing a sharing job added in another workflow file.

  **Suggestion**: Add a case where the breakage is in a second workflow file beside an intact `main.yml`, and require the test to fail and name that file's job.
- **The restore check could fail through eviction rather than a fault** (minor, confidence medium, Acceptance Criteria)

  The last criterion expects a later `prerelease` seeking the same mise key to restore the entry `prerelease` saved. Technical Notes say the repository was over its cache limit on 30 December, where GitHub removes the least recently used entries, so a correct change could still miss. The criterion does not say which later run counts.

  **Impact**: A miss would be hard to classify as pass or fail, and it could leave the item open or invite picking a run that happens to succeed.

  **Suggestion**: Name the run, such as the next `prerelease` that seeks the same key, and say how to treat a miss. For example, if the entry is no longer in the cache list, the next such run is read instead.

---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30

**Verdict:** REVISE

All five lenses ran again over the revised item.

### Previously Identified Issues

- 🟡 **Clarity**: 'Any of these names starts with an expression' has no clear
  referent — Partially resolved: the fields are listed, but a later expression
  still had no result
- 🟡 **Testability**: The set of breakage cases cannot be counted — Resolved by
  a table of 13 rows
- 🟡 **Testability**: A release job that sets `cache_key` is not a listed
  breakage — Resolved by row c
- 🔵 All minor findings and suggestions of pass 1 — Resolved

### New Issues Introduced

- 🟡 **Clarity**: The instruction to start again with empty entries does not
  say which cache it empties or that the test's expected name must change
  (also flagged by completeness and testability)
- 🟡 **Testability**: The restore criterion can explain away any cache miss as
  removal by GitHub
- 🟡 **Testability**: No rule for a job called `prerelease` or `release` in
  another workflow file
- 🟡 **Testability**: Names with an expression after a literal start have no
  expected result
- 🔵 **Clarity**: "Jobs that run outside packages" is not defined
- 🔵 **Scope**: Open question 2 could make the mise half of the item redundant
- 🔵 **Scope**: Closing depends on prereleases after the merge, without a limit
- 🔵 **Testability**: The required cases leave some alternatives untested, a
  copy can fail for the wrong reason, and the first-run criterion has no
  fallback
- 🔵 **Dependency**: PP-1017's key sharing, PP-1015's harness and the pinned
  versions of the two actions are not named
- 🔵 **Dependency**: Constraints on PP-1016, PP-1026 and PP-1028 are recorded
  only here
- 🔵 **Completeness**: The assumption about cargo is not confirmed by the user
- 🔵 **Scope**: The cargo rules could be split from the mise change

### Assessment

The item was revised for every major finding and most minor ones. Three were
left: editing the three later items is outside this item's permitted changes,
the cargo assumption goes to the user as an open decision, and the cargo rules
stay because they hold the same boundary.

## Re-Review (Pass 3) — 2026-12-30

**Verdict:** COMMENT

Clarity, dependency and testability ran again. Completeness and scope had only
minor findings and suggestions in pass 2 and were not run again.

### Previously Identified Issues

- 🟡 **Clarity**: The instruction to start again with empty entries —
  Resolved: one method for each cache
- 🟡 **Testability**: The restore criterion can explain away any miss —
  Resolved: the cache list decides, with one retry
- 🟡 **Testability**: No rule for a job with a release id in another file —
  Resolved by row m
- 🟡 **Testability**: Names with an expression after a literal start —
  Resolved: the text before the first expression is compared
- 🔵 The minor findings of pass 2 — Resolved, apart from the three that pass 2
  explains

### New Issues Introduced

- 🔵 **Clarity**: Question 2 is described both as a separate item and as a
  change to this one (dependency also asks for it under Dependencies)
- 🔵 **Clarity** and **Testability**: "The setting at fault" has no meaning for
  rows a and m
- 🔵 **Clarity**: "The next pair of runs" is undefined, and the exception in
  row i is not explained
- 🔵 **Dependency**: Lasting rules for later items, and the recheck on a
  version change, are recorded only here; the last proof's link to PP-1017 is
  not stated
- 🔵 **Testability**: Overlap cases are required only for row d; the allowed
  settings have no passing case; the first-run fallback can stall; the README
  criterion omits the plain warning; no place is named for the evidence

### Assessment

No critical or major finding remains, so the item is acceptable. The new minor
points were addressed in the item after this pass, without another run of the
lenses. The lasting rules now go into `tasks/README.md`, because this item does
not edit other work items.
