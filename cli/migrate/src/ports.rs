//! Locally-declared outbound ports satisfied by `migrate-adapters`.
//!
//! `migrate` itself never imports `config`/`vcs`/`store` directly — every
//! capability a migration or the lifecycle engine needs is reached through
//! one of these traits.

use std::fmt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use corpus::DocTypeCatalogue;

use crate::interactive::Decision;
use crate::interactive::Transformation;
use crate::run_base::RunBase;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MigrationError(pub String);

impl MigrationError {
    pub fn new(message: impl Into<String>) -> Self {
        Self(message.into())
    }
}

impl fmt::Display for MigrationError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.0)
    }
}

impl std::error::Error for MigrationError {}

impl From<MigrationError> for kernel::Error {
    fn from(error: MigrationError) -> Self {
        Self::Failed(error.0)
    }
}

/// `migrate`'s own shape, mirroring `config::paths::DocTypeDir`'s fields.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DocTypeDir {
    pub doc_type: String,
    pub dir: PathBuf,
}

/// The target-existence-check port migration 0007 needs.
///
/// Declared here, alongside `MigrationContext`'s other capabilities, rather
/// than as `corpus::CorpusIndex` — no such type exists in `corpus`.
pub trait CorpusIndex {
    fn target_exists(&self, target_type: &str, target_id: &str) -> bool;
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum VersionControl {
    Git,
    Jj,
}

impl VersionControl {
    /// The command that stops tracking `path` while leaving it on disk.
    #[must_use]
    pub fn untrack_command(self, path: &Path) -> String {
        match self {
            Self::Git => format!("git rm --cached -r {}", path.display()),
            Self::Jj => format!("jj file untrack {}", path.display()),
        }
    }
}

/// Which version control encloses a directory, and which files under it
/// that version control tracks.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TrackedState {
    pub kind: VersionControl,
    pub tracked: Vec<PathBuf>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TextFile {
    Utf8(String),
    NotUtf8,
}

/// The capabilities every migration's `apply()`/`apply_decision()`
/// implementation receives.
///
/// `write` is the only *content-mutation* path available to a migration —
/// routing every write through one method is what lets the path manifest be
/// recorded as a side effect of the call itself, rather than as a discipline
/// each migration author must remember. `merge_move` is the one other
/// mutation primitive (whole-file/whole-directory relocation, needed by the
/// directory-rename and state-relocation migrations); it is not
/// content-writing, so it is not manifest-tracked the same way — the
/// migrations that use it own their own idempotency self-check instead.
///
/// `read`/`list_md_files`/`config_value` default to the empty/absent case so
/// the lifecycle-engine test doubles (`migrate/tests/lifecycle.rs`,
/// `engine.rs`), which never exercise a real migration, do not need updating
/// every time a migration's own needs grow this trait. `doc_type_dirs`
/// and `read_text` are the exceptions: their defaults error, because an
/// absent answer would let a migration mistake a context that cannot answer
/// strictly for one that resolved no directory or found no file.
pub trait MigrationContext {
    /// Every doc type's directory, resolved from the configuration as it
    /// stands at the call, so a migration that rewrites a `paths.*` key reads
    /// its new directory.
    ///
    /// # Errors
    /// [`MigrationError`] when the configuration cannot be read, resolves
    /// to an unsafe or overlapping set of doc roots, or this context does not
    /// implement the lookup.
    fn doc_type_dirs(&self) -> Result<Vec<DocTypeDir>, MigrationError> {
        Err(MigrationError::new(
            "doc_type_dirs is not implemented by this context",
        ))
    }

    /// The doc types the running build declares.
    fn doc_types(&self) -> &DocTypeCatalogue;

    /// # Errors
    /// [`MigrationError`] when the doc type directories it indexes cannot be
    /// resolved.
    fn corpus_index(&self) -> Result<&dyn CorpusIndex, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the write is refused or fails.
    fn write(&self, path: &Path, content: &str) -> Result<(), MigrationError>;

    /// Like [`Self::write`], but forces owner-only (`0600`) permissions on the
    /// written file.
    ///
    /// For the personal `config.local.md` and its backup sidecar, which carry
    /// secrets and must not be world-readable at rest — the default
    /// temp-file-plus-rename fresh mode is not owner-only. Defaults to
    /// [`Self::write`] for contexts with no permission concern.
    ///
    /// # Errors
    /// [`MigrationError`] when the write is refused or fails.
    fn write_private(
        &self,
        path: &Path,
        content: &str,
    ) -> Result<(), MigrationError> {
        self.write(path, content)
    }

