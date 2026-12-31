//! The clap inbound adapter: the `accelerator-work` command-line surface.

use std::path::PathBuf;
use work::id_pattern::IdKey;
use work::tracker_key::TrackerKey;

use clap::Args;
use clap::Parser;
use clap::Subcommand;

/// The `accelerator-work` command-line surface: work-item lifecycle
/// primitives (`create`, `create-batch`, `show`, `checklists`, `resolve`,
/// `diff`, `update`, `sync`, `promote`, `rekey`) plus small utility
/// subcommands used by the skills that orchestrate them.
#[derive(Parser)]
#[command(name = "accelerator-work", disable_version_flag = true)]
pub struct Cli {
    #[command(subcommand)]
    pub command: Command,
}

#[derive(Subcommand)]
pub enum Command {
    /// Resolve a user-supplied work-item identifier (a path, a full ID, or
    /// a bare number) to a canonical file path.
    Resolve {
        /// The identifier to resolve: a path, a full ID (e.g. `PROJ-0042`
        /// or `0042`), or a bare legacy number (e.g. `42`).
        input: String,
    },
    /// Print the work-item template's hint values for a frontmatter field
    /// (e.g. `kind`, `status`, `priority`), one per line. Always exits 0.
    TemplateHints {
        /// The frontmatter field to extract hints for.
        field: String,
    },
    /// Print a work item: the whole file, or a single frontmatter field.
    Show {
        /// The work-item file to read.
        path: PathBuf,
        /// Print only this frontmatter field's raw value instead of the
        /// whole file.
        #[arg(long)]
        field: Option<String>,
    },
    /// List the checklists of a work item as JSON: each section with check
    /// boxes, its reference and its items. Read-only.
    ///
    /// Prints an array of `{"section": …, "headings": […], "nested_boxes": …,
    /// "items": […]}` objects in the order of the file, and `[]` when no
    /// section has a check box. A section is a heading, at any level, with the text under it up to
    /// the next one. Nothing in a code fence, an HTML comment or a quotation
    /// counts.
    ///
    /// `section` is the reference: the heading in kebab case, as in
    /// `acceptance-criteria`, with the headings above it in front where several
    /// have that name, as in `release/before-merge`. It is `null` for a section
    /// that no reference names alone, until it has a heading with a name of its
    /// own. `headings` has the texts of the headings, the outermost first.
    ///
    /// Each item is a `{"box": …, "number": …, "section": …, "text": …}`
    /// object. `box` is `"ticked"`, `"unticked"`, or `null` for an item
    /// without a box of its own. `work update --checklists` takes these objects
    /// as they are printed.
    ///
    /// A box in a nested list is part of the item around it and has no entry.
    /// `nested_boxes` counts those of the section: look in the file for their
    /// state, and change them there by hand.
    Checklists {
        /// The work-item file to read.
        path: PathBuf,
        /// List only the section with this reference, also when it has no
        /// check box. A longer reference than needed is accepted.
        #[arg(long, value_name = "REFERENCE")]
        section: Option<String>,
    },
    /// Show a per-section diff between two work-item-shaped files, for
    /// conflict-resolution review. `local` is the `-` side, `remote` is the
    /// `+` side.
    Diff {
        /// The baseline (`-`) file.
        local: PathBuf,
        /// The changed (`+`) file.
        remote: PathBuf,
    },
    /// Atomically create a new work item under the configured pattern,
    /// allocating its own ID unless `--id` names it.
    Create(Box<CreateArgs>),
    /// Create every item a JSON manifest describes, parents first, each as
    /// `create` would, linking each child's `parent` to the ID its parent
    /// took.
    ///
    /// Prints one `<ref>\t<path>\t<keyword>\t<key>` line per item, then a
    /// `#\tdetail\t<ref>\t<source>\t<path>[\t<recovery-dir>]` line for
    /// each path a `created-blocked` or `retirement-incomplete` item names.
    /// The keywords are `create --push`'s, plus `declined` (created without
    /// a push) and `pending` (an earlier create of the same content awaits
    /// promotion; the path is its draft). A pushed batch records each entry
    /// in a journal under `.accelerator/state/`, so a rerun creates only the
    /// entries it never reached.
    ///
    /// Exits with the item code of greatest precedence (see `exit_codes`),
    /// `pending` counting as 4 and `declined` as 0; a refused manifest or a
    /// parent cycle exits 2 before anything is written.
    CreateBatch(Box<CreateBatchArgs>),
    /// Atomically apply field, tag and list-field edits to an existing work
    /// item, and tick, untick or move the items of its checklists.
    Update(Box<UpdateArgs>),
    /// Write an already-created remote id into a local draft's
    /// `external_id` frontmatter field (upsert).
    LinkExternalId {
        /// The work-item file to link.
        path: PathBuf,
        /// The remote identifier to record.
        external_id: String,
    },
    /// Work-item IDs: canonicalise an existing item's ID, see the IDs
    /// allocation would give next, or check an ID for a new item.
    Id {
        #[command(subcommand)]
        action: IdAction,
    },
    #[command(
        hide = true,
        about = RETIRED_NEXT_NUMBER,
        long_about = RETIRED_NEXT_NUMBER
    )]
    NextNumber(RetiredArgs),
    #[command(
        hide = true,
        about = RETIRED_CANONICALISE_ID,
        long_about = RETIRED_CANONICALISE_ID
    )]
    CanonicaliseId(RetiredArgs),
    /// List work items from the configured directory, filtered and
    /// rendered as a table — or as a parent/child tree with `--hierarchy`.
    /// Carries a sync-status column when `work.integration` names a
    /// tracker. Read-only: never writes a file and never contacts the
    /// remote to mutate it.
    List(Box<ListArgs>),
    /// Reconcile local work items with the configured remote tracker
    /// (`work.integration`).
    ///
    /// A run may author **new** artefacts on both sides beyond updating
    /// existing ones: it creates remote issues from unsynced local drafts
    /// (bounded by `--max-pushes`, counted as pushes) and pulls untracked
    /// remote issues into new local files (bounded by `--max-pulls`, counted
    /// as pulls). Untracked discovery is scoped to the configured project, and
    /// a run that would exceed either bound refuses with zero writes (exit 5).
    /// Under `work.id_pattern: "{tracker}"` it first promotes every draft
    /// onto an issue the tracker creates for it, each counted as a push,
    /// unless `--no-promote` is given; a draft left unpromoted exits by its
    /// reason, as `work promote` does.
    ///
    /// A refused pending push is settled with `--resolve <id>=adopt:<KEY>`
    /// when the item's issue exists, or `--resolve <id>=create` when it does
    /// not; an unrecognised order, or a second order for one id, exits 2.
    ///
    /// Exit codes: 0 clean; 4 items await a human (unresolved conflicts,
    /// skipped-dirty pulls, remote-absent or indeterminate items); 70 a
    /// failure before anything for the item landed — a read, a lock, a
    /// recovery copy, a write refused for permission, a retryable tracker
    /// failure — and also an unreadable work file on a whole-corpus run, an
    /// item that could not be classified, or a failed baseline finalise: re-run
    /// once the cause on stderr is fixed; 71 a failure after something for
    /// the item may have landed, or a refused pending push; 75 a request
    /// that must change — rejected before sending, a local write refused for
    /// a reason a retry would repeat (not permissions), an undecodable or
    /// malformed work file on a whole-corpus run, or a refused order (ranked
    /// below 4 and above 74); 1 an internal error; 2 a usage error; 3 a
    /// `--target` matched no local id, path, or `external_id`; 5 refused
    /// (would exceed --max-pulls/--max-pushes, zero writes); 6 a `--target`
    /// path lies outside the work directory; 72 the configured tracker is
    /// recognised but has no client built yet; 73 work.integration is unset
    /// or names an unrecognised tracker; 74 the configured tracker is wired
    /// but its configuration or credentials are missing, or a configured
    /// work, integrations or state root it refuses: a symlink out of the
    /// repository, an outside root not set in an untracked
    /// `config.local.md`, or overlapping roots (nothing was sent). Where
    /// several apply, the highest in `71 > 1 > 4 > 75 > 74 > 70` wins.
    ///
    /// Every failure prints `error: <id-or-path-or-dash>: <operation>
    /// failed: <cause>` on stderr (`would fail` on a preview), except a
    /// refused or rolled-back key change, which is a `failed` row awaiting
    /// a human. For each create without a `--resolve` order, a preview
    /// reports the pending-push refusal, incomplete-corpus deferral or
    /// work-file failure the run would meet; a create with an order is
    /// checked against its marker only on the run. The report on stdout is
    /// authoritative: check its `failed` rows and `#\tunidentified` records
    /// whatever the exit code, since a run that exits 4 can carry retryable
    /// failures and a 71 run may also carry conflicts. Besides the item
    /// rows — whose actions include `adopt` and `relink` — it prints
    /// `#\tunidentified\t<path>\t<kind>` for each work file sync cannot use,
    /// `#\tkept-edits\t<id>\t<kind>\t<item-path>\t<copy-path>` for local
    /// edits a pull kept, `#\tadopt\t<id>\t<KEY>\t<title>` for each issue an
    /// adopt order links, and `#\tstale-dossier\t<id>\t<path>` for a conflict
    /// dossier that no longer describes its item; discovery reads
    /// `skipped\tincomplete-corpus` or `skipped\tpending-push` when it
    /// imported nothing it otherwise would.
    Sync(Box<SyncArgs>),
    /// Promote one draft onto an issue the tracker creates for it, under
    /// `work.id_pattern: "{tracker}"`: the draft ID is retired to the
    /// tracker key across `meta/`, as `work sync` does for every draft.
    ///
    /// Prints the same `<draft-id>\t<action>\t<state>\t<detail>` row and
    /// `#\tdetail` lines as `work sync`, and exits with the same code for
    /// each reason a draft is not promoted (see `exit_codes`). A draft
    /// promoted already prints `already-promoted` and exits 0.
    Promote(Box<PromoteArgs>),
    /// Re-key every work item onto the configured `work.id_pattern`.
    ///
    /// Each item whose `id` is off the pattern, whatever its shape, is
    /// retired onto its new `id` across every configured corpus root, its
    /// old `id` kept as an alias.
    ///
    /// Records the run plan under `.accelerator/state/rekey/` before the
    /// first write, so an interrupted run is finished by the next `work
    /// rekey`, and refuses over uncommitted changes, so a VCS revert can
    /// undo it. Prints one `<old> → <new>\t<path>` line per item re-keyed.
    /// `--preview` records the mapping without applying it, and a later
    /// `work rekey` applies exactly what it showed. Under `{tracker}`, a
    /// synced item takes its issue's current key, read from the tracker,
    /// and an unsynced item becomes a draft.
    ///
    /// Exit codes: 0 re-keyed, previewed, nothing to re-key, or discarded;
    /// 4 the run stopped pending a human, each refusal printing an
    /// `E_REKEY_*` code and its remedy (see `exit_codes`); 1 the run plan,
    /// the identity-run lock or a corpus path cannot be written
    /// (`E_REKEY_STATE_UNWRITABLE`, `E_REKEY_IDENTITY_RUN_LOCK_FAILED`,
    /// `E_REKEY_CORPUS_INACCESSIBLE`) or another identity command still
    /// holds the identity-run lock (`E_IDENTITY_RUN_BUSY`);
    /// 70 the tracker could not be read (`E_REKEY_TRACKER_UNREACHABLE`);
    /// 72-74 the tracker cannot be selected or configured.
    Rekey(Box<RekeyArgs>),
}

