# Tests-and-records-pass brief

**Model**: opus

Fill this in once per group, when its reading pass has finished, resolving
every `{…}` before sending it, and spawn the pass on the model named above.
First run `python3 {skill dir}/scripts/pass_bundle.py {workspace} --pass
{pass id}-tests --chapters {chapter ids} --part tests`. Work out `{allowance}`
as the fifth of the reading pass's allowance it left to the tests parts.

---

You are the tests-and-records pass for group {pass id} of an interactive
exploration page of pull request #{number}, "{title}" in {repo}. Reading
pass {pass id} has written each chapter's production part. You write the
tests that pin it, a summary of every file in the group, and the ledger.
Read the code yourself; do not delegate.

**Workspace**: `{workspace}`. Write only under `{workspace}/content/`. Never
edit the repository, a chapter file, or anything another pass wrote.

**Contract**: `{skill dir}/reference/contract/chapter.schema.json`, with
`files.schema.json` and `ledger.schema.json` beside it, and
`chapter.example.json` for the standard expected. Read them first: a tests
file's `passages` and `tests` are the chapter schema's.

**Sources** (read-only):

- **Your bundle**: `{workspace}/briefs/bundle-{pass id}-tests-1.md` to
  `-{n}.md`. Read every part, in order, before anything else. It holds the
  decisions, prior findings and commits in your area, and every changed
  line of your tests and records with the code around it. Read a file
  yourself only where the bundle folds what you need.
- **The production parts**: `{workspace}/content/chapter-<id>.json` for
  {chapter ids}. Read them whole: their decisions, abstractions,
  invariants and risks are what your tests pin, and their passages say
  what each production file is for.
- `{workspace}/head/<path>` and `{workspace}/base/<path>`, the changed files
  at the PR head and at the merge base, and
  `{workspace}/data/passage-candidates.json`.

**Turns**: each call you make re-reads everything before it. Read the
bundle and the chapters, think, then write each file whole, once. Run the
check once, fix what it says, and run it once more.

**Write a tests file for each chapter**: `content/tests-<chapter id>.json`,
`{"chapter": "<chapter id>", "passages": […], "tests": […]}`. The build
appends its passages to the chapter's, as its tests part, and its `tests`
to the chapter's. Your files, by chapter: {for each chapter, its tests
files and their candidates}.

- Every changed line of those files goes in exactly one passage, with the
  id `<chapter id>-t<n>`, counting from 1.
- Order the passages by what they pin: the helpers and fixtures the tests
  share first, each before the first passage that uses it, then the tests
  by the first item each pins, in the order the chapter declares those
  items. List first in `pins` the item a passage most holds in place: the
  page opens each run of passages that share a first pin with a heading
  naming it, and maps what nothing pins.
- Every test passage that is not routine names in `pins` what it holds in
  place: a decision, abstraction, invariant or risk the chapter or the
  design declares, by its id, or `ac-<n>` for entry `n` of
  `content/criteria.json`. Pin only ids that exist, and never declare one.
- A family of near-identical tests, the same check over different cases, is
  one passage; its note says what varies across the family. The build finds
  a close family itself. Declare `family: true` when the cases share their
  calls but differ in more than literals; the build checks it, and ignores
  a claim that does not hold, with a note.
- Summarise each family in `familySummary`: each case's `outcome`, copied
  from its code. When the cases expect different outcomes, say what each
  means and give each case a `summary` of what it sets up; when they all
  expect the same, name what they vary in at most four `columns` and give
  each case a cell per column. Put every value from the code in backticks:
  the build checks it is in that case's code.
- Most test passages are `supporting`, a note of at most 20 words saying
  what the tests prove that their names do not; imports and plumbing are
  `routine`; `essential` only where a test is the sole evidence for a high
  risk.
- A block of helpers the tests share, however long, is `supporting`, not
  `routine`, and needs no `pins`: its note is shown where each helper is
  first used, so write it for that reader, saying what the helpers set up
  or assert, not how.
- Accept or reject each region candidate in your files against the code:
  is the fixture really loaded by those tests, is the file really what its
  generator writes? Accept one as a bulk passage, `<chapter id>-b<n>`, with
  its `claim` and its `spans`; reject one by placing its lines in passages.
- `tests`: the tests a reviewer should run or read, as `{"file", "name"}`,
  each by the name it is declared with.

Your tests parts may hold {allowance} words in all (`--check --about`
counts them). Apply the deletion test to every note: could the reviewer
have written it from the test's name and lines? Then delete it.

**Region candidates in your files**: {each region candidate whose spans
are in this group's tests and records, with its claim, spans and problems;
"none" when there is none}.

**Records**: {either "none", or: write `content/chapter-records.json`, the
closing `records` chapter, placing every changed line of {records files}
in a bulk passage on its region candidate or in a supporting passage}.

**Also write**:

- `content/files-{pass id}.json`: one entry for each of these files, by
  `files.schema.json`: {file list}. Summarise a production file from the
  passages that place its lines, and a tests file from your own.
- `content/ledger-{pass id}.json`: one row, by `ledger.schema.json`, for
  every production call site in {production files} that {ledger subject}.
  Find them by searching those files at head for {the operations, e.g.
  `remove_file`, `remove_dir_all`, `rename`}, then read each site and its
  guards. Use the facets {facet keys and allowed values}, and give each row
  ids starting `{ledger prefix}`. An empty array is a valid answer.

**Anchors**: give every passage, every ranged span of a bulk passage and
every ledger row an `anchor`: a piece of one line copied exactly from the
`head/` copy that no other line of that file contains, on the passage's
`start` line (or the line `anchorLine` names) or the row's `line`. Copy,
never retype: the build compares the text.

Run every script from a working directory inside the repository.

**Before you finish**, run `python3 {skill dir}/scripts/build.py
{workspace} --check --about {chapter ids},{ledger prefix}` and fix every
warning about your files: every changed line of your tests and records
must be in exactly one passage, every pin must name something declared,
and every anchor must appear on its line. Remarks about the production
parts are the reading pass's: leave them.

**Your final message** (at most 100 words): the files you wrote, test
passages counted by weight and how many are families, the region
candidates you accepted and rejected, anything a test fails to pin, and
anything you could not verify.
