//! The whole-corpus run: the write bounds, preview's no-write guarantee,
//! and the finalise bookkeeping.
//!
//! Items live on real files because `run` and `ItemSnapshot` read them
//! through `std::fs`; only the baseline goes through the injected reader
//! and writer, which is what lets a spy count writes.
#![allow(clippy::expect_used, clippy::unwrap_used, clippy::panic)]

mod support;

use corpus_adapters::CommonMarkBody;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

use corpus::store::StoreError;
use jira_client::JiraBodyDialect;
use tracker::ExternalId;
use tracker::PlainDialect;
use tracker::RemoteIssue;
use tracker::RemoteTimestamp;
use tracker_test_support::Call;
use tracker_test_support::RecordingTracker;
use work::sync::Dirtiness;
use work::sync::LegacyHashes;
use work::sync::Resolution;
use work::sync::SyncDirection;
use work::sync::SyncState;
use work_adapters::sync::baseline::Entry;
use work_adapters::sync::baseline_store::BaselineStore;
use work_adapters::sync::digest;
use work_adapters::sync::fetch::LocalItem;
use work_adapters::sync::fetch::RetrievalStrategy;
use work_adapters::sync::fetch::WorkingCopyStatus;
use work_adapters::sync::report::Finalisation;
use work_adapters::sync::run::render_dossier;
use work_adapters::sync::run::run;
use work_adapters::sync::run::DiscoveryStatus;
use work_adapters::sync::run::DossierRender;
use work_adapters::sync::run::ItemOutcome;
use work_adapters::sync::run::ItemSelection;
use work_adapters::sync::run::RunError;
use work_adapters::sync::run::RunMode;
use work_adapters::sync::run::RunReport;
use work_adapters::sync::run::SyncPorts;
use work_adapters::sync::run::SyncRequest;
use work_adapters::sync::run::UnrenderableReason;
use work_adapters::sync::test_support::entry_of;
use work_adapters::sync::test_support::MemoryFiles;

type TestError = Box<dyn std::error::Error>;

const BASELINE_PATH: &str = "/baseline/last-sync.json";
const STAMP: &str = "2026-06-01T00:00:00Z";
const MOVED_STAMP: &str = "2026-07-01T00:00:00Z";

struct AlwaysClean;

impl WorkingCopyStatus for AlwaysClean {
    fn is_dirty(&self, _path: &Path) -> Dirtiness {
        Dirtiness::Clean
    }
}

struct AlwaysDirty;

impl WorkingCopyStatus for AlwaysDirty {
    fn is_dirty(&self, _path: &Path) -> Dirtiness {
        Dirtiness::Dirty
    }
}

/// A `LocalAuthor` the create-free scenarios never invoke: an empty discovery
/// and no unsynced items mean neither create path runs.
struct UnusedAuthor;

impl work_adapters::sync::create::LocalAuthor for UnusedAuthor {
    fn author_from_remote(
        &self,
        _issue: &work_adapters::sync::create::DiscoveredIssue,
    ) -> Result<
        work_adapters::sync::create::AuthoredLocal,
        work_adapters::sync::create::AuthorError,
    > {
        panic!("no scenario in this suite authors from a discovered issue")
    }

    fn link_external_id(
        &self,
        _path: &Path,
        _external_id: &ExternalId,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        panic!("no scenario in this suite links an external id")
    }
}

struct FixedClock(u64);

impl work::sync::RunClock for FixedClock {
    fn run_start_epoch(&self) -> Result<u64, kernel::Error> {
        Ok(self.0)
    }
}

fn item_content(id: &str) -> String {
    format!("---\nstatus: ready\nexternal_id: \"{id}\"\n---\n\nBody text\n")
}

const fn projected_body() -> &'static str {
    "Title\nRemote body\n"
}

/// One item whose remote side has moved and whose local side has not, so it
/// classifies `remotely-modified` and — clean, bidirectional — decides
/// `Pull`.
fn pullable(
    dir: &Path,
    index: usize,
) -> Result<(LocalItem, (ExternalId, RemoteIssue), String), TestError> {
    let id = format!("{index:04}");
    let external = ExternalId::new(format!("ENG-{index}"));
    let path = dir.join(format!("{id}.md"));
    std::fs::write(&path, item_content(external.as_str()))?;

    let local_hash = digest::local(&item_content(external.as_str()))?;
    let entry = format!(
        "\"{id}\":{{\"remote_updated_at\":\"{STAMP}\",\"remote_hash\":\"stale\",\"local_hash\":\"{local_hash}\"}}"
    );
    let issue = RemoteIssue {
        key: external.clone(),
        updated: RemoteTimestamp::Reported(MOVED_STAMP.to_owned()),
        body: projected_body().to_owned(),
    };
    Ok((
        LocalItem {
            id,
            path,
            external_id: Some(external.clone()),
        },
        (external, issue),
        entry,
    ))
}

/// One item whose local title and body have moved and whose remote side is
/// proven unchanged, so it classifies `locally-modified` and decides `Push`.
fn pushable(
    dir: &Path,
    index: usize,
) -> Result<(LocalItem, (ExternalId, RemoteIssue), String), TestError> {
    let id = format!("{index:04}");
    let external = ExternalId::new(format!("ENG-{index}"));
    let path = dir.join(format!("{id}.md"));
    std::fs::write(&path, item_content(external.as_str()))?;

    let recorded = format!(
        "---\ntitle: Earlier title\nstatus: ready\n\
         external_id: \"{external}\"\n---\n\nEarlier body\n"
    );
    let entry = support::split_entry(
        &id,
        &PlainDialect,
        &recorded,
        projected_body(),
        STAMP,
    );
    let issue = RemoteIssue {
        key: external.clone(),
        updated: RemoteTimestamp::Reported(STAMP.to_owned()),
        body: projected_body().to_owned(),
    };
    Ok((
        LocalItem {
            id,
            path,
            external_id: Some(external.clone()),
        },
        (external, issue),
        entry,
    ))
}

fn baseline_document(entries: &[String]) -> String {
    format!("{{\"timestamp\":0,\"items\":{{{}}}}}\n", entries.join(","))
}

struct Scenario {
    items: Vec<LocalItem>,
    tracker: RecordingTracker,
    spy: MemoryFiles,
    dir: tempfile::TempDir,
}

fn scenario(pulls: usize, pushes: usize) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let mut items = Vec::new();
    let mut issues = Vec::new();
    let mut entries = Vec::new();

    for index in 0..pulls {
        let (item, issue, entry) = pullable(dir.path(), index + 1)?;
        items.push(item);
        issues.push(issue);
        entries.push(entry);
    }
    for index in 0..pushes {
        let (item, issue, entry) = pushable(dir.path(), 100 + index)?;
        items.push(item);
        issues.push(issue);
        entries.push(entry);
    }

    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&entries));

    Ok(Scenario {
        items,
        tracker: RecordingTracker::holding(issues),
        spy,
        dir,
    })
}

static NO_PENDING_PUSH_ORDERS: BTreeMap<String, work::sync::PendingPushOrder> =
    BTreeMap::new();

#[allow(clippy::too_many_arguments)]
fn request<'a>(
    corpus: &'a [LocalItem],
    inventory: &'a work::inventory::CorpusInventory,
    selection: ItemSelection<'a>,
    resolutions: &'a BTreeMap<String, Resolution>,
    integrations_root: &'a Path,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> SyncRequest<'a> {
    SyncRequest {
        corpus,
        inventory,
        selection,
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions,
        pending_push_orders: &NO_PENDING_PUSH_ORDERS,
        max_pulls: tracker::Ceiling::Bounded(max_pulls),
        max_pushes: tracker::Ceiling::Bounded(max_pushes),
        mode,
        integrations_root,
        integration: "jira",
        promote: true,
        scope: tracker::SearchScope::default(),
    }
}

fn execute(
    scenario: &Scenario,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> Result<work_adapters::sync::run::RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let resolutions = BTreeMap::new();
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    run(
        &ports,
        &mut store,
        &request(
            &scenario.items,
            &inventory,
            ItemSelection::All,
            &resolutions,
            scenario.dir.path(),
            max_pulls,
            max_pushes,
            mode,
        ),
    )
}

/// A run with the write bounds given as `Ceiling`s, so a test can exercise
/// `Unlimited` and a raw `Bounded(0)` the `usize` helpers cannot express.
fn execute_ceilings(
    scenario: &Scenario,
    max_pulls: tracker::Ceiling,
    max_pushes: tracker::Ceiling,
    mode: RunMode,
) -> Result<work_adapters::sync::run::RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let resolutions = BTreeMap::new();
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    let mut req = request(
        &scenario.items,
        &inventory,
        ItemSelection::All,
        &resolutions,
        scenario.dir.path(),
        0,
        0,
        mode,
    );
    req.max_pulls = max_pulls;
    req.max_pushes = max_pushes;
    run(&ports, &mut store, &req)
}

fn execute_targeted(
    scenario: &Scenario,
    targeted: &[LocalItem],
    direction: SyncDirection,
    max_pulls: usize,
    max_pushes: usize,
    mode: RunMode,
) -> Result<work_adapters::sync::run::RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let resolutions = BTreeMap::new();
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    let mut req = request(
        &scenario.items,
        &inventory,
        ItemSelection::Targeted {
            items: targeted,
            pull_ids: &[],
        },
        &resolutions,
        scenario.dir.path(),
        max_pulls,
        max_pushes,
        mode,
    );
    req.direction = direction;
    run(&ports, &mut store, &req)
}

/// A per-item projection stable enough to compare a targeted run's outcome
/// for one item against the same item's outcome in a full sync. `ReportedItem`
/// derives no `PartialEq`, so this reduces it to comparable fragments.
fn project_item(report: &RunReport, id: &str) -> Option<(String, String)> {
    report
        .reported
        .iter()
        .find(|item| item.planned.id() == id)
        .map(|item| {
            let outcome = match &item.outcome {
                ItemOutcome::Applied => "applied".to_owned(),
                ItemOutcome::NotApplied => "not-applied".to_owned(),
                ItemOutcome::UnsupportedRecipe => {
                    "unsupported-recipe".to_owned()
                }
                ItemOutcome::Failed(error) => format!("failed:{error:?}"),
            };
            (
                format!(
                    "{:?}/{:?}",
                    item.planned.action(),
                    item.planned.state()
                ),
                outcome,
            )
        })
}