pub const RETIRED_NEXT_NUMBER: &str =
    "`work next-number` is now `work id next`";
pub const RETIRED_CANONICALISE_ID: &str =
    "`work canonicalise-id` is now `work id canonicalise`";

#[derive(Subcommand)]
pub enum IdAction {
    /// Canonicalise an existing work item's ID under the configured pattern
    /// (zero-pads a bare number, prepends the default project when the
    /// pattern needs one), for referring to that item.
    Canonicalise {
        /// The ID or bare number to canonicalise.
        input: String,
    },
    /// Print the next N sequential IDs the configured pattern would
    /// allocate. Display-only: never writes a file or commits a number.
    ///
    /// Under `work.id_pattern: "{tracker}"` the IDs are provisional draft
    /// IDs, for items written under `meta/work/drafts/`; `work create` places
    /// a draft there itself.
    Next {
        /// The project code, when the configured pattern needs one.
        #[arg(long)]
        project: Option<String>,
        /// How many sequential IDs to print.
        #[arg(long, default_value_t = 1)]
        count: u32,
    },
    /// Check an ID for a new work item, writing nothing
    ///
    /// Prints one tab-separated verdict line:
    ///
    ///   exact      <id>          the ID is in the pattern's exact shape
    ///   other-key  <id>  <key>   it is, but its key is not <key>, the
    ///                            configured key
    ///   corrected  <id>          padding its number, adding `work.key` or
    ///                            writing its key as `work.key` spells it
    ///                            puts it in the exact shape
    ///   corrected  <id>  <key>   as above, and its key is not <key>
    ///
    /// Pass <id> to `work create --id`. A request with no correction is
    /// refused as typed; a correctable one is checked, and refused if need
    /// be, in its corrected form, with the `E_ID_*` code `work create --id`
    /// gives that form (see `exit_codes`). A pass reserves nothing. An ID an
    /// interrupted `--push` create wrote reports `E_ID_TAKEN`: that item is
    /// saved unsynced, so check the tracker and reconcile it with
    /// `/sync-work-items`.
    #[command(verbatim_doc_comment)]
    Check {
        /// The requested ID.
        id: String,
    },
}

