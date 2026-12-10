#![allow(clippy::expect_used, clippy::panic)]

mod support;

use std::time::Duration;

use std::cell::RefCell;

use research::sources::classify::AdvertisedLimit;
use research::sources::classify::OversizedBody;
use research::sources::classify::Reason;
use research::sources::classify::Received;
use research::sources::classify::Response;
use research::sources::crossref::CrossrefWork;
use research::sources::crossref::DoiMetadata;
use research::sources::crossref::UnreadableWork;
use research::sources::crossref::Venue;
use research::sources::fetch::fetch_doi;
use research::sources::fetch::DoiFetch;
use research::sources::fetch::DoiPorts;
use research::sources::pacing::Pacing;
use research::sources::ports::Clock as _;
use research::sources::ports::CrossrefDecoder;
use research::sources::ports::Diagnostics;
use research::sources::ports::Unavailable;
use research::sources::request::Doi;
use research::sources::request::Endpoint;
use research::sources::service::CrossrefPool;
use research::sources::service::Service;
use research::sources::serving::Queued;

use support::body;
use support::retry_after;
use support::status;
use support::RecordingClock;
use support::RecordingContention;
use support::RecordingGate;
use support::ScriptedQueue;
use support::ScriptedTransport;
use support::Timeline;

const RECORD: &[u8] = b"record";
const UNREADABLE: &str = "expected value at line 1 column 1";

/// Decodes [`RECORD`] as a proceedings article; anything else is
/// unreadable, for [`UNREADABLE`]'s reason.
struct StubCrossrefDecoder;

impl CrossrefDecoder for StubCrossrefDecoder {
    fn work(&self, body: &[u8]) -> Result<CrossrefWork, UnreadableWork> {
        if body != RECORD {
            return Err(UnreadableWork::new(UNREADABLE));
        }
        Ok(CrossrefWork {
            kind: Some("proceedings-article".to_owned()),
            container_titles: vec![Some("WWW".to_owned())],
            publisher: Some("ACM".to_owned()),
            content_domains: vec!["dl.acm.org".to_owned()],
            update_kinds: Vec::new(),
        })
    }
}

#[derive(Default)]
struct RecordingDiagnostics(RefCell<Vec<String>>);

impl Diagnostics for RecordingDiagnostics {
    fn report(&self, line: &str) {
        self.0.borrow_mut().push(line.to_owned());
    }
}

struct Harness {
    clock: RecordingClock,
    gate: RecordingGate,
    queue: ScriptedQueue<Doi>,
    contention: RecordingContention,
    diagnostics: RecordingDiagnostics,
}

impl Harness {
    fn new() -> Self {
        Self::paced_as(Service::Crossref(CrossrefPool::Public).pacing())
    }

    fn paced_as(pacing: Pacing) -> Self {
        let timeline = Timeline::default();
        Self {
            clock: RecordingClock::on(timeline.clone()),
            gate: RecordingGate::on(timeline.clone()).pacing(pacing),
            queue: ScriptedQueue::on(timeline),
            contention: RecordingContention::default(),
            diagnostics: RecordingDiagnostics::default(),
        }
    }

    fn fetch(
        &self,
        transport: &ScriptedTransport<'_>,
    ) -> Queued<DoiMetadata, Doi> {
        fetch_doi(
            &DoiFetch {
                doi: &Doi::parse("10.1145/371920.372066").expect("a DOI"),
                presented: None,
                api: &Endpoint::new("https://crossref.test"),
                contact: None,
            },
            &DoiPorts {
                transport,
                decoder: &StubCrossrefDecoder,
                clock: &self.clock,
                gate: &self.gate,
                queue: &self.queue,
                contention: &self.contention,
                diagnostics: &self.diagnostics,
            },
            &self.clock.deadline(),
        )
    }
}

#[test]
fn a_delivered_record_is_served_as_its_venue_and_publisher() {
    let harness = Harness::new();
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![body(RECORD)]);

    let Queued::Served(metadata) = harness.fetch(&transport) else {
        panic!("expected a served call");
    };

    assert_eq!(metadata.venue.as_ref().map(Venue::as_str), Some("WWW"));
    assert_eq!(
        metadata.metadata.entries().collect::<Vec<_>>(),
        [("publisher", "ACM")]
    );
    assert_eq!(
        transport.urls(),
        ["https://crossref.test/works/10.1145/371920.372066"]
    );
    assert_eq!(harness.queue.left(), 1);
}

#[test]
fn a_miss_is_served_as_empty_metadata() {
    let harness = Harness::new();
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![status(404)]);

    assert_eq!(
        harness.fetch(&transport),
        Queued::Served(DoiMetadata::default())
    );
}

#[test]
fn a_rejected_request_is_unavailable_after_one_attempt() {
    let harness = Harness::new();
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![status(400)]);

    assert_eq!(
        harness.fetch(&transport),
        Queued::Unavailable(Unavailable::new(Reason::UpstreamError))
    );
    assert_eq!(transport.hits(), 1);
}

