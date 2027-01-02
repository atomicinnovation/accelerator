//! ID retirement applied to a real corpus on disk: every step lands, or the
//! corpus, the baseline and the recovery copies are as they were.

mod support;

use std::cell::Cell;
use std::cell::RefCell;
use std::fs;
use std::path::Path;
use std::path::PathBuf;
use std::rc::Rc;

use corpus::lock::ExclusiveLock as _;
use corpus::lock::LockName;
use corpus::store::AtomicWrite;
use corpus::store::ExclusiveCreate;
use corpus::store::FileRemove;
use corpus::store::KeptRecovery;
use corpus::store::RecoveryCopies;
use corpus::StoreError;
use corpus_adapters::FileCorpusStore;
use corpus_adapters::FileRecoveryCopies;
use corpus_adapters::LockdirLock;
use corpus_adapters::RealFs;
use store::lock::LockOptions;
use tracker::RemoteTimestamp;
use work::dirtiness::Dirtiness;
use work::draft_id::DraftId;
use work::identity::resolve_identity;
use work::identity::IdentityResolution;
use work::retirement::plan_retirement;
use work::retirement::Retirement;
use work::retirement::RetirementCauseKind;
use work::retirement::RetirementFailure;
use work::retirement::RetirementPlan;
use work::retirement::RetirementRefusal;
use work::work_item_files::identities;
use work::work_item_files::WorkItemFiles as _;
use work_adapters::filesystem::FilesystemWorkItemFiles;
use work_adapters::retirement::acquire_retirement_lock;

use support::identity_run;
use work_adapters::retirement::apply_retirement;
use work_adapters::retirement::corpus_files;
use work_adapters::retirement::finish_retirement;
use work_adapters::retirement::finish_retirement_with;
use work_adapters::retirement::retirement_outstanding;
use work_adapters::retirement::CorpusLayout;
use work_adapters::retirement::FinishFailure;
use work_adapters::retirement::HookedFinishFailure;
use work_adapters::retirement::RetirementFiles;
use work_adapters::retirement::RetirementPorts;
use work_adapters::sync::baseline::Entry;
use work_adapters::sync::baseline_store::BaselineStore;
use work_adapters::sync::fetch::WorkingCopyStatus;
use work_adapters::sync::test_support::old_document;

static TRACKER: std::sync::LazyLock<work::id_scheme::IdScheme> =
    std::sync::LazyLock::new(|| {
        work::id_scheme::IdScheme::under_any_tracker(
            work::id_pattern::IdPattern::parse(work::id_scheme::TRACKER_TOKEN)
                .unwrap_or_else(|error| unreachable!("{error}")),
            None,
        )
    });

type TestError = Box<dyn std::error::Error>;

const DRAFT: &str = "meta/work/drafts/draft-k7mq3x-add-search.md";
const TARGET: &str = "meta/work/PP-900-add-search.md";
const CHILD: &str = "meta/work/0001-child.md";
const PLAN: &str = "meta/plans/plan.md";
const NOTE: &str = "meta/notes/unrelated.md";
const OUTSIDE: &str = "README.md";
const BASELINE: &str = ".accelerator/state/integrations/linear/last-sync.json";
const DRAFT_ENTRY: &str =
    ".accelerator/state/integrations/linear/last-sync/draft-k7mq3x.json";
const TARGET_ENTRY: &str =
    ".accelerator/state/integrations/linear/last-sync/pp-900.json";
const RECOVERY: &str =
    ".accelerator/state/retirement-recovery/draft-k7mq3x--PP-900";

const DRAFT_CONTENT: &str =
    "---\nid: \"draft-k7mq3x\"\ntitle: \"Add search\"\n\
                             ---\n\n# draft-k7mq3x: Add search\n";
const CHILD_CONTENT: &str = "---\nid: \"0001\"\nparent: \
                             \"work-item:draft-k7mq3x\"\n---\n\n# 0001: Child\n";
const PLAN_CONTENT: &str =
    "See draft-k7mq3x in [it](../work/drafts/draft-k7mq3x-add-search.md).\n";
const NOTE_CONTENT: &str = "Nothing to see.\n";
const OUTSIDE_CONTENT: &str = "Mentions draft-k7mq3x.\n";

const FAST: LockOptions = LockOptions {
    ceiling_ms: 1,
    base_ms: 1,
    cap_ms: 1,
};

const fn promotion() -> Retirement<'static> {
    Retirement {
        old_id: "draft-k7mq3x",
        new_id: "PP-900",
        new_external_id: Some("PP-900"),
    }
}

struct EveryPath(Dirtiness);

impl WorkingCopyStatus for EveryPath {
    fn is_dirty(&self, _path: &Path) -> Dirtiness {
        self.0
    }
}

/// Delegates to a real store, failing the `fail_at`th mutating operation
/// counted from zero across rewrites, creation, removal and the steps of the
/// record's rename, and every later one when `keep_failing`; `before_failing` runs
/// just before the first failure is returned.
struct Faulty {
    inner: FileCorpusStore,
    count: Cell<usize>,
    fail_at: Option<usize>,
    before_failing: RefCell<Option<Box<dyn Fn()>>>,
    keep_failing: bool,
}

