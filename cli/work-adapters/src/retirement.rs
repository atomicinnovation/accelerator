//! Applying a [`RetirementPlan`] all-or-nothing across the corpus, and the
//! one path that plans, applies and cleans up a retirement.

use std::convert::Infallible;
use std::path::Path;
use std::path::PathBuf;

use corpus::lock::ExclusiveLock;
use corpus::lock::HeldLock;
use corpus::lock::LockName;
use corpus::scan::CorpusWalker;
use corpus::scan::FileReader;
use corpus::store::AtomicWrite;
use corpus::store::CopyComparison;
use corpus::store::ExclusiveCreate;
use corpus::store::FileRemove;
use corpus::store::KeptState;
use corpus::store::RecoveryCopies;
use corpus::StoreError;
use work::id_scheme::IdScheme;
use work::identity::ItemIdentity;
use work::identity_run::IdentityRunGuard;
use work::retirement::plan_retirement;
use work::retirement::CorpusFile;
use work::retirement::Retirement;
use work::retirement::RetirementCause;
use work::retirement::RetirementCauseKind;
use work::retirement::RetirementFailure;
use work::retirement::RetirementPlan;
use work::retirement::RetirementRefusal;
use work::retirement::RECOVERY_PARENT;
use work::work_item_files::identities;
use work::work_item_files::WorkItemFile;
use work::work_item_files::DRAFTS_DIRECTORY;

use crate::sync::baseline_store::BaselineStore;
use crate::sync::fetch::WorkingCopyStatus;

#[derive(Clone, Copy)]
pub struct RetirementFiles<'a> {
    pub reader: &'a dyn FileReader,
    pub writer: &'a dyn AtomicWrite,
    pub creator: &'a dyn ExclusiveCreate,
    pub remover: &'a dyn FileRemove,
    pub file_locks: &'a dyn ExclusiveLock,
    pub recovery: &'a dyn RecoveryCopies,
}

/// Where the corpus lives: every root it is walked from, and the work
/// directory inside it.
#[derive(Clone, Copy)]
pub struct CorpusLayout<'a> {
    pub roots: &'a [PathBuf],
    pub work_dir: &'a Path,
    pub scheme: &'a IdScheme,
}

#[derive(Clone, Copy)]
pub struct RetirementPorts<'a> {
    pub files: RetirementFiles<'a>,
    pub layout: CorpusLayout<'a>,
    pub walker: &'a dyn CorpusWalker,
    pub status: &'a dyn WorkingCopyStatus,
    pub lock: &'a dyn ExclusiveLock,
    /// The sync baseline, or `None` when no integration is configured and
    /// so no baseline entry can name the retiring item.
    pub baseline: Option<&'a BaselineStore<'a>>,
}

/// Proof that the caller holds the retirement lock, so no retirement can
/// apply unlocked.
///
/// Only [`acquire_retirement_lock`] mints one, and only inside an identity
/// run:
///
/// ```compile_fail
/// use corpus::lock::ExclusiveLock;
/// use work_adapters::retirement::acquire_retirement_lock;
///
/// fn outside_an_identity_run(lock: &dyn ExclusiveLock) {
///     let _ = acquire_retirement_lock(lock);
/// }
/// ```
pub struct RetirementLockGuard {
    _held: HeldLock,
}

