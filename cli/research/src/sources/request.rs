//! What a caller asks a source for, validated before anything is sent, and
//! the upstream request each ask becomes.

use std::fmt;

use crate::sources::crossref::ContactAddress;
use crate::sources::queue::Binding;
use crate::sources::queue::MalformedTicket;
use crate::sources::queue::Ticket;
use crate::sources::web::page_url::PageUrl;
use crate::sources::web::page_url::PageUrlError;

pub const DOI_RESOLVER: &str = "https://doi.org";
pub const USER_AGENT: &str =
    concat!("accelerator-research/", env!("CARGO_PKG_VERSION"));
const ATOM: &str = "application/atom+xml";
const JSON: &str = "application/json";
const OPENALEX_SELECT: &str = "id,doi,display_name,type,authorships,\
                               primary_location,is_retracted,\
                               abstract_inverted_index,publication_date";

/// Why a request was refused before any upstream call.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RequestError {
    UnknownFamily(String),
    UnknownVerb { verb: String, family: Family },
    LimitOutOfRange(String),
    LimitNotApplicable,
    MissingQuery,
    MissingId,
    MissingUrl,
    MissingDoi,
    EmptyQuery,
    MalformedArxivId(String),
    MalformedOpenAlexId(String),
    MalformedDoi(String),
    MalformedUrl(PageUrlError),
    TicketMalformed(Family, String),
    TicketNotQueued,
    PageNotApplicable,
    MalformedPage(PageUrlError),
}

impl fmt::Display for RequestError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::UnknownFamily(family) => write!(
                formatter,
                "E_RESEARCH_USAGE: unknown family '{family}' (expected {})",
                listed(Family::ALL.iter().map(|family| family.code()), "or"),
            ),
            Self::UnknownVerb { verb, family } => write!(
                formatter,
                "E_RESEARCH_USAGE: unknown verb '{verb}' ({} supports {})",
                family.code(),
                listed(family.verbs().iter().map(|verb| verb.code()), "or"),
            ),
            Self::LimitOutOfRange(limit) => write!(
                formatter,
                "E_RESEARCH_USAGE: --limit must be 1–25 (got {limit})"
            ),
            Self::LimitNotApplicable => formatter.write_str(
                "E_RESEARCH_USAGE: --limit applies only to openalex and arxiv \
                 fetches",
            ),
            Self::MissingQuery => {
                formatter.write_str("E_RESEARCH_USAGE: search needs a query")
            }
            Self::MissingId => {
                formatter.write_str("E_RESEARCH_USAGE: lookup needs an ID")
            }
            Self::MissingUrl => formatter
                .write_str("E_RESEARCH_USAGE: metadata needs exactly one URL"),
            Self::MissingDoi => formatter
                .write_str("E_RESEARCH_USAGE: metadata needs exactly one DOI"),
            Self::EmptyQuery => formatter.write_str(
                "E_RESEARCH_USAGE: the query is empty once reserved \
                 characters are removed",
            ),
            Self::MalformedArxivId(id) => write!(
                formatter,
                "E_ARXIV_ID_MALFORMED: expected 2608.21129[vN] or \
                 archive/1234567 (got '{id}')"
            ),
            Self::MalformedOpenAlexId(id) => write!(
                formatter,
                "E_OPENALEX_ID_MALFORMED: expected W123, \
                 https://openalex.org/W123, or a DOI (got '{id}')"
            ),
            Self::MalformedDoi(raw) => write!(
                formatter,
                "E_DOI_MALFORMED: expected a DOI such as \
                 10.1145/371920.372066 or \
                 https://doi.org/10.1145/371920.372066 (got '{raw}')"
            ),
            Self::MalformedUrl(rule) => write!(
                formatter,
                "E_WEB_URL_MALFORMED: the URL is not a fetchable http(s) URL: \
                 {rule}"
            ),
            Self::TicketMalformed(family, ticket) => write!(
                formatter,
                "E_{}_TICKET_MALFORMED: expected a ticket such as 42-9f1c2a \
                 (got '{ticket}')",
                family.code().to_ascii_uppercase()
            ),
            Self::PageNotApplicable => formatter.write_str(
                "E_RESEARCH_USAGE: --page applies only to doi metadata",
            ),
            Self::MalformedPage(rule) => write!(
                formatter,
                "E_DOI_PAGE_MALFORMED: --page is not a fetchable http(s) URL: \
                 {rule}"
            ),
            Self::TicketNotQueued => write!(
                formatter,
                "E_RESEARCH_USAGE: --ticket applies only to {} fetches",
                listed(
                    Family::ALL
                        .iter()
                        .filter(|family| family.is_queued())
                        .map(|family| family.code()),
                    "and",
                ),
            ),
        }
    }
}

