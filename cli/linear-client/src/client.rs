//! `impl RemoteTracker for LinearClient`.
//!
//! No conversion layer: Linear is Markdown-native. A body is sent escaped for
//! Linear's parser and read back as stored.

use std::borrow::Cow;
use std::collections::BTreeSet;
use std::path::Path;
use std::sync::Arc;

use config::consent::Notice;
use config::consent::Refusal;
use config::credentials::CredentialContext;
use remote_projection::Integration;
use remote_projection::Op;
use serde_json::json;
use serde_json::Value;
use tracker::BodyDialect;
use tracker::Ceiling;
use tracker::Completeness;
use tracker::CreatePreview;
use tracker::Discovery;
use tracker::EntityScope;
use tracker::ExternalId;
use tracker::FetchOutcome;
use tracker::FieldResolution;
use tracker::Located;
use tracker::RemoteIssue;
use tracker::RemoteTimestamp;
use tracker::RemoteTracker;
use tracker::ScopeError;
use tracker::SearchScope;
use tracker::TrackerError;
use tracker::Unrenderable;
use tracker::Unstorable;
use tracker::ValidationOutcome;
use tracker::VisibleEntity;
use tracker_support::port_body;
use tracker_support::ClockJitter;
use tracker_support::SystemSleeper;
use tracker_support::TransportConfig;

use crate::auth::check_identifier;
use crate::auth::resolve_credentials;
use crate::auth::Credentials;
use crate::body_dialect::LinearBodyDialect;
use crate::catalogue::Catalogue;
use crate::catalogue::CatalogueSection;
use crate::catalogue::LiveCatalogueData;
use crate::catalogue::SectionSet;
use crate::classify::carries_errors;
use crate::classify::classify;
use crate::classify::classify_errors;
use crate::classify::Operation;
use crate::classify::Outcome;
use crate::description::Description;
use crate::discovery::TeamEntryFetch as _;
use crate::error::ClientError;
use crate::failure::LinearFailure;
use crate::filter::complete_for_teams;
use crate::filter::compose;
use crate::filter::preflight;
use crate::filter::ConfiguredSearch;
use crate::filter::LowerableSearch;
use crate::filter::UnresolvedFilters;
use crate::filter::ValidatedSearch;
use crate::filter::FETCH_PAGE_SIZE;
use crate::healing::CatalogueBackfill;
use crate::healing::NoBackfill;
use crate::resolution::ResolverSet;
use crate::resolution::TeamRef;
use crate::surface::interpret as interpret_surface;
use crate::surface::SurfaceError;
use crate::transport::Deadline;
use crate::transport::Received;
use crate::transport::Transport;
use crate::transport::Url;
use crate::transport::ENDPOINT;
use crate::update::UpdateFields;
use crate::upload::UploadTransport;

const SHOW: &str = "query($id: String!) {
    issue(id: $id) {
      id identifier title updatedAt
      description
    }
  }";

/// The read-side show projection the `show` subcommand renders. The port `show`
/// projects to a stamp and a Markdown body; this keeps the state, assignee and
/// comments the detailed `show` renders, over a query distinct from the port's.
const SHOW_DETAILED: &str = "query($id: String!) {
    issue(id: $id) {
      id identifier title updatedAt
      state { name }
      assignee { name }
      description
      comments { nodes { body } }
    }
  }";

const CREATE: &str = "mutation($input: IssueCreateInput!) {
    issueCreate(input: $input) { success issue { id identifier } }
  }";

const SEARCH: &str =
    "query($cursor: String, $filter: IssueFilter, $first: Int) {
    issues(first: $first, after: $cursor, filter: $filter) {
      nodes { id identifier title updatedAt }
      pageInfo { hasNextPage endCursor }
    }
  }";

/// The read-side search projection the `search` subcommand renders. Distinct
/// from `SEARCH` — which the sync engine's bulk read (`fetch_all`/`fetch_page`)
/// spends its complexity budget on — so widening the projection never changes
/// the port read's request shape. It selects the state and assignee names the
/// search surface renders and keeps the title, which the stamps-only port
/// `search` discards.
const SEARCH_PROJECTION: &str =
    "query($cursor: String, $filter: IssueFilter, $first: Int) {
    issues(first: $first, after: $cursor, filter: $filter) {
      nodes {
        id identifier title updatedAt
        state { name }
        assignee { name }
      }
      pageInfo { hasNextPage endCursor }
    }
  }";

/// One page of the bulk read: the issues it accounted for, and the cursor to
/// the next page when there is one.
type Page = (Vec<(String, RemoteTimestamp)>, Option<String>);