/// # Errors
///
/// [`StoreError`] when the lock cannot be taken.
pub fn acquire_retirement_lock(
    lock: &dyn ExclusiveLock,
    _within: &IdentityRunGuard,
) -> Result<RetirementLockGuard, StoreError> {
    lock.acquire(&LockName::Retirement)
        .map(|held| RetirementLockGuard { _held: held })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FinishFailure {
    Refused(RetirementRefusal),
    Failed(RetirementFailure),
}

/// Every markdown file under the corpus roots with its content and
/// dirtiness.
///
/// # Errors
///
/// A [`kernel::Error`] when a root or a file cannot be read.
pub fn corpus_files(
    walker: &dyn CorpusWalker,
    reader: &dyn FileReader,
    status: &dyn WorkingCopyStatus,
    roots: &[PathBuf],
) -> Result<Vec<CorpusFile>, kernel::Error> {
    let mut paths = walker.walk_markdown(roots)?;
    paths.sort();
    paths.dedup();
    let mut files = Vec::with_capacity(paths.len());
    for path in paths {
        if let Some(content) = reader.read(&path)? {
            let dirtiness = status.is_dirty(&path);
            files.push(CorpusFile {
                path,
                content,
                dirtiness,
            });
        }
    }
    Ok(files)
}

fn is_work_item_file(path: &Path, work_dir: &Path) -> bool {
    let parent = path.parent();
    parent == Some(work_dir)
        || parent == Some(work_dir.join(DRAFTS_DIRECTORY).as_path())
}

fn work_items(corpus: &[CorpusFile], work_dir: &Path) -> Vec<WorkItemFile> {
    corpus
        .iter()
        .filter(|file| is_work_item_file(&file.path, work_dir))
        .map(|file| WorkItemFile {
            path: file.path.clone(),
            content: file.content.clone(),
        })
        .collect()
}

fn cause(path: &Path, kind: RetirementCauseKind) -> RetirementCause {
    RetirementCause {
        path: path.to_path_buf(),
        kind,
    }
}

fn store_cause(path: &Path, error: StoreError) -> RetirementCause {
    let kind = match error {
        StoreError::AlreadyExists { .. } => RetirementCauseKind::TargetAppeared,
        other => RetirementCauseKind::Store(other),
    };
    cause(path, kind)
}

enum Step<'a> {
    Rewrite {
        path: &'a Path,
        original: &'a str,
        content: &'a str,
    },
    Create {
        path: &'a Path,
        content: &'a str,
    },
    Remove {
        path: &'a Path,
        original: &'a str,
    },
    RenameBaseline(&'a BaselineStore<'a>),
}

fn steps<'a>(
    plan: &'a RetirementPlan,
    baseline: Option<&'a BaselineStore<'a>>,
) -> Vec<Step<'a>> {
    let mut steps: Vec<Step<'_>> = plan
        .rewrites
        .iter()
        .map(|rewrite| Step::Rewrite {
            path: &rewrite.path,
            original: &rewrite.original,
            content: &rewrite.content,
        })
        .collect();
    if let Some(content) = &plan.retired_item {
        steps.push(Step::Create {
            path: &plan.to,
            content,
        });
    }
    if let Some(original) = &plan.from_original {
        steps.push(Step::Remove {
            path: &plan.from,
            original,
        });
    }
    steps.extend(baseline.map(Step::RenameBaseline));
    steps
}

fn touched_paths(plan: &RetirementPlan) -> Vec<PathBuf> {
    let mut paths: Vec<PathBuf> = plan
        .rewrites
        .iter()
        .map(|rewrite| rewrite.path.clone())
        .collect();
    if plan.from_original.is_some() {
        paths.push(plan.from.clone());
    }
    if plan.retired_item.is_some() {
        paths.push(plan.to.clone());
    }
    paths.sort();
    paths.dedup();
    paths
}

fn snapshot_of<'a>(plan: &'a RetirementPlan, path: &Path) -> Option<&'a str> {
    plan.rewrites
        .iter()
        .find(|rewrite| rewrite.path == path)
        .map(|rewrite| rewrite.original.as_str())
        .or_else(|| {
            (plan.from == path)
                .then_some(plan.from_original.as_deref())
                .flatten()
        })
}

fn current(
    reader: &dyn FileReader,
    path: &Path,
) -> Result<Option<String>, RetirementCause> {
    reader.read(path).map_err(|error| {
        cause(
            path,
            RetirementCauseKind::Store(StoreError::Io {
                path: path.display().to_string(),
                detail: error.to_string(),
            }),
        )
    })
}

