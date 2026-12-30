#![allow(clippy::expect_used)]

mod common;

use std::time::Duration;

use common::current_thread_runtime;
use common::direct_client;
use http_client::Client;
use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;

#[test]
fn a_client_sends_requests_as_the_reqwest_client_it_wraps() {
    let server = MockHTTPServer::start();
    server.route(RequestKey::get("/page"), Route::Status(204));
    let client = direct_client(Duration::from_secs(5));

    let response = current_thread_runtime()
        .block_on(async {
            client
                .get(format!("{}/page", server.base_url()))
                .send()
                .await
        })
        .expect("a response");

    assert_eq!(response.status(), 204);
    assert_eq!(server.hits(&RequestKey::get("/page")), 1);
}

#[test]
fn a_builder_shows_the_settings_reqwests_own_starts_with() {
    assert_eq!(
        format!("{:?}", Client::builder()),
        format!("{:?}", reqwest::Client::builder())
    );
}