impl Faulty {
    fn new(root: &Path, fail_at: Option<usize>) -> Self {
        Self {
            inner: FileCorpusStore::new(root),
            count: Cell::new(0),
            fail_at,
            before_failing: RefCell::new(None),
            keep_failing: false,
        }
    }

    fn check(&self, path: &Path) -> Result<(), StoreError> {
        let index = self.count.get();
        self.count.set(index + 1);
        let failing = self
            .fail_at
            .is_some_and(|at| index == at || (self.keep_failing && index > at));
        if failing {
            if let Some(hook) = self.before_failing.borrow_mut().take() {
                hook();
            }
            return Err(StoreError::Io {
                path: path.display().to_string(),
                detail: format!("injected failure at operation {index}"),
            });
        }
        Ok(())
    }
}

impl AtomicWrite for Faulty {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        self.check(path)?;
        self.inner.write(path, bytes)
    }
}

impl ExclusiveCreate for Faulty {
    fn create_new(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        self.check(path)?;
        self.inner.create_new(path, bytes)
    }
}

impl FileRemove for Faulty {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        self.check(path)?;
        self.inner.remove(path)
    }
}

struct Repo {
    dir: tempfile::TempDir,
}

fn entry(local_hash: &str) -> Entry {
    Entry::persisted_legacy(
        RemoteTimestamp::NotRead,
        String::new(),
        local_hash.to_owned(),
        0,
    )
}

impl Repo {
    fn new() -> Result<Self, TestError> {
        let repo = Self {
            dir: tempfile::tempdir()?,
        };
        for (path, content) in [
            (DRAFT, DRAFT_CONTENT),
            (CHILD, CHILD_CONTENT),
            (PLAN, PLAN_CONTENT),
            (NOTE, NOTE_CONTENT),
            (OUTSIDE, OUTSIDE_CONTENT),
        ] {
            repo.write(path, content)?;
        }
        let store = FileCorpusStore::new(repo.root());
        fs::create_dir_all(repo.path(BASELINE).parent().ok_or("no parent")?)?;
        let baseline = BaselineStore::new(repo.path(BASELINE), &RealFs, &store);
        baseline.seed("draft-k7mq3x", &entry("draft"))?;
        baseline.seed("0001", &entry("child"))?;
        repo.write(
            BASELINE,
            &old_document(&[("draft-k7mq3x", entry("out of date"))]),
        )?;
        Ok(repo)
    }

    fn root(&self) -> &Path {
        self.dir.path()
    }

    fn path(&self, relative: &str) -> PathBuf {
        self.root().join(relative)
    }

    fn write(&self, relative: &str, content: &str) -> Result<(), TestError> {
        let path = self.path(relative);
        fs::create_dir_all(path.parent().ok_or("no parent")?)?;
        fs::write(path, content)?;
        Ok(())
    }

    fn read(&self, relative: &str) -> Option<String> {
        fs::read_to_string(self.path(relative)).ok()
    }

    fn corpus(&self) -> Vec<(&'static str, Option<String>)> {
        self.snapshot()
            .into_iter()
            .filter(|(path, _)| path.starts_with("meta/"))
            .collect()
    }

    fn snapshot(&self) -> Vec<(&'static str, Option<String>)> {
        [
            DRAFT,
            TARGET,
            CHILD,
            PLAN,
            NOTE,
            OUTSIDE,
            BASELINE,
            DRAFT_ENTRY,
            TARGET_ENTRY,
        ]
        .into_iter()
        .map(|path| (path, self.read(path)))
        .collect()
    }

    fn work_dir(&self) -> PathBuf {
        self.path("meta/work")
    }

    fn roots(&self) -> Vec<PathBuf> {
        vec![self.path("meta")]
    }

    fn state_dir(&self) -> PathBuf {
        self.path(".accelerator/state")
    }

    fn baseline_entry(&self, id: &str) -> Result<Option<Entry>, TestError> {
        let store = FileCorpusStore::new(self.root());
        let baseline = BaselineStore::new(self.path(BASELINE), &RealFs, &store);
        let (document, _) = baseline.load()?;
        Ok(document.get(id).cloned())
    }
}

/// Delegates to real recovery copies, failing the `fail_write_at`th copy
/// write, counted from zero.
struct FaultyRecovery {
    inner: FileRecoveryCopies,
    fail_write_at: Option<usize>,
    writes: Cell<usize>,
}

impl RecoveryCopies for FaultyRecovery {
    fn exists(&self, dir: &Path) -> bool {
        self.inner.exists(dir)
    }

    fn prepare(&self, dir: &Path) -> Result<(), StoreError> {
        self.inner.prepare(dir)
    }

    fn write_once(
        &self,
        dir: &Path,
        original: &Path,
        bytes: &[u8],
    ) -> Result<(), StoreError> {
        let index = self.writes.get();
        self.writes.set(index + 1);
        if self.fail_write_at == Some(index) {
            return Err(StoreError::Io {
                path: original.display().to_string(),
                detail: format!("injected failure at copy {index}"),
            });
        }
        self.inner.write_once(dir, original, bytes)
    }

    fn mark_restore_pending(
        &self,
        dir: &Path,
        unrestored: &[PathBuf],
    ) -> Result<(), StoreError> {
        self.inner.mark_restore_pending(dir, unrestored)
    }

