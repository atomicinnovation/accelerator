---
type: "work-item-review"
id: "draft-qjbs7m-stop-sync-record-conflicts-between-branches-that-sync-review-1"
title: "Work Item Review: Stop Sync Record Conflicts Between Branches That Sync Different Items"
date: "2026-12-30T06:45:51+00:00"
author: "Toby Clemson"
producer: "review-work-item"
status: "complete"
parent: "work-item:PP-1118"
target: "work-item:PP-1118"
work_item_id: "PP-1118"
reviewer: "Toby Clemson"
verdict: "COMMENT"
lenses: ["clarity", "completeness", "dependency", "scope", "testability"]
review_number: 1
review_pass: 7
tags: []
last_updated: "2026-12-30T06:55:59+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

## Work Item Review: Stop Sync Record Conflicts Between Branches That Sync Different Items

**Verdict:** REVISE

The problem, the evidence and the outcome are clear, and the migration and
mixed-version cases are covered unusually well. The rules for
`accelerator migrate` contradict each other in two places, several criteria
leave a tester to choose what to test, and this repository's own migration
needs a release first. The layout stays open for the user to decide.

### Cross-Cutting Themes

- **The layout is undecided** (flagged by: completeness, dependency, scope,
  testability) — it blocks planning and is a decision for the user, already put
  to them. Dependencies must say so.
- **GitHub's merge** (flagged by: clarity, completeness, dependency,
  testability) — the outcome names it and no criterion checks it.
- **This repository's migration needs a release first** (flagged by:
  dependency, scope).
- **Both formats present** (flagged by: clarity, completeness, dependency) —
  the recovery route and the migration's exemption from the refusal are not
  stated.

### Findings

#### Critical

None.

#### Major

- 🟡 **Completeness, Dependency, Scope, Testability**: The layout decision
  blocks planning
  **Location**: Open Questions; Dependencies
- 🟡 **Clarity**: Unclear whether the refusal rules apply to
  `accelerator migrate`
  **Location**: Requirements
- 🟡 **Clarity**: Contradictory statements on which layout the earlier
  migrations' realignment uses
  **Location**: Requirements
- 🟡 **Clarity, Completeness, Testability**: GitHub's own merge is required but
  no criterion checks it
  **Location**: Acceptance Criteria
- 🟡 **Dependency, Scope**: This repository's migration cannot ship with the
  CLI change
  **Location**: Requirements; Dependencies
- 🟡 **Testability**: "A command that would write the record" is not enumerated
  **Location**: Acceptance Criteria
- 🟡 **Testability**: Kill-safety of ordinary writes has no criterion
  **Location**: Acceptance Criteria
- 🟡 **Testability**: A failed migration's "changes nothing" is checked for one
  file only
  **Location**: Acceptance Criteria

#### Minor and suggestions

The remaining findings are listed in full under Per-Lens Results.

### Strengths

- ✅ Requirements and criteria are anchored on an outcome, not on a layout.
- ✅ The experiment table explains the cause and gives ready-made test cases.
- ✅ Readers, writers and mixed-version couplings are named.
- ✅ The boundaries with PP-1093 and PP-1069 are explicit.

### Recommended Changes

1. **State what `accelerator migrate` does with both formats present**, and
   which format the realignment uses.
2. **Name the user's decision as the blocker** in Dependencies.
3. **Deliver this repository's migration as a second pull request**, after a
   release.
4. **Add criteria** for GitHub's merge, a killed write, a targeted write and
   the steps for a branch open across the migration.
5. **List** the refusing commands, the interruption points, the unparseable
   inputs and the unusable times.
6. **Name the two formats distinctly** and gloss the sync terms.

## Per-Lens Results

### Clarity

**Summary**: The work item is mostly precise: actors, triggers and observable outcomes are named, and the problem in Context matches the outcome required. The main ambiguities concern `accelerator migrate`: whether the refusal rules apply to it, and which layout the earlier migrations' realignment uses. The text also contradicts itself on what the experiments showed and on whether GitHub's merge is an acceptance check.

**Strengths**:
- The Summary names the actor, the pain and the exact file, and the Outcome requirements restate the same goal without drift.
- The experiment table and the 'two values shared by every branch' list explain why conflicts occur, so the timestamp and `local_synced_at` rules have a clear rationale.
- Mixed-version behaviour is stated as observable results: exit status, named paths, nothing sent to the tracker and no file changed.
- The layout question is flagged as blocking planning, with each option's consequence for the outcome and a clear recommendation.
- The Assumptions section says what follows if the user disagrees with the `local_synced_at` rule.

**Findings**:

- **Unclear whether the refusal rules apply to `accelerator migrate`** (major, confidence high; Requirements: Mixed versions / Migration)

  When both layouts are present, "any command that would write the record refuses" and neither layout is "merged or removed". Yet the migration removes the one-line record only once the new one is complete, so an interrupted migration can leave both layouts present, and re-running `accelerator migrate` must then finish the job. Read literally, the two rules conflict, and the text does not say how an interrupted migration differs from a one-line record brought back by an old branch.

  **Impact**: One implementer could make `migrate` refuse and break resumption, while another could make it overwrite newer migrated entries with stale one-line ones.

  **Suggestion**: State whether `accelerator migrate` is exempt from each refusal rule, and what it does with both layouts present in the interrupted case and in the old-branch case.

- **Contradictory statements on which layout the earlier migrations' realignment uses** (major, confidence high; Requirements: Readers and writers)

  The realignment run by earlier migrations is listed among everything that "moves to the new layout". The Migration requirements say it must still work when it runs before this migration, and Technical Notes say it therefore "meets the one-line record". Assumptions add that refusing to write an unmigrated record "avoids keeping a second writer", but realigning a one-line record appears to need one.

  **Impact**: The reader cannot tell whether realignment writes the old layout, the new one or both, nor whether a one-line writer survives in the new CLI.

  **Suggestion**: State which layout realignment reads and writes when it runs before this migration, and reconcile that with the "moves to the new layout" list and the "second writer" assumption.

- **GitHub's merge is called an acceptance check but is not in the criteria** (major, confidence high; Acceptance Criteria)

  The Outcome requires no conflict in "GitHub's own merge", and Drafting Notes say "the git and GitHub checks are therefore acceptance criteria". The Acceptance Criteria preamble defines the check as three ways only: a jj merge, a jj rebase and a git merge.

  **Impact**: Readers will disagree on whether GitHub must be exercised directly or whether a git merge stands in for it, although GitHub's merge button is central to the choice of layout.

  **Suggestion**: Say whether the git merge check is taken as evidence for GitHub, or name GitHub as a separate check, and align the Drafting Notes with that choice.

- **Claim for option 1 contradicts the experiment table** (minor, confidence high; Open Questions)

  Option 1 is said to have "passed every different-item case in the experiments", but the Context table shows one file per item conflicting for "Whole-corpus sync, change one item". That row is cleared by the separate rule that leaves `local_synced_at` alone, not by the layout.

  **Impact**: Someone deciding on the layout could believe that option 1 alone delivers the outcome.

  **Suggestion**: Qualify the claim by naming the whole-corpus exception and the requirement that resolves it.

- **Read-only behaviour with both layouts present is not stated** (minor, confidence medium; Requirements: Mixed versions)

  With both layouts present, only commands that would write the record are said to refuse, while "neither is silently ignored". Nothing says what `work list` or `work sync --preview` does in that state: read one layout, warn or refuse.

  **Impact**: "Silently ignored" can mean that a read command must warn or that it must fail, so different implementations could each claim to comply.

  **Suggestion**: State which layout read-only commands use when both are present, and what they report.

- **Two different causes given for both layouts being present** (minor, confidence medium; Requirements: Mixed versions)

  The requirement attributes the state to "a branch from before the migration". Technical Notes show a second cause: an older CLI that finds no `last-sync.json` treats the record as empty and writes a new one-line record. The two one-line files differ in meaning, since one holds earlier history and the other was built from an empty start.

  **Impact**: A reader may word the refusal message or the changelog steps for only one cause and give wrong recovery advice for the other.

  **Suggestion**: Name both causes in the requirement and say whether the recovery advice differs between them.

- **"No usable `local_synced_at`" is undefined** (minor, confidence medium; Requirements: Outcome / Migration)

  Entries with "no usable `local_synced_at`" take the document's timestamp on migration, but "usable" is not defined: it could mean absent, null, malformed or implausible. If a present but malformed value counts, replacing it contradicts the Migration requirement to keep "every value" in each entry.

  **Impact**: Implementers could differ on which entries are rewritten and which are preserved.

  **Suggestion**: List the cases that count as not usable, and note the exception in the "keeps every value" requirement as the acceptance criterion already does.

- **Sync-specific terms are used without definition** (minor, confidence medium; Requirements: Migration / Writing safely)

  Several terms carry requirements but are neither explained nor linked: "rewrite marks", "digest recipe", "reconciled", "realignment" and `baseline-set`. The last also introduces "baseline" for what the body otherwise calls the "sync record".

  **Impact**: A competent developer new to the sync engine could not tell which entries the migration must preserve, or what the failure report contains, without asking.

  **Suggestion**: Add a short gloss or a link for each term at first use, and note that "baseline" and "sync record" mean the same thing if they do.

- **"One-line record" is easily confused with "one line per item"** (suggestion, confidence medium; Requirements)

  "One-line record" means today's format, while "one line per item" names two of the candidate new layouts. The near-identical phrases have opposite roles, and "one-line record" is never introduced as a defined term.

  **Impact**: A reader skimming the Migration or Mixed versions requirements could take the old format for a proposed one.

  **Suggestion**: Define a distinct name for the existing format in Context and use it throughout.

