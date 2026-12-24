//! The sync engine driven by the real provider clients, not a trait double.
//!
//! `sync_run.rs` proves the engine over `RecordingTracker`; this proves the
//! same engine reaches a live classification through `JiraClient` and
//! `LinearClient` pointed at a `MockHTTPServer` — the seam where a `TrackerError`
//! class becomes a sync classification and a `FetchOutcome` becomes present,
//! absent or indeterminate. The clients are built through their public
//! constructors with a loopback base, the admission `from_config` refuses.
#![allow(clippy::expect_used, clippy::unwrap_used, clippy::panic)]

mod support;

use corpus_adapters::CommonMarkBody;
use std::cell::RefCell;
use std::collections::BTreeMap;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;

use config::credentials::Secret;
use config::credentials::TokenSource;
use corpus::scan::FileReader;
use corpus::store::AtomicWrite;
use corpus::store::FileRemove;
use corpus::store::StoreError;
use graphql_test_support::MockGraphQLServer;
use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;
use jira_client::jql::FixedResolver;
use jira_client::transport::Transport as JiraTransport;
use jira_client::Credentials as JiraCredentials;
use jira_client::JiraBodyDialect;
use jira_client::JiraClient;
use linear_client::cache::LinearCache;
use linear_client::cache::SystemFilesystem;
use linear_client::catalogue::Catalogue;
use linear_client::catalogue::CatalogueUpdate;
use linear_client::catalogue::LiveCatalogueData;
use linear_client::catalogue::TeamEntries;
use linear_client::healing::CatalogueBackfill;
use linear_client::healing::NoBackfill;
use linear_client::resolution::FixedNames;
use linear_client::resolution::ResolverSet;
use linear_client::transport::Transport as LinearTransport;
use linear_client::Credentials as LinearCredentials;
use linear_client::{LinearClient, UploadTransport};
use reqwest::Url;
use tracker::ExternalId;
use tracker::PlainDialect;
use tracker::RemoteTracker;
use tracker_support::Jitter;
use tracker_support::Sleeper;
use tracker_support::TransportConfig;
use tracker_test_support::hand_escaped_for_linear;
use tracker_test_support::NEEDS_BOTH_LINEAR_ESCAPES;
use work::sync::Dirtiness;
use work::sync::Resolution;
use work::sync::RewriteKind;
use work::sync::SyncDirection;
use work::sync::SyncState;
use work_adapters::sync::baseline_store::BaselineStore;
use work_adapters::sync::digest;
use work_adapters::sync::fetch::LocalItem;
use work_adapters::sync::fetch::RetrievalStrategy;
use work_adapters::sync::fetch::WorkingCopyStatus;
use work_adapters::sync::rewrite_mark::MarkState;
use work_adapters::sync::run::render_dossier;
use work_adapters::sync::run::run;
use work_adapters::sync::run::DossierRender;
use work_adapters::sync::run::ItemSelection;
use work_adapters::sync::run::RunMode;
use work_adapters::sync::run::RunReport;
use work_adapters::sync::run::SyncPorts;
use work_adapters::sync::run::SyncRequest;

type TestError = Box<dyn std::error::Error>;

const STAMP: &str = "2026-06-01T00:00:00.000+0000";
const LINEAR_STAMP: &str = "2026-06-01T00:00:00.000Z";
const BASELINE_PATH: &str = "/baseline/last-sync.json";

/// The catalogue key → UUID pairing the Linear client resolves a scope through.
/// Local to this crate because `linear-client`'s test constants are not visible
/// here.
const LINEAR_TEAM_KEY: &str = "ENG";
const LINEAR_TEAM_ID: &str = "5c9f2a1b-0000-4000-8000-000000000001";

#[derive(Default)]
struct Spy {
    files: RefCell<BTreeMap<PathBuf, Vec<u8>>>,
    writes: RefCell<Vec<PathBuf>>,
    removals: RefCell<Vec<PathBuf>>,
}

impl Spy {
    fn seed(&self, path: &str, content: &str) {
        self.files
            .borrow_mut()
            .insert(PathBuf::from(path), content.as_bytes().to_vec());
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
        self.files
            .borrow_mut()
            .insert(path.to_path_buf(), bytes.to_vec());
        Ok(())
    }
}

impl FileRemove for Spy {
    fn remove(&self, path: &Path) -> Result<(), StoreError> {
        self.removals.borrow_mut().push(path.to_path_buf());
        self.files.borrow_mut().remove(path);
        Ok(())
    }
}

struct AlwaysClean;

impl WorkingCopyStatus for AlwaysClean {
    fn is_dirty(&self, _path: &Path) -> Dirtiness {
        Dirtiness::Clean
    }
}

/// The default scope disables discovery and every item here carries an
/// external id, so neither create path — and so neither author method — runs.
struct UnusedAuthor;

impl work_adapters::sync::create::LocalAuthor for UnusedAuthor {
    fn author_from_remote(
        &self,
        _issue: &work_adapters::sync::create::DiscoveredIssue,
    ) -> Result<
        work_adapters::sync::create::AuthoredLocal,
        work_adapters::sync::create::AuthorError,
    > {
        panic!("the real-client scenarios never author from a discovery")
    }

    fn link_external_id(
        &self,
        _path: &Path,
        _external_id: &ExternalId,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        panic!("the real-client scenarios never link an external id")
    }
}

struct FixedClock(u64);

impl work::sync::RunClock for FixedClock {
    fn run_start_epoch(&self) -> Result<u64, kernel::Error> {
        Ok(self.0)
    }
}

struct NoSleep;

impl Sleeper for NoSleep {
    fn sleep(&mut self, _duration: Duration) {}
}

struct NoJitter;

impl Jitter for NoJitter {
    fn offset(&mut self, _spread: u64) -> i64 {
        0
    }
}

fn jira_client(base: &str, config: TransportConfig) -> JiraClient {
    let transport = JiraTransport::new(
        JiraCredentials {
            base: Url::parse(base).expect("a base URL"),
            email: "toby@example.com".to_owned(),
            token: Secret::new("secret".to_owned()),
            source: TokenSource::Env,
            refusals: Vec::new(),
            notices: Vec::new(),
        },
        config,
        Box::new(NoSleep),
        Box::new(NoJitter),
    )
    .expect("the jira transport builds");
    JiraClient::new(
        transport,
        "ENG".to_owned(),
        Box::new(FixedResolver::new()),
        Box::new(FixedResolver::new()),
    )
}

fn linear_client(base: &str, config: TransportConfig) -> LinearClient {
    linear_client_over(
        base,
        config,
        ResolverSet::new(
            Box::new(FixedNames::default()),
            TeamEntries::keyed(&[(LINEAR_TEAM_KEY, LINEAR_TEAM_ID)]),
        ),
        Arc::new(NoBackfill),
    )
}

fn linear_client_over(
    base: &str,
    config: TransportConfig,
    resolvers: ResolverSet,
    backfill: Arc<dyn CatalogueBackfill>,
) -> LinearClient {
    let transport = LinearTransport::new(
        Url::parse(&format!("{base}/graphql")).expect("an endpoint"),
        LinearCredentials {
            token: Secret::new("lin_api_secret".to_owned()),
            team_id: LINEAR_TEAM_ID.to_owned(),
            source: TokenSource::Env,
            refusals: Vec::new(),
            notice: None,
        },
        config,
        Box::new(NoSleep),
        Box::new(NoJitter),
    )
    .expect("the linear transport builds");
    LinearClient::new(
        transport,
        UploadTransport::production().expect("the upload transport builds"),
        Some(LINEAR_TEAM_KEY.to_owned()),
        resolvers,
        backfill,
    )
}

fn baseline_document(entry: &str) -> String {
    format!("{{\"timestamp\":0,\"items\":{{{entry}}}}}\n")
}

fn entry(id: &str, stamp: &str, remote_hash: &str, local_hash: &str) -> String {
    format!(
        "\"{id}\":{{\"remote_updated_at\":\"{stamp}\",\
         \"remote_hash\":\"{remote_hash}\",\"local_hash\":\"{local_hash}\"}}"
    )
}

/// The item `item_file` writes, as it stood before its body was edited.
fn earlier_item_content(external: &str) -> String {
    format!("---\nexternal_id: \"{external}\"\n---\n\nEarlier body\n")
}

fn item_file(
    dir: &Path,
    id: &str,
    external: &str,
) -> Result<PathBuf, TestError> {
    let path = dir.join(format!("{id}.md"));
    std::fs::write(
        &path,
        format!("---\nexternal_id: \"{external}\"\n---\n\nLocal body\n"),
    )?;
    Ok(path)
}

fn execute(
    tracker: &dyn RemoteTracker,
    spy: &Spy,
    items: &[LocalItem],
    direction: SyncDirection,
    scope: tracker::SearchScope,
    mode: RunMode,
) -> Result<RunReport, work_adapters::sync::run::RunError> {
    execute_as("jira", tracker, spy, items, direction, scope, mode)
}

fn execute_as(
    integration: &str,
    tracker: &dyn RemoteTracker,
    spy: &Spy,
    items: &[LocalItem],
    direction: SyncDirection,
    scope: tracker::SearchScope,
    mode: RunMode,
) -> Result<RunReport, work_adapters::sync::run::RunError> {
    let clock = FixedClock(1_700_000_000);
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
    let resolutions: BTreeMap<String, Resolution> = BTreeMap::new();
    let integrations_root = std::env::temp_dir();
    let request = SyncRequest {
        corpus: items,
        inventory: &work_adapters::sync::fetch::inventory_of(items),
        selection: ItemSelection::All,
        direction,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode,
        integrations_root: &integrations_root,
        integration,
        promote: true,
        scope,
    };
    run(&ports, &mut store, &request)
}

/// A push-only run: discovery is skipped, so the pull/push classification is
/// exercised without a search against the mock.
fn push_only_report(
    tracker: &dyn RemoteTracker,
    spy: &Spy,
    items: &[LocalItem],
    mode: RunMode,
) -> RunReport {
    execute(
        tracker,
        spy,
        items,
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        mode,
    )
    .unwrap_or_else(|_| panic!("the run must not refuse"))
}

#[test]
fn jira_classifies_a_locally_modified_item_through_the_real_client(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path = item_file(dir.path(), "0001", "ENG-1")?;
    let item = LocalItem {
        id: "0001".to_owned(),
        path,
        external_id: Some(ExternalId::new("ENG-1".to_owned())),
    };

    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/rest/api/3/search/jql"),
        Route::Json {
            status: 200,
            body: format!(
                "{{\"issues\":[{{\"key\":\"ENG-1\",\
                 \"fields\":{{\"updated\":\"{STAMP}\"}}}}]}}"
            ),
        },
    );
    server.route(
        RequestKey::get("/rest/api/3/issue/ENG-1"),
        Route::Json {
            status: 200,
            body: format!(
                "{{\"key\":\"ENG-1\",\"fields\":{{\"updated\":\"{STAMP}\",\
                 \"summary\":\"Title\",\"description\":{{\"type\":\"doc\",\
                 \"content\":[{{\"type\":\"paragraph\",\"content\":\
                 [{{\"type\":\"text\",\"text\":\"Remote body\"}}]}}]}}}}}}"
            ),
        },
    );
    let client = jira_client(&server.base_url(), TransportConfig::default());

    // The recorded remote comes from the real client's own projection, so a
    // classification of LocallyModified proves the engine compared against
    // exactly that projection.
    let projected = client.show(&ExternalId::new("ENG-1".to_owned()))?.body;
    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&support::split_entry(
            "0001",
            &JiraBodyDialect,
            &earlier_item_content("ENG-1"),
            &projected,
            STAMP,
        )),
    );

    let report = push_only_report(&client, &spy, &[item], RunMode::Preview);
    assert_eq!(report.reported.len(), 1);
    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::LocallyModified,
        "remote unchanged (hash matches) + local changed classifies \
         locally-modified"
    );
    assert!(matches!(
        report.reported[0].planned.action(),
        work::sync::Action::Push(_)
    ));
    Ok(())
}

