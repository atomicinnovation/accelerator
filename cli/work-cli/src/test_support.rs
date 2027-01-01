//! Test doubles shared by this binary's unit tests.
#![allow(clippy::expect_used, clippy::literal_string_with_formatting_args)]

pub mod real_trackers;
pub mod written_item;

use std::cell::RefCell;
use std::path::Path;
use std::path::PathBuf;
use std::rc::Rc;

use ::config::ConfigAccess;
use ::config::ReadTemplate;
use corpus::store::ExclusiveCreate;
use corpus::store::FileRemove;
use corpus::AtomicWrite;
use corpus_adapters::FileCorpusStore;

use tracker::RemoteTracker;
use tracker_test_support::RecordingTracker;
use tracker_test_support::SharedTracker;
use work_adapters::draft_id::RandomSuffixDraws;

use crate::create::run;
use crate::create::run_with;
use crate::create::CreateArgs;
use crate::create::CreationStore;
use crate::create::RunOutcome;
use crate::create::Seams;
use crate::tracker_registry::SelectionError;
use crate::tracker_registry::TrackerRegistry;

pub struct StubRegistry(pub Rc<RecordingTracker>);

impl TrackerRegistry for StubRegistry {
    fn resolve(
        &self,
        _name: &str,
    ) -> Result<Box<dyn RemoteTracker>, SelectionError> {
        Ok(Box::new(SharedTracker(Rc::clone(&self.0))))
    }
}

pub struct FakeConfig(pub std::collections::HashMap<String, String>);

impl ConfigAccess for FakeConfig {
    fn get(
        &self,
        key: &::config::Key,
        _level: Option<::config::Level>,
    ) -> Result<::config::Resolved, ::config::ConfigError> {
        Ok(self.0.get(&key.to_string()).map_or(
            ::config::Resolved::Absent,
            |value| {
                ::config::Resolved::Found(::config::Value::Scalar(
                    ::config::Scalar::String(value.clone()),
                ))
            },
        ))
    }

    fn set(
        &self,
        _key: &::config::Key,
        _value: &str,
        _level: ::config::Level,
    ) -> Result<(), ::config::ConfigError> {
        unreachable!("create never writes config")
    }
}

pub struct PluginWorkItemTemplate;

impl ReadTemplate for PluginWorkItemTemplate {
    fn resolve_template(
        &self,
        _name: &str,
        _config_path: Option<&str>,
        _templates_dir: &str,
    ) -> Result<Option<::config::ResolvedTemplate>, ::config::ConfigError> {
        self.plugin_default("work-item")
    }

    fn configured_template_path(&self, configured: &str) -> std::path::PathBuf {
        std::path::PathBuf::from(configured)
    }

    fn template_names(&self) -> Result<Vec<String>, ::config::ConfigError> {
        Ok(vec!["work-item".to_owned()])
    }

    fn plugin_default(
        &self,
        _name: &str,
    ) -> Result<Option<::config::ResolvedTemplate>, ::config::ConfigError> {
        Ok(Some(::config::ResolvedTemplate {
            source: ::config::TemplateSource::PluginDefault,
            abs_path: "templates/work-item.md".to_owned(),
            display_path: "templates/work-item.md".to_owned(),
            content: include_str!("../../../templates/work-item.md").to_owned(),
            fallback: None,
        }))
    }
}

pub struct FixedRegistry(RefCell<Option<Box<dyn RemoteTracker>>>);

impl FixedRegistry {
    pub fn holding(tracker: impl RemoteTracker + 'static) -> Self {
        Self::holding_boxed(Box::new(tracker))
    }

    pub fn holding_boxed(tracker: Box<dyn RemoteTracker>) -> Self {
        Self(RefCell::new(Some(tracker)))
    }
}

impl TrackerRegistry for FixedRegistry {
    fn resolve(
        &self,
        _name: &str,
    ) -> Result<Box<dyn RemoteTracker>, SelectionError> {
        Ok(self.0.borrow_mut().take().expect("resolved more than once"))
    }
}

/// Which store operations fail, and how many times.
pub type Failing = Option<(fn(&Path) -> bool, usize)>;