#[test]
fn a_withheld_record_is_unavailable_and_reported_naming_the_cap() {
    let harness = Harness::new();
    let withheld = Response::Received(Received {
        oversized: Some(OversizedBody::new(8 * 1024 * 1024)),
        ..Received::status(200)
    });
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![withheld]);

    assert_eq!(
        harness.fetch(&transport),
        Queued::Unavailable(Unavailable::new(Reason::UpstreamError))
    );
    assert_eq!(
        *harness.diagnostics.0.borrow(),
        [
            "research fetch: doi metadata 10.1145/371920.372066: Crossref \
          returned a record that could not be read (it ran past the 8 MiB \
          body cap)"
        ]
    );
}

fn advertising(code: u16, limit: AdvertisedLimit) -> Response {
    Response::Received(Received {
        body: RECORD.to_vec(),
        advertised_limit: Some(limit),
        ..Received::status(code)
    })
}

#[test]
fn a_stricter_advertised_limit_than_the_pool_is_paced_to_is_reported_once() {
    let harness = Harness::new();
    let stricter = AdvertisedLimit::new(4, Duration::from_secs(1), Some(1));
    let transport = ScriptedTransport::immediate(
        &harness.clock,
        vec![advertising(503, stricter), advertising(200, stricter)],
    );

    assert!(matches!(harness.fetch(&transport), Queued::Served(_)));
    assert_eq!(
        *harness.diagnostics.0.borrow(),
        [
            "research fetch: doi metadata: Crossref advertises 4 requests per \
          1s with 1 in flight, more than this pool is paced to allow; expect \
          rate limiting until the plugin's Crossref pacing is updated"
        ]
    );
}

#[test]
fn an_advertised_limit_the_pool_keeps_within_is_not_reported() {
    let harness = Harness::new();
    let transport = ScriptedTransport::immediate(
        &harness.clock,
        vec![advertising(
            200,
            AdvertisedLimit::new(5, Duration::from_secs(1), Some(1)),
        )],
    );

    assert!(matches!(harness.fetch(&transport), Queued::Served(_)));
    assert!(harness.diagnostics.0.borrow().is_empty());
}

#[test]
fn a_5xx_asking_for_longer_than_the_backoff_defers_every_caller() {
    let harness = Harness::new();
    let first_attempt = harness.clock.wall_now();
    let transport = ScriptedTransport::immediate(
        &harness.clock,
        vec![retry_after(503, 20), body(RECORD)],
    );

    assert!(matches!(harness.fetch(&transport), Queued::Served(_)));
    assert_eq!(harness.clock.slept(), [Duration::from_secs(3)]);
    assert_eq!(
        harness.gate.deferrals(),
        [Some(first_attempt + Duration::from_secs(20)), None]
    );
}

#[test]
fn a_5xx_asking_for_less_than_the_backoff_is_shared_and_waited_as_asked() {
    let harness = Harness::new();
    let first_attempt = harness.clock.wall_now();
    let transport = ScriptedTransport::immediate(
        &harness.clock,
        vec![retry_after(503, 1), body(RECORD)],
    );

    assert!(matches!(harness.fetch(&transport), Queued::Served(_)));
    assert_eq!(harness.clock.slept(), [Duration::from_secs(1)]);
    assert_eq!(
        harness.gate.deferrals(),
        [Some(first_attempt + Duration::from_secs(1)), None]
    );
}

#[test]
fn a_5xx_without_a_retry_after_defers_no_other_caller() {
    let harness = Harness::new();
    let transport = ScriptedTransport::immediate(
        &harness.clock,
        vec![status(503), body(RECORD)],
    );

    assert!(matches!(harness.fetch(&transport), Queued::Served(_)));
    assert_eq!(harness.clock.slept(), [Duration::from_secs(3)]);
    assert_eq!(harness.gate.deferrals(), [None, None]);
}

#[test]
fn an_undecodable_record_is_unavailable_and_reported_once() {
    let harness = Harness::new();
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![body(b"<html>")]);

    assert_eq!(
        harness.fetch(&transport),
        Queued::Unavailable(Unavailable::new(Reason::UpstreamError))
    );
    let reported = harness.diagnostics.0.borrow();
    assert_eq!(reported.len(), 1, "{reported:?}");
    assert!(
        reported[0].contains("doi metadata 10.1145/371920.372066"),
        "{reported:?}"
    );
    assert!(reported[0].contains("could not be read"), "{reported:?}");
    assert!(reported[0].contains(UNREADABLE), "{reported:?}");
}

#[test]
fn a_served_record_reports_nothing() {
    let harness = Harness::new();
    let transport =
        ScriptedTransport::immediate(&harness.clock, vec![body(RECORD)]);

    harness.fetch(&transport);

    assert!(harness.diagnostics.0.borrow().is_empty());
}
