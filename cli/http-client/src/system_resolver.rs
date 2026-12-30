//! Looks hosts up through the system's own resolver.

mod answers;
mod unsupported;

use std::ffi::CString;
use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr};
use std::time::Duration;

use reqwest::dns::{Addrs, Name, Resolve, Resolving};

use answers::{gather, LookupFailure, Patience};
use unsupported::Daemon;

/// Clearly below the shortest connect timeout a client sets, 10 s, so that a
/// lookup that ran out of time is not reported as a slow connection.
const LOOKUP_BOUND: Duration = Duration::from_secs(8);

/// The daemon first repeats an unanswered query after about 1 s, so this
/// allows for one lost packet.
const SECOND_FAMILY_GRACE: Duration = Duration::from_secs(2);

pub struct SystemResolver {
    patience: Patience,
}

impl Default for SystemResolver {
    fn default() -> Self {
        Self {
            patience: Patience {
                bound: LOOKUP_BOUND,
                grace: SECOND_FAMILY_GRACE,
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
            .block_on(SystemResolver::default().resolve(host.parse().unwrap()))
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
    fn the_lookup_bound_is_clearly_below_ten_seconds() {
        let shortest_connect_timeout = Duration::from_secs(10);

        assert!(
            LOOKUP_BOUND + Duration::from_secs(2) <= shortest_connect_timeout
        );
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