pub struct PushingRepo {
    pub root: tempfile::TempDir,
    pub config: FakeConfig,
}

impl PushingRepo {
    pub fn new() -> Self {
        Self::configured(&[
            ("work.integration", "jira"),
            ("paths.integrations", "integrations"),
        ])
    }

    pub fn keyed() -> Self {
        Self::configured(&[
            ("work.id_pattern", "{key}-{number:04d}"),
            ("work.key", "PP"),
            ("work.integration", "jira"),
            ("paths.integrations", "integrations"),
        ])
    }

    pub fn tracker_owned() -> Self {
        Self::configured(&[
            ("work.id_pattern", "{tracker}"),
            ("work.integration", "linear"),
            ("paths.integrations", "integrations"),
        ])
    }

    pub fn configured(pairs: &[(&str, &str)]) -> Self {
        let root = tempfile::tempdir().expect("tempdir");
        std::fs::create_dir(root.path().join(".jj")).expect("anchor root");
        let config = FakeConfig(
            pairs
                .iter()
                .map(|(key, value)| ((*key).to_owned(), (*value).to_owned()))
                .collect(),
        );
        Self { root, config }
    }

    pub fn create(&self, tracker: RecordingTracker) -> RunOutcome {
        self.create_pushing(true, tracker)
    }

    pub fn create_pushing(
        &self,
        push: bool,
        tracker: RecordingTracker,
    ) -> RunOutcome {
        self.create_with(&Self::args(push), tracker)
    }

    pub fn args(push: bool) -> CreateArgs {
        CreateArgs {
            title: "A tabled idea".to_owned(),
            kind: "task".to_owned(),
            priority: "low".to_owned(),
            status: "draft".to_owned(),
            parent: None,
            tags: Vec::new(),
            blocks: Vec::new(),
            blocked_by: Vec::new(),
            derived_from: Vec::new(),
            relates_to: Vec::new(),
            source: None,
            project: None,
            author: Some("A Tester".to_owned()),
            producer: "create-work-item".to_owned(),
            body_file: None,
            id: None,
            push,
            dry_run: false,
        }
    }

    pub fn args_with_id(id: &str, push: bool) -> CreateArgs {
        CreateArgs {
            id: Some(id.to_owned()),
            ..Self::args(push)
        }
    }

    /// Writes `content` at `relative`, creating its directory.
    pub fn holding(&self, relative: &str, content: impl AsRef<[u8]>) {
        let path = self.path(relative);
        std::fs::create_dir_all(path.parent().expect("a parent"))
            .expect("the holder's directory");
        std::fs::write(path, content).expect("the holder");
    }

    pub fn create_with(
        &self,
        args: &CreateArgs,
        tracker: RecordingTracker,
    ) -> RunOutcome {
        run(
            self.root.path(),
            &self.config,
            &PluginWorkItemTemplate,
            args,
            &FixedRegistry::holding(tracker),
        )
    }

    pub fn marker(&self) -> PathBuf {
        work_adapters::sync::pending_push::path(
            &self.root.path().join("integrations"),
            "jira",
            "a-tabled-idea",
        )
    }

    pub fn tracker_owned_on(integration: &str) -> Self {
        Self::configured(&[
            ("work.id_pattern", "{tracker}"),
            ("work.integration", integration),
            ("paths.integrations", "integrations"),
        ])
    }

    pub fn push_through(
        &self,
        tracker: &Rc<RecordingTracker>,
        failing: Failing,
    ) -> RunOutcome {
        self.run_args(&Self::args(true), tracker, failing)
    }

    pub fn run_args(
        &self,
        args: &CreateArgs,
        tracker: &Rc<RecordingTracker>,
        failing: Failing,
    ) -> RunOutcome {
        self.run_args_under(&self.config, args, tracker, failing)
    }

    pub fn run_args_under(
        &self,
        config: &dyn ConfigAccess,
        args: &CreateArgs,
        tracker: &Rc<RecordingTracker>,
        failing: Failing,
    ) -> RunOutcome {
        self.run_args_locking(
            config,
            args,
            tracker,
            failing,
            &crate::create::lockdir_lock_at,
        )
    }

