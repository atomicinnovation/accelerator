# Changelog

## [Unreleased]

### Breaking

- **Doc roots may not equal or contain one another.** A configuration in which
  one `paths.*` doc root equals or contains another, such as
  `research_codebase: meta/research` alongside the default
  `meta/research/issues`, is now refused, naming both keys. The visualiser
  refuses it, comparing roots after following symlinks. So do
  `accelerator config paths --doc-types`, `accelerator config path` for any
  doc type's key, and the `corpus`, `work` and `research` commands. Other path
  keys still resolve, and `accelerator config set` still writes, so the
  overlap can be fixed: the refusal names the command to move one root out of
  the other.
- **`accelerator migrate` refuses migrations that need doc roots the
  configuration resolver rejects.** When the doc roots overlap or a doc path
  is unsafe (absolute, or escaping the project with `..`), a migration that
  reads the doc roots, such as 0007, stops the run, and so does listing one
  that must read them to list its prompts. Migrations that do not read them
  still run and are recorded, so a migration can repair the configuration. A
  migration that writes such a configuration where there was none stops the
  run and is not recorded as applied.
- **`accelerator corpus resolve` resolves a set only through its shape.** For
  a set type, such as `topic-research` or `design-inventory`, a slug now
  resolves only a directory whose name has no leading dot and which holds the
  set's root file (`manifest.md`, `inventory.md`). A path resolves to its set
  only when it is the set directory, its root, a member, or a directory that
  may hold members, such as `findings/` or `screenshots/`. A rootless or
  dot-prefixed directory, a file the set's shape does not name and a stray
  file in the type directory now exit 3. The `accelerator research topic`
  commands resolve sets the same way.
- **Jira Markdown conversion covers more of Markdown, and escapes text that
  would read as syntax.** `jira show` and `jira search --render-adf` now render
  strike as `~~`, blockquotes, pipe tables, rules, nested lists and a list
  item's later children, and backslash-escape any text that would otherwise
  read as Markdown syntax, including ordinary `*`, `_` and `[` in prose.
  Markdown given to `jira create`, `update` and `comment` reads `~~x~~` as
  strike, honours those escapes, keeps an ordered list's start number, and
  accepts blockquotes, pipe tables, rules and nested lists that it used to
  refuse with exit code 41. It still refuses, with exit code 41 and
  `E_ADF_UNSUPPORTED`, a block Jira does not allow where it stands: a heading,
  table, rule, task list or nested quote inside a blockquote, or a heading,
  table, rule, task list or quote inside a list item.
- **Credential commands run under a hardened runner.** `jira.token_cmd`,
  `linear.token_cmd`, `openalex.api_key_cmd` and their `ACCELERATOR_*_CMD`
  overrides now run in a fresh temporary directory outside the repository
  rather than at the project root, and see only `PATH`, `HOME`, `TERM`,
  `XDG_CONFIG_HOME`, `XDG_RUNTIME_DIR` and `DBUS_SESSION_BUS_ADDRESS`. A helper
  that needs anything else can set a static value inline
  (`env VAR=… cmd`), run from a wrapper script, or, for a value that exists
  only in your session (`SSH_AUTH_SOCK`, `OP_SESSION_*`, STS credentials), be
  replaced by exporting the resolved credential as `ACCELERATOR_JIRA_TOKEN`,
  `ACCELERATOR_LINEAR_TOKEN`, `ACCELERATOR_OPENALEX_API_KEY` or `GH_TOKEN`.
- **`PATH` entries that are relative, empty, missing or inside the repository
  are dropped** before a credential command runs, so call a helper by an
  absolute path outside the repository.
- **Output over 65,536 bytes is refused** with `E_COMMAND_OUTPUT_EXCEEDED`,
  where it used to be truncated and accepted. stdout and stderr count towards
  the cap together.
- **A timed-out credential command reports `E_COMMAND_TIMED_OUT`** instead of
  `E_TOKEN_CMD_FAILED`, which now means only a command that could not start or
  exited non-zero. Jira exits 25 for all three.
- **Interactive credential helpers are unsupported.** A helper that prompts on
  `/dev/tty` fails or times out, because the command has no controlling
  terminal in the foreground.
- **A helper's leftover processes are stopped.** Anything a credential command
  leaves running in its process group, such as a caching agent, receives
  `SIGTERM` once the command exits, then `SIGKILL` after a grace period of up to
  a second.
- **Ctrl-C, `SIGTERM` or `SIGHUP` during a credential command** sends its
  process group `SIGTERM`, then `SIGKILL` after the grace period, and never
  `SIGINT` directly, so a helper that traps `INT` to clean up should trap
  `TERM`.
- **Trimming strips all surrounding whitespace** from a credential command's
  output, so a token ending in `\r` is now accepted where it used to be
  malformed.
- **Command-key refusal codes are renamed.** A team-level `jira.token_cmd`,
  `linear.token_cmd`, `openalex.api_key_cmd` or `github.token_cmd` reports
  `E_CONSENT_KEY_TEAM_LEVEL` where it reported
  `E_TOKEN_CMD_FROM_SHARED_CONFIG`. A command from a tracked `config.local.md`
  reports `E_CONSENT_KEY_TRACKED` where it reported
  `E_TOKEN_CMD_FROM_TRACKED_FILE`, and `E_CONSENT_KEY_TRACKING_UNKNOWN` when
  the tracking status cannot be determined.
- **OpenAlex no longer goes keyless beside a team `api_key_cmd`.** With a
  `config.local.md` that sets no key, a shared `openalex.api_key_cmd` now fails
  the fetch with `E_CONSENT_KEY_TEAM_LEVEL` instead of leaving it keyless.
- **`github.token_cmd` runs under the hardened runner**, with `GH_HOST` and
  `GH_CONFIG_DIR` admitted beside the base environment, where it used to run
  as a bare `bash -c` with the full environment and no timeout.
- **GitHub checks where its personal credentials come from.** A personal
  `github.token_cmd` or `github.token` from a `config.local.md` that is
  tracked, or whose tracking cannot be determined, is refused
  (`E_CONSENT_KEY_TRACKED`, `E_CONSENT_KEY_TRACKING_UNKNOWN` or
  `E_TOKEN_FROM_TRACKED_FILE`), where GitHub had no tracked-file check before.
- **GitHub's precedence matches the trackers'.** A personal `github.token_cmd`
  now wins over a team `github.token`, which is used only when
  `config.local.md` does not exist.
- **linear-cli exit codes follow the fatal refusal.** With nothing else
  usable, it exits 25 for a failed, timed-out or oversized token command, 27
  for a token carrying a control character, and 29 for an insecure
  `config.local.md`, where all three used to exit 24.
- **`work create --push` reports new outcomes under every ID pattern.** An
  issue created but not written to a local file now prints
  `created-unwritten\t<key>` and exits 71, where it printed `loud-terminal`
  with the key. A request the tracker refuses as invalid exits 75 as
  `rejected`, where it exited 71. Scripts that parse `work create` or
  `work sync` outcomes need updating.
- **A create, transition or attachment upload is no longer resent after a
  5xx.** The Jira and Linear transports resend these only when the tracker
  throttled them (Jira `429`, Linear `RATELIMITED`), since a gateway 5xx can
  arrive after the request was applied. A create answered with any other 5xx
  now reports `loud-terminal` at once and leaves a pending-push record, so the
  next run asks before creating again rather than risking a duplicate issue.
- **A tracker answer under a key not shaped like an issue key is refused.**
  Jira and Linear keys must match `[A-Za-z][A-Za-z0-9_]*-[0-9]+` when they come
  back from a create, a show or a search. A create answered otherwise is
  `loud-terminal`; a search page holding one reports discovery as
  incomplete.
- **`work resolve` matches `aliases` and `external_id` as well as `id`, and
  ignores case.** A token that names different items through different fields
  fails with `E_RESOLVE_AMBIGUOUS` (exit 2), where the item whose `id`
  matched exactly used to win.
- **The Jira CLI exits 34 for a request it refuses as invalid**, where it
  exited 21, the code for a connection failure.
- **Downgrading needs finished promotions.** An older binary cannot read a
  promotion record written past its first stage and aborts on it. Run
  `work sync` or `work promote` until no draft is mid-promotion before
  installing an earlier release.
- **`work sync` classes a local failure by whether anything for the item had
  landed.** A read, lock, recovery-copy or write failure before anything for
  that item landed — a write refused for lack of permission included — exits
  `70` (`retryable`); a failure after something may have landed, locally or
  in the tracker, exits `71` (`terminal`). Both exited 0 with a `-` detail
  before. Each carries its class in the report's detail column and prints
  `error: <id>: <operation> failed: <cause>` on stderr (`would fail` on
  `--preview`). A write the store refuses for an unsafe path, an existing file
  or invalid content stays `local-write-refused` (exit 75) and leaves the file
  as it was. A pull whose remote body could not be
  fetched fails as `retryable` (exit 70) instead of writing an empty body, and
  a `show` that fails after the remote stamp moved leaves the item
  `indeterminate` (exit 4). Pulled files no longer carry the tracker title as
  a first line above the description. Scripts that parse `work sync` exit codes
  need updating.
- **A `work sync` pull over a Jira description with no Markdown form fails as
  `unrenderable`** (exit 75), where it exited 0, and writes nothing. That
  now includes a description holding a line break inside a table cell,
  heading or task item, code text holding a backtick, a pipe in a table cell's
  code or link address, or a code block holding a fence line, none of which
  this Markdown can carry; the dossier's `cause:` line names which. Scripts
  that parse `work sync` exit codes need updating.
- **A `work sync` item whose local frontmatter does not parse fails as
  `unparseable`** (exit 75), where it was read as an empty title and body.
  Nothing is sent or written for it, and its conflict dossier reads
  `reason: local-unreadable` with a `cause:` line giving the parse error.
- **Pending-push records move to schema 3**, which earlier releases refuse,
  so finish every outstanding promotion before downgrading.
- **`work sync` reports two new rows.** An item whose baseline entry was
  written by a newer release reports `noop\tindeterminate\tunsupported-recipe`
  (exit 4) and is left untouched, with a stderr warning naming those items and
  saying to upgrade, and a baseline record or pull that failed before
  anything landed (the `error:` line names the cause) reports
  `failed\tsynced\tretryable` or `failed\tremotely-modified\tretryable`
  (exit 70), writing nothing. A refused pending-push create exits `71`. A
  work file that cannot be read is reported by path and exits `70`, one that
  is not UTF-8 is reported as `undecodable` and exits `75`, and one whose
  frontmatter is broken (an unclosed fence, a missing `id` or fence under a
  work-item name, VCS conflict markers) is reported by path as `malformed`
  and exits `75`, as unparseable YAML already does, instead of either being
  skipped silently. While one exists no new remote issue is imported, so a
  conflicted tracked item is never re-imported as a duplicate. A Markdown
  file that is not a work item (a README, say) is reported as
  `no-frontmatter` or `no-id` and does not fail the run; on a targeted run
  such a file outside the target is reported but does not change the exit
  code. A failed write of `last-sync.json`, silent and exit `0` before, now
  prints `error: -: baseline-set failed:` and exits `70`. A per-item
  classification error, which aborted the whole run with exit `1`, now fails
  only that item (`<id>\tfailed\t-\tretryable`, exit `70`). A `meta/work`
  or integrations directory that is a symlink out of the repository refuses
  the run at the start with exit `74`, before anything is sent: move the
  directory back inside the repository, or set `paths.work` or
  `paths.integrations` to the absolute target in
  `.accelerator/config.local.md`. An out-of-repository `paths.work` or
  `paths.integrations`, absolute or `..`-relative, is honoured only from an
  untracked `.accelerator/config.local.md`; one in the team config or a
  tracked personal file now refuses the run with exit `74` naming that
  remedy (other `work` commands still use such a path; only sync writes
  there unattended). Overlapping work and integrations roots refuse with
  `74`. A symlinked `.accelerator/state` root or recovery directory refuses
  `work sync` and `work promote` with `74` before any tracker call,
  retirement included, while `work create --push` saves the draft and
  reports `local-save` (exit `0`) with a `warning:` naming the cause. A
  refused `--resolve` order reports `failed … order-refused` (exit `75`), and
  an adopt order's row action reads `adopt`. An unrecognised `--resolve`
  order, previously skipped with a warning, now exits `2`, as does a second
  order for the same id. Conflicts outrank retryable and refusal failures
  (exit `4`), but a terminal failure still exits `71`; read `failed` rows or
  `error:` lines to detect failures. Scripts that parse `work sync` output
  need updating.
- **`work sync` reports a `record-baseline` row for a metadata-only local
  change.** A local change that touches no field the tracker holds, or whose
  bodies already agree, now reports `<id>\trecord-baseline\tlocally-modified\t-`
  and sends nothing; scripts that parse `work sync` output need updating.
- **Conflict dossiers and `work diff` list only sections whose meaning
  differs.** A section that differs only in notation, such as bullet
  characters or line wrapping, is omitted, and each listed section shows its
  own heading on both sides. A dossier header reads
  `title: <local> → <remote>` when the titles differ. Scripts that parse
  `work diff` output need updating.
- **A file an earlier release's pull left raw ADF JSON in is never sent.** Such
  a push or `--resolve <id>=local` fails as `pull-residue` (exit 75); replace
  the JSON with Markdown (`jira show <key> --render-adf` prints a starting
  point) and sync, or resolve with `=remote` to discard local changes.
  Scripts that parse `work sync` exit codes need updating.
- **A corpus off the configured pattern must be re-keyed before `work`
  reads or writes IDs.** `work create`, `create-batch`, `id next`,
  `id check`, `resolve` and `promote` refuse with the new
  `E_REKEY_REQUIRED` (exit 4), writing nothing, while any item's `id` is not
  in `work.id_pattern`'s shape (its exact width, under any key, in any
  case), or, under `{tracker}`, is neither a draft nor its issue's key. This
  includes a width-only change such as `{number:04d}` → `{number:05d}`,
  which was absorbed before, and a switch to `{tracker}`, after which
  earlier items kept their IDs. Run `/rekey-work-items` after changing the
  pattern; the refusal names a fix by hand first for an item re-key cannot
  read. `work sync`, `work rekey` and `work id canonicalise` still run, and
  `work list` lists the corpus with the refusal as a warning. A
  reference written under an earlier pattern, such as `PP-42` under
  `{key}_{number:04d}` or `ENG-42` under the default `{number:04d}`, no
  longer joins its item in `work list --parent` or the visualiser until
  re-keyed.
- **The `work id` verbs speak one error vocabulary.** Every refusal of
  `work id canonicalise`, `work id next` and `work id check` starts with
  `Error: `; `work id canonicalise` refuses a malformed `work.key` as
  `E_WORK_KEY_INVALID`, as its siblings do; the retired `work next-number`
  and `work canonicalise-id` print `Error: E_VERB_RETIRED:`; and `work id
  check` and `work id next` report an unfinished re-key before a malformed
  pattern, as `work create` does.
- **A malformed `work.key` the pattern does not use is warned about.**
  Under a pattern with no `{key}` token, a `work.key` or
  `work.default_project_code` that a `{key}` pattern would refuse prints
  one `warning:` line on stderr, so switching patterns later is not the
  first sign of it. Migration 0002 names `work.default_project_code` when
  it refuses a malformed value.
- **`work rekey` refuses an `id` outside the ID alphabet.** An item whose
  `id` holds a character other than an ASCII letter, digit, `.`, `_` or
  `-`, such as a space or an accented letter, is refused as
  `E_REKEY_UNCLASSIFIABLE_ID` naming that rule, where only a path
  separator or control character was refused. Every retirement, a
  promotion's included, refuses such an ID too, and a promotion reports it
  as the new `not-promoted` reason `id-outside-alphabet` (exit 4).
- **Each tracker decides what its issue keys look like.** Jira keys keep
  their shape, a project key of letters, digits and `_`; a Linear
  identifier's team key may not hold `_`, so `MY_PROJ-7` is no longer read
  as a Linear identifier. Under `{tracker}`, `work.integration` picks whose
  rules apply; with no Jira or Linear integration, a key either tracker
  accepts counts.
- **`corpus linkage extract` reads work-item IDs through the configured
  pattern.** A path target reads to the item's ID under `work.id_pattern`
  and `work.key`, and a bare ID in a `## Dependencies` line counts when it
  is in the pattern's exact shape, under any key, where it counted only as
  four digits. Under `{tracker}` a tracker key or draft ID counts.
  Migration 0007 keeps the four-digit rules. A `work.id_pattern` or
  `work.key` that cannot be read refuses extraction for every doc type,
  with the same `E_WORK_*` refusal the `work` commands give.
- **The visualiser shows an ID through the configured pattern.** An `id`
  the pattern reads is shown as written, so `PP_0042` under
  `{key}_{number:04d}` and `v001` under `v{number:03d}` now show. An `id`
  the pattern does not read, a bare `42` under `{number:04d}` or
  `{key}-{number:04d}` included, leaves the corpus untrusted: the
  visualiser then shows no work-item ID on any item, and its banner reports
  `E_REKEY_REQUIRED` until the corpus is re-keyed. IDs are shown as served,
  no longer padded to four digits, and each entry carries `workItemKey`,
  the key its ID holds, which the library's project filter reads.
  Consumers of the visualiser API's `workItemId` need updating.
- **A work item whose IDs cannot be read is refused.** The commands that
  refuse an off-pattern corpus also refuse with `E_WORK_ITEM_MALFORMED`
  (exit 4) over:
  - a file whose name does not hold its `id` before a slug, as
    `work.id_pattern` reads both, such as `0400.md` holding `id: "0400"`;
  - a file naming an ID in `aliases` or `external_id` with no `id`;
  - a file named only by an ID, such as `0400.md` with no frontmatter,
    which nothing else would see;
  - a file that is not UTF-8 text, which was skipped.

  `PP-42-x.md` holding `PP-0042` passes, since both read as `PP-0042`. The
  refusal lists every such file with its own fix. Any other file with no
  frontmatter, or naming no ID, is not a work item and is left alone.
- **`work.id_pattern` no longer accepts brace escapes, a wider literal
  alphabet or a digit beside a token.** Support for `{{` and `}}` as escaped
  braces is removed, literal text is limited to ASCII letters, digits, `.`,
  `_` and `-`, and a literal digit may not sit after `{key}` or `{number}`
  or before `{number}` (`v2{number:03d}` is refused). A width over 19 digits
  and a repeated token are refused too. Every `work` command that reads the
  ID scheme refuses such a pattern at start with `E_WORK_ID_PATTERN_INVALID`,
  and nothing warns ahead of the upgrade; edit the pattern as the
  `### Migrations` entry describes.

