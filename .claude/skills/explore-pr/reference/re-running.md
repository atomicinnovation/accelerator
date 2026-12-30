# Re-running on an existing workspace

The workspace is reused, and must be: `data/heads/` holds the diff at every
head the page was built for, which is what lets the reviewer's verdicts
survive a moved head (`reference/content-model.md`, "When the head moves").

## When the head has moved

1. Make sure the workspace keeps every head the reviewer gave a verdict at.
   Read the distinct `head` values of the records in the artifact's
   `reviews` collection, and for any without a `data/heads/<head>.json`,
   or without a `data/heads/commits/<head>.json` when the page has By
   commit, run
   `python3 {skill dir}/scripts/recover_head.py {owner/repo} {workspace} {head} …`.
   A verdict from a head with no kept diff claims no lines, so skipping this
   loses the reviewer's reading.
2. Export and extract again (step 4 of the skill, with
   `export_definitions.py` given the new head), at the agreed depth:
   `explore.json` keeps a valid depth it already records. In that file, set
   `pr.head` to the new head, and `pr.base` if the merge base moved, before
   building. Moved blocks and renames are found again with the diff.
   A build never overwrites a kept head: if `data/diff.json` is not the diff
   kept for `pr.head`, it warns.
3. Run `python3 {skill dir}/scripts/build.py {workspace} --reanchor`. Every
   passage and ledger row quotes the code it stands on (content model,
   "Anchors"), so this moves each one whose code merely shifted and warns
   about each whose code is gone or ambiguous. Then run
   `python3 {skill dir}/scripts/passages.py {workspace} --unplaced`, which
   proposes candidates for the changed lines no passage owns.
4. Decide what to re-read from what it reports and from the files that
   changed (`files*.json` maps each file to its chapter):

   - a chapter none of whose files changed needs nothing;
   - a chapter whose passages and rows all held or moved, and whose changed
     hunks fall outside every passage and row, needs only its new lines
     placed: the lines the head move added are in no passage, so the build
     reports them, and each candidate becomes a passage of its own or joins
     the one beside it;
   - a chapter with an anchor that was not found, or a changed hunk inside
     a passage or row, needs its pass re-run, given its unplaced candidates;
   - a bulk passage's claim is checked again by the build: lines its review
     no longer covers are left to read, and a claim that no longer holds
     is a warning to answer or a region to read.
5. Refresh the design and the overview if the shape of the change moved. A
   workspace built before the Design view became an article has no
   `article` in `design.json`: the page falls back to the summary and
   figures, and the build warns until the design pass writes one, so re-run
   it from the chapters as they stand.
   A chapter written with `ownNotes` keeps them as they are, so the
   reviewer's verdicts on them keep their targets; write anything new in
   `observations`.
6. Re-check what the reviewer raised (below).
7. Re-check every answer to the reviewer's questions that the head move
   left stale, as `{skill dir}/reference/asking.md` says ("After a head
   move"): answer it again at the new head, or say why it no longer holds.
8. A deck first published before activity was recorded, or before the
   reviewer could ask questions, needs the `activity` and `asks` rules
   declared (step 10 of the skill) before its new page is published:
   declare first, then publish. Without them, what the reviewer opened and
   the questions they asked would be readable by everyone who can view the
   deck.
9. Build and verify as in step 9, then publish the hosted page to the same
   artifact, never a new one: the reviewer's records live with it.
10. Tell the reviewer what they will see: lines changed since their review
    are unread again, each verdict whose code changed says which head it
    was recorded at, **Since your last pass** sorts what they raised by
    what its re-check found, and which answers were given again and which
    were marked as no longer holding.

## Re-checking what the reviewer raised

A deck is never finished: after a fix pass the reviewer wants to know which
of their concerns the new code answers. Read the records in the artifact's
`reviews` collection and take each one raised before the pull request moved:
a verdict of *question*, *disagree*, *concerns*, *blocking*, *issue*,
*unsure*, *unsafe*, *broken*, *fix in PR* or *block merge*, or any note,
recorded at an earlier `head`. Leave out *follow-up*, *reject*, agreement and
the overall verdict.

For each, read its label, note and `where`, then the code it points at in
the new head, and decide whether the concern still holds: *addressed*,
*partly* or *open*. Read the code; a commit message saying it was fixed is a
claim, not evidence. Write `content/rechecks.json` (content model, "Smaller
files"), one entry per item, at the new head, with `said` naming the line
that settles it. Then refresh `readiness.json` from what is still open, and
report the counts and every item still open.

An unchanged head needs only the steps the user asks for.