    fn is_restore_pending(&self, dir: &Path) -> bool {
        self.inner.is_restore_pending(dir)
    }

    fn mark_completed(&self, dir: &Path) -> Result<(), StoreError> {
        self.inner.mark_completed(dir)
    }

    fn remove_dir(&self, dir: &Path) -> Result<(), StoreError> {
        self.inner.remove_dir(dir)
    }

    fn kept(&self, parent: &Path) -> Result<Vec<KeptRecovery>, StoreError> {
        self.inner.kept(parent)
    }

    fn all_entries(
        &self,
        parent: &Path,
    ) -> Result<Vec<corpus::store::RecoveryEntry>, StoreError> {
        self.inner.all_entries(parent)
    }

    fn location(&self, path: &Path) -> PathBuf {
        self.inner.location(path)
    }

    fn mirrored_copy(
        &self,
        dir: &Path,
        original: &Path,
    ) -> corpus::store::RecordedCopy {
        self.inner.mirrored_copy(dir, original)
    }

    fn mark_copy_pending(
        &self,
        copy: &corpus::store::RecordedCopy,
    ) -> Result<(), StoreError> {
        self.inner.mark_copy_pending(copy)
    }

    fn recorded_copy(&self, dir: &Path) -> Option<corpus::store::RecordedCopy> {
        self.inner.recorded_copy(dir)
    }

    fn compare_copy(
        &self,
        copy: &corpus::store::RecordedCopy,
    ) -> corpus::store::CopyComparison {
        self.inner.compare_copy(copy)
    }
}

struct Harness<'a> {
    repo: &'a Repo,
    store: Faulty,
    locks: LockdirLock,
    recovery: FaultyRecovery,
    status: Box<dyn WorkingCopyStatus>,
    roots: Vec<PathBuf>,
    work_dir: PathBuf,
    integration_configured: bool,
}

impl<'a> Harness<'a> {
    fn new(repo: &'a Repo) -> Self {
        Self::failing_at(repo, None)
    }

    fn failing_at(repo: &'a Repo, fail_at: Option<usize>) -> Self {
        Self {
            repo,
            store: Faulty::new(repo.root(), fail_at),
            locks: LockdirLock::with_options(repo.work_dir(), FAST),
            recovery: FaultyRecovery {
                inner: FileRecoveryCopies::new(
                    repo.state_dir(),
                    repo.path("meta"),
                ),
                fail_write_at: None,
                writes: Cell::new(0),
            },
            status: Box::new(EveryPath(Dirtiness::Clean)),
            roots: repo.roots(),
            work_dir: repo.work_dir(),
            integration_configured: true,
        }
    }

    fn without_an_integration(repo: &'a Repo) -> Self {
        Self {
            integration_configured: false,
            ..Self::new(repo)
        }
    }

    fn files(&self) -> RetirementFiles<'_> {
        RetirementFiles {
            reader: &RealFs,
            writer: &self.store,
            creator: &self.store,
            remover: &self.store,
            file_locks: &self.locks,
            recovery: &self.recovery,
        }
    }

    fn baseline(&self) -> BaselineStore<'_> {
        BaselineStore::new(self.repo.path(BASELINE), &RealFs, &self.store)
    }

    fn plan(&self) -> Result<RetirementPlan, TestError> {
        let corpus =
            corpus_files(&RealFs, &RealFs, self.status.as_ref(), &self.roots)?;
        let items =
            identities(&FilesystemWorkItemFiles::new(&self.work_dir).files()?);
        plan_retirement(&promotion(), &TRACKER, &self.work_dir, &items, &corpus)
            .map_err(|refusal| format!("{refusal:?}").into())
    }

    fn apply(&self, plan: &RetirementPlan) -> Result<(), RetirementFailure> {
        let Ok(identity_run) = identity_run() else {
            unreachable!("an identity run is free");
        };
        let Ok(lock) = acquire_retirement_lock(&self.locks, &identity_run)
        else {
            unreachable!("the retirement lock is free");
        };
        apply_retirement(plan, &self.files(), Some(&self.baseline()), &lock)
    }

    fn finish(&self) -> Result<(), FinishFailure> {
        self.finish_retirement(&promotion())
    }

    fn finish_retirement(
        &self,
        retirement: &Retirement<'_>,
    ) -> Result<(), FinishFailure> {
        let baseline = self.baseline();
        let Ok(identity_run) = identity_run() else {
            unreachable!("an identity run is free");
        };
        let Ok(lock) = acquire_retirement_lock(&self.locks, &identity_run)
        else {
            unreachable!("the retirement lock is free");
        };
        finish_retirement(retirement, &self.ports(&baseline), &lock)
    }

    fn finish_with<E>(
        &self,
        before_apply: &mut dyn FnMut(&RetirementPlan) -> Result<(), E>,
    ) -> Result<(), HookedFinishFailure<E>> {
        let baseline = self.baseline();
        let Ok(identity_run) = identity_run() else {
            unreachable!("an identity run is free");
        };
        let Ok(lock) = acquire_retirement_lock(&self.locks, &identity_run)
        else {
            unreachable!("the retirement lock is free");
        };
        finish_retirement_with(
            &promotion(),
            &self.ports(&baseline),
            &lock,
            before_apply,
        )
    }

    fn outstanding(&self) -> Result<bool, FinishFailure> {
        let baseline = self.baseline();
        retirement_outstanding(&promotion(), &self.ports(&baseline))
    }

    fn ports<'p>(
        &'p self,
        baseline: &'p BaselineStore<'p>,
    ) -> RetirementPorts<'p> {
        RetirementPorts {
            files: self.files(),
            layout: CorpusLayout {
                roots: &self.roots,
                work_dir: &self.work_dir,
                scheme: &TRACKER,
            },
            walker: &RealFs,
            status: self.status.as_ref(),
            lock: &self.locks,
            baseline: self.integration_configured.then_some(baseline),
        }
    }
}