- **"The user" refers to two different people** (suggestion, confidence medium; Assumptions)

  In Context, Open Questions and Drafting Notes, "the user" is the person who asked for this change and decides the layout. In Assumptions, "a user who upgrades" is anyone running the plugin, two sentences after "if the user disagrees" refers to the decision-maker.

  **Impact**: A later reader without the original conversation may not know whose agreement is being sought.

  **Suggestion**: Name the decision-maker by role or name, and keep "user" for people who run the plugin.

### Completeness

**Summary**: The work item is structurally complete for a story: every expected section is present and substantively populated, the frontmatter is valid, and the Context explains the motivation with experimental evidence. The main gap is that the storage layout, the central decision, is still open, and the item itself says this blocks planning. Smaller gaps are an undecided recovery route recorded only in Technical Notes, two requirements with no matching criterion, and an assumption that still needs the user's confirmation.

**Strengths**:
- The Summary names the user (a maintainer with several open pull requests), the need and the benefit, and identifies the exact file affected.
- The Context explains why the work is needed, with a table of tested merge cases and the two shared values that cause conflicts.
- The Requirements are grouped by outcome, readers and writers, safe writing, migration and mixed versions, and list the commands, skills and fixtures that must change.
- The story has an explicit Out of scope list and a substantial set of specific acceptance criteria.
- The Open Question sets out three options with their trade-offs and a recommendation, so the decision can be made without further research.
- The frontmatter has a recognised kind, a status that fits a draft, a priority, a parent and related items.

**Findings**:

- **The storage layout is undecided and blocks planning** (major, confidence high; Open Questions)

  The work item leaves the record's layout as an open question that it says "blocks planning", while the Requirements refer only to "the new layout" without defining it. The recommended option (one file per item) also departs from the user's recorded wording, "one line for each item", so it needs an explicit decision.

  **Impact**: An implementer cannot start the migration, the reader and writer changes or the skill text without asking which layout to build, and option 2 would also require weaker acceptance criteria.

  **Suggestion**: Get the user's decision before the item leaves draft. Then move the chosen layout into Requirements, including where the entries live and how they are named for each tracker, and reduce the rejected options to a short rationale.

- **The recovery route when both layouts are present is left undecided** (minor, confidence medium; Technical Notes)

  The Requirements say that write commands refuse when both the one-line and migrated records are present. Technical Notes then says a plain re-run of `accelerator migrate` will not convert the returned one-line record, which "needs `--unapply` or another route". That undecided choice is not listed in Open Questions or settled in Requirements.

  **Impact**: The changelog or migration notes must give steps for a branch that was open across the migration, and the author of those steps would have to ask which route is intended.

  **Suggestion**: State the chosen recovery route in the Mixed versions requirements, or add it to Open Questions with a recommendation.

- **Two stated requirements have no matching criterion** (minor, confidence high; Acceptance Criteria)

  The Requirements include conflict-free merging in GitHub's own merge, but the merge criteria list only a jj merge, a jj rebase and a git merge, although Drafting Notes says the GitHub check is an acceptance criterion. The required steps for a branch that was open across the migration also have no criterion.

  **Impact**: The story could be marked done without either being delivered, even though being able to merge pull requests on GitHub is central to its purpose.

  **Suggestion**: Add a GitHub merge check, or state that the git merge check stands in for it, and add a criterion that the changelog or migration notes contain the open-branch steps.

- **An assumption that needs the user's agreement is not raised as a question** (suggestion, confidence medium; Assumptions)

  The Assumptions section treats leaving `local_synced_at` alone on unchanged items as a storage matter, then says that "if the user disagrees" whole-corpus syncs will go on conflicting with every other branch that syncs. This is a pending confirmation, but Open Questions lists only the layout.

  **Impact**: The user may settle the layout without noticing a second decision, on which a requirement and at least two acceptance criteria depend.

  **Suggestion**: Confirm it alongside the layout decision and record the answer, or list it in Open Questions until it is confirmed.

### Dependency

**Summary**: The work item maps its internal consumers and mixed-version couplings unusually well, and it records two real ordering constraints. However, 'Blocked by: none' contradicts an open layout decision that the item itself says blocks planning. The release that must exist before this repository's record can be migrated is also not captured as a gate, although migrating that record is part of the item. Couplings to sibling sync items and to in-flight pull requests are described in notes but not carried into Dependencies.

**Strengths**:
- Requirements lists the readers and writers of the shared record explicitly, including CLI commands, earlier migrations, skills, the land-pr merge script and test fixtures, so the consumers of the changed format are visible.
- The coupling to earlier migrations (0008 and 0012), which realign the one-line record, is stated in Requirements, tested in Acceptance Criteria and explained in Technical Notes.
- Mixed-version coupling is treated as a first-class concern: old CLI on a new record, new CLI on an old record, and both layouts present.
- Dependencies distinguishes ordering in this repository from ordering in any repository that adopts the change.
- The boundaries with PP-1093 and PP-1069 are stated, so neither is mistaken for a prerequisite.

**Findings**:

- **The layout decision blocks planning but Dependencies says 'Blocked by: none'** (major, confidence high; Dependencies)

  Open Questions says the choice of layout 'blocks planning', and the recommended option (one file per item) departs from the user's own words, 'one line for each item'. Dependencies nevertheless says 'Blocked by: none', so the user's decision is not recorded as an upstream gate.

  **Impact**: Someone reading only Dependencies would start planning before the decision that shapes the storage, the migration, the re-key behaviour and the acceptance criteria.

  **Suggestion**: Change the entry to 'Blocked by: the user's decision on the layout (see Open Questions)'. Once it is decided, replace the entry with the recorded choice.

- **Migrating this repository's record depends on a release that is not captured** (major, confidence high; Dependencies)

  Requirements says this repository's own record is migrated as part of this item, while Dependencies says each person's installed plugin must include the change before the migrated record reaches them. Together these imply a sequence of merging the code, publishing a release, everyone upgrading, then landing the migrated record, but neither the release nor the team's upgrade is named as a gate.

  **Impact**: If the code and the migrated record land in one pull request, no installed plugin can yet include the change. Technical Notes says a released CLI that finds no `last-sync.json` treats the record as empty and writes a new one-line record, which produces the both-layouts state in which the new CLI refuses to write.

  **Suggestion**: List the steps in order in Dependencies: code merged, release published, everyone who syncs this repository upgraded, record migrated in a separate change. Alternatively, state that one combined change is accepted and how syncing is paused until everyone has upgraded.

- **The batch pull request and other open branches are not identified** (minor, confidence high; Dependencies)

  Dependencies says the sync entries 'now waiting for one batch pull request' land before the migration or are migrated with it, but it names no pull request, branch or owner and leaves the choice open. The item also says that a branch open across the migration conflicts once, without saying how this repository's other open branches are to be handled.

  **Impact**: The migration could run while those entries are still outstanding, causing the conflict or both-layouts state the item sets out to avoid.

  **Suggestion**: Name the batch pull request or branch, choose one of the two orders, and add a step to land or list the other open branches that carry sync entries before the migration.

- **Effects on sibling sync items are not carried into Dependencies** (minor, confidence medium; Drafting Notes)

  Several open items are written against the record this item replaces, but Dependencies says 'Blocks: none' with no coordination note. Drafting Notes says this item would settle PP-978 as 'no'. PP-919 is in `relates_to` but never explained: its criteria inspect `last-sync.json` and remove the no-recipe entries that this migration must preserve. PP-1069 asks for a history check over that file's entries. PP-1005, which concerns an older release's baseline write dropping values, is not mentioned at all, although this item requires that an older CLI cannot damage a migrated record.

  **Impact**: Those items could be planned against a file that no longer exists, or could repeat a decision already made here. If PP-919 ran first, it would change what the migration can read.

  **Suggestion**: Add a short 'Coordinates with' list to Dependencies giving the effect and preferred order for PP-978, PP-919 and PP-1069, and add PP-1005 to `relates_to` with a note on whether this item removes its need.

- **Recovery from a returning one-line record relies on an unsettled migration route** (minor, confidence medium; Technical Notes)

  Technical Notes says a one-line record that returns through a later merge is not converted by re-running `accelerator migrate`, and needs '`--unapply` or another route'. The requirements make every writing command refuse in that both-layouts state, so recovery depends on a route that is neither chosen nor listed as a dependency.

  **Impact**: If the migration command needs new behaviour to support recovery, that prerequisite would surface only during implementation, and users could be blocked from syncing in the meantime.

  **Suggestion**: Choose the recovery route. State in Dependencies whether the existing `--unapply` is sufficient or whether a change to `accelerator migrate` is needed, and whether that change belongs to this item.

- **GitHub's merge behaviour is an external coupling absent from Dependencies** (suggestion, confidence medium; Requirements)

  The outcome requires clean merges in 'GitHub's own merge', and the rejection of option 3 rests on GitHub not running custom merge drivers. Dependencies does not name GitHub, and the drafting notes say git was not run in the experiments.

  **Impact**: The outcome rests partly on an external service whose behaviour has not yet been observed for the chosen layout, so a surprise would appear only after the work is built.

  **Suggestion**: Name GitHub's merge as an external dependency, and note that confirming it needs a pushed test repository or pull request, ideally before the layout is fixed.

### Scope

**Summary**: The work item has one clear purpose: branches that sync different items should merge without a conflict in the sync record. The format change, reader and writer updates, migration and mixed-version handling all serve it. It is large for a story but mostly indivisible. The main scope risks are that this repository's own migration has to wait for a release of the rest of the item, and that the open layout question decides what the item delivers.

**Strengths**:
- The Summary, Requirements and Acceptance Criteria describe the same scope, anchored on an outcome rather than on a particular file layout.
- The Out of scope list is explicit and names the adjacent items (PP-1093, PP-1069) and files (`catalogue.json`) that a reader might expect to be included.
- Readers, writers, migration and mixed-version refusals are kept together. Shipping the new layout without any of them would leave repositories broken or at risk of losing sync history, so this is justified breadth and not bundling.
- Covering Jira, Linear and Shortcut together is coherent, because the item describes one shared record format and one place that names the file.