impl std::error::Error for RequestError {}

impl RequestError {
    fn unknown_verb(family: Family, verb: &str) -> Self {
        Self::UnknownVerb {
            verb: verb.to_owned(),
            family,
        }
    }
}

fn listed<'a>(
    codes: impl Iterator<Item = &'a str>,
    conjunction: &str,
) -> String {
    let codes = codes.collect::<Vec<_>>();
    match codes.split_last() {
        Some((last, rest)) if !rest.is_empty() => {
            format!("{} {conjunction} {last}", rest.join(", "))
        }
        _ => codes.concat(),
    }
}

/// The ticket a waiting arXiv or DOI call printed, re-presented by its
/// caller.
///
/// # Errors
///
/// [`RequestError::TicketNotQueued`] for a ticket on a family that never
/// queues, or [`RequestError::TicketMalformed`].
pub fn parse_ticket(
    family: Family,
    raw: Option<&str>,
) -> Result<Option<Ticket>, RequestError> {
    let Some(raw) = raw else {
        return Ok(None);
    };
    if !family.is_queued() {
        return Err(RequestError::TicketNotQueued);
    }
    Ticket::parse(raw)
        .map(Some)
        .map_err(|MalformedTicket(raw)| {
            RequestError::TicketMalformed(family, raw)
        })
}

/// The page a DOI call is asked to tie its DOI to.
///
/// # Errors
///
/// [`RequestError::PageNotApplicable`] on any call but a DOI's, or
/// [`RequestError::MalformedPage`].
pub fn parse_page(
    family: Family,
    raw: Option<&str>,
) -> Result<Option<PageUrl>, RequestError> {
    let Some(raw) = raw else {
        return Ok(None);
    };
    if family != Family::Doi {
        return Err(RequestError::PageNotApplicable);
    }
    PageUrl::parse(raw)
        .map(Some)
        .map_err(RequestError::MalformedPage)
}

/// A source the fetcher can reach: a scholarly index, or a public page.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Family {
    OpenAlex,
    Arxiv,
    Web,
    Doi,
}

impl Family {
    pub const ALL: [Self; 4] =
        [Self::OpenAlex, Self::Arxiv, Self::Web, Self::Doi];

    /// # Errors
    ///
    /// [`RequestError::UnknownFamily`] for anything but an exact family code.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        match raw {
            "openalex" => Ok(Self::OpenAlex),
            "arxiv" => Ok(Self::Arxiv),
            "web" => Ok(Self::Web),
            "doi" => Ok(Self::Doi),
            _ => Err(RequestError::UnknownFamily(raw.to_owned())),
        }
    }

    /// The name callers pass and machine-readable output carries.
    pub const fn code(self) -> &'static str {
        match self {
            Self::OpenAlex => "openalex",
            Self::Arxiv => "arxiv",
            Self::Web => "web",
            Self::Doi => "doi",
        }
    }

    /// Whether a call on this family waits in a service's queue, and so
    /// takes `--ticket`: exactly the families some service issues tickets
    /// for.
    pub const fn is_queued(self) -> bool {
        match self {
            Self::Arxiv | Self::Doi => true,
            Self::OpenAlex | Self::Web => false,
        }
    }

    pub const fn verbs(self) -> &'static [Verb] {
        match self {
            Self::OpenAlex | Self::Arxiv => &[Verb::Search, Verb::Lookup],
            Self::Web | Self::Doi => &[Verb::Metadata],
        }
    }
}

impl fmt::Display for Family {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::OpenAlex => "OpenAlex",
            Self::Arxiv => "arXiv",
            Self::Web => "web",
            Self::Doi => "DOI",
        })
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Verb {
    Search,
    Lookup,
    Metadata,
}

impl Verb {
    /// Any verb some family supports, whichever family is asked.
    pub fn parse(raw: &str) -> Option<Self> {
        match raw {
            "search" => Some(Self::Search),
            "lookup" => Some(Self::Lookup),
            "metadata" => Some(Self::Metadata),
            _ => None,
        }
    }

    pub const fn code(self) -> &'static str {
        match self {
            Self::Search => "search",
            Self::Lookup => "lookup",
            Self::Metadata => "metadata",
        }
    }
}