const OPERATIONS: usize = 7;

#[test]
fn applying_a_plan_writes_every_rewrite_and_moves_the_file(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);

    harness
        .apply(&harness.plan()?)
        .map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.read(DRAFT), None);
    assert_eq!(
        repo.read(TARGET).as_deref(),
        Some(
            "---\nid: \"PP-900\"\nexternal_id: \"PP-900\"\n\
             aliases: [\"draft-k7mq3x\"]\ntitle: \"Add search\"\n---\n\n\
             # PP-900: Add search\n"
        )
    );
    assert_eq!(
        repo.read(CHILD).as_deref(),
        Some("---\nid: \"0001\"\nparent: \"work-item:PP-900\"\n---\n\n# 0001: Child\n")
    );
    assert_eq!(
        repo.read(PLAN).as_deref(),
        Some("See PP-900 in [it](../work/PP-900-add-search.md).\n")
    );
    assert_eq!(harness.store.count.get(), OPERATIONS);
    Ok(())
}

#[test]
fn applying_a_plan_moves_the_baseline_entry() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);

    harness
        .apply(&harness.plan()?)
        .map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.baseline_entry("draft-k7mq3x")?, None);
    assert_eq!(repo.baseline_entry("PP-900")?, Some(entry("draft")));
    assert_eq!(repo.baseline_entry("0001")?, Some(entry("child")));
    Ok(())
}

#[test]
fn a_retirement_without_a_baseline_skips_the_baseline_rename(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let baseline_before = repo.read(BASELINE);
    let harness = Harness::without_an_integration(&repo);

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(repo.read(TARGET).is_some());
    assert_eq!(repo.read(BASELINE), baseline_before);
    Ok(())
}

#[test]
fn a_completed_retirement_without_a_baseline_is_not_outstanding(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::without_an_integration(&repo);

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(!harness.outstanding().map_err(|f| format!("{f:?}"))?);
    Ok(())
}

#[test]
fn a_failure_at_any_step_restores_everything() -> Result<(), TestError> {
    for fail_at in 0..OPERATIONS {
        let repo = Repo::new()?;
        let before = repo.corpus();
        let harness = Harness::failing_at(&repo, Some(fail_at));

        let result = harness.apply(&harness.plan()?);

        assert!(
            matches!(result, Err(RetirementFailure::RolledBack { .. })),
            "operation {fail_at}: {result:?}"
        );
        assert_eq!(repo.corpus(), before, "operation {fail_at}");
        assert_eq!(
            repo.baseline_entry("draft-k7mq3x")?,
            Some(entry("draft")),
            "operation {fail_at}"
        );
    }
    Ok(())
}

#[test]
fn a_retirement_repeated_after_a_failure_at_any_step_moves_the_entry(
) -> Result<(), TestError> {
    for fail_at in 0..OPERATIONS {
        let repo = Repo::new()?;
        let failing = Harness::failing_at(&repo, Some(fail_at));
        assert!(failing.apply(&failing.plan()?).is_err());

        Harness::new(&repo).finish().map_err(|f| format!("{f:?}"))?;

        assert_eq!(repo.baseline_entry("draft-k7mq3x")?, None);
        assert_eq!(repo.read(DRAFT_ENTRY), None, "operation {fail_at}");
        assert_eq!(
            repo.baseline_entry("PP-900")?,
            Some(entry("draft")),
            "operation {fail_at}"
        );
    }
    Ok(())
}

#[test]
fn a_re_key_of_case_alone_changes_no_file_of_the_record(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let old_file = "meta/work/case.md";
    repo.write(old_file, "---\nid: \"pp-12\"\ntitle: \"Case\"\n---\n")?;
    repo.write(BASELINE, &old_document(&[("pp-12", entry("case"))]))?;
    let record =
        || [BASELINE, DRAFT_ENTRY, TARGET_ENTRY].map(|path| repo.read(path));
    let before = record();

    Harness::new(&repo)
        .finish_retirement(&Retirement {
            old_id: "pp-12",
            new_id: "PP-12",
            new_external_id: None,
        })
        .map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.read(old_file), None);
    assert_eq!(record(), before);
    assert_eq!(repo.baseline_entry("PP-12")?, Some(entry("case")));
    Ok(())
}