/// The accumulated result of a detailed search.
///
/// The raw projection nodes in arrival order, and whether the retrieval saw
/// everything — [`Completeness::CapHit`] on a page-cap hit, distinct from a
/// [`Completeness::Transient`] deadline cutoff, so the search subcommand can
/// fail loud on the cap alone.
#[derive(Debug)]
pub struct DetailedPage {
    /// The `IssueFilter` the search sent.
    pub filter: Value,
    pub nodes: Vec<Value>,
    pub completeness: Completeness,
}

/// Why a validated search could not be completed into ids.
enum CompletionFailure {
    Unresolved(UnresolvedFilters),
    Fetch(SurfaceError),
}

pub struct LinearClient {
    transport: Transport,
    upload: UploadTransport,
    team_key: Option<String>,
    resolvers: ResolverSet,
    backfill: Arc<dyn CatalogueBackfill>,
    refusals: Vec<Refusal>,
    notice: Option<Notice>,
}

impl LinearClient {
    /// `backfill` holds whatever team sections a search fetches live, for
    /// the run's finaliser to record.
    #[must_use]
    pub fn new(
        transport: Transport,
        upload: UploadTransport,
        team_key: Option<String>,
        resolvers: ResolverSet,
        backfill: Arc<dyn CatalogueBackfill>,
    ) -> Self {
        Self {
            transport,
            upload,
            team_key,
            resolvers,
            backfill,
            refusals: Vec::new(),
            notice: None,
        }
    }

    /// The consent refusals and notice met while resolving the credentials,
    /// for the caller to report.
    #[must_use]
    pub fn reporting(
        mut self,
        refusals: Vec<Refusal>,
        notice: Option<Notice>,
    ) -> Self {
        self.refusals = refusals;
        self.notice = notice;
        self
    }

    #[must_use]
    pub fn refusals(&self) -> &[Refusal] {
        &self.refusals
    }

    #[must_use]
    pub const fn notice(&self) -> Option<&Notice> {
        self.notice.as_ref()
    }

    /// Builds a client from configuration, resolving every value eagerly into
    /// owned data — the registry's returned trait object carries no lifetime.
    ///
    /// # Errors
    ///
    /// [`ClientError`] naming the configuration value that is missing or
    /// refused.
    pub fn from_config(
        context: &CredentialContext<'_>,
        integrations_root: &Path,
        transport_config: TransportConfig,
        backfill: Arc<dyn CatalogueBackfill>,
    ) -> Result<Self, ClientError> {
        let endpoint = Url::parse(ENDPOINT).map_err(|error| {
            ClientError::TlsUnavailable {
                detail: error.to_string(),
            }
        })?;
        Self::from_config_at(
            endpoint,
            context,
            integrations_root,
            transport_config,
            backfill,
        )
    }

    /// As [`Self::from_config`], against the GraphQL endpoint `endpoint`.
    ///
    /// # Errors
    ///
    /// As [`Self::from_config`].
    pub fn from_config_at(
        endpoint: Url,
        context: &CredentialContext<'_>,
        integrations_root: &Path,
        transport_config: TransportConfig,
        backfill: Arc<dyn CatalogueBackfill>,
    ) -> Result<Self, ClientError> {
        let credentials = resolve_credentials(context, integrations_root)?;
        let refusals = credentials.refusals.clone();
        let notice = credentials.notice.clone();
        let team_key = crate::auth::team_key(
            context.provenance.config,
            integrations_root,
        )?;
        let transport = Transport::new(
            endpoint,
            credentials,
            transport_config,
            Box::new(SystemSleeper),
            Box::new(ClockJitter),
        )?;
        let upload = UploadTransport::production()?;
        Ok(Self::new(
            transport,
            upload,
            team_key,
            Catalogue::load(integrations_root).resolver_set(),
            backfill,
        )
        .reporting(refusals, notice))
    }

    #[must_use]
    pub(crate) const fn transport(&self) -> &Transport {
        &self.transport
    }

    #[must_use]
    pub const fn transport_config(&self) -> &TransportConfig {
        self.transport.config()
    }

    #[must_use]
    pub(crate) const fn upload_transport(&self) -> &UploadTransport {
        &self.upload
    }

    #[must_use]
    pub const fn resolvers(&self) -> &ResolverSet {
        &self.resolvers
    }

    const fn credentials(&self) -> &Credentials {
        self.transport.credentials()
    }

