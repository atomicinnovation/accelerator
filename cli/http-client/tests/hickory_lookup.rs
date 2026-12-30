#![allow(clippy::unwrap_used)]

mod common;

use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;

use common::current_thread_runtime;
use common::direct_client;
use tracing::Level;

#[derive(Clone, Default)]
struct Log(Arc<Mutex<Vec<u8>>>);

impl Log {
    fn text(&self) -> String {
        String::from_utf8_lossy(&self.0.lock().unwrap()).into_owned()
    }
}

impl std::io::Write for Log {
    fn write(&mut self, bytes: &[u8]) -> std::io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> std::io::Result<()> {
        Ok(())
    }
}

impl tracing_subscriber::fmt::MakeWriter<'_> for Log {
    type Writer = Self;

    fn make_writer(&self) -> Self::Writer {
        self.clone()
    }
}

fn hickory_queries_made_requesting(url: &str) -> Vec<String> {
    let client = direct_client(Duration::from_secs(2));
    let runtime = current_thread_runtime();
    let log = Log::default();
    let subscriber = tracing_subscriber::fmt()
        .with_max_level(Level::DEBUG)
        .with_writer(log.clone())
        .with_ansi(false)
        .finish();
    tracing::subscriber::with_default(subscriber, || {
        let _ = runtime.block_on(async { client.get(url).send().await });
    });
    log.text()
        .lines()
        .filter(|line| line.contains("hickory_net::xfer::dns_handle"))
        .map(str::to_owned)
        .collect()
}

#[test]
fn a_client_resolves_through_hickory() {
    let queries =
        hickory_queries_made_requesting("http://hickory-lookup.test/");

    assert!(
        queries
            .iter()
            .any(|query| query.contains("hickory-lookup.test")),
        "{queries:?}"
    );
}
