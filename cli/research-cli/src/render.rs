//! What a call prints: compact JSON on stdout for records, unavailability
//! and a waiting ticket, and one non-secret stderr line for a call that did
//! not deliver.

use research::sources::classify::FetchError;
use research::sources::crossref::DoiMetadata;
use research::sources::crossref::Venue;
use research::sources::fetch::ArxivAnswer;
use research::sources::fetch::FetchOutcome;
use research::sources::metadata::SourceMetadata;
use research::sources::ports::Cause;
use research::sources::ports::Unavailable;
use research::sources::queue::Binding;
use research::sources::queue::Position;
use research::sources::queue::Provenance;
use research::sources::queue::Ticket;
use research::sources::queue::TicketRejection;
use research::sources::record::Record;
use research::sources::record::VenueSignals;
use research::sources::request::ArxivArgument;
use research::sources::request::ArxivRequest;
use research::sources::request::Doi;
use research::sources::request::DoiArgument;
use research::sources::request::Family;
use research::sources::request::Verb;
use research::sources::service::Service;
use research::sources::serving::Queued;
use research::sources::tie::PageTie;
use serde::ser::SerializeMap;
use serde::Serialize;
use serde::Serializer;

use crate::fetch_command::FetchedDoi;
use crate::fetch_command::FetchedRecords;
use crate::fetch_command::RecordsOutcome;

/// How a call ended, read the same way whichever source it asked; `S` is
/// what a served call answered.
enum Ending<'a, S> {
    Served(S),
    Failed(&'a FetchError),
    Unavailable {
        source: &'static str,
        unavailable: Unavailable,
    },
    Waiting {
        source: &'static str,
        ticket: &'a Ticket,
        position: Position,
    },
    Rejected(String),
}

fn ending(fetched: &FetchedRecords) -> Ending<'_, &[Record]> {
    match &fetched.outcome {
        RecordsOutcome::Direct(FetchOutcome::Records(records)) => {
            Ending::Served(records)
        }
        RecordsOutcome::Direct(FetchOutcome::Failed(error)) => {
            Ending::Failed(error)
        }
        RecordsOutcome::Direct(FetchOutcome::Unavailable(unavailable)) => {
            Ending::Unavailable {
                source: fetched.family.code(),
                unavailable: *unavailable,
            }
        }
        RecordsOutcome::Queued { service, queued } => {
            queued_ending(*service, queued, |answer| match answer {
                ArxivAnswer::Records(records) => {
                    Ending::Served(records.as_slice())
                }
                ArxivAnswer::Failed(error) => Ending::Failed(error),
            })
        }
    }
}

fn doi_ending(fetched: &FetchedDoi) -> Ending<'_, &DoiMetadata> {
    queued_ending(fetched.service, &fetched.outcome, Ending::Served)
}

/// The one reading of every queue state, for any family a service serves.
fn queued_ending<'a, T, S, B: Typed>(
    service: Service,
    queued: &'a Queued<T, B>,
    served: impl FnOnce(&'a T) -> Ending<'a, S>,
) -> Ending<'a, S> {
    match queued {
        Queued::Served(answer) => served(answer),
        Queued::Unavailable(unavailable) => Ending::Unavailable {
            source: service.source(),
            unavailable: *unavailable,
        },
        Queued::Waiting { ticket, position } => Ending::Waiting {
            source: service.source(),
            ticket,
            position: *position,
        },
        Queued::Rejected(rejection) => {
            Ending::Rejected(rejection_line(service.ticket_family(), rejection))
        }
    }
}

/// What a call prints: a usage line that alone ends it, or the upstream's
/// error line and a summary on stderr beside a stdout document. A call with
/// no document fails.
pub struct Printout {
    pub rejection: Option<String>,
    pub failure: Option<String>,
    pub summary: Option<String>,
    pub document: Option<String>,
}

pub fn records(fetched: &FetchedRecords) -> Printout {
    let authenticated =
        (fetched.family == Family::OpenAlex).then_some(fetched.authenticated);
    printout(
        ending(fetched),
        Call::new(fetched.family, fetched.verb, fetched.attempts),
        authenticated,
        |records| {
            serde_json::to_string(&Document::Ok {
                records: records.iter().map(RecordJson::from).collect(),
            })
            .ok()
        },
    )
}

pub fn doi(fetched: &FetchedDoi) -> Printout {
    printout(
        doi_ending(fetched),
        Call::new(Family::Doi, Verb::Metadata, fetched.attempts),
        None,
        |answer| match fetched.tie {
            Some(PageTie::Untied) => serde_json::to_string(&DoiDocument {
                status: "ok",
                metadata: MetadataJson(&SourceMetadata::default()),
                venue: None,
                retracted: None,
                tied: Some(false),
            })
            .ok(),
            tie => serde_json::to_string(&DoiDocument {
                status: "ok",
                metadata: MetadataJson(&answer.metadata),
                venue: answer.venue.as_ref().map(Venue::as_str),
                retracted: answer.retracted.then_some(true),
                tied: tie.map(|_| true),
            })
            .ok(),
        },
    )
}

