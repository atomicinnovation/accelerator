#![cfg(feature = "test-loopback")]
#![allow(clippy::expect_used, clippy::panic)]

mod support;

use std::process::Child;
use std::sync::mpsc;
use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use http_test_support::refused_base_url;
use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;
use research::sources::metadata::RECOMMENDED_KEYS;
use research::sources::service::CrossrefPool;
use research::sources::service::Service;
use support::arxiv_fixture;
use support::assert_no_needless_wait;
use support::assert_turn_taken_at_once;
use support::config_with;
use support::crossref_fixture;
use support::doi_binding;
use support::fetch;
use support::fetch_from;
use support::search_binding;
use support::spawn_in_real_time;
use support::spawn_in_real_time_with;
use support::wall_now;
use support::web_fixture;
use support::LegacyFile;
use support::Project;
use support::Run;
use support::SeededTicket;
use support::Wait;
use support::CALL_BUDGET_MS;
use support::CLOCK_EPOCH_MS;

const PUBLIC: Service = Service::Crossref(CrossrefPool::Public);
const POLITE: Service = Service::Crossref(CrossrefPool::Polite);
const MAILTO: &str = "ACCELERATOR_CROSSREF_MAILTO";
const PROCEEDINGS: &str = "10.1145/371920.372066";
const PROCEEDINGS_OK: &str = "{\"status\":\"ok\",\"metadata\":{\"publisher\":\
                              \"ACM\"},\"venue\":\"Proceedings of the 10th \
                              international conference on World Wide Web\"}\n";
const EMPTY_OK: &str = "{\"status\":\"ok\",\"metadata\":{}}\n";
const CALL_BUDGET: u128 = 100_000;

fn works(doi: &str) -> RequestKey {
    RequestKey::get(&format!("/works/{doi}"))
}

fn record(name: &str) -> Route {
    Route::Json {
        status: 200,
        body: crossref_fixture(name),
    }
}

fn throttled(seconds: u64) -> Route {
    Route::Headers {
        status: 429,
        headers: vec![("Retry-After".to_owned(), seconds.to_string())],
        body: String::new(),
    }
}

fn serving(doi: &str, route: Route) -> MockHTTPServer {
    let server = MockHTTPServer::start();
    server.route(works(doi), route);
    server
}

fn proceedings_server() -> MockHTTPServer {
    serving(PROCEEDINGS, record("proceedings-371920-372066.json"))
}

fn doi_metadata(project: &Project, server: &MockHTTPServer, doi: &str) -> Run {
    fetch(project, server, &["doi", "metadata", doi], &[])
}

const fn presenting<'a>(doi: &'a str, ticket: &'a str) -> [&'a str; 5] {
    ["doi", "metadata", doi, "--ticket", ticket]
}

fn assert_printed(run: &Run, stdout: &str) {
    assert_eq!(run.code, Some(0), "{}", run.stderr);
    assert_eq!(run.stdout, stdout);
}

fn assert_unavailable(run: &Run, reason: &str) {
    assert_eq!(run.code, Some(0), "{}", run.stderr);
    assert_eq!(
        run.json(),
        serde_json::json!({
            "status": "unavailable",
            "source": "crossref",
            "reason": reason,
        })
    );
}

fn assert_within_call_budget(run: &Run, started: Instant) {
    let elapsed = started.elapsed().as_millis();
    let waited: u64 = run.waits.iter().sum();
    assert!(
        elapsed + u128::from(waited) <= CALL_BUDGET,
        "{elapsed} ms elapsed and {waited} ms waited"
    );
}

fn assert_usage_error(run: &Run, code: &str) {
    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(run.stdout, "");
    assert!(run.stderr.starts_with(code), "{}", run.stderr);
}

/// The ticket of a call that printed `waiting`.
fn waiting(run: &Run) -> (String, u64) {
    assert_eq!(run.code, Some(0), "{}", run.stderr);
    let document = run.json();
    assert_eq!(document["status"], "waiting", "{document}");
    assert_eq!(document["source"], "crossref", "{document}");
    (
        document["ticket"].as_str().expect("a ticket").to_owned(),
        document["position"].as_u64().expect("a position"),
    )
}

#[test]
fn a_proceedings_article_prints_its_venue_and_publisher_and_no_tier() {
    let project = Project::new();
    let server = proceedings_server();

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_printed(&run, PROCEEDINGS_OK);
    assert!(run.json().get("tier").is_none());
}

#[test]
fn a_doi_is_asked_of_crossref_once_with_no_query_and_no_credentials() {
    let project = Project::new();
    let server = proceedings_server();

    doi_metadata(&project, &server, PROCEEDINGS);

    let key = works(PROCEEDINGS);
    assert_eq!(server.queries(&key), [None]);
    for header in ["Authorization", "Crossref-Plus-API-Token"] {
        assert_eq!(server.last_header(&key, header), None, "{header}");
    }
    assert_eq!(
        server.last_header(&key, "User-Agent"),
        Some(format!(
            "accelerator-research/{}",
            env!("CARGO_PKG_VERSION")
        ))
    );
}

#[test]
fn every_form_of_a_doi_prints_the_same_output() {
    let project = Project::new();
    let server = proceedings_server();

    for form in [
        PROCEEDINGS,
        "https://doi.org/10.1145/371920.372066",
        "https://dx.doi.org/10.1145/371920.372066",
    ] {
        assert_printed(&doi_metadata(&project, &server, form), PROCEEDINGS_OK);
    }
}

#[test]
fn of_two_container_titles_the_first_is_the_venue() {
    let project = Project::new();
    let doi = "10.4213/tmf1151";
    let server = serving(doi, record("journal-two-container-titles.json"));

    let run = doi_metadata(&project, &server, doi);

    assert_printed(
        &run,
        "{\"status\":\"ok\",\"metadata\":{\"publisher\":\"Steklov \
         Mathematical Institute\"},\"venue\":\"Теоретическая и \
         математическая физика\"}\n",
    );
}

