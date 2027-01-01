//! The two out-of-band create paths driven through `work_adapters::sync::run`:
//! untracked-remote pull (create-from-remote) and unsynced-local create
//! (create-from-local), with the combined gate and the pending-push recovery.
#![allow(clippy::expect_used, clippy::unwrap_used, clippy::panic)]

mod support;

use crate::support::assert_recipe_one_entry;
use corpus_adapters::CommonMarkBody;
use corpus_adapters::RealFs;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;
use tracker::PlainDialect;
use work_adapters::sync::baseline::Baseline;

use corpus::scan::DirReader;
use corpus::scan::FileReader;
use corpus::store::AtomicWrite;
use corpus::store::FileRemove;
use corpus::store::StoreError;
use tracker::ExternalId;
use tracker::RemoteIssue;
use tracker::RemoteTimestamp;
use tracker::ScopeError;
use tracker::SearchScope;
use tracker::TrackerError;
use tracker_test_support::Call;
use tracker_test_support::RecordingTracker;
use vcs::tracking::FileTracking;
use work::sync::Action;
use work::sync::Dirtiness;
use work::sync::PendingPushOrder;
use work::sync::Resolution;
use work::sync::SyncDirection;
use work::sync::SyncState;
use work::tracker_key::TrackerKey;
use work_adapters::sync::apply::ApplyError;
use work_adapters::sync::apply::FailureClass;
use work_adapters::sync::baseline_store::BaselineStore;
use work_adapters::sync::create::AuthorError;
use work_adapters::sync::create::AuthoredLocal;
use work_adapters::sync::create::DiscoveredIssue;
use work_adapters::sync::create::LocalAuthor;
use work_adapters::sync::fetch::LocalItem;
use work_adapters::sync::fetch::RetrievalStrategy;
use work_adapters::sync::fetch::WorkingCopyStatus;
use work_adapters::sync::files::SyncFiles;
use work_adapters::sync::operation::SyncOperation;
use work_adapters::sync::report::CreateNotice;
use work_adapters::sync::report::RunFailure;
use work_adapters::sync::run::run;
use work_adapters::sync::run::ConflictDossier;
use work_adapters::sync::run::DiscoveryStatus;
use work_adapters::sync::run::ItemOutcome;
use work_adapters::sync::run::ItemSelection;
use work_adapters::sync::run::ReportedItem;
use work_adapters::sync::run::RunError;
use work_adapters::sync::run::RunMode;
use work_adapters::sync::run::RunReport;
use work_adapters::sync::run::SyncPorts;
use work_adapters::sync::run::SyncRequest;
use work_adapters::sync::test_support::recorded;
use work_adapters::sync::test_support::MemoryFiles;

type TestError = Box<dyn std::error::Error>;

const BASELINE_PATH: &str = "/baseline/last-sync.json";

/// A baseline-store backing on real memory plus a call log, so a refusal can be
/// shown to precede every write.
#[derive(Default)]
struct Spy {
    files: RefCell<BTreeMap<PathBuf, Vec<u8>>>,
    writes: RefCell<Vec<PathBuf>>,
    removals: RefCell<Vec<PathBuf>>,
    refuse_removals: RefCell<bool>,
    write_faults: RefCell<Vec<(PathBuf, usize, StoreError)>>,
}

impl Spy {
    fn fail_nth_write_to(&self, path: &Path, nth: usize) {
        self.write_faults.borrow_mut().push((
            path.to_path_buf(),
            nth,
            StoreError::Io {
                path: path.display().to_string(),
                detail: "injected write failure".to_owned(),
            },
        ));
    }

    fn publish_without_durability_to(&self, path: &Path) {
        self.write_faults.borrow_mut().push((
            path.to_path_buf(),
            1,
            StoreError::NotDurable {
                path: path.display().to_string(),
                detail: "fsync failed".to_owned(),
            },
        ));
    }

    fn refuse_removals(&self) {
        *self.refuse_removals.borrow_mut() = true;
    }

    fn seed(&self, path: &str, content: &str) {
        self.files
            .borrow_mut()
            .insert(PathBuf::from(path), content.as_bytes().to_vec());
    }

    fn write_count(&self) -> usize {
        self.writes.borrow().len()
    }

    fn content(&self, path: &str) -> Option<String> {
        self.files
            .borrow()
            .get(Path::new(path))
            .map(|bytes| String::from_utf8_lossy(bytes).into_owned())
    }
}

impl FileReader for Spy {
    fn read(&self, path: &Path) -> Result<Option<String>, kernel::Error> {
        Ok(self
            .files
            .borrow()
            .get(path)
            .map(|bytes| String::from_utf8_lossy(bytes).into_owned()))
    }
}

impl AtomicWrite for Spy {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        self.writes.borrow_mut().push(path.to_path_buf());
        let nth = self
            .writes
            .borrow()
            .iter()
            .filter(|written| written.as_path() == path)
            .count();
        let fault = self
            .write_faults
            .borrow()
            .iter()
            .find(|(faulty, at, _)| faulty == path && *at == nth)
            .map(|(_, _, error)| error.clone());
        if let Some(error) = fault {
            if matches!(error, StoreError::NotDurable { .. }) {
                self.files
                    .borrow_mut()
                    .insert(path.to_path_buf(), bytes.to_vec());
            }
            return Err(error);
        }
        self.files
            .borrow_mut()
            .insert(path.to_path_buf(), bytes.to_vec());
        Ok(())
    }
}

impl FileRemove for Spy {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        self.removals.borrow_mut().push(path.to_path_buf());
        if *self.refuse_removals.borrow() {
            return Err(StoreError::NotWritable {
                path: path.display().to_string(),
                detail: "injected removal refusal".to_owned(),
            });
        }
        self.files.borrow_mut().remove(path);
        Ok(())
    }
}

impl DirReader for Spy {
    fn list(&self, dir: &Path) -> Result<Option<Vec<String>>, kernel::Error> {
        let held = MemoryFiles::default();
        for path in self.files.borrow().keys() {
            held.seed(path, "");
        }
        held.list(dir)
    }
}

struct AlwaysClean;

impl WorkingCopyStatus for AlwaysClean {
    fn is_dirty(&self, _path: &Path) -> Dirtiness {
        Dirtiness::Clean
    }
}

struct FixedClock(u64);

impl work::sync::RunClock for FixedClock {
    fn run_start_epoch(&self) -> Result<u64, kernel::Error> {
        Ok(self.0)
    }
}

/// A `LocalAuthor` that authors a minimal valid file for a discovery and
/// records every call, so a test can assert exactly which issues were authored
/// and linked.
struct RecordingAuthor {
    dir: PathBuf,
    authored: RefCell<Vec<ExternalId>>,
    linked: RefCell<Vec<(PathBuf, ExternalId)>>,
    unlinked: RefCell<Vec<PathBuf>>,
    next: RefCell<u32>,
    fault: AuthorFault,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum AuthorFault {
    None,
    AuthorFails,
    AuthorsInvalidUtf8,
    LinkFails,
    LinkNotDurable,
    LinkWritesInvalidUtf8,
}

impl RecordingAuthor {
    fn new(dir: &Path) -> Self {
        Self::faulty(dir, AuthorFault::None)
    }

    fn faulty(dir: &Path, fault: AuthorFault) -> Self {
        Self {
            dir: dir.to_path_buf(),
            authored: RefCell::new(Vec::new()),
            linked: RefCell::new(Vec::new()),
            unlinked: RefCell::new(Vec::new()),
            next: RefCell::new(9000),
            fault,
        }
    }
}

impl LocalAuthor for RecordingAuthor {
    fn author_from_remote(
        &self,
        issue: &DiscoveredIssue,
    ) -> Result<AuthoredLocal, work_adapters::sync::create::AuthorError> {
        self.authored.borrow_mut().push(issue.external_id.clone());
        if self.fault == AuthorFault::AuthorFails {
            return Err(AuthorError::Failed(kernel::Error::Failed(
                "injected author failure".to_owned(),
            )));
        }
        let mut next = self.next.borrow_mut();
        let id = format!("{next}");
        *next += 1;
        let path = self.dir.join(format!("{id}.md"));
        std::fs::write(
            &path,
            format!(
                "---\nid: \"{id}\"\nexternal_id: \"{}\"\n---\n\n{}\n",
                issue.external_id.as_str(),
                issue.issue.body
            ),
        )
        .map_err(|error| kernel::Error::Failed(error.to_string()))?;
        if self.fault == AuthorFault::AuthorsInvalidUtf8 {
            std::fs::write(&path, [0xff, 0xfe])
                .map_err(|error| kernel::Error::Failed(error.to_string()))?;
        }
        Ok(AuthoredLocal { id, path })
    }

    fn link_external_id(
        &self,
        path: &Path,
        external_id: &ExternalId,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        match self.fault {
            AuthorFault::LinkFails => {
                return Err(AuthorError::Failed(kernel::Error::Failed(
                    "injected link failure".to_owned(),
                )))
            }
            AuthorFault::LinkNotDurable => {
                self.linked
                    .borrow_mut()
                    .push((path.to_path_buf(), external_id.clone()));
                return Err(AuthorError::NotDurable(kernel::Error::Failed(
                    "injected fsync failure".to_owned(),
                )));
            }
            AuthorFault::LinkWritesInvalidUtf8 => {
                std::fs::write(path, [0xff, 0xfe]).map_err(|error| {
                    kernel::Error::Failed(error.to_string())
                })?;
            }
            _ => {}
        }
        self.linked
            .borrow_mut()
            .push((path.to_path_buf(), external_id.clone()));
        Ok(())
    }
    fn unlink_external_id(
        &self,
        path: &Path,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        self.unlinked.borrow_mut().push(path.to_path_buf());
        Ok(())
    }
}

fn baseline_document(entries: &[String]) -> String {
    format!("{{\"timestamp\":0,\"items\":{{{}}}}}\n", entries.join(","))
}

fn issue(body: &str) -> RemoteIssue {
    RemoteIssue {
        key: ExternalId::new("ENG-1".to_owned()),
        updated: RemoteTimestamp::Reported("2026-06-01T00:00:00Z".to_owned()),
        body: body.to_owned(),
    }
}

struct Fixture {
    dir: tempfile::TempDir,
    spy: Spy,
}

impl Fixture {
    fn new() -> Result<Self, TestError> {
        let dir = tempfile::tempdir()?;
        let spy = Spy::default();
        spy.seed(BASELINE_PATH, &baseline_document(&[]));
        Ok(Self { dir, spy })
    }

    /// A local draft with no `external_id`, so it classifies `Unsynced`.
    fn baseline(&self) -> Baseline {
        recorded(&self.spy, BASELINE_PATH)
    }

    fn unsynced_item(
        &self,
        id: &str,
        title: &str,
    ) -> Result<LocalItem, TestError> {
        let path = self.dir.path().join(format!("{id}.md"));
        std::fs::write(
            &path,
            format!("---\nid: \"{id}\"\ntitle: \"{title}\"\nkind: task\n---\n\nBody\n"),
        )?;
        Ok(LocalItem {
            id: id.to_owned(),
            path,
            external_id: None,
        })
    }
}

struct Ports<'a> {
    tracker: &'a RecordingTracker,
    author: &'a RecordingAuthor,
    spy: &'a Spy,
}

#[allow(clippy::too_many_arguments)]
fn run_sync(
    ports: &Ports<'_>,
    items: &[LocalItem],
    integrations_root: &Path,
    direction: SyncDirection,
    scope: SearchScope,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker: ports.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(ports.spy),
        clock: &clock,
        author: ports.author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store =
        BaselineStore::new(PathBuf::from(BASELINE_PATH), ports.spy, ports.spy);
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus: items,
        inventory: &work_adapters::sync::fetch::inventory_of(items),
        selection: ItemSelection::All,
        direction,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(max_pulls),
        max_pushes: tracker::Ceiling::Bounded(max_pushes),
        mode,
        integrations_root,
        integration: "jira",
        promote: true,
        scope,
    };
    run(&sync_ports, &mut store, &request)
}

/// A targeted run over `corpus`, reconciling only `targeted`. Separate from
/// `run_sync` so the double-binding guard can be exercised with a non-targeted
/// file present in the corpus but outside the reconciliation scope.
#[allow(clippy::too_many_arguments)]
fn run_sync_targeted(
    ports: &Ports<'_>,
    corpus: &[LocalItem],
    targeted: &[LocalItem],
    integrations_root: &Path,
    direction: SyncDirection,
    scope: SearchScope,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker: ports.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(ports.spy),
        clock: &clock,
        author: ports.author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store =
        BaselineStore::new(PathBuf::from(BASELINE_PATH), ports.spy, ports.spy);
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus,
        inventory: &work_adapters::sync::fetch::inventory_of(corpus),
        selection: ItemSelection::Targeted {
            items: targeted,
            pull_ids: &[],
        },
        direction,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(max_pulls),
        max_pushes: tracker::Ceiling::Bounded(max_pushes),
        mode,
        integrations_root,
        integration: "jira",
        promote: true,
        scope,
    };
    run(&sync_ports, &mut store, &request)
}

/// A targeted run carrying confirmed remote-only `pull_ids`, reconciling
/// `targeted` and importing `pull_ids` by id. The seam the CLI drives.
#[allow(clippy::too_many_arguments)]
fn run_sync_targeted_pull(
    ports: &Ports<'_>,
    corpus: &[LocalItem],
    targeted: &[LocalItem],
    pull_ids: &[ExternalId],
    integrations_root: &Path,
    direction: SyncDirection,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker: ports.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(ports.spy),
        clock: &clock,
        author: ports.author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store =
        BaselineStore::new(PathBuf::from(BASELINE_PATH), ports.spy, ports.spy);
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus,
        inventory: &work_adapters::sync::fetch::inventory_of(corpus),
        selection: ItemSelection::Targeted {
            items: targeted,
            pull_ids,
        },
        direction,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(max_pulls),
        max_pushes: tracker::Ceiling::Bounded(max_pushes),
        mode,
        integrations_root,
        integration: "jira",
        promote: true,
        scope: SearchScope::default(),
    };
    run(&sync_ports, &mut store, &request)
}

/// A targeted-pull run at a chosen `epoch` over the fixture's persistent spy,
/// so a sequence of runs shares one baseline document — the recovery and
/// watermark scenarios need "run at E1, then E2, against one baseline".
#[allow(clippy::too_many_arguments)]
fn run_at(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    author: &RecordingAuthor,
    corpus: &[LocalItem],
    targeted: &[LocalItem],
    pull_ids: &[ExternalId],
    epoch: u64,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(epoch);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&fixture.spy),
        clock: &clock,
        author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &fixture.spy,
        &fixture.spy,
    );
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus,
        inventory: &work_adapters::sync::fetch::inventory_of(corpus),
        selection: ItemSelection::Targeted {
            items: targeted,
            pull_ids,
        },
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: RunMode::Apply,
        integrations_root: fixture.dir.path(),
        integration: "jira",
        promote: true,
        scope: SearchScope::default(),
    };
    run(&sync_ports, &mut store, &request)
}

fn scoped() -> SearchScope {
    SearchScope {
        entities: tracker::EntityScope::Keyed {
            base: Some("ENG".to_owned()),
            additional: Vec::new(),
        },
        filters: Vec::new(),
    }
}

// --- Gap A: untracked-remote pull -------------------------------------------

#[test]
fn discovery_creates_only_untracked_issues_folding_cosmetic_ids(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    // One local item carries ENG-1 in a cosmetically different spelling.
    let tracked_path = fixture.dir.path().join("0001.md");
    std::fs::write(
        &tracked_path,
        "---\nid: \"0001\"\nexternal_id: \"eng-1\"\n---\n\nBody\n",
    )?;
    let items = vec![LocalItem {
        id: "0001".to_owned(),
        path: tracked_path,
        external_id: Some(ExternalId::new("eng-1".to_owned())),
    }];

    let tracker = RecordingTracker::holding(vec![
        (ExternalId::new("ENG-1".to_owned()), issue("One\nbody")),
        (ExternalId::new("ENG-2".to_owned()), issue("Two\nbody")),
    ])
    .discovering(
        vec![
            (
                ExternalId::new("ENG-1".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-2".to_owned()),
                RemoteTimestamp::NotReported,
            ),
        ],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &items,
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "the run must not refuse")?;

    assert_eq!(
        *author.authored.borrow(),
        vec![ExternalId::new("ENG-2".to_owned())],
        "only the untracked ENG-2 is authored; ENG-1 folds equal to eng-1"
    );
    let creates = report
        .reported
        .iter()
        .filter(|item| item.planned.action() == Action::CreateFromRemote)
        .count();
    assert_eq!(creates, 1);
    Ok(())
}

#[test]
fn an_over_threshold_untracked_set_aborts_with_no_creations_or_shows(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![
        (ExternalId::new("ENG-1".to_owned()), issue("One\nbody")),
        (ExternalId::new("ENG-2".to_owned()), issue("Two\nbody")),
        (ExternalId::new("ENG-3".to_owned()), issue("Three\nbody")),
    ])
    .discovering(
        vec![
            (
                ExternalId::new("ENG-1".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-2".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-3".to_owned()),
                RemoteTimestamp::NotReported,
            ),
        ],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        2,
        25,
        RunMode::Apply,
    )
    .err()
    .expect("three untracked against a bound of two must refuse");

    match error {
        RunError::Refused {
            pulls,
            new_local_files,
            ..
        } => {
            assert_eq!(pulls, 3);
            assert_eq!(new_local_files, 3);
        }
        other => panic!("expected Refused, got a different error {other:?}"),
    }
    assert!(
        author.authored.borrow().is_empty(),
        "no file may be authored"
    );
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Show { .. })),
        "no per-issue show fan-out before the gate"
    );
    assert_eq!(fixture.spy.write_count(), 0);
    Ok(())
}