/// How many records a search may return.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Limit(u8);

impl Limit {
    const RANGE: std::ops::RangeInclusive<u8> = 1..=25;

    /// # Errors
    ///
    /// [`RequestError::LimitOutOfRange`] for anything but an integer 1–25.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        raw.parse::<u8>()
            .ok()
            .filter(|limit| Self::RANGE.contains(limit))
            .map(Self)
            .ok_or_else(|| RequestError::LimitOutOfRange(raw.to_owned()))
    }

    pub const fn get(self) -> u8 {
        self.0
    }

    pub fn records(self) -> usize {
        usize::from(self.0)
    }
}

impl Default for Limit {
    fn default() -> Self {
        Self(10)
    }
}

impl TryFrom<u8> for Limit {
    type Error = RequestError;

    fn try_from(limit: u8) -> Result<Self, Self::Error> {
        Self::RANGE
            .contains(&limit)
            .then_some(Self(limit))
            .ok_or_else(|| RequestError::LimitOutOfRange(limit.to_string()))
    }
}

/// An arXiv identifier in either the new (`2608.21129v2`) or old
/// (`hep-th/9901001v2`) scheme.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct ArxivId {
    unversioned: String,
    version: Option<u32>,
}

impl ArxivId {
    /// # Errors
    ///
    /// [`RequestError::MalformedArxivId`] naming the rejected text.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        Self::recognise(raw)
            .ok_or_else(|| RequestError::MalformedArxivId(raw.to_owned()))
    }

    /// Reads the identifier out of a feed entry's `http(s)://arxiv.org/abs/…`
    /// URL.
    pub fn from_abstract_url(url: &str) -> Option<Self> {
        ["https://arxiv.org/abs/", "http://arxiv.org/abs/"]
            .iter()
            .find_map(|prefix| url.strip_prefix(prefix))
            .and_then(Self::recognise)
    }

    pub fn unversioned(&self) -> &str {
        &self.unversioned
    }

    pub const fn version(&self) -> Option<u32> {
        self.version
    }

    pub fn abstract_url(&self) -> String {
        format!("https://arxiv.org/abs/{}", self.unversioned)
    }

    fn recognise(raw: &str) -> Option<Self> {
        let (unversioned, version) = split_version(raw)?;
        (is_new_style(unversioned) || is_old_style(unversioned)).then(|| Self {
            unversioned: unversioned.to_owned(),
            version,
        })
    }
}

impl fmt::Display for ArxivId {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.unversioned)?;
        self.version
            .map_or(Ok(()), |version| write!(formatter, "v{version}"))
    }
}

fn split_version(raw: &str) -> Option<(&str, Option<u32>)> {
    match raw.rsplit_once('v') {
        Some((unversioned, digits))
            if !unversioned.is_empty()
                && unversioned.ends_with(|c: char| c.is_ascii_digit()) =>
        {
            if !all_digits(digits, 1..=usize::MAX) {
                return None;
            }
            Some((unversioned, Some(digits.parse().ok()?)))
        }
        _ => Some((raw, None)),
    }
}

fn is_new_style(candidate: &str) -> bool {
    candidate.split_once('.').is_some_and(|(yymm, number)| {
        all_digits(yymm, 4..=4) && all_digits(number, 4..=5)
    })
}

fn is_old_style(candidate: &str) -> bool {
    let Some((archive, number)) = candidate.split_once('/') else {
        return false;
    };
    let (name, subject_class) = match archive.split_once('.') {
        Some((name, class)) => (name, Some(class)),
        None => (archive, None),
    };
    let name_is_valid = !name.is_empty()
        && name.split('-').all(|part| {
            !part.is_empty() && part.chars().all(|c| c.is_ascii_lowercase())
        });
    let class_is_valid = subject_class.is_none_or(|class| {
        class.len() == 2 && class.chars().all(|c| c.is_ascii_uppercase())
    });
    name_is_valid && class_is_valid && all_digits(number, 7..=7)
}

fn all_digits(text: &str, lengths: std::ops::RangeInclusive<usize>) -> bool {
    lengths.contains(&text.len()) && text.chars().all(|c| c.is_ascii_digit())
}

/// A DOI safe to place in a request path or a citation URL, kept in the case
/// it was declared in.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Doi(String);

/// The one argument of a DOI call a re-presentation can get wrong.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum DoiArgument {
    Doi,
}

