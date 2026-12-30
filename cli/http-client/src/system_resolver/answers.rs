//! What a host lookup heard for each address family, and when it has heard
//! enough.

use std::error::Error;
use std::fmt;
use std::future::Future;
use std::net::SocketAddr;

use tokio::time::{timeout_at, Duration, Instant};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Family {
    Ipv4,
    Ipv6,
}

impl Family {
    pub const fn of(address: SocketAddr) -> Self {
        if address.is_ipv4() {
            Self::Ipv4
        } else {
            Self::Ipv6
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[cfg_attr(
    not(any(test, target_os = "macos")),
    expect(dead_code, reason = "only the macOS daemon gives an answer")
)]
pub enum Answer {
    Address(SocketAddr),
    Withdrawn(SocketAddr),
    NoAddress(Family),
    /// More addresses of this family should follow at once.
    MorePromised(Family),
}

pub trait Answers {
    fn next_batch(
        &mut self,
    ) -> impl Future<Output = Result<Vec<Answer>, LookupFailure>> + Send;
}

/// The longest a lookup waits for each thing that may never come.
#[derive(Debug, Clone, Copy)]
pub struct Patience {
    pub whole_lookup: Duration,
    pub second_family: Duration,
    pub promised_address: Duration,
}

impl Patience {
    fn runs_out_at(self, started: Instant, found: &Found) -> Instant {
        let whole_lookup = started + self.whole_lookup;
        let sooner = if found.complete() {
            found.promised_at().map(|at| at + self.promised_address)
        } else {
            found.has_address_since.map(|at| at + self.second_family)
        };
        sooner.map_or(whole_lookup, |sooner| sooner.min(whole_lookup))
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum LookupFailure {
    NoAddress,
    Unanswered,
    Unavailable(String),
}

impl LookupFailure {
    pub fn unavailable(cause: &impl fmt::Display) -> Self {
        Self::Unavailable(cause.to_string())
    }
}

impl fmt::Display for LookupFailure {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::NoAddress => formatter.write_str("the host has no address"),
            Self::Unanswered => {
                formatter.write_str("nobody answered for the host in time")
            }
            Self::Unavailable(cause) => {
                write!(formatter, "the system could not look it up: {cause}")
            }
        }
    }
}

impl Error for LookupFailure {}

/// Collects answers until each family has given one and no promise of more is
/// open, or patience runs out.
///
/// An address already found is never lost to a later failure.
pub async fn gather(
    mut answers: impl Answers + Send,
    patience: Patience,
) -> Result<Vec<SocketAddr>, LookupFailure> {
    let started = Instant::now();
    let mut found = Found::default();
    while !found.complete() || found.promised_at().is_some() {
        let give_up = patience.runs_out_at(started, &found);
        match timeout_at(give_up, answers.next_batch()).await {
            Ok(Ok(batch)) => {
                for answer in batch {
                    found.record(answer);
                }
            }
            Ok(Err(failure)) if !found.has_address() => return Err(failure),
            Ok(Err(_)) | Err(_) => break,
        }
    }
    match (found.has_address(), found.complete()) {
        (true, _) => Ok(found.into_addresses()),
        (false, true) => Err(LookupFailure::NoAddress),
        (false, false) => Err(LookupFailure::Unanswered),
    }
}

#[derive(Default)]
struct Found {
    ipv4: FamilyAnswer,
    ipv6: FamilyAnswer,
    has_address_since: Option<Instant>,
}

impl Found {
    fn record(&mut self, answer: Answer) {
        match answer {
            Answer::Address(address) => {
                self.family(Family::of(address)).report(address);
            }
            Answer::Withdrawn(address) => {
                self.family(Family::of(address)).withdraw(address);
            }
            Answer::NoAddress(family) => self.family(family).deny(),
            Answer::MorePromised(family) => {
                self.family(family).promised_at = Some(Instant::now());
            }
        }
        self.has_address_since = self
            .has_address()
            .then(|| self.has_address_since.unwrap_or_else(Instant::now));
    }

    const fn family(&mut self, family: Family) -> &mut FamilyAnswer {
        match family {
            Family::Ipv4 => &mut self.ipv4,
            Family::Ipv6 => &mut self.ipv6,
        }
    }

    const fn has_address(&self) -> bool {
        !self.ipv4.reports.is_empty() || !self.ipv6.reports.is_empty()
    }

    const fn complete(&self) -> bool {
        self.ipv4.is_given() && self.ipv6.is_given()
    }

    fn promised_at(&self) -> Option<Instant> {
        self.ipv4.promised_at.max(self.ipv6.promised_at)
    }

    fn into_addresses(self) -> Vec<SocketAddr> {
        let mut addresses = Vec::new();
        for address in self.ipv6.reports.into_iter().chain(self.ipv4.reports) {
            if !addresses.contains(&address) {
                addresses.push(address);
            }
        }
        addresses
    }
}

#[derive(Default)]
struct FamilyAnswer {
    /// One entry for each interface that offers the address.
    reports: Vec<SocketAddr>,
    has_none: bool,
    promised_at: Option<Instant>,
}

impl FamilyAnswer {
    const fn is_given(&self) -> bool {
        self.has_none || !self.reports.is_empty()
    }

    fn report(&mut self, address: SocketAddr) {
        self.has_none = false;
        self.promised_at = None;
        self.reports.push(address);
    }

    fn withdraw(&mut self, address: SocketAddr) {
        self.promised_at = None;
        if let Some(report) =
            self.reports.iter().position(|report| *report == address)
        {
            self.reports.remove(report);
        }
    }

    const fn deny(&mut self) {
        self.has_none = self.reports.is_empty();
        self.promised_at = None;
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used)]
mod tests {
    use std::collections::VecDeque;
    use std::future::pending;
    use std::net::{Ipv6Addr, SocketAddr, SocketAddrV6};

    use tokio::time::{sleep, Duration, Instant};

    use super::{gather, Answer, Answers, Family, LookupFailure, Patience};

    const PATIENCE: Patience = Patience {
        whole_lookup: Duration::from_secs(8),
        second_family: Duration::from_secs(2),
        promised_address: Duration::from_millis(100),
    };

    type Batch = Result<Vec<Answer>, LookupFailure>;

    /// Delivers each batch after its delay, then stays silent.
    #[derive(Default)]
    struct Script(VecDeque<(Duration, Batch)>);

    impl Script {
        fn then(self, batch: Vec<Answer>) -> Self {
            self.then_after(Duration::ZERO, batch)
        }

        fn then_after(mut self, delay: Duration, batch: Vec<Answer>) -> Self {
            self.0.push_back((delay, Ok(batch)));
            self
        }

        fn then_fail(mut self, failure: LookupFailure) -> Self {
            self.0.push_back((Duration::ZERO, Err(failure)));
            self
        }
    }

    impl Answers for Script {
        async fn next_batch(&mut self) -> Batch {
            let Some((delay, batch)) = self.0.pop_front() else {
                return pending().await;
            };
            sleep(delay).await;
            batch
        }
    }

    struct Outcome {
        found: Result<Vec<SocketAddr>, LookupFailure>,
        took: Duration,
    }

    fn gathered(script: Script) -> Outcome {
        tokio::runtime::Builder::new_current_thread()
            .enable_time()
            .start_paused(true)
            .build()
            .unwrap()
            .block_on(async {
                let started = Instant::now();
                let found = gather(script, PATIENCE).await;
                Outcome {
                    found,
                    took: started.elapsed(),
                }
            })
    }

    fn assert_took(outcome: &Outcome, expected: Duration) {
        let timer_step = Duration::from_millis(10);
        assert!(
            (expected..expected + timer_step).contains(&outcome.took),
            "took {:?}, not {expected:?}",
            outcome.took
        );
    }

    fn address(text: &str) -> SocketAddr {
        SocketAddr::new(text.parse().unwrap(), 0)
    }

    fn ipv4() -> SocketAddr {
        address("198.51.100.1")
    }

    fn ipv6() -> SocketAddr {
        address("2001:db8::1")
    }

    fn daemon_error() -> LookupFailure {
        LookupFailure::unavailable(&"the daemon went away")
    }

    #[test]
    fn both_families_are_returned_ipv6_first() {
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4()), Answer::Address(ipv6())]),
        );

