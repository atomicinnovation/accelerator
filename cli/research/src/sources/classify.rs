//! What each source's response means: deliver it, retry it, give up on the
//! source for now, or fail the call.

use std::convert::Infallible;
use std::fmt;
use std::time::Duration;

use crate::sources::request::Family;
use crate::sources::request::KeySource;
use crate::sources::request::Verb;

/// One attempt's result as the transport observed it. A connection failure
/// or timeout is an outcome to classify, not an error.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Response {
    Received(Received),
    ConnectionFailed,
    TimedOut,
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Received {
    pub status: u16,
    pub retry_after: Option<Duration>,
    pub rate_limit_remaining: Option<u64>,
    pub rate_limit_credits_required: Option<u64>,
    pub body: Vec<u8>,
    /// Set, with `body` left empty, when the transport would not read a body
    /// past its cap.
    pub oversized: Option<OversizedBody>,
    pub advertised_limit: Option<AdvertisedLimit>,
}

/// The rate a service says it allows, `requests` in every `per`, and how many
/// calls it allows in flight when it says.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct AdvertisedLimit {
    requests: u32,
    per: Duration,
    concurrency: Option<u32>,
}

impl AdvertisedLimit {
    pub const fn new(
        requests: u32,
        per: Duration,
        concurrency: Option<u32>,
    ) -> Self {
        Self {
            requests,
            per,
            concurrency,
        }
    }

    pub const fn requests(&self) -> u32 {
        self.requests
    }

    pub const fn per(&self) -> Duration {
        self.per
    }

    pub const fn concurrency(&self) -> Option<u32> {
        self.concurrency
    }
}

impl fmt::Display for AdvertisedLimit {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{} requests per ", self.requests)?;
        if self.per.subsec_millis() == 0 {
            write!(formatter, "{}s", self.per.as_secs())?;
        } else {
            write!(formatter, "{}ms", self.per.as_millis())?;
        }
        self.concurrency.map_or(Ok(()), |concurrency| {
            write!(formatter, " with {concurrency} in flight")
        })
    }
}

impl Received {
    /// A response with this status and no headers or body.
    pub fn status(status: u16) -> Self {
        Self {
            status,
            ..Self::default()
        }
    }
}

/// A body the transport would not read: it ran past the cap, and a document
/// cut there would not parse.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OversizedBody {
    cap_bytes: usize,
}

impl OversizedBody {
    pub const fn new(cap_bytes: usize) -> Self {
        Self { cap_bytes }
    }
}

impl fmt::Display for OversizedBody {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        const MIB: usize = 1024 * 1024;
        if self.cap_bytes.is_multiple_of(MIB) {
            write!(
                formatter,
                "it ran past the {} MiB body cap",
                self.cap_bytes / MIB
            )
        } else {
            write!(
                formatter,
                "it ran past the {}-byte body cap",
                self.cap_bytes
            )
        }
    }
}

/// Why a source could not answer now. A call ending here still succeeds: the
/// caller records the source as unavailable rather than failing.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reason {
    RateLimited,
    BudgetExhausted,
    UpstreamError,
}

impl Reason {
    pub const fn code(self) -> &'static str {
        match self {
            Self::RateLimited => "rate_limited",
            Self::BudgetExhausted => "budget_exhausted",
            Self::UpstreamError => "upstream_error",
        }
    }

    pub fn from_code(code: &str) -> Option<Self> {
        [
            Self::RateLimited,
            Self::BudgetExhausted,
            Self::UpstreamError,
        ]
        .into_iter()
        .find(|reason| reason.code() == code)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ClientRejection {
    Status(u16),
    Redirect(u16),
    ErrorFeed(String),
}

/// A call that cannot succeed by retrying or waiting.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FetchError {
    KeyRejected(KeySource),
    Unauthenticated,
    ClientError {
        family: Family,
        rejection: ClientRejection,
    },
    UndecodableResponse(Family),
}

impl fmt::Display for FetchError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::KeyRejected(source) => write!(
                formatter,
                "E_OPENALEX_KEY_REJECTED: the OpenAlex API key from {source} \
                 was rejected"
            ),
            Self::Unauthenticated => formatter.write_str(
                "E_OPENALEX_UNAUTHENTICATED: OpenAlex refused a keyless \
                 request — configure openalex.api_key",
            ),
            Self::ClientError {
                family,
                rejection: ClientRejection::Status(status),
            } => write!(
                formatter,
                "E_RESEARCH_CLIENT_ERROR: {family} rejected the request with \
                 HTTP {status}"
            ),
            Self::ClientError {
                family,
                rejection: ClientRejection::Redirect(status),
            } => write!(
                formatter,
                "E_RESEARCH_CLIENT_ERROR: {family} redirected the request \
                 with HTTP {status} to a location that is not followed"
            ),
            Self::ClientError {
                family,
                rejection: ClientRejection::ErrorFeed(message),
            } => write!(
                formatter,
                "E_RESEARCH_CLIENT_ERROR: {family} rejected the request: \
                 {message}"
            ),
            Self::UndecodableResponse(family) => write!(
                formatter,
                "E_RESEARCH_UNDECODABLE: {family} returned a response that \
                 could not be read"
            ),
        }
    }
}