#[test]
fn a_book_chapter_prints_its_publisher_and_no_venue() {
    let project = Project::new();
    let doi = "10.1007/978-1-349-06671-1_23";
    let server = serving(doi, record("book-chapter.json"));

    let run = doi_metadata(&project, &server, doi);

    assert_printed(
        &run,
        "{\"status\":\"ok\",\"metadata\":{\"publisher\":\"Palgrave \
         Macmillan UK\"}}\n",
    );
}

#[test]
fn an_article_without_container_titles_prints_its_publisher_alone() {
    for fixture in [
        "publisher-no-container-title.json",
        "publisher-empty-container-title.json",
    ] {
        let project = Project::new();
        let server = serving(PROCEEDINGS, record(fixture));

        let run = doi_metadata(&project, &server, PROCEEDINGS);

        assert_printed(
            &run,
            "{\"status\":\"ok\",\"metadata\":{\"publisher\":\"ACM\"}}\n",
        );
    }
}

#[test]
fn a_record_with_neither_title_nor_publisher_prints_empty_metadata() {
    let project = Project::new();
    let server = serving(PROCEEDINGS, record("bare.json"));

    assert_printed(&doi_metadata(&project, &server, PROCEEDINGS), EMPTY_OK);
}

#[test]
fn a_doi_crossref_holds_no_record_for_prints_empty_metadata() {
    let project = Project::new();
    let doi = "10.48550/arXiv.1706.03762";
    let server = serving(doi, Route::Status(404));

    assert_printed(&doi_metadata(&project, &server, doi), EMPTY_OK);
}

#[test]
fn an_unreachable_crossref_is_unavailable_within_the_call_budget() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    let refused = refused_base_url();
    let started = Instant::now();

    let run = fetch(
        &project,
        &server,
        &["doi", "metadata", PROCEEDINGS],
        &[("ACCELERATOR_CROSSREF_API_URL", &refused)],
    );

    assert_within_call_budget(&run, started);
    assert_unavailable(&run, "upstream_error");
}

#[test]
fn a_bad_request_is_unavailable_after_one_request() {
    let project = Project::new();
    let server = serving(PROCEEDINGS, Route::Status(400));

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_unavailable(&run, "upstream_error");
    assert_eq!(server.hits(&works(PROCEEDINGS)), 1);
    assert_eq!(
        run.stderr,
        "research fetch: doi metadata unavailable (upstream_error) after 1 \
         attempt\n"
    );
}

#[test]
fn retries_that_run_out_report_the_last_attempts_reason_within_the_budget() {
    for (attempts, reason) in [
        (vec![Route::Status(503)], "upstream_error"),
        (vec![Route::Status(429)], "rate_limited"),
        (
            vec![
                Route::Status(503),
                Route::Status(503),
                Route::Status(503),
                Route::Status(429),
            ],
            "rate_limited",
        ),
        (
            vec![
                Route::Status(429),
                Route::Status(429),
                Route::Status(429),
                Route::Status(503),
            ],
            "upstream_error",
        ),
    ] {
        let project = Project::new();
        let server = serving(PROCEEDINGS, Route::Sequence(attempts));
        let started = Instant::now();

        let run = doi_metadata(&project, &server, PROCEEDINGS);

        assert_within_call_budget(&run, started);
        assert_unavailable(&run, reason);
        assert_eq!(server.hits(&works(PROCEEDINGS)), 4, "{reason}");
    }
}

fn eventually(what: &str, done: impl Fn() -> bool) {
    let started = Instant::now();
    while !done() {
        assert!(started.elapsed() < Duration::from_secs(30), "never {what}");
        std::thread::sleep(Duration::from_millis(5));
    }
}