    /// The project root every migration-relative path is joined against.
    fn root(&self) -> &Path {
        Path::new(".")
    }

    /// A full-stack (personal-over-team, catalogue-default-falling-back)
    /// config lookup, matching `accelerator config get --allow-legacy-layout
    /// <key>` (a bare cross-level read folds the built-in default; an empty
    /// `--default ""` falls through to it identically) — including keys the
    /// catalogue no longer recognises, since migrations read pre-rename legacy
    /// key names.
    ///
    /// `Ok(None)` never means "genuinely unreadable" — an unset key still
    /// resolves `Ok` (to its catalogue default, rendered, possibly empty).
    /// `Err` is reserved for a real config-read failure (a corrupted
    /// `.accelerator/config.md`, for instance) — a config-reading migration
    /// must hard-abort on exactly this, not silently treat corruption as
    /// "key absent."
    ///
    /// # Errors
    /// [`MigrationError`] when the config file itself cannot be read or
    /// parsed.
    fn config_value(
        &self,
        _key: &str,
    ) -> Result<Option<String>, MigrationError> {
        Ok(None)
    }

    /// Like [`Self::config_value`], but `Ok(None)` when `key` resolves only
    /// to its catalogue default rather than an explicit team/personal
    /// override — the "is this pinned?" question migration 0003's
    /// pinned-override warnings need, distinct from "what's the effective
    /// value?". Same `Err` reservation as `config_value`.
    ///
    /// # Errors
    /// [`MigrationError`] when the config file itself cannot be read or
    /// parsed.
    fn configured_path_override(
        &self,
        _key: &str,
    ) -> Result<Option<String>, MigrationError> {
        Ok(None)
    }

    /// The version control enclosing `under`, and every file beneath it
    /// that version control tracks; `None` when no repository encloses it
    /// or it cannot be asked.
    fn version_control(&self, _under: &Path) -> Option<TrackedState> {
        None
    }

    /// `Ok(None)` when `path` does not exist. Decodes lossily; use
    /// [`read_text`](Self::read_text) when the content may be written back.
    ///
    /// # Errors
    /// [`MigrationError`] when a present file cannot be read.
    fn read(&self, _path: &Path) -> Result<Option<String>, MigrationError> {
        Ok(None)
    }

    /// `Ok(None)` when `path` does not exist. Unlike [`read`](Self::read),
    /// never decodes lossily, so a migration can leave a file that is not
    /// UTF-8 byte-identical.
    ///
    /// # Errors
    /// [`MigrationError`] when a present file cannot be read, or when this
    /// context does not implement strict reads.
    fn read_text(
        &self,
        _path: &Path,
    ) -> Result<Option<TextFile>, MigrationError> {
        Err(MigrationError::new(
            "read_text is not implemented by this context",
        ))
    }

    /// Whether `path` exists and is a directory.
    fn dir_exists(&self, _path: &Path) -> bool {
        false
    }

    /// Removes `path` if present; a no-op (not an error) when it is absent
    /// — mirrors `rm -f`.
    ///
    /// # Errors
    /// [`MigrationError`] when a present file cannot be removed.
    fn remove_file(&self, _path: &Path) -> Result<(), MigrationError> {
        Ok(())
    }

    /// Removes `path` if it is an empty directory; returns whether it was
    /// removed. A non-empty directory is left in place (`Ok(false)`, not an
    /// error) — mirrors `rmdir 2>/dev/null`'s soft-fail contract.
    ///
    /// # Errors
    /// [`MigrationError`] when `path` exists but is not a directory, or the
    /// removal fails for a reason other than non-emptiness.
    fn remove_dir_if_empty(
        &self,
        _path: &Path,
    ) -> Result<bool, MigrationError> {
        Ok(false)
    }

    /// Every `.md` file under `dir`, recursively, sorted.
    ///
    /// # Errors
    /// [`MigrationError`] when the walk itself fails (an absent `dir` is
    /// `Ok(Vec::new())`, not an error).
    fn list_md_files(
        &self,
        _dir: &Path,
    ) -> Result<Vec<PathBuf>, MigrationError> {
        Ok(Vec::new())
    }