impl std::error::Error for FetchError {}

/// What one response means for its call; `F` is how the call can fail, which
/// a source that never fails a call declares as [`Infallible`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Verdict<F = FetchError> {
    Deliver(Vec<u8>),
    Withheld(OversizedBody),
    Empty,
    Retry {
        reason: Reason,
        retry_after: Option<Duration>,
    },
    Unavailable(Reason),
    Fail(F),
}

impl<F> Verdict<F> {
    pub(crate) const fn is_throttling(&self) -> bool {
        matches!(
            self,
            Self::Retry {
                reason: Reason::RateLimited,
                ..
            }
        )
    }
}

/// `key` is the source of the key the request carried, if any.
pub fn openalex(
    response: Response,
    verb: Verb,
    key: Option<&KeySource>,
) -> Verdict {
    let received = match response {
        Response::Received(received) => received,
        Response::ConnectionFailed | Response::TimedOut => {
            return upstream_error(None)
        }
    };
    match received.status {
        200..=299 => delivered(received),
        404 if verb == Verb::Lookup => Verdict::Empty,
        409 => Verdict::Unavailable(Reason::BudgetExhausted),
        429 if is_budget_exhausted(&received) => {
            Verdict::Unavailable(Reason::BudgetExhausted)
        }
        429 => Verdict::Retry {
            reason: Reason::RateLimited,
            retry_after: received.retry_after,
        },
        401 | 403 => {
            Verdict::Fail(key.map_or(FetchError::Unauthenticated, |source| {
                FetchError::KeyRejected(source.clone())
            }))
        }
        status => shared(Family::OpenAlex, status, received.retry_after),
    }
}

pub fn arxiv(response: Response) -> Verdict {
    let received = match response {
        Response::Received(received) => received,
        Response::ConnectionFailed | Response::TimedOut => {
            return upstream_error(None)
        }
    };
    match received.status {
        200..=299 => delivered(received),
        403 | 406 | 429 => Verdict::Retry {
            reason: Reason::RateLimited,
            retry_after: received.retry_after,
        },
        status => shared(Family::Arxiv, status, received.retry_after),
    }
}

/// Only a 404 or a 429 among Crossref's client errors has a meaning of its
/// own; any other leaves its source unavailable rather than failing the call,
/// as does an unfollowed redirect.
pub fn crossref(response: Response) -> Verdict<Infallible> {
    let received = match response {
        Response::Received(received) => received,
        Response::ConnectionFailed | Response::TimedOut => {
            return upstream_error(None)
        }
    };
    match received.status {
        200..=299 => delivered(received),
        404 => Verdict::Empty,
        429 => Verdict::Retry {
            reason: Reason::RateLimited,
            retry_after: received.retry_after,
        },
        500..=599 => upstream_error(received.retry_after),
        _ => Verdict::Unavailable(Reason::UpstreamError),
    }
}

const fn shared(
    family: Family,
    status: u16,
    retry_after: Option<Duration>,
) -> Verdict {
    match status {
        300..=399 => client_error(family, ClientRejection::Redirect(status)),
        500..=599 => upstream_error(retry_after),
        _ => client_error(family, ClientRejection::Status(status)),
    }
}

/// OpenAlex spends credits per request; a `429` means the day's budget is
/// gone when fewer remain than this request needs.
fn is_budget_exhausted(received: &Received) -> bool {
    received.rate_limit_remaining.is_some_and(|remaining| {
        received
            .rate_limit_credits_required
            .map_or(remaining == 0, |required| remaining < required)
    })
}

fn delivered<F>(received: Received) -> Verdict<F> {
    match received.oversized {
        Some(oversized) => Verdict::Withheld(oversized),
        None => Verdict::Deliver(received.body),
    }
}

const fn upstream_error<F>(retry_after: Option<Duration>) -> Verdict<F> {
    Verdict::Retry {
        reason: Reason::UpstreamError,
        retry_after,
    }
}

const fn client_error(family: Family, rejection: ClientRejection) -> Verdict {
    Verdict::Fail(FetchError::ClientError { family, rejection })
}
