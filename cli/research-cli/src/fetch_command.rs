//! One `research fetch` call: resolve the OpenAlex key when the call needs
//! one, then fetch within the call's deadline.
//!
//! Every read of the environment, the filesystem and the clock goes through
//! the asked source's adapters, so the whole call runs against fakes.

use std::cell::Cell;
use std::rc::Rc;

use config::consent;
use config::consent::Refusal;
use config::credentials::resolve_token;
use config::credentials::CredentialError;
use config::credentials::TokenKeys;
use config::credentials::TokenSource;
use config_adapters::credentials::project_credential_context;
use config_adapters::credentials::CredentialPorts;
use research::sources::classify::Response;
use research::sources::crossref::ContactAddress;
use research::sources::crossref::DoiMetadata;
use research::sources::fetch::fetch_arxiv;
use research::sources::fetch::fetch_doi;
use research::sources::fetch::fetch_openalex;
use research::sources::fetch::ArxivAnswer;
use research::sources::fetch::ArxivFetch;
use research::sources::fetch::ArxivPorts;
use research::sources::fetch::DoiFetch;
use research::sources::fetch::DoiPorts;
use research::sources::fetch::FetchOutcome;
use research::sources::fetch::OpenAlexFetch;
use research::sources::fetch::OpenAlexPorts;
use research::sources::metadata::SourceMetadata;
use research::sources::ports::ArxivDecoder;
use research::sources::ports::Clock;
use research::sources::ports::ConfirmationCache;
use research::sources::ports::ContentionLog;
use research::sources::ports::CrossrefDecoder;
use research::sources::ports::Diagnostics;
use research::sources::ports::OpenAlexDecoder;
use research::sources::ports::PacingGate;
use research::sources::ports::RegistrableDomains;
use research::sources::ports::Transport;
use research::sources::queue::Binding;
use research::sources::queue::ServiceQueue;
use research::sources::queue::Ticket;
use research::sources::request::ApiKey;
use research::sources::request::ArxivRequest;
use research::sources::request::Doi;
use research::sources::request::DoiRequest;
use research::sources::request::Endpoint;
use research::sources::request::Family;
use research::sources::request::KeySource;
use research::sources::request::OpenAlexRequest;
use research::sources::request::UpstreamRequest;
use research::sources::request::Verb;
use research::sources::request::WebRequest;
use research::sources::schedule::Deadline;
use research::sources::service::Service;
use research::sources::serving::Queued;
use research::sources::tie::page_tie;
use research::sources::tie::PageTie;
use research::sources::web::fetch::redirect_hosts;
use research::sources::web::fetch::HopPorts;
use research::sources::web::fetch::WebFailure;
use research::sources::web::page_url::PageUrl;

use crate::context::ProjectContext;
use crate::web_command;
use crate::web_command::WebAdapters;

/// A validated request paired with the adapters of the one source it asks,
/// so no call builds, or reads configuration for, a source it never asks.
pub enum SourceCall {
    OpenAlex(OpenAlexCall, OpenAlexAdapters),
    Arxiv(ArxivCall, ArxivAdapters),
    Web(WebRequest, WebAdapters),
    Doi(DoiCall, DoiAdapters),
}

/// The project is where the OpenAlex key is configured.
pub struct OpenAlexCall {
    pub request: OpenAlexRequest,
    pub project: ProjectContext,
}

pub struct ArxivCall {
    pub request: ArxivRequest,
    pub presented: Option<Ticket>,
}

pub struct DoiCall {
    pub request: DoiRequest,
    pub presented: Option<Ticket>,
    pub contact: Option<ContactAddress>,
    pub page: Option<PageUrl>,
}

pub struct OpenAlexAdapters {
    pub api: Endpoint,
    pub transport: Box<dyn Transport>,
    pub decoder: Box<dyn OpenAlexDecoder>,
    pub gate: Box<dyn PacingGate>,
    pub credentials: CredentialPorts,
}