#[test]
fn jira_aborts_a_capped_keyed_read_and_deletes_nothing() -> Result<(), TestError>
{
    let dir = tempfile::tempdir()?;
    let path = item_file(dir.path(), "0002", "ENG-2")?;
    let before = std::fs::read_to_string(&path)?;
    let item = LocalItem {
        id: "0002".to_owned(),
        path: path.clone(),
        external_id: Some(ExternalId::new("ENG-2".to_owned())),
    };

    let server = MockHTTPServer::start();
    // Every page carries a cursor, so the one-page cap is hit: a fail-loud
    // truncation the run aborts on rather than degrades around.
    server.route(
        RequestKey::post("/rest/api/3/search/jql"),
        Route::Json {
            status: 200,
            body: "{\"issues\":[],\"nextPageToken\":\"more\"}".to_owned(),
        },
    );
    let client = jira_client(
        &server.base_url(),
        TransportConfig {
            discovery_max_pages: tracker::Ceiling::Bounded(1),
            keyed_read_max_pages: tracker::Ceiling::Bounded(1),
            ..TransportConfig::default()
        },
    );

    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&entry("0002", STAMP, "stale", "stale")),
    );

    // Even push-only performs the shared keyed reconcile read, so a cap-hit
    // aborts the whole run — `--push-only` is no bypass.
    let result = execute(
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Apply,
    );
    assert!(
        matches!(
            result,
            Err(work_adapters::sync::run::RunError::KeyedReadCapped)
        ),
        "a capped keyed read aborts the whole run"
    );
    assert_eq!(
        std::fs::read_to_string(&path)?,
        before,
        "the abort must not write or delete the item"
    );
    Ok(())
}

#[test]
fn linear_classifies_a_locally_modified_item_through_the_real_client(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path = item_file(dir.path(), "0001", "ENG-1")?;
    let item = LocalItem {
        id: "0001".to_owned(),
        path,
        external_id: Some(ExternalId::new("ENG-1".to_owned())),
    };

    let show_body = format!(
        "{{\"data\":{{\"issue\":{{\"id\":\"i\",\"identifier\":\"ENG-1\",\
         \"title\":\"Title\",\"updatedAt\":\"{LINEAR_STAMP}\",\
         \"description\":\"Remote body\"}}}}}}"
    );
    let search_body = format!(
        "{{\"data\":{{\"issues\":{{\"nodes\":[{{\"id\":\"i\",\
         \"identifier\":\"ENG-1\",\"title\":\"Title\",\
         \"updatedAt\":\"{LINEAR_STAMP}\"}}],\"pageInfo\":\
         {{\"hasNextPage\":false,\"endCursor\":null}}}}}}}}"
    );

    // Probe the projected body on a show-only mock, then run against a fresh
    // sequence — Linear posts every operation to the one /graphql key.
    let probe = MockHTTPServer::start();
    probe.route(
        RequestKey::post("/graphql"),
        Route::Json {
            status: 200,
            body: show_body.clone(),
        },
    );
    let projected =
        linear_client(&probe.base_url(), TransportConfig::default())
            .show(&ExternalId::new("ENG-1".to_owned()))?
            .body;

    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/graphql"),
        Route::Sequence(vec![
            Route::Json {
                status: 200,
                body: search_body,
            },
            Route::Json {
                status: 200,
                body: show_body,
            },
        ]),
    );
    let client = linear_client(&server.base_url(), TransportConfig::default());

    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&support::split_entry(
            "0001",
            &PlainDialect,
            &earlier_item_content("ENG-1"),
            &projected,
            LINEAR_STAMP,
        )),
    );

    let report = push_only_report(&client, &spy, &[item], RunMode::Preview);
    assert_eq!(report.reported.len(), 1);
    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::LocallyModified
    );
    assert!(matches!(
        report.reported[0].planned.action(),
        work::sync::Action::Push(_)
    ));
    Ok(())
}

#[test]
fn linear_aborts_a_capped_keyed_read_and_deletes_nothing(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path = item_file(dir.path(), "0002", "ENG-2")?;
    let before = std::fs::read_to_string(&path)?;
    let item = LocalItem {
        id: "0002".to_owned(),
        path: path.clone(),
        external_id: Some(ExternalId::new("ENG-2".to_owned())),
    };

    let server = MockHTTPServer::start();
    // Every page reports a next page, so the one-page cap is hit: a fail-loud
    // truncation the run aborts on rather than degrades around.
    server.route(
        RequestKey::post("/graphql"),
        Route::Json {
            status: 200,
            body: "{\"data\":{\"issues\":{\"nodes\":[],\"pageInfo\":\
                   {\"hasNextPage\":true,\"endCursor\":\"more\"}}}}"
                .to_owned(),
        },
    );
    let client = linear_client(
        &server.base_url(),
        TransportConfig {
            discovery_max_pages: tracker::Ceiling::Bounded(1),
            keyed_read_max_pages: tracker::Ceiling::Bounded(1),
            ..TransportConfig::default()
        },
    );

    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&entry("0002", LINEAR_STAMP, "stale", "stale")),
    );

    // Even push-only performs the shared keyed reconcile read, so a cap-hit
    // aborts the whole run — `--push-only` is no bypass.
    let result = execute(
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Apply,
    );
    assert!(
        matches!(
            result,
            Err(work_adapters::sync::run::RunError::KeyedReadCapped)
        ),
        "a capped keyed read aborts the whole run"
    );
    assert_eq!(
        std::fs::read_to_string(&path)?,
        before,
        "the abort must not write or delete the item"
    );
    Ok(())
}

const MOVED: &str = "2026-07-01T00:00:00.000+0000";

fn conflict_item_file(
    dir: &Path,
    id: &str,
    external: &str,
    body: &str,
) -> Result<PathBuf, TestError> {
    let path = dir.join(format!("{id}.md"));
    std::fs::write(
        &path,
        format!("---\nexternal_id: \"{external}\"\n---\n\n{body}\n"),
    )?;
    Ok(path)
}

fn jira_show_route(key: &str, remote_text: &str) -> String {
    format!(
        "{{\"key\":\"{key}\",\"fields\":{{\"updated\":\"{MOVED}\",\
         \"summary\":\"Title\",\"description\":{{\"type\":\"doc\",\
         \"content\":[{{\"type\":\"paragraph\",\"content\":\
         [{{\"type\":\"text\",\"text\":\"{remote_text}\"}}]}}]}}}}}}"
    )
}

#[test]
fn jira_builds_a_dossier_per_conflict_with_values_bound_to_each_side(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path_one =
        conflict_item_file(dir.path(), "0001", "ENG-1", "Local body one")?;
    let path_two =
        conflict_item_file(dir.path(), "0002", "ENG-2", "Local body two")?;
    let items = vec![
        LocalItem {
            id: "0001".to_owned(),
            path: path_one,
            external_id: Some(ExternalId::new("ENG-1".to_owned())),
        },
        LocalItem {
            id: "0002".to_owned(),
            path: path_two,
            external_id: Some(ExternalId::new("ENG-2".to_owned())),
        },
    ];

    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/rest/api/3/search/jql"),
        Route::Json {
            status: 200,
            body: format!(
                "{{\"issues\":[{{\"key\":\"ENG-1\",\
                 \"fields\":{{\"updated\":\"{MOVED}\"}}}},{{\"key\":\"ENG-2\",\
                 \"fields\":{{\"updated\":\"{MOVED}\"}}}}]}}"
            ),
        },
    );
    server.route(
        RequestKey::get("/rest/api/3/issue/ENG-1"),
        Route::Json {
            status: 200,
            body: jira_show_route("ENG-1", "Remote body one"),
        },
    );
    server.route(
        RequestKey::get("/rest/api/3/issue/ENG-2"),
        Route::Json {
            status: 200,
            body: jira_show_route("ENG-2", "Remote body two"),
        },
    );
    let client = jira_client(&server.base_url(), TransportConfig::default());

    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &format!(
            "{{\"timestamp\":0,\"items\":{{{},{}}}}}\n",
            entry("0001", STAMP, "stale", "stale"),
            entry("0002", STAMP, "stale", "stale"),
        ),
    );

    let report = execute(
        &client,
        &spy,
        &items,
        SyncDirection::Bidirectional,
        tracker::SearchScope {
            entities: tracker::EntityScope::Keyed {
                base: Some("ENG".to_owned()),
                additional: Vec::new(),
            },
            filters: Vec::new(),
        },
        RunMode::Preview,
    )
    .expect("the run must not refuse");

    assert_eq!(report.dossiers.len(), 2, "one dossier per conflict");
    let ids: std::collections::BTreeSet<&str> =
        report.dossiers.iter().map(|d| d.id.as_str()).collect();
    assert_eq!(ids, ["0001", "0002"].into_iter().collect());

    let first = report
        .dossiers
        .iter()
        .find(|d| d.id == "0001")
        .expect("a dossier for the first conflict");
    let section = first
        .sections
        .first()
        .expect("the projected remote body differs from the local body");
    assert!(
        section.local.contains("Local body one"),
        "the local side is bound to the local file, got: {:?}",
        section.local
    );
    assert!(
        section.remote.contains("Remote body one"),
        "the remote side is bound to the real client's projection, got: {:?}",
        section.remote
    );
    assert!(
        !section.remote.contains("Local body one"),
        "an operand swap would leak the local body into the remote side"
    );
    Ok(())
}

/// A keyed Linear discovery resolves the team key to the UUID, bounds the
/// search to it, and reports the untracked issue as a planned pull.
/// The load-bearing assertion is the captured body carrying `LINEAR_TEAM_ID` —
/// a `MockHTTPServer` routes by method+path and does not evaluate the team filter,
/// so the seeded issue surfaces even with the raw key; the raw key in the body
/// is what fails against the old, unresolved gate.
#[test]
fn linear_discovery_bounds_the_search_to_the_resolved_team_uuid() {
    let search_body = format!(
        "{{\"data\":{{\"issues\":{{\"nodes\":[{{\"id\":\"i2\",\
         \"identifier\":\"ENG-2\",\"title\":\"Untracked\",\
         \"updatedAt\":\"{LINEAR_STAMP}\"}}],\"pageInfo\":\
         {{\"hasNextPage\":false,\"endCursor\":null}}}}}}}}"
    );

    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/graphql"),
        Route::Json {
            status: 200,
            body: search_body,
        },
    );
    let client = linear_client(&server.base_url(), TransportConfig::default());

    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    let report = execute(
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        tracker::SearchScope {
            entities: tracker::EntityScope::Keyed {
                base: Some(LINEAR_TEAM_KEY.to_owned()),
                additional: Vec::new(),
            },
            filters: Vec::new(),
        },
        RunMode::Preview,
    )
    .expect("the keyed discovery run must not refuse");

    let created: Vec<&str> = report
        .reported
        .iter()
        .filter(|item| {
            item.planned.action() == work::sync::Action::CreateFromRemote
        })
        .map(|item| item.planned.id())
        .collect();
    assert_eq!(
        created,
        vec!["ENG-2"],
        "the untracked issue is reported as a create-from-remote pull"
    );

    let bodies = server.bodies(&RequestKey::post("/graphql"));
    assert!(
        !bodies.is_empty(),
        "the discovery search must reach the mock"
    );
    for body in &bodies {
        let text = String::from_utf8_lossy(body);
        assert!(
            text.contains(LINEAR_TEAM_ID),
            "every search body must carry the resolved team UUID, got: {text}"
        );
        assert!(
            !text.contains("\"eq\":\"ENG\""),
            "no search body may carry the raw team key, got: {text}"
        );
    }
}

/// A bidirectional Linear run with no key refuses pre-flight and sends
/// nothing. Linear posts search and every mutation to the one `/graphql` route,
/// so "nothing was sent" is checkable only as zero requests.
#[test]
fn linear_discovery_with_no_key_refuses_before_any_request() {
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/graphql"),
        Route::Json {
            status: 200,
            body: "{\"data\":{\"issues\":{\"nodes\":[],\"pageInfo\":\
                   {\"hasNextPage\":false,\"endCursor\":null}}}}"
                .to_owned(),
        },
    );
    let client = linear_client(&server.base_url(), TransportConfig::default());

    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    let error = execute(
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        tracker::SearchScope::default(),
        RunMode::Preview,
    )
    .err()
    .expect("an unkeyed discovery run must refuse");

    assert!(
        matches!(
            error,
            work_adapters::sync::run::RunError::DiscoveryUnconfigured { .. }
        ),
        "an unkeyed run refuses as DiscoveryUnconfigured, got: {error:?}"
    );
    assert_eq!(
        server.hits(&RequestKey::post("/graphql")),
        0,
        "a pre-flight config refusal must send nothing"
    );
}