/// A run at a chosen epoch over a persistent spy, so a sequence of runs shares
/// one baseline document — the watermark scenarios need "run at E1, then E2,
/// then E3 against one baseline".
fn run_with<'a>(
    spy: &MemoryFiles,
    tracker: &RecordingTracker,
    dir: &Path,
    corpus: &'a [LocalItem],
    selection: ItemSelection<'a>,
    epoch: u64,
) -> Result<RunReport, RunError> {
    run_in_mode(spy, tracker, dir, corpus, selection, epoch, RunMode::Apply)
}

fn run_in_mode<'a>(
    spy: &MemoryFiles,
    tracker: &RecordingTracker,
    dir: &Path,
    corpus: &'a [LocalItem],
    selection: ItemSelection<'a>,
    epoch: u64,
    mode: RunMode,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(epoch);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(PathBuf::from(BASELINE_PATH), spy, spy);
    let resolutions = BTreeMap::new();
    let request = SyncRequest {
        corpus,
        inventory: &work_adapters::sync::fetch::inventory_of(corpus),
        selection,
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode,
        integrations_root: dir,
        integration: "jira",
        promote: true,
        scope: tracker::SearchScope::default(),
    };
    run(&ports, &mut store, &request)
}

fn mtime_secs(path: &Path) -> Result<u64, TestError> {
    Ok(path
        .metadata()?
        .modified()?
        .duration_since(std::time::UNIX_EPOCH)?
        .as_secs())
}

#[test]
fn a_targeted_run_does_not_bury_a_non_targeted_local_edit(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;

    let a_external = ExternalId::new("ENG-1".to_owned());
    let a_path = dir.path().join("0001.md");
    let a_content = item_content(a_external.as_str());
    std::fs::write(&a_path, &a_content)?;
    let a_hash = digest::local(&a_content)?;
    let a_entry = format!(
        "\"0001\":{{\"remote_updated_at\":\"{STAMP}\",\"remote_hash\":\"h\",\"local_hash\":\"{a_hash}\",\"local_synced_at\":0}}"
    );

    let (b_item, b_issue, b_entry) = pullable(dir.path(), 2)?;

    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[a_entry, b_entry]));
    let tracker = RecordingTracker::holding(vec![
        (
            a_external.clone(),
            RemoteIssue {
                key: a_external.clone(),
                updated: RemoteTimestamp::Reported(STAMP.to_owned()),
                body: projected_body().to_owned(),
            },
        ),
        b_issue,
    ]);

    let corpus = vec![
        LocalItem {
            id: "0001".to_owned(),
            path: a_path.clone(),
            external_id: Some(a_external),
        },
        b_item,
    ];

    let m0 = mtime_secs(&a_path)?;
    run_with(
        &spy,
        &tracker,
        dir.path(),
        &corpus,
        ItemSelection::All,
        m0 - 100,
    )
    .map_err(|_| "the first full sync must proceed")?;

    std::fs::write(
        &a_path,
        "---\nstatus: ready\nexternal_id: \"ENG-1\"\n---\n\nEdited body\n",
    )?;
    let m1 = mtime_secs(&a_path)?;
    run_with(
        &spy,
        &tracker,
        dir.path(),
        &corpus,
        ItemSelection::Targeted {
            items: std::slice::from_ref(&corpus[1]),
            pull_ids: &[],
        },
        m1 + 100,
    )
    .map_err(|_| "the targeted sync must proceed")?;

    let report = run_with(
        &spy,
        &tracker,
        dir.path(),
        &corpus,
        ItemSelection::All,
        m1 + 200,
    )
    .map_err(|_| "the final full sync must proceed")?;

    let a = report
        .reported
        .iter()
        .find(|item| item.planned.id() == "0001")
        .expect("A is reconciled by the final full sync");
    assert_eq!(
        a.planned.state(),
        SyncState::LocallyModified,
        "the targeted run must not advance A's watermark past its edit, so \
         the later full sync still detects the local change"
    );
    Ok(())
}

#[test]
fn an_indeterminate_items_watermark_is_left_unadvanced() -> Result<(), TestError>
{
    let dir = tempfile::tempdir()?;
    let external = ExternalId::new("ENG-1".to_owned());
    let path = dir.path().join("0001.md");
    std::fs::write(&path, item_content(external.as_str()))?;

    let entry = "\"0001\":{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\"remote_hash\":\"h\",\"local_hash\":\"stale\",\"local_synced_at\":500}";
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry.to_owned()]));
    let scenario = Scenario {
        items: vec![LocalItem {
            id: "0001".to_owned(),
            path,
            external_id: Some(external.clone()),
        }],
        tracker: RecordingTracker::truncating(Vec::new(), vec![external]),
        spy,
        dir,
    };

    let report = execute(&scenario, 25, 25, RunMode::Apply).map_err(|_| {
        "an indeterminate item is not a write, so bounds cannot refuse it"
    })?;
    assert_eq!(report.reported[0].planned.state(), SyncState::Indeterminate);

    assert_eq!(
        synced_at(&scenario.spy, "0001"),
        Some(500),
        "an indeterminate item keeps its watermark, so a later run still \
         detects a pre-existing local edit"
    );
    Ok(())
}

#[test]
fn a_cap_hit_keyed_read_aborts_the_sync_with_zero_writes(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let external = ExternalId::new("ENG-1".to_owned());
    let path = dir.path().join("0001.md");
    std::fs::write(&path, item_content(external.as_str()))?;

    let entry = "\"0001\":{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\"remote_hash\":\"h\",\"local_hash\":\"stale\",\"local_synced_at\":500}";
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry.to_owned()]));
    let issue = RemoteIssue {
        key: external.clone(),
        updated: RemoteTimestamp::Reported("2026-06-01T00:00:00Z".to_owned()),
        body: projected_body().to_owned(),
    };
    let scenario = Scenario {
        items: vec![LocalItem {
            id: "0001".to_owned(),
            path: path.clone(),
            external_id: Some(external.clone()),
        }],
        tracker: RecordingTracker::capping_keyed_read(vec![(external, issue)]),
        spy,
        dir,
    };

    let result = execute(&scenario, 25, 25, RunMode::Apply);

    assert!(
        matches!(result, Err(RunError::KeyedReadCapped)),
        "a capped keyed read aborts the whole run"
    );
    assert!(
        scenario.spy.content(&path).is_none(),
        "the abort happens before any write"
    );
    Ok(())
}

#[test]
fn a_transient_keyed_read_degrades_to_indeterminate_and_proceeds(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let external = ExternalId::new("ENG-1".to_owned());
    let path = dir.path().join("0001.md");
    std::fs::write(&path, item_content(external.as_str()))?;

    let entry = "\"0001\":{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\"remote_hash\":\"h\",\"local_hash\":\"stale\",\"local_synced_at\":500}";
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry.to_owned()]));
    let scenario = Scenario {
        items: vec![LocalItem {
            id: "0001".to_owned(),
            path,
            external_id: Some(external),
        }],
        tracker: RecordingTracker::transient_keyed_read(Vec::new()),
        spy,
        dir,
    };

    let report = execute(&scenario, 25, 25, RunMode::Apply).map_err(|_| {
        "a transient keyed read is not a write, so it must not abort the run"
    })?;

    assert_eq!(report.reported[0].planned.state(), SyncState::Indeterminate);
    assert!(
        report.keyed_read_budget_limited,
        "a transient keyed read surfaces a soft budget-limited signal"
    );
    Ok(())
}

#[test]
fn a_targeted_run_reconciles_only_the_named_item() -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;
    let before =
        ["0001", "0003"].map(|id| entry_of(&scenario.spy, BASELINE_PATH, id));
    let targeted = std::slice::from_ref(&scenario.items[1]);

    let report = execute_targeted(
        &scenario,
        targeted,
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a single targeted pull within bounds must proceed")?;

    assert_eq!(report.reported.len(), 1, "only the named item is reported");
    assert_eq!(report.reported[0].planned.id(), "0002");
    assert!(
        scenario.spy.content(&scenario.items[0].path).is_none(),
        "a non-targeted item must not be written"
    );
    assert!(
        scenario.spy.content(&scenario.items[2].path).is_none(),
        "a non-targeted item must not be written"
    );

    assert!(before.iter().all(Option::is_some));
    assert_eq!(
        ["0001", "0003"].map(|id| entry_of(&scenario.spy, BASELINE_PATH, id)),
        before,
        "a non-targeted entry is left exactly as the last run set it"
    );
    Ok(())
}

#[test]
fn a_targeted_run_suppresses_discovery_and_never_searches(
) -> Result<(), TestError> {
    let scenario = scenario(2, 0)?;
    let targeted = std::slice::from_ref(&scenario.items[0]);

    let report = execute_targeted(
        &scenario,
        targeted,
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a targeted run within bounds must proceed")?;

    assert_eq!(report.discovery, DiscoveryStatus::SkippedTargeted);
    assert!(
        !scenario
            .tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Search { .. })),
        "a targeted run must not search for untracked issues"
    );
    Ok(())
}

#[test]
fn a_targeted_push_only_run_reports_targeted_not_push_only(
) -> Result<(), TestError> {
    let scenario = scenario(0, 1)?;
    let targeted = std::slice::from_ref(&scenario.items[0]);

    let report = execute_targeted(
        &scenario,
        targeted,
        SyncDirection::PushOnly,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a targeted push-only run within bounds must proceed")?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::SkippedTargeted,
        "targeting takes precedence over the push-only skip"
    );
    Ok(())
}

#[test]
fn a_targeted_item_reconciles_exactly_as_it_would_in_a_full_sync(
) -> Result<(), TestError> {
    let full_scenario = scenario(2, 1)?;
    let full = execute(&full_scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "the full sync within bounds must proceed")?;

    let targeted_scenario = scenario(2, 1)?;
    let targeted = std::slice::from_ref(&targeted_scenario.items[1]);
    let scoped = execute_targeted(
        &targeted_scenario,
        targeted,
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "the targeted sync within bounds must proceed")?;

    assert_eq!(
        project_item(&scoped, "0002"),
        project_item(&full, "0002"),
        "the named item reconciles identically whether targeted or in a \
         full sync"
    );
    Ok(())
}