/// What every queued service's call is paced, queued and logged by, built
/// for one service.
pub struct QueuedAdapters<B: Binding> {
    pub service: Service,
    pub gate: Box<dyn PacingGate>,
    pub queue: Box<dyn ServiceQueue<B>>,
    pub contention: Box<dyn ContentionLog>,
}

pub struct ArxivAdapters {
    pub api: Endpoint,
    pub oai: Endpoint,
    pub transport: Box<dyn Transport>,
    pub decoder: Box<dyn ArxivDecoder>,
    pub confirmations: Box<dyn ConfirmationCache>,
    pub queued: QueuedAdapters<ArxivRequest>,
}

pub struct DoiAdapters {
    pub api: Endpoint,
    pub transport: Box<dyn Transport>,
    pub decoder: Box<dyn CrossrefDecoder>,
    pub diagnostics: Rc<dyn Diagnostics>,
    pub queued: QueuedAdapters<Doi>,
    pub tie: TieAdapters,
}

/// What tying a page to a DOI reads beyond the Crossref record: where the
/// DOI resolves, followed as a page fetch would, and whose domain a host is.
pub struct TieAdapters {
    pub resolver: String,
    pub web: WebAdapters,
    pub domains: Box<dyn RegistrableDomains>,
}

/// What the asked source answered.
#[derive(Debug)]
pub enum Fetched {
    Records(FetchedRecords),
    Page(Result<SourceMetadata, WebFailure>),
    Doi(FetchedDoi),
}

#[derive(Debug)]
pub struct FetchedDoi {
    pub service: Service,
    pub attempts: usize,
    pub outcome: Queued<DoiMetadata, Doi>,
    /// Whether the DOI is tied to the page the call named, once Crossref
    /// served the call.
    pub tie: Option<PageTie>,
}

/// A records call that reached its source, however the source answered.
#[derive(Debug)]
pub struct FetchedRecords {
    pub family: Family,
    pub verb: Verb,
    pub authenticated: bool,
    pub attempts: usize,
    pub outcome: RecordsOutcome,
}

/// An unqueued source's outcome, or the outcome of a call that waited in a
/// service's queue.
#[derive(Debug)]
pub enum RecordsOutcome {
    Direct(FetchOutcome),
    Queued {
        service: Service,
        queued: Queued<ArxivAnswer, ArxivRequest>,
    },
}

/// # Errors
///
/// A [`CredentialError`] when an OpenAlex key was configured but could not be
/// resolved, so the call is refused before any request.
pub fn run(
    clock: &dyn Clock,
    deadline: &Deadline,
    call: &SourceCall,
) -> Result<Fetched, CredentialError> {
    Ok(match call {
        SourceCall::OpenAlex(call, adapters) => {
            let key = resolve_key(clock, adapters, &call.project, deadline)?;
            Fetched::Records(from_openalex(
                clock,
                adapters,
                deadline,
                &call.request,
                key.as_ref(),
            ))
        }
        SourceCall::Arxiv(call, adapters) => {
            Fetched::Records(from_arxiv(clock, adapters, deadline, call))
        }
        SourceCall::Web(request, adapters) => {
            Fetched::Page(web_command::run(request, adapters, clock, deadline))
        }
        SourceCall::Doi(call, adapters) => {
            Fetched::Doi(from_doi(clock, adapters, deadline, call))
        }
    })
}