#[test]
fn an_unresolvable_scope_refuses_pre_flight_and_sends_nothing(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    // An unsynced draft that would create-from-local were the run to proceed.
    let item = fixture.unsynced_item("0001", "Draft")?;
    let tracker =
        RecordingTracker::holding(Vec::new()).refusing_scope(ScopeError {
            detail: "E_SEARCH_NO_TEAM: discovery needs a team key".to_owned(),
        });
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync(
        &ports,
        &[item],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .err()
    .expect("an unresolvable scope must refuse the run");

    assert!(
        matches!(error, RunError::DiscoveryUnconfigured { .. }),
        "an unresolvable scope refuses as DiscoveryUnconfigured, got: {error:?}"
    );
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Search { .. })),
        "a refused scope must not reach the search"
    );
    assert!(
        !tracker.calls().iter().any(|call| matches!(
            call,
            Call::Create { .. } | Call::Update { .. }
        )),
        "a pre-flight refusal must send no push"
    );
    assert_eq!(
        fixture.spy.write_count(),
        0,
        "a pre-flight refusal must not write"
    );
    Ok(())
}

#[test]
fn a_push_only_run_authors_no_untracked_local_files() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-2".to_owned()),
        issue("Two\nbody"),
    )])
    .discovering(
        vec![(
            ExternalId::new("ENG-2".to_owned()),
            RemoteTimestamp::NotReported,
        )],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let _ = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::PushOnly,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "push-only with no items must not refuse")?;

    assert!(
        author.authored.borrow().is_empty(),
        "push-only must not author untracked local files"
    );
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Search { .. })),
        "push-only must not even search"
    );
    Ok(())
}

#[test]
fn discovery_status_is_skipped_push_only() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::PushOnly,
        scoped(),
        25,
        25,
        RunMode::Preview,
    )
    .map_err(|_| "push-only must not refuse")?;

    assert_eq!(report.discovery, DiscoveryStatus::SkippedPushOnly);
    Ok(())
}

#[test]
fn discovery_status_is_ran_with_the_untracked_count() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new()).discovering(
        vec![
            (
                ExternalId::new("ENG-1".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-2".to_owned()),
                RemoteTimestamp::NotReported,
            ),
        ],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Preview,
    )
    .map_err(|_| "the run must not refuse")?;

    assert_eq!(report.discovery, DiscoveryStatus::Ran { found: 2 });
    Ok(())
}

#[test]
fn discovery_status_is_failed_on_a_transient_search_error(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new()).failing_search(
        TrackerError::Retryable {
            detail: "connection refused".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Preview,
    )
    .map_err(|_| "a failed search degrades, it does not refuse")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::Failed {
            detail: "connection refused".to_owned(),
        },
        "the detail is the raw inner string, without the Display prefix"
    );
    assert!(
        report.read_failure.is_none(),
        "a discovery search failure no longer folds into read_failure"
    );
    Ok(())
}

#[test]
fn the_happy_path_authors_exactly_one_file_per_untracked_issue(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-7".to_owned()),
        issue("Seven\nremote body"),
    )])
    .discovering(
        vec![(
            ExternalId::new("ENG-7".to_owned()),
            RemoteTimestamp::NotReported,
        )],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::PullOnly,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "one untracked pull must proceed")?;

    assert_eq!(author.authored.borrow().len(), 1);
    let create = report
        .reported
        .iter()
        .find(|item| item.planned.action() == Action::CreateFromRemote)
        .expect("one create-from-remote row");
    assert!(matches!(create.outcome, ItemOutcome::Applied));
    let authored = std::fs::read_to_string(fixture.dir.path().join("9000.md"))?;
    assert_recipe_one_entry(
        fixture.baseline().get("9000"),
        &PlainDialect,
        &authored,
        Some("Seven\nremote body"),
    );
    Ok(())
}

#[test]
fn an_incomplete_discovery_is_refused_with_guidance() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new()).discovering(
        vec![(
            ExternalId::new("ENG-9".to_owned()),
            RemoteTimestamp::NotReported,
        )],
        false,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .err()
    .expect("a truncated discovery must refuse");

    assert!(matches!(error, RunError::DiscoveryIncomplete { .. }));
    assert!(author.authored.borrow().is_empty());
    Ok(())
}

#[test]
fn preview_reports_untracked_as_create_rows_without_authoring(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-5".to_owned()),
        issue("Five\nbody"),
    )])
    .discovering(
        vec![(
            ExternalId::new("ENG-5".to_owned()),
            RemoteTimestamp::NotReported,
        )],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Preview,
    )
    .map_err(|_| "preview within bounds must not refuse")?;

    assert!(
        author.authored.borrow().is_empty(),
        "preview authors nothing"
    );
    assert_eq!(fixture.spy.write_count(), 0, "preview writes nothing");
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Show { .. })),
        "preview issues no show fan-out"
    );
    assert_eq!(
        report
            .reported
            .iter()
            .filter(|item| item.planned.action() == Action::CreateFromRemote)
            .count(),
        1
    );
    Ok(())
}