#[test]
fn a_targeted_run_does_not_create_a_non_targeted_unsynced_draft(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let draft_path = dir.path().join("0001.md");
    std::fs::write(&draft_path, "---\nstatus: ready\n---\n\nDraft\n")?;
    let draft = LocalItem {
        id: "0001".to_owned(),
        path: draft_path,
        external_id: None,
    };
    let (pushable_item, issue, entry) = pushable(dir.path(), 100)?;

    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry]));
    let scenario = Scenario {
        items: vec![draft, pushable_item],
        tracker: RecordingTracker::holding(vec![issue]),
        spy,
        dir,
    };
    let targeted = std::slice::from_ref(&scenario.items[1]);

    execute_targeted(
        &scenario,
        targeted,
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a targeted push within bounds must proceed")?;

    assert!(
        !scenario
            .tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Create { .. })),
        "a targeted run must not issue a non-targeted unsynced draft"
    );
    Ok(())
}

#[test]
fn the_fixtures_classify_as_intended() -> Result<(), TestError> {
    let scenario = scenario(2, 1)?;
    let report = execute(&scenario, 25, 25, RunMode::Preview)
        .map_err(|_| "preview must not refuse within the bounds")?;

    let pulls = report
        .reported
        .iter()
        .filter(|item| item.planned.action() == work::sync::Action::Pull)
        .count();
    let pushes = report
        .reported
        .iter()
        .filter(|item| {
            matches!(item.planned.action(), work::sync::Action::Push(_))
        })
        .count();

    assert_eq!(pulls, 2, "two items must decide Pull");
    assert_eq!(pushes, 1, "one item must decide Push");
    Ok(())
}

fn synced_at(spy: &MemoryFiles, id: &str) -> Option<u64> {
    entry_of(spy, BASELINE_PATH, id)
        .as_ref()
        .and_then(Entry::stamps)
        .map(|stamps| stamps.local_synced_at)
}

fn judged_as_preserved(entry: &str) -> String {
    let body = entry.strip_suffix('}').expect("an entry is an object");
    format!("{body},\"rewritten_on_push\":false}}")
}

/// An item whose two sides are as `entry` recorded them.
fn unchanged(
    dir: &Path,
    index: usize,
) -> Result<(LocalItem, (ExternalId, RemoteIssue), String), TestError> {
    let (item, issue, _) = pushable(dir, index)?;
    let content = std::fs::read_to_string(&item.path)?;
    let entry = support::split_entry(
        &item.id,
        &PlainDialect,
        &content,
        projected_body(),
        STAMP,
    );
    Ok((item, issue, entry))
}

fn unchanged_scenario(items: usize) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let mut held = Vec::new();
    let mut issues = Vec::new();
    let mut entries = Vec::new();
    for index in 1..=items {
        let (item, issue, entry) = unchanged(dir.path(), index)?;
        held.push(item);
        issues.push(issue);
        entries.push(judged_as_preserved(&entry));
    }
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&entries));
    Ok(Scenario {
        items: held,
        tracker: RecordingTracker::holding(issues),
        spy,
        dir,
    })
}

#[test]
fn a_full_sync_stamps_only_the_entries_it_records() -> Result<(), TestError> {
    let mut scenario = scenario(2, 1)?;
    let (item, issue, entry) = unchanged(scenario.dir.path(), 50)?;
    let recorded = scenario.spy.content(BASELINE_PATH).expect("a baseline");
    scenario.spy.seed(
        BASELINE_PATH,
        &recorded.replacen("{\"0", &format!("{{{entry},\"0"), 1),
    );
    let mut issues = Vec::new();
    for index in 0..2 {
        issues.push(pullable(scenario.dir.path(), index + 1)?.1);
    }
    issues.push(pushable(scenario.dir.path(), 100)?.1);
    issues.push(issue);
    scenario.tracker = RecordingTracker::holding(issues);
    scenario.items.push(item);

    execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "apply must not refuse within the bounds")?;

    for id in ["0001", "0002", "0100"] {
        assert_eq!(synced_at(&scenario.spy, id), Some(1_700_000_000), "{id}");
    }
    assert_eq!(synced_at(&scenario.spy, "0050"), Some(0));
    Ok(())
}

#[test]
fn a_full_sync_of_unchanged_items_writes_nothing() -> Result<(), TestError> {
    let scenario = unchanged_scenario(2)?;
    let before = scenario.spy.content(BASELINE_PATH);

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a run with nothing to do cannot be refused")?;

    assert_eq!(report.finalisation, Finalisation::Finalised);
    assert!(report
        .reported
        .iter()
        .all(|item| item.planned.state() == SyncState::Synced));
    assert_eq!(scenario.spy.content(BASELINE_PATH), before);
    assert_eq!(scenario.spy.write_count(), 0);
    Ok(())
}

#[test]
fn a_targeted_sync_of_an_unchanged_item_writes_nothing() -> Result<(), TestError>
{
    let scenario = unchanged_scenario(2)?;
    let before = scenario.spy.content(BASELINE_PATH);

    let report = execute_targeted(
        &scenario,
        &scenario.items[..1],
        SyncDirection::Bidirectional,
        25,
        25,
        RunMode::Apply,
    )
    .map_err(|_| "a run with nothing to do cannot be refused")?;

    assert_eq!(report.finalisation, Finalisation::Finalised);
    assert_eq!(scenario.spy.content(BASELINE_PATH), before);
    assert_eq!(scenario.spy.write_count(), 0);
    Ok(())
}

#[test]
fn an_edit_after_a_sync_that_wrote_nothing_is_reported() -> Result<(), TestError>
{
    let scenario = unchanged_scenario(1)?;
    let path = &scenario.items[0].path;
    let run_at = |epoch, mode| {
        run_in_mode(
            &scenario.spy,
            &scenario.tracker,
            scenario.dir.path(),
            &scenario.items,
            ItemSelection::All,
            epoch,
            mode,
        )
        .map_err(|_| "the run must proceed")
    };
    let ahead_of_the_file = mtime_secs(path)? + 100;
    run_at(ahead_of_the_file, RunMode::Apply)?;

    std::fs::write(
        path,
        "---\nstatus: ready\nexternal_id: \"ENG-1\"\n---\n\nEdited body\n",
    )?;
    let report = run_at(ahead_of_the_file, RunMode::Preview)?;

    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::LocallyModified
    );
    Ok(())
}

/// One unchanged item, last synced at `epoch`, whose last push was never
/// judged, so a run has only the verdict to record.
fn unjudged_scenario(epoch: u64) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let (item, issue, entry) = unchanged(dir.path(), 1)?;
    let spy = MemoryFiles::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&[entry.replace(
            "\"local_synced_at\":0",
            &format!("\"local_synced_at\":{epoch}"),
        )]),
    );
    Ok(Scenario {
        items: vec![item],
        tracker: RecordingTracker::holding(vec![issue]),
        spy,
        dir,
    })
}

#[test]
fn a_verdict_keeps_the_time_of_the_last_sync() -> Result<(), TestError> {
    let scenario = unjudged_scenario(7)?;

    execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a verdict is not a write to the tracker")?;

    let judged = entry_of(&scenario.spy, BASELINE_PATH, "0001");
    assert_eq!(judged.map(|entry| entry.awaits_judgement()), Some(false));
    assert_eq!(synced_at(&scenario.spy, "0001"), Some(7));
    Ok(())
}

#[test]
fn preview_reports_the_plan_without_writing_anything() -> Result<(), TestError>
{
    let scenario = scenario(2, 1)?;
    let before = scenario.spy.content(BASELINE_PATH);

    let report = execute(&scenario, 25, 25, RunMode::Preview)
        .map_err(|_| "preview must not refuse within the bounds")?;

    assert_eq!(report.reported.len(), 3);
    assert_eq!(
        scenario.spy.write_count(),
        0,
        "preview must perform no write at all, baseline included"
    );
    assert_eq!(
        report.finalisation,
        Finalisation::NotAttempted,
        "preview must not write the record"
    );
    assert_eq!(
        scenario.spy.content(BASELINE_PATH),
        before,
        "preview must leave the baseline document byte-identical"
    );
    Ok(())
}

#[test]
fn a_plan_exactly_on_the_pull_bound_proceeds() -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;

    let report = execute(&scenario, 3, 25, RunMode::Apply)
        .map_err(|_| "three pulls against a bound of three must proceed")?;

    assert_eq!(report.reported.len(), 3);
    assert_eq!(report.finalisation, Finalisation::Finalised);
    Ok(())
}

#[test]
fn a_plan_one_over_the_pull_bound_is_refused() -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;

    let error = execute(&scenario, 2, 25, RunMode::Apply)
        .err()
        .expect("four-over-bound must refuse");

    match error {
        RunError::Refused {
            pulls,
            pushes,
            max_pulls,
            max_pushes,
            ..
        } => {
            assert_eq!((pulls, max_pulls), (3, tracker::Ceiling::Bounded(2)));
            assert_eq!(
                (pushes, max_pushes),
                (0, tracker::Ceiling::Bounded(25))
            );
        }
        RunError::Read(_)
        | RunError::Internal(_)
        | RunError::DiscoveryIncomplete { .. }
        | RunError::DiscoveryUnconfigured { .. }
        | RunError::RetirementIncomplete { .. }
        | RunError::KeyedReadCapped => {
            panic!("expected Refused, got a read or internal failure")
        }
    }
    Ok(())
}

#[test]
fn a_refusal_happens_before_any_write() -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;
    let before = scenario.spy.content(BASELINE_PATH);

    let _ = execute(&scenario, 2, 25, RunMode::Apply)
        .err()
        .expect("must refuse");

    assert_eq!(
        scenario.spy.write_count(),
        0,
        "a refused run must not write, not even the baseline timestamp"
    );
    assert_eq!(scenario.spy.content(BASELINE_PATH), before);
    Ok(())
}

