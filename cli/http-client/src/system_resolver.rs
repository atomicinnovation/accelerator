//! Looks hosts up through the system's own resolver.

mod answers;
#[cfg(target_os = "macos")]
#[allow(unsafe_code)]
mod daemon;
#[cfg(not(target_os = "macos"))]
mod unsupported;

use std::ffi::CString;
use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr};
use std::time::Duration;

use reqwest::dns::{Addrs, Name, Resolve, Resolving};

use answers::{gather, LookupFailure, Patience};
#[cfg(target_os = "macos")]
use daemon::Daemon;
#[cfg(not(target_os = "macos"))]
use unsupported::Daemon;

/// Clearly below the 10 s the launcher gives a connection, so that a lookup
/// that ran out of time is not reported as a slow one. The launcher's fetch of
/// help gives 3 s, and reports a slow connection first.
const LOOKUP_BOUND: Duration = Duration::from_secs(8);

/// The daemon first repeats an unanswered query after about 1 s, so this
/// allows for one lost packet.
const SECOND_FAMILY_GRACE: Duration = Duration::from_secs(2);

/// `dns_sd` drops some of what the daemon sends, such as each step of an
/// alias, so what an answer promised may never come.
const PROMISE_LIMIT: Duration = Duration::from_millis(100);

pub struct SystemResolver {
    patience: Patience,
}

impl SystemResolver {
    #[cfg_attr(
        not(test),
        expect(dead_code, reason = "no client installs the resolver yet")
    )]
    pub const fn production() -> Self {
        Self {
            patience: Patience {
                whole_lookup: LOOKUP_BOUND,
                second_family: SECOND_FAMILY_GRACE,
                promised_address: PROMISE_LIMIT,
            },
        }
    }
}

impl Resolve for SystemResolver {
    fn resolve(&self, name: Name) -> Resolving {
        let patience = self.patience;
        Box::pin(async move {
            let host = name.as_str();
            match look_up(host, patience).await {
                Ok(addresses) => Ok(Box::new(addresses.into_iter()) as Addrs),
                Err(failure) => {
                    tracing::debug!(host, %failure, "host lookup failed");
                    Err(failure.into())
                }
            }
        })
    }
}

async fn look_up(
    host: &str,
    patience: Patience,
) -> Result<Vec<SocketAddr>, LookupFailure> {
    if names_this_machine(host) {
        return Ok(vec![
            (Ipv6Addr::LOCALHOST, 0).into(),
            (Ipv4Addr::LOCALHOST, 0).into(),
        ]);
    }
    let host = CString::new(host)
        .map_err(|error| LookupFailure::unavailable(&error))?;
    gather(Daemon::ask(&host)?, patience).await
}

fn names_this_machine(host: &str) -> bool {
    host.strip_suffix('.')
        .unwrap_or(host)
        .rsplit('.')
        .next()
        .is_some_and(|label| label.eq_ignore_ascii_case("localhost"))
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used)]
mod tests {
    use std::error::Error;
    use std::io;
    use std::sync::{Arc, Mutex};
    use std::time::Duration;

    use reqwest::dns::Resolve as _;
    use tracing::Level;

    use super::{
        names_this_machine, LookupFailure, SystemResolver, LOOKUP_BOUND,
        SECOND_FAMILY_GRACE,
    };

    #[derive(Clone, Default)]
    struct Log(Arc<Mutex<Vec<u8>>>);

    impl io::Write for Log {
        fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
            self.0.lock().unwrap().write(bytes)
        }