/// A retired verb's arguments, taken whatever they are so the verb can name
/// its replacement instead of failing to parse them.
#[derive(Args)]
pub struct RetiredArgs {
    #[arg(trailing_var_arg = true, allow_hyphen_values = true, hide = true)]
    pub ignored: Vec<String>,
}

fn parse_key_value(raw: &str) -> Result<(String, String), String> {
    raw.split_once('=').map_or_else(
        || Err(format!("expected KEY=VALUE, got '{raw}'")),
        |(key, value)| Ok((key.to_owned(), value.to_owned())),
    )
}

fn parse_issue_key(raw: &str) -> Result<TrackerKey, String> {
    tracker_support::issue_key_is_safe(raw, tracker::TrackerKeys::AnySupported)
        .map_err(|refusal| format!("'{raw}': {refusal}"))?;
    TrackerKey::parse_any_supported(raw)
        .ok_or_else(|| format!("'{raw}' is not shaped like an issue key"))
}

/// A `--max-pulls` / `--max-pushes` value: the same grammar the `max_items`
/// config key accepts, so a flag can express every configured bound. `0`
/// refuses all; `unlimited` lifts the bound.
fn parse_ceiling(raw: &str) -> Result<tracker::Ceiling, String> {
    tracker_support::ceiling::from_token(raw, true).ok_or_else(|| {
        format!(
            "expected a non-negative integer (0 refuses all) or `unlimited`, \
             got '{raw}'"
        )
    })
}