    /// The team a base-only scope's key names.
    fn base_only_team(&self, key: Option<&str>) -> Result<TeamRef, ScopeError> {
        let Some(key) = key else {
            return Err(ScopeError {
                detail: "E_SEARCH_NO_TEAM: discovery needs a team key; set \
                         linear.team_key, or run --push-only to push without \
                         discovery"
                    .to_owned(),
            });
        };
        self.resolvers.team_by_key(key).ok_or_else(|| ScopeError {
            detail: format!(
                "E_SEARCH_UNKNOWN_TEAM: team key {key:?} resolves to no team \
                 in the catalogue; check linear.team_key matches the \
                 catalogue team key, or refresh linear/catalogue.json"
            ),
        })
    }

    /// Resolves every validated name over the search's teams. Teams whose
    /// entry does not cover the configured families have the sections those
    /// families need fetched, in one batch, and held in `backfill` once every
    /// pass has succeeded.
    fn complete_scope(
        &self,
        validated: ValidatedSearch,
        backfill: &dyn CatalogueBackfill,
    ) -> Result<LowerableSearch, CompletionFailure> {
        let scoped: Vec<TeamRef> = validated
            .team_ids()
            .iter()
            .map(|id| self.resolvers.team_by_id(id))
            .collect();
        if !validated.has_filters() {
            return complete_for_teams(validated, &scoped, &self.resolvers)
                .map_err(CompletionFailure::Unresolved);
        }
        let needed = validated.needed_sections();
        let per_team =
            SectionSet::of(&needed.team_sections().collect::<Vec<_>>());
        let uncovered: Vec<String> = scoped
            .iter()
            .filter(|team| {
                self.resolvers.covers(&team.id, &per_team) == Ok(false)
            })
            .map(|team| team.id.clone())
            .collect();
        let lacks_workspace_labels = needed
            .contains(CatalogueSection::WorkspaceLabels)
            && self.resolvers.has_workspace_labels() == Ok(false);
        let mut sections: Vec<CatalogueSection> = if uncovered.is_empty() {
            Vec::new()
        } else {
            per_team.team_sections().collect()
        };
        if lacks_workspace_labels {
            sections.push(CatalogueSection::WorkspaceLabels);
        }
        if sections.is_empty() {
            return complete_for_teams(validated, &scoped, &self.resolvers)
                .map_err(CompletionFailure::Unresolved);
        }
        let fetched = self
            .fetch_team_entries(&uncovered, &SectionSet::of(&sections))
            .map_err(CompletionFailure::Fetch)?;
        let live = LiveCatalogueData {
            entries: fetched.entries,
            workspace_labels: fetched.workspace_labels,
        };
        let resolvers = self.resolvers.with_fetched(&live);
        backfill.hold(live);
        complete_for_teams(validated, &scoped, &resolvers)
            .map_err(CompletionFailure::Unresolved)
    }

    /// Whether an identifier belongs to the team this client is scoped to.
    ///
    /// A Linear identifier is `<TEAM_KEY>-<number>`, so the prefix answers it —
    /// but only when the team key is known. Without it, nothing can be proved
    /// about scope, and the port's rule then applies: report every unseen id as
    /// indeterminate rather than inferring absence.
    fn in_scope(&self, id: &ExternalId) -> Option<bool> {
        let mut known: Vec<String> = self
            .resolvers
            .catalogued_teams()
            .into_iter()
            .map(|(key, _)| key)
            .collect();
        if let Some(key) = &self.team_key {
            known.push(key.clone());
        }
        if known.is_empty() {
            return None;
        }
        let prefix = id.as_str().split_once('-').map(|(prefix, _)| prefix);
        Some(prefix.is_some_and(|prefix| known.iter().any(|key| key == prefix)))
    }

    /// A GraphQL call whose failure carries the structured discriminant. The
    /// binary maps its [`Outcome`] straight to an exit code; the port derives a
    /// `TrackerError` from the same value.
    pub(crate) fn call_op(
        &self,
        document: &str,
        variables: &Value,
        operation: Operation,
        detail: &str,
    ) -> Result<Value, LinearFailure> {
        let sent = self.transport.send(document, variables);
        Self::answer_to(sent, operation, detail)
    }

    fn call_unrepeatable_op(
        &self,
        document: &str,
        variables: &Value,
        operation: Operation,
        detail: &str,
    ) -> Result<Value, LinearFailure> {
        let sent = self.transport.send_unrepeatable(document, variables);
        Self::answer_to(sent, operation, detail)
    }

    fn answer_to(
        sent: Result<Received, ClientError>,
        operation: Operation,
        detail: &str,
    ) -> Result<Value, LinearFailure> {
        let received = sent.map_err(|error| send_failure(operation, &error))?;
        Self::interpret_outcome(&received).map_err(|outcome| {
            LinearFailure::wire(outcome, operation, detail.to_owned())
        })
    }