#[test]
fn a_damaged_file_under_the_old_id_is_outstanding() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    harness.finish().map_err(|f| format!("{f:?}"))?;
    assert!(!harness.outstanding().map_err(|f| format!("{f:?}"))?);

    repo.write(DRAFT_ENTRY, "<<<<<<< ours\n")?;

    assert!(harness.outstanding().map_err(|f| format!("{f:?}"))?);
    harness.finish().map_err(|f| format!("{f:?}"))?;
    assert_eq!(repo.read(DRAFT_ENTRY), None);
    assert!(!harness.outstanding().map_err(|f| format!("{f:?}"))?);
    Ok(())
}

#[test]
fn a_record_that_cannot_be_read_is_outstanding() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    harness.finish().map_err(|f| format!("{f:?}"))?;

    fs::write(repo.path(BASELINE), [0xff])?;

    assert!(harness.outstanding().map_err(|f| format!("{f:?}"))?);
    Ok(())
}

#[test]
fn a_failure_while_restoring_reports_both_failures() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(2));
    harness.store.keep_failing = true;

    let result = harness.apply(&harness.plan()?);

    let Err(RetirementFailure::RestoreIncomplete { cause, unrestored }) =
        result
    else {
        return Err(
            format!("expected an incomplete restore: {result:?}").into()
        );
    };
    assert_eq!(cause.path, repo.path(TARGET));
    assert_eq!(unrestored, vec![repo.path(CHILD), repo.path(PLAN)]);
    Ok(())
}

#[test]
fn an_uncommitted_file_touched_by_a_retirement_is_saved_for_recovery_before_the_first_write(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(0));
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    let recovery = repo.path(RECOVERY);
    let copy_existed = Rc::new(Cell::new(false));
    let observed = Rc::clone(&copy_existed);
    let copy = recovery.join("plans/plan.md");
    *harness.store.before_failing.borrow_mut() =
        Some(Box::new(move || observed.set(copy.is_file())));

    let _ = harness.apply(&harness.plan()?);

    assert!(copy_existed.get(), "the copy precedes the first write");
    Ok(())
}

#[test]
fn the_recovery_directory_is_removed_after_success_and_after_a_clean_first_rollback(
) -> Result<(), TestError> {
    let succeeding = Repo::new()?;
    let mut harness = Harness::new(&succeeding);
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    harness.finish().map_err(|f| format!("{f:?}"))?;
    assert!(!succeeding.path(RECOVERY).exists());

    let rolling_back = Repo::new()?;
    let mut harness = Harness::failing_at(&rolling_back, Some(3));
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    let result = harness.apply(&harness.plan()?);
    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(!rolling_back.path(RECOVERY).exists());
    Ok(())
}

#[test]
fn finish_retirement_removes_the_recovery_directory_on_success(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Unknown));

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(!repo.path(RECOVERY).exists());
    assert_eq!(repo.read(DRAFT), None);
    Ok(())
}

#[test]
fn an_incomplete_restore_keeps_the_recovery_copies_of_unrestored_files(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(2));
    harness.store.keep_failing = true;
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));

    let _ = harness.apply(&harness.plan()?);

    let recovery = repo.path(RECOVERY);
    assert_eq!(
        fs::read_to_string(recovery.join("work/0001-child.md"))?,
        CHILD_CONTENT
    );
    assert_eq!(
        fs::read_to_string(recovery.join("plans/plan.md"))?,
        PLAN_CONTENT
    );
    Ok(())
}

#[test]
fn an_incomplete_restore_marks_the_recovery_directory_restore_pending(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(2));
    harness.store.keep_failing = true;

    let _ = harness.apply(&harness.plan()?);

    let marker =
        fs::read_to_string(repo.path(RECOVERY).join("RESTORE-PENDING"))?;
    assert!(marker.contains("0001-child.md"), "{marker}");
    assert!(marker.contains("plan.md"), "{marker}");
    Ok(())
}

#[test]
fn a_restore_pending_directory_survives_a_later_successful_retirement(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    harness.recovery.prepare_for_test(&repo)?;

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(repo.path(RECOVERY).is_dir());
    Ok(())
}

#[test]
fn a_restore_pending_marker_is_downgraded_when_the_retirement_completes(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    harness.recovery.prepare_for_test(&repo)?;

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(!repo.path(RECOVERY).join("RESTORE-PENDING").exists());
    assert!(repo.path(RECOVERY).join("COMPLETED").is_file());
    Ok(())
}

trait PendingRestore {
    fn prepare_for_test(&self, repo: &Repo) -> Result<(), TestError>;
}

impl PendingRestore for FaultyRecovery {
    fn prepare_for_test(&self, repo: &Repo) -> Result<(), TestError> {
        let dir = promotion().recovery_dir();
        self.prepare(&dir)?;
        self.mark_restore_pending(&dir, &[repo.path(CHILD)])?;
        Ok(())
    }
}

#[test]
fn the_recovery_ignore_rule_is_written_before_the_first_copy(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    fs::create_dir_all(repo.path(RECOVERY).join(".gitignore"))?;
    let before = repo.snapshot();

    let result = harness.apply(&harness.plan()?);

    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(!repo.path(RECOVERY).join("plans").exists());
    assert_eq!(repo.snapshot(), before);
    Ok(())
}