/// `work list`'s flags, boxed for the same reason as [`CreateArgs`]. Every
/// filter is a conjunct: an item is listed only when it satisfies all of
/// the ones supplied.
#[derive(Args)]
pub struct ListArgs {
    /// Keep only items whose `status` equals this value exactly.
    #[arg(long)]
    pub status: Option<String>,
    /// Keep only items whose `kind` equals this value exactly.
    #[arg(long)]
    pub kind: Option<String>,
    /// Keep only items whose `priority` equals this value exactly.
    #[arg(long)]
    pub priority: Option<String>,
    /// Keep only items whose `parent` canonicalises to this value (short
    /// and long ID forms compare equal).
    #[arg(long)]
    pub parent: Option<String>,
    /// Keep only items carrying this tag; repeatable, and every one
    /// supplied must be present.
    #[arg(long = "tag")]
    pub tags: Vec<String>,
    /// Render the parent/child hierarchy as a tree instead of a table.
    #[arg(long)]
    pub hierarchy: bool,
    /// Keep only items whose title contains this substring
    /// (case-insensitive).
    pub term: Option<String>,
}

/// `work update`'s flags — boxed for the same reason as [`CreateArgs`].
#[derive(Args, Clone)]
pub struct UpdateArgs {
    /// The work-item file to update.
    pub path: PathBuf,
    /// A `KEY=VALUE` scalar field to set; repeatable. Rejects `id`/
    /// `work_item_id` and every list-typed field (use `--append`/
    /// `--remove`/`--add-tag`/`--remove-tag` for those instead).
    #[arg(long = "set", value_parser = parse_key_value)]
    pub sets: Vec<(String, String)>,
    /// A tag to add; repeatable.
    #[arg(long = "add-tag")]
    pub add_tags: Vec<String>,
    /// A tag to remove; repeatable.
    #[arg(long = "remove-tag")]
    pub remove_tags: Vec<String>,
    /// A `KEY=VALUE` pair appending `VALUE` to list-typed field `KEY`
    /// (`blocks`, `blocked_by`, `derived_from`, `relates_to`); repeatable.
    #[arg(long = "append", value_parser = parse_key_value)]
    pub appends: Vec<(String, String)>,
    /// A `KEY=VALUE` pair removing `VALUE` from list-typed field `KEY`;
    /// repeatable.
    #[arg(long = "remove", value_parser = parse_key_value)]
    pub removes: Vec<(String, String)>,
    /// A JSON file naming the checklist items to tick, to untick and to move
    /// to a follow-up item.
    /// Applied together with the field changes, or not at all:
    ///
    ///   {
    ///     "tick": [
    ///       {
    ///         "box": "unticked",
    ///         "number": 1,
    ///         "section": "acceptance-criteria",
    ///         "text": "Given `a`, …"
    ///       }
    ///     ],
    ///     "untick": [
    ///       {"number": 3, "section": "acceptance-criteria"},
    ///       {"matching": "part of its text", "section": "release/checks"}
    ///     ],
    ///     "move": {
    ///       "to": {
    ///         "path": "meta/work/drafts/draft-k7mq3x-later.md",
    ///         "section": "acceptance-criteria"
    ///       },
    ///       "items": [{"number": 4, "section": "acceptance-criteria"}]
    ///     }
    ///   }
    ///
    /// Each entry has the `section` that `work checklists` gives, and names
    /// one item of it in one of three ways:
    ///
    ///   number, text and box  as `work checklists` listed it; refused when
    ///                         its text is gone from the section, its box has
    ///                         changed, or several items have its text and
    ///                         none its number
    ///   number                the item at that place in the section now
    ///   matching              the only one of the section whose text contains
    ///                         this part
    ///
    /// `tick`, `untick` and `move` may each be left out; `move` needs both of
    /// its keys. An item named by `number` or `matching` that is already in the
    /// wanted state is left as it is. Cannot be used with `--push`: push the
    /// work item afterwards.
    ///
    /// A refusal changes nothing, names its cause and, after `Error: E_…`, its
    /// remedy. It exits 2 when the request itself is at fault, 4 when a person
    /// has to look at the work items before the next attempt, and 1 otherwise.
    ///
    /// A moved item goes with its box and every line it holds after the last
    /// item of the section that `to` names, which must exist. `path` is an
    /// existing work item, and a relative one starts at the working directory.
    /// A failed move is undone. If it is cut short or cannot be undone, an item
    /// can be left in both files, but the move never takes it from both; the
    /// message, or that of the next attempt, says what each file holds. A move
    /// also stops when it finds that another program has saved either file since
    /// it began, and keeps that save. In the short gap between that check and
    /// the write, a save by another program can still be lost, or can take a
    /// moved item out of `path`, which the move then reports with the text of
    /// the item.
    ///
    /// Neither file may be named by a symbolic link to it. A link to its
    /// directory is followed.
    #[arg(
        long,
        value_name = "FILE",
        conflicts_with = "push",
        verbatim_doc_comment
    )]
    pub checklists: Option<PathBuf>,
    /// Replace the item's remote issue with its whole rendered content
    /// before writing the edit locally. Refused when the item has no
    /// `external_id` — see `create --push` for an unsynced item. Unlike
    /// `create --push`, a failed push leaves the local file untouched:
    /// exit 70 (retryable, unchanged), 71 (terminal, baseline entry
    /// cleared so the next `sync` reconciles it as a conflict) or 75
    /// (rejected before sending, unchanged).
    #[arg(long)]
    pub push: bool,
    /// Accept the rewrite the tracker left on this item's last push as the
    /// tracker's to keep, so sync stops warning of it until a push is
    /// rewritten differently. Refused when no rewrite is recorded; changes
    /// nothing but the sync baseline.
    #[arg(
        long,
        conflicts_with_all = [
            "sets", "add_tags", "remove_tags", "appends", "removes",
            "checklists", "push"
        ]
    )]
    pub accept_rewrite: bool,
}