const OPS_TEAM_ID: &str = "ops-uuid";
const SECTION_OPERATIONS: [&str; 6] = [
    "TeamIdentities",
    "TeamStates",
    "TeamLabels",
    "WorkspaceLabels",
    "TeamMembers",
    "TeamProjects",
];

fn catalogue_resolvers(catalogue: &serde_json::Value) -> ResolverSet {
    Catalogue::from_text(&catalogue.to_string()).resolver_set()
}

fn complete_base() -> serde_json::Value {
    serde_json::json!({
        "baseTeam": LINEAR_TEAM_ID,
        "labels": [{ "id": "wl-sec", "name": "Security" }],
        "teams": [{
            "id": LINEAR_TEAM_ID, "key": LINEAR_TEAM_KEY, "name": "Eng",
            "states": [{ "id": "s-eng-ip", "name": "In Progress",
                         "type": "started", "position": 1 }],
            "labels": [{ "id": "l-eng-bug", "name": "Bug" }],
            "members": [{ "id": "u-ann", "name": "Ann Lee",
                          "displayName": "ann", "email": "ann@x.io",
                          "active": true }],
            "projects": [{ "id": "p-alpha", "name": "Alpha" }]
        }]
    })
}

fn legacy_base() -> serde_json::Value {
    serde_json::json!({
        "team": { "id": LINEAR_TEAM_ID, "key": LINEAR_TEAM_KEY, "name": "Eng" },
        "workflowStates": [{ "id": "s-eng-ip", "name": "In Progress",
                             "type": "started", "position": 1 }]
    })
}

fn connection(root: &str, nodes: &serde_json::Value) -> Route {
    Route::Json {
        status: 200,
        body: serde_json::json!({ "data": { root: {
            "nodes": nodes,
            "pageInfo": { "hasNextPage": false, "endCursor": null }
        } } })
        .to_string(),
    }
}

fn serve_issues(server: &MockGraphQLServer) {
    server.answer("issues", connection("issues", &serde_json::json!([])));
}

fn sent_issue_filter(server: &MockGraphQLServer) -> serde_json::Value {
    let body = server.last_body("issues").expect("an issues request");
    let sent: serde_json::Value =
        serde_json::from_slice(&body).expect("JSON body");
    sent["variables"]["filter"].clone()
}

fn section_requests(server: &MockGraphQLServer) -> usize {
    SECTION_OPERATIONS
        .iter()
        .map(|operation| server.hits(operation))
        .sum()
}

fn base_scope(filters: &[(&str, &str)]) -> tracker::SearchScope {
    tracker::SearchScope {
        entities: tracker::EntityScope::Keyed {
            base: Some(LINEAR_TEAM_KEY.to_owned()),
            additional: Vec::new(),
        },
        filters: filters
            .iter()
            .map(|(key, value)| ((*key).to_owned(), (*value).to_owned()))
            .collect(),
    }
}

fn discover(
    client: &LinearClient,
    scope: tracker::SearchScope,
) -> Result<RunReport, work_adapters::sync::run::RunError> {
    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));
    execute(
        client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        scope,
        RunMode::Preview,
    )
}

fn serve_label_fetch(server: &MockGraphQLServer) {
    server.answer(
        "TeamIdentities",
        connection(
            "teams",
            &serde_json::json!([{ "id": LINEAR_TEAM_ID,
                                  "key": LINEAR_TEAM_KEY, "name": "Eng" }]),
        ),
    );
    server.answer(
        "TeamLabels",
        connection(
            "issueLabels",
            &serde_json::json!([{ "id": "l-eng-bug", "name": "Bug",
                                  "archivedAt": null,
                                  "team": { "id": LINEAR_TEAM_ID } }]),
        ),
    );
    server.answer(
        "WorkspaceLabels",
        connection("issueLabels", &serde_json::json!([])),
    );
}

#[derive(Default)]
struct RecordingBackfill(Mutex<Vec<LiveCatalogueData>>);

impl CatalogueBackfill for RecordingBackfill {
    fn hold(&self, live: LiveCatalogueData) {
        self.0.lock().expect("unpoisoned").push(live);
    }
}

#[test]
fn a_linear_pull_with_an_unknown_label_refuses_before_any_request() {
    let server = MockHTTPServer::start();
    let client = linear_client_over(
        &server.base_url(),
        TransportConfig::default(),
        catalogue_resolvers(&complete_base()),
        Arc::new(NoBackfill),
    );

    let error = discover(&client, base_scope(&[("label", "typo")]))
        .err()
        .expect("an unknown label refuses the run");

    let work_adapters::sync::run::RunError::DiscoveryUnconfigured { detail } =
        error
    else {
        panic!("a filter refusal is DiscoveryUnconfigured: {error:?}");
    };
    assert!(detail.contains("E_SEARCH_UNKNOWN_LABEL"), "{detail}");
    assert_eq!(server.hits(&RequestKey::post("/graphql")), 0);
}

#[test]
fn a_linear_pull_sends_seeded_label_assignee_state_and_project_ids() {
    let server = MockGraphQLServer::start();
    serve_issues(&server);
    let client = linear_client_over(
        &server.base_url(),
        TransportConfig::default(),
        catalogue_resolvers(&complete_base()),
        Arc::new(NoBackfill),
    );

    discover(
        &client,
        base_scope(&[
            ("label", "Bug"),
            ("assignee", "ann@x.io"),
            ("state", "In Progress"),
            ("project", "Alpha"),
        ]),
    )
    .expect("every value resolves");

    let filter = sent_issue_filter(&server);
    assert_eq!(filter["labels"]["id"]["eq"], "l-eng-bug");
    assert_eq!(filter["assignee"]["id"]["eq"], "u-ann");
    assert_eq!(filter["state"]["id"]["eq"], "s-eng-ip");
    assert_eq!(filter["project"]["id"]["eq"], "p-alpha");
    assert!(!filter.to_string().contains("name"), "{filter}");
    assert_eq!(section_requests(&server), 0);
}

#[test]
fn a_whole_workspace_state_pull_sends_every_scoped_teams_ids() {
    let server = MockGraphQLServer::start();
    serve_issues(&server);
    server.answer(
        "TeamEnumeration",
        connection(
            "teams",
            &serde_json::json!([
                { "id": LINEAR_TEAM_ID, "key": LINEAR_TEAM_KEY, "name": "Eng" },
                { "id": OPS_TEAM_ID, "key": "OPS", "name": "Ops" }
            ]),
        ),
    );
    server.answer(
        "TeamIdentities",
        connection(
            "teams",
            &serde_json::json!([{ "id": OPS_TEAM_ID, "key": "OPS",
                                  "name": "Ops" }]),
        ),
    );
    server.answer(
        "TeamStates",
        connection(
            "workflowStates",
            &serde_json::json!([{ "id": "s-ops-ip", "name": "In Progress",
                                  "type": "started", "position": 1,
                                  "archivedAt": null,
                                  "team": { "id": OPS_TEAM_ID } }]),
        ),
    );
    let client = linear_client_over(
        &server.base_url(),
        TransportConfig::default(),
        catalogue_resolvers(&complete_base()),
        Arc::new(NoBackfill),
    );

    discover(
        &client,
        tracker::SearchScope {
            entities: tracker::EntityScope::WholeWorkspace,
            filters: vec![("state".to_owned(), "In Progress".to_owned())],
        },
    )
    .expect("every team carries the state");

    assert_eq!(server.hits("TeamStates"), 1);
    assert_eq!(
        sent_issue_filter(&server)["state"]["id"]["in"],
        serde_json::json!(["s-eng-ip", "s-ops-ip"])
    );
}

#[test]
fn a_linear_pull_against_a_legacy_catalogue_fetches_and_succeeds() {
    let server = MockGraphQLServer::start();
    serve_issues(&server);
    serve_label_fetch(&server);
    let client = linear_client_over(
        &server.base_url(),
        TransportConfig::default(),
        catalogue_resolvers(&legacy_base()),
        Arc::new(NoBackfill),
    );

    discover(&client, base_scope(&[("label", "Bug")]))
        .expect("the fetched labels resolve the value");

    assert_eq!(
        sent_issue_filter(&server)["labels"]["id"]["eq"],
        "l-eng-bug"
    );
    assert_eq!(server.hits("TeamLabels"), 1);
}

#[test]
fn a_later_pull_after_recording_makes_no_section_fetch() -> Result<(), TestError>
{
    let root = tempfile::tempdir()?;
    let state_dir = root.path().join("linear");
    std::fs::create_dir_all(&state_dir)?;
    std::fs::write(
        state_dir.join("catalogue.json"),
        legacy_base().to_string(),
    )?;
    let first = MockGraphQLServer::start();
    serve_issues(&first);
    serve_label_fetch(&first);
    let backfill = Arc::new(RecordingBackfill::default());
    let client = linear_client_over(
        &first.base_url(),
        TransportConfig::default(),
        Catalogue::load(root.path()).resolver_set(),
        backfill.clone(),
    );
    discover(&client, base_scope(&[("label", "Bug")]))
        .expect("the first pull fetches and resolves");
    let filesystem = SystemFilesystem::new(root.path().to_path_buf());
    let cache = LinearCache::new(&filesystem, state_dir);
    for live in backfill.0.lock().expect("unpoisoned").drain(..) {
        cache.record_team_entries(&CatalogueUpdate {
            base_team: None,
            entries: live.entries,
            workspace_labels: live.workspace_labels,
        })?;
    }

    let second = MockGraphQLServer::start();
    serve_issues(&second);
    let rebuilt = linear_client_over(
        &second.base_url(),
        TransportConfig::default(),
        Catalogue::load(root.path()).resolver_set(),
        Arc::new(NoBackfill),
    );
    discover(&rebuilt, base_scope(&[("label", "Bug")]))
        .expect("the recorded labels resolve the value");

    assert_eq!(section_requests(&second), 0);
    assert_eq!(
        sent_issue_filter(&second)["labels"]["id"]["eq"],
        "l-eng-bug"
    );
    Ok(())
}

const LINEAR_MOVED: &str = "2026-07-01T00:00:00.000Z";

const JIRA_PULL_REMOTE: &str = include_str!("fixtures/jira-pull/remote.json");
const JIRA_PULL_EXPECTED: &str = include_str!("fixtures/jira-pull/expected.md");

#[derive(Debug, Clone, Copy)]
enum Tracker {
    Jira,
    Linear,
    Shortcut,
}

impl Tracker {
    const fn key(self) -> &'static str {
        match self {
            Self::Jira | Self::Linear => "ENG-1",
            Self::Shortcut => "sc-1",
        }
    }

    const fn baseline_stamp(self) -> &'static str {
        match self {
            Self::Jira => STAMP,
            Self::Linear => LINEAR_STAMP,
            Self::Shortcut => SHORTCUT_STAMP,
        }
    }

    const fn expected_local_body(self) -> &'static str {
        match self {
            Self::Jira => JIRA_PULL_EXPECTED,
            Self::Linear | Self::Shortcut => "Remote body\n",
        }
    }

    /// Serves the issue to a keyed read only, as a pull-create reaches it.
    fn serve_discovered(self) -> (MockHTTPServer, Box<dyn RemoteTracker>) {
        match self {
            Self::Jira => self.serve(),
            Self::Linear => {
                let server = MockHTTPServer::start();
                server.route(
                    RequestKey::post("/graphql"),
                    Route::Sequence(vec![linear_shown()]),
                );
                let client = Box::new(linear_client(
                    &server.base_url(),
                    TransportConfig::default(),
                ));
                (server, client)
            }
            Self::Shortcut => {
                let server = MockHTTPServer::start();
                server.route(
                    RequestKey::get(&format!("{SHORTCUT_API}/stories/1")),
                    shortcut_moved_story(),
                );
                let client = Box::new(shortcut_client(&server.base_url()));
                (server, client)
            }
        }
    }

    fn serve(self) -> (MockHTTPServer, Box<dyn RemoteTracker>) {
        let server = MockHTTPServer::start();
        let client: Box<dyn RemoteTracker> = match self {
            Self::Jira => {
                server.route(
                    RequestKey::post("/rest/api/3/search/jql"),
                    Route::Json {
                        status: 200,
                        body: format!(
                            "{{\"issues\":[{{\"key\":\"ENG-1\",\
                             \"fields\":{{\"updated\":\"{MOVED}\"}}}}]}}"
                        ),
                    },
                );
                server.route(
                    RequestKey::get("/rest/api/3/issue/ENG-1"),
                    Route::Json {
                        status: 200,
                        body: JIRA_PULL_REMOTE.to_owned(),
                    },
                );
                Box::new(jira_client(
                    &server.base_url(),
                    TransportConfig::default(),
                ))
            }
            Self::Linear => {
                server.route(
                    RequestKey::post("/graphql"),
                    Route::Sequence(vec![
                        Route::Json {
                            status: 200,
                            body: format!(
                                "{{\"data\":{{\"issues\":{{\"nodes\":[{{\
                                 \"id\":\"i\",\"identifier\":\"ENG-1\",\
                                 \"title\":\"Title\",\
                                 \"updatedAt\":\"{LINEAR_MOVED}\"}}],\
                                 \"pageInfo\":{{\"hasNextPage\":false,\
                                 \"endCursor\":null}}}}}}}}"
                            ),
                        },
                        linear_shown(),
                    ]),
                );
                Box::new(linear_client(
                    &server.base_url(),
                    TransportConfig::default(),
                ))
            }
            Self::Shortcut => {
                server.route(
                    RequestKey::get(&format!("{SHORTCUT_API}/stories")),
                    shortcut_page(&serde_json::json!([
                        {"id": 1, "updated_at": SHORTCUT_MOVED}
                    ])),
                );
                server.route(
                    RequestKey::get(&format!("{SHORTCUT_API}/stories/1")),
                    shortcut_moved_story(),
                );
                Box::new(shortcut_client(&server.base_url()))
            }
        };
        (server, client)
    }
}

