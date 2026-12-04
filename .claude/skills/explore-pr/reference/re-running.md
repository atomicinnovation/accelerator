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
2. Export and extract again (step 4 of the skill), and set `pr.head` in
   `explore.json` to the new head, and `pr.base` if the merge base moved,
   before building. A build never overwrites a kept head: if `data/diff.json`
   is not the diff kept for `pr.head`, it warns.
3. Run `python3 {skill dir}/scripts/build.py {workspace} --reanchor`. Every
   stop and ledger row quotes the code it stands on (content model,
   "Anchors"), so this moves each one whose code merely shifted and warns
   about each whose code is gone or ambiguous.
4. Decide what to re-read from what it reports and from the files that
   changed (`files*.json` maps each file to its chapter):

   - a chapter none of whose files changed needs nothing;
   - a chapter whose stops and rows all held or moved, and whose changed
     hunks fall outside every stop and row, needs only its new hunks
     checked for something a stop should now cover;
   - a chapter with an anchor that was not found, or a changed hunk inside
     a stop or row, needs its pass re-run.
5. Refresh the design and the overview if the shape of the change moved. A
   workspace built before the Design view became an article has no
   `article` in `design.json`: the page falls back to the summary and
   figures, and the build warns until the design pass writes one, so re-run
   it from the chapters as they stand.
   A chapter written with `ownNotes` keeps them as they are, so the
   reviewer's verdicts on them keep their targets; write anything new in
   `observations`.
6. Build and verify as in step 9, then publish the hosted page to the same
   artifact, never a new one: the reviewer's records live with it.
7. Tell the reviewer what they will see: lines changed since their review
   are unread again, and each verdict whose code changed says which head it
   was recorded at.

An unchanged head needs only the steps the user asks for.