**Findings**:

- **Migrating this repository's record cannot ship in the same increment as the CLI change** (major, confidence high; Requirements: Migration)

  The Requirements say this repository's own record is migrated "as part of this item", and the last acceptance criterion checks it. The Dependencies section also says each person's installed plugin must include the change before the migrated record reaches them, so a release and an upgrade must fall between the CLI change and the repository migration.

  **Impact**: The item contains two deliveries separated by a release. It either stays open after the code merges, or both land together and break the item's own ordering rule for anyone on an older plugin.

  **Suggestion**: Move this repository's migration, its acceptance criterion and the wait for the pending batch pull request into a small follow-up task blocked by this item. Alternatively, keep it here and state that the item is delivered in two pull requests with a release between them. Either way, say which delivery carries the `land-pr` change, since that skill must match the layout in use here.

- **The open layout question decides what the item delivers** (major, confidence medium; Open Questions)

  The layout is still open, and the three options are not interchangeable ways to deliver the same scope. Option 2 needs weaker acceptance criteria, and option 3 brings in the merge helper that the Out of scope list excludes (PP-1093). Only option 1, one file per item, fits the Requirements and Acceptance Criteria as written.

  **Impact**: The item cannot be sized or planned until this is answered, and choosing option 2 or 3 would make the current scope wrong.

  **Suggestion**: Get the user's decision before the item leaves draft, then record the chosen layout in the Requirements and remove the other options. If option 1 is not chosen, rewrite the outcome, the merge criteria and the Out of scope list to match.

- **Leaving `local_synced_at` alone on unchanged items could ship separately** (minor, confidence medium; Requirements: Outcome)

  The rule that a run leaves an entry untouched when only its `local_synced_at` would change concerns when an entry is written, not how the record is laid out. It appears deliverable on the existing one-line record without a migration, and the Assumptions section notes that the user may disagree with it. It does serve the same outcome, so keeping it here is reasonable.

  **Impact**: A small change that needs its own user decision is tied to a much larger format migration, so a disagreement over it could hold up the whole item.

  **Suggestion**: Confirm the assumption with the user alongside the layout question. If it stays in this item, deliver it as a separate first step so it can be reviewed and reverted independently.

- **The overlap with PP-978 is noted but not placed in or out of scope** (minor, confidence high; Drafting Notes)

  The Drafting Notes say this item's rule would settle PP-978 (whether an untouched unsynced item's `local_synced_at` advances) as "no". Neither the Requirements nor the Out of scope list says whether this item takes over that decision. PP-978 also asks for tests of a draft and of an item under `--pull-only`, which no criterion here covers.

  **Impact**: The behaviour could change here without PP-978's tests or recorded decision, or the same work could be done twice.

  **Suggestion**: Either include PP-978's decision and its two test cases here and close it when this item lands, or add PP-978 to the Out of scope list and say what remains for it.

- **The story is large and would benefit from stated delivery stages** (suggestion, confidence medium; Acceptance Criteria)

  This story has 19 acceptance criteria covering three trackers, a new migration, compatibility with earlier migrations, mixed-version refusals, re-keying and three skills. The parts depend on each other, so splitting it into separately released stories would risk shipping a half-converted format.

  **Impact**: Delivered as one change it would be hard to review, even though it is the right unit to release.

  **Suggestion**: Keep it as one story and ask the plan to stage it, for example: stop rewriting unchanged entries, add the per-item store and its reader, then add the migration with the mixed-version refusals and skill updates. State that the format change and the migration must be released together.

### Testability

