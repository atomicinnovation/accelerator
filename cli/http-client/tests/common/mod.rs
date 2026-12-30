#![allow(clippy::expect_used, dead_code)]

use std::time::Duration;

use reqwest::Certificate;
use tokio::runtime::Runtime;

pub fn bundled_trust_roots() -> impl Iterator<Item = Certificate> {
    webpki_root_certs::TLS_SERVER_ROOT_CERTS
        .iter()
        .filter_map(|root| Certificate::from_der(root).ok())
}

pub fn install_crypto_provider() {
    let _ = rustls::crypto::ring::default_provider().install_default();
}

pub fn direct_client(per_request: Duration) -> http_client::Client {
    install_crypto_provider();
    http_client::Client::builder()
        .tls_certs_only(bundled_trust_roots())
        .no_proxy()
        .timeout(per_request)
        .build()
        .map(http_client::Client::from)
        .expect("a client")
}

pub fn direct_blocking_client(
    per_request: Duration,
) -> http_client::blocking::Client {
    install_crypto_provider();
    http_client::blocking::Client::builder()
        .tls_certs_only(bundled_trust_roots())
        .no_proxy()
        .timeout(per_request)
        .build()
        .map(http_client::blocking::Client::from)
        .expect("a blocking client")
}

pub fn current_thread_runtime() -> Runtime {
    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .expect("a runtime")
}