fn from_doi(
    clock: &dyn Clock,
    adapters: &DoiAdapters,
    deadline: &Deadline,
    call: &DoiCall,
) -> FetchedDoi {
    let transport = Counted::around(adapters.transport.as_ref());
    let outcome = fetch_doi(
        &DoiFetch {
            doi: call.request.doi(),
            presented: call.presented.as_ref(),
            api: &adapters.api,
            contact: call.contact.as_ref(),
        },
        &DoiPorts {
            transport: &transport,
            decoder: adapters.decoder.as_ref(),
            clock,
            gate: adapters.queued.gate.as_ref(),
            queue: adapters.queued.queue.as_ref(),
            contention: adapters.queued.contention.as_ref(),
            diagnostics: adapters.diagnostics.as_ref(),
        },
        deadline,
    );
    let tie = match (&call.page, &outcome) {
        (Some(page), Queued::Served(metadata)) => Some(page_tie(
            &page.host().to_string(),
            &metadata.content_domains,
            || {
                resolved_hosts(
                    clock,
                    &adapters.tie,
                    deadline,
                    call.request.doi(),
                )
            },
            adapters.tie.domains.as_ref(),
        )),
        _ => None,
    };
    FetchedDoi {
        service: adapters.queued.service,
        attempts: transport.sent.get(),
        outcome,
        tie,
    }
}

fn resolved_hosts(
    clock: &dyn Clock,
    tie: &TieAdapters,
    deadline: &Deadline,
    doi: &Doi,
) -> Vec<String> {
    doi.at_resolver(&tie.resolver)
        .map(|url| {
            redirect_hosts(
                &url,
                deadline,
                &HopPorts {
                    resolver: tie.web.resolver.as_ref(),
                    transport: tie.web.transport.as_ref(),
                    clock,
                },
            )
            .iter()
            .map(ToString::to_string)
            .collect()
        })
        .unwrap_or_default()
}

fn from_openalex(
    clock: &dyn Clock,
    adapters: &OpenAlexAdapters,
    deadline: &Deadline,
    request: &OpenAlexRequest,
    key: Option<&ApiKey>,
) -> FetchedRecords {
    let transport = Counted::around(adapters.transport.as_ref());
    let outcome = fetch_openalex(
        &OpenAlexFetch {
            request,
            api: &adapters.api,
            key,
        },
        &OpenAlexPorts {
            transport: &transport,
            decoder: adapters.decoder.as_ref(),
            clock,
            gate: adapters.gate.as_ref(),
        },
        deadline,
    );
    FetchedRecords {
        family: Family::OpenAlex,
        verb: request.verb(),
        authenticated: key.is_some(),
        attempts: transport.sent.get(),
        outcome: RecordsOutcome::Direct(outcome),
    }
}

fn from_arxiv(
    clock: &dyn Clock,
    adapters: &ArxivAdapters,
    deadline: &Deadline,
    call: &ArxivCall,
) -> FetchedRecords {
    let transport = Counted::around(adapters.transport.as_ref());
    let outcome = fetch_arxiv(
        &ArxivFetch {
            request: &call.request,
            presented: call.presented.as_ref(),
            api: &adapters.api,
            oai: &adapters.oai,
        },
        &ArxivPorts {
            transport: &transport,
            decoder: adapters.decoder.as_ref(),
            clock,
            gate: adapters.queued.gate.as_ref(),
            confirmations: adapters.confirmations.as_ref(),
            queue: adapters.queued.queue.as_ref(),
            contention: adapters.queued.contention.as_ref(),
        },
        deadline,
    );
    FetchedRecords {
        family: Family::Arxiv,
        verb: call.request.verb(),
        authenticated: false,
        attempts: transport.sent.get(),
        outcome: RecordsOutcome::Queued {
            service: adapters.queued.service,
            queued: outcome,
        },
    }
}

/// The key command runs within whatever the deadline has left, not the
/// trackers' fixed timeout, so a slow helper cannot overrun the call.
fn resolve_key(
    clock: &dyn Clock,
    adapters: &OpenAlexAdapters,
    project: &ProjectContext,
    deadline: &Deadline,
) -> Result<Option<ApiKey>, CredentialError> {
    let context = project_credential_context(
        &project.root,
        &adapters.credentials,
        project.config.as_ref(),
        deadline.remaining(clock.now()),
    );
    let keys = openalex_keys();
    match resolve_token(&context, &keys) {
        Ok(resolved) => {
            if let Some(notice) = &resolved.notice {
                eprintln!("{notice}");
            }
            report_warnings(&resolved.refusals);
            Ok(Some(ApiKey::new(
                resolved.value.expose().to_owned(),
                key_source(&keys, resolved.source),
            )))
        }
        Err(CredentialError::NoToken { .. }) => Ok(None),
        Err(error) => {
            report_warnings(error.warnings());
            Err(error)
        }
    }
}

