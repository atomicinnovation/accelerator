#![allow(clippy::unwrap_used)]

mod common;

use std::sync::Arc;
use std::sync::Mutex;
use std::sync::OnceLock;
use std::time::Duration;

use common::current_thread_runtime;
use common::direct_blocking_client;
use common::direct_client;
use tracing::Level;

const LONG_ENOUGH_TO_ASK: Duration = Duration::from_secs(30);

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

/// A blocking client works on a thread of its own, so the log takes in every
/// thread's events.
fn process_log() -> &'static Log {
    static LOG: OnceLock<Log> = OnceLock::new();
    LOG.get_or_init(|| {
        let log = Log::default();
        tracing_subscriber::fmt()
            .with_max_level(Level::DEBUG)
            .with_writer(log.clone())
            .with_ansi(false)
            .init();
        log
    })
}

fn hickory_queries_made_by(request: impl FnOnce()) -> Vec<String> {
    let log = process_log();
    request();
    log.text()
        .lines()
        .filter(|line| line.contains("hickory_net::xfer::dns_handle"))
        .map(str::to_owned)
        .collect()
}

fn assert_asks_about(host: &str, queries: &[String]) {
    assert!(
        queries.iter().any(|query| query.contains(host)),
        "{queries:?}"
    );
}

#[test]
fn a_client_resolves_through_hickory() {
    let queries = hickory_queries_made_by(|| {
        let client = direct_client(LONG_ENOUGH_TO_ASK);
        let _ = current_thread_runtime().block_on(async {
            client.get("https://async-lookup.test/").send().await
        });
    });

    assert_asks_about("async-lookup.test", &queries);
}

#[test]
fn a_blocking_client_resolves_through_hickory() {
    let queries = hickory_queries_made_by(|| {
        let client = direct_blocking_client(LONG_ENOUGH_TO_ASK);
        let _ = client.get("https://blocking-lookup.test/").send();
    });

    assert_asks_about("blocking-lookup.test", &queries);
}