fn finish(child: Child) -> serde_json::Value {
    let output = child.wait_with_output().expect("wait");
    assert_eq!(
        output.status.code(),
        Some(0),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    serde_json::from_slice(&output.stdout).expect("a JSON document")
}

/// When each caller's request after a public pool's `429` arrived in
/// `project`, counted from the `429`: A's retry and B's first.
fn arrivals_after_a_public_retry_after(
    project: &Project,
) -> [(&'static str, Duration); 2] {
    let (throttle, told_to_throttle) = mpsc::channel();
    let told_to_throttle = Mutex::new(told_to_throttle);
    let server = serving(
        PROCEEDINGS,
        Route::Sequence(vec![
            Route::ByBody(Arc::new(move |_| {
                told_to_throttle
                    .lock()
                    .expect("one receiver")
                    .recv()
                    .expect("both calls queued");
                throttled(PUBLIC_RETRY_AFTER.as_secs())
            })),
            record("proceedings-371920-372066.json"),
        ]),
    );
    let key = works(PROCEEDINGS);

    let a =
        spawn_in_real_time(project, &server, &["doi", "metadata", PROCEEDINGS]);
    eventually("sent A's request", || server.hits(&key) == 1);
    let b =
        spawn_in_real_time(project, &server, &["doi", "metadata", PROCEEDINGS]);
    eventually("queued B", || project.service_tickets(PUBLIC).len() == 2);
    let throttled_at = Instant::now();
    throttle.send(()).expect("A's request is held");
    assert_eq!(finish(a)["status"], "ok");
    assert_eq!(finish(b)["status"], "ok");

    let hits = server.hit_instants(&key);
    assert_eq!(hits.len(), 3);
    [("A's retry", hits[1]), ("B's first", hits[2])].map(|(caller, at)| {
        (caller, at.saturating_duration_since(throttled_at))
    })
}

const PUBLIC_RETRY_AFTER: Duration = Duration::from_secs(2);

/// Asserts the throttled call waited out its own `Retry-After` once, that it
/// deferred every other call for no longer, and that no call of `service`
/// then asked to wait past the deferral.
fn assert_resumed_without_needless_waits(
    project: &Project,
    service: Service,
    interval: Duration,
    retry_after: Duration,
) {
    let (own_retry_after, waits): (Vec<_>, Vec<_>) = project
        .waits()
        .into_iter()
        .partition(|wait| wait.lasting == retry_after);
    assert_eq!(own_retry_after.len(), 1, "{own_retry_after:?}");
    let deferral = project
        .stored_pacing(service, "not_before_ms")
        .expect("a recorded deferral");
    assert!(
        deferral <= own_retry_after[0].asked_at + retry_after,
        "the deferral outlasts the Retry-After"
    );
    assert_sends_without_needless_waits(project, &waits, service, interval);
}

#[test]
fn a_retry_after_holds_back_every_caller_in_the_project() {
    for (caller, after) in arrivals_after_a_public_retry_after(&Project::new())
    {
        assert!(
            after >= PUBLIC_RETRY_AFTER,
            "{caller} arrived {after:?} after the 429"
        );
    }
}

#[test]
fn every_public_caller_resumes_promptly_after_a_retry_after() {
    let project = Project::new();

    arrivals_after_a_public_retry_after(&project);

    assert_resumed_without_needless_waits(
        &project,
        PUBLIC,
        PUBLIC_INTERVAL,
        PUBLIC_RETRY_AFTER,
    );
}

#[test]
fn an_arxiv_deferral_never_holds_back_a_crossref_call() {
    let project = Project::new();
    let server = proceedings_server();
    project.defer_service(Service::Arxiv, 60);

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_printed(&run, PROCEEDINGS_OK);
    assert_eq!(run.waits, Vec::<u64>::new());
}

#[test]
fn a_crossref_deferral_never_holds_back_an_arxiv_call() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(
        RequestKey::get("/api/query"),
        Route::Bytes {
            status: 200,
            body: arxiv_fixture("empty.xml").into_bytes(),
        },
    );
    project.defer_service(PUBLIC, 60);

    let run = fetch(&project, &server, &["arxiv", "lookup", "2608.21129"], &[]);

    assert_eq!(run.code, Some(0), "{}", run.stderr);
    assert_eq!(run.json()["status"], "ok");
    assert_eq!(run.waits, Vec::<u64>::new());
}

#[test]
fn a_call_behind_a_live_ticket_waits_within_the_budget_then_resumes() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket::live(&doi_binding("10.1145/3448016.3457556"), 10),
    );
    let ahead = project.hold_service_ticket(PUBLIC, "1-aaaaaa");
    let started = Instant::now();

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_within_call_budget(&run, started);
    let (ticket, position) = waiting(&run);
    assert!(position >= 1, "{position}");
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
    assert_eq!(
        run.stderr,
        format!(
            "research fetch: doi metadata waiting at position {position}; \
             re-present with --ticket {ticket}\n"
        )
    );

    drop(ahead);
    project.clear_clock_log();
    let resumed =
        fetch(&project, &server, &presenting(PROCEEDINGS, &ticket), &[]);

    assert_printed(&resumed, PROCEEDINGS_OK);
}

#[test]
fn a_held_arxiv_lock_from_an_older_release_never_holds_back_a_doi_call() {
    let project = Project::new();
    let server = proceedings_server();
    let _older = project.hold_legacy(LegacyFile::Lock);

    assert_printed(
        &doi_metadata(&project, &server, PROCEEDINGS),
        PROCEEDINGS_OK,
    );
}

#[test]
fn a_crossref_ticket_presented_to_arxiv_is_a_mismatch() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket::absent(&doi_binding(PROCEEDINGS), 20, 10),
    );

    let run = fetch(
        &project,
        &server,
        &["arxiv", "search", "graphs", "--ticket", "1-aaaaaa"],
        &[],
    );

    assert_usage_error(&run, "E_ARXIV_TICKET_MISMATCH");
    assert_eq!(server.hits(&RequestKey::get("/api/query")), 0);
}

#[test]
fn an_arxiv_ticket_presented_to_doi_is_a_mismatch() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_ticket(
        "1-aaaaaa",
        &SeededTicket::absent(&search_binding("graphs", 10), 20, 10),
    );

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "1-aaaaaa"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MISMATCH: ticket 1-aaaaaa was issued by fetch arxiv; \
         drop --ticket and re-run the call\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_doi_ticket_presented_with_another_doi_is_a_mismatch() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket::absent(&doi_binding("10.1145/3448016.3457556"), 20, 10),
    );

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "1-aaaaaa"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MISMATCH: ticket 1-aaaaaa was issued for metadata \
         10.1145/3448016.3457556 (differing: doi); re-present it with that \
         call, or drop --ticket\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_malformed_ticket_is_a_usage_error_before_any_request() {
    let project = Project::new();
    let server = proceedings_server();

    let run = fetch(&project, &server, &presenting(PROCEEDINGS, "42"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MALFORMED: expected a ticket such as 42-9f1c2a (got \
         '42')\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_ticket_another_call_is_presenting_is_a_usage_error() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "4-dddddd",
        &SeededTicket::live(&doi_binding(PROCEEDINGS), 20),
    );
    let _elsewhere = project.hold_service_ticket(PUBLIC, "4-dddddd");

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "4-dddddd"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_LIVE: ticket 4-dddddd is already being presented by \
         another call; use that call's output, or re-present it once that \
         call has returned\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

fn past_its_cap(last_retryable: Option<&str>) -> Run {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket {
            last_retryable,
            ..SeededTicket::absent(&doi_binding(PROCEEDINGS), 901, 10)
        },
    );

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "1-aaaaaa"), &[]);

    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
    run
}

#[test]
fn a_ticket_past_its_cap_with_no_upstream_failure_is_lock_contention() {
    let run = past_its_cap(None);

    assert_eq!(run.code, Some(0), "{}", run.stderr);
    assert_eq!(
        run.json(),
        serde_json::json!({
            "status": "unavailable",
            "source": "crossref",
            "reason": "rate_limited",
            "cause": "lock_contention",
        })
    );
}

#[test]
fn a_ticket_past_its_cap_reports_its_last_upstream_failure() {
    for reason in ["upstream_error", "rate_limited"] {
        assert_unavailable(&past_its_cap(Some(reason)), reason);
    }
}