    /// Every file and directory under `dir`, recursively, sorted — the
    /// unfiltered counterpart to [`Self::list_md_files`], for a scaffold
    /// presence check that must see non-`.md` entries too.
    ///
    /// # Errors
    /// [`MigrationError`] when the walk itself fails (an absent `dir` is
    /// `Ok(Vec::new())`, not an error).
    fn list_all_under(
        &self,
        _dir: &Path,
    ) -> Result<Vec<PathBuf>, MigrationError> {
        Ok(Vec::new())
    }

    /// Renders `bare_number` (e.g. `"0001"`) as a canonical work-item ID
    /// under the configured `work.id_pattern`/`work.default_project_code`.
    /// Only migration 0002 calls this; other migrations have no need for
    /// it, so it defaults to an error rather than requiring every test
    /// double to implement pattern compilation.
    ///
    /// # Errors
    /// [`MigrationError`] when the configured pattern is malformed or this
    /// context does not implement pattern rendering.
    fn canonicalise_work_item_id(
        &self,
        _bare_number: &str,
    ) -> Result<String, MigrationError> {
        Err(MigrationError::new(
            "canonicalise_work_item_id is not implemented by this context",
        ))
    }

    /// Runs `accelerator corpus frontmatter validate` in-process (no
    /// subprocess) over `files` — an empty slice validates the whole
    /// configured corpus, matching the CLI's own "no `--dir`/`--file`"
    /// convention. Only migration 0007 calls this, so it defaults to an
    /// error rather than requiring every test double to implement
    /// frontmatter validation.
    ///
    /// # Errors
    /// [`MigrationError`] naming every structural or referential violation
    /// found.
    fn validate_frontmatter(
        &self,
        _files: &[PathBuf],
    ) -> Result<(), MigrationError> {
        Err(MigrationError::new(
            "validate_frontmatter is not implemented by this context",
        ))
    }

    /// The value of `content`'s frontmatter, whatever its root; unfenced or
    /// empty frontmatter is an empty mapping.
    ///
    /// # Errors
    /// [`MigrationError`] for an unterminated fence, invalid YAML or a tagged
    /// node, or when this context does not implement frontmatter parsing.
    fn parse_frontmatter(
        &self,
        _content: &str,
    ) -> Result<corpus::FrontmatterValue, MigrationError> {
        Err(MigrationError::new(
            "parse_frontmatter is not implemented by this context",
        ))
    }

    /// The raw text between `content`'s fences, whatever its root; empty for
    /// unfenced content. Only migration 0008 calls this.
    ///
    /// # Errors
    /// [`MigrationError`] for an unterminated fence, or when this context
    /// does not implement frontmatter splitting.
    fn frontmatter_text(
        &self,
        _content: &str,
    ) -> Result<String, MigrationError> {
        Err(MigrationError::new(
            "frontmatter_text is not implemented by this context",
        ))
    }

    /// `content` with its frontmatter re-rendered through the canonical
    /// emitter. Only migration 0008 calls this.
    ///
    /// # Errors
    /// [`MigrationError`] when the frontmatter cannot be parsed or rendered,
    /// or this context does not implement canonical rendering.
    fn render_canonical(
        &self,
        _content: &str,
    ) -> Result<String, MigrationError> {
        Err(MigrationError::new(
            "render_canonical is not implemented by this context",
        ))
    }

    /// Recomputes the `/sync-work-items` change-detection baseline for every
    /// tracked item that was `Synced` before this run, so a migration that
    /// rewrites work items does not reclassify items that were in sync before
    /// it as locally modified. `pre_migration` carries each rewritten file's
    /// pre-migration bytes, so an entry's pre-migration digest can still be
    /// computed after the files on disk have been rewritten. A pre-run
    /// diverged entry keeps its baseline, so its pending push survives.
    /// Returns the number of realigned baseline entries.
    ///
    /// # Errors
    /// [`MigrationError`] when a baseline file cannot be read or written.
    fn realign_sync_baseline(
        &self,
        _pre_migration: &[(PathBuf, String)],
    ) -> Result<usize, MigrationError> {
        Ok(0)
    }

