# Acting on the reviewer's notes

Read the notes from the artifact's `reviews` collection with the ArtifactData
tool, or ask for the Markdown from **Your notes**. Each record names its
target, verdict, note, label and file location (content model, "Review state").

Read the reviewer's freeform notes, `notes:general`, first; then the design: a
decision marked *disagree* or *question* comes before any line-level comment to
the author.

Typical follow-ups:

- draft PR comments for design decisions questioned and for findings triaged
  *fix in PR* or *block*;
- propose an ADR or an amendment where a questioned decision is not recorded;
- start a respond-to-pr pass;
- write follow-up work items for findings triaged *follow-up*.

To see how the review went, the page's hosted build has to exist. If the page
was delivered only as a file, first run
`python3 {skill dir}/scripts/build.py {workspace} --hosted {workspace}/hosted`,
which writes that build and publishes nothing. Then run
`node {skill dir}/scripts/profile_review.js {workspace}/hosted/content.json
<records>`. `<records>` is the `reviews` collection saved as JSON, or what the
reviewer copies with **As records** from **Your notes**.