#[test]
fn a_zero_pull_bound_refuses_every_pull() -> Result<(), TestError> {
    let scenario = scenario(1, 0)?;

    let error = execute(&scenario, 0, 25, RunMode::Apply)
        .err()
        .expect("a zero bound must refuse a single pull");

    assert!(matches!(error, RunError::Refused { pulls: 1, .. }));
    assert_eq!(scenario.spy.write_count(), 0);
    Ok(())
}

#[test]
fn a_configured_max_items_refuses_where_the_default_admits(
) -> Result<(), TestError> {
    let refused = execute_ceilings(
        &scenario(5, 0)?,
        tracker::Ceiling::Bounded(3),
        tracker::Ceiling::Bounded(25),
        RunMode::Apply,
    );
    assert!(matches!(refused, Err(RunError::Refused { pulls: 5, .. })));

    let admitted = execute_ceilings(
        &scenario(5, 0)?,
        tracker::Ceiling::Bounded(25),
        tracker::Ceiling::Bounded(25),
        RunMode::Apply,
    );
    assert!(admitted.is_ok(), "the default 25 admits five pulls");
    Ok(())
}

#[test]
fn max_items_zero_refuses_all_where_unlimited_and_the_default_admit(
) -> Result<(), TestError> {
    let refused = execute_ceilings(
        &scenario(1, 0)?,
        tracker::Ceiling::Bounded(0),
        tracker::Ceiling::Bounded(25),
        RunMode::Apply,
    );
    assert!(matches!(refused, Err(RunError::Refused { pulls: 1, .. })));

    for lift in [tracker::Ceiling::Unlimited, tracker::Ceiling::Bounded(25)] {
        let admitted = execute_ceilings(
            &scenario(1, 0)?,
            lift,
            tracker::Ceiling::Bounded(25),
            RunMode::Apply,
        );
        assert!(admitted.is_ok(), "{lift:?} must admit one pull");
    }
    Ok(())
}

#[test]
fn unlimited_max_items_admits_a_pull_larger_than_the_default(
) -> Result<(), TestError> {
    let over_default = scenario(30, 0)?;
    assert!(matches!(
        execute_ceilings(
            &over_default,
            tracker::Ceiling::Bounded(25),
            tracker::Ceiling::Bounded(25),
            RunMode::Apply,
        ),
        Err(RunError::Refused { pulls: 30, .. }),
    ));

    let admitted = execute_ceilings(
        &scenario(30, 0)?,
        tracker::Ceiling::Unlimited,
        tracker::Ceiling::Bounded(25),
        RunMode::Apply,
    );
    assert!(
        admitted.is_ok(),
        "unlimited lifts the bound past the default"
    );
    Ok(())
}

#[test]
fn an_over_bound_push_count_is_refused() -> Result<(), TestError> {
    let scenario = scenario(0, 2)?;

    let error = execute(&scenario, 25, 1, RunMode::Apply)
        .err()
        .expect("two pushes against a bound of one must refuse");

    match error {
        RunError::Refused {
            pushes, max_pushes, ..
        } => {
            assert_eq!((pushes, max_pushes), (2, tracker::Ceiling::Bounded(1)));
        }
        RunError::Read(_)
        | RunError::Internal(_)
        | RunError::DiscoveryIncomplete { .. }
        | RunError::DiscoveryUnconfigured { .. }
        | RunError::RetirementIncomplete { .. }
        | RunError::KeyedReadCapped => {
            panic!("expected Refused, got a read or internal failure")
        }
    }
    assert_eq!(scenario.spy.write_count(), 0);
    Ok(())
}

#[test]
fn preview_refuses_an_over_bound_plan_rather_than_reporting_it(
) -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;

    let error = execute(&scenario, 2, 25, RunMode::Preview)
        .err()
        .expect("preview must refuse an over-bound plan, not report it");

    assert!(matches!(error, RunError::Refused { pulls: 3, .. }));
    Ok(())
}

#[test]
fn an_applied_pull_writes_the_item_and_advances_the_baseline(
) -> Result<(), TestError> {
    let scenario = scenario(1, 0)?;
    let item_path = scenario.items[0].path.clone();

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a single pull within bounds must proceed")?;

    assert_eq!(
        report.finalisation,
        Finalisation::Finalised,
        "the run must finalise"
    );
    assert!(
        scenario.spy.write_count() >= 1,
        "an applied pull must write the baseline"
    );

    // `pull` writes through the injected `AtomicWrite`, not `std::fs`, so
    // the written content lands in the spy rather than on disk.
    let written = scenario
        .spy
        .content(&item_path)
        .expect("the pulled item must have been written through the writer");
    assert!(
        written.contains("Remote body"),
        "the pulled file must carry the remote's projected body, got: {written}"
    );

    assert_eq!(synced_at(&scenario.spy, "0001"), Some(1_700_000_000));
    Ok(())
}

#[test]
fn a_failed_show_after_a_stamp_change_is_indeterminate_and_writes_nothing(
) -> Result<(), TestError> {
    let mut scenario = scenario(1, 0)?;
    let item = scenario.items[0].clone();
    let external = item.external_id.clone().expect("a tracked item");
    scenario.tracker = std::mem::replace(
        &mut scenario.tracker,
        RecordingTracker::holding(Vec::new()),
    )
    .failing_show(
        external,
        tracker::TrackerError::Retryable {
            detail: "show timed out".to_owned(),
        },
    );

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a single item within bounds must proceed")?;

    assert_eq!(report.reported[0].planned.state(), SyncState::Indeterminate);
    assert_eq!(
        scenario.spy.content(&item.path),
        None,
        "nothing is written over the item"
    );
    Ok(())
}

#[test]
fn an_unresolved_conflict_blanks_its_local_hash_and_still_finalises(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let external = ExternalId::new("ENG-9".to_owned());
    let path = dir.path().join("0009.md");
    std::fs::write(&path, item_content(external.as_str()))?;

    // Both sides changed: a stale local hash and a stale remote hash against
    // a stamp that has moved, so the 2x2 verdict is `conflict`, which
    // bidirectional decides `Prompt`.
    let entry = "\"0009\":{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\"remote_hash\":\"stale\",\"local_hash\":\"stale\",\"local_synced_at\":7}";
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry.to_owned()]));

    let scenario = Scenario {
        items: vec![LocalItem {
            id: "0009".to_owned(),
            path,
            external_id: Some(external.clone()),
        }],
        tracker: RecordingTracker::holding(vec![(
            external.clone(),
            RemoteIssue {
                key: external,
                updated: RemoteTimestamp::Reported(MOVED_STAMP.to_owned()),
                body: projected_body().to_owned(),
            },
        )]),
        spy,
        dir,
    };

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a conflict is not a write, so bounds cannot refuse it")?;

    assert_eq!(report.reported.len(), 1);
    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Prompt
    );
    assert_eq!(
        report.awaiting_human().count(),
        1,
        "an unresolved conflict must be reported as awaiting a human"
    );
    assert_eq!(report.finalisation, Finalisation::Finalised);

    let blanked = entry_of(&scenario.spy, BASELINE_PATH, "0009");
    assert_eq!(
        blanked.as_ref().and_then(Entry::legacy),
        Some(&LegacyHashes {
            local: None,
            remote: Some("stale".to_owned()),
        }),
        "an unreconciled conflict must have its local hash blanked"
    );
    assert_eq!(
        synced_at(&scenario.spy, "0009"),
        Some(7),
        "a blank keeps the time of the last sync"
    );
    Ok(())
}

fn conflict_content(index: usize, title: &str, body: &str) -> String {
    format!(
        "---\nstatus: ready\ntitle: {title}\nexternal_id: \"ENG-{index}\"\n---\n\n{body}"
    )
}

/// A conflicting item: both sides changed against a moved stamp, so it
/// classifies `conflict`, which bidirectional decides `Prompt`. The local
/// file carries `local_body`; the remote issue carries `remote_body`.
fn conflicting(
    dir: &Path,
    index: usize,
    title: &str,
    local_body: &str,
    remote_body: &str,
) -> Result<(LocalItem, (ExternalId, RemoteIssue), String), TestError> {
    let id = format!("{index:04}");
    let external = ExternalId::new(format!("ENG-{index}"));
    let path = dir.join(format!("{id}.md"));
    std::fs::write(&path, conflict_content(index, title, local_body))?;

    let entry = format!(
        "\"{id}\":{{\"remote_updated_at\":\"{STAMP}\",\"remote_hash\":\"stale\",\"local_hash\":\"stale\"}}"
    );
    let issue = RemoteIssue {
        key: external.clone(),
        updated: RemoteTimestamp::Reported(MOVED_STAMP.to_owned()),
        body: remote_body.to_owned(),
    };
    Ok((
        LocalItem {
            id,
            path,
            external_id: Some(external.clone()),
        },
        (external, issue),
        entry,
    ))
}

#[test]
fn a_two_conflict_corpus_builds_a_dossier_per_item_with_bound_values(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let (item_a, issue_a, entry_a) = conflicting(
        dir.path(),
        1,
        "Item one",
        "## Summary\nlocal summary\n## Requirements\nlocal reqs\n",
        "Item one\n## Summary\nremote summary\n## Requirements\nremote reqs\n",
    )?;
    let (item_b, issue_b, entry_b) = conflicting(
        dir.path(),
        2,
        "Item two",
        "## Summary\nlocal only\n",
        "Item two\n## Summary\nremote only\n",
    )?;

    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry_a, entry_b]));
    let scenario = Scenario {
        items: vec![item_a, item_b],
        tracker: RecordingTracker::holding(vec![issue_a, issue_b]),
        spy,
        dir,
    };

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a conflict is not a write, so bounds cannot refuse it")?;

    assert_eq!(report.dossiers.len(), 2, "one dossier per Prompt item");
    let ids: BTreeSet<&str> =
        report.dossiers.iter().map(|d| d.id.as_str()).collect();
    assert_eq!(ids, ["0001", "0002"].into_iter().collect());

    let multi = report
        .dossiers
        .iter()
        .find(|d| d.id == "0001")
        .expect("the multi-section conflict has a dossier");
    assert_eq!(multi.unrenderable, None);
    assert!(multi.local_modified.is_some(), "a real file has an mtime");
    assert!(
        matches!(multi.remote_updated, RemoteTimestamp::Reported(ref s) if s == MOVED_STAMP),
        "the remote stamp is carried through"
    );
    assert!(!multi.title.is_empty(), "the title is carried through");

    let names: Vec<&str> =
        multi.sections.iter().map(|s| s.name.as_str()).collect();
    assert!(names.contains(&"Summary"), "sections: {names:?}");
    assert!(names.contains(&"Requirements"), "sections: {names:?}");

    let summary = multi
        .sections
        .iter()
        .find(|s| s.name == "Summary")
        .expect("the Summary section differs");
    assert_eq!(
        summary.local, "## Summary\nlocal summary\n",
        "the local side is bound to the seeded local body"
    );
    assert_eq!(
        summary.remote, "## Summary\nremote summary\n",
        "the remote side is bound to the seeded remote body"
    );

    let single = report
        .dossiers
        .iter()
        .find(|d| d.id == "0002")
        .expect("the single-section conflict has a dossier");
    assert_eq!(single.sections.len(), 1);
    Ok(())
}

