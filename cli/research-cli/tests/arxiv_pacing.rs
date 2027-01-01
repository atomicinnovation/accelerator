//! arXiv pacing across real processes on the real clock: every wait here
//! really passes.

#![cfg(feature = "test-loopback")]
#![allow(clippy::expect_used, clippy::panic)]

mod support;

use std::process::Child;
use std::time::Duration;
use std::time::Instant;

use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;
use research::sources::service::Service;
use support::arxiv_fixture;
use support::assert_no_needless_wait;
use support::spawn_in_real_time;
use support::spawn_in_real_time_with;
use support::wall_now;
use support::Project;
use support::CALL_BUDGET_MS;

const SPACING: Duration = Duration::from_secs(3);
const REQUEST_BUDGET: Duration = Duration::from_secs(30);
const SEARCH: [&str; 3] = ["arxiv", "search", "graphs"];
const WITHDRAWN: &str = "2608.21129";

fn query() -> RequestKey {
    RequestKey::get("/api/query")
}

fn oai() -> RequestKey {
    RequestKey::get("/oai")
}

fn feed(name: &str) -> Route {
    Route::Bytes {
        status: 200,
        body: arxiv_fixture(name).into_bytes(),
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

fn wait_for_hits(server: &MockHTTPServer, key: &RequestKey, hits: usize) {
    let started = Instant::now();
    while server.hits(key) < hits {
        assert!(
            started.elapsed() < Duration::from_secs(30),
            "no hit {hits} on {key:?}"
        );
        std::thread::sleep(Duration::from_millis(20));
    }
}

#[test]
fn a_second_process_waits_for_the_first_processs_response_to_finish() {
    const ANSWERED_AFTER: Duration = Duration::from_secs(5);
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(
        query(),
        Route::Sequence(vec![
            Route::Delayed {
                delay: ANSWERED_AFTER,
                route: Box::new(feed("search-3.xml")),
            },
            feed("search-3.xml"),
        ]),
    );

    let first = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_hits(&server, &query(), 1);
    let second = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_hits(&server, &query(), 2);
    finish(second);
    finish(first);

    let hits = server.hit_instants(&query());
    assert!(
        hits[1] - hits[0] >= ANSWERED_AFTER + SPACING,
        "the second request left {:?} after the first",
        hits[1] - hits[0]
    );
}

#[test]
fn sequential_calls_are_spaced_three_seconds_apart() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(query(), feed("search-3.xml"));

    finish(spawn_in_real_time(&project, &server, &SEARCH));
    finish(spawn_in_real_time(&project, &server, &SEARCH));

    let hits = server.hit_instants(&query());
    assert!(hits[1] - hits[0] >= SPACING, "{:?}", hits[1] - hits[0]);
}

#[test]
fn a_withdrawal_confirmation_is_spaced_three_seconds_after_its_search() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(query(), feed("lookup-2608.21129.xml"));
    server.route(oai(), feed("oai-2608.21129.xml"));

    finish(spawn_in_real_time(&project, &server, &SEARCH));

    let search = server.hit_instants(&query());
    let confirmation = server.hit_instants(&oai());
    assert_eq!(confirmation.len(), 1);
    assert!(
        confirmation[0] - search[0] >= SPACING,
        "{:?}",
        confirmation[0] - search[0]
    );
}

#[test]
fn no_other_invocations_request_interleaves_with_a_served_call() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(query(), feed("lookup-2608.21129.xml"));
    server.route(
        oai(),
        Route::Sequence(vec![Route::Status(503), feed("oai-2608.21129.xml")]),
    );

    let lookup =
        spawn_in_real_time(&project, &server, &["arxiv", "lookup", WITHDRAWN]);
    wait_for_hits(&server, &query(), 1);
    let search = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_hits(&server, &query(), 2);
    finish(search);
    finish(lookup);

    let queries = server.hit_instants(&query());
    let confirmations = server.hit_instants(&oai());
    assert_eq!(confirmations.len(), 2);
    assert!(
        queries[1] > confirmations[1],
        "the search was sent between the lookup's requests"
    );
    let mut every_hit = [queries, confirmations].concat();
    every_hit.sort();
    for pair in every_hit.windows(2) {
        assert!(pair[1] - pair[0] >= SPACING, "{:?}", pair[1] - pair[0]);
    }
}