    /// [`Self::run_args_under`] with the create lock `lock_at` builds.
    pub fn run_args_locking(
        &self,
        config: &dyn ConfigAccess,
        args: &CreateArgs,
        tracker: &Rc<RecordingTracker>,
        failing: Failing,
        lock_at: &dyn Fn(&Path) -> Box<dyn corpus::lock::ExclusiveLock>,
    ) -> RunOutcome {
        let (applies, left) = failing.unwrap_or((|_| false, 0));
        let store_at = move |root: &Path| -> Box<dyn CreationStore> {
            Box::new(Faults {
                inner: FileCorpusStore::new(root),
                applies,
                left: std::cell::Cell::new(left),
                error: injected,
            })
        };
        run_with(
            self.root.path(),
            config,
            &PluginWorkItemTemplate,
            args,
            &mut Seams {
                registry: &StubRegistry(Rc::clone(tracker)),
                store_at: &store_at,
                lock_at,
                draws: &mut RandomSuffixDraws,
                identity_run: &crate::identity_run::begin,
            },
        )
    }

    pub fn path(&self, relative: &str) -> PathBuf {
        self.root.path().join(relative)
    }

    pub fn drafts(&self) -> Vec<PathBuf> {
        std::fs::read_dir(self.path("meta/work/drafts"))
            .map(|entries| {
                entries.flatten().map(|entry| entry.path()).collect()
            })
            .unwrap_or_default()
    }

    pub fn records_dir(&self) -> PathBuf {
        self.path("integrations/linear/pending-push")
    }

    pub fn records(&self) -> Vec<PathBuf> {
        std::fs::read_dir(self.records_dir())
            .map(|entries| {
                entries
                    .flatten()
                    .map(|entry| entry.path())
                    .filter(|path| {
                        path.extension().is_some_and(|ext| ext == "json")
                    })
                    .collect()
            })
            .unwrap_or_default()
    }

    pub fn entry(
        &self,
        integration: &str,
        id: &str,
    ) -> Option<work_adapters::sync::baseline::Entry> {
        work_adapters::sync::test_support::entry_of(
            &corpus_adapters::RealFs,
            self.path(&format!("integrations/{integration}/last-sync.json")),
            id,
        )
    }
}

/// A store whose operations on the paths `applies` selects fail with
/// `error`, `left` times in all.
pub struct Faults<S = FileCorpusStore> {
    pub inner: S,
    pub applies: fn(&Path) -> bool,
    pub left: std::cell::Cell<usize>,
    pub error: fn(&Path) -> corpus::StoreError,
}

/// The fault a store reports when a test does not say which.
pub fn injected(path: &Path) -> corpus::StoreError {
    corpus::StoreError::Io {
        path: path.display().to_string(),
        detail: "injected".to_owned(),
    }
}

impl<S> Faults<S> {
    fn check(&self, path: &Path) -> Result<(), corpus::StoreError> {
        if (self.applies)(path) && self.left.get() > 0 {
            self.left.set(self.left.get() - 1);
            return Err((self.error)(path));
        }
        Ok(())
    }
}

impl<S: AtomicWrite + ?Sized> AtomicWrite for Faults<Box<S>> {
    fn write(
        &self,
        path: &Path,
        bytes: &[u8],
    ) -> Result<(), corpus::StoreError> {
        self.check(path)?;
        self.inner.write(path, bytes)
    }
}

impl AtomicWrite for Faults {
    fn write(
        &self,
        path: &Path,
        bytes: &[u8],
    ) -> Result<(), corpus::StoreError> {
        self.check(path)?;
        self.inner.write(path, bytes)
    }
}

impl ExclusiveCreate for Faults {
    fn create_new(
        &self,
        path: &Path,
        bytes: &[u8],
    ) -> Result<(), corpus::StoreError> {
        self.check(path)?;
        self.inner.create_new(path, bytes)
    }
}

impl FileRemove for Faults {
    fn remove(&self, path: &Path) -> Result<(), corpus::StoreError> {
        self.check(path)?;
        self.inner.remove(path)
    }
}