/// A DOI call matches its ticket whatever the DOI's letter case or form.
impl Binding for Doi {
    type Argument = DoiArgument;

    fn differing(&self, presented: &Self) -> Vec<DoiArgument> {
        (self.canonical() != presented.canonical())
            .then_some(DoiArgument::Doi)
            .into_iter()
            .collect()
    }
}

impl Doi {
    const MAX_LENGTH: usize = 256;
    const RESOLVER_SCHEMES: [&str; 2] = ["https://", "http://"];
    const RESOLVER_HOSTS: [&str; 2] = ["doi.org/", "dx.doi.org/"];
    const LABEL: &str = "doi:";

    /// Reads a bare DOI, one labelled `doi:`, or a `doi.org` or `dx.doi.org`
    /// resolver URL, whose query and fragment are cut before its path is
    /// percent-decoded. Labels and URL prefixes match whatever their case.
    ///
    /// The DOI must be `10.<4–9 digits>/<suffix>` with no `.` or `..` path
    /// segment, in printable ASCII and at most 256 characters.
    pub fn parse(raw: &str) -> Option<Self> {
        let bare = match resolver_path(raw) {
            Some(path) => percent_decode(
                path.split(['?', '#']).next().unwrap_or_default(),
            )?,
            None => unlabelled(raw).to_owned(),
        };
        Self::validated(bare)
    }

    fn validated(bare: String) -> Option<Self> {
        let (directory, suffix) = bare.split_once('/')?;
        let registrant = directory.strip_prefix("10.")?;
        let well_formed = all_digits(registrant, 4..=9)
            && !suffix.is_empty()
            && bare.len() <= Self::MAX_LENGTH
            && bare.bytes().all(|byte| byte.is_ascii_graphic())
            && !suffix
                .split('/')
                .any(|segment| matches!(segment, "." | ".."));
        well_formed.then_some(Self(bare))
    }

    /// The metadata value form: ASCII letters lowercased, as DOIs compare
    /// case-insensitively.
    pub fn canonical(&self) -> String {
        self.0.to_ascii_lowercase()
    }

    /// Percent-encoded outside the RFC 3986 unreserved set and `/`.
    /// The DOI as a URL at `resolver`, such as `https://doi.org`.
    pub fn at_resolver(&self, resolver: &str) -> Option<PageUrl> {
        PageUrl::parse(&format!(
            "{}/{}",
            resolver.trim_end_matches('/'),
            self.encoded()
        ))
        .ok()
    }

    pub fn encoded(&self) -> String {
        percent_encode(&self.0, |c| is_unreserved(c) || c == '/', "%20")
    }

    pub fn url(&self) -> String {
        format!("https://doi.org/{}", self.encoded())
    }
}

/// A validated OpenAlex work identifier.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct WorkId(String);

impl WorkId {
    fn recognise(raw: &str) -> Option<Self> {
        let digits = raw.strip_prefix('W')?;
        all_digits(digits, 1..=usize::MAX).then(|| Self(raw.to_owned()))
    }

    /// Reads the identifier out of an `https://openalex.org/W…` URL or a bare
    /// `W…` form.
    pub fn from_openalex(raw: &str) -> Option<Self> {
        Self::recognise(
            raw.strip_prefix("https://openalex.org/").unwrap_or(raw),
        )
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }

    pub fn url(&self) -> String {
        format!("https://openalex.org/{}", self.0)
    }
}

/// What an OpenAlex lookup may address: a work, or a DOI OpenAlex resolves.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OpenAlexId {
    Work(WorkId),
    Doi(Doi),
}

impl OpenAlexId {
    /// # Errors
    ///
    /// [`RequestError::MalformedOpenAlexId`] naming the rejected text.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        let names_a_work =
            raw.starts_with('W') || raw.starts_with("https://openalex.org/");
        let recognised = if names_a_work {
            WorkId::from_openalex(raw).map(Self::Work)
        } else {
            Doi::parse(raw).map(Self::Doi)
        };
        recognised
            .ok_or_else(|| RequestError::MalformedOpenAlexId(raw.to_owned()))
    }
}

/// Free text an OpenAlex `title_and_abstract.search` filter can carry: the
/// filter syntax's own `,`, `|`, `!` and `:` become spaces.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OpenAlexQuery(String);

