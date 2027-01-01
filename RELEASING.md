# Releasing

This document covers the CI release pipeline for maintainers. For day-to-day
development, see [README](README.md).

## Pipeline shape

Every push to `main` triggers three jobs in `.github/workflows/main.yml`:

```
test  →  prerelease  →  release  (requires `release` Environment approval)
```

- **test** — runs the full test suite (`mise run test`)
- **prerelease** — bumps the pre-release counter, cross-compiles four-platform
  binaries, attests their provenance, and publishes a `*-pre.N` GitHub Release
- **release** — gated by the `release` GitHub Environment (manual approval);
  promotes to a stable `X.Y.Z` release, then immediately cuts the next
  `X.(Y+1).0-pre.0`

## Release flow

Each job follows a **prepare → sign → check → attest → finalise** structure. The
signing step is scoped so `ACCELERATOR_RELEASE_SECRET_KEY` is in the environment
only there — never during the `cargo zigbuild` compile, which runs untrusted
transitive build scripts. `attestation:check-published-files` then compares the
staged files with `published_files()` in `tasks/github.py`, the list that the
upload uses, and writes their checksums. The
`actions/attest-build-provenance@v2` step attests exactly the names and digests
in that file. So the CI jobs call `prerelease:prepare`, `prerelease:sign` and
the check, let the workflow attest, then call `prerelease:finalise` (and the
`release:*` equivalents).

The local-dev convenience tasks (`mise run prerelease`, `mise run release`)
skip attestation and **must never run in CI**. A `_refuse_under_ci` guard at
the top of each wrapper in `tasks/release.py` raises `RuntimeError` if
`GITHUB_ACTIONS` or `CI` is set.

### Prerelease job

| Workflow step               | mise task                           | Python function                           |
|-----------------------------|-------------------------------------|-------------------------------------------|
| `Prepare prerelease`        | `prerelease:prepare`                | `tasks.release.prerelease_prepare`        |
| `Sign prerelease`           | `prerelease:sign`                   | `tasks.release.prerelease_sign`           |
| `Check the published files` | `attestation:check-published-files` | `tasks.attestation.check_published_files` |
| `Attest binary provenance`  | (workflow action)                   | `actions/attest-build-provenance@v2`      |
| `Finalise prerelease`       | `prerelease:finalise`               | `tasks.release.prerelease_finalise`       |

`prerelease_prepare` steps:
1. Configures git identity and pulls `main`
2. Bumps the pre-release counter (`1.2.3-pre.N` → `1.2.3-pre.N+1`)
3. Writes the new version to `Cargo.toml` and `plugin.json`
4. Updates `.claude-plugin/marketplace-prerelease.json` to the new version tag
5. Cross-compiles the cli release binaries, the visualiser server included, in
   one `cargo zigbuild` per triple; scans each for the test-loopback marker before staging
   it, printing the staged name of each one that passes; proves on each triple
   that the scan sees the marker in a canary cross-compiled with
   test-loopback; asserts each staged launcher embeds the release version and
   the HEAD commit; asserts each staged launcher embeds, and the host
   launcher's `version` report carries, a build timestamp between HEAD's
   commit time and the check, each bound widened by five minutes for clock
   skew; then archives debug symbols

`prerelease_sign` (the only step holding the secret):
6. Signs the launcher (and every dispatched sub-binary) into detached `.minisig`
7. Emits and signs `manifest.json` → `manifest.minisig` under one materialised
   key; fails closed if the secret is absent

`check_published_files`, before anything is attested or published:
8. Refuses an unlisted entry in `dist/release/`, a listed file that is missing
   or not a regular file, and a manifest that omits a runtime archive

`prerelease_finalise` steps (shared `_publish` helper in `tasks/release.py`):
9. Asserts no build artifact or secret leaked outside `dist/release/`
10. Commits the version bump, tags `v{version}`, pushes
11. Creates a draft GitHub release (`tasks/github.py → create_release`)
12. Uploads every release asset with one `gh release upload`, until the draft
    holds each file with its local size and, where GitHub gives one, its digest
    (`tasks/shared/draft_upload.py`)
13. Downloads and re-verifies the signed files, six checks at a time, and
    publishes once when all have passed (`upload_and_verify_release`)

### Release job (stable)