        assert_eq!(outcome.found, Ok(vec![ipv6(), ipv4()]));
        assert_took(&outcome, Duration::ZERO);
    }

    #[test]
    fn the_second_family_is_waited_for_after_the_first_batch_ends() {
        let delay = Duration::from_secs(1);
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4())])
                .then_after(delay, vec![Answer::Address(ipv6())]),
        );

        assert_eq!(outcome.found, Ok(vec![ipv6(), ipv4()]));
        assert_took(&outcome, delay);
    }

    #[test]
    fn a_family_without_addresses_completes_the_lookup_at_once() {
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4())])
                .then(vec![Answer::NoAddress(Family::Ipv6)]),
        );

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
        assert_took(&outcome, Duration::ZERO);
    }

    #[test]
    fn two_families_without_addresses_fail_before_the_bound() {
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::NoAddress(Family::Ipv4)])
                .then(vec![Answer::NoAddress(Family::Ipv6)]),
        );

        assert_eq!(outcome.found, Err(LookupFailure::NoAddress));
        assert_took(&outcome, Duration::ZERO);
    }

    #[test]
    fn a_silent_daemon_fails_the_lookup_at_the_bound() {
        let outcome = gathered(Script::default());

        assert_eq!(outcome.found, Err(LookupFailure::Unanswered));
        assert_took(&outcome, PATIENCE.whole_lookup);
    }

    #[test]
    fn a_silent_second_family_is_given_up_on_after_the_grace_period() {
        let outcome =
            gathered(Script::default().then(vec![Answer::Address(ipv4())]));

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
        assert_took(&outcome, PATIENCE.second_family);
    }

    #[test]
    fn the_grace_period_never_outlasts_the_bound() {
        let outcome =
            gathered(Script::default().then_after(
                Duration::from_secs(7),
                vec![Answer::Address(ipv4())],
            ));

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
        assert_took(&outcome, PATIENCE.whole_lookup);
    }

    #[test]
    fn a_later_address_does_not_extend_the_grace_period() {
        let other = address("198.51.100.2");
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4())])
                .then_after(
                    Duration::from_secs(1),
                    vec![Answer::Address(other)],
                ),
        );

        assert_eq!(outcome.found, Ok(vec![ipv4(), other]));
        assert_took(&outcome, PATIENCE.second_family);
    }

    #[test]
    fn a_promised_address_is_waited_for() {
        let promised = address("198.51.100.2");
        let delay = PATIENCE.promised_address / 2;
        let outcome = gathered(
            Script::default()
                .then(vec![
                    Answer::Address(ipv4()),
                    Answer::MorePromised(Family::Ipv4),
                ])
                .then(vec![Answer::Address(ipv6())])
                .then_after(delay, vec![Answer::Address(promised)]),
        );

        assert_eq!(outcome.found, Ok(vec![ipv6(), ipv4(), promised]));
        assert_took(&outcome, delay);
    }

    #[test]
    fn a_promise_that_is_not_kept_is_soon_given_up_on() {
        for last in [Answer::Address(ipv6()), Answer::NoAddress(Family::Ipv6)] {
            let outcome = gathered(Script::default().then(vec![
                Answer::Address(ipv4()),
                Answer::MorePromised(Family::Ipv4),
                last,
            ]));

            assert!(outcome.found.is_ok(), "{:?}", outcome.found);
            assert_took(&outcome, PATIENCE.promised_address);
        }
    }

    #[test]
    fn an_old_promise_does_not_delay_a_late_second_family() {
        let delay = Duration::from_secs(1);
        let outcome = gathered(
            Script::default()
                .then(vec![
                    Answer::Address(ipv4()),
                    Answer::MorePromised(Family::Ipv4),
                ])
                .then_after(delay, vec![Answer::Address(ipv6())]),
        );

        assert_eq!(outcome.found, Ok(vec![ipv6(), ipv4()]));
        assert_took(&outcome, delay);
    }

    #[test]
    fn an_address_that_promised_more_is_kept_at_the_bound() {
        let just_in_time =
            PATIENCE.whole_lookup - PATIENCE.promised_address / 2;
        let outcome = gathered(Script::default().then_after(
            just_in_time,
            vec![Answer::Address(ipv4()), Answer::MorePromised(Family::Ipv4)],
        ));

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
        assert_took(&outcome, PATIENCE.whole_lookup);
    }

    #[test]
    fn a_link_local_address_keeps_its_scope_id() {
        let link_local = SocketAddr::V6(SocketAddrV6::new(
            Ipv6Addr::new(0xfe80, 0, 0, 0, 0, 0, 0, 1),
            0,
            0,
            7,
        ));
        let outcome = gathered(Script::default().then(vec![
            Answer::Address(link_local),
            Answer::NoAddress(Family::Ipv4),
        ]));

        assert_eq!(outcome.found, Ok(vec![link_local]));
    }

    #[test]
    fn a_withdrawn_address_is_not_returned() {
        let replacement = address("198.51.100.2");
        let delay = Duration::from_secs(1);
        let outcome = gathered(
            Script::default()
                .then(vec![
                    Answer::Address(ipv4()),
                    Answer::Withdrawn(ipv4()),
                    Answer::NoAddress(Family::Ipv6),
                ])
                .then_after(delay, vec![Answer::Address(replacement)]),
        );

        assert_eq!(outcome.found, Ok(vec![replacement]));
        assert_took(&outcome, delay);
    }

    #[test]
    fn the_grace_period_starts_afresh_once_the_only_address_is_withdrawn() {
        let replacement = address("198.51.100.2");
        let withdrawn_after = Duration::from_millis(100);
        let replaced_after = PATIENCE.second_family + Duration::from_secs(1);
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4())])
                .then_after(withdrawn_after, vec![Answer::Withdrawn(ipv4())])
                .then_after(replaced_after, vec![Answer::Address(replacement)]),
        );

        assert_eq!(outcome.found, Ok(vec![replacement]));
        assert_took(
            &outcome,
            withdrawn_after + replaced_after + PATIENCE.second_family,
        );
    }

    #[test]
    fn an_address_withdrawn_on_one_interface_is_kept_for_another() {
        let outcome = gathered(Script::default().then(vec![
            Answer::Address(ipv4()),
            Answer::Address(ipv4()),
            Answer::Withdrawn(ipv4()),
            Answer::NoAddress(Family::Ipv6),
        ]));

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
    }

    #[test]
    fn an_address_reported_twice_is_returned_once() {
        let other = address("198.51.100.2");
        let outcome = gathered(Script::default().then(vec![
            Answer::Address(ipv4()),
            Answer::Address(other),
            Answer::Address(ipv4()),
            Answer::NoAddress(Family::Ipv6),
        ]));

        assert_eq!(outcome.found, Ok(vec![ipv4(), other]));
    }

    #[test]
    fn a_daemon_error_fails_the_lookup() {
        let outcome = gathered(Script::default().then_fail(daemon_error()));

        assert_eq!(outcome.found, Err(daemon_error()));
        assert_took(&outcome, Duration::ZERO);
    }

    #[test]
    fn a_daemon_error_keeps_an_address_already_found() {
        let outcome = gathered(
            Script::default()
                .then(vec![Answer::Address(ipv4())])
                .then_fail(daemon_error()),
        );

        assert_eq!(outcome.found, Ok(vec![ipv4()]));
        assert_took(&outcome, Duration::ZERO);
    }
}