impl OpenAlexQuery {
    /// # Errors
    ///
    /// [`RequestError::EmptyQuery`] when nothing but filter syntax remains.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        let words = raw
            .split(|c: char| {
                c.is_whitespace() || matches!(c, ',' | '|' | '!' | ':')
            })
            .filter(|word| !word.is_empty())
            .collect::<Vec<_>>();
        if words.is_empty() {
            return Err(RequestError::EmptyQuery);
        }
        Ok(Self(words.join(" ")))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

/// Free text translated into arXiv's query language, kept beside the text as
/// the caller spelled it.
///
/// The translation is one `all:` clause per word, joined by `AND`, with
/// grouping, quoting and operator words dropped so the result always parses.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ArxivQuery {
    spelled: String,
    translated: String,
}

impl ArxivQuery {
    const OPERATORS: [&str; 3] = ["AND", "OR", "ANDNOT"];

    /// # Errors
    ///
    /// [`RequestError::EmptyQuery`] when no searchable word remains.
    pub fn parse(raw: &str) -> Result<Self, RequestError> {
        let clauses = raw
            .split(|c: char| {
                c.is_whitespace() || matches!(c, '(' | ')' | '"' | '\'')
            })
            .filter(|word| !word.is_empty() && !Self::OPERATORS.contains(word))
            .map(|word| format!("all:{word}"))
            .collect::<Vec<_>>();
        if clauses.is_empty() {
            return Err(RequestError::EmptyQuery);
        }
        Ok(Self {
            spelled: raw.to_owned(),
            translated: clauses.join(" AND "),
        })
    }

    pub fn as_str(&self) -> &str {
        &self.translated
    }

    pub fn spelled(&self) -> &str {
        &self.spelled
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OpenAlexRequest {
    Search { query: OpenAlexQuery, limit: Limit },
    Lookup(OpenAlexId),
}

impl OpenAlexRequest {
    pub const fn verb(&self) -> Verb {
        match self {
            Self::Search { .. } => Verb::Search,
            Self::Lookup(_) => Verb::Lookup,
        }
    }

    pub const fn limit(&self) -> Limit {
        match self {
            Self::Search { limit, .. } => *limit,
            Self::Lookup(_) => Limit(1),
        }
    }

    pub fn upstream(
        &self,
        api: &Endpoint,
        key: Option<&ApiKey>,
    ) -> UpstreamRequest {
        let url = match self {
            Self::Search { query, limit } => Query::at(api, "/works")
                .encoded(
                    "filter",
                    &format!("title_and_abstract.search:{}", query.as_str()),
                )
                .encoded("per_page", &limit.get().to_string())
                .fixed("select", OPENALEX_SELECT),
            Self::Lookup(OpenAlexId::Work(work)) => {
                Query::at(api, &format!("/works/{}", work.as_str()))
                    .fixed("select", OPENALEX_SELECT)
            }
            Self::Lookup(OpenAlexId::Doi(doi)) => {
                Query::at(api, &format!("/works/doi:{}", doi.encoded()))
                    .fixed("select", OPENALEX_SELECT)
            }
        };
        UpstreamRequest {
            url: url.finish(),
            headers: vec![("User-Agent", USER_AGENT.to_owned())],
            bearer: key.map(|key| key.secret.clone()),
        }
    }
}

/// An argument of an arXiv call a re-presentation can get wrong.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ArxivArgument {
    Verb,
    Query,
    Id,
    Limit,
}

/// A differing verb is reported alone: the other arguments of a search and a
/// lookup are not comparable.
impl Binding for ArxivRequest {
    type Argument = ArxivArgument;