#[test]
fn an_existing_recovery_copy_is_never_overwritten() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    repo.write(&format!("{RECOVERY}/plans/plan.md"), "before the crash\n")?;

    harness
        .apply(&harness.plan()?)
        .map_err(|f| format!("{f:?}"))?;

    assert_eq!(
        repo.read(&format!("{RECOVERY}/plans/plan.md")).as_deref(),
        Some("before the crash\n")
    );
    Ok(())
}

#[test]
fn a_crash_after_rewrites_before_to_is_planned_as_resumed(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(2));
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    repo.write(&format!("{RECOVERY}/plans/plan.md"), PLAN_CONTENT)?;

    let result = harness.apply(&harness.plan()?);

    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(repo.path(RECOVERY).is_dir());
    Ok(())
}

#[test]
fn a_rollback_of_a_resumed_retirement_keeps_the_recovery_directory(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    repo.write(
        TARGET,
        "---\nid: \"PP-900\"\nexternal_id: \"PP-900\"\n\
         aliases: [\"draft-k7mq3x\"]\n---\n\n# PP-900: Add search\n",
    )?;
    let mut harness = Harness::failing_at(&repo, Some(0));
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));

    let plan = harness.plan()?;
    assert!(plan.resumes);
    let result = harness.apply(&plan);

    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(repo.path(RECOVERY).is_dir());
    Ok(())
}

#[test]
fn retiring_into_a_drafts_directory_that_does_not_exist_creates_it(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    fs::remove_dir_all(repo.path("meta/work/drafts"))?;
    repo.write(
        "meta/work/0042-add-search.md",
        "---\nid: \"0042\"\n---\n\n# 0042: Add search\n",
    )?;
    let draft = DraftId::parse("draft-k3x9mq").ok_or("a draft id")?;

    Harness::new(&repo)
        .finish_retirement(&Retirement::into_draft("0042", &draft))
        .map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.read("meta/work/0042-add-search.md"), None);
    assert_eq!(
        repo.read("meta/work/drafts/draft-k3x9mq-add-search.md")
            .as_deref(),
        Some(
            "---\nid: \"draft-k3x9mq\"\naliases: [\"0042\"]\n---\n\n\
             # draft-k3x9mq: Add search\n"
        )
    );
    Ok(())
}

#[test]
fn retirement_outside_any_vcs_succeeds() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Unknown));

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert!(repo.read(TARGET).is_some());
    Ok(())
}

#[test]
fn files_outside_the_corpus_root_are_byte_identical() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.read(OUTSIDE).as_deref(), Some(OUTSIDE_CONTENT));
    assert_eq!(repo.read(NOTE).as_deref(), Some(NOTE_CONTENT));
    Ok(())
}

#[test]
fn a_retired_id_resolves_through_its_alias_after_rereading_the_corpus(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);

    harness.finish().map_err(|f| format!("{f:?}"))?;

    let items =
        identities(&FilesystemWorkItemFiles::new(&repo.work_dir()).files()?);
    let IdentityResolution::Unique(item) =
        resolve_identity("draft-k7mq3x", &items)
    else {
        return Err("the alias does not resolve".into());
    };
    assert_eq!(item.path, repo.path(TARGET));
    Ok(())
}

#[test]
fn a_file_changed_after_the_snapshot_aborts_and_rolls_back(
) -> Result<(), TestError> {
    for edited in [PLAN, DRAFT] {
        let repo = Repo::new()?;
        let harness = Harness::new(&repo);
        let plan = harness.plan()?;
        repo.write(edited, "edited meanwhile\n")?;
        let before = repo.snapshot();

        let result = harness.apply(&plan);

        let Err(RetirementFailure::RolledBack { cause }) = result else {
            return Err(format!("{edited}: {result:?}").into());
        };
        assert_eq!(cause.kind, RetirementCauseKind::ChangedSinceSnapshot);
        assert_eq!(cause.path, repo.path(edited));
        assert_eq!(repo.snapshot(), before, "{edited}");
    }
    Ok(())
}

#[test]
fn a_file_changed_after_the_snapshot_leaves_no_recovery_directory(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    let plan = harness.plan()?;
    repo.write(PLAN, "edited meanwhile\n")?;

    let result = harness.apply(&plan);

    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(!repo.path(RECOVERY).exists());
    Ok(())
}

#[test]
fn a_recovery_copy_that_fails_to_write_leaves_no_recovery_directory(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::new(&repo);
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    harness.recovery.fail_write_at = Some(1);
    let before = repo.snapshot();

    let result = harness.apply(&harness.plan()?);

    assert!(matches!(result, Err(RetirementFailure::RolledBack { .. })));
    assert!(!repo.path(RECOVERY).exists());
    assert_eq!(repo.snapshot(), before);
    Ok(())
}

#[test]
fn an_edit_between_planning_and_applying_is_detected() -> Result<(), TestError>
{
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    let plan = harness.plan()?;
    repo.write(CHILD, &CHILD_CONTENT.replace("Child", "Renamed"))?;

    let result = harness.apply(&plan);

    assert!(matches!(
        result,
        Err(RetirementFailure::RolledBack { cause })
            if cause.kind == RetirementCauseKind::ChangedSinceSnapshot
    ));
    Ok(())
}

