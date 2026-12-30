---
type: "plan"
id: "2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes"
title: "Attest Only the Files That a Release Publishes Implementation Plan"
date: "2026-12-30T20:09:55+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1135"
parent: "work-item:PP-1135"
relates_to: ["work-item:PP-1126", "work-item:PP-1127", "work-item:PP-1128"]
tags: ["ci", "security", "release", "github-actions"]
revision: "b20a28a44824e06a8b0b99bc11cf65163cb6e494"
repository: "accelerator"
last_updated: "2026-12-30T22:12:18+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Attest Only the Files That a Release Publishes Implementation Plan

*2026-12-30: reviewed and set to ready. Approved by the coordinator under the
user's decisions D58 and D59. The review is listed in the references.*

## Overview

A new task compares the staged files with the list that the upload uses. If they
agree, it writes a checksums file, and the attest step attests exactly the names
and digests in that file. If they differ, the job stops before it attests or
publishes. All three attest steps use it, and both release jobs download the
runtime artifacts by exact name. It is one pull request in two phases.

## Current State Analysis

Line numbers are those of `main` at `03f9236c`, which contains PR #396.

- **The list.** `_release_uploads` (`tasks/github.py:274`) returns every
  uploaded path. Its default leaves the runtime archives out;
  `upload_and_verify_release` passes in what the signed manifest lists.
- **Signing.** `sign_staged_binaries` and `sign_tree_artifacts`
  (`tasks/signing.py`) sign fixed sets built from the same constants. No test
  compares those sets with the upload list.
- **Attesting.** `main.yml:1334`, `:1532` and `:1569` select files with
  `dist/release/accelerator-*` and three more lines. That is wider than what is
  released, so our provenance could name a file that no release contains.
- **Downloading.** `main.yml:1311` and `:1506` select artifacts with
  `accelerator-runtime-*`.
- **The extra four.** `_CLI_RELEASE_BINARIES` (`tasks/build.py:55`) stages
  `accelerator-verify-<platform>`. Nothing signs or uploads them.

The weakness is limited. It needs a job of a `main` run that is already
compromised, such a file is neither signed nor uploaded, and the launcher trusts
the signed manifest, not provenance. Nothing suggests that it has happened.

### Key Discoveries

- **The attest action accepts a checksums file.** At the pinned commit,
  `subject-checksums` takes `<sha256>  <name>` lines, expands no glob and opens
  no listed file. With no input at all it fails. With `subject-path`, every line
  is a glob, and a line that matches nothing is ignored. The limit on a
  checksums file is 512 KiB; 135 lines are about 15 KiB.
- **A path that does not exist does not fail it.** The action then reads the
  path itself as checksums text and finds no subject. So the task writes the
  file first and the output last, and no step stands between check and attest.
- **The names stay as they are.** With `subject-path` the action uses each
  file's base name, so the checksums file uses base names too.
- **Nothing else is staged in `dist/release`.** The writers are the two
  cross-compiles, `stage_notices`, the signing tasks and `emit_manifest`, whose
  temporary file is renamed. The job starts from a fresh checkout.
- **Tasks and workflow can come from different commits.** Each prepare task runs
  `git pull`, so later steps run the newest `main`'s tasks under the workflow of
  the run's own commit. Prepare itself is the exception: it has loaded the
  tasks of the run's commit before it pulls, so it stages what that commit
  stages. The failure and undo sections below depend on both.
- **The literal in `test_registration_docs.py:86` would keep passing.** It looks
  for `dist/release/accelerator-*` in `main.yml`, and `assemble-runtime`'s
  upload steps also contain that text. It must be replaced, not only left alone.
- **`v1.24.0-pre.139` was read again.** Its attestation names 139 files and the
  release has 135. The difference is the four `accelerator-verify` programs.
- **A trial on a copy of the tree worked.** The task passed with the 135 real
  names, refused every case below, and the edited workflow passed the rules and
  `actionlint` 1.7.7 (without ShellCheck), but for a runner label that this
  older version does not know. The snippets below come from the trial. The
  review added the rules about the token and finalise steps, `defaults` and
  `timeout-minutes` later; today's workflow already has the shape they ask for.

## Decisions