    fn differing(&self, presented: &Self) -> Vec<ArxivArgument> {
        match (self, presented) {
            (
                Self::Search { query, limit },
                Self::Search {
                    query: presented_query,
                    limit: presented_limit,
                },
            ) => [
                (query != presented_query).then_some(ArxivArgument::Query),
                (limit != presented_limit).then_some(ArxivArgument::Limit),
            ]
            .into_iter()
            .flatten()
            .collect(),
            (Self::Lookup(id), Self::Lookup(presented_id)) => (id
                != presented_id)
                .then_some(ArxivArgument::Id)
                .into_iter()
                .collect(),
            _ => vec![ArxivArgument::Verb],
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ArxivRequest {
    Search { query: ArxivQuery, limit: Limit },
    Lookup(ArxivId),
}

impl ArxivRequest {
    pub const fn verb(&self) -> Verb {
        match self {
            Self::Search { .. } => Verb::Search,
            Self::Lookup(_) => Verb::Lookup,
        }
    }

    pub const fn limit(&self) -> Limit {
        match self {
            Self::Search { limit, .. } => *limit,
            Self::Lookup(_) => Limit(1),
        }
    }

    pub fn upstream(&self, api: &Endpoint) -> UpstreamRequest {
        let url = match self {
            Self::Search { query, limit } => Query::at(api, "/api/query")
                .encoded("search_query", query.as_str())
                .encoded("max_results", &limit.get().to_string())
                .fixed("sortBy", "relevance"),
            Self::Lookup(id) => Query::at(api, "/api/query")
                .encoded("id_list", id.unversioned()),
        };
        UpstreamRequest::arxiv(url)
    }
}

/// A validated request for one family, as a caller spells it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FetchRequest {
    OpenAlex(OpenAlexRequest),
    Arxiv(ArxivRequest),
    Web(WebRequest),
    Doi(DoiRequest),
}

impl FetchRequest {
    /// Validates every argument before any request, handing the verb and
    /// its arguments to the family named.
    ///
    /// # Errors
    ///
    /// A [`RequestError`] naming the first argument found invalid.
    pub fn parse(
        family: &str,
        verb: &str,
        terms: &[String],
        limit: Option<&str>,
    ) -> Result<Self, RequestError> {
        Ok(match Family::parse(family)? {
            Family::OpenAlex => {
                Self::OpenAlex(OpenAlexRequest::parse(verb, terms, limit)?)
            }
            Family::Arxiv => {
                Self::Arxiv(ArxivRequest::parse(verb, terms, limit)?)
            }
            Family::Web => Self::Web(WebRequest::parse(verb, terms, limit)?),
            Family::Doi => Self::Doi(DoiRequest::parse(verb, terms, limit)?),
        })
    }

    pub const fn family(&self) -> Family {
        match self {
            Self::OpenAlex(_) => Family::OpenAlex,
            Self::Arxiv(_) => Family::Arxiv,
            Self::Web(_) => Family::Web,
            Self::Doi(_) => Family::Doi,
        }
    }

    pub const fn verb(&self) -> Verb {
        match self {
            Self::OpenAlex(request) => request.verb(),
            Self::Arxiv(request) => request.verb(),
            Self::Web(WebRequest::Metadata(_)) | Self::Doi(_) => Verb::Metadata,
        }
    }
}

/// The text a scholarly verb reads: a search's query or a lookup's ID, with
/// its words joined by single spaces.
fn scholarly_text(
    terms: &[String],
    limit: Option<&str>,
    missing: RequestError,
) -> Result<(String, Limit), RequestError> {
    let limit = limit.map_or_else(|| Ok(Limit::default()), Limit::parse)?;
    if terms.is_empty() {
        return Err(missing);
    }
    Ok((terms.join(" "), limit))
}

impl OpenAlexRequest {
    /// # Errors
    ///
    /// A [`RequestError`] naming the first argument found invalid.
    pub fn parse(
        verb: &str,
        terms: &[String],
        limit: Option<&str>,
    ) -> Result<Self, RequestError> {
        match Verb::parse(verb) {
            Some(Verb::Search) => {
                let (text, limit) =
                    scholarly_text(terms, limit, RequestError::MissingQuery)?;
                Ok(Self::Search {
                    query: OpenAlexQuery::parse(&text)?,
                    limit,
                })
            }
            Some(Verb::Lookup) => {
                let (text, _) =
                    scholarly_text(terms, limit, RequestError::MissingId)?;
                Ok(Self::Lookup(OpenAlexId::parse(&text)?))
            }
            Some(Verb::Metadata) | None => {
                Err(RequestError::unknown_verb(Family::OpenAlex, verb))
            }
        }
    }
}

impl ArxivRequest {
    /// # Errors
    ///
    /// A [`RequestError`] naming the first argument found invalid.
    pub fn parse(
        verb: &str,
        terms: &[String],
        limit: Option<&str>,
    ) -> Result<Self, RequestError> {
        match Verb::parse(verb) {
            Some(Verb::Search) => {
                let (text, limit) =
                    scholarly_text(terms, limit, RequestError::MissingQuery)?;
                Ok(Self::Search {
                    query: ArxivQuery::parse(&text)?,
                    limit,
                })
            }
            Some(Verb::Lookup) => {
                let (text, _) =
                    scholarly_text(terms, limit, RequestError::MissingId)?;
                Ok(Self::Lookup(ArxivId::parse(&text)?))
            }
            Some(Verb::Metadata) | None => {
                Err(RequestError::unknown_verb(Family::Arxiv, verb))
            }
        }
    }
}

/// A request for what a public page declares about itself.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum WebRequest {
    Metadata(PageUrl),
}

impl WebRequest {
    /// # Errors
    ///
    /// A [`RequestError`] naming the first argument found invalid.
    pub fn parse(
        verb: &str,
        terms: &[String],
        limit: Option<&str>,
    ) -> Result<Self, RequestError> {
        if Verb::parse(verb) != Some(Verb::Metadata) {
            return Err(RequestError::unknown_verb(Family::Web, verb));
        }
        if limit.is_some() {
            return Err(RequestError::LimitNotApplicable);
        }
        let [url] = terms else {
            return Err(RequestError::MissingUrl);
        };
        PageUrl::parse(url)
            .map(Self::Metadata)
            .map_err(RequestError::MalformedUrl)
    }
}

/// A request for what Crossref holds about one DOI.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DoiRequest(Doi);

impl DoiRequest {
    /// # Errors
    ///
    /// A [`RequestError`] naming the first argument found invalid.
    pub fn parse(
        verb: &str,
        terms: &[String],
        limit: Option<&str>,
    ) -> Result<Self, RequestError> {
        if Verb::parse(verb) != Some(Verb::Metadata) {
            return Err(RequestError::unknown_verb(Family::Doi, verb));
        }
        if limit.is_some() {
            return Err(RequestError::LimitNotApplicable);
        }
        let [doi] = terms else {
            return Err(RequestError::MissingDoi);
        };
        Doi::parse(doi)
            .map(Self)
            .ok_or_else(|| RequestError::MalformedDoi(doi.to_owned()))
    }