/// The call a summary names, and how many requests it sent.
#[derive(Clone, Copy)]
struct Call {
    family: Family,
    verb: Verb,
    attempts: usize,
}

impl Call {
    const fn new(family: Family, verb: Verb, attempts: usize) -> Self {
        Self {
            family,
            verb,
            attempts,
        }
    }
}

fn printout<S>(
    ending: Ending<'_, S>,
    call: Call,
    authenticated: Option<bool>,
    served: impl FnOnce(S) -> Option<String>,
) -> Printout {
    let summary = summary_of(call, &ending);
    let (rejection, failure, document) = match ending {
        Ending::Rejected(line) => (Some(line), None, None),
        Ending::Failed(error) => (None, Some(error.to_string()), None),
        Ending::Served(answer) => (None, None, served(answer)),
        unserved => (None, None, unserved_document(&unserved, authenticated)),
    };
    Printout {
        rejection,
        failure,
        summary,
        document,
    }
}

fn unserved_document<S>(
    ending: &Ending<'_, S>,
    authenticated: Option<bool>,
) -> Option<String> {
    let document = match ending {
        Ending::Unavailable {
            source,
            unavailable,
        } => Document::Unavailable {
            source,
            reason: unavailable.reason().code(),
            authenticated,
            cause: unavailable.cause().map(Cause::code),
        },
        Ending::Waiting {
            source,
            ticket,
            position,
        } => Document::Waiting {
            source,
            ticket: ticket.to_string(),
            position: position.get(),
        },
        Ending::Served(_) | Ending::Failed(_) | Ending::Rejected(_) => {
            return None
        }
    };
    serde_json::to_string(&document).ok()
}

#[derive(Serialize)]
struct DoiDocument<'a> {
    status: &'static str,
    metadata: MetadataJson<'a>,
    #[serde(skip_serializing_if = "Option::is_none")]
    venue: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    retracted: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    tied: Option<bool>,
}

pub fn web_document(metadata: &SourceMetadata) -> Option<String> {
    serde_json::to_string(&WebDocument {
        status: "ok",
        metadata: MetadataJson(metadata),
    })
    .ok()
}

#[derive(Serialize)]
struct WebDocument<'a> {
    status: &'static str,
    metadata: MetadataJson<'a>,
}

/// How a family's call and its arguments read in a usage line.
trait Typed: Binding {
    /// The call as its caller typed it after the family.
    fn typed(&self) -> String;

    /// The argument as the profile spells it.
    fn spelled(argument: Self::Argument) -> &'static str;
}

impl Typed for ArxivRequest {
    fn typed(&self) -> String {
        match self {
            Self::Search { query, limit } => {
                format!("search '{}' --limit {}", query.spelled(), limit.get())
            }
            Self::Lookup(id) => format!("lookup {id}"),
        }
    }

    fn spelled(argument: ArxivArgument) -> &'static str {
        match argument {
            ArxivArgument::Verb => "verb",
            ArxivArgument::Query => "query",
            ArxivArgument::Id => "id",
            ArxivArgument::Limit => "--limit",
        }
    }
}

impl Typed for Doi {
    fn typed(&self) -> String {
        format!("metadata {}", self.canonical())
    }

    fn spelled(DoiArgument::Doi: DoiArgument) -> &'static str {
        "doi"
    }
}

fn rejection_line<B: Typed>(
    presented_to: Family,
    rejection: &TicketRejection<B>,
) -> String {
    let family = presented_to.code().to_ascii_uppercase();
    match rejection {
        TicketRejection::Mismatch {
            ticket,
            issued,
            differing,
        } => {
            let differing = differing
                .iter()
                .map(|argument| B::spelled(*argument))
                .collect::<Vec<_>>()
                .join(", ");
            format!(
                "E_{family}_TICKET_MISMATCH: ticket {ticket} was issued for \
                 {} (differing: {differing}); re-present it with that call, \
                 or drop --ticket",
                issued.typed()
            )
        }
        TicketRejection::Foreign { ticket, provenance } => format!(
            "E_{family}_TICKET_MISMATCH: ticket {ticket} was issued {}; drop \
             --ticket and re-run the call",
            issuer(*provenance)
        ),
        TicketRejection::AlreadyLive(ticket) => format!(
            "E_{family}_TICKET_LIVE: ticket {ticket} is already being \
             presented by another call; use that call's output, or \
             re-present it once that call has returned"
        ),
    }
}