fn execute_resolving(
    scenario: &Scenario,
    resolutions: &BTreeMap<String, Resolution>,
) -> Result<RunReport, RunError> {
    execute_resolving_in(scenario, resolutions, RunMode::Apply, &AlwaysClean)
}

fn execute_resolving_in(
    scenario: &Scenario,
    resolutions: &BTreeMap<String, Resolution>,
    mode: RunMode,
    status: &dyn WorkingCopyStatus,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    run(
        &ports,
        &mut store,
        &request(
            &scenario.items,
            &inventory,
            ItemSelection::All,
            resolutions,
            scenario.dir.path(),
            25,
            25,
            mode,
        ),
    )
}

fn accepting_remote(id: &str) -> BTreeMap<String, Resolution> {
    BTreeMap::from([(id.to_owned(), Resolution::AcceptRemote)])
}

fn pushing_local(id: &str) -> BTreeMap<String, Resolution> {
    BTreeMap::from([(id.to_owned(), Resolution::PushLocal)])
}

#[test]
fn a_local_resolution_overwrites_the_remote_title_and_description(
) -> Result<(), TestError> {
    let scenario = conflict_scenario(
        "Local title",
        "Local body\n",
        "Title\nRemote body\n",
    )?;

    let report = execute_resolving(&scenario, &pushing_local("0009"))
        .map_err(|_| "a resolved conflict is within the bounds")?;

    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Overwrite
    );
    assert!(matches!(report.reported[0].outcome, ItemOutcome::Applied));
    let updates: Vec<(Option<String>, String)> = scenario
        .tracker
        .calls()
        .into_iter()
        .filter_map(|call| match call {
            Call::Update { title, body, .. } => {
                Some((title, body.trim().to_owned()))
            }
            _ => None,
        })
        .collect();
    assert_eq!(
        updates,
        [(Some("Local title".to_owned()), "Local body".to_owned())]
    );
    Ok(())
}

#[test]
fn a_previewed_overwrite_carries_a_payload_check() -> Result<(), TestError> {
    let scenario = conflict_scenario(
        "Local title",
        "Local body\n",
        "Title\nRemote body\n",
    )?;

    let report = execute_resolving_in(
        &scenario,
        &pushing_local("0009"),
        RunMode::Preview,
        &AlwaysClean,
    )
    .map_err(|_| "a resolved conflict is within the bounds")?;

    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Overwrite
    );
    assert_eq!(
        report.reported[0].validation,
        Some(tracker::ValidationOutcome::Valid)
    );
    Ok(())
}

fn conflict_scenario(
    title: &str,
    local_body: &str,
    remote_projection: &str,
) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let (item, issue, entry) =
        conflicting(dir.path(), 9, title, local_body, remote_projection)?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry]));
    Ok(Scenario {
        items: vec![item],
        tracker: RecordingTracker::holding(vec![issue]),
        spy,
        dir,
    })
}

fn written_body(spy: &MemoryFiles, path: &Path) -> String {
    let written = spy
        .content(path)
        .expect("the pulled item was written through the writer");
    let (_, body) = written
        .split_once("\n---\n\n")
        .expect("the pulled item keeps its frontmatter fence");
    body.to_owned()
}

fn only_failure(report: &RunReport) -> &work_adapters::sync::apply::ApplyError {
    match &report.reported[0].outcome {
        ItemOutcome::Failed(error) => error,
        _ => panic!("the item must fail"),
    }
}

#[test]
fn a_pulled_file_carries_no_projected_title_line() -> Result<(), TestError> {
    let scenario = scenario(1, 0)?;

    execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a single pull within bounds must proceed")?;

    assert_eq!(
        written_body(&scenario.spy, &scenario.items[0].path),
        "Remote body\n"
    );
    Ok(())
}

#[test]
fn a_remote_resolution_writes_no_projected_title_line() -> Result<(), TestError>
{
    let scenario = conflict_scenario(
        "Item nine",
        "## Summary\nlocal summary\n",
        "Item nine\n## Summary\nremote summary\n",
    )?;

    execute_resolving(&scenario, &accepting_remote("0009"))
        .map_err(|_| "a resolved conflict within bounds must proceed")?;

    assert_eq!(
        written_body(&scenario.spy, &scenario.items[0].path),
        "## Summary\nremote summary\n"
    );
    Ok(())
}

#[test]
fn a_frontmatter_kept_pull_keeps_local_frontmatter_and_no_title_line(
) -> Result<(), TestError> {
    let scenario = conflict_scenario(
        "Item nine",
        "local body\n",
        "Remote title\nremote body\n",
    )?;

    execute_resolving(&scenario, &accepting_remote("0009"))
        .map_err(|_| "a resolved conflict within bounds must proceed")?;

    assert_eq!(
        scenario.spy.content(&scenario.items[0].path),
        Some(conflict_content(9, "Item nine", "remote body\n"))
    );
    Ok(())
}

#[test]
fn a_dossier_remote_side_begins_with_the_description() -> Result<(), TestError>
{
    let scenario = conflict_scenario(
        "Item nine",
        "## Summary\nlocal summary\n",
        "Item nine\n## Summary\nremote summary\n",
    )?;

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a conflict is not a write, so bounds cannot refuse it")?;

    let names: Vec<&str> = report.dossiers[0]
        .sections
        .iter()
        .map(|section| section.name.as_str())
        .collect();
    assert_eq!(names, ["Summary"]);
    Ok(())
}

#[test]
fn an_unreadable_local_file_fails_the_pull_and_writes_nothing(
) -> Result<(), TestError> {
    let scenario = conflict_scenario(
        "Item nine",
        "local body\n",
        "Item nine\nremote body\n",
    )?;
    let path = scenario.items[0].path.clone();
    std::fs::remove_file(&path)?;
    std::fs::create_dir(&path)?;
    let blank_local_hash = format!(
        "\"0009\":{{\"remote_updated_at\":\"{STAMP}\",\"remote_hash\":\"stale\",\"local_hash\":\"\"}}"
    );
    scenario
        .spy
        .seed(BASELINE_PATH, &baseline_document(&[blank_local_hash]));

    let report = execute_resolving(&scenario, &accepting_remote("0009"))
        .map_err(|_| "a blank baseline local_hash needs no local read")?;

    let failure = only_failure(&report);
    assert!(
        matches!(
            failure,
            work_adapters::sync::apply::ApplyError::Io {
                operation:
                    work_adapters::sync::operation::SyncOperation::ReadLocal,
                ..
            }
        ),
        "an unreadable local file must not pull over empty frontmatter"
    );
    assert_eq!(
        failure.class(),
        work_adapters::sync::apply::FailureClass::Retryable
    );
    assert_eq!(scenario.spy.content(&path), None);
    Ok(())
}

#[test]
fn an_empty_fetched_description_pulls_to_an_empty_body() -> Result<(), TestError>
{
    let scenario =
        conflict_scenario("Item nine", "local body\n", "Item nine\n")?;

    execute_resolving(&scenario, &accepting_remote("0009"))
        .map_err(|_| "a resolved conflict within bounds must proceed")?;

    assert_eq!(written_body(&scenario.spy, &scenario.items[0].path), "");
    Ok(())
}

#[test]
fn a_prompt_item_with_an_unreadable_local_file_is_marked_local_unreadable(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let external = ExternalId::new("ENG-9".to_owned());
    // A directory cannot be read as a file, so the dossier read fails at the
    // boundary. A blank baseline `local_hash` lets `classify` decide
    // `conflict` without ever reading the local file, so the item still
    // reaches the `Prompt` arm.
    let path = dir.path().join("0009.md");
    std::fs::create_dir(&path)?;

    let entry = "\"0009\":{\"remote_updated_at\":\"2026-06-01T00:00:00Z\",\"remote_hash\":\"stale\",\"local_hash\":\"\"}";
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry.to_owned()]));

    let scenario = Scenario {
        items: vec![LocalItem {
            id: "0009".to_owned(),
            path,
            external_id: Some(external.clone()),
        }],
        tracker: RecordingTracker::holding(vec![(
            external.clone(),
            RemoteIssue {
                key: external,
                updated: RemoteTimestamp::Reported(MOVED_STAMP.to_owned()),
                body: projected_body().to_owned(),
            },
        )]),
        spy,
        dir,
    };

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a blank baseline local_hash needs no local read")?;

    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Prompt,
        "the item still awaits a human"
    );
    assert_eq!(report.dossiers.len(), 1);
    let dossier = &report.dossiers[0];
    assert_eq!(
        dossier.unrenderable,
        Some(UnrenderableReason::LocalUnreadable),
        "the unreadable local file is flagged"
    );
    assert!(
        dossier.sections.is_empty(),
        "no sections are fabricated from an unreadable local side"
    );
    assert_eq!(dossier.local_modified, None);
    Ok(())
}

#[test]
fn preview_lists_every_action_and_validates_push_entries_only(
) -> Result<(), TestError> {
    let scenario = scenario(2, 1)?;

    let report = execute(&scenario, 25, 25, RunMode::Preview)
        .map_err(|_| "preview must not refuse within the bounds")?;

    assert_eq!(
        report.reported.len(),
        3,
        "the preview report must not shrink below the whole plan"
    );
    for item in &report.reported {
        let is_push =
            matches!(item.planned.action(), work::sync::Action::Push(_));
        assert_eq!(
            item.validation.is_some(),
            is_push,
            "only push entries carry a validation outcome: {:?}",
            item.planned
        );
    }
    Ok(())
}