fn report_warnings(warnings: &[Refusal]) {
    for warning in consent::reportable(warnings) {
        eprintln!("warning: {warning}");
    }
}

#[allow(clippy::expect_used)]
fn openalex_keys() -> TokenKeys {
    TokenKeys::declared("openalex.api_key", "openalex.api_key_cmd")
        .expect("OpenAlex's key and key command are declared")
}

fn key_source(keys: &TokenKeys, source: TokenSource) -> KeySource {
    let first_override =
        |key: &'static config::catalogue::ExtraKey| -> &'static str {
            key.overrides.first().copied().unwrap_or(key.name)
        };
    KeySource::new(match source {
        TokenSource::Env => first_override(keys.plaintext),
        TokenSource::EnvCommand => first_override(keys.command.descriptor()),
        TokenSource::Personal => "openalex.api_key in config.local.md",
        TokenSource::PersonalCommand => {
            "openalex.api_key_cmd in config.local.md"
        }
        TokenSource::Shared => "openalex.api_key in config.md",
    })
}

/// Counts what reaches the wire, for the attempt count a failed or
/// unavailable call reports.
struct Counted<'a> {
    inner: &'a dyn Transport,
    sent: Cell<usize>,
}

impl<'a> Counted<'a> {
    const fn around(inner: &'a dyn Transport) -> Self {
        Self {
            inner,
            sent: Cell::new(0),
        }
    }
}

impl Transport for Counted<'_> {
    fn send(&self, request: &UpstreamRequest) -> Response {
        self.sent.set(self.sent.get() + 1);
        self.inner.send(request)
    }
}

#[cfg(test)]
#[allow(clippy::expect_used, clippy::panic)]
mod tests {
    use std::cell::Cell;
    use std::cell::RefCell;
    use std::net::SocketAddr;
    use std::path::Path;
    use std::path::PathBuf;
    use std::rc::Rc;
    use std::time::Duration;
    use std::time::Instant;
    use std::time::SystemTime;

    use config::consent::CommandFailure;
    use config::consent::CommandPolicy;
    use config::consent::CommandRunner;
    use config::consent::ConfigFileTracking;
    use config::consent::Refusal;
    use config::consent::Rejection;
    use config::consent::Runner;
    use config::consent::Tracking;
    use config::credentials::CredentialError;
    use config::credentials::Environment;
    use config::ConfigError;
    use config::Key;
    use config::Level;
    use config::Resolved;
    use config::Scalar;
    use config::Value;
    use config_adapters::credentials::CredentialPorts;
    use config_adapters::FileConfigStore;
    use network::Host;
    use research::sources::classify::Reason;
    use research::sources::classify::Received;
    use research::sources::classify::Response;
    use research::sources::fetch::ArxivAnswer;
    use research::sources::fetch::FetchOutcome;
    use research::sources::pacing::Pacing;
    use research::sources::ports::Attempted;
    use research::sources::ports::Clock;
    use research::sources::ports::ConfirmationCache;
    use research::sources::ports::Contention;
    use research::sources::ports::ContentionLog;
    use research::sources::ports::PacingGate;
    use research::sources::ports::ServingTurn;
    use research::sources::ports::Transport;
    use research::sources::ports::Unavailable;
    use research::sources::ports::WaitTooLong;
    use research::sources::queue::Binding;
    use research::sources::queue::Joining;
    use research::sources::queue::Place;
    use research::sources::queue::Position;
    use research::sources::queue::ServiceQueue;
    use research::sources::queue::Ticket;
    use research::sources::request::ArxivId;
    use research::sources::request::Endpoint;
    use research::sources::request::FetchRequest;
    use research::sources::request::UpstreamRequest;
    use research::sources::schedule::Deadline;
    use research::sources::service::Service;
    use research::sources::serving::Queued;
    use research::sources::web::fetch::HostResolver;
    use research::sources::web::fetch::PageRequest;
    use research::sources::web::fetch::PageResponse;
    use research::sources::web::fetch::PageTransport;
    use research::sources::web::fetch::ResolveFailure;
    use research::sources::web::fetch::WebFailure;
    use research_adapters::arxiv_xml::XmlArxivDecoder;
    use research_adapters::openalex_json::JsonOpenAlexDecoder;
    use research_adapters::pacing::NoPacing;