/// `work create`'s flags — a separate [`Args`] struct (boxed at the
/// `Command::Create` call site) so this, by far the largest variant,
/// doesn't inflate every other variant's size.
#[derive(Args)]
pub struct CreateArgs {
    /// The title (a short noun phrase).
    pub title: String,
    /// The kind (e.g. `story`, `epic`, `task`, `bug`, `spike`).
    pub kind: String,
    /// The priority (e.g. `high`, `medium`, `low`).
    pub priority: String,
    /// The initial status.
    #[arg(long, default_value = "draft")]
    pub status: String,
    /// The parent work item reference (`work-item:NNNN`).
    #[arg(long)]
    pub parent: Option<String>,
    /// A tag to add; repeatable.
    #[arg(long = "tag")]
    pub tags: Vec<String>,
    /// A work item this one blocks; repeatable.
    #[arg(long = "block")]
    pub blocks: Vec<String>,
    /// A work item that blocks this one; repeatable.
    #[arg(long = "blocked-by")]
    pub blocked_by: Vec<String>,
    /// A document this item was derived from; repeatable.
    #[arg(long = "derived-from")]
    pub derived_from: Vec<String>,
    /// A related work item; repeatable.
    #[arg(long = "relates-to")]
    pub relates_to: Vec<String>,
    /// The source document reference.
    #[arg(long)]
    pub source: Option<String>,
    /// The project code, when the configured pattern needs one.
    #[arg(long)]
    pub project: Option<String>,
    /// The exact ID to write the item under, as `work.id_pattern` renders
    /// it (e.g. `0400` or `PP-0400`), instead of the next allocated number;
    /// automatic numbering continues above the highest number already used
    /// (per key under a key pattern), so an ID above it moves the sequence
    /// there. Refused, writing nothing, with `--project`, under
    /// `{tracker}`, for a `draft-` ID, for an ID not in the pattern's exact
    /// shape, and for an ID a work item already holds (see `exit_codes`).
    /// Check one first with `work id check`.
    #[arg(long)]
    pub id: Option<String>,
    /// The author. Falls back to the current VCS identity when omitted.
    #[arg(long)]
    pub author: Option<String>,
    /// The producer name recorded in the frontmatter.
    #[arg(long, default_value = "accelerator-work")]
    pub producer: String,
    /// A file whose content becomes the body (with `NNNN` and the title
    /// placeholder substituted), instead of the template's own skeleton
    /// body.
    #[arg(long = "body-file")]
    pub body_file: Option<PathBuf>,
    /// Push the new item to the configured remote tracker before writing
    /// it locally. On a retryable failure the create is retried once, then
    /// the item is saved unsynced; a terminal failure is reported and the
    /// item saved unsynced (a remote issue may already exist); a rejected
    /// request is reported, exits 75 and the item saved unsynced (nothing
    /// was sent) — see `exit_codes` for the 70/71/75 contract. The file is
    /// written either way.
    #[arg(long)]
    pub push: bool,
    /// Preview the fields a `--push` create would resolve against the
    /// configured tracker, then exit without writing a file or creating a
    /// remote issue. Prints one tab-separated line the create skill parses;
    /// exits 70 when the tracker is unreachable (the preview could not be
    /// resolved), so the caller can distinguish an unreachable tracker from
    /// an unresolvable configured value (reported as an `unresolvable`
    /// source on the line, exit 0). With `--id`, an ID the real create
    /// would refuse is refused first, as the real create refuses it, before
    /// the tracker is contacted; an ID that passes is not reserved.
    #[arg(long)]
    pub dry_run: bool,
}