#[test]
fn a_show_failure_mid_batch_fails_that_issue_and_continues(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![
        (ExternalId::new("ENG-1".to_owned()), issue("One\nbody")),
        (ExternalId::new("ENG-3".to_owned()), issue("Three\nbody")),
    ])
    .discovering(
        vec![
            (
                ExternalId::new("ENG-1".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-2".to_owned()),
                RemoteTimestamp::NotReported,
            ),
            (
                ExternalId::new("ENG-3".to_owned()),
                RemoteTimestamp::NotReported,
            ),
        ],
        true,
    )
    .failing_show(
        ExternalId::new("ENG-2".to_owned()),
        TrackerError::Retryable {
            detail: "connection reset".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a per-issue show failure must not abort the batch")?;

    assert_eq!(
        *author.authored.borrow(),
        vec![
            ExternalId::new("ENG-1".to_owned()),
            ExternalId::new("ENG-3".to_owned()),
        ],
        "the readable issues are authored around the failed one"
    );
    let failed = report
        .reported
        .iter()
        .filter(|item| {
            item.planned.action() == Action::CreateFromRemote
                && matches!(item.outcome, ItemOutcome::Failed(_))
        })
        .count();
    assert_eq!(failed, 1, "exactly the unreadable issue is reported Failed");
    Ok(())
}

#[test]
fn planned_writes_over_bound_refuse_before_any_create_from_remote(
) -> Result<(), TestError> {
    // Two planned pulls against a bound of one, plus a single small
    // discovery: the combined gate must refuse before any create is authored.
    let fixture = Fixture::new()?;
    let stamp = RemoteTimestamp::Reported("2026-07-01T00:00:00Z".to_owned());
    let mut items = Vec::new();
    let mut entries = Vec::new();
    let mut holding = Vec::new();
    for index in 1..=2 {
        let id = format!("{index:04}");
        let external = ExternalId::new(format!("TRK-{index}"));
        let path = fixture.dir.path().join(format!("{id}.md"));
        let content = format!(
            "---\nstatus: ready\nexternal_id: \"{}\"\n---\n\nBody text\n",
            external.as_str()
        );
        std::fs::write(&path, &content)?;
        let local_hash = work_adapters::sync::digest::local(&content)?;
        entries.push(format!(
            "\"{id}\":{{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\
             \"remote_hash\":\"stale\",\"local_hash\":\"{local_hash}\"}}"
        ));
        holding.push((
            external.clone(),
            RemoteIssue {
                key: external.clone(),
                updated: stamp.clone(),
                body: "Title\nRemote body\n".to_owned(),
            },
        ));
        items.push(LocalItem {
            id,
            path,
            external_id: Some(external),
        });
    }
    fixture
        .spy
        .seed(BASELINE_PATH, &baseline_document(&entries));

    let tracker = RecordingTracker::holding(holding).discovering(
        vec![(
            ExternalId::new("ENG-9".to_owned()),
            RemoteTimestamp::NotReported,
        )],
        true,
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync(
        &ports,
        &items,
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        scoped(),
        1,
        25,
        RunMode::Apply,
    )
    .err()
    .expect("three pulls (2 planned + 1 discovered) against a bound of 1");

    assert!(matches!(error, RunError::Refused { pulls: 3, .. }));
    assert!(
        author.authored.borrow().is_empty(),
        "the gate must refuse before any create-from-remote write"
    );
    Ok(())
}

// --- targeted pull of remote-only ids ---------------------------------------

#[test]
fn a_targeted_pull_id_creates_the_file_and_counts_as_a_pull(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-7".to_owned()),
        issue("Seven\nremote body"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[ExternalId::new("ENG-7".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a single remote-only pull within bounds must proceed")?;

    assert_eq!(
        *author.authored.borrow(),
        vec![ExternalId::new("ENG-7".to_owned())],
        "the remote-only id is imported through create-from-remote"
    );
    assert_eq!(
        report.discovery,
        DiscoveryStatus::TargetedPull { attempted: 1 }
    );
    let create = report
        .reported
        .iter()
        .find(|item| item.planned.action() == Action::CreateFromRemote)
        .expect("one create-from-remote row");
    assert!(matches!(create.outcome, ItemOutcome::Applied));
    Ok(())
}

#[test]
fn an_empty_confirmed_set_still_reports_skipped_targeted(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a reconcile-only targeted run must proceed")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::SkippedTargeted,
        "an empty pull set leaves the discovery line unchanged"
    );
    assert!(author.authored.borrow().is_empty());
    Ok(())
}

#[test]
fn targeted_pulls_over_max_pulls_refuse_with_no_creation(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![
        (ExternalId::new("ENG-1".to_owned()), issue("One\nbody")),
        (ExternalId::new("ENG-2".to_owned()), issue("Two\nbody")),
    ]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[
            ExternalId::new("ENG-1".to_owned()),
            ExternalId::new("ENG-2".to_owned()),
        ],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        1,
        25,
        RunMode::Apply,
    )
    .err()
    .expect("two remote-only pulls against a bound of one must refuse");

    match error {
        RunError::Refused {
            pulls,
            new_local_files,
            ..
        } => {
            assert_eq!(pulls, 2);
            assert_eq!(new_local_files, 2);
        }
        other => panic!("expected Refused, got {other:?}"),
    }
    assert!(
        author.authored.borrow().is_empty(),
        "the gate must refuse before any create-from-remote write"
    );
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Show { .. })),
        "no per-issue show fan-out before the gate"
    );
    assert_eq!(fixture.spy.write_count(), 0);
    Ok(())
}

#[test]
fn a_previewed_targeted_pull_reports_a_create_without_writing(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-5".to_owned()),
        issue("Five\nbody"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[ExternalId::new("ENG-5".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Preview,
    )
    .map_err(|_| "a previewed pull within bounds must not refuse")?;

    assert!(
        author.authored.borrow().is_empty(),
        "preview authors nothing"
    );
    assert_eq!(fixture.spy.write_count(), 0, "preview writes nothing");
    assert_eq!(
        report.discovery,
        DiscoveryStatus::TargetedPull { attempted: 1 }
    );
    let create = report
        .reported
        .iter()
        .find(|item| item.planned.action() == Action::CreateFromRemote)
        .expect("one create-from-remote row");
    assert!(matches!(create.outcome, ItemOutcome::NotApplied));
    Ok(())
}

#[test]
fn a_pull_id_already_bound_in_the_corpus_is_filtered_out(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    // A corpus file already carries ENG-1 (in a cosmetically different
    // spelling), so a pull_id naming it must fold equal and be dropped.
    let bound_path = fixture.dir.path().join("0001.md");
    std::fs::write(
        &bound_path,
        "---\nid: \"0001\"\nexternal_id: \"eng-1\"\n---\n\nBody\n",
    )?;
    let corpus = vec![LocalItem {
        id: "0001".to_owned(),
        path: bound_path,
        external_id: Some(ExternalId::new("eng-1".to_owned())),
    }];
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-1".to_owned()),
        issue("One\nbody"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &corpus,
        &[],
        &[ExternalId::new("ENG-1".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a fully-filtered pull set is a reconcile-only run")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::SkippedTargeted,
        "a pull_id already bound locally leaves nothing to pull"
    );
    assert!(
        author.authored.borrow().is_empty(),
        "no second author for an already-bound id"
    );
    Ok(())
}

#[test]
fn of_two_pull_ids_one_show_failure_reports_one_success(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-1".to_owned()),
        issue("One\nbody"),
    )])
    .failing_show(
        ExternalId::new("ENG-2".to_owned()),
        TrackerError::Retryable {
            detail: "connection reset".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[
            ExternalId::new("ENG-1".to_owned()),
            ExternalId::new("ENG-2".to_owned()),
        ],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a per-id show failure must not abort the batch")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::TargetedPull { attempted: 2 },
        "attempted counts the ids gated in, not the ids applied"
    );
    let applied = report
        .reported
        .iter()
        .filter(|item| {
            item.planned.action() == Action::CreateFromRemote
                && matches!(item.outcome, ItemOutcome::Applied)
        })
        .count();
    let failed = report
        .reported
        .iter()
        .filter(|item| {
            item.planned.action() == Action::CreateFromRemote
                && matches!(item.outcome, ItemOutcome::Failed(_))
        })
        .count();
    assert_eq!((applied, failed), (1, 1), "one success, one failure");
    assert_eq!(
        *author.authored.borrow(),
        vec![ExternalId::new("ENG-1".to_owned())],
        "only the readable id is authored"
    );
    Ok(())
}

#[test]
fn a_mixed_run_writes_the_targeted_union_and_no_non_targeted_item(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let stamp_moved =
        RemoteTimestamp::Reported("2026-07-01T00:00:00Z".to_owned());

    // Item A: remotely modified, local unchanged → decides Pull, writes A.
    let a_external = ExternalId::new("ENG-1".to_owned());
    let a_path = fixture.dir.path().join("0001.md");
    let a_content =
        "---\nstatus: ready\nexternal_id: \"ENG-1\"\n---\n\nBody text\n";
    std::fs::write(&a_path, a_content)?;
    let a_local_hash = work_adapters::sync::digest::local(a_content)?;

    // Item B: non-targeted, present in the corpus only.
    let b_external = ExternalId::new("ENG-2".to_owned());
    let b_path = fixture.dir.path().join("0002.md");
    std::fs::write(
        &b_path,
        "---\nstatus: ready\nexternal_id: \"ENG-2\"\n---\n\nUntouched\n",
    )?;

    fixture.spy.seed(
        BASELINE_PATH,
        &baseline_document(&[format!(
            "\"0001\":{{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\
             \"remote_hash\":\"stale\",\"local_hash\":\"{a_local_hash}\"}}"
        )]),
    );

    let tracker = RecordingTracker::holding(vec![
        (
            a_external.clone(),
            RemoteIssue {
                key: a_external.clone(),
                updated: stamp_moved,
                body: "Title\nRemote body\n".to_owned(),
            },
        ),
        (ExternalId::new("ENG-9".to_owned()), issue("Nine\nbody")),
    ]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let corpus = vec![
        LocalItem {
            id: "0001".to_owned(),
            path: a_path.clone(),
            external_id: Some(a_external),
        },
        LocalItem {
            id: "0002".to_owned(),
            path: b_path.clone(),
            external_id: Some(b_external),
        },
    ];

    let report = run_sync_targeted_pull(
        &ports,
        &corpus,
        std::slice::from_ref(&corpus[0]),
        &[ExternalId::new("ENG-9".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a mixed targeted run within bounds must proceed")?;

    assert_eq!(
        *author.authored.borrow(),
        vec![ExternalId::new("ENG-9".to_owned())],
        "only the remote-only id is created"
    );
    assert!(
        fixture.spy.content(&a_path.display().to_string()).is_some(),
        "the reconciled targeted item A is written"
    );
    assert!(
        fixture.spy.content(&b_path.display().to_string()).is_none(),
        "the non-targeted item B must not be written"
    );
    assert_eq!(
        report.discovery,
        DiscoveryStatus::TargetedPull { attempted: 1 }
    );
    Ok(())
}

#[test]
fn a_discovery_import_and_a_targeted_pull_author_identically(
) -> Result<(), TestError> {
    let via_discovery = {
        let fixture = Fixture::new()?;
        let tracker = RecordingTracker::holding(vec![(
            ExternalId::new("ENG-7".to_owned()),
            issue("Seven\nremote body"),
        )])
        .discovering(
            vec![(
                ExternalId::new("ENG-7".to_owned()),
                RemoteTimestamp::NotReported,
            )],
            true,
        );
        let author = RecordingAuthor::new(fixture.dir.path());
        let ports = Ports {
            tracker: &tracker,
            author: &author,
            spy: &fixture.spy,
        };
        run_sync(
            &ports,
            &[],
            fixture.dir.path(),
            SyncDirection::PullOnly,
            scoped(),
            25,
            25,
            RunMode::Apply,
        )
        .map_err(|_| "the discovery import must proceed")?;
        let authored = author.authored.borrow().clone();
        let path = fixture.dir.path().join("9000.md");
        let file = std::fs::read_to_string(&path)?;
        (authored, file, fixture.baseline())
    };

    let via_pull = {
        let fixture = Fixture::new()?;
        let tracker = RecordingTracker::holding(vec![(
            ExternalId::new("ENG-7".to_owned()),
            issue("Seven\nremote body"),
        )]);
        let author = RecordingAuthor::new(fixture.dir.path());
        let ports = Ports {
            tracker: &tracker,
            author: &author,
            spy: &fixture.spy,
        };
        run_sync_targeted_pull(
            &ports,
            &[],
            &[],
            &[ExternalId::new("ENG-7".to_owned())],
            fixture.dir.path(),
            SyncDirection::Bidirectional,
            25,
            25,
            RunMode::Apply,
        )
        .map_err(|_| "the targeted pull must proceed")?;
        let authored = author.authored.borrow().clone();
        let path = fixture.dir.path().join("9000.md");
        let file = std::fs::read_to_string(&path)?;
        (authored, file, fixture.baseline())
    };

    assert_eq!(via_discovery.0, via_pull.0, "identical id allocation");
    assert_eq!(via_discovery.1, via_pull.1, "identical authored file");
    assert!(via_discovery.2.get("9000").is_some());
    assert_eq!(
        via_discovery.2.get("9000"),
        via_pull.2.get("9000"),
        "identical baseline entry"
    );
    Ok(())
}

#[test]
fn a_re_run_reconciles_the_pulled_id_and_leaves_its_entry(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let external = ExternalId::new("ENG-7".to_owned());
    let tracker = RecordingTracker::holding(vec![(
        external.clone(),
        issue("Seven\nremote body"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());

    run_at(
        &fixture,
        &tracker,
        &author,
        &[],
        &[],
        std::slice::from_ref(&external),
        1_000,
    )
    .map_err(|_| "the initial pull must proceed")?;
    let created = fixture.dir.path().join("9000.md");
    assert!(created.exists(), "the pull authored a local file");

    let corpus = vec![LocalItem {
        id: "9000".to_owned(),
        path: created,
        external_id: Some(external.clone()),
    }];
    let report = run_at(
        &fixture,
        &tracker,
        &author,
        &corpus,
        &corpus,
        std::slice::from_ref(&external),
        2_000,
    )
    .map_err(|_| "the re-run must proceed")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::SkippedTargeted,
        "the now-local id is reconciled, not re-pulled"
    );
    assert_eq!(
        author.authored.borrow().len(),
        1,
        "no duplicate author on the re-run"
    );
    assert_eq!(
        stored_watermark(&fixture, "9000"),
        Some(1_000),
        "a re-run that did nothing for the item leaves its entry"
    );
    Ok(())
}

#[test]
fn a_pull_whose_baseline_write_fails_recovers_on_re_run(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let external = ExternalId::new("ENG-7".to_owned());
    let tracker = RecordingTracker::holding(vec![(
        external.clone(),
        issue("Seven\nremote body"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());

    // Run 1: the file is authored, then the baseline write fails.
    {
        let clock = FixedClock(1_000);
        let status = AlwaysClean;
        let failing = FailingWrite;
        let sync_ports = SyncPorts {
            tracker: &tracker,
            parser: &CommonMarkBody,
            status: &status,
            files: support::sync_files(&failing),
            clock: &clock,
            author: &author,
            recovery_labels: &support::LabelsEveryId,
        };
        let mut store = BaselineStore::new(
            PathBuf::from(BASELINE_PATH),
            &fixture.spy,
            &failing,
        );
        let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
        let request = SyncRequest {
            corpus: &[],
            inventory: &work_adapters::sync::fetch::inventory_of(&[]),
            selection: ItemSelection::Targeted {
                items: &[],
                pull_ids: std::slice::from_ref(&external),
            },
            direction: SyncDirection::Bidirectional,
            strategy: RetrievalStrategy::Bulk,
            resolutions: &resolutions,
            pending_push_orders: &BTreeMap::new(),
            max_pulls: tracker::Ceiling::Bounded(25),
            max_pushes: tracker::Ceiling::Bounded(25),
            mode: RunMode::Apply,
            integrations_root: fixture.dir.path(),
            integration: "jira",
            promote: true,
            scope: SearchScope::default(),
        };
        let report = run(&sync_ports, &mut store, &request).map_err(|_| {
            "the run yields a report; the per-item create fails"
        })?;
        let create = report
            .reported
            .iter()
            .find(|item| item.planned.action() == Action::CreateFromRemote)
            .expect("a create-from-remote row");
        assert!(
            matches!(create.outcome, ItemOutcome::Failed(_)),
            "a failed baseline write fails the create"
        );
    }
    let created = fixture.dir.path().join("9000.md");
    assert!(
        created.exists(),
        "the file was authored before the baseline write failed"
    );

    // Run 2: the authored file is now in the corpus, so the pull_id folds equal
    // and no duplicate is created.
    let corpus = vec![LocalItem {
        id: "9000".to_owned(),
        path: created,
        external_id: Some(external.clone()),
    }];
    let report = run_at(
        &fixture,
        &tracker,
        &author,
        &corpus,
        &corpus,
        std::slice::from_ref(&external),
        2_000,
    )
    .map_err(|_| "the recovery re-run must proceed")?;

    assert_eq!(report.discovery, DiscoveryStatus::SkippedTargeted);
    assert_eq!(
        author.authored.borrow().len(),
        1,
        "the id is authored once across both runs — no duplicate pull"
    );
    Ok(())
}

// --- Gap B: unsynced-local create -------------------------------------------

#[test]
fn an_unsynced_item_issues_exactly_one_create_and_links_it(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        std::slice::from_ref(&item),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "one create-from-local must proceed")?;

    let creates = tracker
        .calls()
        .iter()
        .filter(|call| matches!(call, Call::Create { .. }))
        .count();
    assert_eq!(creates, 1, "exactly one remote create");
    let linked = author.linked.borrow();
    assert_eq!(linked.len(), 1);
    assert_eq!(linked[0].1, ExternalId::new("REC-1".to_owned()));
    assert!(report.reported.iter().any(|item| {
        item.planned.action() == Action::CreateFromLocal
            && matches!(item.outcome, ItemOutcome::Applied)
    }));
    assert_recipe_one_entry(
        fixture.baseline().get("0001"),
        &PlainDialect,
        &std::fs::read_to_string(&item.path)?,
        Some("Draft one\n\nBody"),
    );
    Ok(())
}

#[test]
fn a_created_title_the_frontmatter_escapes_reaches_the_tracker_as_written(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", r#"Say \"hi\" to C:\\temp"#)?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    run_sync(
        &ports,
        std::slice::from_ref(&item),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "one create-from-local must proceed")?;

    let created: Vec<String> = tracker
        .calls()
        .into_iter()
        .filter_map(|call| match call {
            Call::Create { title, .. } => Some(title),
            _ => None,
        })
        .collect();
    assert_eq!(created, [r#"Say "hi" to C:\temp"#]);
    Ok(())
}

#[test]
fn unpromoted_drafts_are_never_created_from_local() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("draft-k7mq3x", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync(
        &ports,
        std::slice::from_ref(&draft),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a run over a draft must not refuse")?;

    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Create { .. })),
        "a draft is promoted, never created from local"
    );
    assert!(author.linked.borrow().is_empty());
    assert!(!report
        .reported
        .iter()
        .any(|item| item.planned.action() == Action::CreateFromLocal));
    Ok(())
}

#[test]
fn create_from_local_writes_the_marker_before_the_create(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    // The marker path the engine will use, so the fake create can observe it.
    let marker_path = work_adapters::sync::pending_push::path(
        fixture.dir.path(),
        "jira",
        "0001",
    );
    let observed = std::rc::Rc::new(RefCell::new(false));
    let tracker = MarkerObservingTracker {
        marker_path,
        marker_present_at_create: std::rc::Rc::clone(&observed),
        calls: RefCell::new(Vec::new()),
    };
    let author = RecordingAuthor::new(fixture.dir.path());
    // The marker writer must be a real store so the fake create can stat it.
    let real = RealWrite;
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker: &tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&real),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let baseline_path = fixture.dir.path().join("last-sync.json");
    std::fs::write(&baseline_path, baseline_document(&[]))?;
    let reader = RealFs;
    let mut store = BaselineStore::new(baseline_path, &reader, &real);
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus: std::slice::from_ref(&item),
        inventory: &work_adapters::sync::fetch::inventory_of(
            std::slice::from_ref(&item),
        ),
        selection: ItemSelection::All,
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: RunMode::Apply,
        integrations_root: fixture.dir.path(),
        integration: "jira",
        promote: true,
        scope: SearchScope::default(),
    };
    let _ = run(&sync_ports, &mut store, &request);

    assert!(
        *observed.borrow(),
        "the pending-push marker must exist on disk when create is called"
    );
    Ok(())
}

#[test]
fn a_seeded_created_marker_reuses_the_id_without_a_second_create(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    // Seed a Created marker matching the request fingerprint. The engine
    // derives (title, body, kind) from the draft's own frontmatter and split
    // body, so the digest must be computed from exactly that.
    let content = std::fs::read_to_string(&item.path)?;
    let (_, body) =
        work_adapters::sync::digest::split_frontmatter_and_body(&content)?;
    let work_adapters::create_request_fields::CreateRequestFields {
        title,
        kind,
    } = work_adapters::create_request_fields::read(&content)?;
    let digest =
        work_adapters::sync::pending_push::request_digest(&title, &body, &kind);
    let marker = work::sync::PendingPush::Created {
        request: work::sync::RequestFingerprint {
            title: "Draft one".to_owned(),
            digest,
            attempted_at: 1,
            failure: None,
        },
        external_id: ExternalId::new("ENG-42".to_owned()),
    };
    let marker_path = work_adapters::sync::pending_push::path(
        fixture.dir.path(),
        "jira",
        "0001",
    );
    std::fs::create_dir_all(marker_path.parent().unwrap())?;
    std::fs::write(
        &marker_path,
        work_adapters::sync::pending_push::render(&marker),
    )?;

    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-42".to_owned()),
        issue("Draft one\nBody"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let _ = run_sync(
        &ports,
        std::slice::from_ref(&item),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "reuse path must proceed")?;

    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Create { .. })),
        "a Created marker must be reused, not re-created"
    );
    let linked = author.linked.borrow();
    assert_eq!(linked.len(), 1);
    assert_eq!(linked[0].1, ExternalId::new("ENG-42".to_owned()));
    Ok(())
}

#[test]
fn create_from_local_counts_against_max_pushes() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let error = run_sync(
        &ports,
        std::slice::from_ref(&item),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        0,
        RunMode::Apply,
    )
    .err()
    .expect("a --max-pushes 0 run must refuse the create-from-local");

    match error {
        RunError::Refused {
            pushes,
            new_remote_issues,
            ..
        } => {
            assert_eq!(pushes, 1);
            assert_eq!(new_remote_issues, 1);
        }
        other => panic!("expected Refused, got {other:?}"),
    }
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Create { .. })),
        "a refused run creates no remote issue"
    );
    Ok(())
}

#[test]
fn a_targeted_create_from_local_still_sees_a_non_targeted_double_bind(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("0002", "Draft B")?;

    // A non-targeted file already carries the id the marker would reuse.
    let a_path = fixture.dir.path().join("0001.md");
    std::fs::write(
        &a_path,
        "---\nid: \"0001\"\nexternal_id: \"ENG-42\"\n---\n\nBody\n",
    )?;
    let non_targeted = LocalItem {
        id: "0001".to_owned(),
        path: a_path,
        external_id: Some(ExternalId::new("ENG-42".to_owned())),
    };

    let content = std::fs::read_to_string(&draft.path)?;
    let (_, body) =
        work_adapters::sync::digest::split_frontmatter_and_body(&content)?;
    let work_adapters::create_request_fields::CreateRequestFields {
        title,
        kind,
    } = work_adapters::create_request_fields::read(&content)?;
    let digest =
        work_adapters::sync::pending_push::request_digest(&title, &body, &kind);
    let marker = work::sync::PendingPush::Created {
        request: work::sync::RequestFingerprint {
            title: "Draft B".to_owned(),
            digest,
            attempted_at: 1,
            failure: None,
        },
        external_id: ExternalId::new("ENG-42".to_owned()),
    };
    let marker_path = work_adapters::sync::pending_push::path(
        fixture.dir.path(),
        "jira",
        "0002",
    );
    std::fs::create_dir_all(marker_path.parent().unwrap())?;
    std::fs::write(
        &marker_path,
        work_adapters::sync::pending_push::render(&marker),
    )?;

    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-42".to_owned()),
        issue("Draft B\nBody"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let corpus = vec![non_targeted, draft];
    let report = run_sync_targeted(
        &ports,
        &corpus,
        std::slice::from_ref(&corpus[1]),
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        SearchScope::default(),
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a refused double-bind is not a bound breach")?;

    assert!(
        author.linked.borrow().is_empty(),
        "the guard must see the non-targeted file's id through the full \
         corpus and refuse binding a second file to it"
    );
    let create = report
        .reported
        .iter()
        .find(|item| {
            item.planned.id() == "0002"
                && item.planned.action() == Action::CreateFromLocal
        })
        .expect("the targeted draft's create-from-local is reported");
    assert!(
        matches!(create.outcome, ItemOutcome::Failed(_)),
        "a refused double-bind reports the create as failed"
    );
    Ok(())
}

/// A create-from-local run whose markers and baseline live on disk, so a test
/// can assert which marker the run leaves behind.
fn run_create_from_local_on_disk(
    fixture: &Fixture,
    item: &LocalItem,
    tracker: &RecordingTracker,
) -> RunReport {
    let author = RecordingAuthor::new(fixture.dir.path());
    let real = RealWrite;
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&real),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let baseline_path = fixture.dir.path().join("last-sync.json");
    std::fs::write(&baseline_path, baseline_document(&[]))
        .expect("seed the baseline");
    let reader = RealFs;
    let mut store = BaselineStore::new(baseline_path, &reader, &real);
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus: std::slice::from_ref(item),
        inventory: &work_adapters::sync::fetch::inventory_of(
            std::slice::from_ref(item),
        ),
        selection: ItemSelection::All,
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: RunMode::Apply,
        integrations_root: fixture.dir.path(),
        integration: "jira",
        promote: true,
        scope: SearchScope::default(),
    };
    run(&sync_ports, &mut store, &request).expect("the run proceeds")
}

fn create_from_local_failure(
    report: &RunReport,
) -> &work_adapters::sync::apply::ApplyError {
    report
        .reported
        .iter()
        .find_map(|item| match &item.outcome {
            ItemOutcome::Failed(error)
                if item.planned.action() == Action::CreateFromLocal =>
            {
                Some(error)
            }
            _ => None,
        })
        .expect("the create-from-local failed")
}

#[test]
fn an_unreachable_tracker_leaves_no_marker_for_a_local_create(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new()).failing_create(
        TrackerError::Retryable {
            detail: "jira create: could not connect".to_owned(),
        },
    );

    let report = run_create_from_local_on_disk(&fixture, &item, &tracker);

    let marker_path = work_adapters::sync::pending_push::path(
        fixture.dir.path(),
        "jira",
        "0001",
    );
    assert!(
        !marker_path.exists(),
        "no issue exists, so no marker remains"
    );
    assert_eq!(
        create_from_local_failure(&report).class(),
        work_adapters::sync::apply::FailureClass::Retryable
    );
    Ok(())
}

#[test]
fn a_rejected_create_leaves_no_marker_and_reports_its_cause(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new()).failing_create(
        TrackerError::Rejected {
            detail: "jira create: the body has a table".to_owned(),
        },
    );

    let report = run_create_from_local_on_disk(&fixture, &item, &tracker);

    let marker_path = work_adapters::sync::pending_push::path(
        fixture.dir.path(),
        "jira",
        "0001",
    );
    assert!(
        !marker_path.exists(),
        "no issue exists, so no marker remains"
    );
    let failure = create_from_local_failure(&report);
    assert_eq!(
        failure.class(),
        work_adapters::sync::apply::FailureClass::Rejected
    );
    assert!(
        failure.to_string().contains("the body has a table"),
        "{failure}"
    );
    Ok(())
}

/// A create-from-local run whose work items and integration state go
/// through separate stores, the baseline seeded in `integration_state`.
fn run_create_from_local_over(
    fixture: &Fixture,
    item: &LocalItem,
    tracker: &RecordingTracker,
    work_items: &Spy,
    integration_state: &Spy,
) -> RunReport {
    run_create_from_local_with(
        fixture,
        item,
        tracker,
        (work_items, integration_state),
        AuthorFault::None,
    )
}