    /// Classifies a response body — a 200 carrying `errors[]` is a failure, and
    /// a 400's body decides between auth, complexity, rate limiting and a bad
    /// request — into the wire [`Outcome`] the exit code is read from.
    fn interpret_outcome(received: &Received) -> Result<Value, Outcome> {
        let Some(body) = received.json() else {
            return Err(if (200..300).contains(&received.status) {
                Outcome::NonJsonBody
            } else {
                Outcome::Unexpected
            });
        };
        match received.status {
            200..300 if carries_errors(&body) => {
                Err(Outcome::SuccessWithErrors(classify_errors(&body)))
            }
            200..300 => Ok(body),
            401 => Err(Outcome::Unauthorised),
            400 => Err(Outcome::BadRequest(classify_errors(&body))),
            500..600 => Err(Outcome::ServerError),
            _ => Err(Outcome::Unexpected),
        }
    }

    fn interpret(
        received: &Received,
        operation: Operation,
        detail: &str,
    ) -> Result<Value, TrackerError> {
        Self::interpret_outcome(received)
            .map_err(|outcome| classify(outcome, operation, detail))
    }

    /// One page of a search, following the Relay cursor.
    fn fetch_page(
        &self,
        filter: &Value,
        cursor: Option<&str>,
        deadline: &Deadline,
    ) -> Result<Page, String> {
        if deadline.expired() {
            return Err("the operation deadline expired".to_owned());
        }
        let variables = json!({
            "filter": filter,
            "first": FETCH_PAGE_SIZE,
            "cursor": cursor,
        });
        let received = self
            .transport
            .send(SEARCH, &variables)
            .map_err(|error| error.to_string())?;
        let body = Self::interpret(&received, Operation::Read, "fetch_all")
            .map_err(|error| error.to_string())?;

        let issues = body.pointer("/data/issues");
        let mut found = Vec::new();
        if let Some(nodes) = issues
            .and_then(|issues| issues.get("nodes"))
            .and_then(Value::as_array)
        {
            for node in nodes {
                if let Some(identifier) =
                    node.get("identifier").and_then(Value::as_str)
                {
                    tracker_support::issue_key_is_safe(
                        identifier,
                        tracker::TrackerKeys::Linear,
                    )
                    .map_err(|refusal| format!("{identifier:?}: {refusal}"))?;
                    found.push((
                        identifier.to_owned(),
                        stamp(node.get("updatedAt")),
                    ));
                }
            }
        }
        let page = issues.and_then(|issues| issues.get("pageInfo"));
        let cursor = page
            .filter(|page| {
                page.get("hasNextPage").and_then(Value::as_bool) == Some(true)
            })
            .and_then(|page| page.get("endCursor"))
            .and_then(Value::as_str)
            .map(str::to_owned);
        Ok((found, cursor))
    }

    /// Pages a search to exhaustion, returning the accumulated index and its
    /// [`Completeness`]. A page-cap hit is [`Completeness::CapHit`] — the
    /// fail-loud ceiling; a deadline or a failed page is
    /// [`Completeness::Transient`]; a clean finish is
    /// [`Completeness::Complete`].
    fn page_all(
        &self,
        filter: &Value,
        cap: Ceiling,
    ) -> (Vec<(String, RemoteTimestamp)>, Completeness) {
        let deadline = self.transport.deadline();
        let mut index: Vec<(String, RemoteTimestamp)> = Vec::new();
        let mut cursor: Option<String> = None;
        let mut completeness = Completeness::Complete;

        let mut page = 0usize;
        loop {
            page += 1;
            match self.fetch_page(filter, cursor.as_deref(), &deadline) {
                Ok((mut found, next)) => {
                    index.append(&mut found);
                    cursor = next;
                    if cursor.is_none() {
                        break;
                    }
                    if cap.reached(page) {
                        completeness = Completeness::CapHit;
                        tracing::warn!(
                            page,
                            "linear: the keyed read hit its page cap"
                        );
                        break;
                    }
                }
                Err(reason) => {
                    completeness = Completeness::Transient;
                    tracing::warn!(
                        reason = %reason,
                        "linear: the retrieval was cut short"
                    );
                    break;
                }
            }
        }
        (index, completeness)
    }