fn issuer(provenance: Provenance) -> String {
    match provenance {
        Provenance::IssuedElsewhere(family) => {
            format!("by fetch {}", family.code())
        }
        Provenance::IssuedInOtherPool(pool) => {
            format!("in Crossref's {} pool", pool.name())
        }
        Provenance::IssuedBeforeUpgrade => "before this release".to_owned(),
    }
}

/// The line naming the source, verb and final status of a call that did not
/// deliver records: with its attempts, or for a waiting call its position
/// and the ticket to re-present.
fn summary_of<S>(call: Call, ending: &Ending<'_, S>) -> Option<String> {
    let status = match ending {
        Ending::Served(_) | Ending::Rejected(_) => return None,
        Ending::Waiting {
            ticket, position, ..
        } => {
            return Some(format!(
                "research fetch: {} {} waiting at position {}; re-present \
                 with --ticket {ticket}",
                call.family.code(),
                call.verb.code(),
                position.get(),
            ))
        }
        Ending::Unavailable { unavailable, .. } => {
            format!("unavailable ({})", unavailable.reason().code())
        }
        Ending::Failed(_) => "failed".to_owned(),
    };
    let attempts = match call.attempts {
        1 => "1 attempt".to_owned(),
        count => format!("{count} attempts"),
    };
    Some(format!(
        "research fetch: {} {} {status} after {attempts}",
        call.family.code(),
        call.verb.code(),
    ))
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
enum Document<'a> {
    Ok {
        records: Vec<RecordJson<'a>>,
    },
    Unavailable {
        source: &'static str,
        reason: &'static str,
        #[serde(skip_serializing_if = "Option::is_none")]
        authenticated: Option<bool>,
        #[serde(skip_serializing_if = "Option::is_none")]
        cause: Option<&'static str>,
    },
    Waiting {
        source: &'static str,
        ticket: String,
        position: u32,
    },
}

#[derive(Serialize)]
struct RecordJson<'a> {
    title: Option<&'a str>,
    authors: &'a [String],
    url: &'a str,
    venue: Option<&'a str>,
    venue_signals: SignalsJson<'a>,
    #[serde(rename = "abstract")]
    abstract_excerpt: Option<&'a str>,
    tier: String,
    retracted: bool,
    withdrawn: bool,
    metadata: MetadataJson<'a>,
}

impl<'a> From<&'a Record> for RecordJson<'a> {
    fn from(record: &'a Record) -> Self {
        Self {
            title: record.title(),
            authors: record.authors(),
            url: record.url(),
            venue: record.venue(),
            venue_signals: SignalsJson::from(record.venue_signals()),
            abstract_excerpt: record.abstract_excerpt(),
            tier: record.tier().to_string(),
            retracted: record.retracted(),
            withdrawn: record.withdrawn(),
            metadata: MetadataJson(record.metadata()),
        }
    }
}

/// Serialised entry by entry, because `serde_json` maps sort their keys and
/// the metadata's key order is part of its contract.
struct MetadataJson<'a>(&'a SourceMetadata);

impl Serialize for MetadataJson<'_> {
    fn serialize<S: Serializer>(
        &self,
        serializer: S,
    ) -> Result<S::Ok, S::Error> {
        let mut map = serializer.serialize_map(None)?;
        for (key, value) in self.0.entries() {
            map.serialize_entry(key, value)?;
        }
        map.end()
    }
}

#[derive(Serialize)]
#[serde(untagged)]
enum SignalsJson<'a> {
    OpenAlex {
        source_type: Option<&'a str>,
        version: Option<&'a str>,
        is_core: Option<bool>,
        listed_in: &'a [String],
        #[serde(rename = "type")]
        work_type: &'a str,
        is_retracted: bool,
    },
    Arxiv {
        journal_ref: Option<&'a str>,
        doi: Option<&'a str>,
    },
}

impl<'a> From<&'a VenueSignals> for SignalsJson<'a> {
    fn from(signals: &'a VenueSignals) -> Self {
        match signals {
            VenueSignals::OpenAlex {
                source_type,
                version,
                is_core,
                listed_in,
                work_type,
                is_retracted,
            } => Self::OpenAlex {
                source_type: source_type.as_deref(),
                version: version.as_deref(),
                is_core: *is_core,
                listed_in,
                work_type,
                is_retracted: *is_retracted,
            },
            VenueSignals::Arxiv { journal_ref, doi } => Self::Arxiv {
                journal_ref: journal_ref.as_deref(),
                doi: doi.as_deref(),
            },
        }
    }
}

#[cfg(test)]
#[allow(clippy::expect_used)]
mod tests {
    use research::sources::queue::Provenance;
    use research::sources::queue::Ticket;
    use research::sources::queue::TicketRejection;
    use research::sources::request::ArxivArgument;
    use research::sources::request::ArxivId;
    use research::sources::request::ArxivQuery;
    use research::sources::request::ArxivRequest;
    use research::sources::request::Doi;
    use research::sources::request::DoiArgument;
    use research::sources::request::Family;
    use research::sources::request::Limit;