fn run_create_from_local_with(
    fixture: &Fixture,
    item: &LocalItem,
    tracker: &RecordingTracker,
    stores: (&Spy, &Spy),
    fault: AuthorFault,
) -> RunReport {
    run_create_from_local_in(
        fixture,
        std::slice::from_ref(item),
        &work_adapters::sync::fetch::inventory_of(std::slice::from_ref(item)),
        tracker,
        stores,
        fault,
    )
}

fn run_create_from_local_in(
    fixture: &Fixture,
    corpus: &[LocalItem],
    inventory: &work::inventory::CorpusInventory,
    tracker: &RecordingTracker,
    (work_items, integration_state): (&Spy, &Spy),
    fault: AuthorFault,
) -> RunReport {
    let author = RecordingAuthor::faulty(fixture.dir.path(), fault);
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: SyncFiles {
            work_items,
            integration_state,
            ..support::sync_files(integration_state)
        },
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    integration_state.seed(BASELINE_PATH, &baseline_document(&[]));
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        integration_state,
        integration_state,
    );
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let request = SyncRequest {
        corpus,
        inventory,
        selection: ItemSelection::All,
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: RunMode::Apply,
        integrations_root: fixture.dir.path(),
        integration: "jira",
        promote: true,
        scope: SearchScope::default(),
    };
    run(&sync_ports, &mut store, &request).expect("the run proceeds")
}

fn marker_of(fixture: &Fixture, id: &str) -> PathBuf {
    work_adapters::sync::pending_push::path(fixture.dir.path(), "jira", id)
}

#[test]
fn markers_write_and_clear_through_the_integration_state_store(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let (work_items, integration_state) = (Spy::default(), Spy::default());

    let report = run_create_from_local_over(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        &work_items,
        &integration_state,
    );

    assert!(matches!(
        create_from_local_outcome(&report),
        ItemOutcome::Applied
    ));
    let marker = marker_of(&fixture, "0001");
    assert!(integration_state.writes.borrow().contains(&marker));
    assert_eq!(*integration_state.removals.borrow(), vec![marker]);
    assert!(work_items.writes.borrow().is_empty());
    assert!(work_items.removals.borrow().is_empty());
    Ok(())
}

#[test]
fn an_unremovable_marker_after_a_refused_create_fails_the_item(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let (work_items, integration_state) = (Spy::default(), Spy::default());
    integration_state.refuse_removals();
    let tracker = RecordingTracker::holding(Vec::new()).failing_create(
        TrackerError::Retryable {
            detail: "jira create: could not connect".to_owned(),
        },
    );

    let report = run_create_from_local_over(
        &fixture,
        &item,
        &tracker,
        &work_items,
        &integration_state,
    );

    let ApplyError::Io {
        operation, detail, ..
    } = create_from_local_failure(&report)
    else {
        panic!("an unremovable marker is a local failure");
    };
    assert_eq!(*operation, SyncOperation::MarkerWrite);
    assert_eq!(
        create_from_local_failure(&report).class(),
        FailureClass::Terminal
    );
    let marker = marker_of(&fixture, "0001");
    assert!(
        detail.starts_with(&format!(
            "could not clear marker {}: ",
            marker.display()
        )),
        "{detail}"
    );
    assert!(detail.contains("injected removal refusal"), "{detail}");
    Ok(())
}

#[test]
fn a_leftover_marker_after_a_link_is_a_warning() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let (work_items, integration_state) = (Spy::default(), Spy::default());
    integration_state.refuse_removals();

    let report = run_create_from_local_over(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        &work_items,
        &integration_state,
    );

    assert!(matches!(
        create_from_local_outcome(&report),
        ItemOutcome::Applied
    ));
    let created = report
        .reported
        .iter()
        .find(|reported| reported.planned.action() == Action::CreateFromLocal)
        .expect("the create-from-local is reported");
    let leftover = created
        .leftover_marker
        .as_ref()
        .expect("the marker that could not be cleared is reported");
    assert_eq!(leftover.path, marker_of(&fixture, "0001"));
    assert!(
        leftover.reason.contains("injected removal refusal"),
        "{}",
        leftover.reason
    );
    Ok(())
}

#[test]
fn an_unsafe_id_writes_no_marker() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("0001", "Draft one")?;
    let item = LocalItem {
        id: "../last-sync".to_owned(),
        ..draft
    };
    let (work_items, integration_state) = (Spy::default(), Spy::default());
    let tracker = RecordingTracker::holding(Vec::new());

    let report = run_create_from_local_over(
        &fixture,
        &item,
        &tracker,
        &work_items,
        &integration_state,
    );

    let ApplyError::Io {
        operation, detail, ..
    } = create_from_local_failure(&report)
    else {
        panic!("an unsafe id is a local failure");
    };
    assert_eq!(*operation, SyncOperation::MarkerWrite);
    assert_eq!(detail, "id cannot name a pending-push marker");
    assert!(integration_state.writes.borrow().is_empty());
    assert!(work_items.writes.borrow().is_empty());
    assert!(tracker
        .calls()
        .iter()
        .all(|call| !matches!(call, Call::Create { .. })));
    Ok(())
}

fn create_from_local_outcome(report: &RunReport) -> &ItemOutcome {
    &report
        .reported
        .iter()
        .find(|item| item.planned.action() == Action::CreateFromLocal)
        .expect("the create-from-local is reported")
        .outcome
}

// --- Small real-fs doubles for the marker-ordering test ---------------------

/// A writer that fails every write, so a create can author its file (through
/// the author's own `std::fs` write) and then fail at the baseline write.
struct FailingWrite;

impl AtomicWrite for FailingWrite {
    fn write(&self, path: &Path, _bytes: &[u8]) -> Result<(), StoreError> {
        Err(StoreError::Io {
            path: path.display().to_string(),
            detail: "injected write failure".to_owned(),
        })
    }
}

impl FileRemove for FailingWrite {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        match std::fs::remove_file(path) {
            Err(error) if error.kind() != std::io::ErrorKind::NotFound => {
                Err(StoreError::Io {
                    path: path.display().to_string(),
                    detail: error.to_string(),
                })
            }
            _ => Ok(()),
        }
    }
}

struct RealWrite;

impl AtomicWrite for RealWrite {
    fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), StoreError> {
        if let Some(parent) = path.parent() {
            std::fs::create_dir_all(parent).map_err(|error| {
                StoreError::Io {
                    path: parent.display().to_string(),
                    detail: error.to_string(),
                }
            })?;
        }
        std::fs::write(path, bytes).map_err(|error| StoreError::Io {
            path: path.display().to_string(),
            detail: error.to_string(),
        })
    }
}

impl FileRemove for RealWrite {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        match std::fs::remove_file(path) {
            Err(error) if error.kind() != std::io::ErrorKind::NotFound => {
                Err(StoreError::Io {
                    path: path.display().to_string(),
                    detail: error.to_string(),
                })
            }
            _ => Ok(()),
        }
    }
}

/// A tracker whose `create` records whether the pending-push marker is present
/// on disk at the moment it is called.
struct MarkerObservingTracker {
    marker_path: PathBuf,
    marker_present_at_create: std::rc::Rc<RefCell<bool>>,
    calls: RefCell<Vec<Call>>,
}

impl tracker::BodyDialect for MarkerObservingTracker {
    fn is_wire_document(&self, _body: &str) -> bool {
        false
    }
}

impl tracker::RemoteTracker for MarkerObservingTracker {
    fn create(
        &self,
        title: &str,
        body: &str,
        kind: &str,
    ) -> Result<ExternalId, TrackerError> {
        *self.marker_present_at_create.borrow_mut() = self.marker_path.exists();
        self.calls.borrow_mut().push(Call::Create {
            title: title.to_owned(),
            body: body.to_owned(),
            kind: kind.to_owned(),
        });
        Ok(ExternalId::new("ENG-1".to_owned()))
    }

    fn update(
        &self,
        _id: &ExternalId,
        _title: Option<&str>,
        _body: &str,
    ) -> Result<(), TrackerError> {
        Ok(())
    }

    fn retitle(
        &self,
        _id: &ExternalId,
        _title: &str,
    ) -> Result<(), TrackerError> {
        Ok(())
    }

    fn show(&self, _id: &ExternalId) -> Result<RemoteIssue, TrackerError> {
        Ok(issue("Draft one\nBody"))
    }

    fn locate(
        &self,
        id: &ExternalId,
    ) -> Result<tracker::Located, TrackerError> {
        self.show(id).map(tracker::Located::Found)
    }

    fn fetch_all(
        &self,
        _ids: &[ExternalId],
    ) -> Result<tracker::FetchOutcome, TrackerError> {
        Ok(tracker::FetchOutcome {
            found: Vec::new(),
            absent: Vec::new(),
            indeterminate: Vec::new(),
            completeness: tracker::Completeness::Complete,
        })
    }

    fn search(
        &self,
        _scope: &SearchScope,
    ) -> Result<tracker::Discovery, TrackerError> {
        Ok(tracker::Discovery {
            found: Vec::new(),
            completeness: tracker::Completeness::Complete,
        })
    }

    fn resolve_scope(
        &self,
        scope: &SearchScope,
    ) -> Result<SearchScope, tracker::ScopeError> {
        Ok(scope.clone())
    }

    fn enumerate_visible_entities(
        &self,
    ) -> Result<Vec<tracker::VisibleEntity>, tracker::TrackerError> {
        Ok(Vec::new())
    }

    fn preview_create(
        &self,
        _kind: &str,
    ) -> Result<tracker::CreatePreview, TrackerError> {
        Ok(tracker::CreatePreview {
            project: tracker::FieldResolution::Unset,
            issue_type: tracker::FieldResolution::Unset,
        })
    }

    fn validate_update(
        &self,
        _id: &ExternalId,
        _title: Option<&str>,
        _body: Option<&str>,
    ) -> tracker::ValidationOutcome {
        tracker::ValidationOutcome::Valid
    }
}

fn io_failure_of(error: &ApplyError) -> (SyncOperation, &str) {
    match error {
        ApplyError::Io {
            operation, detail, ..
        } => (*operation, detail.as_str()),
        other => panic!("expected an Io failure, got {other:?}"),
    }
}

fn local_create_failing(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    integration_state: &Spy,
    fault: AuthorFault,
) -> (ApplyError, FailureClass) {
    let item = fixture
        .unsynced_item("0001", "Draft one")
        .expect("the draft is written");
    let report = run_create_from_local_with(
        fixture,
        &item,
        tracker,
        (&Spy::default(), integration_state),
        fault,
    );
    let ItemOutcome::Failed(error) = report
        .reported
        .into_iter()
        .find(|reported| reported.planned.action() == Action::CreateFromLocal)
        .expect("the create-from-local is reported")
        .outcome
    else {
        panic!("the create-from-local failed");
    };
    let class = error.class();
    (error, class)
}

#[test]
fn a_failed_attempted_marker_write_is_retryable() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let state = Spy::default();
    state.fail_nth_write_to(&marker_of(&fixture, "0001"), 1);
    let tracker = RecordingTracker::holding(Vec::new());

    let (error, class) =
        local_create_failing(&fixture, &tracker, &state, AuthorFault::None);

    assert_eq!(class, FailureClass::Retryable);
    let (operation, detail) = io_failure_of(&error);
    assert_eq!(operation, SyncOperation::MarkerWrite);
    assert!(
        detail.contains(&marker_of(&fixture, "0001").display().to_string()),
        "{detail}"
    );
    assert!(tracker
        .calls()
        .iter()
        .all(|call| !matches!(call, Call::Create { .. })));
    Ok(())
}

#[test]
fn an_attempted_marker_written_but_not_durable_is_terminal(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let state = Spy::default();
    state.publish_without_durability_to(&marker_of(&fixture, "0001"));

    let (error, class) = local_create_failing(
        &fixture,
        &RecordingTracker::holding(Vec::new()),
        &state,
        AuthorFault::None,
    );

    assert_eq!(class, FailureClass::Terminal);
    assert_eq!(io_failure_of(&error).0, SyncOperation::MarkerWrite);
    Ok(())
}

#[test]
fn a_failed_created_marker_write_names_the_created_key_and_is_terminal(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let state = Spy::default();
    state.fail_nth_write_to(&marker_of(&fixture, "0001"), 2);

    let (error, class) = local_create_failing(
        &fixture,
        &RecordingTracker::holding(Vec::new()),
        &state,
        AuthorFault::None,
    );

    assert_eq!(class, FailureClass::Terminal);
    let (operation, detail) = io_failure_of(&error);
    assert_eq!(operation, SyncOperation::MarkerWrite);
    assert!(detail.starts_with("created "), "{detail}");
    Ok(())
}

#[test]
fn a_failed_marker_write_after_a_terminal_create_is_terminal(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let state = Spy::default();
    state.fail_nth_write_to(&marker_of(&fixture, "0001"), 2);
    let tracker = RecordingTracker::holding(Vec::new()).failing_create(
        TrackerError::Terminal {
            detail: "timed out after sending".to_owned(),
        },
    );

    let (error, class) =
        local_create_failing(&fixture, &tracker, &state, AuthorFault::None);

    assert_eq!(class, FailureClass::Terminal);
    assert_eq!(io_failure_of(&error).0, SyncOperation::MarkerWrite);
    Ok(())
}

#[test]
fn a_failed_link_after_a_create_names_the_key_and_marker_and_is_terminal(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;

    let (error, class) = local_create_failing(
        &fixture,
        &RecordingTracker::holding(Vec::new()),
        &Spy::default(),
        AuthorFault::LinkFails,
    );

    assert_eq!(class, FailureClass::Terminal);
    let (operation, detail) = io_failure_of(&error);
    assert_eq!(operation, SyncOperation::LinkExternalId);
    assert!(detail.starts_with("created "), "{detail}");
    assert!(detail.contains("injected link failure"), "{detail}");
    assert!(
        detail.ends_with(&format!(
            "(marker {})",
            marker_of(&fixture, "0001").display()
        )),
        "{detail}"
    );
    Ok(())
}

#[test]
fn each_failure_after_a_link_reads_created_then_after_link(
) -> Result<(), TestError> {
    let unreadable = Fixture::new()?;
    let (error, class) = local_create_failing(
        &unreadable,
        &RecordingTracker::holding(Vec::new()),
        &Spy::default(),
        AuthorFault::LinkWritesInvalidUtf8,
    );
    assert_eq!(class, FailureClass::Terminal);
    let (operation, detail) = io_failure_of(&error);
    assert_eq!(operation, SyncOperation::ReadLocal);
    assert!(detail.starts_with("created "), "{detail}");
    assert!(detail.contains("; after link: "), "{detail}");

    let unrecorded = Fixture::new()?;
    let state = Spy::default();
    state.fail_nth_write_to(Path::new("/baseline/last-sync/0001.json"), 1);
    let (error, class) = local_create_failing(
        &unrecorded,
        &RecordingTracker::holding(Vec::new()),
        &state,
        AuthorFault::None,
    );
    assert_eq!(class, FailureClass::Terminal);
    let (operation, detail) = io_failure_of(&error);
    assert_eq!(operation, SyncOperation::BaselineSet);
    assert!(detail.contains("; after link: "), "{detail}");
    assert!(
        detail.ends_with(&format!(
            "(marker {})",
            marker_of(&unrecorded, "0001").display()
        )),
        "{detail}"
    );
    Ok(())
}

fn seed_created_marker(fixture: &Fixture, item: &LocalItem, key: &str) {
    let content =
        std::fs::read_to_string(&item.path).expect("the draft is readable");
    let (_, body) =
        work_adapters::sync::digest::split_frontmatter_and_body(&content)
            .expect("the draft splits");
    let fields = work_adapters::create_request_fields::read(&content)
        .expect("the draft has create fields");
    let marker = work::sync::PendingPush::Created {
        request: work::sync::RequestFingerprint {
            title: fields.title.clone(),
            digest: work_adapters::sync::pending_push::request_digest(
                &fields.title,
                &body,
                &fields.kind,
            ),
            attempted_at: 1,
            failure: None,
        },
        external_id: ExternalId::new(key.to_owned()),
    };
    let path = marker_of(fixture, &item.id);
    std::fs::create_dir_all(path.parent().expect("a marker directory"))
        .expect("the marker directory is created");
    std::fs::write(&path, work_adapters::sync::pending_push::render(&marker))
        .expect("the marker is seeded");
}

#[test]
fn a_failed_link_of_a_reused_id_is_retryable_and_names_the_marker(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-42");
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-42".to_owned()),
        issue("Draft one\nBody"),
    )]);

    let report = run_create_from_local_with(
        &fixture,
        &item,
        &tracker,
        (&Spy::default(), &Spy::default()),
        AuthorFault::LinkFails,
    );

    let error = create_from_local_failure(&report);
    assert_eq!(error.class(), FailureClass::Retryable);
    let (operation, detail) = io_failure_of(error);
    assert_eq!(operation, SyncOperation::LinkExternalId);
    assert!(!detail.starts_with("created "), "{detail}");
    assert!(
        detail.contains(&marker_of(&fixture, "0001").display().to_string()),
        "{detail}"
    );
    Ok(())
}