    pub const fn doi(&self) -> &Doi {
        &self.0
    }
}

/// The name of the credential rung that supplied a key, reported when the
/// key is rejected.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct KeySource(String);

impl KeySource {
    pub fn new(name: impl Into<String>) -> Self {
        Self(name.into())
    }
}

impl fmt::Display for KeySource {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(&self.0)
    }
}

/// An OpenAlex API key and where it came from.
#[derive(Clone)]
pub struct ApiKey {
    secret: String,
    source: KeySource,
}

impl ApiKey {
    pub const fn new(secret: String, source: KeySource) -> Self {
        Self { secret, source }
    }

    pub const fn source(&self) -> &KeySource {
        &self.source
    }
}

impl fmt::Debug for ApiKey {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ApiKey")
            .field("secret", &"<hidden>")
            .field("source", &self.source)
            .finish()
    }
}

/// The base URL of an upstream API, without a trailing slash.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Endpoint(String);

impl Endpoint {
    pub fn new(base: &str) -> Self {
        Self(base.trim_end_matches('/').to_owned())
    }

    pub fn openalex() -> Self {
        Self::new("https://api.openalex.org")
    }

    pub fn arxiv_api() -> Self {
        Self::new("https://export.arxiv.org")
    }

    pub fn arxiv_oai() -> Self {
        Self::new("https://oaipmh.arxiv.org")
    }