#[test]
fn a_call_still_in_backoff_waits_and_its_expired_ticket_reports_the_backoff() {
    let project = Project::new();
    let server = serving(
        PROCEEDINGS,
        Route::Headers {
            status: 503,
            headers: vec![("Retry-After".to_owned(), "30".to_owned())],
            body: String::new(),
        },
    );

    let first = doi_metadata(&project, &server, PROCEEDINGS);
    let (ticket, _) = waiting(&first);
    let re_present_after = |seconds: u64| {
        let epoch =
            CLOCK_EPOCH_MS.parse::<u64>().expect("an epoch") + seconds * 1000;
        fetch(
            &project,
            &server,
            &presenting(PROCEEDINGS, &ticket),
            &[("ACCELERATOR_RESEARCH_TEST_CLOCK_EPOCH", &epoch.to_string())],
        )
    };
    for seconds in [250, 500, 750] {
        assert_eq!(waiting(&re_present_after(seconds)).0, ticket);
    }

    assert_unavailable(&re_present_after(901), "upstream_error");
}

#[test]
fn a_malformed_doi_is_a_usage_error() {
    let project = Project::new();
    let server = MockHTTPServer::start();

    let run = doi_metadata(&project, &server, "not-a-doi");

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_MALFORMED: expected a DOI such as 10.1145/371920.372066 or \
         https://doi.org/10.1145/371920.372066 (got 'not-a-doi')\n"
    );
}

#[test]
fn an_unreadable_record_is_unavailable_and_reported_once() {
    let project = Project::new();
    let server = serving(
        PROCEEDINGS,
        Route::Bytes {
            status: 200,
            body: b"<html>not JSON</html>".to_vec(),
        },
    );

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_unavailable(&run, "upstream_error");
    let reported = run
        .stderr
        .lines()
        .filter(|line| line.contains(PROCEEDINGS))
        .count();
    assert_eq!(reported, 1, "{}", run.stderr);
}

#[test]
fn a_record_past_the_body_cap_is_unavailable_and_reported_naming_the_cap() {
    let project = Project::new();
    let server = serving(
        PROCEEDINGS,
        Route::Bytes {
            status: 200,
            body: vec![b' '; 8 * 1024 * 1024 + 1],
        },
    );

    let run = doi_metadata(&project, &server, PROCEEDINGS);

    assert_unavailable(&run, "upstream_error");
    assert_eq!(
        run.stderr.lines().next(),
        Some(
            "warning: research fetch: doi metadata 10.1145/371920.372066: \
             Crossref returned a record that could not be read (it ran past \
             the 8 MiB body cap)"
        ),
        "{}",
        run.stderr
    );
}

#[test]
fn a_ticket_re_presented_in_another_letter_case_resumes() {
    let project = Project::new();
    let server = serving("10.48550/ARXIV.1706.03762", Route::Status(404));

    let first = fetch(
        &project,
        &server,
        &["doi", "metadata", "10.48550/arXiv.1706.03762"],
        &[(CALL_BUDGET_MS, "30100")],
    );
    let (ticket, _) = waiting(&first);
    let resumed = fetch(
        &project,
        &server,
        &presenting("10.48550/ARXIV.1706.03762", &ticket),
        &[],
    );

    assert_printed(&resumed, EMPTY_OK);
    assert_eq!(project.service_tickets(PUBLIC), Vec::<String>::new());
}

#[test]
fn every_key_doi_metadata_prints_follows_every_key_web_metadata_prints() {
    let page = MockHTTPServer::start();
    page.route(
        RequestKey::get("/article"),
        Route::Headers {
            status: 200,
            headers: vec![(
                "Content-Type".to_owned(),
                "text/html; charset=utf-8".to_owned(),
            )],
            body: web_fixture("every-key.html"),
        },
    );
    let outside = tempfile::tempdir().expect("tempdir");
    let web = fetch_from(
        outside.path(),
        &["web", "metadata", "http://fixture.accelerator.test/article"],
        &[(
            "ACCELERATOR_RESEARCH_TEST_RESOLVE",
            &format!("fixture.accelerator.test={}", page.address()),
        )],
    );
    let doi = doi_metadata(&Project::new(), &proceedings_server(), PROCEEDINGS);

    let ranks = |run: &Run| -> Vec<usize> {
        assert_eq!(run.code, Some(0), "{}", run.stderr);
        run.json()["metadata"]
            .as_object()
            .expect("a metadata map")
            .keys()
            .map(|key| {
                RECOMMENDED_KEYS
                    .iter()
                    .position(|recommended| recommended == key)
                    .unwrap_or_else(|| panic!("{key} is not recommended"))
            })
            .collect()
    };
    let web_ranks = ranks(&web);
    let doi_ranks = ranks(&doi);
    assert_eq!(web_ranks.len(), 4, "{}", web.stdout);
    assert!(!doi_ranks.is_empty(), "{}", doi.stdout);
    assert!(
        web_ranks.iter().max() < doi_ranks.iter().min(),
        "web printed {} and doi printed {}",
        web.stdout,
        doi.stdout
    );
}

/// Calls of one pool released together: `calls` lookups of `doi`, each run
/// with `env`.
struct Wave<'a> {
    service: Service,
    interval: Duration,
    doi: &'a str,
    env: &'a [(&'a str, &'a str)],
    calls: usize,
}

impl Wave<'static> {
    const fn anonymous(calls: usize) -> Self {
        Self {
            service: PUBLIC,
            interval: PUBLIC_INTERVAL,
            doi: PROCEEDINGS,
            env: &[],
            calls,
        }
    }

    const fn polite(calls: usize) -> Self {
        Self {
            service: POLITE,
            interval: POLITE_INTERVAL,
            doi: PROCEEDINGS,
            env: &[(MAILTO, "research@example.org")],
            calls,
        }
    }
}