fn create_from_remote_failure(
    fault: AuthorFault,
    baseline_fails: bool,
) -> Result<ApplyError, TestError> {
    let fixture = Fixture::new()?;
    if baseline_fails {
        fixture
            .spy
            .fail_nth_write_to(Path::new("/baseline/last-sync/9000.json"), 1);
    }
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-9".to_owned()),
        issue("Nine\nbody"),
    )]);
    let author = RecordingAuthor::faulty(fixture.dir.path(), fault);
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };
    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[ExternalId::new("ENG-9".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "the run proceeds")?;
    report
        .reported
        .into_iter()
        .find_map(|item| match item.outcome {
            ItemOutcome::Failed(error) => Some(error),
            _ => None,
        })
        .ok_or_else(|| "the create-from-remote failed".into())
}

#[test]
fn a_failed_authoring_after_a_show_is_retryable() -> Result<(), TestError> {
    let error = create_from_remote_failure(AuthorFault::AuthorFails, false)?;

    assert_eq!(error.class(), FailureClass::Retryable);
    assert_eq!(io_failure_of(&error).0, SyncOperation::AuthorLocal);
    Ok(())
}

#[test]
fn each_failure_after_authoring_is_terminal_and_after_author(
) -> Result<(), TestError> {
    for (fault, baseline_fails, operation) in [
        (
            AuthorFault::AuthorsInvalidUtf8,
            false,
            SyncOperation::ReadLocal,
        ),
        (AuthorFault::None, true, SyncOperation::BaselineSet),
    ] {
        let error = create_from_remote_failure(fault, baseline_fails)?;

        assert_eq!(error.class(), FailureClass::Terminal);
        let (failed, detail) = io_failure_of(&error);
        assert_eq!(failed, operation);
        assert!(detail.starts_with("after author: "), "{detail}");
    }
    Ok(())
}

#[test]
fn a_failed_show_before_authoring_keeps_the_trackers_class(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new()).failing_show(
        ExternalId::new("ENG-9".to_owned()),
        TrackerError::Retryable {
            detail: "connection reset".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker: &tracker,
        author: &author,
        spy: &fixture.spy,
    };

    let report = run_sync_targeted_pull(
        &ports,
        &[],
        &[],
        &[ExternalId::new("ENG-9".to_owned())],
        fixture.dir.path(),
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "the run proceeds")?;

    let failed = report
        .reported
        .iter()
        .find_map(|item| match &item.outcome {
            ItemOutcome::Failed(error) => Some(error),
            _ => None,
        })
        .expect("the import failed");
    assert_eq!(failed.class(), FailureClass::Retryable);
    assert!(matches!(
        failed,
        ApplyError::Tracker {
            operation: SyncOperation::Show,
            ..
        }
    ));
    Ok(())
}

#[test]
fn a_local_create_whose_file_went_missing_is_retryable() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    std::fs::remove_file(&item.path)?;
    let tracker = RecordingTracker::holding(Vec::new());

    let report = run_create_from_local_over(
        &fixture,
        &item,
        &tracker,
        &Spy::default(),
        &Spy::default(),
    );

    let error = create_from_local_failure(&report);
    assert_eq!(error.class(), FailureClass::Retryable);
    assert_eq!(io_failure_of(error).0, SyncOperation::ReadLocal);
    assert!(tracker
        .calls()
        .iter()
        .all(|call| !matches!(call, Call::Create { .. })));
    Ok(())
}

fn seed_marker(fixture: &Fixture, id: &str, content: &str) {
    let path = marker_of(fixture, id);
    std::fs::create_dir_all(path.parent().expect("a marker directory"))
        .expect("the marker directory is created");
    std::fs::write(&path, content).expect("the marker is seeded");
}

fn attempted_marker() -> String {
    work_adapters::sync::pending_push::render(
        &work::sync::PendingPush::Attempted {
            request: work::sync::RequestFingerprint {
                title: "Draft one".to_owned(),
                digest: "an earlier digest".to_owned(),
                attempted_at: 1_600_000_000,
                failure: Some("timed out".to_owned()),
            },
        },
    )
}

fn mismatched_created_marker() -> String {
    work_adapters::sync::pending_push::render(
        &work::sync::PendingPush::Created {
            request: work::sync::RequestFingerprint {
                title: "Draft one".to_owned(),
                digest: "a different request".to_owned(),
                attempted_at: 1_600_000_000,
                failure: None,
            },
            external_id: ExternalId::new("ENG-42".to_owned()),
        },
    )
}

#[test]
fn each_pending_push_refusal_is_terminal_and_names_its_reason(
) -> Result<(), TestError> {
    for (token, seed, carried_by_another, state) in [
        (
            "marker-unreadable",
            Some("{ not a marker".to_owned()),
            false,
            "could not be read or parsed",
        ),
        (
            "prior-attempt-unknown",
            Some(attempted_marker()),
            false,
            "unknown outcome",
        ),
        (
            "fingerprint-mismatch",
            Some(mismatched_created_marker()),
            false,
            "ENG-42",
        ),
        (
            "already-written",
            None,
            true,
            "already carried by work item 0002",
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        match seed {
            Some(content) => seed_marker(&fixture, "0001", &content),
            None => seed_created_marker(&fixture, &item, "ENG-42"),
        }
        let mut corpus = vec![item];
        if carried_by_another {
            corpus.push(LocalItem {
                id: "0002".to_owned(),
                path: fixture.dir.path().join("0002.md"),
                external_id: Some(ExternalId::new("ENG-42".to_owned())),
            });
        }
        let tracker = RecordingTracker::holding(Vec::new());

        let report = run_create_from_local_in(
            &fixture,
            &corpus,
            &work_adapters::sync::fetch::inventory_of(&corpus),
            &tracker,
            (&Spy::default(), &Spy::default()),
            AuthorFault::None,
        );

        let error = create_from_local_failure(&report);
        assert!(
            matches!(error, ApplyError::PendingPushRefused { .. }),
            "{token}: {error:?}"
        );
        assert_eq!(error.class(), FailureClass::Terminal, "{token}");
        let shown = error.to_string();
        assert!(
            shown.starts_with(&format!(
                "0001: create failed: pending push refused ({token}): "
            )),
            "{shown}"
        );
        assert!(shown.contains(state), "{token}: {shown}");
        assert!(
            shown.contains(&format!(
                "(marker {})",
                marker_of(&fixture, "0001").display()
            )),
            "{shown}"
        );
        assert!(!shown.contains("remove"), "{shown}");
        assert!(tracker
            .calls()
            .iter()
            .all(|call| !matches!(call, Call::Create { .. })));
    }
    Ok(())
}

#[test]
fn a_local_create_over_wrong_content_is_unparseable_at_the_step_that_saw_it(
) -> Result<(), TestError> {
    for (content, operation) in [
        (&[0xff, 0xfe, b'\n'][..], SyncOperation::ReadLocal),
        (
            &b"---\nid: \"0001\"\ntitle: Draft\n"[..],
            SyncOperation::ParseLocal,
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        std::fs::write(&item.path, content)?;

        let report = run_create_from_local_over(
            &fixture,
            &item,
            &RecordingTracker::holding(Vec::new()),
            &Spy::default(),
            &Spy::default(),
        );

        let error = create_from_local_failure(&report);
        assert_eq!(error.class(), FailureClass::Unparseable, "{error}");
        assert_eq!(error.operation(), operation, "{error}");
    }
    Ok(())
}

#[test]
fn reuse_id_is_deferred_while_the_corpus_is_incomplete() -> Result<(), TestError>
{
    for (reason, class) in [
        (
            work::inventory::UnidentifiedReason::Malformed(
                work::inventory::MalformedCause::UnclosedFence,
            ),
            FailureClass::Unparseable,
        ),
        (
            work::inventory::UnidentifiedReason::Unreadable(
                "Permission denied".to_owned(),
            ),
            FailureClass::Retryable,
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        seed_created_marker(&fixture, &item, "ENG-42");
        let mut inventory = work_adapters::sync::fetch::inventory_of(
            std::slice::from_ref(&item),
        );
        inventory.unidentified.push(work::inventory::Unidentified {
            path: fixture.dir.path().join("0002-broken.md"),
            reason,
        });
        let author_spy = Spy::default();

        let report = run_create_from_local_in(
            &fixture,
            std::slice::from_ref(&item),
            &inventory,
            &RecordingTracker::holding(Vec::new()),
            (&author_spy, &Spy::default()),
            AuthorFault::None,
        );

        let error = create_from_local_failure(&report);
        assert!(
            matches!(error, ApplyError::CorpusIncomplete { .. }),
            "{error:?}"
        );
        assert_eq!(error.class(), class);
        assert_eq!(error.operation(), SyncOperation::LinkExternalId);
        assert!(error.cause().contains("ENG-42"), "{error}");
        assert!(marker_of(&fixture, "0001").exists());
    }
    Ok(())
}

/// A run carrying pending-push orders over `corpus`, reconciling
/// `selection`.
struct OrderedRun<'a> {
    corpus: &'a [LocalItem],
    unusable: Vec<work::inventory::Unidentified>,
    marker_tracking: FileTracking,
    selection: ItemSelection<'a>,
    direction: SyncDirection,
    orders: &'a BTreeMap<String, PendingPushOrder>,
    mode: RunMode,
    promote: bool,
}

impl<'a> OrderedRun<'a> {
    const fn over(
        corpus: &'a [LocalItem],
        orders: &'a BTreeMap<String, PendingPushOrder>,
    ) -> Self {
        Self {
            corpus,
            unusable: Vec::new(),
            marker_tracking: FileTracking::Untracked,
            selection: ItemSelection::All,
            direction: SyncDirection::Bidirectional,
            orders,
            mode: RunMode::Apply,
            promote: true,
        }
    }
}

fn run_ordered(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    author: &RecordingAuthor,
    ordered: OrderedRun<'_>,
) -> Result<RunReport, TestError> {
    let tracking = support::CommittedWorkItems {
        integration_state: ordered.marker_tracking,
    };
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let sync_ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: SyncFiles {
            tracking: &tracking,
            ..support::sync_files(&fixture.spy)
        },
        clock: &clock,
        author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &fixture.spy,
        &fixture.spy,
    );
    let mut inventory =
        work_adapters::sync::fetch::inventory_of(ordered.corpus);
    inventory.unidentified.extend(ordered.unusable);
    let request = SyncRequest {
        corpus: ordered.corpus,
        inventory: &inventory,
        selection: ordered.selection,
        direction: ordered.direction,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &BTreeMap::new(),
        pending_push_orders: ordered.orders,
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: ordered.mode,
        integrations_root: fixture.dir.path(),
        integration: "jira",
        promote: ordered.promote,
        scope: scoped(),
    };
    run(&sync_ports, &mut store, &request)
        .map_err(|error| format!("the run stopped: {error:?}").into())
}

fn adopt(key: &str) -> PendingPushOrder {
    PendingPushOrder::Adopt(
        TrackerKey::parse_any_supported(key).expect("a tracker key"),
    )
}

fn orders(
    entries: &[(&str, PendingPushOrder)],
) -> BTreeMap<String, PendingPushOrder> {
    entries
        .iter()
        .map(|(id, order)| ((*id).to_owned(), order.clone()))
        .collect()
}

/// The one failure a run reports for `id`.
fn failure_for(report: &RunReport, id: &str) -> RunFailure {
    let failures: Vec<RunFailure> = report
        .failures()
        .filter(|failure| failure.subject == id)
        .collect();
    assert_eq!(failures.len(), 1, "{failures:?}");
    failures[0].clone()
}

fn only_row<'r>(report: &'r RunReport, id: &str) -> &'r ReportedItem {
    let rows: Vec<&ReportedItem> = report
        .reported
        .iter()
        .filter(|item| item.planned.id() == id)
        .collect();
    let actions: Vec<Action> =
        rows.iter().map(|row| row.planned.action()).collect();
    assert_eq!(rows.len(), 1, "{id} reported as {actions:?}");
    rows[0]
}

fn stored_watermark(fixture: &Fixture, id: &str) -> Option<u64> {
    fixture
        .baseline()
        .get(id)
        .and_then(work_adapters::sync::baseline::Entry::stamps)
        .map(|stamps| stamps.local_synced_at)
}

fn seed_recorded_entry(
    fixture: &Fixture,
    item: &LocalItem,
) -> Result<(), TestError> {
    let entry = support::split_entry(
        &item.id,
        &PlainDialect,
        &std::fs::read_to_string(&item.path)?,
        "Draft one\nBody\n",
        "2026-06-01T00:00:00Z",
    );
    fixture
        .spy
        .seed(BASELINE_PATH, &baseline_document(&[entry]));
    Ok(())
}

fn seed_unknown_recipe_entry(fixture: &Fixture, id: &str) {
    let unknown = work_adapters::sync::baseline::DigestRecipe::CURRENT + 1;
    let entry = format!(
        "\"{id}\":{{\"digest_recipe\":{unknown},\"local_hash\":\"l\",\
         \"local_synced_at\":5,\"remote_updated_at\":\"t\"}}"
    );
    fixture
        .spy
        .seed(BASELINE_PATH, &baseline_document(&[entry]));
}

fn assert_order_refused(
    failure: &RunFailure,
    operation: SyncOperation,
    cause: &str,
) {
    assert_eq!(failure.class, FailureClass::OrderRefused, "{failure:?}");
    assert_eq!(failure.operation, operation, "{failure:?}");
    assert_eq!(failure.cause, cause);
}

fn assert_nothing_sent(tracker: &RecordingTracker, author: &RecordingAuthor) {
    assert!(
        !tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Create { .. })),
        "{:?}",
        tracker.calls()
    );
    assert!(author.linked.borrow().is_empty());
}

#[test]
fn an_order_under_pull_only_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            direction: SyncDirection::PullOnly,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "orders settle pending pushes; run without --pull-only",
    );
    assert_nothing_sent(&tracker, &author);
    assert_eq!(only_row(&report, "0001").planned.action(), Action::Noop);
    Ok(())
}

#[test]
fn an_order_naming_a_draft_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("draft-k7mq3x", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("draft-k7mq3x", adopt("ENG-7"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&draft), &orders),
    )?;

    assert_order_refused(
        &failure_for(&report, "draft-k7mq3x"),
        SyncOperation::Adopt,
        "draft-k7mq3x is a draft; promote it with accelerator work promote \
         draft-k7mq3x",
    );
    assert_nothing_sent(&tracker, &author);
    assert_eq!(
        only_row(&report, "draft-k7mq3x").planned.action(),
        Action::Noop
    );
    Ok(())
}

#[test]
fn an_order_naming_a_confirmed_link_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let unsynced = fixture.unsynced_item("0001", "Draft one")?;
    let item = LocalItem {
        external_id: Some(ExternalId::new("ENG-3".to_owned())),
        ..unsynced
    };
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-3".to_owned()),
        issue("Draft one\nBody"),
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", adopt("ENG-7"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &orders),
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Adopt,
        &format!(
            "0001 already carries external_id ENG-3; if ENG-3 is the wrong \
             issue, check which is right in the tracker and edit \
             external_id in {} by hand",
            item.path.display()
        ),
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn an_order_targeted_out_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let ordered = fixture.unsynced_item("0001", "Draft one")?;
    let targeted = fixture.unsynced_item("0002", "Draft two")?;
    let corpus = [ordered, targeted.clone()];
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            selection: ItemSelection::Targeted {
                items: std::slice::from_ref(&targeted),
                pull_ids: &[],
            },
            ..OrderedRun::over(&corpus, &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "0001 is not in this run's --target",
    );
    Ok(())
}

#[test]
fn an_order_naming_a_deferred_item_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let deferred = fixture.unsynced_item("0001", "Draft one")?;
    let settled = fixture.unsynced_item("0002", "Draft two")?;
    let corpus = [deferred, settled.clone()];
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            selection: ItemSelection::Settled {
                items: std::slice::from_ref(&settled),
            },
            ..OrderedRun::over(&corpus, &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "0001 was deferred by identity settlement; settle its identity row \
         first",
    );
    Ok(())
}

#[test]
fn an_order_naming_no_item_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0009", adopt("ENG-9"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(&[], &orders),
    )?;

    assert_order_refused(
        &failure_for(&report, "0009"),
        SyncOperation::Adopt,
        "no work item 0009 in this run",
    );
    Ok(())
}

#[test]
fn a_preview_reports_an_inert_order_without_sending() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0009", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            mode: RunMode::Preview,
            ..OrderedRun::over(&[], &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0009"),
        SyncOperation::Create,
        "no work item 0009 in this run",
    );
    Ok(())
}

#[test]
fn a_previewed_create_is_the_items_only_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    let report = sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Preview,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::NotApplied));
    Ok(())
}

#[test]
fn a_previewed_adopt_is_the_items_only_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", adopt("ENG-7"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            mode: RunMode::Preview,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert_eq!(row.planned.order(), Some(&adopt("ENG-7")));
    Ok(())
}

#[test]
fn an_applied_create_is_the_items_only_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    let report = sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    Ok(())
}

#[test]
fn an_equivalent_adopt_is_the_items_only_row_and_watermarks_its_entry(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.planned.order(), Some(&adopt("ENG-7")));
    assert_eq!(stored_watermark(&fixture, "0001"), Some(1_700_000_000));
    Ok(())
}

#[test]
fn an_ordered_create_is_the_items_only_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.planned.order(), Some(&PendingPushOrder::Create));
    Ok(())
}