    /// Moves `src` onto `dst`, merging directories recursively: an absent
    /// destination is a plain move; a type mismatch or same-named leaf
    /// collision is source-wins; two directories merge entry-by-entry, then
    /// the now-empty source is removed. A no-op when `src` does not exist.
    ///
    /// # Errors
    /// [`MigrationError`] when the destination is unsafe (empty, root, or
    /// path-escaping) or the underlying filesystem operation fails.
    fn merge_move(
        &self,
        _src: &Path,
        _dst: &Path,
    ) -> Result<(), MigrationError> {
        Ok(())
    }
}

/// The applied/skipped ledger's file-backed persistence.
///
/// Ledger files are runner-managed bookkeeping — distinct from
/// `MigrationContext::write`'s manifest-tracked mutation path.
pub trait LedgerStore {
    /// # Errors
    /// [`MigrationError`] when the ledger cannot be read.
    fn applied(&self) -> Result<Vec<String>, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the ledger cannot be written.
    fn write_applied(&self, ids: &[String]) -> Result<(), MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the skip list cannot be read.
    fn skipped(&self) -> Result<Vec<String>, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the skip list cannot be written.
    fn write_skipped(&self, ids: &[String]) -> Result<(), MigrationError>;
}

/// A held run-level advisory lock, released on `Drop` by whatever concrete
/// guard the adapter wraps — the domain crate never names that type.
pub struct RunLockGuard(#[allow(dead_code)] Box<dyn std::any::Any>);

impl RunLockGuard {
    pub fn new(guard: impl std::any::Any) -> Self {
        Self(Box::new(guard))
    }
}

/// Held for the whole of a default run — every migration's ledger append,
/// not just the first — so two concurrent `accelerator migrate` invocations
/// never interleave writes.
pub trait RunLock {
    /// # Errors
    /// [`MigrationError`] naming the current holder when acquisition times
    /// out.
    fn acquire(&self) -> Result<RunLockGuard, MigrationError>;
}

/// The run base the working copy is on, and every repo-relative path with
/// uncommitted changes relative to it, read together so the two agree.
pub struct WorkingCopyObservation {
    pub run_base: Option<RunBase>,
    pub dirty_paths: Vec<String>,
}

pub trait WorkingCopy {
    /// Keeps only the dirty paths under the given root prefixes.
    ///
    /// # Errors
    /// [`MigrationError`] when the observation itself fails (not: when it
    /// finds changes).
    fn observe(
        &self,
        roots: &[&str],
    ) -> Result<WorkingCopyObservation, MigrationError>;
}

/// The per-run path manifest and the run base recorded beside it.
///
/// The usability gate is modelled directly in the return shape:
/// `Ok(None)` is "absent, unreadable, or (run base only) empty" — never
/// distinguished further, since every one of those states resolves toward
/// the same fail-closed treatment.
pub trait ManifestStore {
    /// # Errors
    /// [`MigrationError`] when the manifest is present but unreadable.
    fn manifest(&self) -> Result<Option<Vec<String>>, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the manifest cannot be written.
    fn write_manifest(&self, paths: &[String]) -> Result<(), MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the manifest cannot be appended to.
    fn append_manifest_path(&self, path: &str) -> Result<(), MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the record is present but unreadable.
    fn recorded_run_base(&self) -> Result<Option<RunBase>, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the record cannot be written.
    fn record_run_base(
        &self,
        run_base: Option<&RunBase>,
    ) -> Result<(), MigrationError>;

    /// Deletes both the manifest and the recorded run base.
    ///
    /// # Errors
    /// [`MigrationError`] when either cannot be removed.
    fn clear(&self) -> Result<(), MigrationError>;
}

/// Realigns every integration's sync baseline under one integrations root
/// after a migration rewrites work items.
pub trait SyncBaselines {
    /// `pre_migration` carries each rewritten file's pre-migration content.
    /// Returns the number of realigned entries.
    ///
    /// # Errors
    /// [`MigrationError`] when the root cannot be listed or a baseline cannot
    /// be read or written.
    fn realign(
        &self,
        integrations_root: &Path,
        pre_migration: &[(PathBuf, String)],
    ) -> Result<usize, MigrationError>;
}

/// Work-item identity, answered by the work context.
pub trait WorkItemIdentity {
    /// `raw` in canonical form under `pattern`, with `key` read only when
    /// the pattern names the key token.
    ///
    /// # Errors
    /// [`MigrationError`] when `pattern` or `key` is malformed, or `raw` is
    /// not an ID under them.
    fn canonicalise(
        &self,
        raw: &str,
        pattern: &str,
        key: Option<&str>,
    ) -> Result<String, MigrationError>;
}

/// One migration's interactive session log, bound to its own path at
/// construction.
///
/// Timestamping a record is the adapter's job — the domain engine supplies
/// only what it actually decided, not a wall-clock reading, keeping
/// `run_interactive` deterministic and independent of `SystemTime`.
pub trait SessionLog {
    /// # Errors
    /// [`MigrationError`] when the log is present but unreadable or invalid.
    fn records(&self) -> Result<Vec<corpus::Record>, MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the write fails.
    fn append(
        &self,
        key: &str,
        outcome: corpus::Outcome,
        proposed_value: &str,
        user_value: Option<&str>,
    ) -> Result<(), MigrationError>;

    /// # Errors
    /// [`MigrationError`] when the removal fails.
    fn remove_by_key(&self, key: &str) -> Result<(), MigrationError>;
}

/// Each interactive migration owns its own session log, at its own path —
/// this is what binds a fresh [`SessionLog`] to the right one for a given
/// migration id.
pub trait SessionLogFactory {
    fn for_migration(&self, id: &str) -> Box<dyn SessionLog + '_>;
}

/// `Eof` is distinct from `Timeout`.
///
/// It's what a TTY source returns if stdin closes mid-session (the reader
/// thread's channel disconnects rather than timing out) — a real, different
/// code path, not a spare variant. The engine treats it identically to
/// `Timeout`'s terminal contract.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DecisionError {
    NoInputAvailable,
    Timeout,
    Eof,
}

pub trait DecisionSource {
    /// # Errors
    /// [`DecisionError`] when no decision is available within `timeout`, or
    /// at all.
    fn next_decision(
        &self,
        transformation: &Transformation,
        timeout: Duration,
    ) -> Result<Decision, DecisionError>;
}

/// Selected when stdin is not a TTY and no decisions file was supplied.
///
/// Returns `NoInputAvailable` synchronously on the very first call, without
/// reading or otherwise consulting `timeout` at all — no `Instant`, no
/// sleep, no channel wait. This is what gives the structured-stall path its
/// "timeout never armed" guarantee: the engine's call site is genuinely
/// generic (it always calls `next_decision(t, timeout)` the same way
/// regardless of which source is active), so the guarantee has to come from
/// this implementation, not a call-site special case.
pub struct NoInputDecisionSource;

impl DecisionSource for NoInputDecisionSource {
    fn next_decision(
        &self,
        _transformation: &Transformation,
        _timeout: Duration,
    ) -> Result<Decision, DecisionError> {
        Err(DecisionError::NoInputAvailable)
    }
}

pub struct PreviewEntry<'a> {
    pub id: &'a str,
    pub description: &'a str,
}