#[test]
fn finish_retirement_replans_once_on_a_changed_file() -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::failing_at(&repo, Some(0));
    let edit_path = repo.path(CHILD);
    *harness.store.before_failing.borrow_mut() = Some(Box::new(move || {
        let _ =
            fs::write(&edit_path, CHILD_CONTENT.replace("Child", "Renamed"));
    }));

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert_eq!(
        repo.read(CHILD).as_deref(),
        Some("---\nid: \"0001\"\nparent: \"work-item:PP-900\"\n---\n\n# 0001: Renamed\n")
    );
    Ok(())
}

#[test]
fn before_apply_sees_the_plan_applied_including_after_a_rollback_replan(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::failing_at(&repo, Some(0));
    let edit_path = repo.path(CHILD);
    *harness.store.before_failing.borrow_mut() = Some(Box::new(move || {
        let _ =
            fs::write(&edit_path, CHILD_CONTENT.replace("Child", "Renamed"));
    }));
    let mut seen: Vec<RetirementPlan> = Vec::new();

    harness
        .finish_with(&mut |plan: &RetirementPlan| -> Result<(), String> {
            seen.push(plan.clone());
            Ok(())
        })
        .map_err(|f| format!("{f:?}"))?;

    let child_originals: Vec<Option<&str>> = seen
        .iter()
        .map(|plan| {
            plan.rewrites
                .iter()
                .find(|rewrite| rewrite.path == repo.path(CHILD))
                .map(|rewrite| rewrite.original.as_str())
        })
        .collect();
    assert_eq!(
        child_originals,
        vec![
            Some(CHILD_CONTENT),
            Some(CHILD_CONTENT.replace("Child", "Renamed").as_str())
        ]
    );
    Ok(())
}

#[test]
fn a_refusing_before_apply_stops_the_retirement_before_any_write(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    let before = repo.snapshot();

    let result = harness.finish_with(&mut |_: &RetirementPlan| {
        Err("the run plan could not be saved")
    });

    assert!(matches!(
        result,
        Err(HookedFinishFailure::BeforeApply(
            "the run plan could not be saved"
        ))
    ));
    assert_eq!(repo.snapshot(), before);
    assert_eq!(harness.store.count.get(), 0);
    Ok(())
}

#[test]
fn finish_retirement_retries_a_store_failure_once_then_succeeds(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::failing_at(&repo, Some(3));

    harness.finish().map_err(|f| format!("{f:?}"))?;

    assert_eq!(repo.read(DRAFT), None);
    assert!(repo.read(TARGET).is_some());
    Ok(())
}

#[test]
fn finish_retirement_gives_up_after_a_second_failure() -> Result<(), TestError>
{
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(0));
    harness.store.keep_failing = true;
    let before = repo.snapshot();

    let result = harness.finish();

    assert!(matches!(
        result,
        Err(FinishFailure::Failed(RetirementFailure::RolledBack { .. }))
    ));
    assert_eq!(repo.snapshot(), before);
    Ok(())
}

#[test]
fn finish_retirement_returns_a_planning_refusal() -> Result<(), TestError> {
    let repo = Repo::new()?;
    repo.write(
        "meta/work/PP-900-other.md",
        "---\nid: \"PP-900\"\n---\n\n# PP-900: Other\n",
    )?;
    let harness = Harness::new(&repo);

    let result = harness.finish();

    assert!(matches!(
        result,
        Err(FinishFailure::Refused(RetirementRefusal::IdTaken { .. }))
    ));
    Ok(())
}

#[test]
fn a_held_update_lock_on_a_touched_file_blocks_the_retirement_write(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    let plan = harness.plan()?;
    let before = repo.snapshot();
    let _held = harness
        .locks
        .acquire(&LockName::ForFile(repo.path(CHILD)))?;

    let result = harness.apply(&plan);

    assert!(matches!(
        result,
        Err(RetirementFailure::RolledBack { cause })
            if matches!(cause.kind, RetirementCauseKind::Store(StoreError::LockTimeout { .. }))
    ));
    assert_eq!(repo.snapshot(), before);
    Ok(())
}

#[test]
fn a_file_edited_after_the_retirement_wrote_it_is_not_rolled_back_over(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let mut harness = Harness::failing_at(&repo, Some(2));
    harness.status = Box::new(EveryPath(Dirtiness::Dirty));
    let edit_path = repo.path(CHILD);
    *harness.store.before_failing.borrow_mut() = Some(Box::new(move || {
        let _ = fs::write(&edit_path, "someone else's edit\n");
    }));

    let result = harness.apply(&harness.plan()?);

    let Err(RetirementFailure::RestoreIncomplete { unrestored, .. }) = result
    else {
        return Err(
            format!("expected an incomplete restore: {result:?}").into()
        );
    };
    assert_eq!(unrestored, vec![repo.path(CHILD)]);
    assert_eq!(repo.read(CHILD).as_deref(), Some("someone else's edit\n"));
    assert_eq!(repo.read(PLAN).as_deref(), Some(PLAN_CONTENT));
    assert!(repo.path(RECOVERY).join("work/0001-child.md").is_file());
    Ok(())
}