    use super::run;
    use super::ArxivAdapters;
    use super::ArxivCall;
    use super::Fetched;
    use super::FetchedRecords;
    use super::OpenAlexAdapters;
    use super::OpenAlexCall;
    use super::QueuedAdapters;
    use super::RecordsOutcome;
    use super::SourceCall;
    use crate::context::ProjectContext;
    use crate::web_command::WebAdapters;

    const ROOT: &str = "/project";

    const fn secs(seconds: u64) -> Duration {
        Duration::from_secs(seconds)
    }

    struct VirtualClock {
        origin: Instant,
        elapsed: Cell<Duration>,
        slept: RefCell<Vec<Duration>>,
    }

    impl VirtualClock {
        fn new() -> Rc<Self> {
            Rc::new(Self {
                origin: Instant::now(),
                elapsed: Cell::new(Duration::ZERO),
                slept: RefCell::new(Vec::new()),
            })
        }

        fn advance(&self, by: Duration) {
            self.elapsed.set(self.elapsed.get() + by);
        }
    }

    impl Clock for VirtualClock {
        fn now(&self) -> Instant {
            self.origin + self.elapsed.get()
        }

        fn wall_now(&self) -> SystemTime {
            SystemTime::UNIX_EPOCH + self.elapsed.get()
        }

        fn sleep(&self, duration: Duration) {
            self.slept.borrow_mut().push(duration);
            self.advance(duration);
        }
    }

    struct FixedEnvironment(Vec<(String, String)>);

    impl Environment for FixedEnvironment {
        fn read(&self, name: &str) -> Option<String> {
            self.0
                .iter()
                .find(|(key, _)| key == name)
                .map(|(_, value)| value.clone())
        }
    }

    struct UntrackedPersonalFile;

    impl ConfigFileTracking for UntrackedPersonalFile {
        fn tracking(&self, _path: &Path) -> Tracking {
            Tracking::Untracked
        }
    }

    /// A key command that takes `takes` of virtual time, or times out at
    /// its policy's limit when that is shorter.
    struct SlowKeyCommand {
        clock: Rc<VirtualClock>,
        takes: Duration,
        timeouts: Rc<RefCell<Vec<Duration>>>,
    }

    impl CommandRunner for SlowKeyCommand {
        fn run(
            &self,
            _command: &str,
            policy: &CommandPolicy,
        ) -> Result<String, CommandFailure> {
            self.timeouts.borrow_mut().push(policy.timeout());
            if self.takes > policy.timeout() {
                self.clock.advance(policy.timeout());
                return Err(CommandFailure::TimedOut);
            }
            self.clock.advance(self.takes);
            Ok("command-key".to_owned())
        }
    }

    struct PersonalKeyCommand;

    impl config::ConfigAccess for PersonalKeyCommand {
        fn get(
            &self,
            key: &Key,
            level: Option<Level>,
        ) -> Result<Resolved, ConfigError> {
            let found = level == Some(Level::Personal)
                && key.to_string() == "openalex.api_key_cmd";
            Ok(if found {
                Resolved::Found(Value::Scalar(Scalar::String(
                    "fetch-key".to_owned(),
                )))
            } else {
                Resolved::Absent
            })
        }

        fn set(
            &self,
            _key: &Key,
            _value: &str,
            _level: Level,
        ) -> Result<(), ConfigError> {
            unreachable!("a fetch never writes config")
        }
    }