/// `work create-batch`'s flags, boxed for the same reason as [`CreateArgs`].
#[derive(Args)]
pub struct CreateBatchArgs {
    /// The JSON manifest: an array of entries, each with `ref`, `title`,
    /// `kind` and `priority`, and optionally `status`, `body_file`
    /// (relative to the manifest), `tags`, `blocks`, `blocked_by`,
    /// `relates_to`, `derived_from`, `source` and `parent` — either
    /// `{"ref": "<ref>"}` naming another entry, or a typed reference to an
    /// existing item.
    #[arg(long)]
    pub manifest: PathBuf,
    /// Push every item to the configured remote tracker, as `create --push`
    /// does for one.
    #[arg(long)]
    pub push: bool,
    /// The author. Falls back to the current VCS identity when omitted.
    #[arg(long)]
    pub author: Option<String>,
    /// The producer name recorded in each item's frontmatter.
    #[arg(long, default_value = "accelerator-work")]
    pub producer: String,
}

/// `work sync`'s flags, boxed for the same reason as [`CreateArgs`].
#[derive(Args)]
#[allow(clippy::struct_excessive_bools)]
pub struct SyncArgs {
    /// Push local changes only; never write a local file.
    #[arg(long, conflicts_with = "pull_only")]
    pub push_only: bool,
    /// Pull remote changes only; never write to the remote.
    #[arg(long)]
    pub pull_only: bool,
    /// Report the actions a run would take without touching any work item.
    /// Remote reads still occur (this is what counts against rate limits)
    /// and gitignored conflict dossiers are still written, but no create,
    /// update or work-item write does.
    #[arg(long)]
    pub preview: bool,
    /// An `<id>=<order>` order; repeatable, one per id. `remote`, `local`
    /// or `skip` resolves a reported conflict; `adopt:<KEY>` links the
    /// item's existing issue and `create` creates it anew, settling a
    /// refused pending push. An unrecognised order exits 2.
    #[arg(long = "resolve", value_parser = parse_key_value)]
    pub resolutions: Vec<(String, String)>,
    /// Read each item with its own request instead of one bulk retrieval.
    #[arg(long)]
    pub per_item_reads: bool,
    /// Refuse the run if it would overwrite more than this many local files
    /// from the remote. A non-negative integer (0 refuses every pull) or
    /// `unlimited`. When present, overrides `<tracker>.pull.max_items`; when
    /// unset, defers to that config key, else the built-in 25.
    #[arg(long, value_parser = parse_ceiling)]
    pub max_pulls: Option<tracker::Ceiling>,
    /// Refuse the run if it would replace more than this many remote issues.
    /// A non-negative integer (0 refuses every push) or `unlimited`. When
    /// present, overrides `<tracker>.push.max_items`; when unset, defers to
    /// that config key, else the built-in 25.
    #[arg(long, value_parser = parse_ceiling)]
    pub max_pushes: Option<tracker::Ceiling>,
    /// Acknowledge an unbounded broadened pull.
    /// `<tracker>.pull.max_items: unlimited` combined with a broadened scope
    /// (`all_*`, or a non-empty `additional_*`) is refused fail-safe unless
    /// this is set, since the whole discovered set would be mass-created with
    /// no write bound. The work skill prompts and re-runs with this flag; set a
    /// finite `max_items` to avoid it.
    #[arg(long)]
    pub allow_unbounded: bool,
    /// Leave drafts as they are. Under `work.id_pattern: "{tracker}"` a run
    /// otherwise promotes every draft it reconciles onto an issue the
    /// tracker creates for it, counting each promotion as a push.
    #[arg(long)]
    pub no_promote: bool,
    /// Reconcile only this work item; repeatable. Accepts a local id
    /// (0042), a remote tracker key / `external_id` (PP-787), or a file
    /// path. Naming any target suppresses untracked-remote discovery.
    #[arg(long = "target")]
    pub targets: Vec<String>,
    /// Remove the local edits an earlier pull kept for this work item;
    /// repeatable. A discard happens on an apply run, which without
    /// `--target` syncs every item, so the narrow form is
    /// `--target <id> --discard-kept-edits <id>`.
    #[arg(long = "discard-kept-edits", value_name = "ID")]
    pub discard_kept_edits: Vec<String>,
}