/// Starts every wave's calls behind barriers holding each pool's serving
/// slots, releases them once all have joined, and returns the instants each
/// wave's requests arrived.
///
/// Requests can arrive late but never before they were sent, so none may
/// arrive sooner after the release than the intervals before it allow.
fn released_together(
    project: &Project,
    server: &MockHTTPServer,
    waves: &[Wave<'_>],
) -> Vec<Vec<Instant>> {
    let barriers = waves
        .iter()
        .map(|wave| project.hold_barrier(wave.service))
        .collect::<Vec<_>>();
    let joined = waves
        .iter()
        .map(|wave| project.service_tickets(wave.service).len() + wave.calls)
        .collect::<Vec<_>>();
    let children = waves
        .iter()
        .flat_map(|wave| {
            (0..wave.calls).map(|_| {
                spawn_in_real_time_with(
                    project,
                    server,
                    &["doi", "metadata", wave.doi],
                    wave.env,
                )
            })
        })
        .collect::<Vec<_>>();
    eventually("queued every call", || {
        waves.iter().zip(&joined).all(|(wave, joined)| {
            project.service_tickets(wave.service).len() == *joined
        })
    });
    let released = Instant::now();
    drop(barriers);
    for child in children {
        assert_eq!(finish(child)["status"], "ok");
    }
    waves
        .iter()
        .map(|wave| {
            let mut hits = server.hit_instants(&works(wave.doi));
            hits.sort_unstable();
            let mut earliest = released;
            for hit in &hits {
                assert!(
                    *hit + STAMP_PRECISION >= earliest,
                    "a request arrived {:?} early",
                    earliest - *hit
                );
                earliest += wave.interval;
            }
            hits
        })
        .collect()
}

fn hits_released_together(
    project: &Project,
    server: &MockHTTPServer,
    calls: usize,
) -> Vec<Instant> {
    released_together(project, server, &[Wave::anonymous(calls)])
        .pop()
        .expect("one wave")
}

fn answered_after(delay: Duration) -> MockHTTPServer {
    serving(
        PROCEEDINGS,
        Route::Delayed {
            delay,
            route: Box::new(record("proceedings-371920-372066.json")),
        },
    )
}

#[test]
fn public_pool_calls_start_no_more_than_five_a_second() {
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));

    let hits = hits_released_together(&project, &server, 10);

    assert_eq!(hits.len(), 10);
    assert_public_rate(&sends(&project, PUBLIC));
}

#[test]
fn public_pool_calls_start_without_needless_waits() {
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));

    let hits = hits_released_together(&project, &server, 10);

    assert_eq!(hits.len(), 10);
    assert_eq!(sends(&project, PUBLIC).len(), 10);
    assert_sends_without_needless_waits(
        &project,
        &project.waits(),
        PUBLIC,
        PUBLIC_INTERVAL,
    );
}

#[test]
fn a_call_takes_its_turn_as_soon_as_its_pool_is_free() {
    for (service, env) in [
        (PUBLIC, &[][..]),
        (POLITE, &[(MAILTO, "research@example.org")][..]),
    ] {
        let project = Project::new();
        let server = proceedings_server();
        let barrier = project.hold_barrier(service);
        let held = project.service_tickets(service).len();
        let call = spawn_in_real_time_with(
            &project,
            &server,
            &["doi", "metadata", PROCEEDINGS],
            env,
        );
        eventually("queued the call", || {
            project.service_tickets(service).len() == held + 1
        });

        drop(barrier);
        let released = wall_now();

        assert_eq!(finish(call)["status"], "ok");
        assert_turn_taken_at_once(
            &project.waits(),
            &service.pacing(),
            released,
        );
    }
}

/// The gate stores a send in whole milliseconds, so the next may follow it by
/// up to this much less than the interval.
const STAMP_PRECISION: Duration = Duration::from_millis(1);
const PUBLIC_INTERVAL: Duration = Duration::from_millis(210);
const POLITE_INTERVAL: Duration = Duration::from_millis(110);

/// The sends `service`'s gate recorded, in order. Pacing confirms each
/// send against the last one recorded, so the pools' limits hold exactly
/// here; arrival at the server also carries each process's connection
/// set-up, which the pacing intervals' margins absorb only in part.
fn sends(project: &Project, service: Service) -> Vec<Duration> {
    let mut stamps = project.service_requests(service);
    stamps.sort_unstable();
    stamps.into_iter().map(Duration::from_millis).collect()
}

fn assert_public_rate(sends: &[Duration]) {
    assert_eq!(sends.len(), 10);
    assert_at_most_per_second(sends, 5);
}

fn assert_at_most_per_second(sends: &[Duration], limit: usize) {
    for (index, start) in sends.iter().enumerate() {
        let in_window = sends[index..]
            .iter()
            .take_while(|later| **later - *start < Duration::from_secs(1))
            .count();
        assert!(
            in_window <= limit,
            "{in_window} starts in a second from {index}"
        );
    }
}

/// Asserts no call of `service`, whose sends are `interval` apart, asked to
/// wait past the moment its send was allowed: once the interval after the
/// last send and any deferral have passed, plus one interval for each other
/// slot, whose holder may have reserved the send before it.
fn assert_sends_without_needless_waits(
    project: &Project,
    waits: &[Wait],
    service: Service,
    interval: Duration,
) {
    let sends = sends(project, service);
    let deferral = project.stored_pacing(service, "not_before_ms");
    let pacing = service.pacing();
    let reserved_ahead = interval * u32::from(pacing.slots().get() - 1);
    assert_no_needless_wait(waits, &pacing, |reckoned_at| {
        let last_send = sends.iter().rfind(|sent| **sent <= reckoned_at);
        let spaced = last_send.map(|sent| *sent + interval);
        [spaced, deferral]
            .into_iter()
            .flatten()
            .fold(reckoned_at, Duration::max)
            + reserved_ahead
    });
}

#[test]
fn public_pool_calls_never_overlap_in_flight() {
    const ANSWERED_AFTER: Duration = Duration::from_millis(500);
    let project = Project::new();
    let server = answered_after(ANSWERED_AFTER);

    let hits = hits_released_together(&project, &server, 10);

    assert_eq!(hits.len(), 10);
    for pair in hits.windows(2) {
        assert!(
            pair[1] - pair[0] >= ANSWERED_AFTER,
            "a request started {:?} after the one before it",
            pair[1] - pair[0]
        );
    }
}