fn linear_shown() -> Route {
    Route::Json {
        status: 200,
        body: format!(
            "{{\"data\":{{\"issue\":{{\"id\":\"i\",\
             \"identifier\":\"ENG-1\",\"title\":\"Title\",\
             \"updatedAt\":\"{LINEAR_MOVED}\",\
             \"description\":\"Remote body\"}}}}}}"
        ),
    }
}

#[derive(Debug, Clone, Copy)]
enum PullEntryPoint {
    ReconcilePull,
    FrontmatterKeptPull,
    RemoteResolution,
    TargetedPullCreate,
    ConflictDossier,
}

impl PullEntryPoint {
    const fn local_side_changed(self) -> bool {
        matches!(self, Self::RemoteResolution | Self::ConflictDossier)
    }

    fn resolutions(self) -> BTreeMap<String, Resolution> {
        match self {
            Self::RemoteResolution => {
                BTreeMap::from([("0001".to_owned(), Resolution::AcceptRemote)])
            }
            _ => BTreeMap::new(),
        }
    }
}

const LOCAL_FRONTMATTER: &str =
    "---\ntitle: \"Local title\"\nstatus: ready\nexternal_id: \"ENG-1\"\n---\n";

fn execute_targeted(
    tracker: &dyn RemoteTracker,
    spy: &Spy,
    items: &[LocalItem],
    resolutions: &BTreeMap<String, Resolution>,
) -> RunReport {
    execute_targeted_pulling(
        tracker,
        spy,
        items,
        resolutions,
        &[],
        &UnusedAuthor,
    )
}

/// Authors each discovered issue as a file holding its body, keeping the
/// body it was handed.
struct RecordingAuthor {
    dir: PathBuf,
    bodies: RefCell<Vec<String>>,
}

impl work_adapters::sync::create::LocalAuthor for RecordingAuthor {
    fn author_from_remote(
        &self,
        issue: &work_adapters::sync::create::DiscoveredIssue,
    ) -> Result<
        work_adapters::sync::create::AuthoredLocal,
        work_adapters::sync::create::AuthorError,
    > {
        self.bodies.borrow_mut().push(issue.body.clone());
        let path = self.dir.join("ENG-1.md");
        std::fs::write(&path, format!("{LOCAL_FRONTMATTER}\n{}", issue.body))
            .map_err(|error| kernel::Error::Failed(error.to_string()))?;
        Ok(work_adapters::sync::create::AuthoredLocal {
            id: "ENG-1".to_owned(),
            path,
        })
    }

    fn link_external_id(
        &self,
        _path: &Path,
        _external_id: &ExternalId,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        panic!("a pull-create never links an external id")
    }
}

fn execute_targeted_pulling(
    tracker: &dyn RemoteTracker,
    spy: &Spy,
    items: &[LocalItem],
    resolutions: &BTreeMap<String, Resolution>,
    pull_ids: &[ExternalId],
    author: &dyn work_adapters::sync::create::LocalAuthor,
) -> RunReport {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let ports = SyncPorts {
        tracker,
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(spy),
        clock: &clock,
        author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(PathBuf::from(BASELINE_PATH), spy, spy);
    let integrations_root = std::env::temp_dir();
    let request = SyncRequest {
        corpus: items,
        inventory: &work_adapters::sync::fetch::inventory_of(items),
        selection: ItemSelection::Targeted { items, pull_ids },
        direction: SyncDirection::Bidirectional,
        strategy: RetrievalStrategy::Bulk,
        resolutions,
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode: RunMode::Apply,
        integrations_root: &integrations_root,
        integration: "jira",
        promote: true,
        scope: tracker::SearchScope::default(),
    };
    run(&ports, &mut store, &request)
        .unwrap_or_else(|_| panic!("the run must not refuse"))
}

#[test]
fn every_pull_entry_point_writes_the_description_without_a_title_line(
) -> Result<(), TestError> {
    for tracker in [Tracker::Jira, Tracker::Linear, Tracker::Shortcut] {
        for entry_point in [
            PullEntryPoint::ReconcilePull,
            PullEntryPoint::FrontmatterKeptPull,
            PullEntryPoint::RemoteResolution,
            PullEntryPoint::TargetedPullCreate,
            PullEntryPoint::ConflictDossier,
        ] {
            let case = format!("{tracker:?}/{entry_point:?}");
            let description = tracker.expected_local_body();
            if matches!(entry_point, PullEntryPoint::TargetedPullCreate) {
                let dir = tempfile::tempdir()?;
                let author = RecordingAuthor {
                    dir: dir.path().to_path_buf(),
                    bodies: RefCell::new(Vec::new()),
                };
                let (_server, client) = tracker.serve_discovered();
                execute_targeted_pulling(
                    client.as_ref(),
                    &Spy::default(),
                    &[],
                    &BTreeMap::new(),
                    &[ExternalId::new(tracker.key().to_owned())],
                    &author,
                );
                assert_eq!(author.bodies.into_inner(), [description], "{case}");
                continue;
            }
            let dir = tempfile::tempdir()?;
            let path = dir.path().join("0001.md");
            let local_content = format!("{LOCAL_FRONTMATTER}\nLocal body\n");
            std::fs::write(&path, &local_content)?;
            let items = [LocalItem {
                id: "0001".to_owned(),
                path: path.clone(),
                external_id: Some(ExternalId::new(tracker.key().to_owned())),
            }];
            let local_hash = if entry_point.local_side_changed() {
                "stale".to_owned()
            } else {
                digest::local(&local_content)?
            };
            let spy = Spy::default();
            spy.seed(
                BASELINE_PATH,
                &baseline_document(&entry(
                    "0001",
                    tracker.baseline_stamp(),
                    "stale",
                    &local_hash,
                )),
            );
            let (_server, client) = tracker.serve();

            let report = execute_targeted(
                client.as_ref(),
                &spy,
                &items,
                &entry_point.resolutions(),
            );

            if matches!(entry_point, PullEntryPoint::ConflictDossier) {
                let remote_sides: Vec<&str> = report.dossiers[0]
                    .sections
                    .iter()
                    .map(|section| section.remote.trim_start_matches('\n'))
                    .collect();
                let line_trimmed: String = description
                    .lines()
                    .flat_map(|line| [line.trim(), "\n"])
                    .collect();
                assert_eq!(remote_sides, [line_trimmed], "{case}");
                continue;
            }
            let written = spy
                .files
                .borrow()
                .get(&path)
                .map(|bytes| String::from_utf8_lossy(bytes).into_owned());
            assert_eq!(
                written,
                Some(format!("{LOCAL_FRONTMATTER}\n{description}")),
                "{case}"
            );
        }
    }
    Ok(())
}

#[test]
fn jira_pull_writes_rendered_markdown_through_the_real_client(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("0001.md");
    let local_content = format!("{LOCAL_FRONTMATTER}\nLocal body\n");
    std::fs::write(&path, &local_content)?;
    let items = [linked_item(&path)];
    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&entry(
            "0001",
            STAMP,
            "stale",
            &digest::local(&local_content)?,
        )),
    );
    let (_server, client) = Tracker::Jira.serve();

    execute_targeted(client.as_ref(), &spy, &items, &BTreeMap::new());

    assert_eq!(
        written(&spy, &path),
        Some(format!("{LOCAL_FRONTMATTER}\n{JIRA_PULL_EXPECTED}"))
    );
    Ok(())
}

const JIRA_UNRENDERABLE: &str = "{\"key\":\"ENG-1\",\"fields\":{\
    \"updated\":\"2026-07-01T00:00:00.000+0000\",\"summary\":\"Title\",\
    \"description\":{\"type\":\"doc\",\"version\":1,\"content\":[{\
    \"type\":\"panel\",\"attrs\":{\"panelType\":\"info\"},\"content\":[{\
    \"type\":\"paragraph\",\"content\":[{\"type\":\"text\",\
    \"text\":\"Inside a panel\"}]}]}]}}}";

fn serve_unrenderable_jira() -> (MockHTTPServer, JiraClient) {
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/rest/api/3/search/jql"),
        Route::Json {
            status: 200,
            body: format!(
                "{{\"issues\":[{{\"key\":\"ENG-1\",\
                 \"fields\":{{\"updated\":\"{MOVED}\"}}}}]}}"
            ),
        },
    );
    server.route(
        RequestKey::get("/rest/api/3/issue/ENG-1"),
        Route::Json {
            status: 200,
            body: JIRA_UNRENDERABLE.to_owned(),
        },
    );
    let client = jira_client(&server.base_url(), TransportConfig::default());
    (server, client)
}

fn linked_item(path: &Path) -> LocalItem {
    LocalItem {
        id: "0001".to_owned(),
        path: path.to_path_buf(),
        external_id: Some(ExternalId::new("ENG-1".to_owned())),
    }
}

fn written(spy: &Spy, path: &Path) -> Option<String> {
    spy.files
        .borrow()
        .get(path)
        .map(|bytes| String::from_utf8_lossy(bytes).into_owned())
}

fn failure_class(
    report: &RunReport,
) -> Option<work_adapters::sync::apply::FailureClass> {
    report.reported.iter().find_map(|item| match &item.outcome {
        work_adapters::sync::run::ItemOutcome::Failed(error) => {
            Some(error.class())
        }
        _ => None,
    })
}

#[test]
fn every_pull_entry_point_refuses_unrenderable_jira_adf_and_writes_nothing(
) -> Result<(), TestError> {
    for entry_point in [
        PullEntryPoint::ReconcilePull,
        PullEntryPoint::FrontmatterKeptPull,
        PullEntryPoint::RemoteResolution,
    ] {
        let case = format!("{entry_point:?}");
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("0001.md");
        let local_content = format!("{LOCAL_FRONTMATTER}\nLocal body\n");
        std::fs::write(&path, &local_content)?;
        let local_hash = if entry_point.local_side_changed() {
            "stale".to_owned()
        } else {
            digest::local(&local_content)?
        };
        let spy = Spy::default();
        spy.seed(
            BASELINE_PATH,
            &baseline_document(&entry("0001", STAMP, "stale", &local_hash)),
        );
        let (_server, client) = serve_unrenderable_jira();

        let report = execute_targeted(
            &client,
            &spy,
            &[linked_item(&path)],
            &entry_point.resolutions(),
        );

        assert_eq!(
            failure_class(&report),
            Some(work_adapters::sync::apply::FailureClass::Unrenderable),
            "{case}"
        );
        assert_eq!(written(&spy, &path), None, "{case}");
    }

    let spy = Spy::default();
    let (_server, client) = serve_unrenderable_jira();
    let report = execute_targeted_pulling(
        &client,
        &spy,
        &[],
        &BTreeMap::new(),
        &[ExternalId::new("ENG-1".to_owned())],
        &UnusedAuthor,
    );
    assert_eq!(
        failure_class(&report),
        Some(work_adapters::sync::apply::FailureClass::Unrenderable),
        "a targeted pull-create reaches no author"
    );
    Ok(())
}