**Summary**: Most criteria are concrete Given/When/Then behaviours with observable pass/fail results, and the merge matrix is directly scriptable. The main gaps are promised outcomes that no criterion checks (GitHub's own merge, kill-safety of ordinary writes, guidance for branches open across the migration) and criteria whose scope a tester would have to choose ('a command that would write the record', 'any point after its first write'). The merge criteria also assume the recommended layout, so they are only final once the blocking layout question is answered.

**Strengths**:
- The merge criteria name the base state, the edits on each branch and the expected result, and a shared preamble defines the merge procedures and rules out merge drivers.
- A negative case is included: two branches changing the same item must conflict, with the conflict confined to that entry, so a layout that silently merges everything would fail.
- Refusal criteria give several observable results at once: a non-zero exit, the text that must be named, no tracker traffic and no file changes.
- Migration fidelity is tested by behaviour, comparing `work sync --preview` before and after on named awkward entries (rewrite mark, unknown key, unknown recipe, no recipe).
- The Context table supplies ready-made test cases with the results already observed in jj.

**Findings**:

- **GitHub's own merge is required but no criterion checks it** (major, confidence high; Acceptance Criteria)

  The Requirements promise conflict-free merges and rebases 'in jj, in git and in GitHub's own merge', but the criteria preamble checks only a jj merge, a jj rebase and a git merge. GitHub's merge and a git rebase are never exercised, although the Drafting Notes say the GitHub check is an acceptance criterion.

  **Impact**: Every criterion could pass while the outcome the maintainer cares about most, merging pull requests on GitHub, remains unverified.

  **Suggestion**: Add git rebase to the preamble, and add a criterion such as: 'Given two open pull requests that each add a neighbouring item, when the first is merged on GitHub, then GitHub reports the second as mergeable.' If a local git merge is accepted as a stand-in for GitHub, say so explicitly.

- **'A command that would write the record' is not enumerated** (major, confidence high; Acceptance Criteria)

  The two refusal criteria (unmigrated record, and both layouts present) apply to 'a command that would write the record' without listing the commands. It is also unclear whether a sync that turns out to have nothing to record must refuse, given that refusal must come before the tracker is contacted.

  **Impact**: A tester could check only `work sync` and claim a pass while `work rekey` or `work create --push` still contacts the tracker or writes a file first.

  **Suggestion**: List the commands and modes that must refuse, for example `work sync` without `--preview`, `work create --push`, `work promote`, `work update` and `work rekey`, and require the check for each. State that refusal depends on the command and mode, not on whether anything would change.

- **Kill-safety of ordinary writes has no criterion** (major, confidence high; Acceptance Criteria)

  The Requirements say each entry is wholly old or wholly new 'after a failure or a kill at any point', but the matching criterion covers only 'a write that fails part-way' and expects a `baseline-set` report, which a killed process cannot give. The rule that a write touches only the entries it is about also has no direct criterion.

  **Impact**: An implementation that handles returned write errors but leaves a truncated entry after a kill would meet every criterion.

  **Suggestion**: Split the criterion into a failed write (reports `baseline-set` with the path) and a process killed during an entry write (on re-reading, each entry is wholly old or wholly new). Add: 'Given a targeted sync of one item, then every other entry is byte for byte unchanged.'

- **A failed migration's 'changes nothing' is checked for one file only** (major, confidence medium; Acceptance Criteria)

  The Requirements say a record that cannot be parsed stops the migration, which 'changes nothing'. The criterion checks only that the bad file itself is unchanged, and uses conflict markers as the only unparseable input. It does not say what happens to another tracker's valid record in the same run.

  **Impact**: A migration that converts Jira and then fails on Linear would pass the criterion while breaking the requirement.

  **Suggestion**: Rephrase as: 'Given a valid Jira record and a Linear record that cannot be parsed, when `accelerator migrate` runs, then it fails naming the Linear file and no file under any tracker changes.' Cover conflict markers, truncated JSON and valid JSON that is not an object.

- **'Stopped at any point after its first write' is unbounded** (minor, confidence medium; Acceptance Criteria)

  The migration re-run criterion covers a stop 'at any point after its first write' without naming the points to test. It also does not say how the re-run gets past the dirty-tree refusal that the Technical Notes describe for `accelerator migrate`.

  **Impact**: Testers must pick the interruption points themselves, and a literal test may be refused before the migration resumes.

  **Suggestion**: Name the points: after some entries are written, after all entries but before the one-line file is removed, after one tracker of several is done, and before the migration is recorded as applied. State the expected behaviour or command for re-running on the resulting dirty tree.

- **'No tracked file changes' reaches beyond the sync record** (minor, confidence medium; Acceptance Criteria)

  The unchanged-corpus criterion requires that a whole-corpus sync changes no tracked file at all, while `catalogue.json` and the other files under `<integrations>` are out of scope. It also does not say whether 'nothing changed' covers the remote side as well as the local files.

  **Impact**: The test could fail because of a file this item is not meant to touch, leaving the result open to argument.

  **Suggestion**: Either limit the result to 'no file in the sync record changes', or confirm that the other files are expected to stay unchanged too. State the precondition as 'no local or remote change to any item since the last sync'.

- **Steps for branches open across the migration have no criterion** (minor, confidence high; Acceptance Criteria)

  The Requirements ask for documented steps for a branch that was open across the migration, and for the changelog to say that everyone upgrades before a repository is migrated. The only changelog criterion checks its account of the older release's behaviour.

  **Impact**: The guidance could be missing or wrong with every criterion ticked, although the item says each such branch conflicts once.

  **Suggestion**: Add: 'Given a branch that synced an item before the migration, when the documented steps are followed after the migration merges, then only the new layout remains and it holds that branch's entry.' Also require the changelog to state the upgrade order.

- **Several criteria leave their test inputs undefined** (minor, confidence medium; Acceptance Criteria)

  Three criteria depend on inputs the item does not define: 'no usable `local_synced_at`' (absent, null or malformed), 'each supported `work.id_pattern`' (no list or source), and 'the last release before this change' (no way to identify the version).

  **Impact**: Two testers could build different fixtures and reach different verdicts on the same implementation.

  **Suggestion**: Define 'usable', for example as present and parseable as a timestamp. List representative ID patterns or cite the document that defines them. Say that the older release is the latest one published when the change merges, and record its version with the result.

- **This repository's migration is checked for presence, not values** (minor, confidence medium; Acceptance Criteria)

  The final criterion asks only that this repository's Linear record is in the new layout 'with an entry for every item that had one'. It does not require the values to match or the one-line file to be gone.

  **Impact**: A record with the right entries but altered digests would pass, and would only show up later as wrong sync states.

  **Suggestion**: Require the same number of entries and the same values as the one-line record immediately before migration, apart from filled-in `local_synced_at` values, with `last-sync.json` removed and `work sync --preview` giving the same states before and after.

- **The merge criteria are provisional until the layout is chosen** (minor, confidence medium; Open Questions)

  The layout question is still open, and the item says option 2 would mean weakening the criteria. Option 3 relies on a merge helper, while the criteria preamble allows no merge driver. The neighbouring-item criteria are therefore achievable only under option 1.

  **Impact**: If option 2 or 3 is chosen, the criteria as written would fail by design, so they cannot yet serve as a final definition of done.

  **Suggestion**: Settle the layout before the item leaves draft, then confirm the criteria against it. Until then, note beside the merge criteria that they assume option 1.


---
*Review generated by /accelerator:review-work-item*

## Re-Review (Pass 2) — 2026-12-30T06:48:12+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Completeness, Dependency, Scope, Testability**: The layout decision blocks planning — Still present, by design: it is the user's decision, and Dependencies now names it
- 🟡 **Clarity**: Refusal rules and `accelerator migrate` — Resolved
- 🟡 **Clarity**: Which layout the realignment uses — Partially resolved: the case with both formats was open
- 🟡 **Clarity, Completeness, Testability**: GitHub's own merge has no criterion — Resolved
- 🟡 **Dependency, Scope**: This repository's migration cannot ship with the CLI change — Partially resolved: two pull requests, but the reason to keep one item was not given
- 🟡 **Testability**: Writing commands not enumerated — Resolved
- 🟡 **Testability**: Kill-safety has no criterion — Resolved, except for a kill during a re-key
- 🟡 **Testability**: A failed migration checked for one file only — Resolved
- 🔵 The minor findings of pass 1 — Resolved, except the PP-978 boundary

### New Issues Introduced

- 🔵 **Clarity**: The both-formats state is said to have two causes, but an interrupted migration is a third (minor; Requirements: Mixed versions) — The Both formats bullet says the state "has two causes": merging a pre-migration branch, or syncing with an older CLI. The Migration section keeps the old record until the new one is complete, so an interrupted migration also leaves both formats, and the Recovery bullet mentions that case only in its last sentence.
- 🔵 **Clarity**: "Whichever format it finds" does not say what realignment does when both exist (minor; Requirements: Readers and writers) — Realignment in migrations 0008 and 0012 "reads and writes whichever format it finds". The Mixed versions section describes a state where both formats are present, and the phrase has no single meaning there.
- 🔵 **Clarity**: Skills are said to ship together, but the land-pr skill ships later (minor; Requirements: Delivery) — Delivery says "the CLI change, the migration and the plugin's skills ship together, in one release", then says the `land-pr` change goes with the second pull request. The item never says that `land-pr` is not one of the plugin's skills, and the Acceptance Criteria list it beside `sync-work-items` and `list-work-items` in one criterion under "This repository".
- 🔵 **Clarity**: "Key" means both a work item ID and a JSON field (minor; Requirements: Migration) — Context and the merge criteria use "key" for a work item identifier ("new items take consecutive keys"). The Migration requirement speaks of "entries with keys this build does not know", and a migration criterion of an entry "with an unknown key". There it appears to mean an unrecognised JSON field inside the entry, but it could also mean an entry filed under an unrecognised item ID.
- 🔵 **Clarity**: Requirements read as settled although two decisions behind them are unconfirmed (minor; Requirements: Outcome) — The Outcome bullets are unconditional, but "no merge driver" and a clean merge of any two different items already exclude options 2 and 3 of the layout question, which is presented as open. The rule on leaving `local_synced_at` untouched is also stated as firm, while Assumptions says Toby Clemson has been asked to confirm it. That pending confirmation is missing from Open Questions and from the "Blocked by" line.
- 🔵 **Clarity**: "Blocks: none" sits beside a statement that PP-919 must follow this item (suggestion; Dependencies) — Dependencies says this item blocks nothing, then says PP-919 "comes after this item, whose migration has to read" the entries PP-919 stops supporting. That describes an ordering constraint on PP-919.
- 🔵 **Clarity**: "Whole-corpus sync" and "targeted sync" are used without a definition (suggestion; Context) — The Context, Acceptance Criteria and Assumptions rely on the difference between a "whole-corpus sync" and a "targeted sync", but the item never says which invocation produces each. Other terms of similar weight are defined on first use.
- 🟡 **Completeness**: The new format is undefined until the layout is chosen (major; Open Questions) — The work item defines the "new format" only as "the one this item introduces". The choice between one file per item, one line per item, and one line plus a merge helper is still open, and the item says this blocks planning. The merge criteria are written to stand only under option 1.
- 🔵 **Completeness**: A pending confirmation is missing from Open Questions and Dependencies (minor; Assumptions) — The Assumptions section says Toby Clemson has been asked to confirm that a run may leave `local_synced_at` alone on an unchanged item, and that two acceptance criteria go if he disagrees. The Requirements state the rule as settled, while Open Questions and the "Blocked by" line list only the layout decision.
- 🔵 **Completeness**: The rule for unparseable entries appears only in Technical Notes (minor; Technical Notes) — Technical Notes says an unparseable record is copied aside before being replaced, and that "per-item writes need that rule per entry". This is required behaviour of the new format, but neither the Requirements nor the Acceptance Criteria mention it.
- 🟡 **Dependency**: Pending `local_synced_at` decision is not listed as a blocker (major; Dependencies) — Assumptions says Toby Clemson "has been asked to confirm" that an unchanged item's `local_synced_at` stays put, and that if he disagrees, whole-corpus syncs go on conflicting and two acceptance criteria go. Dependencies lists only his layout decision under "Blocked by", and Open Questions does not mention this second one.
- 🔵 **Dependency**: PP-919 must follow this item, but Blocks says none (minor; Dependencies) — Dependencies says "Blocks: none", yet its "Coordinates with" list says PP-919, which removes support for entries with no digest recipe, "comes after this item, whose migration has to read them". That is a hard ordering constraint, and PP-919's own Dependencies section does not mention this item.
- 🔵 **Dependency**: The batch pull request is ordered first without a reason or identifier (minor; Dependencies) — Step 1 of the order puts a batch pull request with the waiting sync entries (PP-1096, PP-1103 and others) before the CLI change merges. It gives no pull request number, does not say why it must come first, and does not appear under "Blocked by". From the text, only the record migration in step 4 seems to need those entries merged.
- 🔵 **Dependency**: Live Linear access for the final check is not listed (minor; Dependencies) — The "This repository" criteria require `work sync --preview` to report the same states before and after the migration, which compares against live Linear content. The External entry names only GitHub's merge, not Linear.
- 🟡 **Scope**: This repository's rollout is a separate deliverable inside the product story (major; Requirements: Delivery; Acceptance Criteria: This repository) — The story covers both a product change (CLI, migration and plugin skills, in one release) and the migration of this repository's own record with the `land-pr` change. The second part needs its own pull request, and by the Dependencies order it can only merge after the release is out and every person and agent session runs it.
- 🔵 **Scope**: Folding an old record into a new one may be separable (minor; Requirements: Mixed versions (Recovery)) — Beyond converting records and refusing on mixed formats, the migration must also reconcile two diverged records entry by entry, with difference rules and a message on keeping either side. The Technical Notes say that running the migration on an open branch before merging is already a workable step, which covers one of the two causes of having both formats.
- 🔵 **Scope**: The boundary with PP-978 is unclear (minor; Requirements: Out of scope; Dependencies) — The work item puts "PP-978's tests and recorded decision" out of scope, yet Dependencies says the `local_synced_at` rule answers PP-978's question with "it does not move". PP-978 consists of that decision, the tests that pin it and any resulting code change, so this item makes the decision and the behaviour change but leaves the tests elsewhere.
- 🔵 **Scope**: The three layout options describe differently scoped stories (minor; Open Questions) — The open layout question changes what the story delivers. Option 1 meets the stated outcome, option 2 weakens the merge criteria, and option 3 brings back the merge helper that the Requirements put out of scope.
- 🔵 **Scope**: The `local_synced_at` rule could be delivered first as its own item (suggestion; Assumptions; Drafting Notes) — The rule that a run leaves an entry alone when only `local_synced_at` would change also works on the old format, according to the Drafting Notes. It has its own pending confirmation from Toby Clemson and needs no migration.
- 🟡 **Testability**: No expected behaviour for a corrupt or conflicted new-format entry (major; Acceptance Criteria) — The item requires same-item changes to conflict, so a new-format entry holding conflict markers is an expected state. No requirement or criterion says what readers or writing commands do when they meet one; Technical Notes only says the existing copy-aside rule is needed 'per entry'.
- 🟡 **Testability**: Recovery from genuinely differing entries is not verified to work (major; Acceptance Criteria) — The Recovery requirement says that, where an item differs in more than `local_synced_at`, the migration's message 'says how to keep either side'. The matching criterion checks only that the migration names the item and changes nothing, not the instructions or the result of following them.
- 🔵 **Testability**: Realignment criterion can pass vacuously and omits the new format (minor; Acceptance Criteria) — The requirement says realignment by migrations 0008 and 0012 'reads and writes whichever format it finds', but the only criterion starts with both migrations pending on an old-format record. It also does not require that the migrations actually rewrite any synced item.
- 🔵 **Testability**: A kill during a re-key has no defined result (minor; Acceptance Criteria) — The writing requirement covers 'a failure or a kill at any point', but the kill criterion covers only the gap between staging one entry and putting it in place. The re-key criterion covers a failed step that rolls back, not a kill, although Technical Notes says a rename becomes a create and a delete under one file per item.
- 🔵 **Testability**: 'Every ID shape the CLI accepts' is unbounded (minor; Requirements) — The outcome must hold for 'every ID shape the CLI accepts', but the criterion samples three patterns and does not say whether they are the full set. It also checks only that an entry reads back under its own ID, not that similar IDs, such as ones differing only in letter case or containing characters unsafe in file names, stay separate.
- 🔵 **Testability**: Fallback is undefined when the document timestamp is also unusable (minor; Requirements) — Migration gives an entry with an absent, null or non-integer `local_synced_at` the document's `timestamp`. Neither the requirement nor the criterion says what happens if that `timestamp` is itself missing or invalid.
- 🔵 **Testability**: Merge criteria do not say the synced items changed (minor; Acceptance Criteria) — The first merge criterion says each branch 'syncs a different existing item', and the whole-corpus criterion ends with 'a targeted sync of item B'. Under the item's own rule, syncing an unchanged item leaves its entry untouched, so these tests could combine branches with no record change.
- 🔵 **Testability**: This repository's before-and-after preview depends on a live tracker (minor; Acceptance Criteria) — The criterion that `work sync --preview` reports the same states before and after migrating this repository's record compares two runs against a live Linear workspace. An edit to an issue or work item between the runs changes the result for reasons unrelated to the migration.
- 🔵 **Testability**: Skill criterion lacks a defined check (suggestion; Acceptance Criteria) — The last criterion asks that three skills 'describe the new format' and that `land-pr` 'hands a conflict on one item's entry back rather than merging it'. It does not say what text or observed behaviour would confirm either.

### Assessment

The remaining majors were a missing rule for an unreadable new-format entry,
recovery steps that no criterion followed to the end, the second pending
decision missing from Open Questions, and the reason for one item with two
deliveries. The item was then changed to answer these and the minor findings,
taking in PP-978's two test cases. Pass 3 checks the result.

## Re-Review (Pass 3) — 2026-12-30T06:49:34+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Completeness**: The layout decision blocks planning — Still present, by design: it is the user's decision
- 🟡 **Dependency**: Pending `local_synced_at` decision — Resolved: Open Question 2
- 🟡 **Scope**: This repository's rollout — Still present in the text reviewed
- 🟡 **Testability**: Unreadable new-format entry — Resolved
- 🟡 **Testability**: Recovery not followed to the end — Resolved
- 🔵 The minor findings of pass 2 — Resolved, except the realignment rule, which the new text contradicted

### New Issues Introduced

- 🟡 **Clarity**: Realignment rule contradicts the rule on which record stands when both formats exist (major; Requirements: Readers and writers / Mixed versions) — 'Readers and writers' says realignment (migrations 0008 and 0012 updating digests) 'updates the new-format record if there is one, and otherwise the old one'. 'Mixed versions' says that when both formats exist and the migration is not recorded as applied, 'the old record still stands' and the new one is only partial output.
- 🟡 **Clarity**: 'Both formats, migration not recorded' is explained as an interruption, but the recovery also produces it (major; Requirements: Mixed versions) — The item says that both formats with the migration not recorded as applied means 'The migration was interrupted, so the old record still stands', and that running `accelerator migrate` again 'finishes the job'. The recovery reaches the same state through `accelerator migrate --unapply`, where the new record is the current one. It stays there if the following migrate names differing items and changes nothing. A repository whose first write created the new format before this migration was recorded, and where an older CLI then wrote a record, may reach it too.
- 🔵 **Clarity**: 'Unsynced item' is used as a state without a definition (minor; Requirements: Outcome / Acceptance Criteria: Writing) — The rule that `local_synced_at` does not move 'holds for unsynced items too', and a criterion names 'an unsynced draft that holds an entry' and 'an unsynced item that holds one under `--pull-only`'. The item describes an entry as the record of an item's last sync, so an unsynced item that holds an entry reads as a contradiction, and the term is not explained.
- 🔵 **Clarity**: Understates which requirements depend on layout option 1 (minor; Requirements: Outcome / Writing safely) — The item says only 'the outcome and the merge criteria' hold under option 1 (one file per item). Other text also appears to assume that layout: a warning that 'names the entry's path', unreadable content copied aside for one entry, and entries counted as 'under' an ID.
- 🔵 **Clarity**: 'Item' means both this work item and a synced work item (suggestion; Requirements: Delivery / Open Questions) — 'Item' usually means a work item held in the sync record, but 'The item closes when the second pull request merges' and 'the item follows the recommendation unless he says otherwise' use it for this story.
- 🟡 **Completeness**: The storage layout is undecided, so the core requirement is conditional (major; Open Questions) — Open Question 1 (one file per item, one line per item, or one line plus a merge helper) is unanswered, and the Requirements say the outcome and the merge criteria hold only under option 1. The item discloses this and marks it as blocking planning, but the central statement of what to build is still missing.
- 🔵 **Completeness**: The new record's location is referred to but never given (minor; Requirements) — The criteria require the `sync-work-items`, `list-work-items` and `land-pr` skills to name "the new location", and warnings to name both paths, but the item never says what that location is or that the plan will choose it. The only guidance is "a directory per tracker" in option 1 and a Technical Note that the format must not reuse the `last-sync.json` name for other content.
- 🟡 **Dependency**: The PP-1103 trial constrains when the `land-pr` change can merge, but is captured only as a sync entry (major; Dependencies) — The second pull request changes `land-pr`'s conflict step and migrates this repository's record. PP-1103 (Trial the Orchestration Skills End to End, status ready) says planned changes to those skills should not merge during the trial, and it counts on `land-pr`'s `merge_state_file.py` to mitigate sync-state conflicts. This item names PP-1103 only as one of the waiting sync entries in the batch pull request.
- 🔵 **Dependency**: PP-965 has a criterion that the new `local_synced_at` rule contradicts (minor; Dependencies) — This item stops a run from moving `local_synced_at` when nothing else in the entry changes. PP-965 (Advance a Watermark Only When Every Row for the Item Is Settled, status draft) has a criterion that an item with a single settled row gets the run start as its watermark, "as today". PP-978, which this item takes over, also notes that the two touch the same function and are easier done together, but PP-965 is not mentioned here.
- 🔵 **Dependency**: The PP-919 entry captures an order but not the lasting constraint (minor; Dependencies) — The item blocks PP-919 because its migration has to read entries with no digest recipe. That need does not end when this item closes: another repository may run the migration, or the documented recovery, on a later release. PP-919 plans to remove the legacy entry shape, does not list this item as a blocker, and has a criterion that inspects this repository's `last-sync.json`, which will no longer exist.
- 🔵 **Dependency**: The upgrade gate before this repository's migration has no owner or check (minor; Dependencies) — Step 2 of the order needs everyone who syncs this repository, and every agent session that does, to run the new release before the migrated record merges. This depends on other people and sessions acting, but the item does not say who confirms it or how.
- 🟡 **Scope**: This repository's rollout is a separate delivery held inside the product story (major; Requirements: Delivery) — The story covers two deliveries: a plugin release (CLI, migration and two shipped skills), and a later pull request that migrates this repository's own record and changes its local `land-pr` skill. The second can start only after the release is out, everyone who syncs has upgraded, and a batch pull request that has no number yet has merged.
- 🔵 **Scope**: The `local_synced_at` rule can be delivered on its own (minor; Requirements: Outcome) — The rule that a run leaves an entry untouched when only its `local_synced_at` would change is a separable change. The Drafting Notes say it also works on the old format, it rests on a different open question from the layout, and it takes over the decision in PP-978.
- 🟡 **Testability**: No criterion checks what create, promote and update write, or the first write (major; Acceptance Criteria: Writing) — The Requirements say `work create --push`, `work promote` and `work update --push` move to the new format, and that with no record yet the first write creates the new format. No criterion checks either: these commands appear only in the refusal criteria, and the merge criteria say a branch 'adds an item' without naming the command that adds it.
- 🔵 **Testability**: 'Two different IDs never share an entry' has no check with colliding IDs (minor; Acceptance Criteria: Writing) — The Requirements state that two different IDs never share an entry. The matching criterion only checks that ordinary IDs under each pattern are read back under their own ID, using no pair of IDs likely to collide.
- 🔵 **Testability**: The safety claim behind leaving `local_synced_at` alone is not tested (minor; Acceptance Criteria: Writing) — The Assumptions say an older `local_synced_at` 'costs a hash and cannot hide an edit'. The criteria check that the value does not move, but none checks that a later edit is still detected, or that an item whose file was modified in time but not in content stays unchanged.
- 🔵 **Testability**: Failed-write and re-key rollback criteria do not say which failure to cause (minor; Acceptance Criteria: Writing) — Two criteria rest on an unspecified failure: 'a write of the record that fails during a run' and 'when a step of the re-key fails and it rolls back'. The migration criteria, by contrast, name each interruption point.
- 🔵 **Testability**: Preview commands have no expected result in some mixed-format states (minor; Acceptance Criteria: Mixed versions) — `work rekey --preview` is excluded from the writing commands, but no requirement or criterion says what it does with an old-format record or with both formats present. The criterion for an interrupted migration also names only `work list` and writing commands, leaving out `work sync --preview`.
- 🔵 **Testability**: Hand-run checks do not say where results go or what evidence settles them (minor; Acceptance Criteria) — Three criteria (GitHub mergeability, the older release's behaviour and this repository's two previews) require results to be 'recorded' without saying where. The last also allows an item to differ 'only if its Linear issue changed between the two runs' without saying how that is established.

### Assessment

The reviewers found a real contradiction in the rules for both formats, and no
criterion for what three writing commands write. The item was then changed: one
rule covers both formats whatever the cause, every writing command has a
criterion, this repository's own migration moves to a follow-on task, and
PP-1103 and PP-965 are named. Pass 4 checks the result.

## Re-Review (Pass 4) — 2026-12-30T06:51:42+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Clarity**: Realignment rule contradicted the rule for both formats — Resolved
- 🟡 **Clarity**: Both formats read as always an interruption — Resolved
- 🟡 **Completeness**: The layout decision blocks planning — Still present, by design, and now rated minor
- 🟡 **Dependency**: PP-1103 constrains the `land-pr` change — Partially resolved: it also constrains when workspaces upgrade
- 🟡 **Scope**: This repository's rollout inside the story — Resolved
- 🟡 **Testability**: No criterion for what create, promote and update write — Resolved
- 🔵 The minor findings of pass 3 — Resolved, except the case rule for IDs

### New Issues Introduced

- 🔵 **Clarity**: 'One reader keeps the old format as well' contradicts the mixed-version rules (minor; Requirements: Readers and writers) — Readers and writers lists `work list` and the sync engine as moving to the new format, then says 'One reader keeps the old format as well' and names migrations 0008 and 0012. Mixed versions requires `work list`, `work sync --preview` and `work rekey --preview` to go on reading the old format too, both alone and as a fallback.
- 🔵 **Clarity**: The count of criteria that rest on question 2 is wrong (minor; Open Questions) — Open Question 2 says that a 'no' removes three criteria: 'the two about whole-corpus syncs and the one about unsynced items'. The Writing criteria hold three about whole-corpus syncs. The third, on an untouched item that is later edited or has its file touched, also requires that 'a whole-corpus sync changes no file of the record', which depends on the same rule.
- 🔵 **Clarity**: The merge preamble conflicts with the whole-corpus merge criterion (minor; Acceptance Criteria) — The preamble says that in each merge criterion 'every item a branch syncs has a content change'. The Writing criterion that combines a whole-corpus sync with a targeted sync is also a merge criterion, since it uses 'combined', but in it 'only item A changed' while the run syncs every item.
- 🔵 **Clarity**: Unclear whether an unreadable new entry falls back to the old record (minor; Requirements: Mixed versions) — Writing safely says an item whose entry cannot be read 'counts as having no entry'. Mixed versions says a reading command takes an entry from the old record 'where the new one has none'. With both formats present and an unreadable new entry, the text supports both using the old entry and treating the item as having none. The same doubt applies to the fold, which adds entries that are 'only in the old record'.
- 🔵 **Clarity**: What PP-919 must keep is left vague (minor; Dependencies) — The PP-919 entry ends 'so PP-919 has to leave them that much'. 'Them' could be the entries or the migration and its fold, and 'that much' has no stated content. The time limit, 'for as long as a repository may still upgrade from an old release', names no end.
- 🔵 **Clarity**: local_synced_at is not linked to the 'watermark' of PP-965 and PP-978 (suggestion; Dependencies) — This item says it settles PP-978 and changes the same function as PP-965, and speaks throughout of `local_synced_at`. Both of those items call the value the item's 'watermark', a word this item never uses.
- 🔵 **Clarity**: The unsynced-item criterion does not explain how such an item has an entry (suggestion; Acceptance Criteria: Writing) — The criterion speaks of 'an unsynced draft that holds an entry, and an unsynced item that holds one under `--pull-only`'. An unsynced item is defined as having no `external_id`, while an entry is described as recording an item's last sync, so the combination looks contradictory. The phrase 'holds one under `--pull-only`' can also be read as the entry belonging to that flag, when the flag describes the run.
- 🔵 **Completeness**: The layout decision that blocks planning is still open (minor; Open Questions) — Open Question 1 (one file per item, one line per item, or one line plus a merge helper) is unanswered and is marked as blocking planning. All the requirements and criteria are written for option 1, so another answer would mean rewriting them.
- 🔵 **Completeness**: Requirements never state the new format's layout (minor; Requirements) — The Context defines the new format only as "the one this item introduces", and Requirements says only that it is "written for option 1 of Open Question 1". No requirement says that each item's entry is its own file in a directory per tracker, or what that file contains; only the path is explicitly left to the plan.
- 🔵 **Completeness**: The merge experiments have no recorded method or source (suggestion; Context) — The case for one file per item rests on experiments run in throwaway jj 0.43.0 repositories, but neither Context nor References says how they were run or where the method can be found.
- 🟡 **Dependency**: The release blocks syncing here until the follow-on lands, which can deadlock with PP-1103 (major; Dependencies: Order for the follow-on task) — Under Mixed versions, a CLI from this release refuses every writing sync command on an old-format record. The follow-on order puts the upgrade of every workspace (step 2) before the batch pull request merges (step 3), the PP-1103 trial is not running (step 4) and the migrated record merges (step 5), so this repository cannot sync between upgrading and step 5. PP-1103 depends on syncing drafts to Linear, so if the release is picked up mid-trial, its syncs refuse while step 4 forbids the migration that would clear the refusal.
- 🔵 **Dependency**: The PP-919 block outlasts this story, and its criteria name the old file (minor; Dependencies: Blocks PP-919) — PP-919 is listed as blocked by this story, but the stated reason is that entries with no digest recipe must be carried for as long as a repository may still upgrade from an old release. That condition continues after this story closes. PP-919 records neither this blocker nor the constraint, and its criteria inspect `last-sync.json`, which will no longer be this repository's record after the follow-on.
- 🔵 **Dependency**: No order is given for PP-965 and this story, which change the same function (minor; Dependencies: Coordinates with PP-965) — The item says PP-965 and this story change the same function, and that PP-965's "as today" criterion has to allow for the new `local_synced_at` rule. It does not say which should land first, or who amends PP-965.
- 🔵 **Dependency**: External resources for the two hand checks are not listed (minor; Dependencies: External) — The acceptance criteria require a scratch GitHub repository with two open pull requests, and a sync run by the newest earlier release against a migrated record. The External entry covers only GitHub's lack of custom merge drivers. It does not mention the scratch repository, the older release's binary or a tracker for that release to sync against.
- 🔵 **Dependency**: PP-1093 is missing from the Dependencies section (suggestion; Dependencies: Coordinates with) — PP-1093 (the merge helper) appears in `relates_to`, Out of scope, Open Questions and Drafting Notes, where it is said that this story removes most of its need. It is absent from the Coordinates with list, although PP-978 and PP-1005, whose need is similarly affected, are there.
- 🔵 **Scope**: The local_synced_at rule could be delivered as its own item (minor; Requirements: Outcome) — The rule that a run leaves an entry untouched when only its `local_synced_at` would change is separable from the format change. The Drafting Notes say it also works on the old format, it settles a separate work item (PP-978), and it needs neither the migration nor the layout decision.
- 🔵 **Scope**: land-pr is listed as moving to the new format but is out of scope (minor; Requirements: Readers and writers) — The Readers and writers list opens with "These read or write the record and move to the new format" and includes the conflict step of `land-pr`. The same bullet, Delivery and Out of scope all assign that change to the follow-on task.
- 🔵 **Scope**: The follow-on task's scope lives inside this story (minor; Dependencies) — The story closes at the release, but the conflicts in this repository end only with a follow-on task that has not been raised. That task's five-step order, covering a batch pull request, workspace upgrades and PP-1103's trial, is specified in this story's Dependencies.
- 🔵 **Scope**: Reading across both formats may be more than the story needs (suggestion; Requirements: Mixed versions) — When both formats are present, reading commands overlay the old record on the new one and warn, while writing commands refuse and name the recovery commands. The refusal and the migration's fold are what protect and repair the repository; the merged read is an extra behaviour for a temporary state.
- 🟡 **Testability**: No criterion covers IDs that differ only in letter case (major; Acceptance Criteria: Writing) — The Requirements say that two different IDs never share an entry and that IDs differing only in letter case count as the same ID. The ID criterion covers only the pattern tokens, path separators and `..`, so neither rule has a check.
- 🔵 **Testability**: Realignment is untested with both formats present and for non-matching entries (minor; Acceptance Criteria: Migration) — The Requirements say realignment by migrations 0008 and 0012 updates each format that is present, and touches only an entry that matched the item before the rewrite. The criterion covers each format alone, and only items that were already synced.
- 🔵 **Testability**: No expected result for folding over an unreadable new-format entry (minor; Requirements: Migration and Mixed versions) — The migration criteria cover malformed old-format records, and the writing criteria cover an unreadable new-format entry during `work list` and `work sync`. Neither says what `accelerator migrate` does when both formats exist and a new-format entry holds conflict markers or is truncated.
- 🔵 **Testability**: The failed-write criterion passes even if nothing is saved (minor; Acceptance Criteria: Writing) — The criterion for a run whose second of three writes fails requires only that every entry is wholly old or wholly new. It does not say which entries should be new.
- 🔵 **Testability**: The unsafe-ID case has no positive expected outcome (minor; Acceptance Criteria: Writing) — The criterion says that an ID holding a path separator or `..` causes no write outside the record. It does not say whether the command refuses the ID, or encodes it and stores the entry safely.
- 🔵 **Testability**: The list of criteria that depend on Open Question 2 is incomplete (minor; Open Questions) — Open Question 2 says three criteria fall away if a run may not leave `local_synced_at` alone: two about whole-corpus syncs and one about unsynced items. A fourth also depends on it: the criterion on an item left untouched by a whole-corpus sync, whose second half says that touching a file with the same content changes no file of the record.
- 🔵 **Testability**: The older-release check does not say which sync to run (suggestion; Acceptance Criteria: Mixed versions) — The criterion says the newest earlier release 'runs a sync' against a migrated record. It does not say whether the sync is whole-corpus or targeted, or that it must write an entry.

### Assessment

Two majors remained: no criterion for IDs that differ only in letter case, and
a period in which nobody could sync this repository between upgrading and
migrating. The item was then changed: both have an answer, the layout is
stated as a requirement, and the follow-on's order keeps that period to one
day. Pass 5 checks the result.

## Re-Review (Pass 5) — 2026-12-30T06:53:21+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: No criterion for IDs that differ only in letter case — Resolved for syncing, open for the migration
- 🟡 **Dependency**: Nobody could sync here between upgrading and migrating — Resolved in the order, which did not yet cover prereleases
- 🔵 The minor findings of pass 4 — Resolved

### New Issues Introduced

- 🔵 **Clarity**: Unclear whether the undecided layout blocks all planning or only part of it (minor; Open Questions) — Open Questions says the layout decision "blocks planning", and Dependencies lists it as blocking the story. Delivery says the `local_synced_at` rule "can land first, before the layout is decided", and Drafting Notes has the plan staging that rule first.
- 🔵 **Clarity**: Drafting Notes says the layout is not a requirement, but Requirements states it as one (minor; Drafting Notes) — Drafting Notes says the item "kept the outcome as the requirement and the layout as the open question". Requirements, under Outcome, says "Each item's entry is a file of its own" and that all requirements and criteria are written for option 1.
- 🔵 **Clarity**: "Leftover entry" on an unsynced item is not explained (minor; Acceptance Criteria) — A Writing criterion covers "an unsynced draft with a leftover entry" and "an unsynced item with a leftover entry". Context defines an unsynced item as one with no `external_id` and an entry as the item's state at its last sync, but never says how an unsynced item comes to have an entry.
- 🔵 **Clarity**: "It does the same" for an unreadable entry implies two sides that may not exist (minor; Requirements) — Under Mixed versions, Recovery, the migration names items that differ, changes nothing and "says how to keep either side". It then "does the same for an unreadable entry in the new record", but the old record may hold no entry for that item, and an unreadable new entry cannot be kept as it is.
- 🔵 **Completeness**: The layout decision that all requirements assume is still open (minor; Open Questions) — Open Question 1 (which storage layout) is unanswered and is stated to block planning, while the Requirements and Acceptance Criteria are all written for option 1, one file per item. The item is candid about this, but it differs from the maintainer's recorded words, "one line for each item".
- 🔵 **Completeness**: Planning-time actions on other work items are scattered (suggestion; Dependencies) — Several actions are due when this story is planned or closed, but they are spread through Delivery and Dependencies: raise the follow-on task that migrates this repository's record, give PP-919 its two points, amend PP-965's criterion, and close PP-978. No single list or criterion gathers them.
- 🟡 **Dependency**: The order depends on 'the release' without saying whether prereleases count (major; Dependencies) — The story closes with 'that release', and the follow-on order starts from 'The release with this story is out. Nobody who syncs here installs it yet.' It does not say whether a prerelease counts. PP-1027 describes `main` runs that produce a prerelease while the stable release awaits a separate approval, so the new CLI could reach prerelease users as soon as it merges. The Drafting Notes also let the plan stage the parts, but the item does not say that the refusals must not reach `main` before the migration.
- 🔵 **Dependency**: Open Question 2 is not listed as a gate on the part meant to land first (minor; Dependencies) — Dependencies lists only Open Question 1 as a blocker. Delivery says the `local_synced_at` rule can land first, before the layout is decided, yet Requirements says that rule 'awaits confirmation' in Open Question 2. The planned closure of PP-978 and amendment of PP-965 rest on the same answer.
- 🔵 **Dependency**: PP-963, the epic that owns PP-965 and PP-978, is not mentioned (minor; Dependencies) — PP-965 and PP-978 are both children of PP-963, the epic that restructures the sync run, including how watermarks are finalised. This story takes over PP-978 and changes the same finalising function as PP-965, but names PP-963 in neither `relates_to` nor Dependencies.
- 🔵 **Dependency**: PP-1069's remaining history check depends on the new format (minor; Dependencies) — The item says its per-entry writes remove the cause of PP-1069 in the CLI, and puts PP-1069's check over committed history out of scope. It does not say that this leftover check has to read the new format, or what happens to PP-1069 when this story ships. PP-919, PP-978 and PP-965 each get a stated follow-up.
- 🔵 **Scope**: The local_synced_at rule is separable but bundled with the blocked layout change (minor; Requirements: Delivery) — The rule that a run leaves an unchanged item's `local_synced_at` alone is, by the story's own account, able to land first, on the old format and before the layout is decided. It also settles PP-978 and changes the same function as PP-965, yet it sits inside a story whose planning is blocked by the layout question.
- 🔵 **Scope**: The story is at the upper limit of its kind, with no agreed stages (minor; Requirements) — One story covers a new storage layout, per-entry write safety, six kinds of reader and writer, a migration for three trackers, changes to how migrations 0008 and 0012 realign the record, mixed-version refusals and recovery, two skills and changelog guidance. The reason given for keeping it whole is that the parts must be released together, but that does not require them to be one unit of work.
- 🔵 **Scope**: Mixed-version support goes beyond the minimum needed for a safe release (minor; Requirements: Mixed versions) — Refusing to write over an old record and folding a leftover one are justified as necessary. The story also requires reading commands to merge both formats entry by entry, migration 0012 to update both formats at once, and a procedure for keeping either side of a differing item.
- 🔵 **Scope**: The benefit in the Summary arrives through a follow-on task that does not exist yet (minor; Requirements: Delivery) — The Summary promises a maintainer that merging one pull request no longer forces a rebase of the others. Delivery says the step that ends the conflicts in this repository is a follow-on task, which is not raised until this story is planned. That task's five-step rollout order is held in this story's Dependencies.
- 🟡 **Testability**: No expected result for migrating colliding or unsafe IDs (major; Acceptance Criteria: Migration) — The migration must keep every entry, but the Requirements also say that IDs differing only in letter case are the same ID and that no ID can lead to a write outside the record. No criterion covers an old record that holds both `PP-12` and `pp-12`, or a key that is `..` or holds a path separator; the existing case and unsafe-ID criteria cover only syncing.
- 🔵 **Testability**: Keeping the new side is undefined when the new entry is unreadable (minor; Acceptance Criteria: Mixed versions) — The recovery criterion covers both an item that differs and an unreadable entry in the new record, then says that after the steps for keeping the old side or the new side "the record holds the chosen entry". For an unreadable new entry, keeping the new side has no defined result.
- 🔵 **Testability**: Untouched-entry rule is not checked for targeted runs (minor; Acceptance Criteria: Writing) — The requirement says a run leaves an entry untouched when only its `local_synced_at` would change. The criteria check this for a whole-corpus sync and for unsynced items, but not for a targeted `work sync` or `work update --push` on an already-synced item with no change.
- 🔵 **Testability**: Format state is not defined for a repository with several trackers (minor; Acceptance Criteria: Mixed versions) — The criteria begin "Given only an old-format record" or "Given both formats", but records exist per tracker. They do not say what a writing command does when the active tracker's record is migrated and another tracker's is still in the old format.
- 🔵 **Testability**: The copy of unreadable content has no checkable location (minor; Acceptance Criteria: Writing) — The criterion for an entry holding conflict markers says the unreadable content "is kept in a copy if it was replaced", without saying where the copy goes, whether the user is told, or that the copy is not itself read as an entry.
- 🔵 **Testability**: Verification method for the open-branch changelog steps is unstated (suggestion; Acceptance Criteria: Mixed versions) — The criterion that following the changelog's steps for a branch open across the migration leaves only the new format does not say whether it is automated or done by hand. The closing note lists only the GitHub and older-release checks as made by hand.

### Assessment

Two majors remained: no expected result for migrating IDs that collide or are
unsafe, and an order that did not say prereleases count as the release. The
item was then changed to answer them and the minors. It now names three stages,
reads only the new record when both formats are present, and lists what is due
on other items. Pass 6 checks the result with the lenses that had majors, and
clarity.

## Re-Review (Pass 6) — 2026-12-30T06:54:36+00:00

**Verdict:** REVISE

### Previously Identified Issues

- 🟡 **Testability**: No expected result for migrating IDs that collide or are unsafe — Resolved
- 🟡 **Dependency**: Whether prereleases count as the release — Resolved, but the hold on versions came after the merge that needs it
- 🔵 The minor findings of pass 5 — Resolved

### New Issues Introduced

- 🟡 **Clarity**: The old-format-only refusal does not say what to do when the migration is already recorded as applied (major; Requirements: Mixed versions) — Under 'Old format only', a writing command names just `/accelerator:migrate`. Under 'Both formats', the item says a migration recorded as applied needs `accelerator migrate --unapply` first. The old-format-only state could also occur with the migration recorded as applied, for example when a repository with no record is migrated and an older CLI then creates `last-sync.json`. The text does not say which instruction applies then.
- 🔵 **Clarity**: The two unsynced-item cases are hard to tell apart (minor; Acceptance Criteria: Writing) — The criterion covers 'an unsynced draft with a leftover entry' when a run 'did nothing for it', then says the same holds for 'an unsynced item with a leftover entry' in a `--pull-only` run. By the item's own definition both are items with no `external_id`, and the text does not say how a draft differs or why a run would do nothing for it in the first case.
- 🔵 **Clarity**: 'When this story is planned' has no single moment (minor; Dependencies) — The follow-on task, the PP-919 additions and the PP-965 amendment are due 'when this story is planned'. Delivery, however, lets stage 1 be planned and merged before the layout is decided, while Open Question 1 blocks planning of stages 2 and 3, so there may be two planning moments.
- 🔵 **Clarity**: 'This story's two points' for PP-919 are not identified (suggestion; Dependencies) — The Dependencies section says to 'add this story's two points to PP-919' before any points have been introduced. The reader has to infer that they are the ones in the later PP-919 bullet: keeping the migration able to read entries with no recipe, and changing the criteria that name `last-sync.json`.
- 🔵 **Clarity**: The 'one part' that still writes the old format is not named directly (suggestion; Requirements: Readers and writers) — 'Only one part still writes it' follows a sentence about reading commands, and the next sentence begins 'Migrations 0008 and 0012' without saying that realignment is the part meant. Assumptions confirms it later, where the old-format writer is kept 'to the realignment that earlier migrations need'.
- 🟡 **Dependency**: Version hold must precede this story's merge but is only in the follow-on task's order (major; Dependencies) — Merging stages 2 and 3 publishes a prerelease, and any workspace here that picks it up can run no writing command until the record is migrated. The safeguard, holding every syncing workspace on the earlier version, appears only in step 1 of the follow-on task's order, and that task has to wait for the release. Nothing makes the hold a precondition of this story's merge or says who applies it.
- 🔵 **Dependency**: PP-1069 and PP-965 wait for this story but are not recorded as blocked (minor; Dependencies) — The text says 'PP-1069 waits for this story' and, of PP-965, 'This story goes first', yet both sit under 'Coordinates with'. The frontmatter `blocks` field lists only PP-919. Both items currently say 'Blocked by: none', and the list of updates due at planning does not include recording the order on either of them.
- 🔵 **Dependency**: The land-pr update has no place in the follow-on order (minor; Dependencies) — The follow-on task both migrates this repository's record and updates `land-pr`, which merges the old record with `merge_state_file.py`. The five ordered steps place the migrated record's merge but never say whether the `land-pr` update goes before it, with it or after it. Step 3 mentions `land-pr` only as something that must not change during the PP-1103 trial.
- 🔵 **Dependency**: No stated order against the rest of the PP-963 sync epic (suggestion; Dependencies) — PP-963 is recorded only as the epic that holds PP-965 and PP-978, whose story list changes when PP-978 closes. Its other stories also restructure the sync engine this story changes, for example a single apply loop for every planned entry, and unknown-recipe entries becoming facts on the entry. The work item does not say whether any of them must wait or can run in parallel.
- 🟡 **Testability**: No criterion combines two whole-corpus syncs (major; Acceptance Criteria: Merging and Writing) — The Context says that only a whole-corpus sync moves the document `timestamp`, and that two branches which both move it conflict even when their items are far apart. The only criterion naming a whole-corpus sync in a merge pairs it with a targeted sync, and the Merging criteria do not say which kind of sync each branch runs.
- 🔵 **Testability**: Unreadable-entry criterion can pass without testing the copy (minor; Acceptance Criteria: Writing) — The criterion for an entry holding conflict markers or truncated content checks the preserved copy only 'if the entry was replaced'. It does not give an item state in which `work sync` must replace the entry.
- 🔵 **Testability**: Stage 1 has no pass condition of its own (minor; Requirements: Delivery) — Stage 1, the rule on `local_synced_at`, may merge alone while the old format is still in use. The criterion that would verify it says no file of the sync record changes, but on the old format a whole-corpus sync still moves the document `timestamp`, so that criterion may not be satisfiable at that stage.
- 🔵 **Testability**: ID safety and uniqueness are tested on few inputs (minor; Acceptance Criteria: Writing) — The Requirements say that two different IDs never share an entry and that no ID can lead to a write outside the record. The criteria sample only `PP-1` with `PP-01`, a path separator, and `..`, and nothing bounds which other characters an ID may contain.
- 🔵 **Testability**: The 'previous release' used as the oracle is not fixed (suggestion; Acceptance Criteria: Mixed versions) — The criterion for reading commands on an old-format record compares their results with what 'the previous release' gives. Every merge to `main` publishes a prerelease, and stage 1 may merge separately, so the reference version can move. The similar criterion on older CLIs does pin its release and asks for the version to be recorded.

### Assessment

Three majors remained: no criterion for two whole-corpus syncs, a refusal that
named a command which would do nothing, and a hold on versions that has to
start before the merge. The item was then changed to answer them and the
minors. Pass 7 checks the result with the same three lenses.

## Re-Review (Pass 7) — 2026-12-30T06:55:59+00:00

**Verdict:** COMMENT

### Previously Identified Issues

- 🟡 **Testability**: No criterion for two whole-corpus syncs — Resolved
- 🟡 **Clarity**: The refusal named a command that would do nothing — Resolved
- 🟡 **Dependency**: The hold on versions came after the merge that needs it — Resolved
- 🔵 The minor findings of pass 6 — Resolved

### New Issues Introduced

- 🔵 **Clarity**: Two different times given for raising the follow-on task (minor; Requirements: Delivery; Dependencies) — Delivery says the follow-on task that migrates this repository "is raised when this story is planned", while Dependencies says it is due "when stages 2 and 3 are planned". Stage 1 can be planned on its own first, so these are different moments.
- 🔵 **Clarity**: "Before this change" does not identify one older release (minor; Acceptance Criteria: Mixed versions) — One criterion compares against "the newest release published before stage 2", while the older-CLI criterion uses "the newest release published before this change". Because stage 1 publishes its own prerelease, "this change" could mean the release before stage 1 or the one before stages 2 and 3.
- 🔵 **Clarity**: "Released together" conflicts with stage 1 shipping alone (minor; Drafting Notes; Requirements: Delivery) — Drafting Notes says "the parts are released together, in the stages Delivery names". Delivery says stage 1 can be merged first and that every merge to `main` publishes a prerelease, so only stages 2 and 3 are released together.
- 🔵 **Clarity**: "In either" has two possible referents (minor; Requirements: Readers and writers) — The realignment paragraph names two migrations (0008 and 0012) and two formats, then says "In either, it touches only an entry that matched the item before the rewrite". "Either" could mean either migration or either format.
- 🔵 **Clarity**: "Finds or brings into step" is hard to parse (suggestion; Context) — Context says a run moves `local_synced_at` "for every item it finds or brings into step, changed or not". This can be read as every item the run finds, or as every item it finds already in step, and "in step" is not defined.
- 🔵 **Dependency**: PP-876, which extends the same record entry, is not listed (minor; Dependencies) — PP-876 (Bidirectional Field Mapping, a draft under the same parent, PP-167) states that it extends the baseline `Entry`, stores each mapped field's last-synced value there and bumps the digest recipe. This story replaces how those entries are stored, compared and migrated, yet PP-876 appears nowhere in it.
- 🔵 **Dependency**: Constraints on PP-1103, PP-963 and PP-1069 are recorded only in this story (minor; Dependencies) — The story schedules amendments to PP-965 and PP-919, but not to three other items it constrains. PP-1103's workspaces must be held on the version before the release, PP-963's restructuring stories must start after stage 2 or allow for the new store, and PP-1069 must wait. PP-1103 is already `ready` and its preconditions mention no version hold, while PP-1069 says "Blocked by: none".
- 🔵 **Dependency**: The order between stage 1, stage 2 and PP-965 is implicit (minor; Requirements: Delivery) — Delivery says stage 1 can be merged before the layout is decided, but never says whether stages 2 and 3 must wait for it, although the whole-corpus merge criteria need its `local_synced_at` rule. PP-965 is told to wait for stage 1 only, while the PP-963 entry asks that epic's engine-restructuring stories to wait for stage 2 or allow for the new store. It is unclear whether PP-965, one of that epic's stories, falls under that rule too.
- 🔵 **Dependency**: The version hold relies on a plugin mechanism that is not named (minor; Dependencies) — Merging stages 2 and 3 is gated on every workspace and agent session being held on the version before, and the item notes that workspaces here use the prerelease channel. It does not say what provides the hold, such as a plugin version pin or disabled updates, or name it as something the gate depends on.
- 🔵 **Testability**: List of criteria that fall away under a 'no' to question 2 is incomplete (minor; Open Questions) — Open Question 2 lists the Writing criteria that go if a run may not leave `local_synced_at` alone, but omits two that also depend on that rule: the pair of whole-corpus syncs at different times, and the stage 1 criterion that every old-format entry is unchanged after a sync with no changes.
- 🔵 **Testability**: Stage 1 criterion can only be verified before stage 2 merges (minor; Acceptance Criteria) — The criterion 'Given the old format, with stage 1 merged alone' runs a whole-corpus sync on an old-format record. Once stages 2 and 3 merge, that command must refuse, so the criterion can no longer be run on the delivered code. Its evidence has no stated home, because the pull request description records only the three manual checks.
- 🔵 **Testability**: 'Newest release published before this change' does not identify one release (minor; Acceptance Criteria) — The older-CLI criterion tests 'the newest release published before this change', while the reading-command criterion uses 'the newest release published before stage 2'. Every merge to `main` publishes a prerelease, so stage 1 ships its own, and 'this change' could mean the release before stage 1 or the one before stages 2 and 3.
- 🔵 **Testability**: Unsafe-ID requirement is checked for sync only (minor; Acceptance Criteria) — The requirement says no ID can lead to a write outside the record, but the criterion covers only an item that 'is synced' with an ID that is `..` or holds a path separator. `work rekey`, `work promote`, `work create --push` and `work update --push` also write entries, and re-keying takes a new ID.
- 🔵 **Testability**: Realignment by migration 0008 is not checked on the newer record states (suggestion; Acceptance Criteria) — The Requirements say migrations 0008 and 0012 both update each format that is present. The criteria check both migrations on an old-format record, but check a new-format record and the both-formats state for 0012 only.

### Assessment

No critical or major findings remain in the lenses run in this pass. Scope and
completeness last ran in pass 5, with minor findings only. The minor findings
listed above were then fixed in the item, without a further pass.

The item is acceptable as written, but it is not ready to plan as a whole:
Open Question 1, the layout, is the user's to answer and gates stages 2 and 3.
Its status therefore stays draft.