fn polite_with(
    project: &Project,
    server: &MockHTTPServer,
    env: &[(&str, &str)],
) -> Run {
    fetch(project, server, &["doi", "metadata", PROCEEDINGS], env)
}

fn user_agent(server: &MockHTTPServer) -> String {
    server
        .last_header(&works(PROCEEDINGS), "User-Agent")
        .expect("a User-Agent")
}

fn anonymous() -> String {
    format!("accelerator-research/{}", env!("CARGO_PKG_VERSION"))
}

fn identified_as(address: &str) -> String {
    format!("{} (mailto:{address})", anonymous())
}

fn mailto(address: &str) -> String {
    config_with("crossref", &format!("  mailto: '{address}'\n"))
}

fn warnings(run: &Run) -> Vec<&str> {
    run.stderr
        .lines()
        .filter(|line| line.starts_with("warning:"))
        .collect()
}

#[test]
fn a_contact_address_travels_in_the_user_agent_and_never_in_the_url() {
    let project = Project::new();
    let server = proceedings_server();

    let run =
        polite_with(&project, &server, &[(MAILTO, "research@example.org")]);

    assert_printed(&run, PROCEEDINGS_OK);
    assert_eq!(user_agent(&server), identified_as("research@example.org"));
    assert_eq!(server.queries(&works(PROCEEDINGS)), [None]);
    assert_eq!(project.service_requests(POLITE).len(), 1);
}

#[test]
fn a_call_with_no_contact_prints_what_a_polite_call_prints() {
    let project = Project::new();
    let server = proceedings_server();

    let run = polite_with(&project, &server, &[]);

    assert_printed(&run, PROCEEDINGS_OK);
    assert_eq!(user_agent(&server), anonymous());
    assert_eq!(warnings(&run), Vec::<&str>::new());
}

#[test]
fn an_implausible_contact_warns_once_and_calls_anonymously() {
    for value in [
        "not-an-address",
        "a@b",
        "a@.org",
        "a@example.",
        "@example.org",
        "a@b@example.org",
        "research @example.org",
        "mailto:x@example.org",
    ] {
        let project = Project::new();
        let server = proceedings_server();

        let run = polite_with(&project, &server, &[(MAILTO, value)]);

        assert_printed(&run, PROCEEDINGS_OK);
        assert_eq!(user_agent(&server), anonymous(), "{value}");
        let warned = warnings(&run);
        assert_eq!(warned.len(), 1, "{value}: {}", run.stderr);
        assert!(warned[0].contains(MAILTO), "{}", warned[0]);
        assert!(warned[0].contains(&format!("'{value}'")), "{}", warned[0]);
    }
}

#[test]
fn a_blank_contact_calls_anonymously_without_a_warning() {
    for value in ["", " "] {
        let project = Project::new().shared_config(&mailto(value));
        let server = proceedings_server();

        let run = polite_with(&project, &server, &[]);

        assert_printed(&run, PROCEEDINGS_OK);
        assert_eq!(user_agent(&server), anonymous());
        assert_eq!(warnings(&run), Vec::<&str>::new());
    }
}

#[test]
fn a_blank_environment_variable_falls_through_to_the_shared_config() {
    let project = Project::new().shared_config(&mailto("research@example.org"));
    let server = proceedings_server();

    let run = polite_with(&project, &server, &[(MAILTO, " ")]);

    assert_eq!(user_agent(&server), identified_as("research@example.org"));
    assert_eq!(warnings(&run), Vec::<&str>::new());
}

#[test]
fn the_environment_then_the_personal_then_the_shared_config_supply_the_contact()
{
    let everywhere = Project::new()
        .personal_config(&mailto("personal@example.org"), 0o600)
        .shared_config(&mailto("team@example.org"));
    let server = proceedings_server();
    polite_with(&everywhere, &server, &[(MAILTO, "env@example.org")]);
    assert_eq!(user_agent(&server), identified_as("env@example.org"));

    let both_files = Project::new()
        .personal_config(&mailto("personal@example.org"), 0o600)
        .shared_config(&mailto("team@example.org"));
    let server = proceedings_server();
    polite_with(&both_files, &server, &[]);
    assert_eq!(user_agent(&server), identified_as("personal@example.org"));

    let shared_only = Project::new().shared_config(&mailto("team@example.org"));
    let server = proceedings_server();
    polite_with(&shared_only, &server, &[]);
    assert_eq!(user_agent(&server), identified_as("team@example.org"));
}

#[test]
fn an_unreadable_or_malformed_config_file_fails_the_call_before_any_request() {
    for (project, file) in [
        (
            Project::new().personal_config(&mailto("me@example.org"), 0o000),
            "config.local.md",
        ),
        (
            Project::new().shared_config("---\n- not: [a mapping\n---\n"),
            "config.md",
        ),
    ] {
        let server = proceedings_server();

        let run = polite_with(&project, &server, &[]);

        assert_eq!(run.code, Some(1), "{file}: {}", run.stderr);
        assert_eq!(run.stdout, "", "{file}");
        assert!(run.stderr.contains(file), "{file}: {}", run.stderr);
        assert_eq!(server.hits(&works(PROCEEDINGS)), 0, "{file}");
    }
}

#[test]
fn an_implausible_environment_variable_never_falls_through_to_the_config() {
    let project = Project::new().shared_config(&mailto("research@example.org"));
    let server = proceedings_server();

    let run = polite_with(&project, &server, &[(MAILTO, "not-an-address")]);

    assert_printed(&run, PROCEEDINGS_OK);
    assert_eq!(user_agent(&server), anonymous());
    let warned = warnings(&run);
    assert_eq!(warned.len(), 1, "{}", run.stderr);
    assert!(warned[0].contains(MAILTO), "{}", warned[0]);
}