fn unreachable_tracker() -> RecordingTracker {
    RecordingTracker::holding(Vec::new()).failing_create(
        TrackerError::Retryable {
            detail: "jira create: could not connect".to_owned(),
        },
    )
}

#[test]
fn a_failed_create_is_the_items_only_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    let report = sync_item(
        &fixture,
        &item,
        &unreachable_tracker(),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Failed(_)));
    Ok(())
}

#[test]
fn a_failed_create_leaves_the_items_watermark_where_it_was(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_recorded_entry(&fixture, &item)?;
    assert_eq!(stored_watermark(&fixture, "0001"), Some(0));

    let report = sync_item(
        &fixture,
        &item,
        &unreachable_tracker(),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Failed(_)));
    assert_eq!(stored_watermark(&fixture, "0001"), Some(0));
    Ok(())
}

#[test]
fn an_unsynced_item_that_a_run_did_nothing_for_keeps_its_entry(
) -> Result<(), TestError> {
    for (id, direction, promote) in [
        ("draft-k7mq3x", SyncDirection::Bidirectional, false),
        ("0001", SyncDirection::PullOnly, true),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item(id, "Draft one")?;
        seed_recorded_entry(&fixture, &item)?;
        let before = fixture.spy.content(BASELINE_PATH);
        let tracker = RecordingTracker::holding(Vec::new());
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun {
                direction,
                promote,
                ..OrderedRun::over(
                    std::slice::from_ref(&item),
                    &BTreeMap::new(),
                )
            },
        )?;

        assert_eq!(only_row(&report, id).planned.action(), Action::Noop);
        assert_eq!(fixture.spy.content(BASELINE_PATH), before, "{id}");
    }
    Ok(())
}

#[test]
fn an_unknown_recipe_entry_leaves_only_the_create_row() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_unknown_recipe_entry(&fixture, "0001");

    let report = sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert!(!report
        .reported
        .iter()
        .any(|item| matches!(item.outcome, ItemOutcome::UnsupportedRecipe)));
    assert_eq!(stored_watermark(&fixture, "0001"), Some(1_700_000_000));
    Ok(())
}

#[test]
fn a_previewed_create_over_an_unknown_recipe_entry_is_not_left_untouched(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_unknown_recipe_entry(&fixture, "0001");

    let report = sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Preview,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::NotApplied));
    Ok(())
}

#[test]
fn an_unknown_recipe_entry_on_a_draft_is_left_untouched(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("draft-k7mq3x", "Draft one")?;
    seed_unknown_recipe_entry(&fixture, "draft-k7mq3x");

    let report = sync_item(
        &fixture,
        &draft,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "draft-k7mq3x");
    assert_eq!(row.planned.action(), Action::Noop);
    assert!(matches!(row.outcome, ItemOutcome::UnsupportedRecipe));
    Ok(())
}

#[test]
fn an_unknown_recipe_entry_under_pull_only_is_left_untouched(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_unknown_recipe_entry(&fixture, "0001");

    let report = sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::PullOnly,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::Noop);
    assert!(matches!(row.outcome, ItemOutcome::UnsupportedRecipe));
    Ok(())
}

fn sync_item(
    fixture: &Fixture,
    item: &LocalItem,
    tracker: &RecordingTracker,
    direction: SyncDirection,
    mode: RunMode,
) -> Result<RunReport, TestError> {
    let author = RecordingAuthor::new(fixture.dir.path());
    let ports = Ports {
        tracker,
        author: &author,
        spy: &fixture.spy,
    };
    run_sync(
        &ports,
        std::slice::from_ref(item),
        fixture.dir.path(),
        direction,
        SearchScope::default(),
        25,
        25,
        mode,
    )
    .map_err(|error| format!("the run stopped: {error:?}").into())
}

#[test]
fn a_successful_create_watermarks_its_new_entry_at_the_run_start(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;

    sync_item(
        &fixture,
        &item,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    assert_eq!(stored_watermark(&fixture, "0001"), Some(1_700_000_000));
    Ok(())
}

#[test]
fn an_unsynced_draft_keeps_its_single_noop_row() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let draft = fixture.unsynced_item("draft-k7mq3x", "Draft one")?;

    let report = sync_item(
        &fixture,
        &draft,
        &RecordingTracker::holding(Vec::new()),
        SyncDirection::Bidirectional,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "draft-k7mq3x");
    assert_eq!(row.planned.action(), Action::Noop);
    assert_eq!(row.planned.state(), SyncState::Unsynced);
    assert!(matches!(row.outcome, ItemOutcome::NotApplied));
    Ok(())
}

#[test]
fn an_unsynced_item_under_pull_only_keeps_its_single_noop_row(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());

    let report = sync_item(
        &fixture,
        &item,
        &tracker,
        SyncDirection::PullOnly,
        RunMode::Apply,
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::Noop);
    assert!(matches!(row.outcome, ItemOutcome::NotApplied));
    assert_eq!(created_count(&tracker), 0);
    Ok(())
}

fn keyed(key: &str, body: &str) -> (ExternalId, RemoteIssue) {
    let key = ExternalId::new(key.to_owned());
    (
        key.clone(),
        RemoteIssue {
            key,
            updated: RemoteTimestamp::Reported(
                "2026-06-01T00:00:00Z".to_owned(),
            ),
            body: body.to_owned(),
        },
    )
}

fn seed_attempted_marker(fixture: &Fixture, id: &str) -> PathBuf {
    let marker = work::sync::PendingPush::Attempted {
        request: work::sync::RequestFingerprint {
            title: "Draft one".to_owned(),
            digest: "an earlier request".to_owned(),
            attempted_at: 1,
            failure: None,
        },
    };
    let path = marker_of(fixture, id);
    std::fs::create_dir_all(path.parent().expect("a marker directory"))
        .expect("the marker directory is created");
    std::fs::write(&path, work_adapters::sync::pending_push::render(&marker))
        .expect("the marker is seeded");
    path
}

fn created_count(tracker: &RecordingTracker) -> usize {
    tracker
        .calls()
        .iter()
        .filter(|call| matches!(call, Call::Create { .. }))
        .count()
}

fn local_create_row<'r>(report: &'r RunReport, id: &str) -> &'r ReportedItem {
    report
        .reported
        .iter()
        .find(|item| {
            item.planned.id() == id
                && item.planned.action() == Action::CreateFromLocal
        })
        .expect("a local-create row")
}

fn linked_keys(author: &RecordingAuthor) -> Vec<String> {
    author
        .linked
        .borrow()
        .iter()
        .map(|(_, key)| key.as_str().to_owned())
        .collect()
}

fn adopting(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    author: &RecordingAuthor,
    corpus: &[LocalItem],
    key: &str,
) -> Result<RunReport, TestError> {
    let orders = orders(&[("0001", adopt(key))]);
    run_ordered(fixture, tracker, author, OrderedRun::over(corpus, &orders))
}

fn creating(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    author: &RecordingAuthor,
    corpus: &[LocalItem],
) -> Result<RunReport, TestError> {
    let orders = orders(&[("0001", PendingPushOrder::Create)]);
    run_ordered(fixture, tracker, author, OrderedRun::over(corpus, &orders))
}

#[test]
fn adopting_an_existing_issue_links_it_and_clears_the_marker(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let marker = seed_attempted_marker(&fixture, "0001");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.planned.order(), Some(&adopt("ENG-7")));
    assert_eq!(linked_keys(&author), ["ENG-7"]);
    assert_eq!(created_count(&tracker), 0);
    assert!(fixture.spy.removals.borrow().contains(&marker));
    Ok(())
}

#[test]
fn adopting_an_equivalent_issue_records_the_baseline() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert!(local_create_row(&report, "0001").notice.is_none());
    assert!(fixture.baseline().get("0001").is_some());
    Ok(())
}

#[test]
fn adopting_an_issue_with_a_different_title_links_but_leaves_a_conflict(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(vec![keyed(
        "ENG-7",
        "Someone else's issue\nBody\n",
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(
        row.notice,
        Some(CreateNotice::DifferingAdoption(ExternalId::new(
            "ENG-7".to_owned()
        )))
    );
    assert_eq!(linked_keys(&author), ["ENG-7"]);
    assert!(fixture.baseline().get("0001").is_none());
    Ok(())
}

#[test]
fn adopting_a_missing_issue_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let marker = seed_attempted_marker(&fixture, "0001");
    let tracker = RecordingTracker::holding(Vec::new())
        .not_found(&ExternalId::new("ENG-7".to_owned()));
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Adopt,
        "issue ENG-7 not found; check the key",
    );
    assert_nothing_sent(&tracker, &author);
    assert!(!fixture.spy.removals.borrow().contains(&marker));
    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::Failed(_)));
    Ok(())
}

#[test]
fn adopt_without_a_marker_never_creates() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new())
        .not_found(&ExternalId::new("ENG-7".to_owned()));
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert_eq!(
        failure_for(&report, "0001").class,
        FailureClass::OrderRefused
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn adopting_a_moved_issue_is_refused_naming_its_new_key(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")])
            .moving(
                &ExternalId::new("ENG-7".to_owned()),
                &ExternalId::new("OPS-3".to_owned()),
            );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Adopt,
        "issue ENG-7 moved to OPS-3; run --resolve 0001=adopt:OPS-3",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_malformed_moved_to_key_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")])
            .moving(
                &ExternalId::new("ENG-7".to_owned()),
                &ExternalId::new("x; rm -rf".to_owned()),
            );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let failure = failure_for(&report, "0001");
    assert_order_refused(
        &failure,
        SyncOperation::Adopt,
        "issue ENG-7 moved to a key this tracker does not use; check the key \
         in the tracker",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_locate_failure_keeps_its_retryable_class() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new()).failing_locate(
        &ExternalId::new("ENG-7".to_owned()),
        TrackerError::Retryable {
            detail: "connection reset".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert_eq!(failure.operation, SyncOperation::Adopt);
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn adopting_a_key_another_item_carries_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let carrier = LocalItem {
        external_id: Some(ExternalId::new("ENG-7".to_owned())),
        ..fixture.unsynced_item("0002", "Draft two")?
    };
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft two\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        adopting(&fixture, &tracker, &author, &[item, carrier], "ENG-7")?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Adopt,
        "ENG-7 is already carried by work item 0002",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn adopting_a_key_other_than_the_created_markers_is_refused(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker = RecordingTracker::holding(vec![
        keyed("ENG-5", "Draft one\nBody\n"),
        keyed("ENG-7", "Draft one\nBody\n"),
    ]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Adopt,
        "marker records ENG-5; run --resolve 0001=adopt:ENG-5",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn adopting_the_new_key_of_a_moved_created_marker_links_it(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")])
            .moving(
                &ExternalId::new("ENG-5".to_owned()),
                &ExternalId::new("OPS-9".to_owned()),
            );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "OPS-9",
    )?;

    assert!(matches!(
        local_create_row(&report, "0001").outcome,
        ItemOutcome::Applied
    ));
    assert_eq!(linked_keys(&author), ["OPS-9"]);
    Ok(())
}

#[test]
fn neither_order_settles_an_already_written_refusal() -> Result<(), TestError> {
    for order in [adopt("ENG-5"), PendingPushOrder::Create] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        seed_created_marker(&fixture, &item, "ENG-5");
        let carrier = LocalItem {
            external_id: Some(ExternalId::new("ENG-5".to_owned())),
            ..fixture.unsynced_item("0002", "Draft two")?
        };
        let tracker = RecordingTracker::holding(vec![keyed(
            "ENG-5",
            "Draft two\nBody\n",
        )]);
        let author = RecordingAuthor::new(fixture.dir.path());
        let orders = orders(&[("0001", order)]);

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun::over(&[item, carrier], &orders),
        )?;

        let failure = failure_for(&report, "0001");
        assert_eq!(failure.class, FailureClass::OrderRefused);
        assert_eq!(
            failure.cause,
            "already written by work item 0002; decide which item is the \
             real one"
        );
        assert_nothing_sent(&tracker, &author);
    }
    Ok(())
}

#[test]
fn create_is_refused_while_a_created_marker_names_an_existing_issue(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "marker records ENG-5; run --resolve 0001=adopt:ENG-5",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn create_over_a_created_marker_whose_issue_was_deleted_creates(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker = RecordingTracker::holding(Vec::new())
        .not_found(&ExternalId::new("ENG-5".to_owned()));
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    assert!(matches!(
        local_create_row(&report, "0001").outcome,
        ItemOutcome::Applied
    ));
    assert_eq!(created_count(&tracker), 1);
    assert_eq!(linked_keys(&author), ["REC-1"]);
    Ok(())
}

#[test]
fn a_create_over_a_created_marker_whose_locate_fails_is_retryable(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker = RecordingTracker::holding(Vec::new()).failing_locate(
        &ExternalId::new("ENG-5".to_owned()),
        TrackerError::Retryable {
            detail: "connection reset".to_owned(),
        },
    );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert_eq!(failure.operation, SyncOperation::Create);
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn create_replaces_the_marker_atomically() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let marker = seed_attempted_marker(&fixture, "0001");
    fixture.spy.fail_nth_write_to(&marker, 1);
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert_eq!(failure.operation, SyncOperation::MarkerWrite);
    assert!(marker.exists());
    assert!(!fixture.spy.removals.borrow().contains(&marker));
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn create_over_an_attempted_marker_creates() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_attempted_marker(&fixture, "0001");
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert!(row.notice.is_none());
    assert_eq!(created_count(&tracker), 1);
    Ok(())
}

#[test]
fn create_without_a_marker_warns_and_creates() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.notice, Some(CreateNotice::NothingToSettle));
    assert_eq!(created_count(&tracker), 1);
    Ok(())
}

#[test]
fn a_marker_left_after_an_adopt_link_is_a_warning() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_attempted_marker(&fixture, "0001");
    fixture.spy.refuse_removals();
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert!(row.leftover_marker.is_some());
    Ok(())
}

#[test]
fn adopt_on_an_incomplete_corpus_takes_its_class_from_the_blocker(
) -> Result<(), TestError> {
    for (reason, class) in [
        (
            work::inventory::UnidentifiedReason::Malformed(
                work::inventory::MalformedCause::UnclosedFence,
            ),
            FailureClass::Unparseable,
        ),
        (
            work::inventory::UnidentifiedReason::Unreadable(
                "Permission denied".to_owned(),
            ),
            FailureClass::Retryable,
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        let tracker = RecordingTracker::holding(vec![keyed(
            "ENG-7",
            "Draft one\nBody\n",
        )]);
        let author = RecordingAuthor::new(fixture.dir.path());
        let orders = orders(&[("0001", adopt("ENG-7"))]);

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun {
                unusable: vec![work::inventory::Unidentified {
                    path: fixture.dir.path().join("0002-broken.md"),
                    reason,
                }],
                ..OrderedRun::over(std::slice::from_ref(&item), &orders)
            },
        )?;

        let failure = failure_for(&report, "0001");
        assert_eq!(failure.class, class);
        assert_eq!(failure.operation, SyncOperation::Adopt);
        assert!(failure.cause.contains("ENG-7"), "{}", failure.cause);
        assert_nothing_sent(&tracker, &author);
    }
    Ok(())
}

fn seed_created_marker_keyed_raw(
    fixture: &Fixture,
    item: &LocalItem,
    key: &str,
) {
    seed_created_marker(fixture, item, "ENG-0");
    let path = marker_of(fixture, &item.id);
    let rendered =
        std::fs::read_to_string(&path).expect("the marker is seeded");
    std::fs::write(&path, rendered.replace("ENG-0", key))
        .expect("the marker is rewritten");
}

fn pending_push_refusal(report: &RunReport) -> (&str, String) {
    match create_from_local_failure(report) {
        ApplyError::PendingPushRefused { reason, .. } => {
            (reason.token(), create_from_local_failure(report).cause())
        }
        other => panic!("expected a pending-push refusal, got {other:?}"),
    }
}

#[test]
fn a_marker_with_a_malformed_key_is_unreadable() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker_keyed_raw(&fixture, &item, "../last-sync");
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let (reason, cause) = pending_push_refusal(&report);
    assert_eq!(reason, "marker-unreadable");
    assert!(
        cause.contains("marker records a key that is not a jira key"),
        "{cause}"
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_tracked_marker_is_unreadable() -> Result<(), TestError> {
    for tracking in [FileTracking::Tracked, FileTracking::Unknown] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        seed_created_marker(&fixture, &item, "ENG-5");
        let tracker = RecordingTracker::holding(vec![keyed(
            "ENG-5",
            "Draft one\nBody\n",
        )]);
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun {
                marker_tracking: tracking,
                ..OrderedRun::over(
                    std::slice::from_ref(&item),
                    &BTreeMap::new(),
                )
            },
        )?;

        let (reason, cause) = pending_push_refusal(&report);
        assert_eq!(reason, "marker-unreadable");
        assert!(
            cause.contains("marker is tracked by version control"),
            "{cause}"
        );
        assert_nothing_sent(&tracker, &author);
    }
    Ok(())
}