    /// Pages a search over the richer `SEARCH_PROJECTION` to exhaustion,
    /// returning the raw nodes the `search` subcommand renders. Unlike the port
    /// `search`, a wire failure is an error rather than a degraded page — the
    /// search flow propagates the transport failure — while a cap-hit or
    /// expired deadline is a successful, truncated result.
    ///
    /// A search over one team resolves its filters there before any request,
    /// when the catalogue covers them; otherwise the sections it needs are
    /// fetched first. Nothing it fetches is held for the catalogue.
    ///
    /// # Errors
    ///
    /// [`SurfaceError`] for a filter value that resolves to nothing, a
    /// transport failure, or a response carrying `errors[]`.
    pub fn search_detailed(
        &self,
        search: ConfiguredSearch,
    ) -> Result<DetailedPage, SurfaceError> {
        let base_only_team = match search.team_ids() {
            [team_id] => Some(self.resolvers.team_by_id(team_id)),
            _ => None,
        };
        let validated =
            preflight(search, &self.resolvers, base_only_team.as_ref())
                .map_err(ClientError::UnresolvedFilters)?;
        let lowerable =
            self.complete_scope(validated, &NoBackfill)
                .map_err(|failure| match failure {
                    CompletionFailure::Unresolved(unresolved) => {
                        SurfaceError::from(ClientError::UnresolvedFilters(
                            unresolved,
                        ))
                    }
                    CompletionFailure::Fetch(error) => error,
                })?;
        let filter = compose(&lowerable);
        let cap = self.transport.config().discovery_max_pages;
        let deadline = self.transport.deadline();
        let mut nodes = Vec::new();
        let mut cursor: Option<String> = None;
        let mut completeness = Completeness::Complete;

        let mut page = 0usize;
        loop {
            page += 1;
            if deadline.expired() {
                completeness = Completeness::Transient;
                break;
            }
            let variables = json!({
                "filter": filter,
                "first": FETCH_PAGE_SIZE,
                "cursor": cursor,
            });
            let received =
                self.transport.send(SEARCH_PROJECTION, &variables)?;
            let body = interpret_surface(&received, "search")?;

            let issues = body.pointer("/data/issues");
            if let Some(page_nodes) = issues
                .and_then(|issues| issues.get("nodes"))
                .and_then(Value::as_array)
            {
                nodes.extend(page_nodes.iter().cloned());
            }
            let page_info = issues.and_then(|issues| issues.get("pageInfo"));
            let has_next = page_info
                .and_then(|info| info.get("hasNextPage"))
                .and_then(Value::as_bool)
                == Some(true);
            cursor = page_info
                .and_then(|info| info.get("endCursor"))
                .and_then(Value::as_str)
                .map(str::to_owned);
            if !has_next || cursor.is_none() {
                break;
            }
            if cap.reached(page) {
                completeness = Completeness::CapHit;
                break;
            }
        }
        Ok(DetailedPage {
            filter,
            nodes,
            completeness,
        })
    }

    /// Fetches one issue's full detail for the `show` subcommand, returning the
    /// raw GraphQL body. A `comments` cap keeps only the last N comment nodes,
    /// applying the client-side slice.
    ///
    /// # Errors
    ///
    /// [`SurfaceError`] for a refused identifier, a transport failure, or a
    /// response carrying `errors[]`.
    pub fn show_detailed(
        &self,
        id: &ExternalId,
        comments: Option<usize>,
    ) -> Result<Value, SurfaceError> {
        check_identifier(id.as_str())?;
        let received = self
            .transport
            .send(SHOW_DETAILED, &json!({"id": id.as_str()}))?;
        let mut body = interpret_surface(&received, "show")?;
        if let Some(limit) = comments {
            slice_comments(&mut body, limit);
        }
        Ok(body)
    }

    /// `create`, surfacing the structured discriminant. The port `create`
    /// derives its `TrackerError` from this.
    ///
    /// # Errors
    ///
    /// [`LinearFailure`] carrying either the wire outcome or the post-create
    /// unwritable-identifier case.
    pub fn create_op(
        &self,
        title: &str,
        description: Description<'_>,
        _kind: &str,
    ) -> Result<ExternalId, LinearFailure> {
        // Linear has no per-issue type: `kind` has no destination.
        let variables = json!({"input": {
            "teamId": self.credentials().team_id,
            "title": title,
            "description": description.wire(),
        }});
        let response = self.call_unrepeatable_op(
            CREATE,
            &variables,
            Operation::Create,
            title,
        )?;
        let identifier = response
            .pointer("/data/issueCreate/issue/identifier")
            .and_then(Value::as_str)
            .ok_or_else(|| {
                LinearFailure::wire(
                    Outcome::NonJsonBody,
                    Operation::Create,
                    "the create response carried no identifier".to_owned(),
                )
            })?;
        // The issue exists remotely, so an unusable identifier is Terminal.
        tracker_support::issue_key_is_safe(
            identifier,
            tracker::TrackerKeys::Linear,
        )
        .map_err(|refusal| LinearFailure::UnwritableIdentifier {
            identifier: identifier.to_owned(),
            reason: refusal.to_string(),
        })?;
        Ok(ExternalId::new(identifier.to_owned()))
    }

