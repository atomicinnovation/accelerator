#![allow(clippy::expect_used)]

mod common;

use std::time::Duration;

use common::bundled_trust_roots;
use common::install_crypto_provider;
use http_client::blocking::Client;
use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;

#[test]
fn a_blocking_client_sends_requests_as_the_reqwest_client_it_wraps() {
    install_crypto_provider();
    let server = MockHTTPServer::start();
    server.route(RequestKey::get("/page"), Route::Status(204));
    let client = Client::builder()
        .tls_certs_only(bundled_trust_roots())
        .no_proxy()
        .timeout(Duration::from_secs(5))
        .build()
        .map(Client::from)
        .expect("a client");

    let response = client
        .get(format!("{}/page", server.base_url()))
        .send()
        .expect("a response");

    assert_eq!(response.status(), 204);
    assert_eq!(server.hits(&RequestKey::get("/page")), 1);
}

#[test]
fn a_blocking_builder_shows_the_settings_reqwests_own_starts_with() {
    assert_eq!(
        format!("{:?}", Client::builder()),
        format!("{:?}", reqwest::blocking::Client::builder())
    );
}