#[test]
fn a_dossier_for_an_unrenderable_remote_names_the_reason_instead_of_a_body(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let path = dir.path().join("0001.md");
    std::fs::write(&path, format!("{LOCAL_FRONTMATTER}\nLocal body\n"))?;
    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&support::split_entry(
            "0001",
            &JiraBodyDialect,
            &format!("{LOCAL_FRONTMATTER}\nEarlier local body\n"),
            "Title\n{\"content\":[],\"type\":\"doc\",\"version\":1}\n",
            STAMP,
        )),
    );
    let (_server, client) = serve_unrenderable_jira();

    let report = execute_targeted(
        &client,
        &spy,
        &[linked_item(&path)],
        &BTreeMap::new(),
    );

    let rendered = render_dossier(&report.dossiers[0], &|_| {
        panic!("an unrenderable remote has no sections to render")
    });
    let DossierRender::Unrenderable(text) = rendered else {
        panic!("an unrenderable remote downgrades the dossier");
    };
    let header = text.split("=== ").next().unwrap_or_default();
    assert!(header.contains("status: unrenderable"), "{text}");
    assert!(header.contains("reason: remote-unrenderable"), "{text}");
    assert!(header.contains("edit the description in Jira"), "{text}");
    assert!(header.contains("--resolve 0001=local"), "{text}");
    assert!(!text.contains("=== "), "{text}");
    Ok(())
}

const SHORTCUT_API: &str = "/api/v4/acme";
const SHORTCUT_TEAM: &str = "00000000-0000-4000-8000-000000000002";
const SHORTCUT_WEB: &str = "00000000-0000-4000-8000-000000000009";
const SHORTCUT_STAMP: &str = "2026-11-14T08:21:34.384Z";
const SHORTCUT_MOVED: &str = "2026-11-15T09:00:00.000Z";

fn shortcut_moved_story() -> Route {
    shortcut_json(
        200,
        &serde_json::json!({"entity": {
            "id": 1, "name": "Title", "description": "Remote body",
            "updated_at": SHORTCUT_MOVED,
        }}),
    )
}

fn shortcut_catalogue() -> shortcut_client::catalogue::Catalogue {
    shortcut_client::catalogue::Catalogue::parse(
        &serde_json::json!({
            "schema_version": 1,
            "workspace": {"slug": "acme", "name": "Acme"},
            "teams": [
                {"id": SHORTCUT_TEAM, "name": "Team 1", "mention_name": "team-1",
                 "default_workflow_id": 500, "workflow_ids": [500]},
                {"id": SHORTCUT_WEB, "name": "Web", "mention_name": "web",
                 "default_workflow_id": 500, "workflow_ids": [500]}
            ],
            "workflows": [{"id": 500, "name": "Standard", "states": [
                {"id": 501, "name": "To Do", "type": "unstarted", "position": 1}
            ]}]
        })
        .to_string(),
    )
    .expect("a valid catalogue")
}

fn shortcut_client(base: &str) -> shortcut_client::ShortcutClient {
    shortcut_client_within(base, TransportConfig::default())
}

fn shortcut_client_within(
    base: &str,
    config: TransportConfig,
) -> shortcut_client::ShortcutClient {
    let transport = shortcut_client::transport::Transport::new(
        &shortcut_client::Credentials {
            token: Secret::new("sct_rw_secret".to_owned()),
            source: TokenSource::Env,
            refusals: Vec::new(),
            notice: None,
        },
        config,
        Box::new(NoSleep),
        Box::new(NoJitter),
    )
    .expect("the shortcut transport builds");
    shortcut_client::ShortcutClient::new(
        transport,
        Url::parse(base).expect("a base URL"),
        shortcut_catalogue(),
        Some("team-1".to_owned()),
    )
}

fn shortcut_json(status: u16, body: &serde_json::Value) -> Route {
    Route::Json {
        status,
        body: body.to_string(),
    }
}

fn shortcut_entity(number: u64, body: &str) -> Route {
    shortcut_json(
        200,
        &serde_json::json!({"entity": {
            "id": number, "name": "Title", "description": body,
            "updated_at": SHORTCUT_STAMP,
        }}),
    )
}

fn shortcut_page(entities: &serde_json::Value) -> Route {
    shortcut_json(
        200,
        &serde_json::json!({"entities": entities, "next_page_url": null}),
    )
}

fn shortcut_story_server(number: u64, body: &str) -> MockHTTPServer {
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories")),
        shortcut_page(&serde_json::json!([
            {"id": number, "updated_at": SHORTCUT_STAMP}
        ])),
    );
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories/{number}")),
        shortcut_entity(number, body),
    );
    server
}

fn shortcut_baseline(
    spy: &Spy,
    client: &dyn RemoteTracker,
    id: &str,
    external: &str,
) -> Result<(), TestError> {
    let projected = client.show(&ExternalId::new(external.to_owned()))?.body;
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&support::split_entry(
            id,
            &PlainDialect,
            &earlier_item_content(external),
            &projected,
            SHORTCUT_STAMP,
        )),
    );
    Ok(())
}

fn keyed(base: &str, additional: &[&str]) -> tracker::SearchScope {
    tracker::SearchScope {
        entities: tracker::EntityScope::Keyed {
            base: Some(base.to_owned()),
            additional: additional.iter().map(|&key| key.to_owned()).collect(),
        },
        filters: Vec::new(),
    }
}

fn serve_shortcut_teams(server: &MockHTTPServer) {
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/teams")),
        shortcut_page(&serde_json::json!([
            {"id": SHORTCUT_TEAM, "name": "Team 1", "mention_name": "team-1"},
            {"id": SHORTCUT_WEB, "name": "Web", "mention_name": "web"}
        ])),
    );
    for (uuid, name) in [(SHORTCUT_TEAM, "Team 1"), (SHORTCUT_WEB, "Web")] {
        server.route(
            RequestKey::get(&format!("{SHORTCUT_API}/teams/{uuid}")),
            shortcut_json(200, &serde_json::json!({"entity": {"name": name}})),
        );
    }
}

fn shortcut_item(
    dir: &Path,
    id: &str,
    external: &str,
) -> Result<LocalItem, TestError> {
    Ok(LocalItem {
        id: id.to_owned(),
        path: item_file(dir, id, external)?,
        external_id: Some(ExternalId::new(external.to_owned())),
    })
}

fn creates_from_remote(report: &RunReport) -> Vec<&str> {
    report
        .reported
        .iter()
        .filter(|item| {
            item.planned.action() == work::sync::Action::CreateFromRemote
        })
        .map(|item| item.planned.id())
        .collect()
}

#[test]
fn shortcut_classifies_a_locally_modified_story_through_the_real_client(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let item = shortcut_item(dir.path(), "0001", "sc-14")?;
    let server = shortcut_story_server(14, "Remote body\n");
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    shortcut_baseline(&spy, &client, "0001", "sc-14")?;

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Preview,
    )
    .expect("the run must not refuse");

    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::LocallyModified
    );
    assert!(matches!(
        report.reported[0].planned.action(),
        work::sync::Action::Push(_)
    ));
    Ok(())
}

#[test]
fn shortcut_classifies_a_locally_modified_epic_through_the_real_client(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let item = shortcut_item(dir.path(), "0002", "epic-17")?;
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/epics/17")),
        shortcut_entity(17, "Remote epic body\n"),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    shortcut_baseline(&spy, &client, "0002", "epic-17")?;

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Preview,
    )
    .expect("the run must not refuse");

    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::LocallyModified
    );
    Ok(())
}

#[test]
fn shortcut_pulls_a_story_edited_only_in_shortcut() -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let item = shortcut_item(dir.path(), "0003", "sc-14")?;
    let server = shortcut_story_server(14, "Edited in Shortcut\n");
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    let local = std::fs::read_to_string(&item.path)?;
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&support::split_entry(
            "0003",
            &PlainDialect,
            &local,
            "Earlier remote body\n",
            "2026-11-13T00:00:00.000Z",
        )),
    );

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Preview,
    )
    .expect("the run must not refuse");

    assert_eq!(
        report.reported[0].planned.state(),
        SyncState::RemotelyModified
    );
    Ok(())
}

#[test]
fn shortcut_builds_a_dossier_when_both_sides_changed() -> Result<(), TestError>
{
    let dir = tempfile::tempdir()?;
    let item = shortcut_item(dir.path(), "0004", "sc-14")?;
    let server = shortcut_story_server(14, "Remote body four\n");
    serve_shortcut_teams(&server);
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories/search")),
        shortcut_page(&serde_json::json!([])),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&entry(
            "0004",
            "2026-11-13T00:00:00.000Z",
            "stale",
            "stale",
        )),
    );

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[item],
        SyncDirection::Bidirectional,
        keyed("team-1", &[]),
        RunMode::Preview,
    )
    .expect("the run must not refuse");

    let dossier = report.dossiers.first().expect("a dossier");
    let section = dossier.sections.first().expect("the bodies differ");
    assert!(section.local.contains("Local body"), "{:?}", section.local);
    assert!(
        section.remote.contains("Remote body four"),
        "{:?}",
        section.remote
    );
    Ok(())
}

#[test]
fn shortcut_discovery_searches_the_base_team_by_uuid() {
    let server = MockHTTPServer::start();
    serve_shortcut_teams(&server);
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories/search")),
        shortcut_page(&serde_json::json!([{
            "id": 15, "updated_at": SHORTCUT_STAMP,
            "team": {"id": SHORTCUT_TEAM}
        }])),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        keyed("team-1", &[]),
        RunMode::Preview,
    )
    .expect("the keyed discovery run must not refuse");

    assert_eq!(creates_from_remote(&report), ["sc-15"]);
    assert_eq!(
        server.hits(&RequestKey::get(&format!(
            "{SHORTCUT_API}/teams/{SHORTCUT_TEAM}"
        ))),
        1
    );
}

#[test]
fn shortcut_additional_teams_search_each_team_by_uuid() {
    let server = MockHTTPServer::start();
    serve_shortcut_teams(&server);
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories/search")),
        shortcut_page(&serde_json::json!([])),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    execute_as(
        "shortcut",
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        keyed("team-1", &["web"]),
        RunMode::Preview,
    )
    .expect("the broadened run must not refuse");

    for uuid in [SHORTCUT_TEAM, SHORTCUT_WEB] {
        assert_eq!(
            server.hits(&RequestKey::get(&format!(
                "{SHORTCUT_API}/teams/{uuid}"
            ))),
            1,
            "{uuid} is searched"
        );
    }
}

#[test]
fn shortcut_all_teams_searches_every_visible_team() {
    let server = MockHTTPServer::start();
    serve_shortcut_teams(&server);
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories/search")),
        shortcut_page(&serde_json::json!([])),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    execute_as(
        "shortcut",
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        tracker::SearchScope {
            entities: tracker::EntityScope::WholeWorkspace,
            filters: Vec::new(),
        },
        RunMode::Preview,
    )
    .expect("the whole-workspace run must not refuse");

    for uuid in [SHORTCUT_TEAM, SHORTCUT_WEB] {
        assert_eq!(
            server.hits(&RequestKey::get(&format!(
                "{SHORTCUT_API}/teams/{uuid}"
            ))),
            1,
            "{uuid} is searched"
        );
    }
}

#[test]
fn shortcut_additional_team_the_token_cannot_see_refuses_naming_it() {
    let server = MockHTTPServer::start();
    serve_shortcut_teams(&server);
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    spy.seed(BASELINE_PATH, &baseline_document(""));

    let error = execute_as(
        "shortcut",
        &client,
        &spy,
        &[],
        SyncDirection::Bidirectional,
        keyed("team-1", &["nobody"]),
        RunMode::Preview,
    )
    .err()
    .expect("an unknown team key refuses");

    match error {
        work_adapters::sync::run::RunError::DiscoveryUnconfigured {
            detail,
        } => {
            assert!(detail.contains("nobody"), "{detail}");
        }
        other => panic!("expected DiscoveryUnconfigured, got {other:?}"),
    }
    assert_eq!(
        server
            .hits(&RequestKey::get(&format!("{SHORTCUT_API}/stories/search"))),
        0
    );
}