#[test]
fn an_existing_target_created_after_planning_is_not_overwritten(
) -> Result<(), TestError> {
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    let plan = harness.plan()?;
    repo.write(TARGET, "arrived meanwhile\n")?;

    let result = harness.apply(&plan);

    assert!(matches!(
        result,
        Err(RetirementFailure::RolledBack { cause })
            if cause.kind == RetirementCauseKind::TargetAppeared
    ));
    assert_eq!(repo.read(TARGET).as_deref(), Some("arrived meanwhile\n"));
    Ok(())
}

#[test]
fn a_held_retirement_lock_blocks_a_second_retirement() -> Result<(), TestError>
{
    let repo = Repo::new()?;
    let harness = Harness::new(&repo);
    let identity_run = identity_run()?;
    let _first = acquire_retirement_lock(&harness.locks, &identity_run)?;

    let second = acquire_retirement_lock(&harness.locks, &identity_run);

    assert!(matches!(second, Err(StoreError::LockTimeout { .. })));
    Ok(())
}

mod in_a_real_repository {
    use std::fs;

    use vcs_adapters::library::InProcessProbe;
    use vcs_test_support::hermetic::Hermetic;
    use work_adapters::sync::working_copy_status::VcsWorkingCopyStatus;

    use super::Harness;
    use super::Repo;
    use super::TestError;
    use super::DRAFT;
    use super::TARGET;

    fn retire_the_uncommitted_draft(
        repo: &Repo,
        status: VcsWorkingCopyStatus,
    ) -> Result<(), TestError> {
        let mut harness = Harness::new(repo);
        harness.status = Box::new(status);
        let plan = harness.plan()?;
        assert!(plan.recovery.contains(&repo.path(DRAFT)));

        harness.finish().map_err(|f| format!("{f:?}"))?;

        assert_eq!(repo.read(DRAFT), None);
        assert!(repo.read(TARGET).is_some());
        Ok(())
    }

    #[test]
    fn a_freshly_written_untracked_draft_is_retired_in_a_git_repo(
    ) -> Result<(), TestError> {
        vcs_test_support::hermetic::assert_git_is_recent_enough()?;
        let repo = Repo::new()?;
        let env = Hermetic::rooted_at(repo.root())?;
        let draft = fs::read_to_string(repo.path(DRAFT))?;
        fs::remove_file(repo.path(DRAFT))?;
        env.git(&["init", "--quiet"], repo.root())?;
        env.git(&["add", "meta"], repo.root())?;
        env.git(&["commit", "--quiet", "-m", "init"], repo.root())?;
        repo.write(DRAFT, &draft)?;

        retire_the_uncommitted_draft(
            &repo,
            VcsWorkingCopyStatus::probed_from(repo.root(), &InProcessProbe),
        )
    }

    #[test]
    fn a_freshly_written_untracked_draft_is_retired_in_a_jj_repo(
    ) -> Result<(), TestError> {
        vcs_test_support::hermetic::assert_jj_matches("0.43.0")?;
        let repo = Repo::new()?;
        let env = Hermetic::rooted_at(repo.root())?;
        let draft = fs::read_to_string(repo.path(DRAFT))?;
        fs::remove_file(repo.path(DRAFT))?;
        env.jj(&["git", "init", "--no-colocate"], repo.root())?;
        env.jj(&["commit", "-m", "init"], repo.root())?;
        repo.write(DRAFT, &draft)?;

        retire_the_uncommitted_draft(
            &repo,
            VcsWorkingCopyStatus::probed_from(repo.root(), &InProcessProbe),
        )
    }
}

#[test]
fn a_restore_pending_directory_is_reported_until_every_path_matches_its_copy(
) -> Result<(), TestError> {
    use corpus::store::RecoveryCopies as _;
    use work_adapters::retirement::sweep_recoveries;
    use work_adapters::retirement::RecoveryNotice;

    let repo = Repo::new()?;
    let recovery = FileRecoveryCopies::new(repo.state_dir(), repo.path("meta"));
    let dir = promotion().recovery_dir();
    let child = repo.path(CHILD);
    recovery.prepare(&dir)?;
    recovery.write_once(&dir, &child, CHILD_CONTENT.as_bytes())?;
    recovery.mark_restore_pending(&dir, std::slice::from_ref(&child))?;
    repo.write(CHILD, "edited after the retirement wrote it")?;

    assert_eq!(
        sweep_recoveries(&recovery)?,
        vec![RecoveryNotice::StillPending {
            dir: dir.clone(),
            unrestored: vec![child],
        }]
    );
    repo.write(CHILD, CHILD_CONTENT)?;
    assert_eq!(
        sweep_recoveries(&recovery)?,
        vec![RecoveryNotice::Cleared { dir }]
    );
    assert!(!repo.path(RECOVERY).exists());
    Ok(())
}

#[test]
fn a_completed_directory_is_removed_by_the_next_sweep() -> Result<(), TestError>
{
    use corpus::store::RecoveryCopies as _;
    use work_adapters::retirement::sweep_recoveries;

    let repo = Repo::new()?;
    let recovery = FileRecoveryCopies::new(repo.state_dir(), repo.path("meta"));
    let dir = promotion().recovery_dir();
    recovery.prepare(&dir)?;
    recovery.mark_restore_pending(&dir, &[])?;
    recovery.mark_completed(&dir)?;

    assert!(sweep_recoveries(&recovery)?.is_empty());
    assert!(!repo.path(RECOVERY).exists());
    Ok(())
}