        fn flush(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    const UNSENDABLE: &str = "unsendable\0.example";

    /// On a runtime with no reactor, where asking the daemon would panic.
    fn resolved_without_a_reactor(
        host: &str,
    ) -> Result<Vec<String>, Box<dyn Error + Send + Sync>> {
        tokio::runtime::Builder::new_current_thread()
            .build()
            .unwrap()
            .block_on(
                SystemResolver::production().resolve(host.parse().unwrap()),
            )
            .map(|addresses| {
                addresses.map(|address| address.ip().to_string()).collect()
            })
    }

    fn is_an_io_timeout(error: &(dyn Error + 'static)) -> bool {
        error
            .downcast_ref::<io::Error>()
            .is_some_and(|error| error.kind() == io::ErrorKind::TimedOut)
            || error.source().is_some_and(is_an_io_timeout)
    }

    #[test]
    fn localhost_and_names_under_it_are_loopback_without_the_daemon() {
        for host in ["localhost", "LOCALHOST", "localhost.", "foo.localhost"] {
            assert_eq!(
                resolved_without_a_reactor(host).unwrap(),
                ["::1", "127.0.0.1"],
                "{host}"
            );
        }
        for host in ["notlocalhost", "localhost.example"] {
            assert!(!names_this_machine(host), "{host}");
        }
    }

    #[test]
    fn a_name_the_daemon_cannot_carry_is_refused() {
        let failure = resolved_without_a_reactor(UNSENDABLE).unwrap_err();

        assert!(failure.to_string().contains("nul byte"), "{failure}");
    }

    #[test]
    fn the_lookup_bound_is_clearly_below_the_launchers_connect_timeout() {
        let connect_timeout = Duration::from_secs(10);

        assert!(LOOKUP_BOUND + Duration::from_secs(2) <= connect_timeout);
    }

    #[test]
    fn the_grace_period_outlasts_a_repeat_but_not_a_connection_for_help() {
        let daemon_repeats_after = Duration::from_secs(1);
        let help_connect_timeout = Duration::from_secs(3);

        assert!(SECOND_FAMILY_GRACE > daemon_repeats_after);
        assert!(SECOND_FAMILY_GRACE < help_connect_timeout);
    }

    #[test]
    fn the_failure_is_not_an_io_timeout() {
        for failure in [
            LookupFailure::NoAddress,
            LookupFailure::Unanswered,
            LookupFailure::unavailable(&io::Error::from(
                io::ErrorKind::TimedOut,
            )),
        ] {
            assert!(!is_an_io_timeout(&failure), "{failure}");
        }
        assert!(is_an_io_timeout(&io::Error::from(io::ErrorKind::TimedOut)));
    }

    #[test]
    fn a_failed_lookup_is_logged_with_its_cause() {
        let log = Log::default();
        let writer = log.clone();
        let subscriber = tracing_subscriber::fmt()
            .with_max_level(Level::DEBUG)
            .with_writer(move || writer.clone())
            .with_ansi(false)
            .finish();

        tracing::subscriber::with_default(subscriber, || {
            resolved_without_a_reactor(UNSENDABLE).unwrap_err();
        });

        let log = String::from_utf8(log.0.lock().unwrap().clone()).unwrap();
        assert!(log.contains("DEBUG"), "{log}");
        assert!(log.contains("unsendable"), "{log}");
        assert!(log.contains("nul byte"), "{log}");
    }
}

#[cfg(all(test, target_os = "macos"))]
#[allow(clippy::unwrap_used, clippy::expect_used)]
mod daemon_tests {
    use std::future::Future;
    use std::net::Ipv4Addr;
    use std::sync::Arc;
    use std::time::{Duration, Instant};

    use super::{look_up, LookupFailure, Patience, SystemResolver};

    pub(super) fn on_a_runtime<T>(work: impl Future<Output = T>) -> T {
        tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap()
            .block_on(work)
    }

    #[test]
    fn an_unanswered_name_is_a_connection_failure_at_the_bound() {
        let bound = Duration::from_secs(1);
        let _ = rustls::crypto::ring::default_provider().install_default();
        let client = reqwest::Client::builder()
            .tls_certs_only([])
            .no_proxy()
            .dns_resolver(Arc::new(SystemResolver {
                patience: Patience {
                    whole_lookup: bound,
                    second_family: bound,
                    promised_address: bound,
                },
            }))
            .build()
            .unwrap();
        let url = format!(
            "http://accelerator-{}-unanswered.local/",
            std::process::id()
        );

        let (failure, took) = on_a_runtime(async {
            let sent = Instant::now();
            let failure = client.get(url).send().await.unwrap_err();
            (failure, sent.elapsed())
        });

        assert!(failure.is_connect(), "{failure:?}");
        assert!(!failure.is_timeout(), "{failure:?}");
        assert!(
            (bound..=bound + Duration::from_secs(1)).contains(&took),
            "{took:?}"
        );
    }

    #[test]
    fn an_absent_name_is_reported_within_two_seconds() {
        let started = Instant::now();

        let found = on_a_runtime(look_up(
            "accelerator-absent.invalid",
            SystemResolver::production().patience,
        ));

        assert_eq!(found, Err(LookupFailure::NoAddress));
        assert!(started.elapsed() < Duration::from_secs(2));
    }

    #[test]
    fn an_absent_family_is_reported_within_one_second() {
        let started = Instant::now();

        let found = on_a_runtime(look_up(
            "broadcasthost",
            SystemResolver::production().patience,
        ));

        assert_eq!(found, Ok(vec![(Ipv4Addr::BROADCAST, 0).into()]));
        assert!(started.elapsed() < Duration::from_secs(1));
    }
}