#[test]
fn shortcut_push_refused_403_is_retryable_and_nothing_landed(
) -> Result<(), TestError> {
    let dir = tempfile::tempdir()?;
    let item = shortcut_item(dir.path(), "0005", "sc-14")?;
    let server = shortcut_story_server(14, "Remote body\n");
    server.route(
        RequestKey::new("PATCH", &format!("{SHORTCUT_API}/stories/14")),
        shortcut_json(
            403,
            &serde_json::json!({"message": "Insufficient scope"}),
        ),
    );
    server.route(
        RequestKey::get("/api/v4/whoami"),
        shortcut_json(
            200,
            &serde_json::json!({"entity": {
                "workspace": {"slug": "acme", "name": "Acme"},
                "member": {"id": "m", "mention_name": "ada"},
                "authorization": {"scopes": ["read"]}
            }}),
        ),
    );
    let client = shortcut_client(&server.base_url());
    let spy = Spy::default();
    shortcut_baseline(&spy, &client, "0005", "sc-14")?;

    let report = execute_as(
        "shortcut",
        &client,
        &spy,
        &[item],
        SyncDirection::PushOnly,
        tracker::SearchScope::default(),
        RunMode::Apply,
    )
    .expect("the run must not refuse");

    let work_adapters::sync::report::ItemOutcome::Failed(error) =
        &report.reported[0].outcome
    else {
        panic!("a read-only token cannot push");
    };
    assert_eq!(
        error.class(),
        work_adapters::sync::apply::FailureClass::Retryable
    );
    assert_eq!(
        error.progress(),
        work_adapters::sync::apply::ItemProgress::NothingLanded
    );
    assert!(
        error.to_string().contains("the token has only the"),
        "{error}"
    );
    Ok(())
}

#[test]
fn shortcut_push_sends_the_body_to_the_story_and_the_epic(
) -> Result<(), TestError> {
    for (id, external, entity) in [
        ("0006", "sc-14", "stories/14"),
        ("0007", "epic-17", "epics/17"),
    ] {
        let dir = tempfile::tempdir()?;
        let item = shortcut_item(dir.path(), id, external)?;
        let server = shortcut_story_server(14, "Remote body\n");
        let entity_path = format!("{SHORTCUT_API}/{entity}");
        let number = if external.starts_with("sc-") { 14 } else { 17 };
        server.route(
            RequestKey::get(&entity_path),
            shortcut_entity(number, "Remote body\n"),
        );
        server.route(
            RequestKey::new("PATCH", &entity_path),
            shortcut_entity(number, "Local body\n"),
        );
        let client = shortcut_client(&server.base_url());
        let spy = Spy::default();
        shortcut_baseline(&spy, &client, id, external)?;

        let report = execute_as(
            "shortcut",
            &client,
            &spy,
            &[item],
            SyncDirection::PushOnly,
            tracker::SearchScope::default(),
            RunMode::Apply,
        )
        .expect("the run must not refuse");

        assert!(
            matches!(
                report.reported[0].outcome,
                work_adapters::sync::report::ItemOutcome::Applied
            ),
            "{external}"
        );
        let sent: serde_json::Value = serde_json::from_slice(
            &server
                .last_body(&RequestKey::new("PATCH", &entity_path))
                .expect("a PATCH was sent"),
        )?;
        assert_eq!(
            sent,
            serde_json::json!({"description": "\nLocal body"}),
            "{external}"
        );
    }
    Ok(())
}

#[test]
fn shortcut_search_stops_at_one_deadline_across_its_teams() {
    let server = MockHTTPServer::start();
    serve_shortcut_teams(&server);
    let search = RequestKey::get(&format!("{SHORTCUT_API}/stories/search"));
    server.route(
        search.clone(),
        Route::Sequence(vec![
            Route::Delayed {
                delay: std::time::Duration::from_millis(400),
                route: Box::new(shortcut_page(&serde_json::json!([]))),
            },
            shortcut_page(&serde_json::json!([])),
        ]),
    );
    let client = shortcut_client_within(
        &server.base_url(),
        TransportConfig {
            deadline: std::time::Duration::from_millis(300),
            ..TransportConfig::default()
        },
    );

    let (_, completeness) = client
        .search_stories(&keyed(SHORTCUT_TEAM, &[SHORTCUT_WEB]))
        .expect("the search must not refuse");

    assert_eq!(server.hits(&search), 1, "the second team is not searched");
    assert!(!completeness.is_complete());
}

const PUSH_TITLE: &str = "Add search";
const PUSH_DRAFT_ID: &str = "draft-k7mq3x";
const PUSH_DRAFT: &str = "meta/work/drafts/draft-k7mq3x-add-search.md";

fn json_reply(status: u16, body: &serde_json::Value) -> Route {
    Route::Json {
        status,
        body: body.to_string(),
    }
}

/// How the tracker stores what it was sent: as sent, or with its dotted
/// token turned into a link; or how its read-back fails.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum ReadBackForm {
    AsSent,
    Linked,
    Unreadable,
}

impl ReadBackForm {
    fn stored(self, body: &str) -> String {
        match self {
            Self::AsSent | Self::Unreadable => body.to_owned(),
            Self::Linked => {
                body.replace("crates.io", "[crates.io](<http://crates.io>)")
            }
        }
    }

    fn read_back(self, tracker: Tracker, stored: &Stored<'_>) -> Route {
        match self {
            Self::Unreadable => Route::Status(404),
            Self::AsSent | Self::Linked => tracker.shown(stored),
        }
    }
}

/// Whether the item's entry carried a rewrite mark before the push.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum EarlierMark {
    Unmarked,
    Marked,
}

impl EarlierMark {
    fn on(self, fragment: String) -> String {
        match self {
            Self::Unmarked => fragment,
            Self::Marked => {
                let open = fragment
                    .strip_suffix('}')
                    .expect("an entry fragment is an object");
                format!("{open},\"rewritten_on_push\":{EARLIER_MARK}}}")
            }
        }
    }
}

const EARLIER_MARK: &str = "{\"lines\":[{\"section\":\"Earlier\",\
    \"sent\":\"before\",\"stored\":\"after\"}],\"more\":0,\
        \"digest\":\"earlier\",\"sections\":[\"Earlier\"]}";

/// What a push reported, and the rewrite mark it left on the item's entry.
struct Pushed {
    noticed: Vec<Noticed>,
    kinds: Vec<RewriteKind>,
    mark: MarkState,
}

fn kinds_in(report: &RunReport) -> Vec<RewriteKind> {
    report
        .reported
        .iter()
        .filter_map(|item| item.rewrite.as_ref())
        .map(|notice| notice.kind)
        .collect()
}

fn mark_in(baseline: Option<&str>, id: &str) -> MarkState {
    let (baseline, _) = work_adapters::sync::baseline::Baseline::read(baseline);
    match baseline.get(id) {
        Some(work_adapters::sync::baseline::Entry::Split(entry)) => {
            entry.mark().clone()
        }
        other => panic!("{id} has no recipe-1 entry: {other:?}"),
    }
}

fn marked_lines(mark: &MarkState) -> Vec<(String, String)> {
    mark.mark()
        .map(|mark| {
            mark.rewritten_lines()
                .lines
                .into_iter()
                .map(|line| (line.sent.clone(), line.stored.clone()))
                .collect()
        })
        .unwrap_or_default()
}

/// The rewrite a push reported: the file it names and the lines that
/// changed meaning, sent then stored.
#[derive(Debug, PartialEq, Eq)]
struct Noticed {
    path: Option<PathBuf>,
    lines: Vec<(String, String)>,
}

fn noticed_in(report: &RunReport) -> Vec<Noticed> {
    report
        .reported
        .iter()
        .filter_map(|item| item.rewrite.as_ref())
        .map(|notice| Noticed {
            path: Some(notice.path.clone()),
            lines: notice
                .lines
                .lines
                .iter()
                .map(|line| (line.sent.clone(), line.stored.clone()))
                .collect(),
        })
        .collect()
}

#[derive(Debug, Clone, Copy)]
enum PushEntryPoint {
    SyncUpdate,
    SyncCreateOfUnsyncedItem,
    PromotionCreate,
    PromotionRetitle,
}

/// What the remote holds at one read, as its tracker stores it.
struct Stored<'a> {
    title: &'a str,
    body: &'a str,
}

enum PushServer {
    Http(MockHTTPServer),
    GraphQl(MockGraphQLServer),
}

/// A tracker's mock answering a listing, creates, updates and a sequence of
/// reads, with the client pointed at it.
struct PushRemote {
    tracker: Tracker,
    server: PushServer,
    client: Box<dyn RemoteTracker>,
}

impl Tracker {
    const fn integration(self) -> &'static str {
        match self {
            Self::Jira => "jira",
            Self::Linear => "linear",
            Self::Shortcut => "shortcut",
        }
    }

    fn dialect(self) -> Box<dyn tracker::BodyDialect> {
        match self {
            Self::Jira => Box::new(JiraBodyDialect),
            Self::Linear | Self::Shortcut => Box::new(PlainDialect),
        }
    }

    fn shown(self, stored: &Stored<'_>) -> Route {
        let stamp = self.baseline_stamp();
        let body = match self {
            Self::Jira => serde_json::json!({
                "key": "ENG-1",
                "fields": {
                    "updated": stamp,
                    "summary": stored.title,
                    "description":
                        adf::markdown_to_document(stored.body, None)
                            .expect("the stored body converts to ADF"),
                },
            }),
            Self::Linear => serde_json::json!({"data": {"issue": {
                "id": "i", "identifier": "ENG-1", "title": stored.title,
                "updatedAt": stamp, "description": stored.body,
            }}}),
            Self::Shortcut => serde_json::json!({"entity": {
                "id": 1, "name": stored.title, "description": stored.body,
                "updated_at": stamp,
            }}),
        };
        Route::Json {
            status: 200,
            body: body.to_string(),
        }
    }

    fn serve_push(self, reads: &[Stored<'_>]) -> PushRemote {
        self.serve_push_reading(
            reads.iter().map(|read| self.shown(read)).collect(),
        )
    }

    fn serve_push_reading(self, reads: Vec<Route>) -> PushRemote {
        let shows = Route::Sequence(reads);
        let stamp = self.baseline_stamp();
        let (server, client) = match self {
            Self::Jira => serve_jira_push(shows, stamp),
            Self::Linear => serve_linear_push(shows, stamp),
            Self::Shortcut => serve_shortcut_push(shows, stamp),
        };
        PushRemote {
            tracker: self,
            server,
            client,
        }
    }
}

type Served = (PushServer, Box<dyn RemoteTracker>);

fn serve_jira_push(shows: Route, stamp: &str) -> Served {
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::post("/rest/api/3/search/jql"),
        json_reply(
            200,
            &serde_json::json!({"issues": [
                {"key": "ENG-1", "fields": {"updated": stamp}}
            ]}),
        ),
    );
    server.route(RequestKey::get("/rest/api/3/issue/ENG-1"), shows);
    server.route(
        RequestKey::post("/rest/api/3/issue"),
        json_reply(201, &serde_json::json!({"id": "10000", "key": "ENG-1"})),
    );
    server.route(
        RequestKey::new("PUT", "/rest/api/3/issue/ENG-1"),
        Route::Status(204),
    );
    let client = jira_client(&server.base_url(), TransportConfig::default());
    (PushServer::Http(server), Box::new(client))
}

fn serve_linear_push(shows: Route, stamp: &str) -> Served {
    let server = MockGraphQLServer::start();
    server.answer(
        "issues",
        json_reply(
            200,
            &serde_json::json!({"data": {"issues": {
                "nodes": [{
                    "id": "i", "identifier": "ENG-1",
                    "title": PUSH_TITLE, "updatedAt": stamp,
                }],
                "pageInfo": {
                    "hasNextPage": false, "endCursor": null,
                },
            }}}),
        ),
    );
    server.answer("issue", shows);
    server.answer(
        "issueCreate",
        json_reply(
            200,
            &serde_json::json!({"data": {"issueCreate": {
                "success": true,
                "issue": {"id": "i", "identifier": "ENG-1"},
            }}}),
        ),
    );
    server.answer(
        "issueUpdate",
        json_reply(
            200,
            &serde_json::json!({"data": {"issueUpdate": {
                "success": true,
                "issue": {"id": "i", "identifier": "ENG-1"},
            }}}),
        ),
    );
    let client = linear_client(&server.base_url(), TransportConfig::default());
    (PushServer::GraphQl(server), Box::new(client))
}