fn save_recovery_copies(
    plan: &RetirementPlan,
    files: &RetirementFiles<'_>,
) -> Result<(), RetirementCause> {
    if plan.recovery.is_empty() {
        return Ok(());
    }
    files
        .recovery
        .prepare(&plan.recovery_dir)
        .map_err(|error| store_cause(&plan.recovery_dir, error))?;
    for path in &plan.recovery {
        let Some(bytes) = snapshot_of(plan, path) else {
            continue;
        };
        match files.recovery.write_once(
            &plan.recovery_dir,
            path,
            bytes.as_bytes(),
        ) {
            Ok(()) | Err(StoreError::AlreadyExists { .. }) => {}
            Err(error) => return Err(store_cause(path, error)),
        }
    }
    Ok(())
}

fn lock_touched_files(
    plan: &RetirementPlan,
    locks: &dyn ExclusiveLock,
) -> Result<Vec<HeldLock>, RetirementCause> {
    touched_paths(plan)
        .into_iter()
        .map(|path| {
            locks
                .acquire(&LockName::ForFile(path.clone()))
                .map_err(|error| store_cause(&path, error))
        })
        .collect()
}

fn verify_unchanged(
    plan: &RetirementPlan,
    reader: &dyn FileReader,
) -> Result<(), RetirementCause> {
    let changed =
        |path: &Path| cause(path, RetirementCauseKind::ChangedSinceSnapshot);
    for rewrite in &plan.rewrites {
        if current(reader, &rewrite.path)?.as_deref()
            != Some(rewrite.original.as_str())
        {
            return Err(changed(&rewrite.path));
        }
    }
    if let Some(original) = &plan.from_original {
        if current(reader, &plan.from)?.as_deref() != Some(original.as_str()) {
            return Err(changed(&plan.from));
        }
    }
    if plan.retired_item.is_some() && current(reader, &plan.to)?.is_some() {
        return Err(cause(&plan.to, RetirementCauseKind::TargetAppeared));
    }
    Ok(())
}

fn take(
    step: &Step<'_>,
    plan: &RetirementPlan,
    files: &RetirementFiles<'_>,
) -> Result<(), RetirementCause> {
    match step {
        Step::Rewrite { path, content, .. } => files
            .writer
            .write(path, content.as_bytes())
            .map_err(|error| store_cause(path, error)),
        Step::Create { path, content } => files
            .creator
            .create_new(path, content.as_bytes())
            .map_err(|error| store_cause(path, error)),
        Step::Remove { path, .. } => files
            .remover
            .remove(path)
            .map_err(|error| store_cause(path, error)),
        Step::RenameBaseline(baseline) => baseline
            .rename(&plan.baseline_rename.from, &plan.baseline_rename.to)
            .map_err(|error| store_cause(baseline.path(), error)),
    }
}

/// Reverses one taken step, unless the path has changed since the
/// retirement wrote it: those edits are someone else's, so the path is left
/// for a person to merge and reported.
fn undo(step: &Step<'_>, files: &RetirementFiles<'_>) -> Result<(), PathBuf> {
    let unrestored = |path: &Path| path.to_path_buf();
    match step {
        Step::Rewrite {
            path,
            original,
            content,
        } => {
            let still_ours = current(files.reader, path)
                .ok()
                .flatten()
                .is_some_and(|now| now == *content);
            if !still_ours {
                return Err(unrestored(path));
            }
            files
                .writer
                .write(path, original.as_bytes())
                .map_err(|_| unrestored(path))
        }
        Step::Create { path, content } => {
            let still_ours = current(files.reader, path)
                .ok()
                .flatten()
                .is_some_and(|now| now == *content);
            if !still_ours {
                return Err(unrestored(path));
            }
            files.remover.remove(path).map_err(|_| unrestored(path))
        }
        Step::Remove { path, original } => files
            .creator
            .create_new(path, original.as_bytes())
            .map_err(|_| unrestored(path)),
        Step::RenameBaseline(_) => Ok(()),
    }
}