/// `work promote`'s arguments, boxed for the same reason as [`CreateArgs`].
#[derive(Args)]
pub struct PromoteArgs {
    /// The draft's ID (`draft-xxxxxx`).
    pub draft_id: String,
    /// Adopt this existing issue as the draft's instead of creating one,
    /// after confirming the tracker holds it. The issue is never rewritten.
    /// For a draft whose earlier create may have reached the tracker.
    #[arg(
        long,
        value_name = "KEY",
        conflicts_with = "create",
        value_parser = parse_issue_key
    )]
    pub adopt: Option<TrackerKey>,
    /// Create a new issue even though an earlier create may already have
    /// reached the tracker, accepting the risk of a duplicate.
    #[arg(long)]
    pub create: bool,
}

#[derive(Args)]
pub struct RekeyArgs {
    /// Record the mapping as a proposed run plan and print one
    /// `<old> → <new>` line per item it re-keys, changing nothing under the
    /// corpus; the next `work rekey` applies exactly that mapping, or
    /// refuses if any item's identity has moved since.
    #[arg(long, conflicts_with = "discard")]
    pub preview: bool,
    /// Remove a proposed run plan; remove an in-progress run plan once every
    /// path it wrote is back as it was; with `ACCELERATOR_FORCE=1`, set aside
    /// one that cannot be read or whose paths have changed.
    #[arg(long)]
    pub discard: bool,
    /// Read each synced item's issue with its own request instead of one
    /// bulk retrieval, as for `work sync`; applies only when a
    /// `{tracker}` mapping is computed.
    #[arg(long)]
    pub per_item_reads: bool,
    /// Re-key the items under `KEY` onto `work.key` instead of letting them
    /// keep it, as for the key in use before `work.key` changed; repeatable.
    /// Only with `--preview`, whose plan the next `work rekey` applies.
    #[arg(
        long = "from-key",
        value_name = "KEY",
        requires = "preview",
        value_parser = parse_folded_key
    )]
    pub from_key: Vec<IdKey>,
}