    /// Answers every request with a `5xx` at once, recording each bearer.
    struct AlwaysUnavailable {
        bearers: Rc<RefCell<Vec<Option<String>>>>,
    }

    impl Transport for AlwaysUnavailable {
        fn send(&self, request: &UpstreamRequest) -> Response {
            self.bearers
                .borrow_mut()
                .push(request.bearer().map(str::to_owned));
            Response::Received(Received::status(503))
        }
    }

    fn arxiv_fixture(name: &str) -> Vec<u8> {
        let path = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../research-adapters/tests/fixtures/arxiv")
            .join(name);
        std::fs::read(&path)
            .unwrap_or_else(|error| panic!("{}: {error}", path.display()))
    }

    /// Answers the query with the recorded withdrawn entry and the
    /// confirmation with its `arXivRaw` record.
    struct RecordedWithdrawal;

    impl Transport for RecordedWithdrawal {
        fn send(&self, request: &UpstreamRequest) -> Response {
            let fixture = if request.url().contains("/oai?") {
                "oai-2608.21129.xml"
            } else {
                "lookup-2608.21129.xml"
            };
            Response::Received(Received {
                body: arxiv_fixture(fixture),
                ..Received::status(200)
            })
        }
    }

    struct CountingGate(Rc<Cell<usize>>);

    impl PacingGate for CountingGate {
        fn pacing(&self) -> Pacing {
            Service::Arxiv.pacing()
        }