#[test]
fn a_killed_calls_request_still_spaces_the_next() {
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(
        query(),
        Route::Sequence(vec![
            Route::Stall(Duration::from_secs(60)),
            feed("search-3.xml"),
        ]),
    );

    let before_the_first_send = Instant::now();
    let mut killed = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_hits(&server, &query(), 1);
    killed.kill().expect("kill");
    killed.wait().expect("reap");
    let killed_send = last_sent(&project);
    let next = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_hits(&server, &query(), 2);
    finish(next);

    let next_send = last_sent(&project);
    let spacing = SPACING + UNSEEN_ARRIVAL_MARGIN;
    assert!(
        next_send - killed_send >= spacing,
        "the next request was sent {:?} after the killed call's",
        next_send - killed_send
    );
    let arrived = server.hit_instants(&query())[1];
    assert!(arrived - before_the_first_send >= spacing);
    assert_no_needless_wait(&project.waits(), &Service::Arxiv.pacing(), |_| {
        killed_send + spacing
    });
}

/// Only a call that outlives its request learns that arXiv saw it. After a
/// killed one the next send is spaced from the recorded send, and by this
/// much more, because the lost request may have arrived late. The gap between
/// the two arrivals is therefore not guaranteed, and a late first arrival
/// shortens it.
const UNSEEN_ARRIVAL_MARGIN: Duration = Duration::from_millis(100);

fn last_sent(project: &Project) -> Duration {
    project
        .stored_pacing(Service::Arxiv, "last_sent_ms")
        .expect("a recorded send")
}

fn wait_for_tickets(project: &Project, tickets: usize) {
    let started = Instant::now();
    while project.tickets().len() < tickets {
        assert!(
            started.elapsed() < Duration::from_secs(30),
            "no ticket {tickets}"
        );
        std::thread::sleep(Duration::from_millis(20));
    }
}

#[test]
fn a_throttled_call_defers_a_concurrent_process() {
    const ANSWERED_AFTER: Duration = Duration::from_secs(2);
    const RETRY_AFTER: Duration = Duration::from_secs(5);
    // Once ANSWERED_AFTER has passed, this no longer covers another attempt.
    let call_budget = ANSWERED_AFTER + RETRY_AFTER + SPACING + REQUEST_BUDGET;
    let project = Project::new();
    let server = MockHTTPServer::start();
    server.route(
        query(),
        Route::Sequence(vec![
            Route::Delayed {
                delay: ANSWERED_AFTER,
                route: Box::new(Route::Headers {
                    status: 429,
                    headers: vec![(
                        "Retry-After".to_owned(),
                        RETRY_AFTER.as_secs().to_string(),
                    )],
                    body: String::new(),
                }),
            },
            feed("search-3.xml"),
        ]),
    );

    let throttled = spawn_in_real_time_with(
        &project,
        &server,
        &SEARCH,
        &[(CALL_BUDGET_MS, &call_budget.as_millis().to_string())],
    );
    wait_for_hits(&server, &query(), 1);
    let concurrent = spawn_in_real_time(&project, &server, &SEARCH);
    wait_for_tickets(&project, 2);
    assert_eq!(finish(throttled)["status"], "waiting");
    let deferral_recorded_by = wall_now();
    assert_eq!(finish(concurrent)["status"], "ok");

    let hits = server.hit_instants(&query());
    assert_eq!(hits.len(), 2);
    let deferred_until = hits[0] + ANSWERED_AFTER + RETRY_AFTER;
    assert!(
        hits[1] >= deferred_until,
        "the concurrent request left {:?} before the deferral ended",
        deferred_until - hits[1]
    );
    let deferral = project
        .stored_pacing(Service::Arxiv, "not_before_ms")
        .expect("a recorded deferral");
    assert!(
        deferral <= deferral_recorded_by + RETRY_AFTER,
        "the deferral outlasts the Retry-After"
    );
    assert_no_needless_wait(&project.waits(), &Service::Arxiv.pacing(), |_| {
        deferral
    });
}