    /// `show`, surfacing the structured discriminant.
    ///
    /// # Errors
    ///
    /// [`LinearFailure`] for a refused identifier, a wire failure, or a
    /// response that cannot be projected.
    pub fn show_op(
        &self,
        id: &ExternalId,
    ) -> Result<RemoteIssue, LinearFailure> {
        refuse_identifier_op(id, Operation::Read)?;
        let received = self.send_show(id)?;
        Self::issue_from(id, &received)
    }

    /// `locate`, surfacing the structured discriminant.
    ///
    /// # Errors
    ///
    /// [`LinearFailure`] for every failed read other than Linear answering
    /// that no issue has the identifier.
    pub fn locate_op(&self, id: &ExternalId) -> Result<Located, LinearFailure> {
        refuse_identifier_op(id, Operation::Read)?;
        let received = self.send_show(id)?;
        if received
            .json()
            .is_some_and(|body| crate::classify::answers_not_found(&body))
        {
            return Ok(Located::NotFound);
        }
        Self::issue_from(id, &received).map(Located::Found)
    }

    fn send_show(&self, id: &ExternalId) -> Result<Received, LinearFailure> {
        self.transport
            .send(SHOW, &json!({"id": id.as_str()}))
            .map_err(|error| {
                LinearFailure::wire(
                    Outcome::Transport,
                    Operation::Read,
                    error.to_string(),
                )
            })
    }

    fn issue_from(
        id: &ExternalId,
        received: &Received,
    ) -> Result<RemoteIssue, LinearFailure> {
        let body = Self::interpret_outcome(received).map_err(|outcome| {
            LinearFailure::wire(
                outcome,
                Operation::Read,
                id.as_str().to_owned(),
            )
        })?;
        let projected = remote_projection::project_raw(
            Integration::Linear,
            Op::Body,
            &received.body,
        )
        .map_err(|error| {
            LinearFailure::wire(
                Outcome::NonJsonBody,
                Operation::Read,
                error.to_string(),
            )
        })?;
        Ok(RemoteIssue {
            key: current_identifier(&body, id)?,
            updated: stamp(body.pointer("/data/issue/updatedAt")),
            body: port_body(&projected),
        })
    }
}

/// The identifier Linear answered under, which is the issue's new one when
/// the requested identifier belonged to it before a team move.
fn current_identifier(
    body: &Value,
    requested: &ExternalId,
) -> Result<ExternalId, LinearFailure> {
    let Some(identifier) = body
        .pointer("/data/issue/identifier")
        .and_then(Value::as_str)
    else {
        return Ok(requested.clone());
    };
    tracker_support::issue_key_is_safe(
        identifier,
        tracker::TrackerKeys::Linear,
    )
    .map_err(|refusal| {
        LinearFailure::wire(
            Outcome::RequestInvalid,
            Operation::Read,
            format!(
                "{requested} answered under {identifier:?}, which cannot be \
                 written back — {refusal}"
            ),
        )
    })?;
    Ok(ExternalId::new(identifier.to_owned()))
}

/// One `teams` node as a [`VisibleEntity`]: a Linear team's key is its
/// config-facing name and identifier prefix, its UUID the search identifier.
/// Drops a node missing a key or an id.
fn visible_team(team: &Value) -> Option<VisibleEntity> {
    let key = team.get("key").and_then(Value::as_str)?.to_owned();
    let identifier = team.get("id").and_then(Value::as_str)?.to_owned();
    let name = team
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .to_owned();
    Some(VisibleEntity {
        key,
        identifier,
        name,
    })
}

/// A populated stamp is held verbatim. A blank, absent or `null` one is
/// `NotReported`, never `Reported("")`.
fn stamp(value: Option<&Value>) -> RemoteTimestamp {
    value
        .and_then(Value::as_str)
        .filter(|stamp| !stamp.is_empty())
        .map_or(RemoteTimestamp::NotReported, |stamp| {
            RemoteTimestamp::Reported(stamp.to_owned())
        })
}

/// Keeps only the last `limit` comment nodes — the `--comments` client-side
/// slice.
fn slice_comments(body: &mut Value, limit: usize) {
    if let Some(nodes) = body
        .pointer_mut("/data/issue/comments/nodes")
        .and_then(Value::as_array_mut)
    {
        if nodes.len() > limit {
            let start = nodes.len() - limit;
            nodes.drain(0..start);
        }
    }
}