| Workflow step                           | mise task                           | Python function                           |
|-----------------------------------------|-------------------------------------|-------------------------------------------|
| `Prepare stable release`                | `release:prepare`                   | `tasks.release.release_prepare`           |
| `Sign stable release`                   | `release:sign`                      | `tasks.release.release_sign`              |
| `Check the stable published files`      | `attestation:check-published-files` | `tasks.attestation.check_published_files` |
| `Attest stable binary provenance`       | (workflow action)                   | `actions/attest-build-provenance@v2`      |
| `Finalise stable release`               | `release:finalise`                  | `tasks.release.release_finalise`          |
| `Prepare post-stable prerelease`        | `prerelease:prepare`                | `tasks.release.prerelease_prepare`        |
| `Sign post-stable prerelease`           | `prerelease:sign`                   | `tasks.release.prerelease_sign`           |
| `Check the post-stable published files` | `attestation:check-published-files` | `tasks.attestation.check_published_files` |
| `Attest post-stable binary provenance`  | (workflow action)                   | `actions/attest-build-provenance@v2`      |
| `Finalise post-stable prerelease`       | `prerelease:finalise`               | `tasks.release.prerelease_finalise`       |

`release_prepare` additionally:
- Promotes the version (`1.2.3-pre.N` → `1.2.3`)
- Updates `.claude-plugin/marketplace.json`
- Marks the `Unreleased` CHANGELOG section with the version (`tasks/changelog.py`)

After the stable release publishes, the job reuses `prerelease_prepare` /
`prerelease_finalise` to cut `1.(Y+1).0-pre.0` immediately.

### If a prepare-time check refuses

Three prepare-time checks first run on a release job, not on a pull
request: the cross-compiled canary scan, the host launcher's build stamp
and the staged launchers' build stamps. The marker scan of each release
binary first runs there too, and a refusal from it is handled differently.
Each fails closed. A refusal of the main-push `prerelease:prepare` blocks
every prerelease and, through `needs`, every stable release, until a change
merges.

A refusal that begins with a staged file name and says the artifact contains
a `TEST_LOOPBACK_MARKER` is different: do not re-run the job, and never remove
the scan. The binary holds the marker's bytes. What to look for depends on
whether the binary's own `Cargo.toml` declares the `test-loopback` feature:

- If it does, the release build most likely enabled the feature. Look for what
  enabled `test-loopback` and for what turned `debug-assertions` on in that
  build. It takes both: with the feature alone, the build stops with a
  `compile_error!`.
- If it does not, as for the visualiser server, the marker's text has reached
  the binary another way. Search its sources and dependencies for
  `TEST_LOOPBACK_MARKER`.

To unblock releases while you look, revert the merge that brought the marker
in.

For any of the three checks, re-run the refusing job once, unless it was the
post-stable prerelease (below): a transient fault, such as a runner clock that
has drifted more than five minutes, clears. If the refusal recurs, merge a
change that removes only the refusing check, then push to `main`:

- "the test-loopback scan does not see the marker": remove the
  `_prove_scan_sees_cross_compiled_canary(context, triple)` call in
  `cli_cross_compile` (`tasks/build.py`).
- "reports the build time", "version exited", "did not report" or
  "reported no built line": remove the
  `build.assert_host_launcher_carries_build_stamp(window)` call in
  `_verify_launcher_build_stamps` (`tasks/release.py`).
- "embeds no build time": remove the
  `build.assert_staged_launchers_carry_build_stamp(window)` call in
  `_verify_launcher_build_stamps`.

Leave `build.assert_staged_launchers_built_from`, the version and commit
check both prepare tasks call before `_verify_launcher_build_stamps`, and
`_assert_no_test_loopback`, the scan of every unarchived binary a release
attaches, the visualiser servers included. Removing a build-stamp check
leaves that stamp unchecked anywhere, since no pull-request lane builds a
release-profile launcher. Removing the canary scan leaves those binaries
scanned, but the scan is then proven only on the host link path, by
`test:integration:release-guard`. Restore the check once its cause is fixed.