    pub fn crossref_api() -> Self {
        Self::new("https://api.crossref.org")
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

/// Everything a transport needs to send one `GET`, so it holds no
/// per-family knowledge.
#[derive(Clone, PartialEq, Eq)]
pub struct UpstreamRequest {
    url: String,
    headers: Vec<(&'static str, String)>,
    bearer: Option<String>,
}

impl UpstreamRequest {
    /// The OAI-PMH `arXivRaw` record that shows whether an entry's latest
    /// version was withdrawn.
    pub fn withdrawal_confirmation(oai: &Endpoint, id: &ArxivId) -> Self {
        Self::arxiv(
            Query::at(oai, "/oai")
                .fixed("verb", "GetRecord")
                .encoded(
                    "identifier",
                    &format!("oai:arXiv.org:{}", id.unversioned()),
                )
                .fixed("metadataPrefix", "arXivRaw"),
        )
    }

    pub fn crossref_work(
        api: &Endpoint,
        doi: &Doi,
        contact: Option<&ContactAddress>,
    ) -> Self {
        let user_agent = contact.map_or_else(
            || USER_AGENT.to_owned(),
            |address| format!("{USER_AGENT} (mailto:{})", address.as_str()),
        );
        Self {
            url: Query::at(api, &format!("/works/{}", doi.encoded())).finish(),
            headers: vec![
                ("User-Agent", user_agent),
                ("Accept", JSON.to_owned()),
            ],
            bearer: None,
        }
    }

    fn arxiv(url: Query) -> Self {
        Self {
            url: url.finish(),
            headers: vec![
                ("User-Agent", USER_AGENT.to_owned()),
                ("Accept", ATOM.to_owned()),
            ],
            bearer: None,
        }
    }

    pub fn url(&self) -> &str {
        &self.url
    }

    pub fn headers(&self) -> &[(&'static str, String)] {
        &self.headers
    }

    /// The token for an `Authorization: Bearer` header, if the request is
    /// keyed.
    pub fn bearer(&self) -> Option<&str> {
        self.bearer.as_deref()
    }
}

impl fmt::Debug for UpstreamRequest {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("UpstreamRequest")
            .field("url", &self.url)
            .field("headers", &self.headers)
            .field("bearer", &self.bearer.as_ref().map(|_| "<hidden>"))
            .finish()
    }
}

/// A URL whose query values can only be added through the encoder, except
/// for compile-time constants.
struct Query {
    url: String,
    separator: char,
}

impl Query {
    fn at(endpoint: &Endpoint, path: &str) -> Self {
        Self {
            url: format!("{}{path}", endpoint.as_str()),
            separator: '?',
        }
    }

    fn encoded(self, name: &'static str, value: &str) -> Self {
        let encoded = percent_encode(
            value,
            |c| is_unreserved(c) || matches!(c, ':' | '/'),
            "+",
        );
        self.append(name, &encoded)
    }

    fn fixed(self, name: &'static str, value: &'static str) -> Self {
        self.append(name, value)
    }

    fn append(mut self, name: &str, value: &str) -> Self {
        self.url.push(self.separator);
        self.url.push_str(name);
        self.url.push('=');
        self.url.push_str(value);
        self.separator = '&';
        self
    }

    fn finish(self) -> String {
        self.url
    }
}

fn resolver_path(raw: &str) -> Option<&str> {
    Doi::RESOLVER_SCHEMES.iter().find_map(|scheme| {
        let after_scheme = strip_prefix_ignoring_case(raw, scheme)?;
        Doi::RESOLVER_HOSTS
            .iter()
            .find_map(|host| strip_prefix_ignoring_case(after_scheme, host))
    })
}

fn unlabelled(raw: &str) -> &str {
    strip_prefix_ignoring_case(raw, Doi::LABEL)
        .map_or(raw, |rest| rest.strip_prefix(' ').unwrap_or(rest))
}

fn strip_prefix_ignoring_case<'a>(
    text: &'a str,
    prefix: &str,
) -> Option<&'a str> {
    let head = text.get(..prefix.len())?;
    head.eq_ignore_ascii_case(prefix)
        .then(|| &text[prefix.len()..])
}

/// `None` for a malformed escape or for bytes that decode to invalid UTF-8.
fn percent_decode(text: &str) -> Option<String> {
    let mut bytes = text.bytes();
    let mut decoded = Vec::with_capacity(text.len());
    while let Some(byte) = bytes.next() {
        if byte == b'%' {
            let high = hex_value(bytes.next()?)?;
            let low = hex_value(bytes.next()?)?;
            decoded.push(high << 4 | low);
        } else {
            decoded.push(byte);
        }
    }
    String::from_utf8(decoded).ok()
}

const fn hex_value(digit: u8) -> Option<u8> {
    match digit {
        b'0'..=b'9' => Some(digit - b'0'),
        b'a'..=b'f' => Some(digit - b'a' + 10),
        b'A'..=b'F' => Some(digit - b'A' + 10),
        _ => None,
    }
}

const HEX: &[u8; 16] = b"0123456789ABCDEF";

const fn is_unreserved(c: char) -> bool {
    c.is_ascii_alphanumeric() || matches!(c, '-' | '.' | '_' | '~')
}

fn percent_encode(
    text: &str,
    keep: impl Fn(char) -> bool,
    space: &str,
) -> String {
    let mut encoded = String::with_capacity(text.len());
    for c in text.chars() {
        if keep(c) {
            encoded.push(c);
        } else if c == ' ' {
            encoded.push_str(space);
        } else {
            let mut bytes = [0; 4];
            for byte in c.encode_utf8(&mut bytes).bytes() {
                encoded.push('%');
                encoded.push(char::from(HEX[usize::from(byte >> 4)]));
                encoded.push(char::from(HEX[usize::from(byte & 0x0F)]));
            }
        }
    }
    encoded
}