pub(crate) fn refuse_identifier_op(
    id: &ExternalId,
    operation: Operation,
) -> Result<(), LinearFailure> {
    check_identifier(id.as_str()).map_err(|error| {
        LinearFailure::wire(
            Outcome::RequestInvalid,
            operation,
            error.to_string(),
        )
    })
}

fn refuse_identifier(
    id: &ExternalId,
    operation: Operation,
) -> Result<(), TrackerError> {
    refuse_identifier_op(id, operation).map_err(TrackerError::from)
}

impl BodyDialect for LinearClient {
    fn local_body(&self, description: &str) -> Result<String, Unrenderable> {
        LinearBodyDialect.local_body(description)
    }

    fn as_pushed<'a>(&self, body: &'a str) -> Cow<'a, str> {
        LinearBodyDialect.as_pushed(body)
    }

    fn rejects(&self, body: &str) -> bool {
        LinearBodyDialect.rejects(body)
    }

    fn unstorable(&self, body: &str) -> Option<Unstorable> {
        LinearBodyDialect.unstorable(body)
    }

    fn is_wire_document(&self, body: &str) -> bool {
        LinearBodyDialect.is_wire_document(body)
    }
}

impl RemoteTracker for LinearClient {
    fn create(
        &self,
        title: &str,
        body: &str,
        kind: &str,
    ) -> Result<ExternalId, TrackerError> {
        self.create_op(title, Description::Markdown(body), kind)
            .map_err(TrackerError::from)
    }