#[test]
fn a_pushed_title_the_frontmatter_escapes_reaches_the_tracker_as_written(
) -> Result<(), TestError> {
    let scenario = scenario(0, 1)?;
    std::fs::write(
        &scenario.items[0].path,
        "---\ntitle: \"Say \\\"hi\\\" to C:\\\\temp\"\n\
         external_id: \"ENG-100\"\n---\n\nBody text\n",
    )?;

    execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "the push must proceed within the bounds")?;

    let pushed: Vec<Option<String>> = scenario
        .tracker
        .calls()
        .into_iter()
        .filter_map(|call| match call {
            tracker_test_support::Call::Update { title, .. } => Some(title),
            _ => None,
        })
        .collect();
    assert_eq!(pushed, [Some(r#"Say "hi" to C:\temp"#.to_owned())]);
    Ok(())
}

#[test]
fn preview_validation_rejects_a_locally_missing_field_without_a_remote_call(
) -> Result<(), TestError> {
    // The pushable fixture's frontmatter carries no `title`, so the composed
    // update payload leaves the required field empty and the local check
    // rejects it.
    let scenario = scenario(0, 1)?;

    let report = execute(&scenario, 25, 25, RunMode::Preview)
        .map_err(|_| "preview must not refuse within the bounds")?;

    let push = report
        .reported
        .iter()
        .find(|item| {
            matches!(item.planned.action(), work::sync::Action::Push(_))
        })
        .expect("one push entry");
    assert!(
        matches!(
            push.validation,
            Some(tracker::ValidationOutcome::Rejected { .. })
        ),
        "a missing required field must be rejected, got {:?}",
        push.validation
    );

    let mutated = scenario.tracker.calls().iter().any(|call| {
        matches!(
            call,
            tracker_test_support::Call::Update { .. }
                | tracker_test_support::Call::Create { .. }
        )
    });
    assert!(
        !mutated,
        "validate_update must make no mutating remote call"
    );
    Ok(())
}

#[test]
fn a_dirty_remotely_modified_item_is_not_pulled_and_its_file_is_untouched(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let (item, issue, entry) = pullable(dir.path(), 1)?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[entry]));
    let tracker = RecordingTracker::holding(vec![issue]);
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysDirty;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store =
        BaselineStore::new(PathBuf::from(BASELINE_PATH), &spy, &spy);
    let resolutions = BTreeMap::new();
    let integrations_root = dir.path().to_path_buf();
    let inventory =
        work_adapters::sync::fetch::inventory_of(std::slice::from_ref(&item));

    let report = run(
        &ports,
        &mut store,
        &request(
            std::slice::from_ref(&item),
            &inventory,
            ItemSelection::All,
            &resolutions,
            &integrations_root,
            25,
            25,
            RunMode::Apply,
        ),
    )
    .map_err(|_| "a dirty conflict is not a write, so bounds cannot refuse")?;

    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Prompt,
        "a dirty remotely-modified item must decide Prompt, not Pull"
    );
    assert!(
        !spy.writes().iter().any(|path| path == &item.path),
        "the dirty guard must leave the item's file unwritten"
    );
    assert_eq!(report.awaiting_human().count(), 1);
    Ok(())
}

/// A run over `scenario` with a custom discovery `scope`, so a broadened pull
/// drives the pre-search entity resolver. Preview mode, ample bounds.
fn execute_with_scope(
    scenario: &Scenario,
    scope: tracker::SearchScope,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let resolutions = BTreeMap::new();
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    let mut req = request(
        &scenario.items,
        &inventory,
        ItemSelection::All,
        &resolutions,
        scenario.dir.path(),
        25,
        25,
        RunMode::Preview,
    );
    req.scope = scope;
    run(&ports, &mut store, &req)
}

fn broadened_scope(base: &str, additional: &[&str]) -> tracker::SearchScope {
    tracker::SearchScope {
        entities: tracker::EntityScope::Keyed {
            base: Some(base.to_owned()),
            additional: additional
                .iter()
                .map(|key| (*key).to_owned())
                .collect(),
        },
        filters: Vec::new(),
    }
}

fn visible(key: &str) -> tracker::VisibleEntity {
    tracker::VisibleEntity {
        key: key.to_owned(),
        identifier: format!("{key}-id"),
        name: format!("{key} team"),
    }
}

#[test]
fn an_additional_entity_absent_from_the_visible_set_aborts_the_pull(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let scenario = Scenario {
        items: Vec::new(),
        // The credential sees only the base team, not the configured OPS.
        tracker: RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG")]),
        spy,
        dir,
    };

    let result =
        execute_with_scope(&scenario, broadened_scope("ENG", &["OPS"]));

    match result {
        Err(RunError::DiscoveryUnconfigured { detail }) => {
            assert!(detail.contains("OPS"), "{detail}");
        }
        Err(other) => {
            panic!("expected a DiscoveryUnconfigured abort, got {other:?}")
        }
        Ok(_) => panic!("expected a DiscoveryUnconfigured abort, not success"),
    }
    Ok(())
}

#[test]
fn a_transient_enumeration_failure_degrades_rather_than_aborting(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new()).failing_enumeration(
            tracker::TrackerError::Retryable {
                detail: "enumeration timed out".to_owned(),
            },
        ),
        spy,
        dir,
    };

    let report =
        execute_with_scope(&scenario, broadened_scope("ENG", &["OPS"]))
            .map_err(|error| {
                format!("a transient enumeration must not abort: {error:?}")
            })?;

    assert!(
        matches!(report.discovery, DiscoveryStatus::Failed { .. }),
        "a transient enumeration degrades to a soft discovery failure"
    );
    Ok(())
}

#[test]
fn a_broadened_pull_searches_the_resolved_additional_identifiers(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")]),
        spy,
        dir,
    };

    execute_with_scope(&scenario, broadened_scope("ENG", &["OPS"])).map_err(
        |error| format!("a visible broadened pull resolves: {error:?}"),
    )?;

    let searched =
        scenario
            .tracker
            .calls()
            .into_iter()
            .find_map(|call| match call {
                Call::Search { scope } => Some(scope),
                _ => None,
            });
    let scope = searched.expect("the run issues a search");
    assert_eq!(
        scope.entities,
        tracker::EntityScope::Keyed {
            base: Some("ENG-id".to_owned()),
            additional: vec!["OPS-id".to_owned()],
        },
        "the search targets the resolved base and additional identifiers"
    );
    Ok(())
}

fn filtered(mut scope: tracker::SearchScope) -> tracker::SearchScope {
    scope.filters = vec![("label".to_owned(), "bug".to_owned())];
    scope
}

fn empty_scenario(tracker: RecordingTracker) -> Result<Scenario, TestError> {
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    Ok(Scenario {
        items: Vec::new(),
        tracker,
        spy,
        dir: tempfile::tempdir()?,
    })
}

#[test]
fn a_broadened_pull_searches_with_the_resolved_scope() -> Result<(), TestError>
{
    let scenario = empty_scenario(
        RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")])
            .rewriting_scope_filters(),
    )?;

    execute_with_scope(
        &scenario,
        filtered(broadened_scope("ENG", &["OPS"])),
    )
    .map_err(|error| format!("a visible broadened pull resolves: {error:?}"))?;

    let searched =
        scenario
            .tracker
            .calls()
            .into_iter()
            .find_map(|call| match call {
                Call::Search { scope } => Some(scope),
                _ => None,
            });
    assert_eq!(
        searched.expect("the run issues a search").filters,
        vec![("label".to_owned(), "resolved:bug".to_owned())],
        "the search carries the filters resolve_scope returned"
    );
    Ok(())
}

#[test]
fn a_broadened_pull_resolves_before_enumerating() -> Result<(), TestError> {
    let scenario = empty_scenario(
        RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")]),
    )?;

    execute_with_scope(&scenario, broadened_scope("ENG", &["OPS"])).map_err(
        |error| format!("a visible broadened pull resolves: {error:?}"),
    )?;

    let order: Vec<&str> = scenario
        .tracker
        .calls()
        .iter()
        .filter_map(|call| match call {
            Call::ResolveScope { .. } => Some("resolve"),
            Call::EnumerateVisibleEntities => Some("enumerate"),
            Call::Search { .. } => Some("search"),
            _ => None,
        })
        .collect();
    assert_eq!(order, vec!["resolve", "enumerate", "search"]);
    Ok(())
}

#[test]
fn a_broadened_scope_refusal_never_enumerates() -> Result<(), TestError> {
    let scenario = empty_scenario(
        RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")])
            .refusing_scope(tracker::ScopeError {
                detail: "E_SEARCH_UNKNOWN_LABEL: typo".to_owned(),
            }),
    )?;

    let result =
        execute_with_scope(&scenario, broadened_scope("ENG", &["OPS"]));

    match result {
        Err(RunError::DiscoveryUnconfigured { detail }) => {
            assert!(detail.contains("E_SEARCH_UNKNOWN_LABEL"), "{detail}");
        }
        Err(other) => panic!("expected DiscoveryUnconfigured, got {other:?}"),
        Ok(_) => panic!("expected DiscoveryUnconfigured, not success"),
    }
    assert!(!scenario
        .tracker
        .calls()
        .contains(&Call::EnumerateVisibleEntities));
    Ok(())
}

#[test]
fn an_unconfigured_search_refuses_the_run_as_discovery_unconfigured(
) -> Result<(), TestError> {
    let scenario = empty_scenario(
        RecordingTracker::holding(Vec::new()).refusing_search_as_unconfigured(
            "pull filters could not be resolved",
        ),
    )?;

    let result = execute_with_scope(&scenario, broadened_scope("ENG", &[]));

    match result {
        Err(RunError::DiscoveryUnconfigured { detail }) => {
            assert_eq!(detail, "pull filters could not be resolved");
        }
        Err(other) => panic!("expected DiscoveryUnconfigured, got {other:?}"),
        Ok(_) => panic!("expected DiscoveryUnconfigured, not success"),
    }
    Ok(())
}