/// Reports lifecycle events for the caller to render.
///
/// Every user-facing string this engine emits is rendered by the caller
/// (`migrate-cli`'s `render` module owns the exact output literals) —
/// `migrate` itself only reports *which* event happened and in what order,
/// preserving the interleaved stdout/stderr sequencing without the domain
/// crate depending on `migrate-cli`.
pub trait Reporter {
    fn preview(&self, pending: &[PreviewEntry<'_>]);
    fn no_pending_migrations(&self, skipped: &[String]);
    fn unknown_applied_id(&self, id: &str);
    fn unknown_skipped_id(&self, id: &str);
    fn applied_and_skipped(&self, id: &str);
    fn migration_running(&self, id: &str);
    fn migration_applied(&self, id: &str);
    fn migration_no_op(&self, id: &str);
    fn migration_failed(&self, id: &str, error: &MigrationError);
    fn summary(
        &self,
        applied: usize,
        skipped: &[String],
        pending_remaining: usize,
    );

    /// A predicate's `Fail(message)`, relayed verbatim — the message is
    /// NOT re-wrapped.
    fn interactive_fail(&self, id: &str, message: &str);

    /// A `validate_edit` rejection: `"[interactive] {message}"`.
    fn interactive_validation_rejected(&self, message: &str);

    /// The structured stall: no decision input was available for `id`,
    /// and `pending_keys` names every undecided transformation from the
    /// stalled one onward, in emission order.
    fn interactive_stalled(&self, id: &str, pending_keys: &[String]);

    /// A `DecisionSource::Timeout`/`Eof`.
    fn interactive_timeout(&self, id: &str);
}