fn serve_shortcut_push(shows: Route, stamp: &str) -> Served {
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::get(&format!("{SHORTCUT_API}/stories")),
        shortcut_page(&serde_json::json!([
            {"id": 1, "updated_at": stamp}
        ])),
    );
    server.route(RequestKey::get(&format!("{SHORTCUT_API}/stories/1")), shows);
    server.route(
        RequestKey::post(&format!("{SHORTCUT_API}/stories")),
        json_reply(
            201,
            &serde_json::json!({"entity": {
                "id": 1, "name": PUSH_TITLE, "updated_at": stamp,
            }}),
        ),
    );
    server.route(
        RequestKey::new("PATCH", &format!("{SHORTCUT_API}/stories/1")),
        json_reply(
            200,
            &serde_json::json!({"entity": {
                "id": 1, "name": PUSH_TITLE, "updated_at": stamp,
            }}),
        ),
    );
    let client = shortcut_client(&server.base_url());
    (PushServer::Http(server), Box::new(client))
}

impl PushRemote {
    fn create_key(&self) -> RequestKey {
        match self.tracker {
            Tracker::Jira => RequestKey::post("/rest/api/3/issue"),
            Tracker::Linear => RequestKey::post("/graphql"),
            Tracker::Shortcut => {
                RequestKey::post(&format!("{SHORTCUT_API}/stories"))
            }
        }
    }

    fn update_key(&self) -> RequestKey {
        match self.tracker {
            Tracker::Jira => RequestKey::new("PUT", "/rest/api/3/issue/ENG-1"),
            Tracker::Linear => RequestKey::post("/graphql"),
            Tracker::Shortcut => {
                RequestKey::new("PATCH", &format!("{SHORTCUT_API}/stories/1"))
            }
        }
    }

    fn sent(
        &self,
        http: &RequestKey,
        operation: &str,
    ) -> Vec<serde_json::Value> {
        let bodies = match &self.server {
            PushServer::Http(server) => server.bodies(http),
            PushServer::GraphQl(server) => server.bodies(operation),
        };
        bodies
            .iter()
            .map(|body| serde_json::from_slice(body).expect("a JSON request"))
            .collect()
    }

    fn description(&self, request: &serde_json::Value) -> serde_json::Value {
        match self.tracker {
            Tracker::Jira => request["fields"]["description"].clone(),
            Tracker::Linear => {
                request["variables"]["input"]["description"].clone()
            }
            Tracker::Shortcut => request["description"].clone(),
        }
    }

    fn created_descriptions(&self) -> Vec<serde_json::Value> {
        self.sent(&self.create_key(), "issueCreate")
            .iter()
            .map(|request| self.description(request))
            .collect()
    }

    fn updated_descriptions(&self) -> Vec<serde_json::Value> {
        self.sent(&self.update_key(), "issueUpdate")
            .iter()
            .map(|request| self.description(request))
            .collect()
    }

    /// The description this tracker is sent for `body`: escaped for Linear
    /// alone, converted to ADF for Jira, and as given for Shortcut.
    fn expected_description(&self, body: &str) -> serde_json::Value {
        match self.tracker {
            Tracker::Jira => adf::markdown_to_document(body, None)
                .expect("the body converts to ADF"),
            Tracker::Linear => {
                serde_json::Value::from(hand_escaped_for_linear(body))
            }
            Tracker::Shortcut => serde_json::Value::from(body),
        }
    }
}

/// Records each link without writing it, so the item file on disk is left as
/// it was before the push.
#[derive(Default)]
struct LinkRecordingAuthor {
    linked: RefCell<Vec<ExternalId>>,
}

impl work_adapters::sync::create::LocalAuthor for LinkRecordingAuthor {
    fn author_from_remote(
        &self,
        _issue: &work_adapters::sync::create::DiscoveredIssue,
    ) -> Result<
        work_adapters::sync::create::AuthoredLocal,
        work_adapters::sync::create::AuthorError,
    > {
        panic!("a push never authors from a discovery")
    }

    fn link_external_id(
        &self,
        _path: &Path,
        external_id: &ExternalId,
    ) -> Result<(), work_adapters::sync::create::AuthorError> {
        self.linked.borrow_mut().push(external_id.clone());
        Ok(())
    }
}

fn push_run(
    remote: &PushRemote,
    spy: &Spy,
    items: &[LocalItem],
    author: &dyn work_adapters::sync::create::LocalAuthor,
    mode: RunMode,
) -> RunReport {
    let clock = FixedClock(1_700_000_000);
    let status = AlwaysClean;
    let ports = SyncPorts {
        tracker: remote.client.as_ref(),
        parser: &CommonMarkBody,
        status: &status,
        files: support::sync_files(spy),
        clock: &clock,
        author,
        recovery_labels: &support::LabelsEveryId,
    };
    let mut store = BaselineStore::new(PathBuf::from(BASELINE_PATH), spy, spy);
    let integrations_root = std::env::temp_dir();
    let request = SyncRequest {
        corpus: items,
        inventory: &work_adapters::sync::fetch::inventory_of(items),
        selection: ItemSelection::All,
        direction: SyncDirection::PushOnly,
        strategy: RetrievalStrategy::Bulk,
        resolutions: &BTreeMap::new(),
        pending_push_orders: &BTreeMap::new(),
        max_pulls: tracker::Ceiling::Bounded(25),
        max_pushes: tracker::Ceiling::Bounded(25),
        mode,
        integrations_root: &integrations_root,
        integration: remote.tracker.integration(),
        promote: true,
        scope: tracker::SearchScope::default(),
    };
    run(&ports, &mut store, &request)
        .unwrap_or_else(|error| panic!("the run must not refuse: {error:?}"))
}

fn assert_applied(report: &RunReport, case: &str) {
    let failures: Vec<String> = report
        .failures()
        .map(|failure| format!("{failure:?}"))
        .collect();
    assert!(failures.is_empty(), "{case}: {failures:?}");
    assert!(
        report.reported.iter().all(|item| matches!(
            item.outcome,
            work_adapters::sync::report::ItemOutcome::Applied
        )),
        "{case}: not every item applied"
    );
}

struct PushedItem {
    _dir: tempfile::TempDir,
    path: PathBuf,
    content: String,
}

impl PushedItem {
    fn written(frontmatter: &str) -> Result<Self, TestError> {
        let dir = tempfile::tempdir()?;
        let path = dir.path().join("0001.md");
        let content = format!("{frontmatter}{NEEDS_BOTH_LINEAR_ESCAPES}");
        std::fs::write(&path, &content)?;
        Ok(Self {
            _dir: dir,
            path,
            content,
        })
    }

    fn body(&self) -> String {
        digest::split_frontmatter_and_body(&self.content)
            .map(|(_, body)| body)
            .unwrap_or_default()
    }

    fn assert_unchanged(&self, spy: &Spy, case: &str) -> Result<(), TestError> {
        assert_eq!(
            std::fs::read_to_string(&self.path)?,
            self.content,
            "{case}"
        );
        assert_eq!(written(spy, &self.path), None, "{case}");
        Ok(())
    }
}

fn sync_update_escapes(
    tracker: Tracker,
    form: ReadBackForm,
    earlier: EarlierMark,
) -> Result<Pushed, TestError> {
    let case = format!("{tracker:?}/SyncUpdate/{form:?}/{earlier:?}");
    let item = PushedItem::written(&format!(
        "---\ntitle: \"{PUSH_TITLE}\"\nexternal_id: \"{}\"\n---\n",
        tracker.key()
    ))?;
    let earlier_remote = Stored {
        title: PUSH_TITLE,
        body: "Remote body\n",
    };
    let pushed = item.body();
    let read_back = form.stored(&pushed);
    let stored = Stored {
        title: PUSH_TITLE,
        body: &read_back,
    };
    let probe = tracker.serve_push(&[earlier_remote]);
    let projected = probe
        .client
        .show(&ExternalId::new(tracker.key().to_owned()))?
        .body;
    let spy = Spy::default();
    spy.seed(
        BASELINE_PATH,
        &baseline_document(&earlier.on(support::split_entry(
            "0001",
            tracker.dialect().as_ref(),
            &format!(
                "---\ntitle: \"{PUSH_TITLE}\"\nexternal_id: \"{}\"\n---\n\
                 Earlier body\n",
                tracker.key()
            ),
            &projected,
            tracker.baseline_stamp(),
        ))),
    );
    let remote = tracker.serve_push_reading(vec![
        tracker.shown(&Stored {
            title: PUSH_TITLE,
            body: "Remote body\n",
        }),
        form.read_back(tracker, &stored),
    ]);
    let items = [LocalItem {
        id: "0001".to_owned(),
        path: item.path.clone(),
        external_id: Some(ExternalId::new(tracker.key().to_owned())),
    }];

    let report = push_run(&remote, &spy, &items, &UnusedAuthor, RunMode::Apply);

    assert_applied(&report, &case);
    assert_eq!(
        remote.updated_descriptions(),
        [remote.expected_description(&pushed)],
        "{case}"
    );
    item.assert_unchanged(&spy, &case)?;
    let baseline = written(&spy, Path::new(BASELINE_PATH));
    assert!(
        baseline
            .as_deref()
            .is_some_and(|baseline| baseline.contains("\"0001\"")),
        "{case}: the baseline is recorded"
    );
    if matches!(tracker, Tracker::Linear) && form == ReadBackForm::AsSent {
        let again =
            push_run(&remote, &spy, &items, &UnusedAuthor, RunMode::Preview);
        assert_eq!(
            again.reported[0].planned.state(),
            SyncState::Synced,
            "{case}"
        );
    }
    Ok(Pushed {
        noticed: noticed_in(&report),
        kinds: kinds_in(&report),
        mark: mark_in(baseline.as_deref(), "0001"),
    })
}

fn sync_create_escapes(
    tracker: Tracker,
    form: ReadBackForm,
    earlier: EarlierMark,
) -> Result<Pushed, TestError> {
    let case =
        format!("{tracker:?}/SyncCreateOfUnsyncedItem/{form:?}/{earlier:?}");
    let content = format!(
        "---\nid: \"0001\"\ntitle: \"{PUSH_TITLE}\"\nkind: story\n---\n"
    );
    let item = PushedItem::written(&content)?;
    let pushed = item.body();
    let read_back = form.stored(&pushed);
    let remote = tracker.serve_push_reading(vec![form.read_back(
        tracker,
        &Stored {
            title: PUSH_TITLE,
            body: &read_back,
        },
    )]);
    let spy = Spy::default();
    let earlier_entry = match earlier {
        EarlierMark::Unmarked => String::new(),
        EarlierMark::Marked => earlier.on(support::split_entry(
            "0001",
            tracker.dialect().as_ref(),
            &format!("{content}Earlier body\n"),
            "Earlier remote\n",
            tracker.baseline_stamp(),
        )),
    };
    spy.seed(BASELINE_PATH, &baseline_document(&earlier_entry));
    let author = LinkRecordingAuthor::default();
    let items = [LocalItem {
        id: "0001".to_owned(),
        path: item.path.clone(),
        external_id: None,
    }];

    let report = push_run(&remote, &spy, &items, &author, RunMode::Apply);

    assert_applied(&report, &case);
    assert_eq!(
        author.linked.into_inner(),
        [ExternalId::new(tracker.key().to_owned())],
        "{case}"
    );
    assert_eq!(
        remote.created_descriptions(),
        [remote.expected_description(&pushed)],
        "{case}"
    );
    item.assert_unchanged(&spy, &case)?;
    Ok(Pushed {
        noticed: noticed_in(&report),
        kinds: kinds_in(&report),
        mark: mark_in(
            written(&spy, Path::new(BASELINE_PATH)).as_deref(),
            "0001",
        ),
    })
}

struct PromotionRepo {
    dir: tempfile::TempDir,
}