const fn whole_workspace_scope() -> tracker::SearchScope {
    tracker::SearchScope {
        entities: tracker::EntityScope::WholeWorkspace,
        filters: Vec::new(),
    }
}

/// `execute_with_scope` with an explicit pull bound, for the ceiling-under-a
/// -broadened-scope cases.
fn execute_with_scope_bounded(
    scenario: &Scenario,
    scope: tracker::SearchScope,
    max_pulls: usize,
) -> Result<RunReport, RunError> {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let author = UnusedAuthor;
    let ports = SyncPorts {
        tracker: &scenario.tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(&scenario.spy),
        clock: &clock,
        author: &author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(
        PathBuf::from(BASELINE_PATH),
        &scenario.spy,
        &scenario.spy,
    );
    let resolutions = BTreeMap::new();
    let inventory = work_adapters::sync::fetch::inventory_of(&scenario.items);
    let mut req = request(
        &scenario.items,
        &inventory,
        ItemSelection::All,
        &resolutions,
        scenario.dir.path(),
        max_pulls,
        25,
        RunMode::Preview,
    );
    req.scope = scope;
    run(&ports, &mut store, &req)
}

#[test]
fn a_whole_workspace_pull_searches_every_visible_entity(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")]),
        spy,
        dir,
    };

    execute_with_scope(&scenario, whole_workspace_scope()).map_err(
        |error| format!("a whole-workspace pull resolves: {error:?}"),
    )?;

    let scope = scenario
        .tracker
        .calls()
        .into_iter()
        .find_map(|call| match call {
            Call::Search { scope } => Some(scope),
            _ => None,
        })
        .expect("the run issues a search");
    assert_eq!(
        scope.entities,
        tracker::EntityScope::Keyed {
            base: None,
            additional: vec!["ENG-id".to_owned(), "OPS-id".to_owned()],
        },
        "all_* enumerates the visible set into an explicit identifier list"
    );
    Ok(())
}

#[test]
fn a_whole_workspace_pull_over_an_empty_visible_set_refuses(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new()).seeing(Vec::new()),
        spy,
        dir,
    };

    let result = execute_with_scope(&scenario, whole_workspace_scope());

    assert!(
        matches!(result, Err(RunError::DiscoveryUnconfigured { .. })),
        "an empty visible set refuses rather than emitting an unbounded query"
    );
    assert!(
        !scenario
            .tracker
            .calls()
            .iter()
            .any(|call| matches!(call, Call::Search { .. })),
        "no search is issued when there is nothing to enumerate"
    );
    Ok(())
}

#[test]
fn a_whole_workspace_pull_still_honours_max_items() -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    let found = vec![
        (
            ExternalId::new("ENG-1".to_owned()),
            RemoteTimestamp::NotReported,
        ),
        (
            ExternalId::new("ENG-2".to_owned()),
            RemoteTimestamp::NotReported,
        ),
        (
            ExternalId::new("OPS-1".to_owned()),
            RemoteTimestamp::NotReported,
        ),
    ];
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new())
            .seeing(vec![visible("ENG"), visible("OPS")])
            .discovering(found, true),
        spy,
        dir,
    };

    let result =
        execute_with_scope_bounded(&scenario, whole_workspace_scope(), 2);

    assert!(
        matches!(result, Err(RunError::Refused { .. })),
        "all_* discovery is still bounded by max_items"
    );
    Ok(())
}

fn stamped(ids: &[&str]) -> Vec<(ExternalId, RemoteTimestamp)> {
    ids.iter()
        .map(|id| {
            (
                ExternalId::new((*id).to_owned()),
                RemoteTimestamp::NotReported,
            )
        })
        .collect()
}

#[test]
fn duplicate_and_cosmetic_discovered_ids_dedup_by_canonical_key(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    // ENG-1 reached three cosmetic ways plus a distinct ENG-2: two survivors.
    let found = stamped(&["ENG-1", "eng-1", " ENG-1 ", "ENG-2"]);
    let scenario = Scenario {
        items: Vec::new(),
        tracker: RecordingTracker::holding(Vec::new()).discovering(found, true),
        spy,
        dir,
    };

    let report = execute_with_scope(&scenario, broadened_scope("ENG", &[]))
        .map_err(|error| format!("a deduped discovery proceeds: {error:?}"))?;

    assert_eq!(
        report.discovery,
        DiscoveryStatus::Ran { found: 2 },
        "cosmetic variants of one id fold to one; two distinct ids remain"
    );
    Ok(())
}

#[test]
fn max_items_counts_the_post_dedup_discovered_set() -> Result<(), TestError> {
    // Four raw results folding to two survive a max_items of 3 …
    let under = {
        let dir = tempfile::tempdir()?;
        let spy = MemoryFiles::default();
        spy.seed(BASELINE_PATH, &baseline_document(&[]));
        let scenario = Scenario {
            items: Vec::new(),
            tracker: RecordingTracker::holding(Vec::new()).discovering(
                stamped(&["ENG-1", "eng-1", "ENG-2", " ENG-2 "]),
                true,
            ),
            spy,
            dir,
        };
        execute_with_scope_bounded(&scenario, broadened_scope("ENG", &[]), 3)
    };
    assert!(
        under.is_ok(),
        "a raw count over the bound whose deduped count is under proceeds"
    );

    // … but four distinct results (deduped count still four) refuse.
    let over = {
        let dir = tempfile::tempdir()?;
        let spy = MemoryFiles::default();
        spy.seed(BASELINE_PATH, &baseline_document(&[]));
        let scenario = Scenario {
            items: Vec::new(),
            tracker: RecordingTracker::holding(Vec::new()).discovering(
                stamped(&["ENG-1", "ENG-2", "ENG-3", "ENG-4"]),
                true,
            ),
            spy,
            dir,
        };
        execute_with_scope_bounded(&scenario, broadened_scope("ENG", &[]), 3)
    };
    assert!(
        matches!(over, Err(RunError::Refused { .. })),
        "the deduped count, not the raw count, is bounded by max_items"
    );
    Ok(())
}

const JIRA_PANEL_DESCRIPTION: &str = "{\"content\":[{\"attrs\":{\
    \"panelType\":\"info\"},\"content\":[],\"type\":\"panel\"}],\
    \"type\":\"doc\",\"version\":1}";
const JIRA_MENTION_DESCRIPTION: &str = "{\"content\":[{\"content\":[{\
    \"attrs\":{\"id\":\"u1\",\"text\":\"@someone\"},\"type\":\"mention\"}],\
    \"type\":\"paragraph\"}],\"type\":\"doc\",\"version\":1}";
const JIRA_OTHER_DESCRIPTION: &str = "{\"content\":[{\"content\":[{\
    \"text\":\"Earlier\",\"type\":\"text\"}],\"type\":\"paragraph\"}],\
    \"type\":\"doc\",\"version\":1}";

fn jira_projection(description: &str) -> String {
    format!("Title\n{description}\n")
}

/// One Jira item whose local body is `local_body` and whose remote holds
/// `description`, with `entry` as its baseline (or none).
fn jira_scenario(
    local_body: &str,
    description: &str,
    remote_stamp: &str,
    entry: Option<&dyn Fn(&str) -> String>,
) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("0009.md");
    let content = conflict_content(9, "Local title", local_body);
    std::fs::write(&path, &content)?;
    let external = ExternalId::new("ENG-9".to_owned());
    let issue = RemoteIssue {
        key: external.clone(),
        updated: RemoteTimestamp::Reported(remote_stamp.to_owned()),
        body: jira_projection(description),
    };
    let spy = MemoryFiles::default();
    let entries: Vec<String> =
        entry.map(|entry| entry(&content)).into_iter().collect();
    spy.seed(BASELINE_PATH, &baseline_document(&entries));
    Ok(Scenario {
        items: vec![LocalItem {
            id: "0009".to_owned(),
            path,
            external_id: Some(external.clone()),
        }],
        tracker: support::jira_recording_tracker(vec![(external, issue)]),
        spy,
        dir,
    })
}

/// A recipe-1 entry recording a local body of `recorded_local_body` and the
/// remote at `STAMP` holding `description`.
fn split_entry_recording<'a>(
    recorded_local_body: &'a str,
    description: &'a str,
) -> impl Fn(&str) -> String + 'a {
    move |_| {
        support::split_entry(
            "0009",
            &JiraBodyDialect,
            &conflict_content(9, "Local title", recorded_local_body),
            &jira_projection(description),
            STAMP,
        )
    }
}

fn both_moved_entry(_: &str) -> String {
    format!(
        "\"0009\":{{\"remote_updated_at\":\"{STAMP}\",\
         \"remote_hash\":\"stale\",\"local_hash\":\"stale\"}}"
    )
}

fn sent_nothing(tracker: &RecordingTracker) -> bool {
    !tracker.calls().iter().any(|call| {
        matches!(
            call,
            Call::Update { .. } | Call::Retitle { .. } | Call::Create { .. }
        )
    })
}

fn failure_class_of(
    report: &RunReport,
) -> work_adapters::sync::apply::FailureClass {
    only_failure(report).class()
}

#[test]
fn a_local_edit_over_an_unrenderable_jira_description_is_a_conflict_and_sends_nothing(
) -> Result<(), TestError> {
    let scenario = jira_scenario(
        "Edited locally\n",
        JIRA_PANEL_DESCRIPTION,
        STAMP,
        Some(&split_entry_recording(
            "Before the edit\n",
            JIRA_PANEL_DESCRIPTION,
        )),
    )?;

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a conflict is within the bounds")?;

    assert_eq!(report.reported[0].planned.state(), SyncState::Conflict);
    assert_eq!(
        report.reported[0].planned.action(),
        work::sync::Action::Prompt
    );
    assert!(sent_nothing(&scenario.tracker));
    Ok(())
}