    fn update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: &str,
    ) -> Result<(), TrackerError> {
        self.update_op(
            id,
            &UpdateFields {
                title,
                description: Some(Description::Markdown(body)),
                ..UpdateFields::default()
            },
        )
        .map(drop)
        .map_err(TrackerError::from)
    }

    fn retitle(
        &self,
        id: &ExternalId,
        title: &str,
    ) -> Result<(), TrackerError> {
        self.update_op(
            id,
            &UpdateFields {
                title: Some(title),
                ..UpdateFields::default()
            },
        )
        .map(drop)
        .map_err(TrackerError::from)
    }

    fn show(&self, id: &ExternalId) -> Result<RemoteIssue, TrackerError> {
        self.show_op(id).map_err(TrackerError::from)
    }

    fn locate(&self, id: &ExternalId) -> Result<Located, TrackerError> {
        self.locate_op(id).map_err(TrackerError::from)
    }

    fn fetch_all(
        &self,
        ids: &[ExternalId],
    ) -> Result<FetchOutcome, TrackerError> {
        let mut outcome = FetchOutcome {
            found: Vec::new(),
            absent: Vec::new(),
            indeterminate: Vec::new(),
            completeness: Completeness::Complete,
        };
        let mut seen = BTreeSet::new();
        let requested: Vec<&ExternalId> = ids
            .iter()
            .filter(|id| seen.insert(id.as_str().to_owned()))
            .collect();
        if requested.is_empty() {
            return Ok(outcome);
        }
        for id in &requested {
            refuse_identifier(id, Operation::Read).map_err(|error| {
                TrackerError::Retryable {
                    detail: error.to_string(),
                }
            })?;
        }

        // Page every team the corpus can span — the base plus each catalogued
        // additional team — so an item imported from an additional team
        // reconciles rather than sticking at indeterminate on every later sync.
        // The keyed-read cap bounds each team's paging.
        let cap = self.transport.config().keyed_read_max_pages;
        let mut team_ids: Vec<String> =
            vec![self.credentials().team_id.clone()];
        for (_, id) in self.resolvers.catalogued_teams() {
            if !team_ids.contains(&id) {
                team_ids.push(id);
            }
        }
        let mut index: Vec<(String, RemoteTimestamp)> = Vec::new();
        let mut completeness = Completeness::Complete;
        for team_id in &team_ids {
            let team_filter =
                compose(&LowerableSearch::for_teams(vec![team_id.clone()]));
            let (mut found, team_completeness) =
                self.page_all(&team_filter, cap);
            index.append(&mut found);
            completeness = completeness.merge(team_completeness);
        }
        outcome.completeness = completeness;

        for id in requested {
            let stamp = index
                .iter()
                .find(|(identifier, _)| identifier == id.as_str())
                .map(|(_, stamp)| stamp.clone());
            if let Some(stamp) = stamp {
                outcome.found.push((id.clone(), stamp));
                continue;
            }
            // An id the retrieval never had scope to see, or a retrieval that
            // was cut short, proves nothing about absence. Reporting either as
            // absent is what makes a sync unlink a live issue.
            if !completeness.is_complete() || self.in_scope(id) != Some(true) {
                outcome.indeterminate.push(id.clone());
            } else {
                outcome.absent.push(id.clone());
            }
        }
        Ok(outcome)
    }

    fn resolve_scope(
        &self,
        scope: &SearchScope,
    ) -> Result<SearchScope, ScopeError> {
        let refuse = |refusal: UnresolvedFilters| ScopeError {
            detail: refusal.to_string(),
        };
        let configured =
            ConfiguredSearch::from_pairs(Vec::new(), &scope.filters)
                .map_err(refuse)?;
        let (entities, base_only_team) = match &scope.entities {
            EntityScope::Keyed { base, additional }
                if additional.is_empty() =>
            {
                let team = self.base_only_team(base.as_deref())?;
                (
                    EntityScope::Keyed {
                        base: Some(team.id.clone()),
                        additional: Vec::new(),
                    },
                    Some(team),
                )
            }
            broadened => (broadened.clone(), None),
        };
        let validated =
            preflight(configured, &self.resolvers, base_only_team.as_ref())
                .map_err(refuse)?;
        Ok(SearchScope {
            entities,
            filters: validated.to_pairs(),
        })
    }

    fn search(&self, scope: &SearchScope) -> Result<Discovery, TrackerError> {
        let team_ids: Vec<String> = match &scope.entities {
            EntityScope::Keyed { base, additional } => {
                base.iter().chain(additional).cloned().collect()
            }
            EntityScope::WholeWorkspace => Vec::new(),
        };
        if team_ids.is_empty() {
            return Err(TrackerError::Retryable {
                detail: "E_SEARCH_UNRESOLVED_SCOPE: search needs a resolved \
                         team id; call resolve_scope first"
                    .to_owned(),
            });
        }
        let unconfigured =
            |detail: String| TrackerError::Unconfigured { detail };
        let validated = ValidatedSearch::from_pairs(team_ids, &scope.filters)
            .map_err(|refusal| unconfigured(refusal.to_string()))?;
        let lowerable = self
            .complete_scope(validated, self.backfill.as_ref())
            .map_err(|failure| match failure {
                CompletionFailure::Unresolved(refusal) => {
                    unconfigured(refusal.to_string())
                }
                CompletionFailure::Fetch(
                    error @ SurfaceError::CatalogueTruncated { .. },
                ) => unconfigured(error.to_string()),
                CompletionFailure::Fetch(error) => TrackerError::Retryable {
                    detail: error.to_string(),
                },
            })?;
        let (index, completeness) = self.page_all(
            &compose(&lowerable),
            self.transport.config().discovery_max_pages,
        );
        Ok(Discovery {
            found: index
                .into_iter()
                .map(|(id, stamp)| (ExternalId::new(id), stamp))
                .collect(),
            completeness,
        })
    }

    fn enumerate_visible_entities(
        &self,
    ) -> Result<Vec<VisibleEntity>, TrackerError> {
        let teams =
            self.paginate_teams()
                .map_err(|error| TrackerError::Retryable {
                    detail: error.to_string(),
                })?;
        Ok(teams.iter().filter_map(visible_team).collect())
    }

    fn preview_create(
        &self,
        _kind: &str,
    ) -> Result<CreatePreview, TrackerError> {
        // Single-team, catalogue-fixed: Linear has no project key to resolve
        // and no per-issue type.
        Ok(CreatePreview {
            project: FieldResolution::Unset,
            issue_type: FieldResolution::Unset,
        })
    }

    fn validate_update(
        &self,
        _id: &ExternalId,
        title: Option<&str>,
        _body: Option<&str>,
    ) -> ValidationOutcome {
        // Local composition check: Linear's GraphQL has no non-mutating
        // update-validation endpoint, so a remote pre-flight is unavailable.
        if title.is_some_and(|title| title.trim().is_empty()) {
            ValidationOutcome::Rejected {
                reasons: vec![
                    "title is required but the payload leaves it empty"
                        .to_owned(),
                ],
            }
        } else {
            ValidationOutcome::Valid
        }
    }
}

fn send_failure(operation: Operation, error: &ClientError) -> LinearFailure {
    let outcome = match error {
        ClientError::NotSent { .. } => Outcome::NotSent,
        ClientError::RequestInvalid { .. } => Outcome::RequestInvalid,
        _ => Outcome::Transport,
    };
    LinearFailure::wire(outcome, operation, error.to_string())
}