impl<S: FileRemove + ?Sized> FileRemove for Faults<Box<S>> {
    fn remove(&self, path: &Path) -> Result<(), corpus::StoreError> {
        self.check(path)?;
        self.inner.remove(path)
    }
}

/// Leaves a re-key run plan in progress in the repository at `root`.
pub fn rekey_in_progress(root: &Path) {
    use work::rekey::run_plan::InProgressPlan;
    use work::rekey::run_plan::RunPlan;
    use work::rekey::write_set::WriteSet;

    save_rekey_plan(
        root,
        &RunPlan::InProgress(InProgressPlan::new(
            empty_fingerprint(),
            Vec::new(),
            WriteSet::default(),
        )),
    );
}

/// Leaves a previewed re-key run plan in the repository at `root`.
pub fn rekey_proposed(root: &Path) {
    use work::rekey::run_plan::ProposedPlan;
    use work::rekey::run_plan::RunPlan;

    save_rekey_plan(
        root,
        &RunPlan::Proposed(ProposedPlan::new(empty_fingerprint(), Vec::new())),
    );
}

fn empty_fingerprint() -> work::rekey::fingerprint::IdentityFingerprint {
    work::rekey::fingerprint::IdentityFingerprint::of(
        &work::id_scheme::IdScheme::numeric(),
        &[],
    )
}

fn save_rekey_plan(root: &Path, plan: &work::rekey::run_plan::RunPlan) {
    use work_adapters::rekey::run_plan_store::FileRunPlanStore;
    use work_adapters::rekey::run_plan_store::RunPlanStore as _;

    let store = FileCorpusStore::new(root);
    let saved = FileRunPlanStore::new(
        &root.join(crate::sync::STATE_DIR),
        root,
        &store,
        &store,
    )
    .save(plan);
    assert!(saved.is_ok(), "{saved:?}");
}

/// Leaves a re-key run plan no reader can parse in the repository at
/// `root`.
pub fn rekey_plan_unreadable(root: &Path) {
    let dir = root.join(crate::sync::STATE_DIR).join("rekey");
    let written = std::fs::create_dir_all(&dir)
        .and_then(|()| std::fs::write(dir.join(".gitignore"), "*\n"))
        .and_then(|()| std::fs::write(dir.join("run-plan.json"), "{"));
    assert!(written.is_ok(), "{written:?}");
}

/// Every file under `root`'s `meta/`, by path, to show a refusal wrote
/// nothing.
#[must_use]
pub fn meta_tree(root: &Path) -> std::collections::BTreeMap<String, String> {
    files_under(root, &root.join("meta"), |path| {
        std::fs::read_to_string(path).ok()
    })
}

/// A file's bytes, or why it could not be read, so a snapshot shows every
/// file whatever its contents.
pub type FileSnapshot = Result<Vec<u8>, std::io::ErrorKind>;

/// Every pending-push marker `integration` keeps under `root`, by path, to
/// show a run left them as they were.
#[must_use]
pub fn pending_push_tree(
    root: &Path,
    integration: &str,
) -> std::collections::BTreeMap<String, FileSnapshot> {
    files_under(
        root,
        &root
            .join(crate::sync::STATE_DIR)
            .join("integrations")
            .join(integration)
            .join("pending-push"),
        |path| Some(std::fs::read(path).map_err(|error| error.kind())),
    )
}

fn files_under<T>(
    root: &Path,
    dir: &Path,
    snapshot: fn(&Path) -> Option<T>,
) -> std::collections::BTreeMap<String, T> {
    fn collect<T>(
        root: &Path,
        dir: &Path,
        snapshot: fn(&Path) -> Option<T>,
        tree: &mut std::collections::BTreeMap<String, T>,
    ) {
        let Ok(entries) = std::fs::read_dir(dir) else {
            return;
        };
        for entry in entries.flatten() {
            let path = entry.path();
            if path.is_dir() {
                collect(root, &path, snapshot, tree);
            } else if let (Ok(relative), Some(content)) =
                (path.strip_prefix(root), snapshot(&path))
            {
                tree.insert(relative.display().to_string(), content);
            }
        }
    }
    let mut tree = std::collections::BTreeMap::new();
    collect(root, dir, snapshot, &mut tree);
    tree
}