    use super::rejection_line;
    use super::Typed;

    fn ticket(text: &str) -> Ticket {
        Ticket::parse(text).expect("a well-formed ticket")
    }

    fn search(query: &str, limit: &str) -> ArxivRequest {
        ArxivRequest::Search {
            query: ArxivQuery::parse(query).expect("a query"),
            limit: Limit::parse(limit).expect("a limit"),
        }
    }

    fn lookup(id: &str) -> ArxivRequest {
        ArxivRequest::Lookup(ArxivId::parse(id).expect("an ID"))
    }

    fn mismatch<B: Typed>(
        issued: B,
        differing: Vec<B::Argument>,
    ) -> TicketRejection<B> {
        TicketRejection::Mismatch {
            ticket: ticket("3-aaaaaa"),
            issued,
            differing,
        }
    }

    fn foreign<B: Typed>(provenance: Provenance) -> TicketRejection<B> {
        TicketRejection::Foreign {
            ticket: ticket("7-cccccc"),
            provenance,
        }
    }

    #[test]
    fn a_mismatch_names_the_call_the_ticket_was_issued_for() {
        assert_eq!(
            rejection_line(
                Family::Arxiv,
                &mismatch(
                    search("attention heads", "5"),
                    vec![ArxivArgument::Query, ArxivArgument::Limit]
                )
            ),
            "E_ARXIV_TICKET_MISMATCH: ticket 3-aaaaaa was issued for search \
             'attention heads' --limit 5 (differing: query, --limit); \
             re-present it with that call, or drop --ticket"
        );
        assert_eq!(
            rejection_line(
                Family::Arxiv,
                &mismatch(lookup("2608.21129"), vec![ArxivArgument::Verb])
            ),
            "E_ARXIV_TICKET_MISMATCH: ticket 3-aaaaaa was issued for lookup \
             2608.21129 (differing: verb); re-present it with that call, or \
             drop --ticket"
        );
    }

    #[test]
    fn a_mismatched_doi_call_is_named_by_its_canonical_doi() {
        let issued = Doi::parse("10.48550/arXiv.1706.03762").expect("a DOI");

        assert_eq!(
            rejection_line(
                Family::Doi,
                &mismatch(issued, vec![DoiArgument::Doi])
            ),
            "E_DOI_TICKET_MISMATCH: ticket 3-aaaaaa was issued for metadata \
             10.48550/arxiv.1706.03762 (differing: doi); re-present it with \
             that call, or drop --ticket"
        );
    }

    #[test]
    fn a_foreign_ticket_is_a_mismatch_of_the_family_it_was_presented_to() {
        assert_eq!(
            rejection_line(
                Family::Arxiv,
                &foreign::<ArxivRequest>(Provenance::IssuedElsewhere(
                    Family::Doi
                ))
            ),
            "E_ARXIV_TICKET_MISMATCH: ticket 7-cccccc was issued by fetch \
             doi; drop --ticket and re-run the call"
        );
        assert_eq!(
            rejection_line(
                Family::Doi,
                &foreign::<Doi>(Provenance::IssuedElsewhere(Family::Arxiv))
            ),
            "E_DOI_TICKET_MISMATCH: ticket 7-cccccc was issued by fetch \
             arxiv; drop --ticket and re-run the call"
        );
        assert_eq!(
            rejection_line(
                Family::Arxiv,
                &foreign::<ArxivRequest>(Provenance::IssuedBeforeUpgrade)
            ),
            "E_ARXIV_TICKET_MISMATCH: ticket 7-cccccc was issued before this \
             release; drop --ticket and re-run the call"
        );
    }

    #[test]
    fn a_live_ticket_is_refused_under_the_family_it_was_presented_to() {
        let live = |family| {
            rejection_line(
                family,
                &TicketRejection::<ArxivRequest>::AlreadyLive(ticket(
                    "3-aaaaaa",
                )),
            )
        };

        assert_eq!(
            live(Family::Arxiv),
            "E_ARXIV_TICKET_LIVE: ticket 3-aaaaaa is already being presented \
             by another call; use that call's output, or re-present it once \
             that call has returned"
        );
        assert!(
            live(Family::Doi).starts_with("E_DOI_TICKET_LIVE: ticket 3-aaaaaa")
        );
    }

    #[test]
    fn an_argument_is_named_as_the_profile_spells_it() {
        assert_eq!(
            [
                ArxivArgument::Verb,
                ArxivArgument::Query,
                ArxivArgument::Id,
                ArxivArgument::Limit,
            ]
            .map(ArxivRequest::spelled),
            ["verb", "query", "id", "--limit"]
        );
        assert_eq!(Doi::spelled(DoiArgument::Doi), "doi");
    }
}