#[test]
fn a_public_ticket_presented_with_a_contact_joins_the_polite_pool_afresh() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket::absent(&doi_binding(PROCEEDINGS), 20, 10),
    );

    let run = fetch(
        &project,
        &server,
        &presenting(PROCEEDINGS, "1-aaaaaa"),
        &[(MAILTO, "research@example.org")],
    );

    assert_printed(&run, PROCEEDINGS_OK);
    assert_eq!(project.service_requests(POLITE).len(), 1);
    assert_eq!(project.service_requests(PUBLIC).len(), 0);
    assert!(
        run.stderr.contains(
            "ticket 1-aaaaaa was issued in Crossref's public pool, which \
             crossref.mailto no longer selects; joining afresh"
        ),
        "{}",
        run.stderr
    );
}

#[test]
fn polite_pool_calls_start_without_needless_waits() {
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));

    let hits = released_together(&project, &server, &[Wave::polite(10)])
        .pop()
        .expect("one wave");

    assert_eq!(hits.len(), 10);
    assert_eq!(sends(&project, POLITE).len(), 10);
    assert_sends_without_needless_waits(
        &project,
        &project.waits(),
        POLITE,
        POLITE_INTERVAL,
    );
}

#[test]
fn polite_pool_calls_start_no_more_than_ten_a_second() {
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));

    let hits = released_together(&project, &server, &[Wave::polite(21)])
        .pop()
        .expect("one wave");

    assert_eq!(hits.len(), 21);
    let sent = sends(&project, POLITE);
    assert_eq!(sent.len(), 21);
    assert_at_most_per_second(&sent, 10);
}

#[test]
fn an_implausible_contact_keeps_calls_to_the_public_limits() {
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));

    let hits = released_together(
        &project,
        &server,
        &[Wave {
            env: &[(MAILTO, "not-an-address")],
            ..Wave::anonymous(10)
        }],
    )
    .pop()
    .expect("one wave");

    assert_eq!(hits.len(), 10);
    assert_public_rate(&sends(&project, PUBLIC));
    assert_eq!(project.service_requests(POLITE).len(), 0);
}

#[test]
fn each_pool_keeps_to_its_own_limits_when_both_are_busy() {
    const ANONYMOUS_DOI: &str = "10.1145/3448016.3457556";
    let project = Project::new();
    let server = answered_after(Duration::from_millis(50));
    server.route(
        works(ANONYMOUS_DOI),
        Route::Delayed {
            delay: Duration::from_millis(50),
            route: Box::new(record("proceedings-371920-372066.json")),
        },
    );

    let hits = released_together(
        &project,
        &server,
        &[
            Wave::polite(12),
            Wave {
                doi: ANONYMOUS_DOI,
                ..Wave::anonymous(10)
            },
        ],
    );

    assert_eq!(hits.iter().map(Vec::len).collect::<Vec<_>>(), [12, 10]);
    let polite = sends(&project, POLITE);
    assert_eq!(polite.len(), 12);
    assert_at_most_per_second(&polite, 10);
    assert_public_rate(&sends(&project, PUBLIC));
}

/// How many requests the server holds unanswered at once.
#[derive(Default)]
struct InFlight {
    counted: Mutex<Counted>,
    joined: Condvar,
}

#[derive(Default)]
struct Counted {
    now: usize,
    most: usize,
}

impl Counted {
    fn join(&mut self) {
        self.now += 1;
        self.most = self.most.max(self.now);
    }
}

impl InFlight {
    /// Holds a request until `together` have been in flight at once, and then
    /// for long enough that one more would be seen if it were let through.
    /// However slowly the calls start, none is answered before they meet.
    fn held_until_together(&self, together: usize) {
        const NEVER_MET: Duration = Duration::from_secs(20);
        const ROOM_FOR_ONE_MORE: Duration = Duration::from_millis(500);
        self.counted.lock().expect("counted").join();
        self.joined.notify_all();
        drop(
            self.joined
                .wait_timeout_while(
                    self.counted.lock().expect("counted"),
                    NEVER_MET,
                    |counted| counted.most < together,
                )
                .expect("counted"),
        );
        std::thread::sleep(ROOM_FOR_ONE_MORE);
        self.counted.lock().expect("counted").now -= 1;
    }

    fn most(&self) -> usize {
        self.counted.lock().expect("counted").most
    }
}

#[test]
fn polite_pool_calls_keep_at_most_three_in_flight() {
    const SLOTS: usize = 3;
    let project = Project::new();
    let in_flight = Arc::new(InFlight::default());
    let answering = Arc::clone(&in_flight);
    let server = serving(
        PROCEEDINGS,
        Route::ByBody(Arc::new(move |_| {
            answering.held_until_together(SLOTS);
            record("proceedings-371920-372066.json")
        })),
    );

    let hits = released_together(&project, &server, &[Wave::polite(10)])
        .pop()
        .expect("one wave");

    assert_eq!(hits.len(), 10);
    assert_eq!(in_flight.most(), SLOTS);
}

/// When each polite caller's request after a `429` arrived in `project`,
/// counted from the `429`: A's retry, then B's and C's first.
fn arrivals_after_a_polite_retry_after(
    project: &Project,
) -> Vec<(&'static str, Duration)> {
    const B: &str = "10.1145/3448016.3457556";
    const C: &str = "10.4213/tmf1151";
    let polite = [(MAILTO, "research@example.org")];
    let server = serving(
        PROCEEDINGS,
        Route::Sequence(vec![
            throttled(POLITE_RETRY_AFTER.as_secs()),
            record("proceedings-371920-372066.json"),
        ]),
    );
    for doi in [B, C] {
        server.route(works(doi), record("proceedings-371920-372066.json"));
    }

    let a = spawn_in_real_time_with(
        project,
        &server,
        &["doi", "metadata", PROCEEDINGS],
        &polite,
    );
    eventually("recorded A's deferral", || {
        project.stored_pacing(POLITE, "not_before_ms").is_some()
    });
    let later = [B, C].map(|doi| {
        spawn_in_real_time_with(
            project,
            &server,
            &["doi", "metadata", doi],
            &polite,
        )
    });
    assert_eq!(finish(a)["status"], "ok");
    for child in later {
        assert_eq!(finish(child)["status"], "ok");
    }

    let a_hits = server.hit_instants(&works(PROCEEDINGS));
    assert_eq!(a_hits.len(), 2);
    let throttled_at = a_hits[0];
    [
        ("A's retry", vec![a_hits[1]]),
        ("B", server.hit_instants(&works(B))),
        ("C", server.hit_instants(&works(C))),
    ]
    .into_iter()
    .map(|(caller, hits)| {
        assert_eq!(hits.len(), 1, "{caller}");
        (caller, hits[0].saturating_duration_since(throttled_at))
    })
    .collect()
}