If the post-stable `prerelease:prepare` refuses, the stable release stands.
Do not re-run the release job: it would restart at `release:prepare` against
a final version whose tag exists. If one of the three checks refused and the
refusal was transient, the next push to `main` cuts the same prerelease. If it
recurs, remove the refusing check as above before any prerelease can be cut.
If the marker scan refused, keep the scan and follow its paragraph above.
`build-docs` and the Pages deploy need the release job, so they were skipped.
Nothing else deploys the documentation, so the site keeps the previous version
until the next stable release.

### If the check of the published files refuses

The check runs before the first step that commits, tags, pushes or creates a
release, so the cut that it refuses leaves nothing behind. Its message names
every path. Find out what put a file there before you change anything, and never
make a refusal go away by adding the file to an exception.

| Refused cut | What users have | What to do |
|-------------|-----------------|------------|
| Prerelease | The previous prerelease. This run's stable release cannot start | Correct the cause and merge. That push cuts the same version. Approve no waiting run until the cause is known: older runs do not depend on this job |
| Stable release | The previous stable release. The post-stable prerelease and the docs deployment are skipped | Correct the cause and merge, and wait until that push's prerelease has succeeded. Then approve that newer run |
| Post-stable prerelease | The new stable release, complete | Do not re-run the job: the stable tag exists. Correct the cause and merge. That push cuts the prerelease. Approve no waiting run before it has succeeded. The documentation site keeps the previous version until the next stable release, because nothing else deploys it |

- **Re-run a refused stable job only if** no other stable release was published
  since the refusal, and the newest `main` has cut a prerelease successfully. A
  re-run releases whatever version `main` holds then, without a new approval.
  Use "Re-run failed jobs", never "Re-run all jobs", which also cuts a
  prerelease.
- **A re-run takes only some corrections.** It takes one to the list, the check
  or signing, because those steps run the newest `main`'s tasks. It takes none
  to the build or to `main.yml`, and it downloads the same runtime artifacts
  again. Those need a new run.
- **One refusal is harmless.** If a change to the published set merges after a
  run's commit and before its job pulls, the job stages the old set and the
  check expects the new one. The next push cuts the prerelease. For a stable
  release, approve a run that started after that change. A sub-binary retired
  during the stable cut has the same effect on the post-stable check, which
  then names the files that the stable cut left behind.
- **If the attest step itself fails**, nothing was published, but an attestation
  may exist. It does no harm. After a passing fault of GitHub's service, re-run
  the failed prerelease job, or a stable job under the conditions above. Never
  re-run once the stable tag exists.

To undo the check, restore the attest and download steps in `main.yml`, their
workflow tests and this text, but keep the `attestation:check-published-files`
task. Runs that wait for approval keep their own workflow and run the newest
tasks, so their check step would fail without it. Remove the task when no such
run is waiting.

A run that was already waiting when the check was introduced keeps its workflow,
which has no check. To release with the check, approve a newer run.

## Release signing key lifecycle

Every distributed binary — the `accelerator` launcher (fetched by the bootstrap)
and every manifest-listed sub-binary (fetched by the launcher) — is signed with
minisign. The launcher and bootstrap embed the committed public key
(`keys/accelerator-release.pub`) at build time and refuse anything it does not
verify. The matching secret must never be committed (`/keys/*.sec` is
gitignored).

**The currently-committed public key is of unknown secret provenance** and must
be treated as untrusted. Before any real (non-empty) sub-binary ships, an admin
must generate a fresh `-W` keypair whose secret has never left their control and
replace the committed public half.

### Generating and provisioning the keypair

```bash
mise run keys:generate            # writes keys/accelerator-release.{pub,sec}
gh secret set ACCELERATOR_RELEASE_SECRET_KEY < keys/accelerator-release.sec
```

`keys:generate` runs `minisign -G -W -f` non-interactively and never prints the
secret; provision it straight from the written `.sec` (piped, never echoed) so
it never lands in scrollback or shell history. Delete the local `.sec` once the
GitHub secret is set.

The `ACCELERATOR_RELEASE_SECRET_KEY` secret is materialised to a mode-`0600`
temp file only inside the dedicated signing step (`*:sign`), never during
compilation.

### Strict rollout sequence

The order is load-bearing — a launcher only trusts the key it was built with:

1. Commit the new `keys/accelerator-release.pub`. `cli/launcher/build.rs`
   re-embeds it, so a launcher built from that HEAD trusts the new key.
2. Cut and distribute the launcher built from that HEAD.
3. Only then sign any release with the matching secret.