| Decision | Reason |
| --- | --- |
| **D58** (user, 2026-12-30): fix it now | The review of PR #396 found it |
| **D59** (user, 2026-12-30): the four `accelerator-verify-<platform>` programs are no longer attested. The check knows them by exact name and does not fail on them | They ship inside the plugin and are not release files |
| The one list stays in `tasks/github.py`, renamed `published_files()`, with the runtime archives in its default | The upload owns it already. A public name fits its second reader, and the default no longer gives a partial list |
| Signing keeps its own targets, and a test ties them to the list in both directions | Signing needs "what to sign", which is a different question. Deriving it from file endings would be more fragile |
| The task writes a checksums file and hands its path to the attest step as a step output | See "Why a checksums file" |
| The check runs once per cut, directly between sign and attest | Signatures and the manifest exist only then. A second check before signing adds nothing: signing uses fixed lists, so an extra file is never signed |
| The same task serves all three cuts | The prerelease then runs the very command that `release` runs, and the release-time estimate needs no new allowance |
| Four download steps, one exact name each | `download-artifact` accepts one name for each step and fails if it is absent. A step that calls `gh` would need a token |
| `*:finalise` does not require that the check ran | Runs that already wait for approval use the old workflow with new tasks, and would then break. The workflow test is the guard |
| The check also refuses extra files, although a checksums file made from the list would already keep them out of the attestation | Requirement 3. An unexpected file in this folder is a warning sign that a person should see. The price is the exception for the four programs and the refusals named in "If the Check Refuses" |

### Why a checksums file

| Way | What a mistake does |
| --- | --- |
| Literal paths in the workflow, compared by a test | 135 lines in three places, each still a glob. A file missing at run time is skipped in silence |
| Paths as a step output | One source, but the action treats them as globs and reads the files again after the check |
| **A checksums file as a step output** | One source and no glob. If the check is removed or renamed, the output is empty and the action fails. A file changed after the check no longer matches what was attested |

Each check step has its own `id`, so the second cut in `release` cannot reuse
the first cut's output.

## Desired End State

- For every cut that completes, the attested names and digests equal those of
  the release's files.
- An extra, missing, linked or folder entry stops the job before it attests, and
  the message names every such path.
- The workflow test names the job and step if any of this is weakened.

## What We're NOT Doing

- Caches that other jobs write (PP-1127), the source of `cosign` (PP-1128) and
  the tools' fresh install (PP-1126, done).
- Checking what the listed files contain beyond today's pins and signatures.
- Changing existing attestations, or the local `prerelease` and `release` tasks.
- Checking for extra entries in the debug archives' folder.
- Comparing the files again at upload. `*:finalise` reads them from disk after
  the attest step, and only a token step runs in between, which the rules
  enforce. It verifies the binaries, the archives and the manifest, but not the
  notices file, the debug archives or the `.minisig` files of sub-binaries and
  runtime archives. If one of those changed in that minute, it would be
  published without valid provenance, and `gh attestation verify` would refuse
  it.
- Taking back an attestation when its cut fails later. If `*:finalise` stops,
  for example because `main` moved, the attestation of that cut stays, as today.

## Implementation Approach

Phase 1 adds the list's public name and the task, which nothing calls yet. Phase
2 switches the workflow to it, with its tests and documents. Each phase can
merge alone. No planned code needs a comment.

## Phase 1: The Published List and Its Check

### Changes Required

#### 1. The list

**Files**: `tasks/github.py`, `tests/integration/tasks/test_github.py`, and the
callers in `tests/unit/tasks/test_build.py` and `test_workflows.py`

**First failing test**: `published_files()` with no arguments contains each
runtime archive with its three sidecars. It fails because the name is missing.

Rename `_release_uploads` to `published_files` and make `tree_tokens:
Iterable[str] = TREE_ARTEFACTS` the default. The upload still passes the
manifest's tokens. Remove the sentence about the glob from the comment above the
notices file.

#### 2. The check

**Files**: `tasks/attestation.py` (new), `tests/unit/tasks/test_attestation.py`
(new), `tasks/__init__.py`, `mise.toml`

The tests stage every real published name under `tmp_path`, at its path relative
to the repository root. They replace `StagedRelease.in_checkout` with one that
calls the real method and only moves its paths to that folder. No test reads or
writes the real `dist/release`. Write them in this order, each failing first:

1. The published files and the four programs pass. The checksums file is exactly
   one `<sha256>  <base name>` line for each published file, with two spaces,
   and none for a program. The output line is exactly `subject-checksums=`
   and the path of that file.
2. One extra entry is refused by name: `accelerator-extra`, another name, a
   hidden file, a folder, and a link that points nowhere.
3. A missing binary, signature, manifest, runtime archive or debug archive is
   refused by name.
4. A link, then a folder, in place of a listed file is refused by name. The
   cases include `manifest.json`.
5. A link that has the name of an `accelerator-verify` program is refused. An
   absent program is not. The four names are written out in the test.
6. Two extra entries and one missing file: the message names all three.
7. No runtime archives and a manifest that lists none: the message names the
   archives.
8. All files present, but the manifest lists no runtime archives: refused, and
   the message says so. A manifest that lists only one of the two
   `TREE_ARTEFACTS` names is refused too, and the message names the other.
9. A refusal writes no checksums file and no output.
10. Two cuts in one folder, with the files rewritten between them: the second
    output has the second cut's digests.
11. A file added through `_subbinary_uploads` reaches both the upload and the
    checksums file.
12. The real `in_checkout` has the files of `published_files()`, the four
    programs, written out, and the real staging folder and manifest path.

```python
SUBJECT_CHECKSUMS_OUTPUT = "subject-checksums"


@dataclass(frozen=True, slots=True)
class StagedRelease:
    published: tuple[Path, ...]
    verify_programs: frozenset[Path]
    staging: Path
    manifest: Path

    def require_exactly_the_published_files(self) -> None:
        refusals = [
            *self._unexpected_entries(),
            *self._unusable_published_files(),
            *self._runtime_archives_the_manifest_omits(),
        ]
        if refusals:
            raise UnexpectedReleaseFilesError(
                "refusing to attest this release:\n" + "\n".join(refusals)
            )

    def _unexpected_entries(self) -> list[str]:
        return [
            f"{entry}: the release does not publish it"
            for entry in sorted(self.staging.iterdir())
            if entry not in self.published
            and not (entry in self.verify_programs and _is_regular_file(entry))
        ]


@task
def check_published_files(context: Context) -> None:
    release = StagedRelease.in_checkout()
    release.require_exactly_the_published_files()
    checksums = Path(os.environ["RUNNER_TEMP"]) / "published-files.sha256"
    checksums.write_text(release.checksums())
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"{SUBJECT_CHECKSUMS_OUTPUT}={checksums}\n")
```

`_is_regular_file` uses `lstat`, so it never follows a link. `in_checkout` takes
the list from `github.published_files()` and the programs from
`cli_binary_path("accelerator-verify", platform)` for the four platforms.
`_runtime_archives_the_manifest_omits` expects every `TREE_ARTEFACTS` name in
the manifest's `artifacts`. It reads the manifest only if that is a regular
file, and leaves every other case to the rule about unusable files.

Register it as `attestation:check-published-files`, with no `depends`, like the
sign tasks. First extend `test_mise_task_graph.py` so that this name must
resolve to `tasks.attestation`.

#### 3. Tests that keep the lists together

- **`tests/unit/tasks/test_signing.py`**: record what `sign_staged_binaries`,
  `sign_tree_artifacts` and `emit_manifest` sign. Every signed file and its
  signature is published, and every published `.minisig` or `.sig` was made by
  them.
- **`tests/unit/tasks/test_build.py`**: every binary that the two cross-compiles
  stage is published or is one of the four programs. A binary that would stop a
  release then fails on its pull request. It replaces
  `test_no_fixture_binary_carries_the_attested_prefix`, whose reason goes away.