const POLITE_RETRY_AFTER: Duration = Duration::from_secs(2);

#[test]
fn a_retry_after_holds_back_every_polite_caller() {
    for (caller, after) in arrivals_after_a_polite_retry_after(&Project::new())
    {
        assert!(
            after >= POLITE_RETRY_AFTER,
            "{caller} arrived {after:?} after the 429"
        );
    }
}

#[test]
fn every_polite_caller_resumes_promptly_after_a_retry_after() {
    let project = Project::new();

    arrivals_after_a_polite_retry_after(&project);

    assert_resumed_without_needless_waits(
        &project,
        POLITE,
        POLITE_INTERVAL,
        POLITE_RETRY_AFTER,
    );
}

const RESOLVE: &str = "ACCELERATOR_RESEARCH_TEST_RESOLVE";
const DOI_RESOLVER: &str = "ACCELERATOR_DOI_RESOLVER_URL";
const STAND_IN_RESOLVER: &str = "resolver.accelerator.test";

/// A server answering Crossref with `record` and resolving the DOI, through
/// the stand-in resolver, to a landing page on the same stand-in host.
fn resolving_server(record_route: Route) -> MockHTTPServer {
    let server = serving(PROCEEDINGS, record_route);
    server.route(
        RequestKey::get(&format!("/{PROCEEDINGS}")),
        Route::Redirect {
            status: 302,
            location: format!("http://{STAND_IN_RESOLVER}/landing"),
        },
    );
    server.route(RequestKey::get("/landing"), Route::Status(200));
    server
}

fn tied_to(project: &Project, server: &MockHTTPServer, page: &str) -> Run {
    let stand_in = format!("{STAND_IN_RESOLVER}={}", server.address());
    let resolver = format!("http://{STAND_IN_RESOLVER}");
    fetch(
        project,
        server,
        &["doi", "metadata", PROCEEDINGS, "--page", page],
        &[(RESOLVE, &stand_in), (DOI_RESOLVER, &resolver)],
    )
}

#[test]
fn a_page_on_a_host_the_record_declares_is_tied_without_resolving_the_doi() {
    let project = Project::new();
    let server = resolving_server(record("proceedings-371920-372066.json"));

    let run = tied_to(
        &project,
        &server,
        "https://dl.acm.org/doi/10.1145/371920.372066",
    );

    assert_printed(
        &run,
        "{\"status\":\"ok\",\"metadata\":{\"publisher\":\"ACM\"},\"venue\":\
         \"Proceedings of the 10th international conference on World Wide \
         Web\",\"tied\":true}\n",
    );
    assert_eq!(server.hits(&RequestKey::get(&format!("/{PROCEEDINGS}"))), 0);
}

#[test]
fn a_page_the_record_misses_is_tied_by_where_the_doi_resolves() {
    let project = Project::new();
    let server = resolving_server(record("book-chapter.json"));

    let run = tied_to(&project, &server, "http://journal.accelerator.test/a");

    assert_eq!(run.code, Some(0), "{}", run.stderr);
    assert_eq!(run.json()["tied"], true, "{}", run.stdout);
    assert_eq!(server.hits(&RequestKey::get(&format!("/{PROCEEDINGS}"))), 1);
}

#[test]
fn an_untied_page_is_given_no_venue_and_no_publisher() {
    let project = Project::new();
    let server = resolving_server(record("proceedings-371920-372066.json"));

    let run = tied_to(&project, &server, "https://stripe.com.evil.io/paper");

    assert_printed(
        &run,
        "{\"status\":\"ok\",\"metadata\":{},\"tied\":false}\n",
    );
}

#[test]
fn a_page_is_refused_unless_it_is_a_fetchable_url_on_a_doi_call() {
    let project = Project::new();
    let server = proceedings_server();

    let malformed = fetch(
        &project,
        &server,
        &[
            "doi",
            "metadata",
            PROCEEDINGS,
            "--page",
            "file:///etc/passwd",
        ],
        &[],
    );
    let elsewhere = fetch(
        &project,
        &server,
        &[
            "web",
            "metadata",
            "https://example.org/",
            "--page",
            "https://a.org/",
        ],
        &[],
    );

    assert_usage_error(&malformed, "E_DOI_PAGE_MALFORMED");
    assert_usage_error(&elsewhere, "E_RESEARCH_USAGE");
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_retracted_article_prints_its_venue_and_that_it_was_retracted() {
    const WAKEFIELD: &str = "10.1016/S0140-6736(97)11096-0";
    let project = Project::new();
    let server = serving(
        "10.1016/S0140-6736%2897%2911096-0",
        record("retracted-journal-article.json"),
    );

    let run = doi_metadata(&project, &server, WAKEFIELD);

    assert_eq!(run.code, Some(0), "{}", run.stderr);
    let printed = run.json();
    assert_eq!(printed["venue"], "The Lancet", "{}", run.stdout);
    assert_eq!(printed["retracted"], true, "{}", run.stdout);
}

#[test]
fn an_unretracted_article_prints_no_retracted_field() {
    let run = doi_metadata(&Project::new(), &proceedings_server(), PROCEEDINGS);

    assert_printed(&run, PROCEEDINGS_OK);
}