        fn try_serve(&self) -> Option<Box<dyn ServingTurn + '_>> {
            self.0.set(self.0.get() + 1);
            Some(Box::new(Unpaced))
        }
    }

    struct Unpaced;

    impl ServingTurn for Unpaced {
        fn paced(
            &self,
            attempt: &mut dyn FnMut() -> Attempted,
            _deadline: &Deadline,
        ) -> Result<(), WaitTooLong> {
            attempt();
            Ok(())
        }
    }

    struct AlwaysFront;

    impl<B: Binding> ServiceQueue<B> for AlwaysFront {
        fn join(
            &self,
            _binding: &B,
            _presented: Option<&Ticket>,
            _deadline: &Deadline,
        ) -> Joining<'_, B> {
            Joining::Queued(Box::new(FrontPlace(
                Ticket::parse("1-000001").expect("a ticket"),
            )))
        }
    }

    struct FrontPlace(Ticket);

    impl Place for FrontPlace {
        fn ticket(&self) -> &Ticket {
            &self.0
        }

        fn is_front(&self) -> bool {
            true
        }

        fn step_aside(
            self: Box<Self>,
            _last_retryable: Option<Reason>,
            _deadline: &Deadline,
        ) -> Position {
            Position::new(1)
        }

        fn leave(self: Box<Self>, _deadline: &Deadline) {}
    }

    struct NoContention;

    impl ContentionLog for NoContention {
        fn record(&self, contention: Contention) {
            panic!("an uncontended call recorded {contention:?}");
        }
    }

    #[derive(Clone, Default)]
    struct RememberingCache(Rc<RefCell<Vec<(ArxivId, bool)>>>);

    impl ConfirmationCache for RememberingCache {
        fn recall(&self, entry: &ArxivId) -> Option<bool> {
            self.0
                .borrow()
                .iter()
                .find(|(known, _)| known == entry)
                .map(|(_, withdrawn)| *withdrawn)
        }

        fn record(&self, entry: &ArxivId, withdrawn: bool) {
            self.0.borrow_mut().push((entry.clone(), withdrawn));
        }
    }

    struct RefusingResolver;

    impl HostResolver for RefusingResolver {
        fn resolve(
            &self,
            _host: &Host,
            _port: u16,
            _within: Duration,
        ) -> Result<Vec<SocketAddr>, ResolveFailure> {
            Err(ResolveFailure::Refused)
        }
    }

    struct NoPage;

    impl PageTransport for NoPage {
        fn get(&self, _request: &PageRequest<'_>) -> PageResponse {
            panic!("a refused host was requested");
        }
    }

    struct Call {
        request: FetchRequest,
        turns_served: Rc<Cell<usize>>,
        confirmations: RememberingCache,
        clock: Rc<VirtualClock>,
        deadline: Deadline,
        environment: Vec<(String, String)>,
        key_command_takes: Duration,
        timeouts: Rc<RefCell<Vec<Duration>>>,
        bearers: Rc<RefCell<Vec<Option<String>>>>,
    }

    impl Call {
        fn new() -> Self {
            let clock = VirtualClock::new();
            let deadline = Deadline::starting(clock.now(), secs(100), secs(30));
            Self {
                request: FetchRequest::parse(
                    "openalex",
                    "search",
                    &["graphs".to_owned()],
                    None,
                )
                .expect("a valid request"),
                turns_served: Rc::default(),
                confirmations: RememberingCache::default(),
                clock,
                deadline,
                environment: Vec::new(),
                key_command_takes: Duration::ZERO,
                timeouts: Rc::default(),
                bearers: Rc::default(),
            }
        }

        fn asking(mut self, family: &str, verb: &str, term: &str) -> Self {
            self.request =
                FetchRequest::parse(family, verb, &[term.to_owned()], None)
                    .expect("a valid request");
            self
        }

        fn arxiv_lookup(self, id: &str) -> Self {
            self.asking("arxiv", "lookup", id)
        }

        fn key_command_taking(mut self, takes: Duration) -> Self {
            self.key_command_takes = takes;
            self
        }

        fn env(mut self, name: &str, value: &str) -> Self {
            self.environment.push((name.to_owned(), value.to_owned()));
            self
        }

        fn fetch(&self) -> Result<Fetched, CredentialError> {
            run(self.clock.as_ref(), &self.deadline, &self.source_call())
        }

        fn run(&self) -> Result<FetchedRecords, CredentialError> {
            self.fetch().map(|fetched| match fetched {
                Fetched::Records(records) => records,
                other => panic!("expected records, got {other:?}"),
            })
        }

        fn source_call(&self) -> SourceCall {
            match self.request.clone() {
                FetchRequest::OpenAlex(request) => SourceCall::OpenAlex(
                    OpenAlexCall {
                        request,
                        project: ProjectContext {
                            root: PathBuf::from(ROOT),
                            config: Box::new(PersonalKeyCommand),
                            templates: Box::new(FileConfigStore::at(
                                PathBuf::from(ROOT),
                            )),
                        },
                    },
                    OpenAlexAdapters {
                        api: Endpoint::openalex(),
                        transport: Box::new(AlwaysUnavailable {
                            bearers: self.bearers.clone(),
                        }),
                        decoder: Box::new(JsonOpenAlexDecoder),
                        gate: Box::new(NoPacing),
                        credentials: CredentialPorts {
                            environment: Box::new(FixedEnvironment(
                                self.environment.clone(),
                            )),
                            runner: Runner::new(Box::new(SlowKeyCommand {
                                clock: self.clock.clone(),
                                takes: self.key_command_takes,
                                timeouts: self.timeouts.clone(),
                            })),
                            tracking: Box::new(UntrackedPersonalFile),
                        },
                    },
                ),
                FetchRequest::Arxiv(request) => SourceCall::Arxiv(
                    ArxivCall {
                        request,
                        presented: None,
                    },
                    ArxivAdapters {
                        api: Endpoint::arxiv_api(),
                        oai: Endpoint::arxiv_oai(),
                        transport: Box::new(RecordedWithdrawal),
                        decoder: Box::new(XmlArxivDecoder),
                        confirmations: Box::new(self.confirmations.clone()),
                        queued: QueuedAdapters {
                            service: Service::Arxiv,
                            gate: Box::new(CountingGate(
                                self.turns_served.clone(),
                            )),
                            queue: Box::new(AlwaysFront),
                            contention: Box::new(NoContention),
                        },
                    },
                ),
                FetchRequest::Web(request) => SourceCall::Web(
                    request,
                    WebAdapters {
                        resolver: Box::new(RefusingResolver),
                        transport: Box::new(NoPage),
                    },
                ),
                FetchRequest::Doi(_) => {
                    unreachable!("the DOI call runs through the binary's tests")
                }
            }
        }

        fn slept(&self) -> Vec<Duration> {
            self.clock.slept.borrow().clone()
        }
    }

    fn unavailable(fetched: &FetchedRecords) -> Unavailable {
        match fetched.outcome {
            RecordsOutcome::Direct(FetchOutcome::Unavailable(unavailable)) => {
                unavailable
            }
            ref other => panic!("expected unavailable, got {other:?}"),
        }
    }

    #[test]
    fn a_slow_key_command_leaves_room_for_only_the_attempts_that_fit() {
        let call = Call::new().key_command_taking(secs(65));

        let fetched = call.run().expect("a fetch");

        assert_eq!(fetched.attempts, 2);
        assert_eq!(call.slept(), [secs(3)]);
        assert_eq!(unavailable(&fetched).reason(), Reason::UpstreamError);
        assert!(fetched.authenticated);
    }

    #[test]
    fn an_attempt_that_would_end_exactly_at_the_deadline_is_admitted() {
        let fetched = Call::new()
            .key_command_taking(secs(70))
            .run()
            .expect("a fetch");

        assert_eq!(fetched.attempts, 1);
    }

    #[test]
    fn a_key_command_that_leaves_no_room_for_an_attempt_is_rate_limited() {
        let fetched = Call::new()
            .key_command_taking(secs(75))
            .run()
            .expect("a fetch");

        assert_eq!(fetched.attempts, 0);
        assert_eq!(unavailable(&fetched).reason(), Reason::RateLimited);
    }

    #[test]
    fn the_key_command_is_bounded_by_the_budget_the_deadline_has_left() {
        let call = Call::new().key_command_taking(secs(500));
        call.clock.advance(secs(12));

        let refusal = call.run().expect_err("a refusal");

        assert!(matches!(
            refusal,
            CredentialError::Consent(Rejection {
                fatal: Refusal::CommandTimedOut { .. },
                ..
            })
        ));
        assert_eq!(*call.timeouts.borrow(), [secs(88)]);
        assert!(call.bearers.borrow().is_empty());
    }

    #[test]
    fn an_environment_key_wins_without_running_the_key_command() {
        let call = Call::new().env("ACCELERATOR_OPENALEX_API_KEY", "env-key");

        call.run().expect("a fetch");

        assert!(call.timeouts.borrow().is_empty());
        assert_eq!(
            call.bearers.borrow().first(),
            Some(&Some("env-key".to_owned()))
        );
    }

    #[test]
    fn an_arxiv_lookup_confirms_its_withdrawal_in_one_turn() {
        let call = Call::new().arxiv_lookup("2608.21129");

        let fetched = call.run().expect("a fetch");

        let RecordsOutcome::Queued {
            queued: Queued::Served(ArxivAnswer::Records(records)),
            ..
        } = &fetched.outcome
        else {
            panic!("expected records, got {:?}", fetched.outcome);
        };
        assert_eq!(records.len(), 1);
        assert!(records[0].withdrawn());
        assert_eq!(fetched.attempts, 2);
        assert_eq!(call.turns_served.get(), 1);
        assert_eq!(
            *call.confirmations.0.borrow(),
            [(ArxivId::parse("2608.21129v2").expect("an ID"), true)]
        );
        assert!(!fetched.authenticated);
        assert!(call.timeouts.borrow().is_empty());
    }

    #[test]
    fn a_web_call_answers_with_its_page_and_resolves_no_key() {
        let call = Call::new().asking("web", "metadata", "http://example.org/");

        let fetched = call.fetch().expect("a fetch");

        assert!(matches!(fetched, Fetched::Page(Err(WebFailure::Refused))));
        assert!(call.timeouts.borrow().is_empty());
    }
}