/// An applied run's report with nothing in it, for a test to fill in the
/// fields it is about.
pub fn run_report() -> work_adapters::sync::run::RunReport {
    work_adapters::sync::run::RunReport {
        scope: work_adapters::sync::report::CorpusScope::WholeCorpus,
        mode: work_adapters::sync::run::RunMode::Apply,
        inventory: work::inventory::CorpusInventory::default(),
        identity: Vec::new(),
        promotions: Vec::new(),
        deferred: 0,
        reported: Vec::new(),
        unclassifiable: Vec::new(),
        refused_orders: Vec::new(),
        adoptions: Vec::new(),
        unretired_adoptions: Vec::new(),
        read_failure: None,
        baseline_degradation: work_adapters::sync::baseline::Degradation::None,
        finalisation: work_adapters::sync::report::Finalisation::Finalised,
        dossiers: Vec::new(),
        stale_dossier_ids: Vec::new(),
        discovery: work_adapters::sync::run::DiscoveryStatus::Ran { found: 0 },
        discovery_deferral: None,
        keyed_read_budget_limited: false,
    }
}

/// The shipped create lock, announcing on `attempting` each time a create
/// asks for it, before it waits.
pub struct AnnouncingLock {
    pub inner: corpus_adapters::LockdirLock,
    pub attempting: std::sync::mpsc::Sender<()>,
}

impl corpus::lock::ExclusiveLock for AnnouncingLock {
    fn acquire(
        &self,
        name: &corpus::lock::LockName,
    ) -> Result<corpus::lock::HeldLock, corpus::StoreError> {
        let _ = self.attempting.send(());
        self.inner.acquire(name)
    }

    fn clear_abandoned(&self, name: &corpus::lock::LockName) {
        self.inner.clear_abandoned(name);
    }
}

/// The exit code the CLI documents for the `E_ID_*` refusal `line` starts
/// with: a taken ID exits as a collision, every other refusal as an error.
#[must_use]
pub fn documented_exit_code(line: &str) -> u8 {
    if line.starts_with("E_ID_TAKEN:") {
        4
    } else {
        1
    }
}

/// What a command printed, and the code it exits with.
pub struct Printed {
    pub out: String,
    pub err: String,
    pub code: std::process::ExitCode,
}

/// Runs `report` over captured streams.
pub fn printed(
    report: impl FnOnce(
        &mut dyn std::io::Write,
        &mut dyn std::io::Write,
    ) -> std::process::ExitCode,
) -> Printed {
    let (mut out, mut err) = (Vec::new(), Vec::new());
    let code = report(&mut out, &mut err);
    Printed {
        out: String::from_utf8(out).expect("stdout is UTF-8"),
        err: String::from_utf8(err).expect("stderr is UTF-8"),
        code,
    }
}

/// Asserts `lines` are one rewrite warning and its notes, each naming the
/// item by `path`.
#[track_caller]
pub fn assert_rewrite_block(lines: &[String], path: &str) {
    assert!(!lines.is_empty(), "no rewrite is warned of");
    let (warning, notes) = (&lines[0], &lines[1..]);
    assert!(
        warning.starts_with(&format!("warning: {path}: rewritten on push: ")),
        "{warning}"
    );
    assert!(notes.len() >= 3, "{notes:?}");
    for note in notes {
        assert!(note.starts_with(&format!("note: {path}: ")), "{note}");
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn a_marker_that_is_not_utf8_is_still_in_the_snapshot() {
        let root = tempfile::tempdir().expect("a temporary root");
        let pending_push = root
            .path()
            .join(crate::sync::STATE_DIR)
            .join("integrations/jira/pending-push");
        std::fs::create_dir_all(&pending_push).expect("a pending-push dir");
        std::fs::write(pending_push.join("0001.json"), [0xff, 0xfe])
            .expect("a marker");

        let tree = super::pending_push_tree(root.path(), "jira");

        let paths: Vec<&String> = tree.keys().collect();
        assert_eq!(
            paths,
            [".accelerator/state/integrations/jira/pending-push/0001.json"]
        );
    }
}