Both should pass at once, because the lists agree today. Prove that they can
fail: remove one token from each side for a moment, see the test name it, and
restore it.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks`, without a filter, because the renamed
      function's callers and the task graph's test are in other files.
      *2026-12-30: exit 0, 13,803 passed and 1 skipped*
- [x] `mise run test:integration:tasks --filter github`. *2026-12-30: exit 0,
      51 passed*
- [x] `mise run build-system:check`. *2026-12-30: exit 0*
- [x] `mise run` exits 0, if this phase merges alone. *2026-12-30: exit 0 on
      the commit that ticks this*

#### Manual Verification

- [ ] None. Nothing calls the task yet.

---

## Phase 2: The Workflow, Its Test and the Documents

### Changes Required

#### 1. The workflow rules

**Files**: `tests/unit/tasks/release_attestation_rules.py` (new),
`test_release_attestation_rules.py` (new), `test_workflows.py`

**First failing test**: `release_attestation_findings` of the real `main.yml` is
empty. It fails on today's workflow and names all three attest steps and both
downloads. It follows `release_cache_rules.py` from PR #396.

The rules accept one exact shape for the steps that carry the protection:

- Each attest step has only `name`, `uses`, `with` and, if wanted,
  `timeout-minutes`. Its only input is `subject-checksums`, set to the output of
  the step directly before it. The expected expression is built from
  `SUBJECT_CHECKSUMS_OUTPUT`, so the two sides cannot drift apart.
- That step has only `name`, `id`, `run` and, if wanted, `timeout-minutes`, and
  runs exactly `mise run attestation:check-published-files`.
- The sign commands are, in order, `prerelease:sign` in `prerelease`, then
  `release:sign` and `prerelease:sign` in `release`. Each is followed by its own
  check and attest step before the next sign or finalise step. A deleted attest
  step is therefore found too. Another step may stand between sign and check:
  the attested digests are taken after it. The check would see a file that it
  adds or removes, but not a change to what a listed file contains.
- The step directly after attest is the `create-github-app-token` step that
  `test_each_finalise_is_preceded_by_a_fresh_push_token` requires directly
  before finalise. So nothing else runs between attest and finalise.
- No sign, token or finalise step of a cut has an `if` or `continue-on-error`. A
  finalise step with `if: always()` would publish what the check refused.
- Neither the workflow nor the two jobs have `defaults`, which could change how
  the check's command runs. There are none today.
- The download steps have only `name`, `uses` and `with`, and only the inputs
  `name` and `path: dist/release`. Their names are the four platforms of
  `TARGETS`, each once, and equal those that `assemble-runtime` uploads.

A list of what is allowed is harder to weaken than a list of what is forbidden:
an `if`, `continue-on-error`, `env`, `|| true` or second input needs no rule of
its own.

Ordinary changes stay possible without touching the rules: a step's name or id,
a newer commit of an action, a time limit, a new platform in `TARGETS` with its
artifact, and any step outside check to finalise. An `env` on the check or
attest step is refused; a change that needs one also changes the rule, in one
place.

Work in this order. Write the first test and only the rules that it needs to
report the five steps, then edit `main.yml` until it passes. Then add one
changed workflow at a time, see it accepted, and write its rule.

`test_release_attestation_rules.py` then changes a correct workflow in each way
that requirement 6 lists, on each step or job that it names. Every finding must
name the job and the step. More cases: an attest step that takes the other cut's
output, a deleted attest step, a step added between attest and finalise, an `if`
and a `continue-on-error` on a sign, token and finalise step, `defaults` on the
workflow and on each job, a removed sign step, swapped sign commands in
`release`, an `env` on a check and an attest step, and a download with a
`continue-on-error`, another `path` or a platform named twice. One test shows
that a new step name, action commit and `timeout-minutes` give no finding.

Remove `test_every_attest_block_declares_the_same_subjects`,
`test_attest_globs_cover_every_published_asset`, `_subject_paths` and
`_glob_matches`. The rules replace them. Remove
`test_the_attribution_artefact_is_published_and_attested`, because
`test_build.py` already tests it. Keep
`test_every_signing_step_is_attested_before_it_publishes`.

#### 2. The workflow

**File**: `.github/workflows/main.yml`

In each cut, between sign and attest:

```yaml
      - name: Check the published files
        id: published-files
        run: mise run attestation:check-published-files

      - name: Attest binary provenance
        uses: actions/attest-build-provenance@0f67c3f4856b2e3261c31976d6725780e5e4c373
        with:
          subject-checksums: >-
            ${{ steps.published-files.outputs.subject-checksums }}
```

In `release` the names are "Check the stable published files" and "Check the
post-stable published files", with the ids `stable-published-files` and
`post-stable-published-files`.

In both jobs, one step like this for each platform, at the pinned commit in use
today:

```yaml
      - name: Download darwin-arm64 runtime
        uses: actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093 # v4.3.0
        with:
          name: accelerator-runtime-darwin-arm64
          path: dist/release