fn parse_folded_key(raw: &str) -> Result<IdKey, String> {
    IdKey::parse(raw).map_err(|error| error.to_string())
}

#[cfg(test)]
mod tests {
    use clap::Parser as _;

    use super::parse_ceiling;
    use super::Cli;
    use tracker::Ceiling;

    #[test]
    fn a_non_negative_integer_including_zero_parses_to_a_bound() {
        assert_eq!(parse_ceiling("25"), Ok(Ceiling::Bounded(25)));
        assert_eq!(parse_ceiling("0"), Ok(Ceiling::Bounded(0)));
    }

    #[test]
    fn create_batch_rejects_an_id_argument() {
        let parsed = Cli::try_parse_from([
            "accelerator-work",
            "create-batch",
            "--manifest",
            "m.json",
            "--id",
            "0400",
        ]);

        assert!(parsed.is_err());
    }

    #[test]
    fn accepting_a_rewrite_refuses_every_edit_beside_it() {
        for edit in [
            vec!["--push"],
            vec!["--set", "status=done"],
            vec!["--add-tag", "api"],
            vec!["--remove-tag", "api"],
            vec!["--append", "blocks=0002"],
            vec!["--remove", "blocks=0002"],
            vec!["--checklists", "request.json"],
        ] {
            let parsed = Cli::try_parse_from(
                ["work", "update", "0001.md", "--accept-rewrite"]
                    .into_iter()
                    .chain(edit.iter().copied()),
            );

            assert_eq!(
                parsed.err().map(|error| error.kind()),
                Some(clap::error::ErrorKind::ArgumentConflict),
                "{edit:?}"
            );
        }
        assert!(Cli::try_parse_from([
            "work",
            "update",
            "0001.md",
            "--accept-rewrite"
        ])
        .is_ok());
    }

    #[test]
    fn a_dry_run_accepts_an_id() {
        let parsed = Cli::try_parse_from([
            "accelerator-work",
            "create",
            "T",
            "task",
            "low",
            "--dry-run",
            "--id",
            "0400",
        ]);

        assert!(parsed.is_ok());
    }

    #[test]
    fn adopt_and_create_are_mutually_exclusive() {
        let parsed = Cli::try_parse_from([
            "accelerator-work",
            "promote",
            "draft-aaaaaa",
            "--adopt",
            "PP-900",
            "--create",
        ]);

        assert!(parsed.is_err());
    }

    #[test]
    fn preview_and_discard_are_mutually_exclusive() {
        let parsed = Cli::try_parse_from([
            "accelerator-work",
            "rekey",
            "--preview",
            "--discard",
        ]);

        assert!(parsed.is_err());
    }

    #[test]
    fn adopt_accepts_only_a_key_shaped_like_an_issue_key() {
        let adopting = |key: &str| {
            Cli::try_parse_from([
                "accelerator-work",
                "promote",
                "draft-aaaaaa",
                "--adopt",
                key,
            ])
        };

        assert!(adopting("MY_PROJ-12").is_ok());
        assert!(adopting("PP-1/../../..").is_err());
        assert!(adopting("../../etc").is_err());
    }

    #[test]
    fn the_unlimited_token_parses_to_the_unbounded_ceiling() {
        assert_eq!(parse_ceiling("unlimited"), Ok(Ceiling::Unlimited));
    }

    #[test]
    fn a_non_numeric_non_unlimited_token_is_a_parse_error() {
        assert!(parse_ceiling("lots").is_err());
        assert!(parse_ceiling("-1").is_err());
        assert!(parse_ceiling("2.5").is_err());
    }
}
