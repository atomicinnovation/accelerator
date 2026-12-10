#![allow(clippy::expect_used)]

use std::num::NonZeroU8;
use std::time::Duration;

use research::sources::classify::AdvertisedLimit;
use research::sources::pacing::Pacing;
use research::sources::pacing::SpacedFrom;
use research::sources::request::Family;
use research::sources::service::CrossrefPool;
use research::sources::service::Service;

const fn secs(value: u64) -> Duration {
    Duration::from_secs(value)
}

const fn millis(value: u64) -> Duration {
    Duration::from_millis(value)
}

const fn slots(count: u8) -> NonZeroU8 {
    NonZeroU8::new(count).expect("a non-zero slot count")
}

#[test]
fn arxiv_is_spaced_three_seconds_from_the_previous_finish() {
    let pacing = Service::Arxiv.pacing();

    assert_eq!(pacing.interval(), Duration::from_secs(3));
    assert_eq!(pacing.spaced_from(), SpacedFrom::PreviousFinish);
    assert_eq!(pacing.slots(), slots(1));
}

#[test]
fn crossref_s_public_pool_is_spaced_from_the_previous_start_one_at_a_time() {
    let pacing = Service::Crossref(CrossrefPool::Public).pacing();

    assert_eq!(pacing.interval(), millis(210));
    assert_eq!(
        pacing.spaced_from(),
        SpacedFrom::PreviousStart { slots: slots(1) }
    );
    assert_eq!(pacing.slots(), slots(1));
}

#[test]
fn crossref_s_polite_pool_is_spaced_from_the_previous_start_three_at_a_time() {
    let pacing = Service::Crossref(CrossrefPool::Polite).pacing();

    assert_eq!(pacing.interval(), millis(110));
    assert_eq!(
        pacing.spaced_from(),
        SpacedFrom::PreviousStart { slots: slots(3) }
    );
    assert_eq!(pacing.slots(), slots(3));
}

#[test]
fn each_service_names_its_state_directory() {
    assert_eq!(Service::Arxiv.state_directory(), "arxiv");
    assert_eq!(
        Service::Crossref(CrossrefPool::Public).state_directory(),
        "crossref-public"
    );
    assert_eq!(
        Service::Crossref(CrossrefPool::Polite).state_directory(),
        "crossref-polite"
    );
}

#[test]
fn each_service_labels_its_diagnostics_as_its_calls_name_themselves() {
    assert_eq!(Service::Arxiv.label(), "arxiv");
    assert_eq!(
        Service::Crossref(CrossrefPool::Public).label(),
        "doi metadata (Crossref's public pool)"
    );
    assert_eq!(
        Service::Crossref(CrossrefPool::Polite).label(),
        "doi metadata (Crossref's polite pool)"
    );
}

#[test]
fn both_crossref_pools_report_one_source_and_issue_doi_tickets() {
    assert_eq!(Service::Arxiv.source(), "arxiv");
    assert_eq!(Service::Arxiv.ticket_family(), Family::Arxiv);
    for pool in [CrossrefPool::Public, CrossrefPool::Polite] {
        assert_eq!(Service::Crossref(pool).source(), "crossref");
        assert_eq!(Service::Crossref(pool).ticket_family(), Family::Doi);
    }
}

/// Exhaustive, so a new service cannot compile until it takes a place here
/// and, through the test below, in [`Service::ALL`].
const fn listed_at(service: Service) -> usize {
    match service {
        Service::Arxiv => 0,
        Service::Crossref(CrossrefPool::Public) => 1,
        Service::Crossref(CrossrefPool::Polite) => 2,
    }
}

#[test]
fn every_service_is_listed_once() {
    let places = Service::ALL.map(listed_at);

    assert_eq!(places, std::array::from_fn(|place| place));
}

#[test]
fn an_unpaced_source_polls_admission_every_ten_milliseconds() {
    assert_eq!(Pacing::UNPACED.interval(), Duration::ZERO);
    assert_eq!(Pacing::UNPACED.admission_poll(), millis(10));
}

#[test]
fn admission_is_polled_every_quarter_interval_within_ten_to_a_hundred_ms() {
    let poll = |service: Service| service.pacing().admission_poll();

    assert_eq!(poll(Service::Arxiv), millis(100));
    assert_eq!(poll(Service::Crossref(CrossrefPool::Public)), millis(52));
    assert_eq!(poll(Service::Crossref(CrossrefPool::Polite)), millis(27));
}

#[test]
fn each_crossref_pool_keeps_within_the_limits_crossref_advertises_for_it() {
    let public = Service::Crossref(CrossrefPool::Public).pacing();
    let polite = Service::Crossref(CrossrefPool::Polite).pacing();

    assert!(!public.could_exceed(&AdvertisedLimit::new(5, secs(1), Some(1))));
    assert!(!polite.could_exceed(&AdvertisedLimit::new(10, secs(1), Some(3))));
    assert!(!polite.could_exceed(&AdvertisedLimit::new(10, secs(1), None)));
}

#[test]
fn a_pool_could_exceed_a_stricter_rate_or_concurrency_than_it_is_paced_to() {
    let public = Service::Crossref(CrossrefPool::Public).pacing();
    let polite = Service::Crossref(CrossrefPool::Polite).pacing();

    assert!(public.could_exceed(&AdvertisedLimit::new(4, secs(1), Some(1))));
    assert!(public.could_exceed(&AdvertisedLimit::new(9, secs(2), Some(1))));
    assert!(polite.could_exceed(&AdvertisedLimit::new(9, secs(1), Some(3))));
    assert!(polite.could_exceed(&AdvertisedLimit::new(10, secs(1), Some(2))));
}