```

#### 3. The documents

**First failing test**: in `test_registration_docs.py`, replace
`dist/release/accelerator-*` in `_NAMED` with `published_files`, and its
`main.yml` entry in `_RESOLVES` with
`("tasks/github.py", "def published_files")`.

- **`tasks/README.md`**, point 9 of the sub-binary checklist: "**Add** the file
  to `published_files()`" only when the release publishes something that is
  neither the sub-binary, its signature nor its debug archive. The check stops a
  release that holds an unlisted file. Its tag is **[release]**. The checklist
  keeps fourteen points. Correct point 12's reference to point 9.
- **`RELEASING.md`**: the flow becomes prepare, sign, check, attest, finalise.
  Both step tables gain the check. A new section, "If the check of the published
  files refuses", states the table and the undo below. The existing text on
  forward-fixing a preserved draft gains one sentence: upload only files that
  `gh attestation verify` accepts, or abandon the draft.
- **Comments that name the glob**: `tasks/build.py:71` and `:815`,
  `tasks/shared/paths.py:77`, `:82` and `:143`,
  `tasks/shared/vendor/assemble.py:244` and `.gitignore:67`. Shorten them, or
  remove them where nothing is left to say.

Describe the weakness, where a document needs it at all, as "provenance could
name a file that no release contains", and give no steps.

### Success Criteria

#### Automated Verification

- [x] `mise run test:unit:tasks --filter "attestation or workflows"`.
      *2026-12-30: exit 0, 286 passed*
- [x] `mise run test:unit:tasks --filter registration`. *2026-12-30: exit 0,
      96 passed*
- [x] `mise run lint:workflows:check`. *2026-12-30: exit 0*
- [x] No text says that a wildcard selects the attested files. Read each place
      listed above: `tasks/build.py:71` and `tasks/shared/paths.py:143` break
      the phrase across lines, so the search does not find them. As a second
      check, this prints nothing:

      ```bash
      grep -rnEi \
        '(attest|provenance).*glob|glob.*(attest|provenance)|subject-path' \
        tasks tests/unit/tasks/*.py .gitignore RELEASING.md \
        .github/workflows --include='*.py' --include='*.md' \
        --include='*.yml' --include='.gitignore' \
        --exclude='*release_attestation_rules.py'
      ```

- [x] `mise run` exits 0. *2026-12-30: exit 0*

#### Manual Verification

- [x] In the pull request's diff, the three check and attest pairs differ only
      in step name and id.

---

## If the Check Refuses

The check runs before `*:finalise`, the first step that commits, tags, pushes or
creates a release. So the cut that it refuses leaves nothing behind.

| Where | What users have | What to do |
| --- | --- | --- |
| Prerelease | The previous prerelease. No commit, tag, draft or attestation. This run's stable release cannot start | Correct the cause and merge. That push cuts the same version. Approve no waiting run until the cause is known: older runs do not depend on this job, and those with the old workflow have no check |
| Stable release | The previous stable release. No commit, tag, draft or attestation. The post-stable cut and the docs deployment are skipped | Correct the cause and merge, and wait until that push's prerelease has succeeded. Then approve that newer run. See below before you re-run the old one |
| Prerelease after a stable release | The new stable release, complete. No commit, tag, draft or attestation for the prerelease | **Do not re-run the job**: the stable tag exists. Correct the cause and merge. That push cuts the prerelease. Approve no waiting run before it has succeeded: until then `main` holds the released version, and a stable job would build that version again and fail. The docs site waits for the next stable release, because nothing else deploys it |

- **Re-running a refused stable job is safe only under two conditions.** No
  other stable release was published since the refusal, and the newest `main`
  has cut a prerelease successfully. A re-run finalises whatever version `main`
  holds then, and does not ask for approval again. After another stable release
  it would publish the next minor version, which nobody approved. Use "Re-run
  failed jobs", never "Re-run all jobs", which also cuts a prerelease.
- **If the attest step itself fails**, nothing was published either, but an
  attestation may already exist. It does no harm. After a passing fault of
  GitHub's service there is nothing to merge: re-run the failed prerelease job,
  or a stable job under the two conditions above. Never re-run after the stable
  tag exists.
- **A re-run takes only some corrections.** It pulls the newest tasks after
  prepare has loaded those of the run's commit. So it takes a correction to the
  list, the check or signing, but not one to the build or to `main.yml`. It also
  downloads the same runtime artifacts again. All of these need a new run.
- **One harmless refusal is possible.** If a change to the set of published
  files merges after a run's commit and before its job pulls, prepare stages the
  old set and the check expects the new one. The message names the file. For a
  prerelease, the next push succeeds. For a stable release, no re-run helps:
  approve a run that started after that change. Most additions already stop such
  a run today, at the sign step.
- **Never make a refusal go away by adding the named file to an exception.**
  Find out first what put it there.

### Undoing the change

Restore only `main.yml`, its workflow tests and the text about it. **Keep the
task.** Runs that wait for approval keep the new workflow but pull the newest
tasks. If the task were gone, their check step would fail:

- before the stable cut publishes, nothing is published
- if the removal merges between the two cuts, the stable release is complete and
  only its following prerelease is missing.

Neither leaves a half-published release, but keeping the task avoids both.
Remove the task later, when no run with the new workflow is waiting.

### Runs that already wait for approval

On 2026-12-30, 36 `main` runs were waiting for a stable-release approval. Each
keeps its old workflow, so a release approved from one of them still downloads
by pattern and attests by wildcard. It works, because the old task names stay.
To get this change in a stable release, approve a run that started after the
merge. GitHub ends a wait for approval after 30 days, so the last old run is
gone 30 days after the merge.

## Testing Strategy

### The two steps in `release` that no prerelease runs

No release is started to prove them. The evidence before a stable release is:

1. The rules require all three cuts to have the same exact shape, so the
   prerelease's real run exercises the same task, action and input.
2. Only the step id differs. The rules require each attest step to use the id of
   the check directly before it, and `actionlint` refuses an unknown id.
3. The two-cut unit test proves that the second cut in one folder gets its own
   digests.
4. If something else is wrong, the step fails before its cut publishes.

This is strong evidence, not a real run. The first stable release and the
prerelease after it are read with the commands below.

### Proof with the first prerelease

These commands only read. Run them outside the repository, in an empty folder.

```bash
R=atomicinnovation/accelerator
PR=<number of this pull request>

gh pr view "$PR" -R "$R" --json mergedAt,mergeCommit
gh run list -R "$R" --workflow main.yml --branch main --event push \
  --limit 20 --json databaseId,headSha,createdAt,status
```

Take the oldest run, from the merge commit on, whose prerelease job succeeded:

```bash
RUN=<run id>
gh run view "$RUN" -R "$R" --json jobs --jq '.jobs[]
  | select(.name == "Create prerelease") | .conclusion, (.steps[]
  | select(.name | test("Check the|Attest|Finalise"))
  | "\(.name) \(.conclusion) \(.startedAt) \(.completedAt)")'
gh release list -R "$R" --limit 10 --json tagName,publishedAt
```

Take the tag whose `publishedAt` lies between the two times of "Finalise
prerelease". The lock lets only one release job run at a time, so there is one:

```bash
TAG=<tag>
gh api "repos/$R/releases/tags/$TAG" > release.json
DIGEST=$(jq -r '.assets[] | select(.name == "manifest.json").digest' \
  release.json)
gh api "repos/$R/attestations/$DIGEST" > attestations.json
jq '.attestations | length' attestations.json
jq -r '.attestations[0].bundle.dsseEnvelope.payload' attestations.json \
  | base64 -d > statement.json
jq -r '.predicate.runDetails.metadata.invocationId' statement.json
jq -r '.subject[] | "\(.digest.sha256) \(.name)"' statement.json \
  | sort > attested
jq -r '.assets[] | "\(.digest | ltrimstr("sha256:")) \(.name)"' \
  release.json | sort > released
wc -l attested released
diff attested released && echo equal
```

It is proved when there is one attestation, its address contains `$RUN`, both
counts are equal (135 today) and the last line is `equal`. Record the run id and
both counts in the work item. The same steps on `v1.24.0-pre.139` print the four
`accelerator-verify` programs as the only difference, so they do detect one.

If the job was stopped by the check, follow "If the Check Refuses" and tell the
user. Nobody starts, re-runs, approves or cancels a run for this proof.

## Performance Considerations

The task hashes the files once, and the attest action no longer does. The four
artifacts together took 13 seconds to download in run 52694712179. Four steps
one after another may take a little longer, in a job of about half an hour.

## Migration Notes

None for users. `gh attestation verify` works as before for every release file.
It no longer succeeds for the `accelerator-verify` programs of new releases.

## Open Decision for the User

**What should happen to the 36 waiting runs?** Recommendation: approve stable
releases only from a run that started after this merge, and reject the older
ones soon after it, because they would release without the check. This plan does
not depend on the answer.

## References

- Work item:
  `meta/work/PP-1135-attest-only-the-files-that-a-release-publishes.md`
- Its review:
  `meta/reviews/work/PP-1135-attest-only-the-files-that-a-release-publishes-review-1.md`
- This plan's review:
  `meta/reviews/plans/2026-12-30-PP-1135-attest-only-the-files-that-a-release-publishes-review-1.md`
- The pattern for workflow rules: `tests/unit/tasks/release_cache_rules.py`
- The attest action at the pinned commit:
  <https://github.com/actions/attest/blob/a1948c3f048ba23858d222213b7c278aabede763/src/subject.ts>

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: One public list of published files, complete by default

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a second list for the attestation, tied to the upload's by a test
  - keep the runtime archives out of the default, as the upload had it
- **Why**: the upload already owns the list, and a second reader that forgets
  an argument must not get a partial one.
- **Cost**: the upload has to pass what the signed manifest lists, so that a
  release without runtime archives still works.
- **Enforced at**: `tasks/github.py` — `def published_files(`
- **Pinned by**:
  `tests/integration/tasks/test_github.py::TestBuilderSeams::test_published_files_hold_each_runtime_archive_with_its_sidecars`

### D2: Hand the attest step a checksums file, not paths

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - literal paths in the workflow, compared by a test
  - paths as a step output
- **Why**: the attest action treats each path as a glob and reads the files
  again. A checksums file has no glob and fixes the digests when the files are
  checked. The output is written last, so a check that stops hands over nothing.
- **Cost**: the release files are read once in our own code.
- **Enforced at**:
  - `tasks/attestation.py` — `SUBJECT_CHECKSUMS_OUTPUT = "subject-checksums"`
  - `tasks/attestation.py` — `def checksums(self) -> str:`
- **Pinned by**:
  - `tests/unit/tasks/test_attestation.py::test_the_checksums_file_has_one_line_for_each_published_file`
  - `tests/unit/tasks/test_attestation.py::test_a_second_cut_in_the_same_folder_gets_its_own_digests`

### D3: Refuse an extra entry, though it would not be attested

- **Decided in**: plan
- **Status**: active
- **Alternatives**: ignore it, because the checksums come from the list alone
- **Why**: an unexpected file in the release folder is a warning sign that a
  person should see before anything is published.
- **Cost**: the four `accelerator-verify` programs need an exception, and a
  change to the published set can refuse a run that started before it.
- **Enforced at**: `tasks/attestation.py` —
  `def _unexpected_entries(self) -> list[str]:`
- **Pinned by**: `tests/unit/tasks/test_attestation.py::test_an_unexpected_entry_is_refused_by_name`

### D4: Know the four verify programs by exact name, and do not attest them

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - attest them, as today
  - know them by a pattern
- **Why**: they ship inside the plugin and no release contains them. A pattern
  would let other files through. A link under one of the names is refused.
- **Cost**: `gh attestation verify` no longer succeeds for these programs.
- **Enforced at**: `tasks/attestation.py` —
  `cli_binary_path("accelerator-verify", platform)`
- **Pinned by**:
  - `tests/unit/tasks/test_attestation.py::test_a_verify_program_is_not_attested`
  - `tests/unit/tasks/test_attestation.py::test_a_link_with_the_name_of_a_verify_program_is_refused`

### D5: Require the signed manifest to list every runtime archive

- **Decided in**: plan
- **Status**: active
- **Alternatives**: trust the manifest, and expect only the archives it lists
- **Why**: the upload leaves out what the manifest does not list, so archives
  would be attested that no release contains.
- **Cost**: a release cut without runtime archives can never pass this check.
- **Enforced at**: `tasks/attestation.py` —
  `def _runtime_archives_the_manifest_omits(self) -> list[str]:`
- **Pinned by**: `tests/unit/tasks/test_attestation.py::test_a_manifest_that_omits_one_runtime_is_refused_by_its_name`

### D6: Signing keeps its own lists, tied to the published list by a test

- **Decided in**: plan
- **Status**: active
- **Alternatives**: derive what to sign from the published list's file endings
- **Why**: what to sign is a different question from what to publish, and file
  endings are a fragile answer to it.
- **Cost**: two lists, which only a test keeps together.
- **Enforced at**: `tests/unit/tasks/test_signing.py` —
  `class TestSigningAndPublishing:`
- **Pinned by**:
  - `tests/unit/tasks/test_signing.py::TestSigningAndPublishing::test_every_signed_file_and_its_signature_is_published`
  - `tests/unit/tasks/test_signing.py::TestSigningAndPublishing::test_every_published_signature_is_made_by_the_signing_tasks`

### D7: Download each runtime artifact in a step of its own, by exact name

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - one step with a pattern, as before
  - one step that calls `gh` for all four names
- **Why**: the download action takes one exact name for each step and fails if
  that artifact is absent. A step that calls `gh` would need a token.
- **Cost**: four steps in each release job, which run one after another.
- **Enforced at**: `tests/unit/tasks/release_attestation_rules.py` —
  `DOWNLOAD_INPUTS = frozenset({"name", "path"})`
- **Pinned by**: `tests/unit/tasks/test_workflows.py::test_the_release_jobs_attest_only_what_the_check_hands_over`

### D8: The workflow rules list what a step may have, not what it may not

- **Decided in**: plan
- **Status**: active
- **Alternatives**: a rule for each known weakening, such as an `if`
- **Why**: a list of what is allowed also stops a weakening that nobody thought
  of. Names, ids, action commits and time limits stay free.
- **Cost**: a harmless new key or input, such as an `env`, needs a change to the
  rules.
- **Enforced at**: `tests/unit/tasks/release_attestation_rules.py` —
  `CHECK_KEYS = frozenset({"name", "id", "run", "timeout-minutes"})`
- **Pinned by**:
  - `tests/unit/tasks/test_release_attestation_rules.py::test_a_key_that_a_check_may_not_have_is_found`
  - `tests/unit/tasks/test_release_attestation_rules.py::test_ordinary_changes_to_check_and_attest_give_no_finding`

### D9: Check once for each cut, and let the workflow rules hold the order

- **Decided in**: plan
- **Status**: active
- **Alternatives**:
  - a second check before the sign step
  - a finalise task that refuses to run without the check
- **Why**: the signatures and the manifest exist only after signing. Runs that
  wait for approval use their old workflow with the newest tasks, so a finalise
  task that needs the check would stop them.
- **Cost**: only a test on the workflow holds the order from sign to finalise.
- **Enforced at**: `tests/unit/tasks/release_attestation_rules.py` —
  `def _cut_findings(cut: Sequence[Step]) -> Iterator[str]:`
- **Pinned by**:
  - `tests/unit/tasks/test_release_attestation_rules.py::test_a_cut_without_an_attest_step_is_found`
  - `tests/unit/tasks/test_release_attestation_rules.py::test_a_step_of_a_cut_that_ignores_a_refusal_is_found`

### D10: Hold the finalise commands, and attesting itself, to the release jobs

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: hold only the steps between sign and finalise
- **Why**: a finalise step that does more, runs twice or runs after a refusal
  could publish what the check did not see. An attest step in another job, or
  in another workflow, could bring the wildcard back unnoticed.
- **Cost**: a job that needs to attest something else must first change the
  rules. So must any step of a release job whose command contains "finalise".
- **Enforced at**:
  - `tests/unit/tasks/release_attestation_rules.py` — `FINALISE_COMMANDS = {`
  - `tests/unit/tasks/release_attestation_rules.py` —
    `def attesting_elsewhere_findings(`
- **Pinned by**:
  - `tests/unit/tasks/test_release_attestation_rules.py::test_a_second_finalise_step_under_another_name_is_found`
  - `tests/unit/tasks/test_release_attestation_rules.py::test_attesting_in_another_job_is_found`
