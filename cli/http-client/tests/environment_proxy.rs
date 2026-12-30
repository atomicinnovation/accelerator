//! Alone in its own test binary: the proxy variable it sets is process-wide,
//! so it must be in place before any client exists and seen by no other test.

#![allow(clippy::expect_used)]

mod common;

use std::time::Duration;

use common::bundled_trust_roots;
use common::current_thread_runtime;
use common::install_crypto_provider;
use http_test_support::MockHTTPServer;
use http_test_support::RequestKey;
use http_test_support::Route;

const PROXIED_URL: &str = "http://proxied.test/page";
const PER_REQUEST: Duration = Duration::from_secs(5);

fn blocking_status() -> u16 {
    let client = http_client::blocking::Client::builder()
        .tls_certs_only(bundled_trust_roots())
        .timeout(PER_REQUEST)
        .build()
        .map(http_client::blocking::Client::from)
        .expect("a blocking client");
    let response = client.get(PROXIED_URL).send().expect("a response");
    response.status().as_u16()
}

fn async_status() -> u16 {
    let client = http_client::Client::builder()
        .tls_certs_only(bundled_trust_roots())
        .timeout(PER_REQUEST)
        .build()
        .map(http_client::Client::from)
        .expect("a client");
    let response = current_thread_runtime()
        .block_on(async { client.get(PROXIED_URL).send().await })
        .expect("a response");
    response.status().as_u16()
}

#[test]
fn both_kinds_of_client_go_through_the_proxy_the_environment_names() {
    let proxy = MockHTTPServer::start();
    proxy.route(RequestKey::get(PROXIED_URL), Route::Status(204));
    for bypass in ["NO_PROXY", "no_proxy"] {
        std::env::remove_var(bypass);
    }
    for name in ["HTTP_PROXY", "http_proxy"] {
        std::env::set_var(name, proxy.base_url());
    }
    install_crypto_provider();

    assert_eq!(blocking_status(), 204);
    assert_eq!(async_status(), 204);
    assert_eq!(proxy.hits(&RequestKey::get(PROXIED_URL)), 2);
}