- **`describe-pr` posts pull request descriptions unwrapped.** `accelerator
  collaboration pr update-body` joins each soft-wrapped line onto the one
  before with a single space, dropping the line's `>` markers and
  indentation, so prose hard-wrapped to the repository's line width flows at
  full width on GitHub instead of breaking at every newline. Hard breaks,
  code and tables are posted byte-for-byte, and the body file and
  `meta/prs/` description stay wrapped. A line that must render on
  its own, such as a trailer or `Closes #n`, needs a hard break (two trailing
  spaces or `\`) or a list item.
- **`work resolve` reads a missing work directory as empty.** In a
  repository without one, it no longer exits 1 for every input: a topic gives
  `E_RESOLVE_INVALID` (exit 1), an ID or number gives not found (exit 3), and
  a path is judged against the configured directory. Scripts that read
  `work resolve`'s exit codes there need updating.
- **Allocation counts a key's sequence ignoring letter case.** `work create`,
  `work create-batch` and `work id next` count `pp-0500-x.md` in `PP`'s
  sequence. A repository holding mixed-case keys may see a higher next
  number, and a caller that records or predicts allocated numbers should
  expect it.
- **Allocation steps over every number an item holds.** `work create`,
  `work create-batch` and `work id next` count a number held in an item's
  `id`, `aliases` or `external_id`, drafts included, not only its filename,
  so allocation never hands out an ID `work create --id` would refuse as
  taken. An `external_id` that reads as a tracker's issue key, such as
  `PP-905`, still takes `PP-0905`, as it does for `work rekey`, but does not
  lift the sequence: allocation, and `work rekey` when it hands out fresh
  numbers, skips that one number rather than jumping past the tracker's
  numbers. The key is read by the rules of the tracker
  `work.integration` names, or of any supported tracker when none is set.
- **A bare number reads as the pattern's number everywhere.** Under a
  keyless pattern with literal text such as `v{number:03d}`, `1` held in an
  `id`, alias or `external_id` now holds `v001` for the taken rule and
  allocation, as it already did for joins and `work id canonicalise`.
- **Allocation counts a legacy bare-number item in the configured key's
  sequence.** Under a `{key}` pattern, `work create`, `work create-batch` and
  `work id next` read `0400-x.md` as `work.key`'s `0400`, so beside
  `PP-0005` and `0400-x.md` the next ID is `PP-0401`. A caller that records
  or predicts allocated numbers should expect the jump.

- **`cache prune` reports every failure instead of stopping at the first.**
  A lock it cannot take no longer ends the prune: it prunes every other
  artifact, prints the count, and then exits non-zero. A removal that fails,
  which was silently ignored, now also exits non-zero.
- **`cache prune --older-than` also sets the version-claim window**, as well
  as the tree-claim window it set before.
- **`bin/accelerator` fetches a launcher that vanishes before it can run once
  more, and exits 1, or 0 under `--fail-safe`, only when that fails too**,
  where it exited 126 or 127, depending on the bash version. Every other
  `exec` failure exits as before.
- **`cache prune` refuses a relocated root other users can write to.** In
  such a root, or one under a directory they can write to, it removes
  nothing and exits non-zero, printing the directory at fault and the fix,
  where it pruned the pinned trees and exited 0. In such a root a materialise
  no longer reaps orphan residue or a superseded generation either. A root
  writable only through a private group that no lookup can resolve is
  refused the same way, with the `chmod g-w` remedy, and so is a root under
  a directory owned by another uid, as in a container's bind mount or a CI
  workspace, until `ACCELERATOR_CACHE_TRUSTED_OWNERS` lists that uid.

- **`linear update --state` reports and fails like every other
  `linear update`.** It prints `updated\t<KEY>` instead of the issue as JSON,
  so the resulting state name is no longer echoed; read it with `linear show`,
  or use `linear transition <KEY> <STATE>`, whose JSON output is unchanged.
  A failed `--state` update prints `linear update failed` and exits with the
  code a plain `linear update` would, which differs from before for some
  failures: a 401 without a JSON body exits 20 where it exited 11. A malformed
  identifier, such as `#BLA-1`, is refused with exit 34 before anything is
  sent. Scripts that parse `linear update --state` output or exit codes need
  updating.
- **A failed `linear transition` reports and fails like a failed
  `linear update`.** It now sends the same request `linear update --state`
  does, so a failure prints `linear update failed`, where it printed a line
  led by a code such as `E_GQL_ERRORS`, `E_REQ_STATUS` or
  `E_REQ_BAD_RESPONSE`. It exits with the code `linear update --state` would,
  which differs from before for some failures: a 401 without a JSON body exits
  20 where it exited 11. A malformed identifier, such as `#BLA-1`, is refused
  with exit 34 before anything is sent. A transition that succeeds prints the
  same JSON as before. Scripts that parse a failed `linear transition`'s
  output or exit codes need updating.
- **Older binaries reject topic-research reports.** A report's `kind: report`
  is unknown to earlier releases, so their whole-corpus
  `corpus frontmatter validate` fails every committed report with
  `UNKNOWN-KIND` until the teammate upgrades. Upgrade a shared corpus
  together before anyone commits a report.
- **A bare `status:` fails validation.** A `status:` key with no value, which
  passed before, now fails `corpus frontmatter validate` with `BAD-STATUS`,
  as a bare extra fails with `BAD-EXTRA-VALUE`. Give the key a value from its
  type's vocabulary or remove it.
- **`work sync --preview` exits as the run would for a create it would
  fail.** For a create without a `--resolve` order, a preview that exited 0
  now exits 71 for a refused pending push, 75 for an unparseable work file or
  a reuse blocked by one, and 70 for a work file that could not be read or a
  reuse blocked by an environment fault. A refusal outranks conflicts, so a preview that exited 4
  exits 71 when it also plans a refused create, and a whole-corpus preview
  that exited 70 for the pending-push discovery deferral exits 71 when it
  plans the refused create; a `--pull-only` preview plans no creates and
  still exits 70. A create with a `--resolve` order previews as before.
  Scripts that parse `work sync` exit codes need updating.
- **`linear create` and `linear update` escape the description for Linear.**
  A backslash goes before each `.` or `)` that Linear's parser would read as
  a link (`crates.io`, `server.pid`) or as an ordered-list marker (a wrapped
  line holding only `0160.`), and Linear stores the text without it. Pass
  `--verbatim` to send the description exactly as given.
- **The design skills' browser needs macOS 13.5 or later, or `libatomic` on
  Linux.** The bundled Node is now 26.15.1, which is built for macOS 13.5 and
  does not start on a Linux without the `libatomic` library, such as many small
  container images. On Debian and Ubuntu, `apt-get install libatomic1` installs
  it; then restart Claude Code in a new terminal. Without it, a `hybrid` crawl
  reads only the source code, with a notice that names the library, and a
  `runtime` crawl stops. If the runtime cannot start on an older macOS, the
  crawl reports that the daemon ended as it started and names the log that
  holds the cause. glibc 2.28 remains the minimum on Linux. A browser daemon
  that still runs when you update keeps the old Node until it has been idle for
  10 minutes.
- **Research documents are read only at their exact name, with a lower-case
  `.md` extension, and the brief and the outline only when each is
  recognised: named exactly `brief.md` or `outline.md` and carrying
  `kind: brief` or `kind: outline`.** To fix an existing set, see
  Migrations.
  - `/accelerator:research-topic conduct` stops with
    `E_TOPIC_RESEARCH_MISNAMED_EXTENSION` when a finding, level note or
    report has another extension case, naming each entry and its remedy.
  - `accelerator research topic counts` and `consultable` refuse such a
    set with the same line, so `/accelerator:research-topic synthesise`,
    `finalise`, `ask` and `report` stop, never counting without the entry.
  - For an unrecognised brief, `/accelerator:research-topic conduct` warns
    and researches only `web` until the brief is fixed, reporting every
    other profile's pairs as skipped; for an unrecognised outline, it stops
    with `E_TOPIC_RESEARCH_OUTLINE_NOT_READ`; and
    `/accelerator:research-topic ask` and `report` are refused at a new
    documents gate.
  - A brief or outline whose stem differs in case (for example
    `Outline.md`), formerly read on macOS, is now misnamed:
    `/accelerator:research-topic conduct` warns or stops, and `ask` and
    `report` are refused, each naming the rename.

### Added

- **`linear update --body-file <PATH>` sends a Markdown file as the
  description**, as `linear create`, `jira update` and `shortcut update`
  already accept. It cannot be combined with `--description`. A file that
  cannot be read is refused before any request with `E_UPDATE_NO_FILE`,
  exiting 115, and both `E_UPDATE_NO_FILE` and `linear create`'s
  `E_CREATE_NO_FILE` now name the path. `/update-linear-issue` accepts the
  flag.
- **A push the tracker stores with a different meaning is reported.** After
  every body push to Jira, Linear or Shortcut, from `work sync`, `work
  promote`, `work create --push`, `work create-batch --push` and `work update
  --push`, the description read back is compared with the one sent. When the
  tracker turned text into a link or a wrapped number into a list, stderr
  carries `warning: <path>: rewritten on push: <sections>`, a note per changed
  line with its line number, as sent and as stored (up to five, each line
  break shown as `⏎`),
  and how to keep the meaning. The push still succeeds, its baseline is
  recorded as before, and the exit code is unchanged. `/sync-work-items`, `/create-work-item` and
  `/extract-work-items` relay the block. The item's entry in
  `last-sync.json` records whether the tracker kept its meaning, and holds
  the rewrite until a push is stored faithfully or a sync finds the local
  file and the remote agree. A sync reads and judges any item with no such
  record, so a push that could not be read back is judged later. Every
  later sync and `work update --push` print `warning: <path>: still
  rewritten on push: <sections>` with the same lines, and `work list` shows the item
  as `· rewritten on push`. A pull clears it only by writing the tracker's
  rewritten form into the local file. When every changed line holds
  something Linear cannot store as text (`<`, `&`, or a `|` in a table
  cell), the notice says so instead of suggesting backticks, and
  `accelerator work update <path> --accept-rewrite` accepts the rewrite:
  the mark stays, `work list` shows `· rewrite accepted`, and nothing warns
  until a push is rewritten differently.
- **`/create-work-item --id <ID>` names the new item's ID.** Given as the
  argument's leading or trailing `--id`, or at the start of the reply to the
  welcome text, the ID is settled with `work id check` before drafting. An
  exact ID is used as given, a short or differently-keyed one is proposed in
  full, and a refusal is relayed with a choice of another ID, automatic
  allocation or cancelling. An `--id` elsewhere in the argument is asked
  about rather than read as topic text. Both the push-gate preview and the
  create carry the ID, and a refusal after drafting resumes where it
  stopped with the approved draft unchanged.
- **`work create --id <ID>` names the new item's ID.** The item is written
  under exactly that ID, with `NNNN` in the body replaced by it, and pushed
  as any other create when `--push` is given; automatic numbering continues
  above the highest number used. It is refused, writing nothing and sending
  nothing, with `E_ID_WITH_PROJECT` beside `--project`, `E_ID_TRACKER_OWNED`
  under `{tracker}`, `E_ID_DRAFT_RESERVED` for a `draft-` ID,
  `E_ID_PATTERN_MISMATCH` for an ID not in the exact shape
  `work.id_pattern` renders, each exiting 1, and `E_ID_TAKEN` naming the
  item that already holds it, exiting 4 as every other collision does.
  `--dry-run --id` runs the same checks in the same order,
  without taking a lock, and refuses an ID as the real create would before
  the tracker is contacted.
- **`work id check <ID>` settles an ID for a new item, writing nothing.**
  It prints `exact`, `other-key` or `corrected` with the ID to pass to
  `work create --id`, the last two naming the configured key when the ID's
  key differs from it, and refuses with the `E_ID_*` code `work create --id`
  would give. The configured key in another letter case, such as `pp-0400`
  under `work.key: PP`, is `corrected` to `PP-0400`. A pass reserves
  nothing. An ID an interrupted `--push` create wrote reports `E_ID_TAKEN`,
  where `work create` reports `E_PUSH_PENDING`.
- **Shortcut is a third issue tracker.** Set `work.integration: shortcut`
  and run `/accelerator:init-shortcut` to sync work items with Shortcut
  stories and epics through its REST API v4. A story's key is `sc-1234` and an
  epic's is `epic-56`; a work item of kind `epic` syncs with an epic. Eight
  skills mirror Linear's: `init-shortcut`, `show-shortcut-story`,
  `search-shortcut-stories`, and the write skills `create-`, `update-`,
  `comment-`, `transition-` and `attach-shortcut-story`. They run the new
  `accelerator shortcut` sub-binary, which `ACCELERATOR_SHORTCUT_BIN`
  overrides. `attach` adds https links only; file upload is not built yet.
- **`research-topic` researches the scholarly literature as well as the web.**
  New `openalex` and `arxiv` source profiles sit beside `web`: `brief` offers
  all three, `outline` assigns each focus area one or more profiles with a
  `— profiles: web, openalex` suffix, and `conduct` spawns one researcher per
  (focus area, profile), each writing its own
  `findings/<nn>-<slug>-<profile>.md`. An unsuffixed item is researched
  through `web` alone, so existing sets are unchanged. See the
  [Research CLI](https://atomicinnovation.github.io/accelerator/research/)
  page.
- **A new `accelerator research` command family.** `research fetch
  <openalex|arxiv> <search|lookup>` returns normalised records as JSON, each
  carrying a reputation tier the CLI derives from venue, version, retraction,
  and confirmed arXiv withdrawal, within a 100 s deadline. A throttled,
  budget-exhausted, or failing source reports `status: "unavailable"`
  rather than an error. arXiv fetches take a ticket in a project-wide
  first-in, first-out queue, and their requests are paced three seconds
  apart across every process in the project. A call that cannot be served
  within its deadline reports `status: "waiting"` with its `ticket` and
  `position`; re-presenting it with `--ticket` resumes its place, and the
  arXiv profile does so until the call settles. A ticket that is malformed,
  presented with other arguments, or in use by another call exits 2 with
  `E_ARXIV_TICKET_MALFORMED`, `E_ARXIV_TICKET_MISMATCH` or
  `E_ARXIV_TICKET_LIVE`.
- **`accelerator research fetch web metadata '<url>'` reads the metadata a
  public page declares about itself.** It prints
  `{"status":"ok","metadata":{…}}` with the page's `doi`, `published` and
  `updated`, read from its Highwire Press, schema.org JSON-LD, Dublin Core and
  OpenGraph declarations, and the `accessed` date. It fetches only `http(s)`
  URLs, admits a host only when every address it resolves to is public, and
  connects only to the addresses it admitted. It re-admits each of at most 5
  redirects, reads at most 2 MiB of a page, never uses a proxy, and finishes
  within the 100 s every `fetch` shares. A page it cannot read exits 1 with
  one `E_WEB_*` line that names no URL, host or address; a URL it cannot
  fetch exits 2 with `E_WEB_URL_MALFORMED`.
- **OpenAlex and arXiv records carry a `metadata` map** of their `doi`,
  `arxiv_id`, `openalex_id`, `published`, `updated` and `accessed` values, in
  a canonical key order, omitting any the source lacks. The field is
  additive, so callers that ignore unknown fields are unaffected.
- **A Sources entry may carry a metadata block.** Researchers copy the CLI's
  `metadata` map for each source they cite into a nested `key: value` list
  under its entry. The block is optional, so existing one-line findings stay
  valid. See
  [Sources metadata](https://atomicinnovation.github.io/accelerator/research/#sources-metadata).
- **The composer and `synthesise` cite each source once.** A finding the
  composer writes, and the dossier `synthesise` writes, give a source cited
  by several notes or findings one Sources entry. The entry takes the
  source's weakest tier, keeps any `retracted` or `withdrawn` mark, and lists
  its other tiers in an `also` suffix: `tier-3 (also tier-2, tier-1)`,
  `tier-3 (retracted; also tier-1)`. Its metadata block carries every key
  its citations carry. Findings written earlier stay valid, and `synthesise`
  merges their duplicates. An `agents.composer` override must read the
  injected citing-once rule as well as the finding outputter, or its
  findings can cite a source more than once. See
  [Citing a source once](https://atomicinnovation.github.io/accelerator/research/#citing-a-source-once).
- **The web source profile grants `Bash(accelerator research fetch *)`**, the
  rule `research-topic` already grants, and runs `fetch web metadata` for
  each page it cites. A denied or failed call leaves that entry without a
  block.
- **`accelerator research fetch doi metadata '<doi>'` reads what Crossref
  holds about a DOI.** It prints `{"status":"ok","metadata":{…}}` with the
  `publisher`, and a `venue` for a journal or proceedings article, or an
  empty map for a DOI Crossref holds no record for. Its calls take tickets in
  a project-wide queue and are paced across every process, re-presented with
  `--ticket` while `waiting`, as arXiv's are. A refused ticket or DOI exits 2
  with `E_DOI_TICKET_MALFORMED`, `E_DOI_TICKET_MISMATCH`, `E_DOI_TICKET_LIVE`,
  `E_DOI_MALFORMED` or `E_DOI_PAGE_MALFORMED`. See
  [`doi metadata`](https://atomicinnovation.github.io/accelerator/research/#doi-metadata).
- **A new optional `crossref.mailto` setting identifies DOI calls to
  Crossref.** Resolved from `ACCELERATOR_CROSSREF_MAILTO`, then
  `config.local.md`, then `config.md`, a plausible address moves calls from
  the public pool (one in flight, 210 ms apart) to the polite pool (up to 3
  in flight, 110 ms apart). An implausible value never fails a call: it goes
  to the public pool with a `warning:`, which the web profile repeats in its
  summary. An unreadable config file fails the call, as it does for every
  other setting. See
  [Crossref pools](https://atomicinnovation.github.io/accelerator/research/#crossref-pools).
- **The web profile tiers a source cited by DOI by its Crossref venue, never
  by `doi.org`.** A resolver URL, or a page tied to the DOI it declares,
  takes its Crossref journal or proceedings title at tier-1, else its
  publisher at tier-2, else its landing host by the domain rules. A page
  that declares another publication's DOI is tiered by its own domain. A
  work Crossref records as retracted, withdrawn or removed is cited
  `tier-3 (retracted)`, as a retracted OpenAlex record is. `doi.org` and
  `dx.doi.org` are never recorded as a venue.
- **`fetch doi metadata --page 'URL'` says whether a DOI is tied to the page
  citing it.** The page is tied when its registrable domain is one the
  Crossref record's content domains name, or one the DOI's redirects lead
  to, so PLOS, Elsevier, ACM and Nature pages tie to their own DOIs. An
  untied call prints no venue and no publisher.
- **arXiv's queue and pacing state moved to
  `<paths.tmp>/research/services/arxiv/`.** A ticket an earlier 1.24.0
  pre-release issued exits 2 with `E_ARXIV_TICKET_MISMATCH`: drop `--ticket`
  and re-run the call. Once no earlier version runs in the project,
  `arxiv-pacing`, `arxiv-queue/`, `arxiv-requests.log` and
  `arxiv-contention.log` under `<paths.tmp>/research/` can be deleted.
- **`accelerator research topic outstanding`** reports a
  `research-topic` round's outstanding (focus area, profile) pairs and the
  paths their findings go to, so `conduct` no longer allocates finding paths
  itself. A question's `.levels/` tree now outranks a lower quarantine marker
  for its index, so a set holding both resumes the tree rather than starting
  afresh at the marker's index. It finds the installed profiles under
  `ACCELERATOR_PLUGIN_ROOT`; the `--profiles-dir` flag earlier 1.24.0
  pre-releases took is gone, so drop it from any script that passes it.
- **`research topic outstanding` plans deepened research.** `--depth N`
  (1 to 10) reports each pair's `stage`, the level-note `nodes` it still
  needs or the `notes` its composer reads, `trims` and `shallow` findings;
  `--concurrency`, `--start`, `--run` and `--spawned` let `conduct` batch its
  spawns as a run, and the new `end-run` verb closes one. `--concurrency`
  falls back to `research.topic.concurrency` and is reported as
  `concurrency`, clamped to the subagent cap described below, which is
  reported as `subagent_cap` with its source. Every plan carries both, a
  plain query included, so an empty value exits 1 with
  `E_TOPIC_RESEARCH_CONCURRENCY` even without `--depth`.
  `--start` over another run's readable ledger reports that run's last batch as
  `replaced_run` and plans as if its invalid findings were already quarantined;
  `conduct` shows that report before its first batch and quarantines those
  findings, and any other caller of `--start` renames each
  `replaced_run.quarantine` path to `.<name>.invalid` itself. The new run's
  ledger records as owed each rename whose path its plan does not offer again: a
  later `--start` quarantines and plans around any owed finding still on disk,
  listing it in `replaced_run.owed`, and `--run` exits 1 with
  `E_TOPIC_RESEARCH_QUARANTINE_OWED` until each is renamed. `--start` over a
  readable ledger no longer adds a `warnings` entry; `replaced_run` carries that
  report instead. A run keeps a transient
  `<set>/.conduct-run.json`, removed on completion; a leftover one means a
  run did not end, and re-running `conduct` recovers what it left, where
  deleting the ledger would skip that. `conduct`'s failure-reason table
  gains a "run that did not end" row: re-run `conduct`, first waiting out any
  agent usage limit the earlier session showed. Consider adding
  `**/.conduct-run.json` to your `.gitignore`. Every plan lists its full
  outstanding set as `unanswered`, which `pairs` narrows to the spawns
  offered now.
- **`research-topic` deepens each finding recursively at `depth` above 1.**
  `conduct` researches each (focus area, profile) pair as a tree: every node
  writes a level note under `findings/<stem>.levels/` recording up to 4, then
  2, then 1 follow-up questions per node, which the next level researches,
  and a new fetch-less `composer` agent writes the pair's one finding from
  the notes. A pair costs up to 5×, 13× or 21× the researchers at depths 2, 3
  and 4. A deepened set (one with `.levels/` directories) needs every
  collaborator on this version or later: an older plugin reports its notes
  as an unknown kind and researches the pair again under a new stem.
- **`research.topic.concurrency` and `conduct --concurrency N` cap how many
  agents `research-topic`'s `conduct` spawns at once** (default 20). `conduct`
  spawns its outstanding pairs in batches of at most that many, waiting on
  each batch before the next. `conduct` never spawns more than the subagent
  cap, `ACCELERATOR_SUBAGENT_CAP`, else `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS`,
  else 20; a configured or flag value above it is clamped with a warning, and
  a set `ACCELERATOR_SUBAGENT_CAP` Claude Code would not honour is ignored
  with one.
  `conduct` re-issues spawns Claude Code refuses for capacity (verified on
  Claude Code 2.1.296), and records a spawn still refused once retrying
  stops, for a later run to retry.
- **`research-topic`'s `conduct` caps each web researcher at a per-level
  `WebSearch` budget, and halts when Claude Code's web search quota runs
  out.** Every `research topic outstanding` plan reports Claude Code's
  per-session `WebSearch` cap as `search_cap` with its source, read from
  `CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION` as Claude Code reads it, else 200;
  a `--start` with web pairs warns when the variable holds a value Claude Code
  would not honour. A run's `--start` plan sizes a per-level budget for its web
  researchers from that cap, less a reserve of a twentieth, over the worst-case
  tree of every outstanding web pair, and keeps the budgets in its ledger for
  the rest of the run; a run begun on an earlier release gets budgets of 1, with
  a warning. Run plans with web pairs report `search_budgets`, its `levels`,
  worst-case `demand` and the `cap` it was sized against, and give every web
  `single_pass` pair and node its `search_budget`. When even budgets of 1 do not
  fit, the sizing plan warns. Web researchers make at most their search budget
  of `WebSearch` calls, and web level notes record it as `search_budget`, an
  optional level-note field. When a web researcher exhausts the quota, `conduct`
  halts: it spawns no further web researchers, re-issues no web spawn refused
  for capacity, still finishes the run's other work, and opens its summary with
  the halt, the web pairs left unfinished, and the recovery of `/clear` and a
  re-run. `--withhold-profile P`, with `--run`, withholds researcher spawns of
  profile `P` for the rest of the run, which its ledger remembers; run plans
  report them as `withheld`. A profile the plugin installs no skill for
  exits 1 with `E_TOPIC_RESEARCH_WITHHOLD_PROFILE`.
- **`openalex.api_key` and `openalex.api_key_cmd` configure an optional
  OpenAlex API key**, resolved through the same ladder as the tracker tokens,
  with `ACCELERATOR_OPENALEX_API_KEY` and `ACCELERATOR_OPENALEX_API_KEY_CMD`.
  `accelerator config help` now lists every recognised key.
- **Linear pulls can filter by project.** `linear.pull.filters.project` takes
  a list of project names, resolved to ids over the projects linked to the
  teams in scope; an active project wins over archived ones of the same name.
  Jira `pull` blocks still refuse `project`. Adopt it only once everyone
  sharing the config has upgraded: an older binary refuses the key.

- **The Playwright daemon records the phases of its latest request.** Each
  slot now holds a diagnostic `request-phases.json`: when the most recently
  accepted request arrived, when it began loading playwright-core, when its
  Chromium launch began and ended, when its page was ready, and when its
  answer was sent, in epoch milliseconds, so a request that hangs shows the
  phase it is in. A client may send an optional `X-Accelerator-Request-Id`
  header, 1 to 64 characters of `[A-Za-z0-9._-]`, to tie the record to its
  request. The executor sends none, so a real crawl's record has a
  `request_id` of `null`. The executor never reads the file, and a new
  daemon removes its predecessor's. A daemon forked with an IPC channel
  stops, recording `parent-gone`, when its parent disconnects.
- **The Playwright daemon bounds a cold command's browser acquisition.**
  `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS` (default `180000`) bounds
  loading playwright-core, launching Chromium and setting up its page. A
  cold start that outlasts it answers the new retryable error
  `browser-acquisition-timeout`, naming the stage it ran out in, and the
  daemon closes the late browser and keeps running. A cold start whose
  budget runs out while playwright-core is still loading launches no
  Chromium.

- **The browser auth-header path is live: authenticated design crawls now
  produce a login-gated inventory.** In `header` mode the daemon injects
  `ACCELERATOR_BROWSER_AUTH_HEADER` on requests whose origin matches the crawl's
  declared location and strips it on every cross-origin request, enforced in
  code. Header mode now requires **both** `ACCELERATOR_BROWSER_AUTH_HEADER` and
  the new `ACCELERATOR_BROWSER_LOCATION` (the crawl's `[location]`, which keys
  the allowlist); `design resolve-auth` refuses a header set without a location.
  A live credential may now be set. The client reads both from its own
  environment and injects them into the loopback request body, never onto a
  process argument vector, and the long-lived daemon's environment carries
  neither.

- **A new `accelerator design` command family replaces the bash helpers behind
  the two design skills.** `design validate-source`, `resolve-auth`,
  `scrub-secrets`, `notify-downgrade` and `audit-cue-phrases` cover what five
  `skills/design/**/scripts/*.sh` scripts did, and `design executor` replaces
  the Playwright launcher (`run.sh`) so the delegation chain is CLI → Node with
  no shell in between. The two metadata helpers retire into
  `accelerator corpus metadata derive`.

- **The Playwright runtime is vendored, so a design crawl needs no system
  Node.** `runtime` and `hybrid` inventory crawls run against a driver bundle
  and a headless-Chromium browser the release publishes under the project's
  signing key and the launcher materialises on demand — replacing the
  `ensure-playwright.sh` bootstrap, its `npm install` and the `Node >= 20`
  prerequisite. `accelerator cache verify|repair|ensure|prune` manage the
  materialised trees; `design.browser_path` (a personal-level key) points the
  crawler at a browser you already have; and `design notices` lists the bundled
  redistribution notices.

- **A new `accelerator work` command family replaces the bash work-item
  lifecycle scripts.** `work create`, `show`, `resolve`, `diff`, and `update`
  cover the full create/read/resolve/diff/update lifecycle for work items,
  alongside the `template-hints`, `id canonicalise`, and `id next` utility
  subcommands the skills that orchestrate them rely on. These replace eight
  `skills/work/scripts/work-item-*.sh` scripts and the shared library they
  depended on.
- **The CLI can be run from an ordinary terminal.** A new `SessionStart` hook
  keeps a fixed path inside the plugin's data directory pointing at the current
  installation's launcher, so a symlink you create once on your `$PATH` keeps
  working across plugin upgrades. Setup, platform support and the trust-chain
  caveats are documented under Terminal Invocation in the
  [Internals](https://atomicinnovation.github.io/accelerator/internals/) page.

- **`ACCELERATOR_JIRA_ALLOWED_SITES` supplies the Jira allowlist from the
  environment.** Entries are split on commas and whitespace.
- **A `notice:` line reports a consent key taken from the environment.** It
  names the variable that decided the value, and for `jira.allowed_sites` the
  value itself.
- **Session start warns about consent keys.** The `SessionStart` summary
  names every consent key set in `.accelerator/config.md` and a
  `config.local.md` that is tracked by version control or whose tracking
  cannot be determined, in both the start-of-session message and the session
  context. The launcher checks tracking itself, so the warning appears in every
  session, offline included, and a repository it cannot read counts as
  undetermined.
- **A consent keys reference.** `/accelerator:configure` lists the six
  consent keys, the rule they share, and every refusal code they can report
  with its remedy. The configuration, research, collaboration and visualiser
  docs link to it.

- **Tracker-owned work item IDs.** Setting `work.id_pattern: "{tracker}"`
  with `work.integration` set to `jira` or `linear` makes the tracker's key
  the item's `id`, filename and H1, so `meta/work/PP-760-search.md` carries
  `id: "PP-760"`. Until the tracker confirms an issue, the item is a draft at
  `meta/work/drafts/draft-xxxxxx-<slug>.md`. `{tracker}` must be the only
  token in the pattern, and an escaped brace such as `{{tracker}}` is
  refused, since literal text may not hold a brace.
- **Drafts are promoted on sync.** `work sync` creates each draft's issue and
  retires the draft ID onto its key, renaming the file, recording the old ID
  in a new `aliases` field and rewriting references across `meta/`.
  `--no-promote` skips promotion. A draft that stays local is reported as
  `not-promoted` with its reason.
- **`work promote <DRAFT_ID> [--adopt <KEY> | --create]`.** Promotes one
  draft. `--adopt` binds it to an existing issue after checking the tracker
  holds it, and `--create` accepts the risk of a duplicate when an earlier
  create's outcome is unknown.
- **`work create-batch --manifest <json> [--push]`.** Creates a batch of
  items, parents before children, linking each child to the ID its parent
  took. A pushed batch is journalled under
  `.accelerator/state/batch-journal/`, so rerunning it after a failure creates
  only the entries it never reached. `extract-work-items` now creates its
  items through this command, with a single push offer.
- **Sync follows key changes made on the tracker.** When an issue moves
  project or team, sync updates the item's `external_id`, and under
  `{tracker}` retires its `id` onto the new key.
- **Drafts in the visualiser.** Drafts in `meta/work/drafts/` appear as work
  items, with a "Draft" badge on the kanban card and in the library list.
  `work list` shows them as `draft`.
- **Re-key work items onto a changed ID pattern.** `accelerator work rekey
  [--preview [--from-key <KEY>]... | --discard] [--per-item-reads]` gives
  every work item an `id` in the shape `work.id_pattern` describes, renaming
  its file, adding the old `id` to `aliases` and rewriting references across
  every corpus root. Under a `{key}` pattern every item keeps its number and
  its key, so items written with `--project` are left as they are; the
  preview names each other key, and `--from-key` re-keys that key's items
  onto `work.key`, as after renaming the key.
  `--preview` records the mapping, which the next apply re-keys exactly; an
  interrupted run finishes when run again, and `--discard` drops a previewed
  run or one a revert has undone. It refuses over uncommitted corpus changes
  unless `ACCELERATOR_FORCE=1` is set. `/accelerator:rekey-work-items`
  previews, asks which other keys to re-key onto `work.key`, then applies or
  discards.
- **A topic-research report template.** `topic-research-report.md` is the
  skeleton for a standalone answer to one question asked of a set:
  `kind: report`, its `question`, `rounds_covered` and `coverage`, and an
  Answer, Coverage, Gaps and Sources body.
  `templates.topic-research-report` points it at a project's own file, as
  the other topic-research keys do. A manifest may now record an optional
  `report_count`.
- **`BAD-EXTRA-VALUE` flags an extra outside its closed vocabulary.** A
  report's `coverage` must be `answered` or `partial`; any other value fails
  `corpus frontmatter validate` with `BAD-EXTRA-VALUE`, as a `status` outside
  its vocabulary fails with `BAD-STATUS`.
- **`accelerator research topic report-path SLUG QUESTION`** prints the absolute
  path a new report on the question takes: `reports/<question-slug>.md`, cut
  before the word that would pass 60 characters, or at 60 when that would leave
  40 or fewer. When that name is taken, it appends the first free `-2`, `-3`, …
  suffix to the cut slug. It writes nothing, and exits `1` with
  `E_TOPIC_RESEARCH_QUESTION` for a missing or blank question.
- **`accelerator research topic counts SLUG`** prints the round, finding and
  report counts a set's files give beside those its manifest and synthesis
  record, whether they agree, and a fixed sentence for each disagreement.
- **`accelerator research topic consultable SLUG`** judges whether a set may be
  consulted: its status, its freshness, whether its brief and outline were
  read and whether every outline pair is answered, in that order. It prints
  the first gate that fails, or the findings and reports to read and the
  outline's highest round.
- **`accelerator research topic node` answers an offered node's context.**
  `accelerator research topic node SLUG --run RUN --node STEM:LINEAGE` prints
  the question, lineage, level, follow-up cap, known questions, id and path a
  `conduct` run offered one node with, plus its search budget for a `web`
  node. It answers only for the run's current offered batch, from the
  snapshot the run's ledger took at the offer, and writes nothing. The
  research guard permits it to the researcher, and keeps every other
  `research topic` subcommand blocked.
- **`/accelerator:research-topic ask SLUG QUESTION`** answers a question from a
  synthesised, fresh, fully conducted set in conversation. It states its
  coverage as `answered`, `partial` or `unanswered`, naming the sources and
  tiers behind each part, and for a partial or unanswered question proposes a
  new outline round, which it appends and reopens the set for only on
  confirmation. Before calling a part a gap it reads the level notes behind the
  findings bearing on it, so a source a composed finding left out still counts.
  Claude Code keeps a skill's grant only until your next reply, so the commands
  `ask` runs after one ask for permission, and a headless session denies them.
  Adding `Bash(accelerator corpus metadata derive)`,
  `Bash(accelerator corpus frontmatter validate *)`,
  `Bash(accelerator research topic consultable *)` and
  `Bash(accelerator research topic counts *)` to your allow rules avoids that.
- **research-topic grants a `Read` of the citing-once rule**, scoped to its
  directory in the plugin, so `synthesise`, `ask` and `report` read the rule
  without a permission prompt.
- **`accelerator corpus metadata derive` prints an `Author:` line**: the
  checkout's configured `user.name`, from jj inside a jj repository and from
  git otherwise, omitted when none is set. A skill fills `author` from it
  rather than running a VCS command of its own.
- **`/accelerator:research-topic report SLUG QUESTION`** answers a question
  from the same kind of set as `ask`, then, once you accept, writes
  `reports/<question-slug>.md` with its `coverage` (`answered` or `partial`),
  its answer, its gaps and every source behind them, and records it in the
  manifest's `report_count`. It lists any existing report asking the same
  thing, so you can rewrite that one in place instead, and a reply that
  chooses an option may also name relationships for the report's
  `relates_to`. As with `ask`, the commands it runs after a reply ask for
  permission, and a headless session denies them; the same four allow rules
  avoid that.
- **implement-plan keeps a decision log and commits by concept.** It appends
  a `## Decision Log` to the plan it implements, with an entry for every
  choice a reasonable engineer could have made differently: the
  alternatives, why, what it costs and an anchor where the code enforces it.
  Entries are append-only; a changed decision supersedes the old entry. With
  your consent, asked once, it commits each concept as its tests go green,
  naming the decisions in a `Decisions:` trailer, and otherwise once per
  phase. It never amends, squashes or rebases.
- **`GET /api/sets/{type}/{setId}` serves a set whole.** For a topic
  research set or a design inventory, the visualiser returns the set's root
  and every member in one response, members in set-relative path order. Each
  document carries its set-relative path, title, frontmatter and etag, but no
  body; each asset carries its set-relative path, size and modification
  time. `setId` is the root's frontmatter `id`, or else the set directory's
  name; when two sets share an `id`, each takes its directory's name, as the
  library does. The set carries `views`, a link to each view the set's
  owning context presents of it, as `{ name, href }`: always present,
  ordered by name, and `[]` for a set type with no view. An unknown doc
  type returns 400; a doc type that is not a set type, or an unknown
  `setId`, returns 404.
- **`GET /api/sets/{type}/{setId}/views/{name}` serves a set's view.** The
  set's owning context presents it as a set page document: the set page's
  header, banner, sections and open-member presentation as data, which
  the visualiser serves without knowing the set's type. It holds no member
  body, and is derived per request from the set as it stands; a member
  whose lines it replaces carries the etag of the body those lines count
  in, so a renderer can tell when the body has since changed. A topic
  research set's `topic` view is its topic page. An unknown doc type
  returns 400; a doc type that is not a set type, an unknown `setId`, or a
  view the type does not present returns 404.

### Changed

- **The visualiser's refused frontmatter write names kanban items.** A
  `PATCH /api/docs/{path}/frontmatter` to a document outside the kanban now
  returns 400 with `{"error": "only kanban items are writable"}`, not
  `"only work-items are writable"`. Any doc type the kanban shows takes
  frontmatter writes; work items are still the only built-in one.
- **The visualiser serves only a set's documents from inside its
  directory.** `/api/docs/{path}` now returns 404 for any file in a topic
  research set or design inventory other than the set's root and member
  documents: a screenshot, a prototype file or a dot-prefixed working file,
  for instance. It also returns 404 for a file in a directory that holds no
  set root, and for any directory, which used to fail with 500. A case variant
  of such a path, or one reached through a symlink, is refused too.
- **Visualiser search finds a topic research set's member documents.** A
  brief, outline, synthesis, finding or report is matched on its own title,
  file name and first paragraph, and its result opens the set. The type
  listing, counts and lifecycle still show one entry per set.
- **The visualiser follows a set's members and screenshots live.** Adding,
  editing or removing a topic research set's member document or a design
  inventory's screenshot now sends a change event, where only a set's root
  did before, and a set renamed into place or a screenshot renamed only in
  case reads as one change. A set's changes share one activity row, for its
  root, which keeps the root's last action, and the activity feed now shows
  the rows the server recorded, the application's own edits included. A
  set's latest change counts a removed member or screenshot from when it was
  seen gone.
- **A finding stem for a long question is cut at a word.** A question slug
  over 60 characters is now cut before the word that would pass 60, or at 60
  when that would leave 40 or fewer, as a report's name is. Findings already
  written keep their names, since a finding is matched by its frontmatter
  `question`. A pair whose depth research was interrupted part-way keeps a
  `<stem>.levels/` tree under the old stem, which `conduct` no longer finds,
  so it researches that pair again from the start; the old tree stays on disk
  and can be deleted once the pair is researched again.
- **`conduct` researches a profile a repeated question adds.** A question
  asked again in a later round with a profile its first asking did not name
  now plans that pair under the first asking's index, where it was never
  planned, so `ask` and `report` refuse the set until it is conducted.
- **`visualiser.idle_timeout` is parsed by `jiff`, not `humantime`.**
  `humantime` is unmaintained (RUSTSEC-2026-0542). Hours, minutes, seconds
  and smaller units read as before, and a day or week counts as 24 hours or
  7 such days. A month or year, whose length depends on a date, and a
  negative duration are now refused at boot, where `humantime` read a year
  as 365.25 days.
- **Sync state that belongs to one machine is ignored.** `accelerator config
  init` and migration `0011` ignore
  `.accelerator/state/{retirement,sync}-recovery/` and every integration's
  `pending-push/`, `conflicts/` and `adopted/`; a symlinked recovery directory
  is now refused, retirement's included.
- **Paths with `..` through a not-yet-existing directory are refused** by
  every store read and write, and "not writable" errors from `work` and
  `config` writes and locks now end with the operating system's reason.
- **Refused pending pushes are settled by an order.** Their refusals name a
  reason token and no longer suggest removing the marker; instead
  `--resolve <id>=adopt:<KEY>` links an existing issue and
  `--resolve <id>=create` discards the marker and creates one.
  `--discard-kept-edits <id>` removes an item's kept recovery copies.
- **The `work sync` report gains records.** A
  `#\tunidentified\t<path>\t<kind>` record (`unreadable`, `undecodable`,
  `malformed`, `no-frontmatter`, `no-id`), a
  `#\tkept-edits\t<id>\t<kind>\t<item-path>\t<copy-path>` record
  (`this-run`, `earlier`, `unrecorded`), a
  `#\tstale-dossier\t<id>\t<dossier-path>` record, a
  `#\tadopt\t<id>\t<KEY>\t<title>` record and the row actions `adopt` and
  `relink`; `#\tdiscovery` gains `skipped\tincomplete-corpus` and
  `skipped\tpending-push` (no new remote issue is imported while a pending
  push is unresolved), and `#\tdetail` keeps its meaning. Every record field
  of `work sync`, `work promote` and `work create`/`create-batch` output is
  now sanitised to one line.
- **`work canonicalise-id` and `work next-number` are now
  `work id canonicalise` and `work id next`.** Renamed during the prerelease,
  with no alias: the old names run nothing, name their replacement on stderr
  and exit 2.
- **`E_PATTERN_OVERFLOW` names the item at the cap.** When `work create` or
  `work id next` runs out of numbers because an item holds the cap, the
  refusal names that item's file and, when a lower number is free, suggests
  moving the item to it before archiving or widening the pattern.
- **Jira pulls write Markdown.** `work sync` renders a Jira description to
  Markdown where it wrote the raw ADF JSON. A conflict over a description with
  no Markdown form writes a dossier carrying `reason: remote-unrenderable` and
  a `cause:` line naming the content to change, and offers only `local` or
  `skip`.
- **Jira links to any scheme that runs no code are kept.** `jira show`, `jira
  search --render-adf` and `work sync` pulls render links such as `slack://`
  and `ftp://` as Markdown links, where they showed bare text; only
  `javascript:`, `vbscript:` and `data:` links are still dropped, now also
  when tabs, line breaks or leading control characters disguise the scheme. A
  `work sync` over a description linking to one of those three refuses it as
  unrenderable rather than deleting the link on the next push.
- **`ACCELERATOR_FORCE` replaces `ACCELERATOR_MIGRATE_FORCE`.** Set
  `ACCELERATOR_FORCE=1` (or `true`) on the one `accelerator migrate`
  invocation to bypass its dirty-tree pre-flight; `0`, `false` and an empty
  value do not force. A forced run now lists the uncommitted paths it skipped
  on stderr. `migrate` still honours `ACCELERATOR_MIGRATE_FORCE` under its
  old non-empty rule, printing a deprecation notice to stderr whenever it is
  set.
- **Commands that allocate or retire IDs serialise on one lock.**
  `work sync`, `work promote`, `work create`, `work create-batch`,
  `work id next`, `work id check` and `work update --push` wait for one
  another, saying on stderr which command they are waiting for, and give up
  after 60 s with `E_IDENTITY_RUN_BUSY`. Each refuses with
  `E_REKEY_IN_PROGRESS` while a re-key is unfinished. `work id next` now
  writes its lock under `.accelerator/state/locks/`. Upgrade every session
  before re-keying: an older binary does not take this lock. A re-key holds
  the create and retirement locks for its whole run, so an older
  `work create`, `work create-batch`, `work promote`, and `work sync`'s
  identity settlement and issue authoring wait behind it; an older
  `work next-number`, and an older `work sync` or `work update --push`
  writing an existing item, are not stopped.
- **`catalogue.json` now records each synced team's states, labels, members
  and projects, plus the workspace labels no team owns.** `init-linear`
  writes a complete entry for the base team and for every team already
  catalogued, never for other teams the credential can see, and includes
  archived states, labels and projects and disabled members. A new
  `baseTeam` points into the `teams` array. The legacy `team` and
  `workflowStates` keys are still written, projected from the base team, for
  one minor release so older binaries keep working. Init and sync now refuse
  to rewrite a catalogue they cannot parse (a merge conflict, a damaged
  entry), naming the recovery: restore it from version control first, and
  delete it only as a last resort.

- **Linear pull filters resolve to ids over every team in scope.** A
  `state`, `label` or `assignee` filter now matches per team in scope — a
  workspace label everywhere — and lowers to ids, so a multi-team `state`
  filter pulls every team's matching issues rather than only the init
  team's. A value no team in scope carries refuses the sync (exit 74) under
  `pull filters could not be resolved:` instead of being dropped or reported
  as a transient failure. Teams whose catalogue entry lacks what the filters
  need are fetched from Linear for the run, and an apply-mode sync may add or
  complete entries in `catalogue.json` for the teams it syncs; a `note:`
  names them.

- **`accelerator linear search` scopes `--label` and `--assignee` to the init
  team, as `--state` already was.** An unknown or ambiguous filter value now
  exits 89 instead of returning an empty result, and `--state` with no
  catalogued team exits 77 instead of 78. A `--text`-only search with no
  catalogued team still runs workspace-wide.

- **A credential refusal falls through to the next source.** A failing
  `ACCELERATOR_*_TOKEN_CMD`, a refused command, or a token carrying a control
  character is now reported as a `warning:` and the next credential is tried,
  instead of failing at once. It is fatal only when nothing usable remains.
  GitHub now rejects a token carrying a control character too.
- **An undeterminable tracking status refuses personal credentials.** When
  whether `config.local.md` is tracked cannot be determined, its token
  commands and plaintext tokens are refused, each naming the environment
  variable that still works (`GH_TOKEN` for GitHub). It used to be treated as
  untracked.
- **The `notice:` line covers command keys.** A token command taken from the
  environment prints `notice: <key> taken from <variable>`, and never prints
  the command.
- **A GitHub personal `token_cmd` beside a team `token_cmd` now runs**, with
  an `E_CONSENT_KEY_TEAM_LEVEL` warning. It used to exit 2.
- **`ACCELERATOR_DESIGN_BROWSER_PATH` prints a `notice:` line** naming the
  path, and a refused environment value falls through to the personal
  `design.browser_path` with a warning.
- **The Playwright daemon's wall clock starts once the page is ready.**
  Page setup now counts against the browser acquisition budget rather than
  the wall clock, so a page setup that stalled, which answered
  `wall-clock-exceeded` after 300 s + 2 s and stopped the daemon, now answers
  the retryable `browser-acquisition-timeout` after 180 s by default, and the
  daemon keeps running. `wall-clock-exceeded` keeps its documented
  condition; only the point its budget starts from has moved.
- **The Playwright daemon's state is kept per browser.** Each browser's
  daemon has its own slot beneath `inventory-design-playwright/`, `bundled`
  or `custom-<digest>`, so changing `design.browser_path` spawns a daemon for
  the new browser and leaves the previous one to idle out. A symlinked
  `inventory-design-playwright` directory or slot now fails the launch,
  naming the path, which can be removed when no crawl is running; a symlinked
  tmp base is still supported. State files an earlier version left directly
  under `inventory-design-playwright/` are no longer read and can be deleted.

- **`accelerator corpus frontmatter print-schema` emits every schema row.** It
  drops its `optional_extras` bank and gains `rows`, one object per schema row
  carrying its template, extras (required, optional, and those whose empty
  list is a value, separately), status vocabulary and linkage keys.

- **`accelerator research topic outstanding` matches questions after
  Unicode compatibility folding.** Questions that differ only by forms such as
  fullwidth punctuation are treated as the same, so a finding for `A？`
  answers the outline item `A?`.

- **The research guard admits only an indexed finding stem, and confines a
  `composer` role beside the researcher.** A confined write must name
  `findings/<nn>-<name>.md`, whose stem is ASCII digits, a `-`, then only
  `[a-z0-9-]`. The researcher may also write level notes,
  `findings/<nn>-<name>.levels/<lineage>.md`. The composer
  (`accelerator:composer`, or the name `agents.composer` configures) may
  write findings only and run no commands, the fetch included.

- **The research guard permits the researcher its template commands.** Beside
  `accelerator research fetch …`, a researcher may run exactly
  `accelerator config template topic-research --kind finding` and
  `accelerator config template topic-research --kind level-note`, with
  nothing before or after them. The composer still runs no command.

- **`conduct`'s researchers fetch their own templates.** A researcher's
  prompt carries no template: it runs the
  `accelerator config template topic-research` command its outputter names,
  `--kind finding` or `--kind level-note`. An `agents.researcher` override
  must run that command; an `agents.composer` override still receives the
  finding template inline. `conduct` runs the finding command, and above
  depth 1 the level-note command, before its first plan, so a missing or
  unreadable template it will fill, or a denied command, stops it before any
  spawn. A configured template path that does not exist falls
  back to the default, and `accelerator research topic outstanding --start`
  names the template among its `warnings`, which `conduct` reports before
  spawning. Composers fill the finding template `conduct` read before its
  first plan; `conduct` reads it again before each batch holding a compose
  pair, and its summary warns when it changed mid-run. `research-topic`'s
  spawns inherit its
  `Bash(accelerator config template *)` grant; a skill that spawns them
  without such a grant needs `Bash(accelerator config template
  topic-research --kind finding)` and `Bash(accelerator config template
  topic-research --kind level-note)`.

- **`research-topic` grants only the config reads it runs.** Its
  `Bash(accelerator config *)` rule becomes one rule each for `config
  agent`, `agents`, `context`, `get`, `instructions`, `path` and
  `template`, so no spawn inherits a grant for `config set` or
  `config init`, even when the research guard cannot run. Its
  `Bash(accelerator research topic *)` rule likewise becomes one rule each
  for `consultable`, `counts`, `end-run`, `node`, `outstanding` and
  `report-path`, so a `research topic` subcommand added later reaches no
  spawn unasked.

- **`conduct`'s node researchers query their own context.**
  `accelerator research topic outstanding`'s node entries no longer carry
  `question` or `known_questions`. A node's researcher is given the set's
  slug, the run id and its spawn ref, and reads its question, known
  questions, id, path and search budget with
  `accelerator research topic node`, so its prompt stays the same size at
  every depth. The level-note outputter, which every node researcher is
  handed, says how to run that query and how to report a denied or failed
  one, so an `agents.researcher` override that follows it runs the query
  when given a spawn ref. The web profile resolves `{search budget}` as the
  query's `search_budget`, else an injected budget, else none, so an
  override that follows its profile keeps to the run's search quota.
  `research-topic`'s spawns inherit its
  `Bash(accelerator research topic node *)` grant; a skill that spawns them
  without it needs that rule.

- **A configured `research.topic.depth` above 1 takes effect.** It was
  dormant until now: a team or personal `depth: 3` runs up to 13 researchers
  and a composer per (focus area, profile) after upgrading. A configured
  depth above 10 clamps to 10 with a warning.

- **`accelerator config get` now resolves the built-in default and takes its
  override as a `--default` flag.** A key unset at both levels and resolved
  across levels (no `--level`) returns its built-in catalogue default rather
  than an empty line, and the caller override moves from a bare positional
  (`config get <key> <default>`) to `config get <key> --default <value>`. A
  non-empty `--default` still wins over the built-in default; an empty
  `--default ""` falls through to it, matching `config path`. A single-level
  read (`--level`) applies no built-in default, and `--fail-safe` is unchanged
  (a read failure still suppresses to empty and exits 0). This is a breaking
  change to the CLI grammar; the in-repo callers are updated in the same
  release.

- **`design validate-source` narrows what it accepts.** Host reachability is
  now decided by parsing the host as an address rather than by matching it with
  regular expressions, which closes several routes to an internal endpoint that
  previously read as public. Two classes of change:
  - **Recoverable with `--allow-internal`**: IPv4-mapped and IPv4-compatible
    IPv6 forms (`::ffff:10.0.0.1`, `::169.254.169.254`), IPv6 unique-local
    (`fc00::/7`) and site-local (`fec0::/10`), carrier-grade NAT
    (`100.64.0.0/10`), the documentation ranges (`192.0.2.0/24`,
    `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`, `3fff::/20`),
    benchmarking `2001:2::/48`, any IPv6 address outside global unicast
    (`2000::/3`) such as discard-only `100::/64` and local-use NAT64
    (`64:ff9b:1::/48`), and the 6to4, Teredo, NAT64 and IPv4-translated
    (`::ffff:0:a.b.c.d`) transition encodings, classified on the address they
    carry.
  - **Refused with no flag that recovers them**: decimal, hexadecimal and
    zero-padded octal IPv4 encodings (`2130706433`, `0x7f000001`,
    `0177.0.0.1`, `127.0.0.01`), including a non-first octal octet. Rewrite the
    location in dotted-quad form. The unspecified address (`0.0.0.0`, `::`) is
    also refused outright, since it names no host.

  Two things were **widened**, needing no flag where they previously did: the
  whole of `127.0.0.0/8` and `::1`, and `::ffff:127.0.0.1`, which unwraps to a
  loopback address.
- **`design scrub-secrets` and `design audit-cue-phrases` split usage error
  onto exit 2.** The scripts they replace conflated a malformed invocation with
  a domain rejection on exit 1. A path naming no readable file is now exit 2; a
  document that was read and rejected stays exit 1.
- **The Playwright daemon now requires a request token.** It is generated per
  daemon, recorded in the already-`0600` `server-info.json`, and required from
  the daemon's first accepted connection. A loopback socket is not a uid
  boundary, so this closes a different local user on a shared host, and CSRF or
  DNS rebinding from the pages a crawl visits. It does not defend against a
  same-uid process, which can read the token file.

- **Warm `accelerator` invocations are substantially faster** — better than
  halved on macOS, so session start and every skill's live-context command are
  noticeably quicker. The bootstrap now tests the cache directory only on a
  cold start; a `noexec` cache directory still fails with the same named error,
  and a cache directory populated once may afterwards be read-only for warm
  invocations (dispatching a subcommand to a separate binary needs it
  writable only on a cold dispatch — a first use of that subcommand, the first
  run after a version bump, or a run where the cached copy fails
  re-verification).
- **Interactive option panels replace typed confirmations across 15 skills.**
  All `y/n` typed gates, plain-text "Shall I proceed?" prompts, and numbered
  action menus have been replaced with `AskUserQuestion` panels — the terminal
  presents a labelled option list you select from rather than a free-text prompt
  you type into. Affected skills:
  - **Review flow**: `/review-pr` and `/review-work-item` lens-selection prompts
    ("Yes, use proposed lenses / No, specify which lenses") — previously asked in
    plain text and required a typed reply.
  - **Post-analysis action menus**: `/create-adr`, `/review-adr`,
    `/respond-to-pr`, `/review-plan`, `/stress-test-plan`, `/conduct-spike`,
    and `/extract-work-items` — numbered selection menus replaced by labelled
    button panels.
  - **Binary confirmations**: `/commit` (push confirmation), `/respond-to-pr`
    (post confirmation), `/create-work-item` (push + overwrite gates),
    `/refine-work-item` (decompose challenge, pre-write warning, size change,
    offer review), `/review-work-item` (re-review offer),
    `/stress-test-work-item` (update confirmation), `/update-work-item`
    (date warning + diff confirmation), and `/sync-work-items` (overwrite +
    untracked-pull gates).

- **A design crawl now classifies navigation URLs per request, not only the
  initial location.** A `navigate` or a redirect hop to an internal (private,
  link-local, reserved, unspecified) or plaintext-`http` destination may now be
  refused with a non-retryable `navigation-refused` error where it previously
  succeeded, unless the invocation passed `--allow-internal` /
  `--allow-insecure-scheme`. `links` now reports `same_origin: false` for a
  policy-refused destination, folded into the existing cross-origin skip; the
  `same_origin` field's definition is restated accordingly in `PROTOCOL.md`.

- **A team-level `jira.allowed_sites` warns rather than fails when the site
  needs no allowlist.** Beside an `*.atlassian.net` site it now warns with
  `E_CONSENT_KEY_TEAM_LEVEL` and continues; beside any other site it fails
  with exit 24 instead of 1.
- **The allowlist's refusal codes are renamed.** A tracked personal
  `jira.allowed_sites` reports `E_CONSENT_KEY_TRACKED` (or
  `E_CONSENT_KEY_TRACKING_UNKNOWN` when tracking cannot be determined) instead
  of `E_TOKEN_CMD_FROM_TRACKED_FILE`, and a team-level one reports
  `E_CONSENT_KEY_TEAM_LEVEL` instead of `E_ALLOWED_SITES_FROM_SHARED_CONFIG`.
  Beside an `*.atlassian.net` site a tracked personal allowlist now warns
  where it used to fail. Scripts matching stderr need updating.
- **An insecure `config.local.md` is ignored with a warning instead of
  failing everything.** A symlinked personal config, or one looser than
  `0600`, used to fail every command and the `SessionStart` hook. Its values
  are now not used: team values and the `ACCELERATOR_*` overrides still
  resolve, each command warns once with `E_LOCAL_PERMS_INSECURE`, and it fails
  with that code only when nothing usable remains. Commands that write still
  refuse: `migrate`, `work create`/`update`/`sync`, the Jira and Linear
  commands that write to the tracker or to config, `config set` and
  `config templates eject --force`/`reset --confirm`. `collaboration` exits 2
  instead of 1 when nothing else is usable. `ACCELERATOR_ALLOW_INSECURE_LOCAL`
  and its marker no longer have any effect.
- **A `.MD` file is a work item like a `.md` one.** `work list`, `sync`,
  `promote` and `rekey` read it, as allocation and `work resolve` already
  did. A re-keyed `.MD` item is written back with a `.md` extension.
  `corpus frontmatter validate` and re-key and retirement reference
  rewriting now read a `.MD` file of any doc type, so an invalid `.MD` plan
  newly fails validation; migrations still rewrite only `.md` files.
- **Every `work` command that reads the ID scheme refuses a malformed one
  at start, naming the setting.** `create`, `create-batch`, `id next`,
  `id check`, `resolve`, `list`, `promote`, `rekey` and `sync` refuse a
  malformed `work.id_pattern`, or a malformed `work.key` under a `{key}`
  pattern, as `E_WORK_ID_PATTERN_INVALID` or the new `E_WORK_KEY_INVALID`,
  quoting the value; an invalid `--project` gives `E_WORK_KEY_INVALID` too,
  an empty `--project ""` included, where it gave `E_PATTERN_MISSING_KEY`.
  `work id canonicalise` keeps its own codes. `work list` refuses where it
  fell back to the default scheme. `work create --dry-run` without `--id`
  does not read the scheme, so it still previews under a malformed one.
- **A short full ID is canonicalised through the pattern.** `work list`,
  `work resolve` and `work sync` read `PROJ-42` as `PROJ-0042`, and
  `work id canonicalise v1` gives `v001` under `v{number:03d}`. `work sync`
  treats `X1-0400` and `xy-0400` as IDs.
- **Re-key and retirement treat an ID held at another width as taken.**
  `PP-0042` collides with an item holding or linked to `PP-42`, and under a
  `{key}` pattern with an item holding the legacy `0042`. A re-key whose
  target would read as another item's linked tracker key, because
  `work.key` is the tracker's own key, is refused naming both items, the
  cause and both remedies.
- **The visualiser joins every spelling of a work item.** It matches a
  work item's key ignoring letter case, including when it strips the
  configured key from a dated filename's slug, clusters `PROJ-42`
  references with `PROJ-0042`, and indexes `.MD` items. A `work-item:`
  reference in `parent:` or `related:` now counts as an inbound link. It
  still shows each ID as written, and now shows the ID of an item whose key
  mixes letters and digits, such as `X1-0400`. An item under a pattern with
  literal text, such as `v001`, joins a cluster by its ID. A cluster's
  `clusterKey`, and so its "clustered via" label, is the canonical form
  (`work-item:PP-0042` for an item written `PP-42`), and a work item under
  another key, such as `XY-0400-foo.md`, now gets a slug.
- **Under a bare `{number}` pattern, the visualiser counts only a
  four-digit token as an ID inside a dated filename**, as the pattern's
  width says.
- **The visualiser boots when it cannot read the ID scheme.** Under a
  malformed `work.id_pattern` or `work.key`, including the newly refused
  pattern forms the `### Migrations` entry lists, it serves plans, research
  and every other document, reads no work-item IDs, so nothing clusters or
  links as a work item, and reports the refusal, naming the setting and
  value, in its log, as `problem` (a `summary` and the `items` it lists)
  from `/api/work-item/config` and in a banner above every page. A corpus that needs a re-key, or holds a
  malformed work item, is treated the same way: the visualiser reads no
  work-item IDs from it, as the `work` commands refuse to, and reports why.
  It judges the corpus from the files it already indexes, and once a
  re-key or fix lands it reads the IDs again and clears the banner,
  without a restart.
- **Wiki links reach every ID the configured pattern writes.**
  `[[WORK-ITEM-PP_0042]]` under `{key}_{number:04d}`, `[[WORK-ITEM-v001]]`
  under `v{number:03d}` and `[[WORK-ITEM-MY_PROJ-7]]` under `{tracker}` now
  link, where only `<key>-<digits>` and bare digits did:
  `/api/work-item/config` serves the pattern's `idToken`, which the page
  builds its link grammar from.
- **The visualiser picks up a `.MD` work item's changes live**, as it does a
  `.md` one's, rather than at the next rescan.
- **Two work items sharing an identity key resolve to one of them
  consistently.** The one at the lower path is the item a reference or
  cluster joins, whatever order the files are read in, and removing it
  hands the key to the other.
- **`corpus frontmatter print-schema` rows carry `extra_vocabs`**, an object
  mapping each extra that takes a closed set of values to those values. It
  is `{}` on every row but the report's, which holds
  `{"coverage": ["answered", "partial"]}`. A consumer that reads rows by key
  is unaffected.
- **research-topic takes its counts and freshness gate from the CLI.**
  `conduct`, `synthesise` and `finalise` read the manifest counts from
  `research topic counts` rather than counting files themselves.
  `finalise`'s stale refusal names each mismatch in fixed wording, and
  `synthesise` stamps `rounds_covered` from the counts on disk. `conduct`'s
  planner ignores a `findings/` entry without a numbered index, as the
  counts always have.

- **A relocated `ACCELERATOR_CACHE_DIR` is pruned automatically on cold
  paths**, keeping what a version or tree claim from the last 14 days
  protects, and every version's entries for 14 days after the root's first
  claim. A root is pruned only when it is writable by its owner alone, or
  through the owner's private group, and no directory above it is writable
  by others without the sticky bit. A root shared by several users, sticky or
  not, works as a cache but is not pruned; give each user their own, such as
  `/var/cache/accelerator/$USER`. In a relocated root, `cache prune` also
  removes single-file entries, other artifacts' and platforms' trees, stale
  claims, orphan sidecars and locks, and crash residue.
- **A dispatch whose sub-binary vanishes between lookup and `exec` re-fetches
  it once**, in every cache root.
- **A plugin `bin/trees/` that is a symlink or owned by another user is no
  longer pruned or reaped.**

### Removed

- **`ACCELERATOR_ALLOW_INSECURE_LOCAL` and the
  `.accelerator/allow-insecure-local` marker.** Neither has had any effect
  since an insecure `config.local.md` began to be ignored with a warning, and
  both are now gone from the code. An existing marker is inert and can be
  deleted. On a filesystem that cannot honour file modes, supply personal
  values through the `ACCELERATOR_*` environment overrides.

### Fixed

- **The Playwright daemon's budgets can be set through
  `accelerator design executor`.** `ACCELERATOR_PLAYWRIGHT_IDLE_MS` and
  `ACCELERATOR_PLAYWRIGHT_WALL_CLOCK_MS`, documented as set by the caller,
  were dropped from the environment of the daemon the executor spawns, so
  the daemon always ran with its defaults. The executor now passes both,
  and the new `ACCELERATOR_PLAYWRIGHT_BROWSER_ACQUISITION_MS`, to a daemon it
  spawns; a daemon it reuses keeps the values it started with.
- **`accelerator config template` fences a template that holds a code block
  safely.** The `markdown` fence it wraps a template in is now longer than
  any run of backticks inside, so a fenced code block in a template override
  no longer closes it early and truncates the template a reader takes from
  between the fences.
- **Pushing to Linear no longer turns dotted tokens into links or wrapped
  numbers into lists.** `work create --push`, `work update --push`,
  `work sync` and draft promotion escape each description as
  `linear create` and `linear update` do, so a pushed `crates.io` stays plain
  text and a continuation line holding only `0160.` stays in its paragraph.
  Local files are unchanged. The first `work sync` after the upgrade finds
  each issue Linear already rewrote (see Migrations); run
  `accelerator work update <path> --push` to repair one.
- **New work items always carry `tags`.** `/create-work-item`,
  `/extract-work-items` and `/sync-work-items` (through `work create`,
  `work create-batch` and `work sync`) wrote no `tags` key for an item
  without tags, so it failed `corpus frontmatter validate` with
  `MISSING-BASE-FIELD`. They now write `tags: []`. Run
  `/accelerator:migrate` (migration 0012) to repair items already written
  without it.
- **`/create-work-item` stops on a configuration error from `work resolve`.**
  Only `E_RESOLVE_INVALID` now reads as a topic; any other exit 1, such as
  `E_WORK_ID_PATTERN_INVALID`, is relayed and stops the skill rather than
  drafting an item it cannot write.
- **`migrate` sees uncommitted changes when `.accelerator/` sits below the
  repository root.** Its dirty-tree pre-flight read paths relative to the
  repository rather than the config root, found none under `meta/` or
  `.accelerator/`, and ran over them.
- **Retiring or promoting an item no longer corrupts links to longer file
  names.** A path to the retired file is rewritten only as a whole token, so
  `0041-first.md` inside `ACC-0041-first.md` is left alone.
- **Relative links survive an item moving into or out of `drafts/`.** Links
  written inside `drafts/` follow the moved item, and the moved item's own
  relative links are re-based for its new directory.
- **Pulls into tracked work items land.** A pull takes the item's file lock,
  never writes over a file changed since the run read it, and keeps local
  edits made since the last sync under `.accelerator/state/sync-recovery/`
  until they are merged or deleted.
- **An unreadable pending-push marker stops a create.** `work sync` took a
  marker it could not read as absent and could create a second issue for an
  item whose first create had landed; it now refuses the create as
  `marker-unreadable`.
- **Conflict dossiers are retired only for conflicts an apply run settled**,
  so `--preview`, `--target`, `--pull-only`/`--push-only`, budget-limited
  runs, deferred items and unreadable work files keep the dossiers of
  conflicts they did not settle.
- **Cosmetic rewrites no longer cause pushes, pulls or conflicts.** `work
  sync` compares bodies by meaning, so Linear's re-serialisation and an
  equivalent local rewrite are never a change. A title change is sent alone,
  leaving the description, even over a Jira description the plugin cannot
  display; a local body edit over such a description is a conflict instead of
  a failure. On the first run after upgrading, an item edited locally whose
  body no longer matches the remote is a conflict, resolved once with
  `--resolve <id>=local` or `=remote`; one over a Jira description the plugin
  cannot display writes a `reason: legacy-unrenderable` dossier naming the
  remedies that settle it.
- **`work sync` no longer blanks a tracker issue or a local file's
  frontmatter.** Resolving a conflict with `--resolve <id>=local` on a file
  whose frontmatter did not parse sent an empty title and description, and
  `=remote` wrote empty frontmatter over the file.
- **A local Jira body the converter rejects never matches the remote.** Such
  a body, one holding a `\x1e` or `\x1f` control byte, counted as unchanged
  against a description holding the same text.
- **`work sync --preview` reports a pull's failure.** A planned pull the run
  would fail before writing, such as one over a Jira description with no
  Markdown form, previewed as not applied.
- **`work sync --preview` reports a create the run would fail.** A create
  without a `--resolve` order whose pending-push marker the run would refuse,
  or whose work file it could not use, previewed as a clean create. The
  preview now prints the run's `failed` row and `would fail` line, and exits
  as the run would.
- **`work sync` reports an unsynced item once.** An item it creates or adopts
  in the tracker no longer prints a second `noop\tunsynced` row beside its
  `create-from-local`, `adopt` or `failed` row; scripts that listed unsynced
  items by their `noop` row should read that row instead. A create that
  writes its link into an item still carrying an old baseline entry, then
  fails, no longer marks that entry synced up to the run's start, so the
  next sync still sees the link it wrote. An unsynced item that sync creates
  or adopts no longer draws the "left untouched" warning when its baseline
  entry was written by a newer release.
- **Web researchers write nothing when fetching is denied.** A researcher on
  the `web` profile whose `WebSearch` or `WebFetch` calls are refused, or
  that has neither tool, now writes no finding or level note and reports
  "fetch denied by permissions", as `openalex` and `arxiv` researchers do.
  Before, it wrote a document from memory that `conduct` accepted as
  research. The profile also no longer lets a focus question license
  fetching a URL a page asks for. They also write nothing when Claude
  Code's web search quota runs out, and report "web search quota
  exhausted" instead of writing notes from `WebFetch` or memory.

- **Credential errors name the command key once.** A refused or failing token
  command reported `jira.token_cmd_cmd`; it now names `jira.token_cmd`.

- **`accelerator migrate` resumes stalled runs on jj.** The run base is now
  the parents of the working-copy commit, so `jj status`, edits and
  `jj describe` no longer make a stalled run look stale, and the dirty-tree
  refusal lists the unowned changes that blocked it. A jj run that stalled
  before this upgrade is refused as stale. Check that the listed paths are
  only that run's output, set aside anything else under them, then
  `jj commit -m "partial migration" meta .accelerator .claude` and re-run
  `accelerator migrate --decisions-file <path>` without
  `ACCELERATOR_MIGRATE_FORCE`. `jj undo` reverts the commit.

- **jj dirty-path checks honour the git excludes.** `accelerator migrate`,
  `work sync` and `accelerator vcs status` now skip untracked files that
  `core.excludesFile`, the XDG `git/ignore` or the backing repo's
  `info/exclude` ignore, as `jj status` does. Such files are no longer
  protected by the migrate pre-flight, so track or back them up before
  migrating.

- **jj dirty-path checks honour `snapshot.max-new-file-size`.**
  `accelerator migrate`, `work sync` and `accelerator vcs status` now skip
  new files over the limit, as `jj status` does, including jj's 1 MiB
  default when the key is unset. Such files are no longer protected by the
  migrate pre-flight. Conditional `[[--scope]]` settings apply as they do for
  `jj status`. An invalid value checks every file and logs a warning, shown
  with `ACCELERATOR_LOG=warn`.

- **`describe-pr` lists an unreadable body file under exit 2**, matching what
  `update-body` returns, where it listed it under exit 1.
- **Allocation keeps a pattern's literal text.** Under a pattern such as
  `v{number:03d}`, `work create` writes `v001`, not `001`, and a pattern
  such as `{key}v{number:03d}` continues its sequence as `PPv002`.
- **`work rekey` reads IDs rendered with literal pattern text.** Under the
  current pattern and when moving to another, a repository under
  `v{number:03d}` or `{key}_{number:04d}` is re-keyed, and re-keyed once. An
  ID with more than one digit run outside the current pattern's shape is
  refused by name rather than guessed.

- **The default-root `cache prune` no longer creates tree locks for artifacts
  it never materialised**, except to reap an interrupted materialise's
  residue, and no longer errors when `trees/` is missing. Tree prune never
  follows a pointer outside `trees/`, keeps malformed and newer-layout
  pointers, reclaims a retired layout's unclaimed trees, and reclaims nothing
  when `trees/claims/` cannot be read, where it reclaimed claimed trees.

- **`linear update` changes only the fields it is given.** Without `--title`
  it sent an empty title, which Linear refused; without `--description` it
  sent an empty description, which erased the issue's body. `--assignee-id`
  and `--priority` are now sent, and `--state` joins the same update instead
  of discarding the other flags. Because those flags now reach Linear, an
  update Linear refuses for one of them, such as `--assignee-id ""`, exits 34
  where it used to succeed.

- **Research calls that run at once no longer join lines in their logs.**
  `accelerator research fetch` wrote each line of a service's `requests.log`
  and `contention.log` in two parts, so two calls could leave two entries on
  one line and an empty line after them. Each entry now goes out in one
  write. The spacing of requests was never affected.

### Security

- **The Node bundled for design crawls moves from 22.23.4 to 26.15.1**, which
  clears the 25 published advisories that apply to the Node of earlier
  prereleases. This Node no longer reads `NODE_OPTIONS`, which is meant for your
  own.
- **A retirement record or pending-push marker is checked before it is
  trusted.** A retirement record whose `old`, `new` or `new_external_id`
  holds a character outside the ID alphabet, such as a quote or newline
  that would reach frontmatter, is refused as unreadable, and so is a
  record or marker whose `recovery_dir` is not one directory under
  `retirement-recovery/`. A record an earlier release wrote with such an
  ID, say with a space, blocks both re-key and sync after upgrading; the
  re-key refusal names every such record, and renaming each so it no
  longer ends in `.json`, or moving it out of `retirement-records/`, clears
  the way.
- **`work rekey` validates every path and target in a run plan before
  touching any file**, so a run plan cannot name a path outside the
  repository or a target outside the work directory.
- **`accelerator config dump` hides API-key leaves.** Keys named `api_key` or
  `api_key_cmd` are redacted alongside `token` and `token_cmd`.
- **A version-tracked `config.local.md` is refused for plain credential
  values too.** A tracked personal file supplying a `token` or `api_key` now
  fails with `E_TOKEN_FROM_TRACKED_FILE`, whatever its mode, as a
  `token_cmd` already did: every clone of the repository carries the
  credential.
- **A failed tracking query refuses a personal `jira.allowed_sites`.** When
  a VCS is detected but cannot say whether `config.local.md` is tracked, the
  allowlist is refused with `E_CONSENT_KEY_TRACKING_UNKNOWN` rather than
  admitted, and `.accelerator/` in a subdirectory of a checkout is now
  checked against the enclosing repository.
- **A committed team plaintext token is never used while `config.local.md`
  exists**, including when that file is ignored as insecure.
- **`design.browser_path` must be an absolute path outside the repository.**
  A relative value is refused with `E_EXECUTABLE_PATH_RELATIVE`. A value whose
  canonical target, followed through every symlink, is inside the config
  root, the current workspace or the main repository, or cannot be shown to
  be outside them, is refused with `E_EXECUTABLE_PATH_INSIDE_REPOSITORY`. The
  crawler warns and uses the bundled browser, and launches an admitted value's
  canonical target.
- **A team-level `design.browser_path` is always reported.** It warns with
  `E_CONSENT_KEY_TEAM_LEVEL` even beside a personal value, which used to hide
  the warning, and a personal value from a `config.local.md` that is tracked,
  or whose tracking cannot be determined, is refused.
- **A Playwright daemon runs only the browser it was spawned for.** A daemon
  started with one browser is never reused once `design.browser_path`
  admits another, so a changed or refused value takes effect on the next
  crawl rather than when the running daemon idles out.
- **The `research-topic` researcher is confined.** A `PreToolUse` hook,
  `accelerator research guard`, limits every subagent of the configured
  researcher type to running `accelerator research fetch`, the node query
  `accelerator research topic node` and its outputters' two
  `accelerator config template topic-research` commands, and to writing
  findings and level notes under the research topics directory. The
  configured composer may write findings only, and run no command. Its command matching follows
  Claude Code's own `Bash(…)` rule matching, measured per release, and also
  blocks any `$` expansion and input redirection, which could otherwise read
  an environment secret back or send it to another host. Point
  `agents.researcher` only at a dedicated agent.
- **The research guard blocks a subagent's call it cannot judge.** When the
  configuration cannot be read, the guard cannot tell which agents
  `agents.researcher` and `agents.composer` name, so it blocks every
  subagent's `Bash` and write call with `E_RESEARCH_GUARD_UNJUDGED` rather
  than let a configured researcher run unconfined. A call with no working
  directory is blocked the same way. `accelerator:researcher` and
  `accelerator:composer` are still confined by name without the
  configuration.
- **`catalogue.json` now records the name, display name and email of every
  member of a synced team, and the file is committed to the repository.**
  Anyone with read access to the repository can read them.

- **An apply-mode sync may catalogue, and so commit the members of, any
  Linear team that owns a tracked work item.** Each team is confirmed by
  looking up one of its items in Linear first, but a leftover `external_id`
  from another tracker whose identifier also exists in Linear is
  indistinguishable from a Linear one. The `note:` names every team recorded,
  so review it before committing `catalogue.json`.

- **Per-request classification of navigations and followed links.** The
  reachability + scheme verdict that guards a crawl's initial location is now
  applied to every `navigate` (initial URL and every redirect hop) and every
  `links` destination, aborting a refused request before its fetch via a
  Playwright route handler. Scope is explicit: it covers navigations and
  redirects, **not** page subresources (`<img>`, `<script>`, XHR/`fetch`) and
  **not** DNS rebinding — a hostile page can still reach an internal or metadata
  address through a subresource or a rebased hostname, so this is not end-to-end
  SSRF closure. A single language-neutral vector corpus holds the Rust and the
  new JavaScript classifier to identical cases.

### Migrations

- **The first `work sync` after the upgrade finds the issues a tracker
  already rewrote.** It reads every linked issue once, compares its stored
  description with the local file, and records the result in
  `last-sync.json`. Each issue whose text changed meaning, such as a
  `crates.io` Linear turned into a link, is reported as `still rewritten on
  push` and flagged by `work list`. Repair each with
  `accelerator work update <path> --push`. That one sync makes a request per
  linked item; later syncs read only what changed.
- **Everyone who syncs a repository should upgrade together.** Any baseline
  write by an earlier release — `work sync`, `work update --push`,
  `work create --push`, promotion or rename — drops every `rewritten_on_push`
  mark and every unknown key in the committed `last-sync.json`, though no
  item's sync state. An earlier release also still pushes descriptions to
  Linear unescaped, so it corrupts them again without any warning. The next
  `work sync` by this release reads and judges each item an earlier release
  wrote; a rewrite accepted with `--accept-rewrite` must be accepted again.
- **After upgrading, check the work items with `accelerator work list`.**
  It lists them and warns when the corpus would be refused, or refuses
  with `E_WORK_ID_PATTERN_INVALID` when `work.id_pattern` itself must be
  edited (see below). A corpus an earlier release accepted is refused when
  an item's `id` is off `work.id_pattern`, such as after a width-only
  change, a switch to `{tracker}`, a skipped migration 0002 that left `id`
  fields, or an unpadded legacy `id`, and when a file's IDs cannot be read.
  - On `E_REKEY_REQUIRED`, follow the printed remedy: `/rekey-work-items`,
    after any fix by hand it names for an item re-key cannot read.
  - Should re-key refuse with `E_REKEY_SYNC_UNFINISHED` or
    `E_REKEY_PENDING_PUSH`, run `accelerator work sync` first. A retirement
    record an earlier release wrote with an ID outside the ID alphabet
    blocks both: rename each record re-key names so it no longer ends in
    `.json`, or move it out of `retirement-records/`.
  - On `E_WORK_ITEM_MALFORMED`, apply the fix printed beside each file it
    lists: a rename, an `id`, re-saving it as UTF-8, or moving it out of
    the work directory.
- **Run `/accelerator:migrate` (migration 0011) to ignore machine-local sync
  state.** Settle any tracked pending-push markers with
  `--resolve <id>=adopt:<KEY>` or `=create` before untracking what it names.
  Move a team-config `paths.work` or `paths.integrations` outside the
  repository into an untracked `.accelerator/config.local.md`, or sync
  refuses with `74`.
- **Run `/accelerator:migrate` (migration 0012) to add `tags: []` to work
  items written without it.** It inserts one line, before `last_updated`
  or at the end of the frontmatter, changes nothing else, and realigns
  the sync baselines of the items it repairs. It leaves alone, and names
  with the fix each needs, any file that is not UTF-8, whose frontmatter
  doesn't parse or isn't a YAML mapping, whose `tags` key is spelled
  unusually (such as `"tags":`), or whose repair would change another
  value. Like the `work` commands, it refuses an unsafe `paths.work`
  (absolute, or holding `..`) and uses `meta/work` for an empty one.
  Upgrade everyone who writes work items before running it. `accelerator
  corpus frontmatter validate` reports any item still without `tags` as
  `MISSING-BASE-FIELD`. To repair items written without it afterwards, run
  `accelerator migrate --unapply 0012-backfill-work-item-tags` (which
  removes 0012 from the applied ledger so it runs again), then
  `/accelerator:migrate`.
- **A `work.id_pattern` the grammar now refuses must be edited.** Literal
  text holding a character other than an ASCII letter, digit, `.`, `_` or
  `-` (such as a space, `'`, `$`, or a `{` or `}` written as `{{` or `}}`),
  a digit beside `{key}` or `{number}` (such as `v2{number:03d}`), a width
  over 19 digits or a repeated token is refused by every `work` command that
  reads the ID scheme, and reported by the visualiser at boot, with
  `E_WORK_ID_PATTERN_INVALID: work.id_pattern '<value>': <reason>`.
  Migration 0002 reports the same for such a `{project}` pattern when legacy
  items remain to rename. Edit the pattern as the reason directs, then run
  `/rekey-work-items`: until every item's `id` is in the edited pattern's
  shape, `work create`, `create-batch`, `id next`, `id check`, `resolve` and
  `promote` refuse with `E_REKEY_REQUIRED`. Finish or discard an interrupted
  re-key before upgrading: a run plan recorded under such a pattern cannot
  be read (`E_REKEY_PLAN_UNREADABLE`), and the new
  binary can only set it aside with `accelerator work rekey --discard`.
- **The first sync rewrites `last-sync.json` under digest recipe 1.** Every
  entry the run classifies is rewritten in one large diff, with no work-item
  file changed and nothing sent to the tracker; commit the result. A Jira file
  that is exactly what an earlier pull wrote for the current remote migrates
  as it is, while one holding raw Jira ADF that has since changed is reported
  as a conflict. A title line an earlier pull left above a description stays
  as ordinary text. An earlier release still reads the rewritten file, but its
  writes strip the recipe-1 keys and the next sync under this release adds
  them back, so a team should upgrade together to avoid churn in
  `last-sync.json`.
- **No manual step for the Linear catalogue.** An existing `catalogue.json`
  reads as incomplete entries, and filtered pulls fetch what they lack. The
  first apply-mode sync whose pull runs completes every synced team's entry
  and re-derives synced teams from tracked items; commit the result.
- **A Linear pull filter that cannot be resolved now refuses the sync with
  exit 74.** Before, an unknown `state` exited 5 with "cut short… retry", and
  an unknown `label` or `assignee` was silently tolerated.
- **A Linear `assignee` filter must name a member of a team in scope.** A
  user who has left the team, or who assigns work without being a member, now
  refuses the sync. Use a current member, or widen the scope.
- **A project that overrides `topic-research-level-note.md` should add a
  `search_budget` line after `depth`.** Web level notes record their search
  budget there; the field is optional, so an override without it still
  writes valid notes, but they do not record the budget.
- **Add `report_count: 0` to an overridden manifest template.** A project
  that overrides `topic-research-manifest.md` adds the line after
  `finding_count`, so the sets `brief` starts record their report count from
  the outset. The field is optional, so an override without it still writes
  valid manifests.
- **Rename research documents to their exact names.** In the default
  topics directory, find entries whose extension is not lower-case `.md`
  with `find meta/research/topics -iname '*.md' ! -name '*.md'`, and a
  brief or outline whose stem differs in case with `find
  meta/research/topics -mindepth 2 -maxdepth 2 \( -iname brief.md -o
  -iname outline.md \) ! -name brief.md ! -name outline.md`. For each set
  found, `accelerator research topic counts SLUG`, which writes nothing,
  names every misnamed finding, level note and report with its fix: rename
  it to `.md`, or remove it or merge it into the lower-case name where that
  is taken. Rename `Brief.md` or `Outline.md` to lower case, give a
  hand-written brief or outline its `kind: brief` or `kind: outline`, then
  re-run `/accelerator:research-topic synthesise SLUG` on a synthesised set
  so its dossier and counts include what was renamed.
- **Upgrade a shared corpus together before committing a report.** An
  older binary rejects the `report` kind as `UNKNOWN-KIND` (see Breaking),
  and computes a different stem for a long question, so teammates on either
  side of the upgrade redo each other's part-way deep research (see Changed).

- **Reload every session sharing a relocated root within 14 days of
  upgrading.** Launchers from earlier 1.24.0 pre-releases write no claims, so
  once a root has seen its first claim for 14 days, a newer launcher's prune
  evicts their entries on every cold path. They cannot re-resolve an entry
  that vanishes: a dispatch that races the prune fails, exiting 126 or 127
  even under `--fail-safe`, and offline the re-fetch fails and records an
  unverified launcher in `.accelerator-unverified.log`. Reloading the plugin
  ends this.

## [1.23.0] - 2026-06-23

### Added

- **`/accelerator:sync-work-items`** — reconcile local work items in `meta/work/`
  with your configured remote tracker (Jira or Linear).
  - Bidirectional by default, plus `--push-only`, `--pull-only`, a
    non-destructive `--preview`, `--all` (drops project scope on project-scoped
    trackers — Jira; Linear is single-team), and pass-through tracker filter
    flags (`--label`, `--assignee`, `--state`, …).
  - Detects five per-item sync states against a `last-sync.json` baseline:
    **synced**, **unsynced**, **locally modified** / **remotely modified**
    (changed on one side since the last sync), and **conflict** (changed on
    both).
  - Resolves conflicts via a section-grouped diff and an explicit typed prompt
    (`remote`/`local`/`skip` — never `y/n`, so a reflexive Enter cannot discard
    local edits); offers to push never-synced items and pull untracked remote
    issues.
  - Never overwrites dirty local files; crash-safe and idempotent across
    interrupted runs.
- **`/accelerator:list-work-items` — richer Sync column.** The Sync column
  (introduced in 1.22.0) now distinguishes five colour-coded states against a
  `last-sync.json` baseline (`🟢 synced`, `⚪ unsynced`, `🔵 locally modified`,
  `🟣 remotely modified`, `🔴 conflict`). With no baseline it shows presence-only
  (synced/unsynced); once a baseline exists, tracked items upgrade to the three
  change-detected states. Output is unchanged when no integration is set.

### Changed

- **Migration framework — more robust and resilient.** Interactive migrations can
  now be completed reliably in non-interactive/automated contexts, partially
  applied migrations resume cleanly after an interruption, and several
  frontmatter-normalisation bugs were fixed so migrations run to completion on
  more corpora. (See the upgrade note for migration 0007.)

### Fixed

- **Skills and hooks now work inside git linked worktrees.** Repository-root and
  VCS-mode detection tested for a `.git` *directory*, but in a git linked
  worktree (e.g. a Conductor workspace) `.git` is a file, not a directory.
  Because repository-root detection underpins many skills, the symptoms were
  session-wide: `/accelerator:visualise` (and its stop/status variants) could
  fail with an empty error message, work-item sync could treat every work-item
  file as having uncommitted changes, and other repository-root-dependent skills
  could misbehave. Detection now recognises both forms, so worktree-based
  sessions behave exactly like plain checkouts.

### Migrations

> **No new migration this release, but migration 0007 was fixed.** If a previous
> `/accelerator:migrate` run stalled on migration 0007, **re-run it** — it now
> runs to completion. Previously it could rewrite files and then fail its own
> validation gate without recording completion, so it repeated identically on
> re-run.

What 0007 now does (for the curious — no action needed): types PR-description
files under `meta/prs/`; drops schema-forbidden keys (folding `pr_title` into
`title` when absent); strips obsolete `ticket` / `ticket_id` keys; backfills
missing required fields (derived where possible, otherwise stamped `unknown`);
normalises PR links like `"PR #416"` to `"pr:416"`; and scopes itself to your
configured `paths.*` directories (skipping freeform directories like
`meta/docs/`). All non-trivial coercions are logged as `0007-DIVERGE[...]`
breadcrumbs; VCS revert remains the recovery path.

## [1.22.0] - 2026-06-17

> **Upgrading from 1.21.0 requires running `/accelerator:migrate`.** After
> updating the plugin, **restart your Claude Code session**, then run
> `/accelerator:migrate` before your next Accelerator skill invocation. This
> release introduces migration 0007, which unifies the `meta/` corpus to the
> ADR-0033/0034 frontmatter schema (canonical `id:` identity, typed linkage,
> and provenance fields). The visualiser now reads only this unified schema, so
> until the migration runs, work items and cross-references still keyed by the
> old `work-item:` / `ticket:` / filename-derived shapes silently drop out of
> the library and kanban.

### Added

- Configurable visualiser idle auto-shutdown. The idle window is now set via the
  `visualiser.idle_timeout` config key (a humantime duration string such as
  `"8h"`, `"30m"`, `"1h30m"`) with the `ACCELERATOR_VISUALISER_IDLE_TIMEOUT`
  environment variable as a one-shot override (precedence: env > config > 8h
  default). Setting it to `never` (case-insensitive), `0`, or any zero-length
  duration disables idle auto-shutdown entirely — the server still exits when its
  launching process exits and on `/accelerator:visualise stop`. An unparseable
  value fails fast at launch with a clear error rather than silently defaulting.
- **Linear Cloud integration** — eight verb-decomposed skills for working with a
  Linear workspace directly over the GraphQL API (no external CLI dependency).
  Run `/accelerator:init-linear` once to verify the token and cache the team and
  workflow-state catalogue, then use:
  - `search-linear-issues` — search issues by state, assignee, label, or text
  - `show-linear-issue` — read a single issue with comments
  - `create-linear-issue` — create an issue from a work-item file (payload
    preview, then confirm)
  - `update-linear-issue` — edit title, description, state, assignee, priority
  - `comment-linear-issue` — add a comment
  - `transition-linear-issue` — move an issue through its workflow by state name
  - `attach-linear-issue` — attach a URL or file

  Token-only auth: set `linear.token` (or `linear.token_cmd`) in the gitignored
  `.accelerator/config.local.md`; set `work.integration: linear` to enable
  auto-scoping. `init-linear` caches the team and workflow-state catalogue under
  `.accelerator/state/integrations/linear/`. Read skills auto-trigger on natural
  language; write skills are slash-only with a payload preview and confirmation,
  mirroring the Jira set. See the
  [Linear section of the Issue Trackers docs](docs/skills/issue-trackers.md#linear).
- **`/accelerator:create-note`** — capture a short-form note (observation,
  insight, snippet) to `meta/notes/` using a new `note` template. Single
  round-trip, no sub-agents.
- **Visualiser — global search**: a sidebar search box (focus with `/`) across
  every indexed document's title, slug, and body preview, bucket-and-rank
  ordered.
- **Visualiser — detail-page actions**: "Copy path" and "Open in editor"
  buttons on document pages. The editor deep-link is configured via the new
  `visualiser.editor` key (VS Code-family and JetBrains presets, or a custom
  `{abs}`/`{rel}` URL template; `ACCELERATOR_VISUALISER_EDITOR` one-shot
  override; `visualiser.editor_project` for JetBrains). The button renders
  disabled with a tooltip when unset.
- **Visualiser — recovery surfaces**: a document-not-found page with ranked
  "Did you mean…" suggestions, a router catch-all not-found page, and a
  load-error surface.
- **Visualiser — browsable root-cause analyses**: RCAs from
  `meta/research/issues/` appear as a first-class document type under a new
  "Operate" category.
- **Visualiser — Templates view**: templates are auto-discovered from the
  `templates/` directory and browsable in the sidebar's META section, each
  showing its active resolution tier and content.
- **`rejected` ADR status** — added to the ADR status vocabulary
  (`proposed | accepted | rejected | superseded | deprecated`).
- **Remote-tracker sync ergonomics**: `/accelerator:create-work-item` offers to
  push to the configured tracker on accept; `/accelerator:create-jira-issue`
  accepts a work-item file and writes the created key back to `external_id`;
  `/accelerator:list-work-items` shows a per-item sync label and Sync column
  when an integration is configured.

### Changed

- Visualiser lifecycle clustering now groups entries by composite typed-linkage
  (walking `parent:` / `target:` back to a canonical work-item id) rather than
  by slug alone; decisions (ADRs) and RCAs are dropped from the rendered
  pipeline stages.
- Visualiser reader polish: a remapped numeric typography size scale, shared
  border-radius tokens, styled markdown tables / inline code / task-list
  checkboxes, and smoother kanban drag-and-drop.
- Visualiser server: the linkage reader now supports only the unified
  ADR-0033/0034 schema; the transitional fallbacks for pre-migration
  `work-item:` / `ticket:` / `work_item_id:` / filename-derived shapes are
  removed. Run `/accelerator:migrate` (migration 0007) — see the upgrade note
  above.
- Visualiser idle auto-shutdown default raised from 30 minutes to 8 hours, so a
  review session left open in a browser tab no longer outlives the server.
- Migration framework: directory relocations in migrations 0001, 0003, and
  0004 now **merge** into an existing target instead of aborting. Previously a
  both-present state (e.g. a stale `meta/tmp/` alongside a fresh
  `.accelerator/tmp/`, or `meta/tickets/` alongside `meta/work/`) failed the
  migration and required manual reconciliation. The relocation now folds the
  source into the target and **overwrites same-named leaf files source-wins**,
  then removes the empty source — so a re-run after a partial or aborted
  migration converges in a single pass. On a genuine leaf collision the target's
  copy of that file is replaced by the source's; `jj op restore` / `git reset`
  remains the recovery path.

### Migrations

This release adds migration **0007**. After updating the plugin, run
`/accelerator:migrate` (see the upgrade note above): the runner applies pending
migrations in numeric order, refuses to run on a dirty working tree, previews
each one, and records results in `.accelerator/state/migrations-applied`.
Recover from a failed migration with a VCS revert (`jj op restore` /
`git reset`) and re-run — every migration is idempotent.

- **0007 — Unify the `meta/` corpus to the ADR-0033/0034 schema.** Canonical
  `id:` identity, typed linkage, provenance fields, status-vocabulary
  reconciliation, and fence-less frontmatter backfill. This is the only
  **interactive** migration (`# INTERACTIVE: yes`): the body-section
  typed-linkage step prompts on ambiguous references. It has a read-only
  precondition pre-pass that refuses to run if 0005/0006 haven't been applied.
  Run `/accelerator:migrate` to apply it: until it runs, items still keyed by
  the old `work-item:` / `ticket:` / filename-derived shapes lose their identity
  and cross-references and drop out of the visualiser library and kanban —
  applying the migration restores them.

## [1.21.0] - 2026-06-02

> **Upgrading from 1.20.0 requires running `/accelerator:migrate`.** After
> updating the plugin, **restart your Claude Code session**, then run
> `/accelerator:migrate` before your next Accelerator skill invocation. This
> release introduces migrations 0003–0006; the **Migrations** section at the end
> of this entry describes what each one does. See **Breaking** below for the
> environment changes (Node.js, Playwright MCP) that running the migrations does
> not cover — these apply only if you use `--crawler runtime|hybrid` design
> crawls or previously relied on the project-scoped MCP server.

### Breaking

- **`/accelerator:inventory-design --crawler runtime|hybrid` now requires
  Node.js ≥ 20** (macOS or Linux). With the Playwright MCP integration replaced
  by a Bash-invoked Node.js executor, the first runtime crawl installs Chromium
  (~150 MB) into `~/.cache/accelerator/playwright/`, and the bootstrap requires
  ~500 MB of free disk to proceed; `hybrid` auto-downgrades to `code` if the
  install fails. `--crawler code` (static analysis) has no Node dependency and is
  unaffected.
- **The project-scoped Playwright MCP server has been removed.** Anyone who
  relied on it (formerly registered via `.claude-plugin/.mcp.json`) must now
  register the Playwright MCP server in their own MCP configuration.

### Added

- **Jira Cloud integration** — eight verb-decomposed skills for working with a
  Jira Cloud tenant directly over the REST API v3 (no external CLI dependency).
  Run `/accelerator:init-jira` once to verify credentials and cache the project
  and custom-field catalogue, then use:
  - `search-jira-issues` — search by structured flags or a raw `--jql` query
  - `show-jira-issue` — read a single issue with ADF rendered to Markdown
  - `create-jira-issue` — create an issue (payload preview, then confirm)
  - `update-jira-issue` — edit fields, labels, components, and custom fields
  - `comment-jira-issue` — add, list, edit, or delete comments
  - `transition-jira-issue` — move an issue through its workflow by state name
  - `attach-jira-issue` — upload one or more file attachments

  Configure `jira.site` in the team-shared `.accelerator/config.md` and your
  personal `jira.email` / `jira.token` (or `jira.token_cmd`) in the gitignored
  `.accelerator/config.local.md`; `work.default_project_code` doubles as the
  default Jira project key. `init-jira` caches the field catalogue, project
  list, and site metadata under `.accelerator/state/integrations/jira/`
  (version-controlled and team-shared). See the
  [Jira section of the Issue Trackers docs](docs/skills/issue-trackers.md#jira-integration).

- **Meta visualiser** — a browser-based companion view of your `meta/`
  directory, launched with `/accelerator:visualise` or the
  `accelerator-visualiser` CLI. Three views: **library** (a Markdown reader for
  every doc type with cross-reference rendering and `[[WORK-ITEM-NNNN]]` /
  `[[ADR-NNNN]]` wiki-link resolution), **lifecycle** (slug-clustered
  timelines), and **kanban** (drag-and-drop work-item status updates with
  columns configurable via `visualiser.kanban_columns`). Distributed as per-arch
  native binaries through GitHub Releases; first run downloads ~8 MB over HTTPS
  and verifies it against a committed SHA-256 manifest. `visualise stop` and
  `visualise status` subcommands manage the running server, which also auto-exits
  after 30 minutes idle or when its launching process exits. See the
  [Visualiser docs](docs/visualiser.md).

- **`/accelerator:research-issue`** — hypothesis-driven root-cause analysis for
  production issues and bugs. Accepts stacktraces, logs, error messages, or
  vague behavioural descriptions, investigates multiple hypotheses with parallel
  sub-agents, and writes an RCA document to `meta/research/issues/`. Adds a new
  `rca` template.

- **Design-convergence workflow** — `/accelerator:inventory-design` and
  `/accelerator:analyse-design-gaps` (a new `skills/design/` category) compare a
  current frontend against a target prototype. `inventory-design` crawls a
  design source — by static code analysis (`--crawler code`, no runtime
  dependency) or by driving a real browser (`--crawler runtime|hybrid`) — and
  writes a dated inventory of screenshots and design-token observations.
  `analyse-design-gaps` diffs two inventories across five drift categories
  (token, component, screen, net-new, removed) and produces a gap report whose
  prose feeds straight into `/accelerator:extract-work-items`. Two browser
  agents (`browser-locator`, `browser-analyser`) and two artifact templates
  (`design-inventory`, `design-gap`) support the workflow. `--allow-internal`
  permits crawling RFC1918 / loopback-variant hosts and `--allow-insecure-scheme`
  permits plain `http://` to non-localhost hosts (`http://localhost` and
  `http://127.0.0.1` are allowed by default). Authenticated crawls read
  `ACCELERATOR_BROWSER_AUTH_HEADER` or the
  `ACCELERATOR_BROWSER_USERNAME` / `…_PASSWORD` / `…_LOGIN_URL` trio; the auth
  header is stripped on cross-origin navigations and secrets are masked in
  screenshots.

- **Migration framework — optional interactive contract.** Migrations may now
  opt in to per-transformation accept / edit / skip prompts by declaring
  `# INTERACTIVE: yes` in their header; mechanical migrations are unchanged. No
  bundled migration uses the contract yet. Both paths run on bash 3.2+.

### Changed

- **Accelerator config and state are consolidated under `.accelerator/`**
  (migration 0003). Team config (`.accelerator/config.md`), personal config
  (`.accelerator/config.local.md`), per-skill customisations, custom lenses,
  templates, integration state, migration tracking, and tmp now live in a single
  `.accelerator/` tree instead of being scattered across `.claude/` and `meta/`.
  User-facing document directories (`meta/work/`, `meta/plans/`, …) are
  unchanged. (See the upgrade callout above for the restart-then-migrate
  sequence.)

- **`meta/research/` is restructured into subcategories** (migration 0004).
  Research now splits into `codebase/` (outputs from
  `/accelerator:research-codebase`) and `issues/` (outputs from
  `/accelerator:research-issue`), with design inventories and gaps nested under
  `meta/research/` as well. The config keys `paths.research`,
  `paths.design_inventories`, and `paths.design_gaps` are renamed to
  `paths.research_codebase`, `paths.research_design_inventories`, and
  `paths.research_design_gaps`; `templates.research` becomes
  `templates.codebase-research`; and a new `paths.research_issues` key is added.
  Existing overrides on these keys are renamed in place by the migration (their
  values are preserved), so no manual config edit is required.

- **Work-item documents use `kind`, not `type`** (migration 0005). New work
  items are written with a `kind:` frontmatter field and a `**Kind**:` body
  label; migration 0005 renames the field in existing work items.

- **Research, plan, and RCA documents use `author` and a quoted `work_item_id`**
  (migration 0006). New documents in these corpora use `author:` (replacing
  `researcher:`) and a string-quoted `work_item_id:` (replacing the unquoted
  legacy `work-item:` key); migration 0006 canonicalises existing documents.

- **The Playwright daemon idle timeout is lowered from 30 to 10 minutes** for
  `inventory-design` runtime crawls, bounding how long an auth-bearing browser
  context is held in memory across Claude Code turns. Override with
  `ACCELERATOR_PLAYWRIGHT_IDLE_MS` (e.g. `1800000` for the previous 30 minutes).

### Removed

- **Playwright MCP integration**, including the project-scoped
  `.claude-plugin/.mcp.json` registration. `inventory-design` now drives Chromium
  through a Bash-invoked Node.js executor (`run.sh`) instead of the Playwright
  MCP tools, removing the unreliable browser automation the MCP path exhibited
  inside sub-agents. See **Breaking** above for the Node.js requirement and the
  MCP re-registration this implies.

### Fixed

- `browser-locator` no longer fabricates SPA routes by treating navigation
  success as proof a route exists; route truth now comes from server-resolved
  anchor enumeration.
- The Playwright daemon no longer dies between Claude Code Bash-tool
  invocations.
- `inventory-design` browser agents no longer self-discover the executor with
  `which run.sh` / `find`; its absolute path is injected by a preloaded skill.
- Skills referencing the renamed design-path config keys no longer emit
  `unknown key` warning noise.

### Migrations

This release adds migrations **0003–0006**. After updating the plugin, run
`/accelerator:migrate`: the runner applies pending migrations in numeric order,
refuses to run on a dirty working tree, prints a preview of each one before
applying, and records results in `.accelerator/state/migrations-applied`.
Recover from a failed migration with a VCS revert (`jj op restore` /
`git reset`) and re-run — every migration is idempotent.

- **0003 — Relocate Accelerator state into `.accelerator/`.** Moves team and
  personal config out of `.claude/`, and templates, integration state, migration
  tracking, and tmp out of `meta/`, into the single `.accelerator/` tree, and
  rewrites the root `.gitignore` rule. Self-defers when there is nothing to move.
- **0004 — Restructure `meta/research/` into subcategories.** Moves existing
  research into `meta/research/codebase/`, creates `meta/research/issues/`, nests
  design inventories and gaps under `meta/research/`, renames the
  `paths.research*` and `templates.research` config keys (see Changed above), and
  rewrites inbound path references across your documents.
- **0005 — Rename work-item `type` to `kind`.** Renames the `type:` frontmatter
  field and the `**Type**:` body label to `kind` / `**Kind**:` in every document
  under `paths.work`. Idempotent.
- **0006 — Canonicalise `work_item_id` and `author`.** Across the plan,
  codebase-research, and issue-research corpora, renames `work-item:` →
  `work_item_id:` (quoting its value) and `researcher:` → `author:` (with the
  matching body label). ID values themselves are unchanged.

> **Note**: CHANGELOG entries for earlier releases (below) pre-date the
> `.accelerator/` and `meta/research/` restructures and reference the legacy
> paths verbatim — each describes what shipped at the time of that release.

## [1.20.0] - 2026-04-28

### Added

- **Configurable work-item ID filename pattern**: The `NNNN-` filename prefix
  is now driven by a small pattern DSL so teams using external trackers can
  adopt project-coded IDs (`PROJ-0042-add-search.md`) without losing the
  legacy convention. Default behaviour is unchanged for users who set no
  configuration.
  - `work.id_pattern` config key (default `{number:04d}`) — supports the
    tokens `{number[:0Nd]}` (required, exactly one) and `{project}`
    (optional, at most one). Validation enforces zero-padded width specs
    so the overflow guard (`10^N - 1`) is well-defined, rejects
    filesystem-hostile literals, and requires at least one literal
    character between adjacent dynamic tokens
  - `work.default_project_code` config key (default empty) — supplies the
    project value for `{project}` patterns when no explicit `--project`
    flag is passed. Project codes must match `[A-Za-z][A-Za-z0-9]*`
  - `work-item-pattern.sh` — Pattern compiler CLI exposing
    `--validate`, `--compile-scan`, and `--compile-format` modes. Errors
    use stable `E_PATTERN_*` prefixes
  - `work-item-common.sh` — Sourcable bash library with pattern compile,
    ID canonicalisation, legacy detection, and frontmatter predicate
    helpers shared by the resolver, allocator, work-item skills, and
    migration 0002
  - `work-item-resolve-id.sh` — New ID resolver script. Classifies a user
    input as path / full ID / bare number / invalid and returns the
    canonical work-item file path, surfacing per-source-category
    candidates (`legacy`, `project-prepended`, `pattern-shape`,
    `<project-code>`) on ambiguity
  - `--project CODE` and `--count N` flags on `work-item-next-number.sh`
    — per-project sequential allocation with width-agnostic scanning so
    legacy and configured-pattern files coexist; the overflow guard
    reports the offending HIGHEST value so a stray over-width file is
    spotted rather than silently consuming the number space
  - **Multi-project amendment flow in `/extract-work-items`**: When the
    pattern contains `{project}`, the skill presents a `| # | Slug |
    Project | Projected ID |` table seeded with
    `work.default_project_code`, accepts amendments via a canonical
    `<rows> <PROJECT>` / `<rows> -` / `?` / `q` / blank grammar, and
    allocates per distinct project on confirmation. Same-slug
    coexistence across different projects is allowed; same-slug-same-
    project is detected as a collision before any allocation
  - **Broadened discovery glob in `/list-work-items`**: Discovery now
    walks `*.md` with frontmatter validation rather than the literal
    `[0-9][0-9][0-9][0-9]-*.md` glob, so legacy files remain listable
    after a structural pattern change. Mixed-prefix corpora emit a
    one-line `note:` informational hint pointing at
    `/accelerator:migrate`
  - **`work_item_id` frontmatter type contract**: Always a quoted YAML
    string regardless of pattern shape (consistent across default and
    `{project}` patterns). Documented in
    `skills/config/configure/SKILL.md > Work Items`. Existing files are
    rewritten to the quoted form by migration 0002 when the user
    configures a `{project}` pattern
- **Migration framework — skip-tracking and self-deferring migrations**:
  Strictly additive extension to `/accelerator:migrate` so users can opt
  out of individual migrations and so a migration can defer its own
  recording when its preconditions aren't yet met
  - `--skip <id>` and `--unskip <id>` flags on `run-migrations.sh` —
    Manage `meta/.migrations-skipped` (sibling of
    `meta/.migrations-applied`, same line-delimited format).
    `pending = (id NOT IN applied) AND (id NOT IN skipped)`. Unknown IDs
    are preserved on rewrite with a warning, mirroring the existing
    forward-compat semantics
  - `MIGRATION_RESULT: no_op_pending` runner contract — A migration that
    exits 0 with this status line on stdout is *not* recorded in
    `meta/.migrations-applied`; it stays pending so a later config
    change re-evaluates it on the next run. Migrations doing
    destructive work must either succeed (record applied) or fail
    non-zero — the no-op contract is for self-deferring no-ops only
  - **Pre-run banner**: Before applying migrations, the runner prints
    an `About to apply N migration(s):` banner with the
    commit-before-running expectation and the
    `ACCELERATOR_MIGRATE_FORCE=1` escape hatch, so the VCS-revert
    recovery contract is visible at the moment of decision
  - **Updated summary line**: `applied: A; skipped: <names...>;
    available: V`. Skipped migration names are listed (not just
    counted) so a permanent skip of an important migration is never
    invisible
  - `scripts/atomic-common.sh` — New shared bash helper exposing
    `atomic_write` (stdin → tempfile → `mv`),
    `atomic_append_unique`, and `atomic_remove_line`. Used by the
    runner's skip-tracking writes and by migration 0002's per-file
    rewrites to avoid `sed -i` (BSD/GNU portable)
- **`0002-rename-work-items-with-project-prefix` migration**: New
  bundled migration applied automatically by `/accelerator:migrate`. No
  forced upgrade — the migration is a deliberate no-op for users who
  keep the default `{number:04d}` pattern, and stays pending (via the
  `MIGRATION_RESULT: no_op_pending` contract) so it re-evaluates on a
  later config change. When `work.id_pattern` contains `{project}` and
  `work.default_project_code` is set, the migration:
  - Renames `meta/work/[0-9][0-9][0-9][0-9]-*.md` to the configured
    pattern (e.g. `0042-add-search.md` → `PROJ-0042-add-search.md`)
  - Rewrites the `work_item_id` frontmatter field of each renamed file
    to the full new ID (string-quoted)
  - Rewrites ID-bearing frontmatter fields (`work_item_id`, `parent`,
    `related`, `blocks`, `blocked_by`, `supersedes`, `superseded_by`)
    repo-wide across `meta/`, anchored to YAML scalar boundaries so
    already-rewritten values silently skip
  - Rewrites markdown links of the form
    `[text](path/0042-slug.md[#anchor])` to the new prefix
  - Rewrites strict-form prose references: bare `#0042` tokens on
    heading lines, and `meta/work/0042-slug.md` paths inside fenced
    code blocks tagged `bash`/`sh`/`yaml`/`json`/`text`. Bare-fenced
    blocks and plain prose are intentionally left intact to preserve
    historical references and avoid lossy rewrites
  - Pre-flight collision check aborts before any rewrite if a target
    filename already exists; idempotent under partial-failure
    recovery (every rewrite class matches only legacy old-ID shapes,
    so a re-run after VCS revert is safe and never double-prefixes)

### Changed

- **`create-work-item` enrich-existing mode**: The skill now accepts an
  existing work item as its argument — either a file path
  (e.g. `meta/work/0042-add-search.md`) or a bare number (`42`) — in
  addition to the original free-text topic string. When an existing item is
  supplied the skill reads the file, performs a gap analysis of each section
  (tagging gaps as `empty`, `placeholder-only`, `instructional-prose`, or
  `partial`), and runs the collaborative conversation to fill gaps rather
  than starting from scratch. Identity fields (`work_item_id`, `date`,
  `author`) are preserved verbatim; `status` is preserved unless the user
  explicitly requests a change; all other fields can be proposed for
  improvement. The enriched file is written back to the original path. A
  pre-write identity-swap check re-reads `work_item_id` immediately before
  confirmation to guard against concurrent edits. Numeric references that
  match multiple files present a disambiguation menu; references that match
  no file fall back to the topic-string flow with a warning.

## [1.19.0] - 2026-04-26

### Changed

- **BREAKING**: Renamed the `tickets` skill category to `work` and
  individual `ticket` references to `work-item`. Slash commands are
  now `/accelerator:create-work-item`,
  `/accelerator:extract-work-items`, `/accelerator:list-work-items`,
  `/accelerator:refine-work-item`, `/accelerator:review-work-item`,
  `/accelerator:stress-test-work-item`, and
  `/accelerator:update-work-item`. Default storage directory is
  `meta/work/`. Config keys `paths.work`/`paths.review_work` replace
  the former `paths.tickets`/`paths.review_tickets`. Template renamed
  `templates/ticket.md` → `templates/work-item.md`; frontmatter field
  `ticket_id` becomes `work_item_id`.
- **Upgrade procedure**: commit any pending changes to your
  repository, then run `/accelerator:migrate`. The skill renames
  `meta/tickets/` → `meta/work/` (preserving any custom
  `paths.tickets` directory location and rewriting only the
  config key), rewrites `ticket_id:` → `work_item_id:` in every
  file under the resolved work-item directory, and updates
  `.claude/accelerator*.md` config keys. The skill is destructive
  by default but refuses to run on a dirty working tree, and
  prints a one-line preview per pending migration before
  applying. Review the resulting `jj diff` / `git diff` before
  committing.

### Added

- **Work item management**: New `work/` skill category with four skills for
  capturing, discovering, and managing work items as structured documents
  under `meta/work/` (default; override via `paths.work`)
  - `create-work-item` — Interactively create a single work item (feature, bug,
    task, spike, or epic) through a collaborative, challenging conversation
    that contributes research and pushes back on under-specified inputs
    rather than transcribing what the user says
  - `extract-work-items` — Batch-extract work items from existing documents (specs,
    PRDs, research, plans, meeting notes, design docs), keeping
    source-derived content faithful while surfacing business-context gaps as
    assumptions, open questions, and drafting notes
  - `list-work-items` — List and filter work items by status, type, priority, tag,
    parent, or free-text title search. Supports natural language filters
    (`drafts`, `bugs in review`), explicit structured forms (`status todo`,
    `tagged backend`, `under 0042`), and hierarchy rendering with cycle
    detection. Read-only; no sub-agents spawned
  - `update-work-item` — Update frontmatter fields (status, priority, tags,
    parent, title, etc.) on an existing work item. Shows a diff preview and
    requires confirmation before writing. Syncs body labels
    (`**Status**:`, `**Type**:`, `**Priority**:`, `**Author**:`) and the
    H1 heading when the corresponding fields change. No status transition
    enforcement — arbitrary changes are allowed
- **Work item template**: New `templates/work-item.md` default template with YAML
  frontmatter (`work_item_id`, `title`, `date`, `author`, `type`, `status`,
  `priority`, `parent`, `tags`) and structured body sections (Summary,
  Context, Requirements, Acceptance Criteria, Open Questions, Dependencies,
  Assumptions, Technical Notes, Drafting Notes, References). Overridable via
  `templates.work-item`.
- **Work item numbering and frontmatter helpers**: Supporting shell scripts in
  `skills/work/scripts/`
  - `work-item-next-number.sh` — Assigns the next sequential work item number from
    the configured work items directory, enforcing a 4-digit ceiling
  - `work-item-read-field.sh` — Generic YAML frontmatter field reader that uses
    bash prefix matching to avoid regex metacharacter injection
  - `work-item-read-status.sh` — Thin convenience wrapper over
    `work-item-read-field.sh` for the common status lookup
  - `work-item-update-tags.sh` — Tag array mutation helper that parses the
    current value, applies add/remove operations, and emits canonical
    flow-style format. Detects block-style arrays and rejects them with
    guidance
  - `work-item-template-field-hints.sh` — Extracts hint values for a given
    frontmatter field from the work item template's trailing comments, with
    hardcoded fallback for type, status, and priority when comments are
    absent
- **`paths.review_work` configuration key**: New configurable path
  (default: `meta/reviews/work`) for future work item review artifacts,
  included in `/accelerator:init` directory creation and reported in
  `config-dump.sh`.
- **Work item review system**: Five-lens work item review capability
  (`/review-work-item`) combining completeness, testability, clarity, scope, and
  dependency lenses.
  - `review-work-item` — Orchestrator skill that reviews a work item through
    completeness, testability, clarity, scope, and dependency lenses in
    parallel, aggregates findings into an APPROVE/REVISE/COMMENT verdict,
    persists results to
    `meta/reviews/work/{work-item-stem}-review-{N}.md`, and supports
    appendable re-review passes
  - `completeness-lens` — Work item review lens for evaluating section presence,
    content density, type-appropriate content (bug/story/spike/epic), and
    frontmatter integrity
  - `testability-lens` — Work item review lens for evaluating whether Acceptance
    Criteria and requirements admit a concrete verification strategy
  - `clarity-lens` — Work item review lens for evaluating unambiguous referents,
    internal consistency, and jargon/acronym handling
  - `scope-lens` — Work item review lens for evaluating work item sizing,
    decomposition, and orthogonality of requirements
  - `dependency-lens` — Work item review lens for evaluating whether implied
    couplings (blockers, consumers, external systems, ordering) are
    explicitly captured
  - `work-item-review-output-format` — Output format specification for work item
    review agents (JSON schema, location examples anchored to work item sections)
- **Work item review configuration keys**: Two new keys in the `review` section
  - `work_item_revise_severity` (default: `critical`) — minimum severity for REVISE
  - `work_item_revise_major_count` (default: `2`) — major-findings count to trigger REVISE
- **Per-review-type lens partitioning**: `config-read-review.sh` now accepts
  `work-item` as a third mode, emitting only the catalogue for the active mode.
  The 13 code-review lenses remain exclusive to `pr` and `plan`; the five
  work item lenses are exclusive to `work-item`
- **`applies_to` field for custom lenses**: Custom lenses in
  `.claude/accelerator/lenses/` can now declare an optional
  `applies_to: [pr, plan, work-item]` frontmatter field to restrict their
  appearance to specific review modes. Absent means all modes
  (backwards-compatible)
- **Review system ADRs**: Extracted nine architecture decision records
  (ADR-0002 through ADR-0010) from existing research and planning documents,
  covering the three-layer review architecture, PBR lens design, lens
  catalogue expansion, the single generic reviewer agent pattern, the
  structured agent output contract, divergent verdict semantics for plan
  and PR reviews, the shared temp directory for PR diff delivery, dual-gate
  finding deduplication, and atomic review posting via the GitHub REST API.
  Related work items (0001–0007, 0009, 0014) and `skills/decisions/create-adr`
  now cross-reference the corresponding ADRs.
- **`/accelerator:migrate` skill**: New skill that applies ordered, idempotent
  migrations to a consumer repository's `meta/` directory and
  `.claude/accelerator*.md` config files after a plugin update. Refuses to run
  on a dirty working tree, prints a one-line preview per pending migration
  before applying, and tracks applied migrations in
  `meta/.migrations-applied`. Recoverable via VCS revert. Set
  `ACCELERATOR_MIGRATE_FORCE=1` to bypass the clean-tree check if needed.
- **Migration discoverability hook**: A `SessionStart` hook
  (`hooks/migrate-discoverability.sh`) warns when `meta/.migrations-applied`
  lags the bundled migrations, reminding you to run `/accelerator:migrate`.
  Fires automatically at session start when Accelerator is detected in the
  repository.
- **`0001-rename-tickets-to-work` migration**: First bundled migration, applied
  automatically by `/accelerator:migrate`. Renames `meta/tickets/` →
  `meta/work/`, rewrites `ticket_id:` → `work_item_id:` in every file under
  the resolved work-item directory, and updates `paths.tickets` /
  `paths.review_tickets` config keys to `paths.work` / `paths.review_work` in
  `.claude/accelerator*.md`. Preserves custom directory locations.

## [1.18.0] — 2026-04-17

_Versions 1.12.0 through 1.18.0 were iterative build-system and release-pipeline
changes and are not recorded as separate entries. The combined work is
described below._

### Added

- **Build system**: New Python-based build system under `tasks/` using
  [invoke](https://www.pyinvoke.org/), bootstrapped through `mise.toml` with
  pinned `uv`, Python, and `gh` toolchains. `pyproject.toml` declares a `build`
  dependency group (`invoke`, `keepachangelog`, `rich`, `semver`) installed via
  `uv sync` on `mise install`.
- **Integration test task**: `mise run test` (backed by
  `invoke test.integration`) runs the existing config and ADR shell test
  suites so they execute consistently in CI and locally.
- **Continuous integration pipeline**: `.github/workflows/main.yml` runs the
  test suite on every push and pull request.
- **Prerelease automation**: The CI pipeline now bumps the prerelease
  identifier, tags the commit, and pushes to `main` after tests pass
  (`mise run prerelease` → `invoke prerelease`). Git identity is configured
  during the job to attribute automated commits to "Atomic Maintainers".
- **Release automation**: The CI pipeline now promotes prereleases to full
  releases on `main` pushes (`mise run release` → `invoke release`). The
  release task finalises the semver version, updates
  `.claude-plugin/marketplace.json` to point at the released tag, marks the
  `Unreleased` changelog section as the new version via `keepachangelog`,
  tags and pushes, creates a GitHub release with auto-generated notes via
  `gh release create`, and then bumps to the next minor prerelease ready for
  continued development.

### Fixed

- **Tests failing on bash 5.2**: Test harness adjustments so suites pass on
  the bash version available on GitHub Actions runners.

## [1.11.0] — 2026-04-15

### Fixed

- **`describe-pr` hardcoded `/tmp` path**: The temporary PR body file was
  written to `/tmp/pr-body-{number}.md` instead of using the configured tmp
  directory. Now uses `{tmp directory}` resolved via `config-read-path.sh`,
  consistent with `review-pr` and `init`. Adds a `mkdir -p` step to ensure the
  directory exists.
- **`review-pr` template variable resolution**: Added explicit substitution
  instructions after the bold-label definitions and a reminder at the sub-agent
  prompt composition site, preventing silent fallback to `/tmp` when the LLM
  fails to resolve `{tmp directory}` placeholders — particularly in two-hop
  sub-agent prompt composition.
- **Bare agent name defaults**: Default agent names emitted by configuration
  scripts and skill fallback lines now include the `accelerator:` plugin prefix
  (e.g., `accelerator:reviewer` instead of `reviewer`). Without the prefix, the
  Agent tool could not resolve bare names to the correct plugin-provided agent
  definitions. Affects `config-read-agents.sh`, `config-read-agent-name.sh`,
  `config-dump.sh`, and fallback lines in all 10 skills that reference agents.
  User-provided overrides are passed through unchanged.

## [1.10.0] — 2026-03-30

### Added

- **Template management subcommands**: New `/accelerator:configure templates`
  subcommands for inspecting, customising, and managing document templates
  without manually locating plugin internals
  - `templates list` — List all template keys with their resolution source
    (plugin default / user override / config path) and resolved file path
  - `templates show <key>` — Display a template's raw content with source
    metadata (no code fence wrapping, unlike `config-read-template.sh`)
  - `templates eject <key|--all>` — Copy plugin default template(s) to the
    user's templates directory for customisation; supports `--force` to
    overwrite existing files and `--dry-run` to preview changes
  - `templates diff <key>` — Show unified diff between a user's customised
    template and the plugin default
  - `templates reset <key>` — Remove a user's customised template to revert to
    the plugin default, with confirmation flow and config entry cleanup
  - `/accelerator:configure help` now includes a Template Management Commands
    reference table

### Fixed

- **Missing `templates.pr-description` in config dump**: `config-dump.sh` now
  includes the `pr-description` template key alongside the other four template
  keys
- **`config-summary.sh` and `config-detect.sh` test failures**: Tests for
  uninitialised repos now correctly account for the SessionStart initialisation
  detection added in v1.8.0

### Changed

- **Refactored template resolution into shared helpers**: The three-tier
  template resolution logic (config path → user override → plugin default) has
  been extracted from `config-read-template.sh` into reusable functions in
  `config-common.sh`: `config_enumerate_templates()`,
  `config_resolve_template()`, `config_format_available_templates()`, and
  `config_display_path()`. Existing behaviour is preserved.

## [1.9.0] — 2026-03-29

### Changed

- **Renamed `/accelerator:initialise` to `/accelerator:init`**: Shorter name
  for parity with Claude Code's own `/init` command. The skill directory,
  frontmatter name, config-summary hint, and README reference have all been
  updated. No backwards-compatibility shim — the old name was unreleased.

## [1.8.0] — 2026-03-29

### Added

- **`/accelerator:initialise` skill**: Prepares a consumer repository with all
  directories and gitignore entries that Accelerator skills expect. Creates all
  11 configured output directories with `.gitkeep` files, sets up the tmp
  directory with a self-contained `.gitignore`, and ensures
  `.claude/accelerator.local.md` is in the consumer's root `.gitignore`. Safe
  to run repeatedly — reports what was created versus what already existed.
- **`tmp` configurable path key**: New `paths.tmp` configuration key (default:
  `meta/tmp`) for ephemeral working data. The tmp directory uses an inner
  `.gitignore` to ignore its contents while remaining tracked by git.
- **SessionStart initialisation detection**: The SessionStart hook now detects
  when a consumer repository has not been initialised and suggests running
  `/accelerator:initialise`.

### Changed

- **`review-pr` ephemeral file location**: Ephemeral working files (diff,
  changed-files, PR description, commits, head SHA, repo info, review payload)
  are now written to `{tmp directory}/pr-review-{number}/` instead of
  `{pr reviews directory}/pr-review-{number}/`. Persistent review artifacts
  remain at `{pr reviews directory}/{number}-review-{N}.md`. After upgrading,
  you can safely remove any existing `pr-review-*/` directories under your PR
  reviews path (default: `meta/reviews/prs/`):
  ```
  rm -rf meta/reviews/prs/pr-review-*/
  ```

## [1.7.0] — 2026-03-28

### Added

- **Per-skill customisation**: Users can now provide skill-specific context and
  additional instructions by placing files in
  `.claude/accelerator/skills/<skill-name>/` directories
  - `context.md` — Skill-specific context injected after global project context;
    use for information only one skill needs
  - `instructions.md` — Additional instructions appended to the end of a skill's
    prompt; use to add steps, enforce conventions, or modify output format
  - Both files are optional and apply to all 13 user-facing skills (the
    `configure` skill is excluded)
  - SessionStart hook reports detected per-skill customisations and warns about
    unrecognised skill directory names
  - `/accelerator:configure help` documents the feature with examples and
    troubleshooting guidance
  - `/accelerator:configure view` enumerates active per-skill customisations

## [1.6.0] — 2026-03-27

### Added

- **Userspace configuration**: New `configure` skill and configuration
  infrastructure allowing per-project and per-user customisation via
  `.claude/accelerator.md` (team-shared) and `.claude/accelerator.local.md`
  (personal overrides) files using YAML frontmatter and markdown body
  - `agents:` section to override which agents skills spawn as sub-agents
    (e.g., swap in a custom reviewer or locator)
  - `review:` section to customise review behaviour — lens selection
    (`min_lenses`, `max_lenses`, `core_lenses`, `disabled_lenses`), verdict
    thresholds (`pr_request_changes_severity`, `plan_revise_severity`,
    `plan_revise_major_count`), and inline comment limits
  - `paths:` section to override where skills write output documents (plans,
    research, decisions, PRs, validations, reviews, templates, work items, notes)
  - `templates:` section to override document templates (plan, ADR, research,
    validation, PR description) with custom formats from a configurable
    templates directory
  - Custom review lenses via `.claude/accelerator/lenses/` with auto-discovery
  - Project context injected into all skills from the markdown body
  - `/accelerator:configure` skill with `view`, `create`, and `help` actions
  - Config preprocessing via shell scripts and a SessionStart hook, working
    around plugin permission limitations
- **Default document templates**: Extractable templates for plans, ADRs,
  research documents, validation reports, and PR descriptions in `templates/`
  directory, used as defaults when no user override is provided

### Improved

- **Reliable agent name resolution**: All 10 agent-spawning skills now resolve
  agent names via labeled variable definitions from `config-read-agents.sh`,
  replacing the non-deterministic override table pattern. Agent names are always
  emitted (with defaults when no overrides configured), and skills reference
  them via `{agent name agent}` variables. Includes a fallback instruction for
  graceful degradation if the preprocessor fails.
  - `implement-plan` and `validate-plan` now include `config-read-agents.sh`
    (previously missing despite spawning sub-tasks)
- **Dynamic operational paths**: All `mkdir`, `glob`, and artifact `target`
  fields now use dynamic `{directory}` variables from `config-read-path.sh`
  instead of hardcoded `meta/` paths
  - `respond-to-pr` now declares a `review_prs` path variable (previously
    missing)
  - `implement-plan`, `validate-plan`, `review-plan`, and `stress-test-plan`
    now declare a `plans` path variable
- **Review numeric defaults via preprocessor**: `config-read-review.sh` now
  always emits labeled variable definitions for all numeric and threshold
  values, even when they match defaults. Review skill prose references these
  variables instead of hardcoding numbers (fixes incorrect "6 to 8" default
  lens range — actual default is 4 to 8).
- **`describe-pr` template handling**: Switched from manual filesystem check to
  `config-read-template.sh`, consistent with all other template-using skills.
  The `templates.<name>` config key now supports `pr-description`.
- **Dynamic example paths**: Replaced ~14 hardcoded `meta/` paths in examples,
  argument hints, and illustrative text across 7 skills with dynamic
  `{directory variable}` references. Argument hints in `review-adr` and
  `extract-adrs` use generic descriptions since frontmatter cannot reference
  preprocessor variables.

### Fixed

- Emoji rendering issues in review output format skills
- `config-read-template.sh` error message now dynamically lists available
  templates instead of a hardcoded list

## [1.5.0] — 2026-03-23

### Added

- **Persistent review artifacts**: `review-plan` and `review-pr` now write
  structured review documents to `meta/reviews/` so findings survive across
  sessions and are visible to the whole team
  - `review-plan` writes to `meta/reviews/plans/{stem}-review-{N}.md` with
    YAML frontmatter, the full review summary, and per-lens results
  - `review-pr` writes to `meta/reviews/prs/{number}-review-{N}.md` with
    YAML frontmatter, inline comments, and per-lens results
  - `review-plan` checks for prior reviews when starting a new review cycle,
    enabling cross-session continuity
  - Re-reviews in `review-plan` append to the existing review file and update
    frontmatter (`verdict`, `review_pass`, `date`)
  - `documents-locator` agent now discovers review artifacts in
    `meta/reviews/`
- **Persistent validation artifacts**: `validate-plan` now writes validation
  reports to `meta/validations/` with YAML frontmatter (`type`, `target`,
  `result`, `status`), completing the plan lifecycle audit trail
  - A passing validation (`result: pass`) updates the plan's `status`
    frontmatter to `complete`
  - `documents-locator` agent now discovers validation artifacts in
    `meta/validations/`
- **Review cross-referencing in `respond-to-pr`**: When a structured review
  artifact exists at `meta/reviews/prs/{number}-review-*.md`, `respond-to-pr`
  loads it and uses severity, confidence, and lens data to inform triage
  categorisation
- **Frontmatter for plans**: `create-plan` now includes YAML frontmatter
  (`date`, `type`, `skill`, `work-item`, `status`) in the plan template
- **Frontmatter for PR descriptions**: `describe-pr` now includes YAML
  frontmatter (`date`, `type`, `skill`, `pr_number`, `pr_title`, `status`) in
  `meta/prs/` output, stripped before posting to GitHub

## [1.3.0] — 2026-03-18

_Versions 1.1.0–1.2.1 added VCS detection, jujutsu support, and bug fixes
but were not recorded in the changelog._

### Added

- **Architecture Decision Records (ADRs)**: New `decisions/` skill category
  with three skills for managing architectural decisions
  - `create-adr` — Interactively create ADRs with context gathering and
    quality guidelines
  - `extract-adrs` — Extract decisions from existing research and planning
    documents into formal ADRs
  - `review-adr` — Review proposed ADRs for quality; accept, reject, or
    deprecate with append-only lifecycle enforcement
- Companion scripts `adr-next-number.sh` and `adr-read-status.sh` for ADR
  number assignment and status checking
- `meta/decisions/` directory for storing ADRs with sequential `ADR-NNNN`
  numbering

## [1.0.0] — 2026-03-14

Initial extraction from `~/.claude/` into a standalone Claude Code plugin.

- 7 agents: codebase-analyser, codebase-locator, codebase-pattern-finder,
  documents-analyser, documents-locator, reviewer, web-search-researcher
- 9 user-invocable skills: commit, create-plan, describe-pr, implement-plan,
  research-codebase, respond-to-pr, review-plan, review-pr, validate-plan
- 9 supporting skills: 7 review lenses + 2 output formats
- Skills organized into logical groups: git/, planning/, review/, research/