#[test]
fn a_marker_that_cannot_be_read_is_unreadable() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    std::fs::write(marker_of(&fixture, &item.id), [0xff, 0xfe, b'{'])
        .expect("the marker is overwritten");
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let (reason, cause) = pending_push_refusal(&report);
    assert_eq!(reason, "marker-unreadable");
    assert!(
        cause.contains("the marker could not be read or parsed"),
        "{cause}"
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_tracked_marker_never_steers_an_adopt() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker = RecordingTracker::holding(vec![
        keyed("ENG-5", "Draft one\nBody\n"),
        keyed("ENG-7", "Draft one\nBody\n"),
    ]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", adopt("ENG-7"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            marker_tracking: FileTracking::Tracked,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    assert!(matches!(
        local_create_row(&report, "0001").outcome,
        ItemOutcome::Applied
    ));
    assert_eq!(linked_keys(&author), ["ENG-7"]);
    Ok(())
}

#[test]
fn create_over_a_tracked_created_marker_is_refused_while_its_issue_exists(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            marker_tracking: FileTracking::Tracked,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "marker records ENG-5; run --resolve 0001=adopt:ENG-5",
    );
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

fn found(keys: &[&str]) -> Vec<(ExternalId, RemoteTimestamp)> {
    keys.iter()
        .map(|key| {
            (
                ExternalId::new((*key).to_owned()),
                RemoteTimestamp::NotReported,
            )
        })
        .collect()
}

fn imported(report: &RunReport) -> Vec<String> {
    report
        .reported
        .iter()
        .filter(|item| item.planned.action() == Action::CreateFromRemote)
        .map(|item| item.planned.id().to_owned())
        .collect()
}

#[test]
fn an_adopted_key_is_not_imported_in_the_same_run() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")])
            .discovering(found(&["ENG-7"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert!(imported(&report).is_empty(), "{:?}", imported(&report));
    assert!(author.authored.borrow().is_empty());
    assert_eq!(linked_keys(&author), ["ENG-7"]);
    Ok(())
}

#[test]
fn a_key_named_by_a_pending_push_marker_is_not_imported(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")])
            .discovering(found(&["ENG-5"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    assert!(imported(&report).is_empty(), "{:?}", imported(&report));
    assert!(author.authored.borrow().is_empty());
    Ok(())
}

#[test]
fn a_moved_created_markers_issue_is_not_imported() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")])
            .moving(
                &ExternalId::new("ENG-5".to_owned()),
                &ExternalId::new("OPS-9".to_owned()),
            )
            .discovering(found(&["OPS-9"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &orders),
    )?;

    assert!(imported(&report).is_empty(), "{:?}", imported(&report));
    assert!(author.authored.borrow().is_empty());
    Ok(())
}

#[test]
fn an_outstanding_attempted_marker_defers_untracked_import(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_attempted_marker(&fixture, "0001");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-8", "Other\nBody\n")])
            .discovering(found(&["ENG-8"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    assert!(author.authored.borrow().is_empty());
    assert_eq!(report.discovery, DiscoveryStatus::SkippedPendingPush);
    let failure = failure_for(&report, "-");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert_eq!(failure.operation, SyncOperation::Discover);
    assert_eq!(
        failure.cause,
        "a pending push is unresolved; settle 0001 with --resolve (without \
         --pull-only), then sync"
    );
    Ok(())
}

#[test]
fn an_import_whose_marker_locate_fails_is_deferred() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-8", "Other\nBody\n")])
            .failing_locate(
                &ExternalId::new("ENG-5".to_owned()),
                TrackerError::Retryable {
                    detail: "connection reset".to_owned(),
                },
            )
            .discovering(found(&["ENG-8"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &orders),
    )?;

    assert!(author.authored.borrow().is_empty());
    assert_eq!(report.discovery, DiscoveryStatus::SkippedPendingPush);
    let failure = failure_for(&report, "-");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert!(
        failure
            .cause
            .starts_with("could not check pending push 0001's issue ENG-5: "),
        "{}",
        failure.cause
    );
    assert!(failure.cause.ends_with("; sync again"), "{}", failure.cause);
    Ok(())
}

#[test]
fn settling_the_marker_resumes_untracked_import() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_attempted_marker(&fixture, "0001");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-8", "Other\nBody\n")])
            .discovering(found(&["ENG-8"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    assert_eq!(imported(&report), ["ENG-8"]);
    Ok(())
}

#[test]
fn a_leftover_attempted_marker_on_a_linked_item_does_not_defer_import(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = LocalItem {
        external_id: Some(ExternalId::new("ENG-3".to_owned())),
        ..fixture.unsynced_item("0001", "Draft one")?
    };
    let marker = seed_attempted_marker(&fixture, "0001");
    let tracker = RecordingTracker::holding(vec![
        keyed("ENG-3", "Draft one\nBody\n"),
        keyed("ENG-8", "Other\nBody\n"),
    ])
    .discovering(found(&["ENG-8"]), true);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    assert_eq!(imported(&report), ["ENG-8"]);
    assert!(fixture.spy.removals.borrow().contains(&marker));
    Ok(())
}

fn adoption_record_of(fixture: &Fixture, id: &str) -> PathBuf {
    work_adapters::sync::adoption_records::path(fixture.dir.path(), "jira", id)
        .expect("a record path")
}

fn differing_adopt(
    fixture: &Fixture,
) -> Result<(RunReport, RecordingAuthor), TestError> {
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker = RecordingTracker::holding(vec![keyed(
        "ENG-7",
        "Someone else's issue\nBody\n",
    )]);
    let author = RecordingAuthor::new(fixture.dir.path());
    let report = adopting(
        fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;
    Ok((report, author))
}

#[test]
fn a_differing_adopt_records_the_keys_it_replaced_and_linked(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;

    differing_adopt(&fixture)?;

    let written = fixture
        .spy
        .content(&adoption_record_of(&fixture, "0001").display().to_string())
        .ok_or("no adoption record was written")?;
    let record = work_adapters::sync::adoption_records::read(&written)?;
    assert_eq!(record.key, ExternalId::new("ENG-7".to_owned()));
    assert_eq!(record.previous_key, None);
    Ok(())
}

#[test]
fn an_adoption_record_that_cannot_be_written_links_nothing(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    fixture
        .spy
        .fail_nth_write_to(&adoption_record_of(&fixture, "0001"), 1);

    let (report, author) = differing_adopt(&fixture)?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::Retryable);
    assert_eq!(failure.operation, SyncOperation::AdoptRecord);
    assert!(author.linked.borrow().is_empty());
    Ok(())
}

#[test]
fn a_differing_adopt_over_a_stale_entry_stays_unconfirmed(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let stale = support::split_entry(
        "0001",
        &PlainDialect,
        "---\ntitle: Earlier\n---\n\nEarlier\n",
        "Earlier\nEarlier\n",
        "2026-06-01T00:00:00Z",
    );
    fixture.spy.seed(
        BASELINE_PATH,
        &baseline_document(std::slice::from_ref(&stale)),
    );

    differing_adopt(&fixture)?;

    assert!(fixture.baseline().get("0001").is_none());
    Ok(())
}

#[test]
fn a_differing_adopt_forgets_an_entry_held_in_both_places(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let stale = |id: &str| {
        support::split_entry(
            id,
            &PlainDialect,
            "---\ntitle: Earlier\n---\n\nEarlier\n",
            "Earlier\nEarlier\n",
            "2026-06-01T00:00:00Z",
        )
    };
    let other = stale("0002");
    fixture
        .spy
        .seed(BASELINE_PATH, &baseline_document(&[stale("0001"), other]));
    let own_file = "/baseline/last-sync/0001.json";
    fixture
        .spy
        .seed(own_file, stale("0001").split_once(':').expect("an entry").1);

    differing_adopt(&fixture)?;

    assert!(fixture.baseline().get("0001").is_none());
    assert_eq!(fixture.spy.content(own_file), None);
    assert!(fixture.baseline().get("0002").is_some());
    Ok(())
}

#[test]
fn an_equivalent_adopt_records_no_adoption() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    let record = adoption_record_of(&fixture, "0001");
    assert!(!fixture.spy.writes.borrow().contains(&record));
    Ok(())
}

fn seed_adoption_record(fixture: &Fixture, id: &str, key: &str) -> PathBuf {
    let path = adoption_record_of(fixture, id);
    std::fs::create_dir_all(path.parent().expect("a record directory"))
        .expect("the record directory is created");
    std::fs::write(
        &path,
        work_adapters::sync::adoption_records::render(
            &work_adapters::sync::adoption_records::AdoptionRecord {
                previous_key: None,
                key: ExternalId::new(key.to_owned()),
                adopted_at: 1,
            },
        ),
    )
    .expect("the record is seeded");
    path
}

fn linked_and_recorded(fixture: &Fixture) -> Result<LocalItem, TestError> {
    let item = LocalItem {
        external_id: Some(ExternalId::new("ENG-3".to_owned())),
        ..fixture.unsynced_item("0001", "Draft one")?
    };
    seed_recorded_entry(fixture, &item)?;
    Ok(item)
}

#[test]
fn a_record_beside_a_baseline_is_ignored_and_retired() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = linked_and_recorded(&fixture)?;
    let record = seed_adoption_record(&fixture, "0001", "ENG-3");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-3", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    assert!(fixture.spy.removals.borrow().contains(&record));
    assert!(report.unretired_adoptions.is_empty());
    Ok(())
}

#[test]
fn a_preview_retires_no_record() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = linked_and_recorded(&fixture)?;
    let record = seed_adoption_record(&fixture, "0001", "ENG-3");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-3", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            mode: RunMode::Preview,
            ..OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new())
        },
    )?;

    assert!(!fixture.spy.removals.borrow().contains(&record));
    Ok(())
}

#[test]
fn a_record_is_retired_once_its_item_is_recorded() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    let record = seed_adoption_record(&fixture, "0001", "ENG-7");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-7", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    adopting(
        &fixture,
        &tracker,
        &author,
        std::slice::from_ref(&item),
        "ENG-7",
    )?;

    assert!(fixture.baseline().get("0001").is_some());
    assert!(fixture.spy.removals.borrow().contains(&record));
    Ok(())
}

#[test]
fn a_record_that_cannot_be_retired_warns_and_is_kept() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = linked_and_recorded(&fixture)?;
    let record = seed_adoption_record(&fixture, "0001", "ENG-3");
    fixture.spy.refuse_removals();
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-3", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun::over(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let unretired: Vec<(&str, &Path)> = report
        .unretired_adoptions
        .iter()
        .map(|unretired| (unretired.id.as_str(), unretired.path.as_path()))
        .collect();
    assert_eq!(unretired, [("0001", record.as_path())]);
    Ok(())
}

/// An item linked to ENG-7 by an adopt no sync has recorded since.
fn unconfirmed_link(
    fixture: &Fixture,
) -> Result<(LocalItem, PathBuf), TestError> {
    let item = LocalItem {
        external_id: Some(ExternalId::new("ENG-7".to_owned())),
        ..fixture.unsynced_item("0001", "Draft one")?
    };
    let record = seed_adoption_record(fixture, "0001", "ENG-7");
    Ok((item, record))
}

fn relinking(
    fixture: &Fixture,
    tracker: &RecordingTracker,
    author: &RecordingAuthor,
    item: &LocalItem,
    order: PendingPushOrder,
) -> Result<RunReport, TestError> {
    let orders = orders(&[("0001", order)]);
    run_ordered(
        fixture,
        tracker,
        author,
        OrderedRun::over(std::slice::from_ref(item), &orders),
    )
}

fn relink_row(report: &RunReport) -> &ReportedItem {
    report
        .reported
        .iter()
        .find(|item| item.planned.action() == Action::Relink)
        .expect("a relink row")
}

fn two_issues() -> RecordingTracker {
    RecordingTracker::holding(vec![
        keyed("ENG-7", "Someone else's issue\nBody\n"),
        keyed("ENG-8", "Draft one\nBody\n"),
    ])
}

#[test]
fn an_unconfirmed_adopt_can_be_replaced_with_the_right_key(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, record) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = relinking(&fixture, &tracker, &author, &item, adopt("ENG-8"))?;

    let row = relink_row(&report);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.planned.order(), Some(&adopt("ENG-8")));
    assert_eq!(linked_keys(&author), ["ENG-8"]);
    assert!(fixture.baseline().get("0001").is_some());
    assert!(fixture.spy.removals.borrow().contains(&record));
    assert!(!report
        .reported
        .iter()
        .any(|item| item.planned.action() == Action::Prompt));
    Ok(())
}

#[test]
fn an_unconfirmed_adopt_can_be_cleared_by_create() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = relinking(
        &fixture,
        &tracker,
        &author,
        &item,
        PendingPushOrder::Create,
    )?;

    let row = relink_row(&report);
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert!(row.notice.is_none());
    assert_eq!(*author.unlinked.borrow(), [item.path]);
    assert_eq!(created_count(&tracker), 1);
    assert_eq!(linked_keys(&author), ["REC-1"]);
    Ok(())
}

#[test]
fn a_relink_create_failing_after_its_unlink_is_terminal(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues().failing_create(TrackerError::Retryable {
        detail: "jira create: could not connect".to_owned(),
    });
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = relinking(
        &fixture,
        &tracker,
        &author,
        &item,
        PendingPushOrder::Create,
    )?;

    assert_eq!(*author.unlinked.borrow(), [item.path]);
    assert_eq!(failure_for(&report, "0001").class, FailureClass::Terminal);
    Ok(())
}

#[test]
fn a_refused_relink_create_leaves_the_link_in_place() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    seed_created_marker(&fixture, &item, "ENG-5");
    let tracker =
        RecordingTracker::holding(vec![keyed("ENG-5", "Draft one\nBody\n")]);
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = relinking(
        &fixture,
        &tracker,
        &author,
        &item,
        PendingPushOrder::Create,
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "marker records ENG-5; run --resolve 0001=adopt:ENG-5",
    );
    assert!(author.unlinked.borrow().is_empty());
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_confirmed_link_cannot_be_replaced() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let content = std::fs::read_to_string(&item.path)?;
    let entry = support::split_entry(
        "0001",
        &PlainDialect,
        &content,
        "Someone else's issue\nBody\n",
        "2026-06-01T00:00:00Z",
    );
    fixture
        .spy
        .seed(BASELINE_PATH, &baseline_document(&[entry]));
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = relinking(&fixture, &tracker, &author, &item, adopt("ENG-8"))?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::OrderRefused);
    assert!(
        failure
            .cause
            .starts_with("0001 already carries external_id ENG-7"),
        "{}",
        failure.cause
    );
    assert!(author.linked.borrow().is_empty());
    Ok(())
}

#[test]
fn a_link_whose_baseline_update_push_cleared_stays_confirmed(
) -> Result<(), TestError> {
    for order in [adopt("ENG-8"), PendingPushOrder::Create] {
        let fixture = Fixture::new()?;
        let item = LocalItem {
            external_id: Some(ExternalId::new("ENG-7".to_owned())),
            ..fixture.unsynced_item("0001", "Draft one")?
        };
        let tracker = two_issues();
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = relinking(&fixture, &tracker, &author, &item, order)?;

        let failure = failure_for(&report, "0001");
        assert_eq!(failure.class, FailureClass::OrderRefused);
        assert!(
            failure
                .cause
                .starts_with("0001 already carries external_id"),
            "{}",
            failure.cause
        );
        assert_nothing_sent(&tracker, &author);
        assert!(author.unlinked.borrow().is_empty());
    }
    Ok(())
}

#[test]
fn a_tracked_adoption_record_is_ignored() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", adopt("ENG-8"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            marker_tracking: FileTracking::Tracked,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    assert_eq!(
        failure_for(&report, "0001").class,
        FailureClass::OrderRefused
    );
    assert!(author.linked.borrow().is_empty());
    Ok(())
}

#[test]
fn a_relink_create_under_pull_only_is_refused() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", PendingPushOrder::Create)]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            direction: SyncDirection::PullOnly,
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    assert_order_refused(
        &failure_for(&report, "0001"),
        SyncOperation::Create,
        "orders settle pending pushes; run without --pull-only",
    );
    assert!(author.unlinked.borrow().is_empty());
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[test]
fn a_relink_adopt_is_refused_while_the_corpus_is_incomplete(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::new(fixture.dir.path());
    let orders = orders(&[("0001", adopt("ENG-8"))]);

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        OrderedRun {
            unusable: vec![work::inventory::Unidentified {
                path: fixture.dir.path().join("0002-broken.md"),
                reason: work::inventory::UnidentifiedReason::Malformed(
                    work::inventory::MalformedCause::UnclosedFence,
                ),
            }],
            ..OrderedRun::over(std::slice::from_ref(&item), &orders)
        },
    )?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.class, FailureClass::Unparseable);
    assert_eq!(failure.operation, SyncOperation::Adopt);
    assert!(author.linked.borrow().is_empty());
    Ok(())
}

#[test]
fn a_link_written_but_not_durable_is_terminal() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let (item, _) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author = RecordingAuthor::faulty(
        fixture.dir.path(),
        AuthorFault::LinkNotDurable,
    );

    let report = relinking(&fixture, &tracker, &author, &item, adopt("ENG-8"))?;

    let failure = failure_for(&report, "0001");
    assert_eq!(failure.operation, SyncOperation::LinkExternalId);
    assert_eq!(failure.class, FailureClass::Terminal);
    Ok(())
}