#[test]
fn resolve_local_overwrites_an_unrenderable_jira_description(
) -> Result<(), TestError> {
    let scenario = jira_scenario(
        "Edited locally\n",
        JIRA_PANEL_DESCRIPTION,
        MOVED_STAMP,
        Some(&split_entry_recording(
            "Before the edit\n",
            JIRA_OTHER_DESCRIPTION,
        )),
    )?;

    let report = execute_resolving(&scenario, &pushing_local("0009"))
        .map_err(|_| "a resolved conflict is within the bounds")?;

    assert_eq!(report.reported[0].planned.state(), SyncState::Conflict);
    assert!(matches!(report.reported[0].outcome, ItemOutcome::Applied));
    assert!(scenario.tracker.calls().iter().any(|call| matches!(
        call,
        Call::Update { title, body, .. }
            if title.as_deref() == Some("Local title")
                && body.contains("Edited locally")
    )));
    Ok(())
}

#[test]
fn resolving_local_on_an_entryless_residue_item_sends_nothing(
) -> Result<(), TestError> {
    let residue = format!("Old title\n{JIRA_OTHER_DESCRIPTION}\n");
    let scenario =
        jira_scenario(&residue, JIRA_MENTION_DESCRIPTION, MOVED_STAMP, None)?;

    let unresolved = execute_resolving(&scenario, &BTreeMap::new())
        .map_err(|_| "a conflict is within the bounds")?;
    let DossierRender::Unrenderable(dossier) =
        render_dossier(&unresolved.dossiers[0], &|_| String::new())
    else {
        panic!("residue over an unrenderable remote has no sections");
    };
    assert!(dossier.contains("reason: local-pull-residue"), "{dossier}");
    assert!(dossier.contains("--resolve 0009=remote"), "{dossier}");

    let report = execute_resolving(&scenario, &pushing_local("0009"))
        .map_err(|_| "a resolved conflict is within the bounds")?;

    assert_eq!(
        failure_class_of(&report),
        work_adapters::sync::apply::FailureClass::PullResidue
    );
    assert!(sent_nothing(&scenario.tracker));
    Ok(())
}

#[test]
fn a_local_edit_over_an_unchanged_stamp_still_meets_the_send_refusal(
) -> Result<(), TestError> {
    let residue = format!("Title\n{JIRA_OTHER_DESCRIPTION}\n");
    let recorded_residue =
        format!("Old title\n{JIRA_OTHER_DESCRIPTION}\nBefore the edit\n");
    let scenario = jira_scenario(
        &residue,
        JIRA_OTHER_DESCRIPTION,
        STAMP,
        Some(&split_entry_recording(
            &recorded_residue,
            JIRA_OTHER_DESCRIPTION,
        )),
    )?;

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a push within bounds must proceed")?;

    assert!(matches!(
        report.reported[0].planned.action(),
        work::sync::Action::Push(_)
    ));
    assert_eq!(
        failure_class_of(&report),
        work_adapters::sync::apply::FailureClass::PullResidue
    );
    assert!(sent_nothing(&scenario.tracker));
    Ok(())
}

#[test]
fn a_previewed_residue_overwrite_reports_pull_residue() -> Result<(), TestError>
{
    let residue = format!("Title\n{JIRA_OTHER_DESCRIPTION}\n");
    let scenario = jira_scenario(
        &residue,
        JIRA_PANEL_DESCRIPTION,
        MOVED_STAMP,
        Some(&both_moved_entry),
    )?;

    let report = execute_resolving_in(
        &scenario,
        &pushing_local("0009"),
        RunMode::Preview,
        &AlwaysClean,
    )
    .map_err(|_| "a resolved conflict is within the bounds")?;

    assert_eq!(
        failure_class_of(&report),
        work_adapters::sync::apply::FailureClass::PullResidue
    );
    assert!(sent_nothing(&scenario.tracker));
    Ok(())
}

#[test]
fn an_unclassifiable_item_is_reported_as_a_failed_row() -> Result<(), TestError>
{
    let scenario = scenario(2, 0)?;
    std::fs::remove_file(&scenario.items[0].path)?;

    let report = execute(&scenario, 10, 10, RunMode::Apply)
        .unwrap_or_else(|_| panic!("the run completes"));

    let unclassifiable: Vec<&str> = report
        .unclassifiable
        .iter()
        .map(|item| item.id.as_str())
        .collect();
    assert_eq!(unclassifiable, vec!["0001"]);
    assert!(report
        .reported
        .iter()
        .all(|item| item.planned.id() != "0001"));
    assert!(report
        .awaiting_human()
        .all(|item| item.planned.id() != "0001"));
    let neighbour = report
        .reported
        .iter()
        .find(|item| item.planned.id() == "0002")
        .expect("the neighbour is planned");
    assert!(matches!(neighbour.outcome, ItemOutcome::Applied));
    Ok(())
}

#[test]
fn a_failed_finalise_is_reported_as_failed() -> Result<(), TestError> {
    let scenario = unjudged_scenario(0)?;
    let entry_file = "/baseline/last-sync/0001.json";
    scenario.spy.fail_changes_to(
        entry_file,
        StoreError::Io {
            path: entry_file.to_owned(),
            detail: "injected finalise failure".to_owned(),
        },
    );

    let report = execute(&scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "a run with only a verdict to record proceeds")?;

    let Finalisation::Failed(reason) = &report.finalisation else {
        panic!("the finalise write failed: {:?}", report.finalisation);
    };
    assert!(reason.contains("injected finalise failure"), "{reason}");
    assert!(reason.contains(entry_file), "{reason}");
    Ok(())
}

/// Runs over `items`, with the change of `path` refused, and reports what
/// failed.
fn failures_refusing(
    scenario: &Scenario,
    path: Option<&str>,
) -> Result<Vec<String>, TestError> {
    if let Some(path) = path {
        scenario.spy.fail_changes_to(
            path,
            StoreError::Io {
                path: path.to_owned(),
                detail: "no space left".to_owned(),
            },
        );
    }
    let report = execute(scenario, 25, 25, RunMode::Apply)
        .map_err(|_| "the run is within its bounds")?;
    Ok(report
        .failures()
        .map(|failure| {
            format!(
                "{}: {}: {}",
                failure.subject, failure.operation, failure.cause
            )
        })
        .collect())
}

#[test]
fn an_entry_that_cannot_be_written_stops_no_other() -> Result<(), TestError> {
    let scenario = scenario(3, 0)?;
    let before = entry_of(&scenario.spy, BASELINE_PATH, "0002");
    let refused = "/baseline/last-sync/0002.json";

    let failures = failures_refusing(&scenario, Some(refused))?;

    assert_eq!(failures.len(), 1, "{failures:?}");
    assert!(
        failures[0].starts_with("0002: baseline-set: "),
        "{failures:?}"
    );
    assert!(failures[0].contains(refused), "{failures:?}");
    assert_eq!(entry_of(&scenario.spy, BASELINE_PATH, "0002"), before);
    for id in ["0001", "0003"] {
        assert_eq!(synced_at(&scenario.spy, id), Some(1_700_000_000), "{id}");
    }
    Ok(())
}

/// Items whose sides agree and which no record knows, one for each of `ids`.
fn unrecorded_scenario(ids: &[&str]) -> Result<Scenario, TestError> {
    let dir = tempfile::tempdir()?;
    let mut items = Vec::new();
    let mut issues = Vec::new();
    for (index, id) in ids.iter().enumerate() {
        let external = ExternalId::new(format!("ENG-{index}"));
        let path = dir.path().join(format!("{index}.md"));
        std::fs::write(
            &path,
            format!(
                "---\ntitle: Title\nexternal_id: \"{external}\"\n---\n\nBody\n"
            ),
        )?;
        items.push(LocalItem {
            id: (*id).to_owned(),
            path,
            external_id: Some(external.clone()),
        });
        issues.push((
            external.clone(),
            RemoteIssue {
                key: external,
                updated: RemoteTimestamp::Reported(STAMP.to_owned()),
                body: "Title\nBody\n".to_owned(),
            },
        ));
    }
    let spy = MemoryFiles::default();
    spy.seed(BASELINE_PATH, &baseline_document(&[]));
    Ok(Scenario {
        items,
        tracker: RecordingTracker::holding(issues),
        spy,
        dir,
    })
}

#[test]
fn an_id_that_names_no_file_fails_alone_and_writes_nothing_outside(
) -> Result<(), TestError> {
    for id in ["..", "../last-sync", "a/b"] {
        let scenario = unrecorded_scenario(&["0001", id, "0003"])?;

        let failures = failures_refusing(&scenario, None)?;

        assert_eq!(failures.len(), 1, "{failures:?}");
        assert!(
            failures[0].starts_with(&format!("{id}: baseline-set: ")),
            "{failures:?}"
        );
        assert!(failures[0].contains(&format!("'{id}'")), "{failures:?}");
        let mut written = scenario.spy.writes();
        written.sort();
        written.dedup();
        assert_eq!(
            written,
            ["0001", "0003"].map(|id| PathBuf::from(format!(
                "/baseline/last-sync/{id}.json"
            )))
        );
    }
    Ok(())
}

#[test]
fn an_entry_is_read_back_under_every_shape_of_id() -> Result<(), TestError> {
    for (id, in_another_case) in [
        ("0001", "0001"),
        ("ACC-0001", "acc-0001"),
        ("PP-12", "pp-12"),
        ("ENG-7", "eng-7"),
        ("sc-1234", "SC-1234"),
    ] {
        let scenario = unrecorded_scenario(&[id])?;
        assert_eq!(failures_refusing(&scenario, None)?, [""; 0]);
        let entry = entry_of(&scenario.spy, BASELINE_PATH, id);
        assert!(entry.is_some(), "{id}");
        scenario.spy.forget_changes();
        let respelt = Scenario {
            items: vec![LocalItem {
                id: in_another_case.to_owned(),
                ..scenario.items[0].clone()
            }],
            ..scenario
        };

        let report = execute(&respelt, 25, 25, RunMode::Apply)
            .map_err(|_| "a settled item is within the bounds")?;

        assert_eq!(report.reported[0].planned.state(), SyncState::Synced);
        assert_eq!(
            entry_of(&respelt.spy, BASELINE_PATH, in_another_case),
            entry
        );
        assert_eq!(respelt.spy.write_count(), 0, "{id}");
        assert_eq!(respelt.spy.snapshot().len(), 2, "the old document and one");
    }
    Ok(())
}