impl PromotionRepo {
    fn new() -> Result<Self, TestError> {
        let repo = Self {
            dir: tempfile::tempdir()?,
        };
        let draft = repo.path(PUSH_DRAFT);
        std::fs::create_dir_all(draft.parent().ok_or("no parent")?)?;
        std::fs::write(
            &draft,
            format!(
                "---\nid: \"{PUSH_DRAFT_ID}\"\ntitle: \"{PUSH_TITLE}\"\n\
                 kind: \"story\"\n---\n\n# {PUSH_DRAFT_ID}: {PUSH_TITLE}\n\n\
                 {NEEDS_BOTH_LINEAR_ESCAPES}"
            ),
        )?;
        Ok(repo)
    }

    fn path(&self, relative: &str) -> PathBuf {
        self.dir.path().join(relative)
    }

    fn mark(&self, tracker: Tracker) -> Result<MarkState, TestError> {
        let baseline = std::fs::read_to_string(
            self.path(".accelerator/state/integrations")
                .join(tracker.integration())
                .join("last-sync.json"),
        )?;
        Ok(mark_in(Some(&baseline), tracker.key()))
    }

    fn draft_body(&self) -> Result<String, TestError> {
        let content = std::fs::read_to_string(self.path(PUSH_DRAFT))?;
        Ok(digest::split_frontmatter_and_body(&content)
            .map(|(_, body)| body)
            .unwrap_or_default())
    }

    fn promote(
        &self,
        tracker: Tracker,
        client: &dyn RemoteTracker,
    ) -> work_adapters::promotion::PromotionAttempt {
        let store = corpus_adapters::FileCorpusStore::new(self.dir.path());
        let fs = corpus_adapters::RealFs;
        let roots = vec![self.path("meta")];
        let work_dir = self.path("meta/work");
        let locks = corpus_adapters::LockdirLock::with_options(
            &work_dir,
            store::lock::LockOptions {
                ceiling_ms: 1,
                base_ms: 1,
                cap_ms: 1,
            },
        );
        let state = self.path(".accelerator/state");
        let recovery =
            corpus_adapters::FileRecoveryCopies::new(&state, self.path("meta"));
        let integrations = state.join("integrations");
        let baseline = BaselineStore::new(
            integrations
                .join(tracker.integration())
                .join("last-sync.json"),
            &fs,
            &store,
        );
        let scheme = work::id_scheme::IdScheme::under_any_tracker(
            work::id_pattern::IdPattern::parse(work::id_scheme::TRACKER_TOKEN)
                .expect("the tracker pattern parses"),
            None,
        );
        let retirement = work_adapters::retirement::RetirementPorts {
            files: work_adapters::retirement::RetirementFiles {
                reader: &fs,
                writer: &store,
                creator: &store,
                remover: &store,
                file_locks: &locks,
                recovery: &recovery,
            },
            layout: work_adapters::retirement::CorpusLayout {
                roots: &roots,
                work_dir: &work_dir,
                scheme: &scheme,
            },
            walker: &fs,
            status: &AlwaysClean,
            lock: &locks,
            baseline: Some(&baseline),
        };
        let records =
            work_adapters::promotion_records::FilePromotionRecords::new(
                &integrations,
                tracker.integration(),
                &store,
            );
        work_adapters::promotion::promote(
            &work::draft_id::DraftId::parse(PUSH_DRAFT_ID).expect("a draft id"),
            &work::promotion::PromotionMode::Standard,
            &work_adapters::promotion::PromotionPorts {
                tracker: client,
                parser: &CommonMarkBody,
                retirement: &retirement,
                records: &records,
            },
            &support::identity_run().expect("no identity run is held"),
        )
    }
}

/// How the tracker stores the draft as created, then as retitled.
#[derive(Debug, Clone, Copy)]
struct PromotionReadBacks {
    created: ReadBackForm,
    retitled: ReadBackForm,
}

impl PromotionReadBacks {
    const fn both(form: ReadBackForm) -> Self {
        Self {
            created: form,
            retitled: form,
        }
    }
}

fn promotion_escapes(
    tracker: Tracker,
    entry_point: PushEntryPoint,
    forms: PromotionReadBacks,
) -> Result<Pushed, TestError> {
    let case = format!("{tracker:?}/{entry_point:?}/{forms:?}");
    let repo = PromotionRepo::new()?;
    let draft_body = repo.draft_body()?;
    let promoted_body = draft_body.replace(PUSH_DRAFT_ID, tracker.key());
    let drafted_read_back = forms.created.stored(&draft_body);
    let promoted_read_back = forms.retitled.stored(&promoted_body);
    let as_drafted = || Stored {
        title: PUSH_TITLE,
        body: &drafted_read_back,
    };
    let as_promoted = || Stored {
        title: PUSH_TITLE,
        body: &promoted_read_back,
    };
    let remote = tracker.serve_push(&[
        as_drafted(),
        as_drafted(),
        as_promoted(),
        as_promoted(),
    ]);

    let attempt = repo.promote(tracker, remote.client.as_ref());

    assert!(attempt.result.is_ok(), "{case}: {:?}", attempt.result);
    match entry_point {
        PushEntryPoint::PromotionCreate => assert_eq!(
            remote.created_descriptions(),
            [remote.expected_description(&draft_body)],
            "{case}"
        ),
        _ => assert_eq!(
            remote.updated_descriptions(),
            [remote.expected_description(&promoted_body)],
            "{case}"
        ),
    }
    let noticed = match attempt.verdict.into_fidelity() {
        Some(work::sync::PushFidelity::Rewritten { changes }) => {
            vec![Noticed {
                path: None,
                lines: changes
                    .as_slice()
                    .iter()
                    .map(|line| (line.sent.clone(), line.stored.clone()))
                    .collect(),
            }]
        }
        _ => Vec::new(),
    };
    Ok(Pushed {
        noticed,
        kinds: Vec::new(),
        mark: repo.mark(tracker)?,
    })
}

const TRACKERS: [Tracker; 3] =
    [Tracker::Jira, Tracker::Linear, Tracker::Shortcut];

const PUSH_ENTRY_POINTS: [PushEntryPoint; 4] = [
    PushEntryPoint::SyncUpdate,
    PushEntryPoint::SyncCreateOfUnsyncedItem,
    PushEntryPoint::PromotionCreate,
    PushEntryPoint::PromotionRetitle,
];

fn push_through(
    tracker: Tracker,
    entry_point: PushEntryPoint,
    form: ReadBackForm,
) -> Result<Pushed, TestError> {
    push_over(tracker, entry_point, form, EarlierMark::Unmarked)
}

fn push_over(
    tracker: Tracker,
    entry_point: PushEntryPoint,
    form: ReadBackForm,
    earlier: EarlierMark,
) -> Result<Pushed, TestError> {
    match entry_point {
        PushEntryPoint::SyncUpdate => {
            sync_update_escapes(tracker, form, earlier)
        }
        PushEntryPoint::SyncCreateOfUnsyncedItem => {
            sync_create_escapes(tracker, form, earlier)
        }
        PushEntryPoint::PromotionCreate | PushEntryPoint::PromotionRetitle => {
            promotion_escapes(
                tracker,
                entry_point,
                PromotionReadBacks::both(form),
            )
        }
    }
}

#[test]
fn every_push_entry_point_escapes_for_linear_alone() -> Result<(), TestError> {
    for tracker in TRACKERS {
        for entry_point in PUSH_ENTRY_POINTS {
            push_through(tracker, entry_point, ReadBackForm::AsSent)?;
        }
    }
    Ok(())
}

#[test]
fn every_push_entry_point_is_silent_for_a_faithful_read_back(
) -> Result<(), TestError> {
    for tracker in TRACKERS {
        for entry_point in PUSH_ENTRY_POINTS {
            assert_eq!(
                push_through(tracker, entry_point, ReadBackForm::AsSent)?
                    .noticed,
                [],
                "{tracker:?}/{entry_point:?}"
            );
        }
    }
    Ok(())
}

#[test]
fn every_push_entry_point_notices_a_rewritten_read_back(
) -> Result<(), TestError> {
    for tracker in TRACKERS {
        for entry_point in PUSH_ENTRY_POINTS {
            let case = format!("{tracker:?}/{entry_point:?}");
            let noticed =
                push_through(tracker, entry_point, ReadBackForm::Linked)?
                    .noticed;
            assert_eq!(noticed.len(), 1, "{case}: {noticed:?}");
            assert_eq!(noticed[0].lines.len(), 1, "{case}: {noticed:?}");
            let (sent, stored) = &noticed[0].lines[0];
            assert_eq!(sent, "See crates.io.", "{case}");
            assert!(stored.contains("[crates.io]"), "{case}: {stored}");
            if let Some(path) = &noticed[0].path {
                assert!(path.ends_with("0001.md"), "{case}: {path:?}");
            }
        }
    }
    Ok(())
}

#[test]
fn a_promotion_is_judged_by_its_landed_retitle_alone() -> Result<(), TestError>
{
    for tracker in TRACKERS {
        let pushed = promotion_escapes(
            tracker,
            PushEntryPoint::PromotionRetitle,
            PromotionReadBacks {
                created: ReadBackForm::Linked,
                retitled: ReadBackForm::AsSent,
            },
        )?;
        assert_eq!(pushed.noticed, [], "{tracker:?}");
        assert_eq!(pushed.mark, MarkState::Preserved, "{tracker:?}");
    }
    Ok(())
}

#[test]
fn a_rewritten_push_marks_the_entry() -> Result<(), TestError> {
    for tracker in TRACKERS {
        for entry_point in PUSH_ENTRY_POINTS {
            for earlier in [EarlierMark::Unmarked, EarlierMark::Marked] {
                if is_promotion(entry_point) && earlier == EarlierMark::Marked {
                    continue;
                }
                let case = format!("{tracker:?}/{entry_point:?}/{earlier:?}");
                let pushed = push_over(
                    tracker,
                    entry_point,
                    ReadBackForm::Linked,
                    earlier,
                )?;
                let lines = marked_lines(&pushed.mark);
                assert_eq!(lines.len(), 1, "{case}: {lines:?}");
                assert_eq!(lines[0].0, "See crates.io.", "{case}");
                assert!(lines[0].1.contains("[crates.io]"), "{case}");
            }
        }
    }
    Ok(())
}

#[test]
fn a_faithful_push_clears_the_mark() -> Result<(), TestError> {
    for tracker in TRACKERS {
        for entry_point in PUSH_ENTRY_POINTS {
            let earlier = if is_promotion(entry_point) {
                EarlierMark::Unmarked
            } else {
                EarlierMark::Marked
            };
            let pushed =
                push_over(tracker, entry_point, ReadBackForm::AsSent, earlier)?;
            assert_eq!(
                pushed.mark,
                MarkState::Preserved,
                "{tracker:?}/{entry_point:?}/{earlier:?}"
            );
        }
    }
    Ok(())
}

#[test]
fn an_unjudged_push_keeps_the_mark() -> Result<(), TestError> {
    for tracker in TRACKERS {
        let pushed = sync_update_escapes(
            tracker,
            ReadBackForm::Unreadable,
            EarlierMark::Marked,
        )?;
        assert_eq!(
            marked_lines(&pushed.mark),
            [("before".to_owned(), "after".to_owned())],
            "{tracker:?}"
        );
    }
    Ok(())
}

#[test]
fn a_marked_item_with_an_unjudged_push_is_still_noticed(
) -> Result<(), TestError> {
    for tracker in TRACKERS {
        let pushed = sync_update_escapes(
            tracker,
            ReadBackForm::Unreadable,
            EarlierMark::Marked,
        )?;
        assert_eq!(pushed.kinds, [RewriteKind::StillOnPush], "{tracker:?}");
        assert_eq!(
            pushed.noticed[0].lines,
            [("before".to_owned(), "after".to_owned())],
            "{tracker:?}"
        );
    }
    Ok(())
}

#[test]
fn a_fresh_create_starts_unmarked() -> Result<(), TestError> {
    for tracker in TRACKERS {
        for earlier in [EarlierMark::Unmarked, EarlierMark::Marked] {
            let pushed = sync_create_escapes(
                tracker,
                ReadBackForm::Unreadable,
                earlier,
            )?;
            assert_eq!(
                pushed.mark,
                MarkState::Unjudged,
                "{tracker:?}/{earlier:?}"
            );
        }
    }
    Ok(())
}

const fn is_promotion(entry_point: PushEntryPoint) -> bool {
    matches!(
        entry_point,
        PushEntryPoint::PromotionCreate | PushEntryPoint::PromotionRetitle
    )
}