Signing a release before a launcher that embeds the new public key exists in the
field would produce assets no deployed launcher can verify.

### Signing authority is push-to-`main`

The `prerelease` job runs unapproved on every push and cannot carry the
approval-gated `release` environment (that would hold the release concurrency
lock through the whole approval wait and deadlock later prereleases). So
`ACCELERATOR_RELEASE_SECRET_KEY` is a **repository/org secret** readable by the
`prerelease` job, and **any merge to `main` is signed by the production key and
published as a launcher-trusted prerelease with no release-time human gate**.

This is bounded by version-pinning — a launcher trusts only its own release's
manifest — but it means **required PR review + branch protection on `main` is
the control equivalent to signing authority**. `main` must enforce required
review before merge; that gate, not a release-time approval, is what stands
between an untrusted change and a signed prerelease. The stable-release path
keeps its separate `approve-release` human gate.

### Compromise detection and response

- **Access** — only the release admin and the `ACCELERATOR_RELEASE_SECRET_KEY`
  GitHub secret (readable by the release jobs) hold the secret. It is never
  written to disk outside the ephemeral signing step.
- **Detection** — an unexpected release, a signature that verifies under a key
  that was never provisioned, or a maintainer report of an unrecognised
  published asset.
- **Response** — rotate on compromise only, by embedding a new public key in the
  next launcher release (steps 1–3 above). Because launchers are version-pinned
  (each trusts only its own release's manifest), the blast radius is bounded to
  versions cut with the compromised secret. The launcher's verify-any-of keyring
  (`keys.rs`) leaves headroom to embed both the old and new keys for an overlap
  window if a staged rotation is ever needed.

## Vendored-runtime trust anchors

The design tooling vendors its Playwright driver and a headless Chromium. The
release pipeline assembles both in CI from upstream inputs it verifies against
their publishers' own signatures, then publishes the archives under the project's
release key. The committed anchors below make that verification meaningful; a
guard refuses any that still holds a placeholder value:

| Anchor | File | What it pins |
|--------|------|--------------|
| Assembled digests | `pins.toml` `[assembled_sha256.*]` | The reviewed sha256 of each artifact's archive per platform — the release gate signs only bytes matching these, and the launcher embeds them as its expected `(artifact, platform) → digest` map |
| Chromium pin | `pins.toml` `[chromium]` | The revision (cross-checked against the pinned `playwright-core`'s `browsers.json`) and the reviewed byte sha256 per platform of the CDN-served archive |
| Node pin | `pins.toml` `[node]` | The Node version the driver pairs with |
| Node keyring | `keys/nodejs-release.asc` | The Node release team's GPG keys, used to verify Node's `SHASUMS256.txt` |
| npm signing key | `keys/npm-registry.pem` | The npm registry's ECDSA-P256 public key, used to verify the `playwright-core` packument signature |

The guard fails the assembly job — and so any release — if any anchor is a
placeholder, listing every one:

```bash
mise run vendor:check-trust-anchors
```

### Refreshing the anchors

Do this on initial setup and whenever the pinned Playwright version bumps (which
can change the Chromium revision and the Node versions it accepts). The
publisher keys change only when their publishers rotate them.

1. **Provision the publisher keys**, verifying each is genuine out-of-band before
   committing it — a key fetched over the same channel it is meant to authenticate
   proves nothing.
   - `keys/nodejs-release.asc`: the Node release signing keys, cross-checked
     against the fingerprints Node publishes in its release documentation.
   - `keys/npm-registry.pem`: the registry's current signing key from
     `https://registry.npmjs.org/-/npm/v1/keys`, in PEM form.
2. **Set the Chromium and Node pins.** The Chromium revision comes from the
   pinned `playwright-core`'s `browsers.json`; the fetch and the assembly both
   cross-check `pins.toml`'s value against it, so a mismatch fails loudly. The
   per-platform Chromium sha256 is the byte digest the verification step in
   `tasks/shared/vendor/chromium.py` expects. The Node version is the latest
   release of a maintained Node LTS line that `playwright-core`'s `engines`
   range accepts. It need not follow the Node major Playwright's own images use;
   when you hold it on an older line, say why in the PR.
3. **Assemble once locally to obtain the digests.** Start without the folders
   `dist/vendor-inputs` and `dist/release`: move them away if they exist, because
   the assembly can take the files of an older version that it finds there. With
   the keys and Chromium/Node pins in place, run the assembly and read the sha256
   of each produced archive under `dist/release/`:

   ```bash
   mise run vendor:verify-upstream-inputs
   mise run vendor:assemble-tree-artifacts
   shasum -a 256 dist/release/accelerator-*-*.tar.gz
   ```

   Copy each digest into the matching `pins.toml` `[assembled_sha256.<artifact>]`
   entry. The assembly is deterministic, so a re-run reproduces the same bytes and
   the release gate confirms it before signing.
4. **Confirm and commit.** `mise run vendor:check-trust-anchors` must now pass.
   Commit `pins.toml` and both key files together; the drift test holds the
   assembled digests, the launcher's compiled-in map and `manifest.example.json`
   in agreement. In the same change, update each bump date whose subject moved
   (see [Bump dates](#bump-dates)): `playwright-core.bumped` when the
   `playwright` version moves, `chromium.bumped` only when `chromium.revision`
   changes, `node.bumped` only when `node.version` changes, and
   `keyring.bumped` only when step 1 replaced or re-verified the keys.

## Vendored-runtime pin guard

Owner: Toby Clemson (@tobyclemson)

The `vendor:guard-pins` task parses the line above to assign the issues it
opens, so it must stay the only line in this file of the form
`Owner: Name (@login)`.

The `runtime-pin-guard` workflow runs the task daily and opens one GitHub
issue per finding, labelled `runtime-pin-guard` and assigned to the owner.

### Limits

| Subject | Bump date | Maximum age |
|---------|-----------|-------------|
| `playwright-core` | `playwright-core.bumped` | 90 days |
| Node | `node.bumped` | 90 days |
| Chromium | `chromium.bumped` | 90 days |
| Node keyring | `keyring.bumped` | 365 days |

A subject breaches its limit once its age exceeds the maximum. Separately, any
primary or signing key in `keys/nodejs-release.asc` within the 60-day
key-expiry warning window, or already expired, is a finding.

### Bump dates

Each pin and the keyring carries a bump date in `pins.toml`
(`playwright-core.bumped`, `chromium.bumped`, `node.bumped`,
`keyring.bumped`), written as a TOML local date such as `2026-10-09`. The
guard measures age from these dates, never from VCS history. Update a bump
date in the same change that moves its own subject or refreshes the keyring
(including re-verifying the keyring and finding it unchanged), and never
otherwise: a Playwright bump that keeps the Chromium revision leaves
`chromium.bumped` alone.

### Acting on an issue

- **Pin age.** Bump the pin under
  [Refreshing the anchors](#refreshing-the-anchors), the only remedy, and
  close the issue once the bump merges.
- **Keyring age.** Re-verify or replace the keys out of band, then update
  `keyring.bumped`.
- **Key expiry.** Fetch the extended key from `nodejs/release-keys`, verify it
  out of band, replace `keys/nodejs-release.asc`, and update `keyring.bumped`.
  A refresh cannot clear a signing subkey that expired beside its
  replacement, or the key of a releaser who no longer signs releases; close
  such an issue as not planned, with a comment saying why.
- **Guard tripped.** The run found more than 10 new findings, so it opened
  none of them and failed. Read the listed findings, or run the task
  locally with `--maximum-new-issues` above the count to print their drafts,
  and look for a matcher defect first. If they
  are genuine, dispatch the workflow with `maximum-new-issues` above the
  count, then close the tripped issue. A changed set opens a fresh tripped
  issue, so close any it supersedes.

Advisory and feed-failure issues are covered under [Feeds](#feeds).

### Feeds

Each advisory check reads only its own feeds, so a failing feed skips only the
checks that depend on it. Every other check, the age and expiry checks
included, still runs and opens its issues, and the run then fails.

| Feed | Covers | Check |
|------|--------|-------|
| OSV (`api.osv.dev`) | npm `playwright` and `playwright-core` advisories | `playwright-core-advisories` |
| Node security working group `vuln/core` | Node core advisories | `node-advisories` |
| npm registry (`registry.npmjs.org`) | the browser version the pinned `playwright-core` declares | `chromium-advisories` |
| CISA Known Exploited Vulnerabilities (KEV) | exploited Chromium CVEs | `chromium-advisories` |
| OSV (`api.osv.dev`) | fixed Chromium versions for those CVEs | `chromium-advisories` |

A `vuln/core` entry applies only when its `affectedEnvironments` include
`all`, `darwin` or `linux`, the platforms the runtime ships for. Its
`vulnerable` and `patched` ranges are read in the npm syntax the feed uses
today: `||`, space-separated comparators, `N.x` and `N.M.x`, `^X.Y.Z`, and
bare or operator-prefixed versions. Any other syntax, or a feed in which no
entry names a supported environment, is a feed failure rather than a silent
miss, so a change to the feed's format surfaces as an issue.

The Chromium check reads the pinned `playwright-core` tarball from the npm
registry, checks its sha512 against the registry's `integrity`, and takes the
`browserVersion` of the `chromium-headless-shell` build at `chromium.revision`
from its `browsers.json`. A release that declares no build at that revision
aborts the run before any issue opens. The guard ships nothing, so it does
not verify the registry signature or provenance; the release lane does.

A KEV entry is a Chromium component when its vendor is `Google` and its
product starts with `Chromium` or `Chrome`, or is `Skia` or `Dawn`; any other
Google product, such as `Pixel`, is ignored. A KEV feed with no Chromium
component at all is a feed failure, so a renamed vendor or product surfaces.

For each such CVE, OSV's `unresolved_ranges` give the fixed versions. Only
four-part versions are read: the same record lists Apple, WebKitGTK and other
products' fixes without saying which is which. Among those, the guard takes
the lowest major at or above the browser's, and holds the browser against the
highest fix in that major, so a browser between two fixed majors is not taken
as covered by the older one, and one platform's earlier fix does not cover
another's later one. Edge's builds sit below Chrome's in the same major, so
the highest fix is Chrome's. The pin is affected when that fix is strictly
higher than the browser version.

A CVE for which OSV holds no record, or whose record names no four-part fix,
cannot be assessed. It opens an issue saying so, keyed like any advisory on
the CVE, so a fix OSV publishes later adds nothing new.

Blind spots:

- an advisory filed only outside OSV, such as on the Playwright repository
  without a GitHub advisory, is missed;
- a Node advisory missing from `vuln/core`, or listed against an environment
  name the guard does not know, is missed;
- a Chromium CVE that is not known to be exploited, and so absent from KEV,
  is missed;
- while OSV lags a fresh KEV entry, its record may be missing; the CVE then
  opens an issue to assess by hand rather than being matched;
- `unresolved_ranges` sits outside OSV's core schema and names no product, so
  a fixed version shaped like Chrome's but belonging to another product is
  read as Chrome's;
- no guard issue is ever closed automatically;
- bump dates are kept in step by hand, and nothing enforces it; forgetting to
  move one errs safe, reporting the pin as older than it is.

A request is retried at most twice, after a transport error, a 5xx or a 429,
waiting 2 s then 8 s, or the server's `Retry-After` capped at 30 s. Each
step of an attempt (connecting, sending, awaiting the response, each read) is
limited to 20 s, and a body still arriving 20 s after the attempt began is
abandoned when its next chunk lands. A feed unreachable three times running is
skipped for the rest of the run, and no request starts more than 10 minutes
into the run; a skipped request counts as a feed failure.

Act on each advisory and feed issue as follows:

- **Advisory.** Bump the pin past the named fix, and close the issue as
  completed once the bump merges. If no fixed version exists yet, leave the
  issue open, mitigate where possible, and bump once a fix ships. To accept
  the risk instead, close it as not planned, with a comment recording why;
  that silences the advisory for every later version of the pin.
- **Chromium CVE to assess.** Check the Chrome release notes for the CVE's
  fix. Bump the pin if the vendored browser version is below it, then close
  the issue as completed once the bump merges. If it is not affected, close
  the issue as not planned, with a comment recording why; that silences the
  CVE for every later version of the pin.
- **Feed failure.** Request the failed URLs from outside GitHub Actions, and
  close the issue once the feed is healthy, since a later failure opens a
  fresh one. A feed-failure issue is keyed on its feed and the checks it
  skipped, so a failure that blinds a further check opens a new issue even
  while one stands.

### Closing issues

Close a finding's issue as completed once the finding is resolved. A finding
that comes back, after a revert say, then opens a fresh issue. Close it as not
planned only to accept the risk or record that the pin is not affected: that
suppresses the finding until the issue is reopened and closed as completed.
Any other close reason suppresses nothing, so the finding reopens on the next
run. A closed feed-failure issue suppresses nothing.
Only issues authored by `github-actions[bot]` count: an issue opened or
re-filed by hand suppresses nothing, and a change to the workflow's token
identity needs `--issue-author` to match. Running the task
locally prints drafts and writes nothing unless `--open-issues` is passed.

Never edit a guard issue's body or remove its `runtime-pin-guard` label. The
guard lists only labelled issues and reads only the marker on the body's last
line, so either change makes the issue stop counting and the finding reopens.
Record decisions as comments.

### Schedule health

- `gh run list --workflow runtime-pin-guard.yml --limit 1` shows a run in the
  last 48 hours.
- `gh workflow view runtime-pin-guard.yml` shows the workflow enabled.
- GitHub disables schedules after 60 days without repository activity;
  re-enable with `gh workflow enable runtime-pin-guard.yml`.

## Vendored verify shims

`bin/accelerator-verify-{platform}` are committed, cross-compiled copies of the
`accelerator-verify` root-of-trust binary — the bootstrap runs the per-platform
shim to verify the launcher it fetches. They ship inside the plugin package
(unlike the uploaded launcher/manifest assets) and are key-agnostic (the public
key is passed as an argument), so they are refreshed **on demand**, never in the
release hot path.

Regenerate them when `lint:vendor-shims:check` fails (a `cli/verify` source
change, a `minisign-verify` bump, or a lockfile change):

```bash
mise run build:vendor-verify-shims   # cross-compile + copy + refresh the marker
```

This needs the cross-compile toolchain: the four `rustup` targets
(`deps:install:rust-targets`), `cargo-zigbuild`, and `ziglang` (both
uv-provisioned). It also builds the frontend first, with Node and its npm
packages, because the same workspace build compiles the server. Commit the refreshed `bin/accelerator-verify-*` binaries and
`bin/accelerator-verify.vendored.sha256` together. Cross-compiled binaries are
not byte-reproducible, so the marker — a hash over `cli/verify`'s build inputs,
not the shim bytes — is what the drift guard compares.

## Source files

| File                   | Responsibility                                                                                  |
|------------------------|-------------------------------------------------------------------------------------------------|
| `tasks/release.py`     | Orchestration tasks; `_refuse_under_ci` guard; `_sign`; `_publish`                              |
| `tasks/attestation.py` | `check_published_files`, which hands the attest step its checksums                              |
| `tasks/shared/draft_upload.py` | `upload_every_file`, which brings every file onto the draft whole                       |
| `tasks/shared/concurrent_checks.py` | `run_every_check`, which runs the re-verifications and names each failure          |
| `tasks/github.py`      | `create_release`, `upload_and_verify_release`, `download_and_verify`                            |
| `tasks/build.py`       | `cli_cross_compile`, `create_debug_archives`, `validate_version_coherence`                       |
| `tasks/signing.py`     | `sign_file`, `resolve_secret_key`, `sign_staged_binaries`, `keys.generate`                      |
| `tasks/manifest.py`    | `collect_entries`, `build_manifest`, `emit_manifest`                                            |
| `tasks/version.py`     | Version read / bump / write across all tracked files                                            |
| `tasks/changelog.py`   | `changelog.release` moves Unreleased to a version heading                                       |
| `tasks/marketplace.py` | Updates `marketplace.json` on stable release; `marketplace-prerelease.json` on every prerelease |

## Local diagnostics

To exercise the pipeline locally (e.g. against a fork):

```bash
mise run prerelease    # no attestation — local-dev only
```

Never run these tasks against the `atomicinnovation/accelerator` remote. The
`_refuse_under_ci` guard only blocks CI; it does not prevent running against
the wrong remote.

## Recovery procedures

### Cleaning up a bad publish

```bash
gh release delete v<ver> --cleanup-tag --yes
```

Then revert the version-bump commit or push a fresh `pre.N+1` through CI for
forward recovery.

### Partial failure triage

A failed mid-step run may leave an orphan draft release and tag. Check with:

```bash
gh release list
gh api repos/atomicinnovation/accelerator/git/refs/tags
```

Delete orphans before re-running.

### An upload that breaks off

Finalise sends every file in one `gh release upload`, which uploads five at a
time. If that fails, or the draft then lacks a file or holds one with another
size or digest, finalise waits and sends only those files again. It tries four
times in all, and waits 10, 30 and 90 seconds between them. If gh's error names
a rate limit, it waits 60, 120 and 240 seconds instead. The log names the files
of each retry. After the fourth try the job fails, and the release stays a
draft.

A file that GitHub lists without a digest is compared by size only, and the log
names it. A file whose upload had finished, but which then has other content,
is replaced and raises a warning on the job: find out who wrote it.

A cancelled job stops its upload and publishes nothing. The draft may hold half
a file. The signed files exist only on the runner of that job, so a draft left
by a CI job whose upload did not finish cannot be completed later. Abandon it,
as described below, and let the next push cut the next version.

### AssetVerificationError

When a run shows:

```
::error title=Launcher/manifest release v<ver>::AssetVerificationError — draft + tag PRESERVED for triage
```

The same message with another error's name means that something else stopped
finalise after the tag was pushed: `ReleaseHostError` and
`IncompleteUploadError` an upload, `KeyboardInterrupt` a cancelled job. Start
with `gh release view v<ver> --json isDraft,assets`.

The draft and tag are preserved deliberately. The job's log names every file
that failed its check, and why. Download the suspect asset
out-of-band, compare its SHA-256 against the `sha256` in `manifest.json` on the
tagged commit, and escalate as a security incident if there is a mismatch. Only run
`gh release delete v<ver> --cleanup-tag --yes` after triage closes. **Do not**
treat a preserved draft as a routine orphan.

**Residual git state.** `_publish` commits, tags, and **pushes** before the
upload + re-verify runs, so a re-verify failure leaves the version-bump commit
and its pushed tag advanced while the release stays draft. Two recovery paths:

- *Forward-fix the preserved draft* — after fixing the cause, re-run only the
  upload/verify against the **same preserved tag** (uploads are `--clobber`
  idempotent). Upload only files that `gh attestation verify` accepts, or
  abandon the draft. Re-running the whole workflow instead re-bumps `pre.N` and
  cuts a new release, orphaning the draft + tag.
- *Abandon it* — `gh release delete v<ver> --cleanup-tag --yes`, then reconcile
  the already-pushed version-bump commit (it persists on `main` and must be
  rolled forward or reverted; it does not disappear with the draft).

## Incident response — halting prereleases

To stop all future prereleases without a code change:

1. Go to **Settings → Environments → prerelease** in the GitHub repository.
2. Either set a deployment branch policy that excludes `main`, or add a
   required reviewer who will not approve.

Re-enabling is the reverse. This does not stop an already-running prerelease
job. For in-flight jobs, also run:

```bash
gh run list --workflow=main.yml --status=in_progress
gh run cancel <run-id>
```

## Out-of-band provenance verification

Any user can verify a binary's SLSA provenance independently of the launcher:

```bash
gh attestation verify accelerator-visualiser-<os>-<arch> \
    --repo atomicinnovation/accelerator
```

Requires `gh >= 2.49.0`. This is a manual, out-of-band check — the launcher's
runtime trust root is the signed manifest, not SLSA provenance.

## Debug archives and crash symbolication

Every release uploads `accelerator-visualiser-<os>-<arch>.debug.tar.gz`
alongside each binary, containing the unstripped binary (and `.dSYM` on
macOS). To symbolicate a crash:

```bash
gh release download v<ver> --pattern '*.debug.tar.gz'
# ELF:    addr2line -e accelerator-visualiser-linux-<arch> <address>
# Mach-O: atos -o accelerator-visualiser-darwin-<arch> -l <load-addr> <address>
```

Debug archives are never listed in `manifest.json` and are never fetched by the
launcher.

## GitHub Environment configuration

The `release` Environment should be configured with:
- Required reviewers: release-owner team
- Deployment branch policy: `main` only
- Wait timer: 0 minutes

Forks setting up their own pipeline should mirror this. The `prerelease`
Environment requires no approvers but can be locked down via deployment branch
policy to halt automatic prereleases (see incident response above).