fn roll_back(
    taken: &[Step<'_>],
    first_failure: RetirementCause,
    plan: &RetirementPlan,
    files: &RetirementFiles<'_>,
    resumes: bool,
) -> RetirementFailure {
    let unrestored: Vec<PathBuf> = taken
        .iter()
        .rev()
        .filter_map(|step| undo(step, files).err())
        .collect();
    if unrestored.is_empty() {
        if !resumes && !files.recovery.is_restore_pending(&plan.recovery_dir) {
            let _ = files.recovery.remove_dir(&plan.recovery_dir);
        }
        return RetirementFailure::RolledBack {
            cause: first_failure,
        };
    }
    let _ = files.recovery.prepare(&plan.recovery_dir).and_then(|()| {
        files
            .recovery
            .mark_restore_pending(&plan.recovery_dir, &unrestored)
    });
    RetirementFailure::RestoreIncomplete {
        cause: first_failure,
        unrestored,
    }
}

/// Applies every step of `plan` or, on the first failure, restores every
/// path it had changed.
///
/// # Errors
///
/// [`RetirementFailure::RolledBack`] when the corpus is back as it was, and
/// [`RetirementFailure::RestoreIncomplete`] naming the paths it could not
/// restore.
pub fn apply_retirement(
    plan: &RetirementPlan,
    files: &RetirementFiles<'_>,
    baseline: Option<&BaselineStore<'_>>,
    _lock: &RetirementLockGuard,
) -> Result<(), RetirementFailure> {
    let resumes = plan.resumes || files.recovery.exists(&plan.recovery_dir);
    let rolled_back = |cause| RetirementFailure::RolledBack { cause };
    let _file_locks =
        lock_touched_files(plan, files.file_locks).map_err(rolled_back)?;
    verify_unchanged(plan, files.reader).map_err(rolled_back)?;
    if let Err(cause) = save_recovery_copies(plan, files) {
        if !resumes {
            let _ = files.recovery.remove_dir(&plan.recovery_dir);
        }
        return Err(rolled_back(cause));
    }
    let steps = steps(plan, baseline);
    for (index, step) in steps.iter().enumerate() {
        if let Err(failure) = take(step, plan, files) {
            return Err(roll_back(
                &steps[..index],
                failure,
                plan,
                files,
                resumes,
            ));
        }
    }
    Ok(())
}

/// The corpus as it stood when walked once: every markdown file, and the
/// identities of the work items among them.
pub struct CorpusSnapshot {
    pub files: Vec<CorpusFile>,
    pub items: Vec<ItemIdentity>,
}

/// Walks the corpus once.
///
/// # Errors
///
/// A [`RetirementCause`] naming the work directory when the corpus cannot be
/// read.
pub fn corpus_snapshot(
    ports: &RetirementPorts<'_>,
) -> Result<CorpusSnapshot, RetirementCause> {
    let files = corpus_files(
        ports.walker,
        ports.files.reader,
        ports.status,
        ports.layout.roots,
    )
    .map_err(|error| {
        cause(
            ports.layout.work_dir,
            RetirementCauseKind::Store(StoreError::Io {
                path: ports.layout.work_dir.display().to_string(),
                detail: error.to_string(),
            }),
        )
    })?;
    let items = identities(&work_items(&files, ports.layout.work_dir));
    Ok(CorpusSnapshot { files, items })
}

/// Plans `retirement` over the corpus as it now stands.
///
/// # Errors
///
/// [`FinishFailure::Refused`] when planning refuses, and
/// [`FinishFailure::Failed`] when the corpus cannot be read.
pub fn plan_from_corpus(
    retirement: &Retirement<'_>,
    ports: &RetirementPorts<'_>,
) -> Result<RetirementPlan, FinishFailure> {
    let snapshot = corpus_snapshot(ports).map_err(unreadable_corpus)?;
    plan_retirement(
        retirement,
        ports.layout.scheme,
        ports.layout.work_dir,
        &snapshot.items,
        &snapshot.files,
    )
    .map_err(FinishFailure::Refused)
}

/// The identities of every work item, drafts included, as the corpus now
/// stands.
///
/// # Errors
///
/// [`FinishFailure::Failed`] when the corpus cannot be read.
pub fn corpus_identities(
    ports: &RetirementPorts<'_>,
) -> Result<Vec<ItemIdentity>, FinishFailure> {
    corpus_snapshot(ports)
        .map(|snapshot| snapshot.items)
        .map_err(unreadable_corpus)
}

const fn unreadable_corpus(cause: RetirementCause) -> FinishFailure {
    FinishFailure::Failed(RetirementFailure::RolledBack { cause })
}

/// Whether `retirement` still has a step to take: a file to write, create
/// or remove, or a change of the sync record.
///
/// # Errors
///
/// [`FinishFailure`] when planning refuses or the corpus cannot be read.
pub fn retirement_outstanding(
    retirement: &Retirement<'_>,
    ports: &RetirementPorts<'_>,
) -> Result<bool, FinishFailure> {
    let plan = plan_from_corpus(retirement, ports)?;
    let record_outstanding = ports.baseline.is_some_and(|record| {
        record
            .after_renaming(
                &plan.baseline_rename.from,
                &plan.baseline_rename.to,
            )
            .map_or(true, |changes| !changes.is_empty())
    });
    Ok(!plan.leaves_corpus_unchanged() || record_outstanding)
}

/// Plans and applies a retirement, whether fresh or interrupted.
///
/// Plans from the corpus as it now stands, and re-plans once if the first
/// attempt rolls back. On success the recovery copies are removed, unless
/// an earlier incomplete restore still needs them.
///
/// # Errors
///
/// [`FinishFailure::Refused`] when planning refuses, and
/// [`FinishFailure::Failed`] when the second attempt also fails or a
/// restore was incomplete.
pub fn finish_retirement(
    retirement: &Retirement<'_>,
    ports: &RetirementPorts<'_>,
    lock: &RetirementLockGuard,
) -> Result<(), FinishFailure> {
    finish_retirement_with(retirement, ports, lock, &mut |_| {
        Ok::<(), Infallible>(())
    })
    .map_err(|failure| match failure {
        HookedFinishFailure::Retirement(failure) => failure,
        HookedFinishFailure::BeforeApply(never) => match never {},
    })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum HookedFinishFailure<E> {
    Retirement(FinishFailure),
    BeforeApply(E),
}

/// [`finish_retirement`], handing `before_apply` each plan just before it
/// is applied, a re-plan included; an error from it stops the retirement
/// before that plan writes anything.
///
/// # Errors
///
/// [`HookedFinishFailure::Retirement`] as [`finish_retirement`] fails, and
/// [`HookedFinishFailure::BeforeApply`] when `before_apply` stops it.
pub fn finish_retirement_with<E>(
    retirement: &Retirement<'_>,
    ports: &RetirementPorts<'_>,
    lock: &RetirementLockGuard,
    before_apply: &mut dyn FnMut(&RetirementPlan) -> Result<(), E>,
) -> Result<(), HookedFinishFailure<E>> {
    let mut attempts_left = 2;
    loop {
        attempts_left -= 1;
        let plan = plan_from_corpus(retirement, ports)
            .map_err(HookedFinishFailure::Retirement)?;
        before_apply(&plan).map_err(HookedFinishFailure::BeforeApply)?;
        match apply_retirement(&plan, &ports.files, ports.baseline, lock) {
            Ok(()) => break,
            Err(RetirementFailure::RolledBack { .. }) if attempts_left > 0 => {}
            Err(failure) => {
                return Err(HookedFinishFailure::Retirement(
                    FinishFailure::Failed(failure),
                ));
            }
        }
    }
    let recovery_dir = retirement.recovery_dir();
    let recovery = ports.files.recovery;
    if recovery.is_restore_pending(&recovery_dir) {
        let _ = recovery.mark_completed(&recovery_dir);
    } else {
        let _ = recovery.remove_dir(&recovery_dir);
    }
    Ok(())
}

/// A recovery directory a sweep found still needing a person, or found
/// dealt with and removed.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RecoveryNotice {
    StillPending {
        dir: PathBuf,
        unrestored: Vec<PathBuf>,
    },
    Cleared {
        dir: PathBuf,
    },
}

/// Whether a person has dealt with `original`'s copy in `dir`: the original
/// matches it again, or the copy has been deleted.
///
/// A copy that cannot be read may still hold the only edits, so it is never
/// settled.
pub fn copy_settled(
    recovery: &dyn RecoveryCopies,
    dir: &Path,
    original: &Path,
) -> bool {
    matches!(
        recovery.compare_copy(&recovery.mirrored_copy(dir, original)),
        CopyComparison::Equal | CopyComparison::CopyMissing
    )
}

/// Removes the recovery directories nobody needs any more.
///
/// That is a completed retirement's, whose notice an earlier run gave, and
/// an incomplete restore's once every unrestored path matches its copy
/// again or the copy has been deleted. Reports every restore still pending.
///
/// # Errors
///
/// [`StoreError`] when the directories cannot be listed or one cannot be
/// removed.
pub fn sweep_recoveries(
    recovery: &dyn RecoveryCopies,
) -> Result<Vec<RecoveryNotice>, StoreError> {
    let mut notices = Vec::new();
    for kept in recovery.kept(Path::new(RECOVERY_PARENT))? {
        match kept.state {
            KeptState::Completed => recovery.remove_dir(&kept.dir)?,
            KeptState::RestorePending(unrestored) => {
                let settled = unrestored
                    .iter()
                    .all(|path| copy_settled(recovery, &kept.dir, path));
                if settled {
                    recovery.remove_dir(&kept.dir)?;
                    notices.push(RecoveryNotice::Cleared { dir: kept.dir });
                } else {
                    notices.push(RecoveryNotice::StillPending {
                        dir: kept.dir,
                        unrestored,
                    });
                }
            }
        }
    }
    Ok(notices)
}

#[cfg(test)]
#[allow(clippy::unimplemented)]
mod tests {
    use std::path::Path;
    use std::path::PathBuf;

    use corpus::store::CopyComparison;
    use corpus::store::KeptRecovery;
    use corpus::store::RecordedCopy;
    use corpus::store::RecoveryCopies;
    use corpus::store::RecoveryEntry;
    use corpus::store::StoreError;

    use super::copy_settled;

    struct Comparing(CopyComparison);

    impl RecoveryCopies for Comparing {
        fn exists(&self, _dir: &Path) -> bool {
            unimplemented!()
        }

        fn prepare(&self, _dir: &Path) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn write_once(
            &self,
            _dir: &Path,
            _original: &Path,
            _bytes: &[u8],
        ) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn mark_restore_pending(
            &self,
            _dir: &Path,
            _unrestored: &[PathBuf],
        ) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn is_restore_pending(&self, _dir: &Path) -> bool {
            unimplemented!()
        }

        fn mark_completed(&self, _dir: &Path) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn remove_dir(&self, _dir: &Path) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn kept(
            &self,
            _parent: &Path,
        ) -> Result<Vec<KeptRecovery>, StoreError> {
            unimplemented!()
        }

        fn all_entries(
            &self,
            _parent: &Path,
        ) -> Result<Vec<RecoveryEntry>, StoreError> {
            unimplemented!()
        }

        fn location(&self, _path: &Path) -> PathBuf {
            unimplemented!()
        }

        fn mirrored_copy(&self, dir: &Path, original: &Path) -> RecordedCopy {
            RecordedCopy {
                dir: dir.to_path_buf(),
                original: original.to_path_buf(),
                copy: PathBuf::from("copy"),
            }
        }

        fn mark_copy_pending(
            &self,
            _copy: &RecordedCopy,
        ) -> Result<(), StoreError> {
            unimplemented!()
        }

        fn recorded_copy(&self, _dir: &Path) -> Option<RecordedCopy> {
            unimplemented!()
        }

        fn compare_copy(&self, _copy: &RecordedCopy) -> CopyComparison {
            self.0
        }
    }

    #[test]
    fn a_copy_is_settled_only_once_its_original_matches_it_or_it_is_deleted() {
        let settled = |comparison| {
            copy_settled(
                &Comparing(comparison),
                Path::new("retirement-recovery/PP-1--ENG-1"),
                Path::new("/repo/meta/work/a.md"),
            )
        };

        assert!(settled(CopyComparison::Equal));
        assert!(settled(CopyComparison::CopyMissing));
        assert!(!settled(CopyComparison::CopyUnreadable));
        assert!(!settled(CopyComparison::Different));
        assert!(!settled(CopyComparison::OriginalUnreadable));
    }
}