#[test]
fn a_link_fault_after_the_record_leaves_it_unconfirmed() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let (item, record) = unconfirmed_link(&fixture)?;
    let tracker = two_issues();
    let author =
        RecordingAuthor::faulty(fixture.dir.path(), AuthorFault::LinkFails);

    let report = relinking(&fixture, &tracker, &author, &item, adopt("ENG-8"))?;

    assert_eq!(
        failure_for(&report, "0001").operation,
        SyncOperation::LinkExternalId
    );
    let written = fixture
        .spy
        .content(&record.display().to_string())
        .ok_or("the record was not rewritten")?;
    let rewritten = work_adapters::sync::adoption_records::read(&written)?;
    assert_eq!(rewritten.key, ExternalId::new("ENG-8".to_owned()));
    assert!(rewritten.vouches_for(item.external_id.as_ref()));
    Ok(())
}

fn previewing<'a>(
    corpus: &'a [LocalItem],
    orders: &'a BTreeMap<String, PendingPushOrder>,
) -> OrderedRun<'a> {
    OrderedRun {
        mode: RunMode::Preview,
        ..OrderedRun::over(corpus, orders)
    }
}

fn assert_no_pending_push_touched(fixture: &Fixture) {
    let marker = marker_of(fixture, "0001");
    let pending_push = marker.parent().expect("a pending-push directory");
    let writes = fixture.spy.writes.borrow();
    let removals = fixture.spy.removals.borrow();
    let touched: Vec<&PathBuf> = writes
        .iter()
        .chain(removals.iter())
        .filter(|path| path.starts_with(pending_push))
        .collect();
    assert!(touched.is_empty(), "{touched:?}");
}

#[test]
fn a_preview_reports_each_pending_push_refusal_the_run_would(
) -> Result<(), TestError> {
    for (token, seed, carried_by_another, state) in [
        (
            "marker-unreadable",
            Some("{ not a marker".to_owned()),
            false,
            "the marker could not be read or parsed",
        ),
        (
            "prior-attempt-unknown",
            Some(attempted_marker()),
            false,
            "an earlier create attempted at 1600000000 has an unknown \
             outcome (failure: timed out)",
        ),
        (
            "fingerprint-mismatch",
            Some(mismatched_created_marker()),
            false,
            "the marker records ENG-42 for a different request",
        ),
        (
            "already-written",
            None,
            true,
            "ENG-42 is already carried by work item 0002",
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        match seed {
            Some(content) => seed_marker(&fixture, "0001", &content),
            None => seed_created_marker(&fixture, &item, "ENG-42"),
        }
        let mut corpus = vec![item];
        if carried_by_another {
            corpus.push(LocalItem {
                id: "0002".to_owned(),
                path: fixture.dir.path().join("0002.md"),
                external_id: Some(ExternalId::new("ENG-42".to_owned())),
            });
        }
        let tracker = RecordingTracker::holding(Vec::new());
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            previewing(&corpus, &BTreeMap::new()),
        )?;

        let ApplyError::PendingPushRefused { reason, detail, .. } =
            create_from_local_failure(&report)
        else {
            panic!("{token}: expected a pending-push refusal");
        };
        assert_eq!(reason.token(), token);
        assert_eq!(
            *detail,
            format!(
                "{state} (marker {})",
                marker_of(&fixture, "0001").display()
            )
        );
        assert_eq!(
            create_from_local_failure(&report).class(),
            FailureClass::Terminal
        );
        assert_nothing_sent(&tracker, &author);
        assert_no_pending_push_touched(&fixture);
    }
    Ok(())
}

#[test]
fn a_preview_distrusts_a_marker_as_the_run_does() -> Result<(), TestError> {
    for (tracking, key, cause) in [
        (
            FileTracking::Tracked,
            "ENG-5",
            "marker is tracked by version control",
        ),
        (
            FileTracking::Unknown,
            "ENG-5",
            "marker is tracked by version control",
        ),
        (
            FileTracking::Untracked,
            "../last-sync",
            "marker records a key that is not a jira key",
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        seed_created_marker_keyed_raw(&fixture, &item, key);
        let tracker = RecordingTracker::holding(Vec::new());
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun {
                marker_tracking: tracking,
                ..previewing(std::slice::from_ref(&item), &BTreeMap::new())
            },
        )?;

        let (reason, shown) = pending_push_refusal(&report);
        assert_eq!(reason, "marker-unreadable");
        assert!(shown.contains(cause), "{shown}");
        assert_nothing_sent(&tracker, &author);
        assert_no_pending_push_touched(&fixture);
    }
    Ok(())
}

#[test]
fn a_preview_defers_a_reuse_while_the_corpus_is_incomplete(
) -> Result<(), TestError> {
    for (reason, class) in [
        (
            work::inventory::UnidentifiedReason::Malformed(
                work::inventory::MalformedCause::UnclosedFence,
            ),
            FailureClass::Unparseable,
        ),
        (
            work::inventory::UnidentifiedReason::Unreadable(
                "Permission denied".to_owned(),
            ),
            FailureClass::Retryable,
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        seed_created_marker(&fixture, &item, "ENG-42");
        let tracker = RecordingTracker::holding(Vec::new());
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            OrderedRun {
                unusable: vec![work::inventory::Unidentified {
                    path: fixture.dir.path().join("0002-broken.md"),
                    reason,
                }],
                ..previewing(std::slice::from_ref(&item), &BTreeMap::new())
            },
        )?;

        let error = create_from_local_failure(&report);
        assert!(
            matches!(error, ApplyError::CorpusIncomplete { .. }),
            "{error:?}"
        );
        assert_eq!(error.class(), class);
        assert_eq!(error.operation(), SyncOperation::LinkExternalId);
        assert!(error.cause().contains("ENG-42"), "{error}");
        assert_nothing_sent(&tracker, &author);
        assert_no_pending_push_touched(&fixture);
    }
    Ok(())
}

#[test]
fn a_preview_reports_an_unusable_create_the_run_would() -> Result<(), TestError>
{
    for (content, operation) in [
        (&[0xff, 0xfe, b'\n'][..], SyncOperation::ReadLocal),
        (
            &b"---\nid: \"0001\"\ntitle: Draft\n"[..],
            SyncOperation::ParseLocal,
        ),
    ] {
        let fixture = Fixture::new()?;
        let item = fixture.unsynced_item("0001", "Draft one")?;
        std::fs::write(&item.path, content)?;
        let tracker = RecordingTracker::holding(Vec::new());
        let author = RecordingAuthor::new(fixture.dir.path());

        let report = run_ordered(
            &fixture,
            &tracker,
            &author,
            previewing(std::slice::from_ref(&item), &BTreeMap::new()),
        )?;

        let error = create_from_local_failure(&report);
        assert_eq!(error.class(), FailureClass::Unparseable, "{error}");
        assert_eq!(error.operation(), operation, "{error}");
        assert_nothing_sent(&tracker, &author);
        assert_no_pending_push_touched(&fixture);
    }
    Ok(())
}

#[test]
fn a_preview_reports_a_work_file_the_run_could_not_read(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    std::fs::remove_file(&item.path)?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        previewing(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let error = create_from_local_failure(&report);
    assert_eq!(error.class(), FailureClass::Retryable, "{error}");
    assert_eq!(error.operation(), SyncOperation::ReadLocal, "{error}");
    assert_nothing_sent(&tracker, &author);
    assert_no_pending_push_touched(&fixture);
    Ok(())
}

#[test]
fn a_preview_reports_an_id_that_cannot_name_a_marker() -> Result<(), TestError>
{
    let fixture = Fixture::new()?;
    let item = LocalItem {
        id: "../last-sync".to_owned(),
        ..fixture.unsynced_item("0001", "Draft one")?
    };
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        previewing(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let ApplyError::Io {
        operation, detail, ..
    } = create_from_local_failure(&report)
    else {
        panic!("an unsafe id is a local failure");
    };
    assert_eq!(*operation, SyncOperation::MarkerWrite);
    assert_eq!(detail, "id cannot name a pending-push marker");
    assert_nothing_sent(&tracker, &author);
    assert_no_pending_push_touched(&fixture);
    Ok(())
}

#[test]
fn a_previewed_reusable_marker_reports_no_failure() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-42");
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report = run_ordered(
        &fixture,
        &tracker,
        &author,
        previewing(std::slice::from_ref(&item), &BTreeMap::new()),
    )?;

    let row = only_row(&report, "0001");
    assert_eq!(row.planned.action(), Action::CreateFromLocal);
    assert!(matches!(row.outcome, ItemOutcome::NotApplied));
    assert!(fixture.spy.writes.borrow().is_empty());
    assert!(fixture.spy.removals.borrow().is_empty());
    assert_nothing_sent(&tracker, &author);
    Ok(())
}

#[derive(Debug, Clone, Copy)]
enum RefusedMarker {
    Attempted,
    Mismatched,
}

impl RefusedMarker {
    const ALL: [Self; 2] = [Self::Attempted, Self::Mismatched];

    fn seed(self, fixture: &Fixture) {
        match self {
            Self::Attempted => {
                seed_attempted_marker(fixture, "0001");
            }
            Self::Mismatched => {
                seed_marker(fixture, "0001", &mismatched_created_marker());
            }
        }
    }
}

#[test]
fn a_preview_leaves_an_ordered_create_to_its_order() -> Result<(), TestError> {
    for refused in RefusedMarker::ALL {
        for order in [adopt("ENG-7"), PendingPushOrder::Create] {
            let fixture = Fixture::new()?;
            let item = fixture.unsynced_item("0001", "Draft one")?;
            refused.seed(&fixture);
            let tracker = RecordingTracker::holding(vec![keyed(
                "ENG-7",
                "Draft one\nBody\n",
            )]);
            let author = RecordingAuthor::new(fixture.dir.path());
            let orders = orders(&[("0001", order.clone())]);

            let report = run_ordered(
                &fixture,
                &tracker,
                &author,
                previewing(std::slice::from_ref(&item), &orders),
            )?;

            let row = only_row(&report, "0001");
            assert!(
                matches!(row.outcome, ItemOutcome::NotApplied),
                "{refused:?} under {order:?}"
            );
            let adopted: Vec<&str> = report
                .adoptions
                .iter()
                .map(|adoption| adoption.key.as_str())
                .collect();
            let expected: &[&str] =
                if matches!(order, PendingPushOrder::Adopt(_)) {
                    &["ENG-7"]
                } else {
                    &[]
                };
            assert_eq!(adopted, expected, "{refused:?} under {order:?}");
            assert_nothing_sent(&tracker, &author);
            assert_no_pending_push_touched(&fixture);
        }
    }
    Ok(())
}

#[derive(Debug, Clone, Copy)]
enum OrderedShape {
    AdoptingCreate,
    RecreatingCreate,
    Relink,
}

impl OrderedShape {
    const ALL: [Self; 3] =
        [Self::AdoptingCreate, Self::RecreatingCreate, Self::Relink];

    fn item(self, fixture: &Fixture) -> Result<LocalItem, TestError> {
        match self {
            Self::Relink => Ok(unconfirmed_link(fixture)?.0),
            Self::AdoptingCreate | Self::RecreatingCreate => {
                Ok(fixture.unsynced_item("0001", "Draft one")?)
            }
        }
    }

    fn order(self) -> PendingPushOrder {
        match self {
            Self::AdoptingCreate => adopt("ENG-7"),
            Self::RecreatingCreate => PendingPushOrder::Create,
            Self::Relink => adopt("ENG-8"),
        }
    }

    fn row(self, report: &RunReport) -> &ReportedItem {
        match self {
            Self::Relink => relink_row(report),
            Self::AdoptingCreate | Self::RecreatingCreate => {
                only_row(report, "0001")
            }
        }
    }
}

#[test]
fn an_ordered_work_file_with_an_unclosed_fence_fails_only_on_the_run(
) -> Result<(), TestError> {
    for shape in OrderedShape::ALL {
        for mode in [RunMode::Preview, RunMode::Apply] {
            let fixture = Fixture::new()?;
            let item = shape.item(&fixture)?;
            std::fs::write(&item.path, "---\nid: \"0001\"\ntitle: Draft\n")?;
            let tracker = two_issues();
            let author = RecordingAuthor::new(fixture.dir.path());
            let orders = orders(&[("0001", shape.order())]);

            let report = run_ordered(
                &fixture,
                &tracker,
                &author,
                OrderedRun {
                    mode,
                    ..OrderedRun::over(std::slice::from_ref(&item), &orders)
                },
            )?;

            let outcome = &shape.row(&report).outcome;
            if matches!(mode, RunMode::Preview) {
                assert!(
                    matches!(outcome, ItemOutcome::NotApplied),
                    "{shape:?}"
                );
            } else {
                let error = match outcome {
                    ItemOutcome::Failed(error) => Some(error),
                    _ => None,
                }
                .expect("the run fails the work file");
                assert_eq!(
                    error.class(),
                    FailureClass::Unparseable,
                    "{shape:?}: {error}"
                );
                assert_eq!(
                    error.operation(),
                    SyncOperation::ParseLocal,
                    "{shape:?}: {error}"
                );
            }
            assert_nothing_sent(&tracker, &author);
            assert_no_pending_push_touched(&fixture);
        }
    }
    Ok(())
}

/// Each dossier with its file's modification time reduced to whether it was
/// read, so dossiers from fixtures written moments apart compare equal.
fn dossier_shapes(report: &RunReport) -> Vec<ConflictDossier> {
    report
        .dossiers
        .iter()
        .map(|dossier| ConflictDossier {
            local_modified: dossier.local_modified.map(|_| 0),
            ..dossier.clone()
        })
        .collect()
}

#[test]
fn a_preview_leaves_a_relink_to_its_order() -> Result<(), TestError> {
    let preview_of =
        |refused: Option<RefusedMarker>| -> Result<RunReport, TestError> {
            let fixture = Fixture::new()?;
            let (item, _) = unconfirmed_link(&fixture)?;
            if let Some(refused) = refused {
                refused.seed(&fixture);
            }
            let tracker = two_issues();
            let author = RecordingAuthor::new(fixture.dir.path());
            let orders = orders(&[("0001", adopt("ENG-8"))]);
            let report = run_ordered(
                &fixture,
                &tracker,
                &author,
                previewing(std::slice::from_ref(&item), &orders),
            )?;
            assert_nothing_sent(&tracker, &author);
            assert_no_pending_push_touched(&fixture);
            Ok(report)
        };
    let unmarked = preview_of(None)?;

    for refused in RefusedMarker::ALL {
        let report = preview_of(Some(refused))?;

        let row = relink_row(&report);
        assert!(
            matches!(row.outcome, ItemOutcome::NotApplied),
            "{refused:?}"
        );
        assert_eq!(
            dossier_shapes(&report),
            dossier_shapes(&unmarked),
            "{refused:?}"
        );
    }
    Ok(())
}

fn dotted_item(fixture: &Fixture) -> Result<LocalItem, TestError> {
    let item = fixture.unsynced_item("0001", "Draft one")?;
    std::fs::write(
        &item.path,
        "---\nid: \"0001\"\ntitle: \"Draft one\"\nkind: task\n---\n\n\
         Published to crates.io first.\n",
    )?;
    Ok(item)
}

#[test]
fn a_create_with_nothing_to_settle_carries_both_notices(
) -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = dotted_item(&fixture)?;
    let tracker = RecordingTracker::rewriting(
        Vec::new(),
        tracker_test_support::Rewrite::AutolinkDottedTokens,
    );
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    assert_eq!(row.notice, Some(CreateNotice::NothingToSettle));
    let rewrite = row.rewrite.as_ref().expect("the create was rewritten");
    assert_eq!(rewrite.path, item.path);
    assert_eq!(
        rewrite.lines.lines[0].stored,
        "Published to [crates.io](<http://crates.io>) first."
    );
    assert!(report.failures().next().is_none());
    Ok(())
}

#[test]
fn a_faithful_create_is_not_noticed() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = dotted_item(&fixture)?;
    let tracker = RecordingTracker::holding(Vec::new());
    let author = RecordingAuthor::new(fixture.dir.path());

    let report =
        creating(&fixture, &tracker, &author, std::slice::from_ref(&item))?;

    assert_eq!(local_create_row(&report, "0001").rewrite, None);
    Ok(())
}

#[test]
fn a_reused_create_is_judged() -> Result<(), TestError> {
    let fixture = Fixture::new()?;
    let item = fixture.unsynced_item("0001", "Draft one")?;
    seed_created_marker(&fixture, &item, "ENG-42");
    let tracker = RecordingTracker::holding(vec![(
        ExternalId::new("ENG-42".to_owned()),
        issue("Draft one\n[Body](<http://bo.dy>)"),
    )]);

    let report = run_create_from_local_with(
        &fixture,
        &item,
        &tracker,
        (&Spy::default(), &Spy::default()),
        AuthorFault::None,
    );

    let row = local_create_row(&report, "0001");
    assert!(matches!(row.outcome, ItemOutcome::Applied));
    let rewrite = row.rewrite.as_ref().expect("the create was rewritten");
    assert_eq!(rewrite.lines.lines[0].stored, "[Body](<http://bo.dy>)");
    Ok(())
}
