//! `impl RemoteTracker for JiraClient`: the four port operations over the
//! bounded transport.

use std::borrow::Cow;
use std::collections::BTreeSet;

use config::consent::Notice;
use config::consent::Refusal;
use config::credentials::CredentialContext;
use remote_projection::Integration;
use remote_projection::Op;
use reqwest::Method;
use serde_json::json;
use serde_json::Value;
use tracker::BodyDialect;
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

use crate::auth::resolve_credentials;
use crate::body_dialect::JiraBodyDialect;
use crate::classify::Operation;
use crate::classify::Outcome;
use crate::error::ClientError;
use crate::failure::JiraFailure;
use crate::jql::compose;
use crate::jql::key_clause;
use crate::jql::AccountResolver;
use crate::jql::Family;
use crate::jql::FieldResolver;
use crate::jql::FixedResolver;
use crate::jql::Search;
use crate::path;
use crate::transport::Deadline;
use crate::transport::Received;
use crate::transport::Transport;
use adf::markdown_to_document;

/// Jira's own bulk-read bounds.
const CHUNK: usize = 50;
const PAGE_SIZE: u64 = 100;

const SEARCH_PATH: &str = "/rest/api/3/search/jql";
const ISSUE_PATH: &str = "/rest/api/3/issue";

/// One discovery page: the issues it accounted for, and the cursor to the next
/// page when there is one.
type DiscoveryPage = (Vec<(ExternalId, RemoteTimestamp)>, Option<String>);

/// Why a keyed-read chunk stopped short of accounting for its ids.
///
/// A page-cap hit is a configured ceiling the caller must fail loud on; every
/// other stop — a deadline, a non-2xx, a non-JSON body, a transport failure —
/// is a transient condition the caller degrades around. Collapsing the two
/// would hide a cap-hit behind the transient path.
enum ChunkStop {
    CapHit(String),
    Transient(String),
}

pub struct JiraClient {
    transport: Transport,
    project: String,
    accounts: Box<dyn AccountResolver>,
    fields: Box<dyn FieldResolver>,
    refusals: Vec<Refusal>,
    notices: Vec<Notice>,
}

impl JiraClient {
    #[must_use]
    pub fn new(
        transport: Transport,
        project: String,
        accounts: Box<dyn AccountResolver>,
        fields: Box<dyn FieldResolver>,
    ) -> Self {
        Self {
            transport,
            project,
            accounts,
            fields,
            refusals: Vec::new(),
            notices: Vec::new(),
        }
    }

    /// The consent refusals and notice met while resolving the credentials,
    /// for the caller to report.
    #[must_use]
    pub fn reporting(
        mut self,
        refusals: Vec<Refusal>,
        notices: Vec<Notice>,
    ) -> Self {
        self.refusals = refusals;
        self.notices = notices;
        self
    }

    #[must_use]
    pub fn refusals(&self) -> &[Refusal] {
        &self.refusals
    }

    #[must_use]
    pub fn notices(&self) -> &[Notice] {
        &self.notices
    }

    /// Builds a client from configuration.
    ///
    /// Every value is resolved eagerly into owned data: the registry returns a
    /// `Box<dyn RemoteTracker>` with no lifetime, so a client retaining a
    /// borrow of the registry's `&dyn ConfigAccess` could not be boxed into it.
    ///
    /// # Errors
    ///
    /// [`ClientError`] naming the configuration value that is missing or
    /// refused.
    pub fn from_config(
        context: &CredentialContext<'_>,
        transport_config: TransportConfig,
    ) -> Result<Self, ClientError> {
        let credentials = resolve_credentials(context)?;
        let refusals = credentials.refusals.clone();
        let notices = credentials.notices.clone();
        let warned = |error: ClientError| error.with_warnings(refusals.clone());
        let project = crate::auth::project_code(context.provenance.config)
            .map_err(warned)?;
        let transport = Transport::new(
            credentials,
            transport_config,
            Box::new(SystemSleeper),
            Box::new(ClockJitter),
        )
        .map_err(warned)?;
        Ok(Self::new(
            transport,
            project,
            Box::new(FixedResolver::new()),
            Box::new(FixedResolver::new()),
        )
        .reporting(refusals, notices))
    }

    #[must_use]
    pub const fn transport(&self) -> &Transport {
        &self.transport
    }

    #[must_use]
    pub fn accounts(&self) -> &dyn AccountResolver {
        self.accounts.as_ref()
    }

    #[must_use]
    pub fn fields(&self) -> &dyn FieldResolver {
        self.fields.as_ref()
    }

    #[must_use]
    pub fn project(&self) -> &str {
        &self.project
    }

    /// The composed, validated path for one issue.
    ///
    /// Every interpolated segment is percent-encoded and every id is checked
    /// for frontmatter safety first: ids read from the local corpus are as
    /// untrusted as ids from a response, having been written by a previous
    /// sync, by hand, or by a tracker that may since have been compromised.
    /// `suffix` is a fixed literal (`/comment`, `/transitions`), never
    /// caller-supplied.
    pub(crate) fn issue_path(
        id: &str,
        suffix: &str,
    ) -> Result<String, ClientError> {
        Self::assert_identifier(id)?;
        let path = format!("{ISSUE_PATH}/{}{suffix}", path::encode_segment(id));
        path::validate_composed(&path, &[id])?;
        Ok(path)
    }

    /// The composed, validated path for a comment on an issue. Both the issue
    /// key and the comment id are untrusted, so both are checked and encoded.
    pub(crate) fn issue_comment_path(
        key: &str,
        comment_id: &str,
    ) -> Result<String, ClientError> {
        Self::assert_identifier(key)?;
        Self::assert_identifier(comment_id)?;
        let path = format!(
            "{ISSUE_PATH}/{}/comment/{}",
            path::encode_segment(key),
            path::encode_segment(comment_id),
        );
        path::validate_composed(&path, &[key, comment_id])?;
        Ok(path)
    }

    fn assert_identifier(id: &str) -> Result<(), ClientError> {
        tracker_support::identifier_is_safe(id).map_err(|refusal| {
            ClientError::BadIdentifier {
                identifier: id.to_owned(),
                reason: refusal.to_string(),
            }
        })
    }

    /// Reads one issue, returning the response **text** as well as its parsed
    /// form: the projection re-serialises the description, and only the raw
    /// bytes carry a numeric literal faithfully.
    fn read(&self, id: &ExternalId) -> Result<(String, Value), JiraFailure> {
        let path = Self::issue_path(id.as_str(), "")
            .map_err(|error| read_failure(&error.to_string()))?;
        let received = self
            .transport
            .send(
                &Method::GET,
                &path,
                &[("fields", "updated,summary,description")],
                None,
            )
            .map_err(|error| read_failure(&error.to_string()))?;
        let parsed = json_body_op(&received, Operation::Read, id.as_str())?;
        Ok((received.body, parsed))
    }

    /// One 50-key chunk, following the `nextPageToken` cursor.
    ///
    /// The page cap is **per chunk**: a global cap would mark whole chunks
    /// indeterminate for a large corpus. Every stop leaves the chunk's keys
    /// unaccounted for, but a page-cap hit ([`ChunkStop::CapHit`]) is reported
    /// distinctly from a deadline or failure ([`ChunkStop::Transient`]) so the
    /// caller can fail loud on the configured ceiling.
    fn fetch_chunk(
        &self,
        chunk: &[&ExternalId],
        deadline: &Deadline,
    ) -> Result<Vec<(String, RemoteTimestamp)>, ChunkStop> {
        let keys: Vec<String> =
            chunk.iter().map(|id| id.as_str().to_owned()).collect();
        let clause = key_clause(&keys)
            .map_err(|error| ChunkStop::Transient(error.to_string()))?;
        let mut found = Vec::new();
        let mut cursor: Option<String> = None;
        let cap = self.transport.config().keyed_read_max_pages;

        let mut page = 0usize;
        loop {
            page += 1;
            if deadline.expired() {
                return Err(ChunkStop::Transient(
                    "the operation deadline expired".to_owned(),
                ));
            }
            let mut body = json!({
                "jql": clause,
                "fields": ["updated"],
                "fieldsByKeys": false,
                "maxResults": PAGE_SIZE
            });
            if let Some(token) = &cursor {
                body["nextPageToken"] = json!(token);
            }
            let payload = serde_json::to_string(&body)
                .map_err(|error| ChunkStop::Transient(error.to_string()))?;
            let received = self
                .transport
                .send(&Method::POST, SEARCH_PATH, &[], Some(&payload))
                .map_err(|error| ChunkStop::Transient(error.to_string()))?;
            if !(200..300).contains(&received.status) {
                return Err(ChunkStop::Transient(format!(
                    "status {}",
                    received.status
                )));
            }
            let page_body: Value = serde_json::from_str(&received.body)
                .map_err(|_| {
                    ChunkStop::Transient(
                        "a non-JSON search response".to_owned(),
                    )
                })?;
            if let Some(issues) =
                page_body.get("issues").and_then(Value::as_array)
            {
                for issue in issues {
                    if let Some(key) = issue.get("key").and_then(Value::as_str)
                    {
                        found.push((key.to_owned(), timestamp(issue)));
                    }
                }
            }
            cursor = page_body
                .get("nextPageToken")
                .and_then(Value::as_str)
                .map(str::to_owned);
            if cursor.is_none() {
                return Ok(found);
            }
            if cap.reached(page) {
                return Err(ChunkStop::CapHit(format!(
                    "the {page}-page cap was reached"
                )));
            }
        }
    }

    /// Pages an unkeyed discovery, following the `nextPageToken` cursor.
    ///
    /// A read: every mid-flight failure — a cap-hit, a deadline, a non-2xx, a
    /// non-JSON body, a transport failure — degrades to `complete == false` over
    /// what was seen so far, never an error. Only an uncomposable scope
    /// (no project and not `all_projects`, or an unquotable filter) is a
    /// pre-flight `Err`.
    fn discover(&self, scope: &SearchScope) -> Result<Discovery, TrackerError> {
        let (project, additional_projects, all_projects) =
            project_fields(&scope.entities);
        let search = Search {
            project,
            additional_projects,
            all_projects,
            families: families_from_filters(&scope.filters),
            ..Search::default()
        };
        let clause =
            compose(&search, self.accounts.as_ref(), self.fields.as_ref())
                .map_err(|error| {
                    TrackerError::from(JiraFailure::ComposeRejected {
                        detail: error.to_string(),
                    })
                })?;

        let mut found = Vec::new();
        let mut cursor: Option<String> = None;
        let cap = self.transport.config().discovery_max_pages;
        let deadline = self.transport.deadline();
        let mut page = 0usize;
        loop {
            page += 1;
            if deadline.expired() {
                return Ok(Discovery {
                    found,
                    completeness: Completeness::Transient,
                });
            }
            let Some((mut issues, next)) =
                self.discover_page(&clause, cursor.as_deref())
            else {
                return Ok(Discovery {
                    found,
                    completeness: Completeness::Transient,
                });
            };
            found.append(&mut issues);
            cursor = next;
            if cursor.is_none() {
                return Ok(Discovery {
                    found,
                    completeness: Completeness::Complete,
                });
            }
            if cap.reached(page) {
                return Ok(Discovery {
                    found,
                    completeness: Completeness::CapHit,
                });
            }
        }
    }

    /// One discovery page: the issues it saw and the next cursor, or `None` on
    /// any failure — which the caller reads as an incomplete retrieval.
    fn discover_page(
        &self,
        clause: &str,
        cursor: Option<&str>,
    ) -> Option<DiscoveryPage> {
        let mut body = json!({
            "jql": clause,
            "fields": ["updated"],
            "fieldsByKeys": false,
            "maxResults": PAGE_SIZE
        });
        if let Some(token) = cursor {
            body["nextPageToken"] = json!(token);
        }
        let payload = serde_json::to_string(&body).ok()?;
        let received = self
            .transport
            .send(&Method::POST, SEARCH_PATH, &[], Some(&payload))
            .ok()?;
        if !(200..300).contains(&received.status) {
            return None;
        }
        let page_body: Value = serde_json::from_str(&received.body).ok()?;
        let mut issues = Vec::new();
        if let Some(array) = page_body.get("issues").and_then(Value::as_array) {
            for issue in array {
                if let Some(key) = issue.get("key").and_then(Value::as_str) {
                    tracker_support::issue_key_is_safe(
                        key,
                        tracker::TrackerKeys::Jira,
                    )
                    .ok()?;
                    issues.push((
                        ExternalId::new(key.to_owned()),
                        timestamp(issue),
                    ));
                }
            }
        }
        let next = page_body
            .get("nextPageToken")
            .and_then(Value::as_str)
            .map(str::to_owned);
        Some((issues, next))
    }

    /// Resolves the configured project key against the live catalogue: absent
    /// configuration is `Unset`, a key `discover_projects` confirms is
    /// `Resolved`, and a configured key the tracker does not hold is
    /// `Unresolvable` — the state the create preview exists to flag.
    fn resolve_project(&self) -> Result<FieldResolution, TrackerError> {
        if self.project.is_empty() {
            return Ok(FieldResolution::Unset);
        }
        let discovered = self.discover_projects().map_err(|error| {
            TrackerError::from(JiraFailure::ReadFailure {
                detail: error.to_string(),
            })
        })?;
        let exists = discovered
            .get("projects")
            .and_then(Value::as_array)
            .is_some_and(|projects| {
                projects.iter().any(|project| {
                    project.get("key").and_then(Value::as_str)
                        == Some(self.project.as_str())
                })
            });
        if exists {
            Ok(FieldResolution::Resolved(self.project.clone()))
        } else {
            Ok(FieldResolution::Unresolvable(self.project.clone()))
        }
    }

    /// `show`, surfacing the structured discriminant. The port `show` derives
    /// its `TrackerError` from this.
    ///
    /// # Errors
    ///
    /// [`JiraFailure`] for a transport failure, a non-2xx status, a non-JSON
    /// body, or a response that cannot be projected.
    pub fn show_op(&self, id: &ExternalId) -> Result<RemoteIssue, JiraFailure> {
        let (raw, payload) = self.read(id)?;
        let projected =
            remote_projection::project_raw(Integration::Jira, Op::Body, &raw)
                .map_err(|error| read_failure(&error.to_string()))?;
        Ok(RemoteIssue {
            key: current_key(&payload, id)?,
            updated: timestamp(&payload),
            // The projection deliberately emits no trailing newline; the port
            // requires exactly one.
            body: port_body(&projected),
        })
    }

    /// `locate`, surfacing the structured discriminant.
    ///
    /// # Errors
    ///
    /// [`JiraFailure`] for every failed read other than a 404, which is the
    /// tracker answering that no issue has the key.
    pub fn locate_op(&self, id: &ExternalId) -> Result<Located, JiraFailure> {
        match self.show_op(id) {
            Ok(issue) => Ok(Located::Found(issue)),
            Err(JiraFailure::Wire {
                outcome: Outcome::Status(404),
                ..
            }) => Ok(Located::NotFound),
            Err(failure) => Err(failure),
        }
    }
}

/// The key Jira answered under, which is the issue's new key when the
/// requested one belonged to it before a project move.
fn current_key(
    payload: &Value,
    requested: &ExternalId,
) -> Result<ExternalId, JiraFailure> {
    let Some(key) = payload.get("key").and_then(Value::as_str) else {
        return Ok(requested.clone());
    };
    tracker_support::issue_key_is_safe(key, tracker::TrackerKeys::Jira)
        .map_err(|refusal| {
            read_failure(&format!(
                "{requested} answered under {key:?}, which cannot be written \
             back — {refusal}"
            ))
        })?;
    Ok(ExternalId::new(key.to_owned()))
}

/// A read never produces `Terminal`: every read failure carries the `Read`
/// operation, whose `Transport` outcome the port derives as `Retryable`.
fn read_failure(detail: &str) -> JiraFailure {
    JiraFailure::wire(Outcome::Transport, Operation::Read, detail.to_owned())
}

/// A 2xx JSON body, surfacing the structured discriminant so a port op reads
/// the granular code before the collapse to `TrackerError`.
pub(crate) fn json_body_op(
    received: &Received,
    operation: Operation,
    detail: &str,
) -> Result<Value, JiraFailure> {
    if !(200..300).contains(&received.status) {
        return Err(JiraFailure::wire(
            Outcome::Status(received.status),
            operation,
            detail.to_owned(),
        ));
    }
    serde_json::from_str(&received.body).map_err(|_| {
        JiraFailure::wire(Outcome::NonJsonBody, operation, detail.to_owned())
    })
}

/// A populated stamp is held verbatim, including Jira's colon-less `+0000`
/// offset. A blank, absent or `null` one is `NotReported`, never
/// `Reported("")`.
fn timestamp(payload: &Value) -> RemoteTimestamp {
    payload
        .pointer("/fields/updated")
        .and_then(Value::as_str)
        .filter(|stamp| !stamp.is_empty())
        .map_or(RemoteTimestamp::NotReported, |stamp| {
            RemoteTimestamp::Reported(stamp.to_owned())
        })
}

/// The JQL field a config filter key lowers to.
///
/// Config speaks the tracker's own vocabulary (`label`, `state`); JQL names the
/// field (`labels`, `status`). An unmapped key passes through and is then
/// guarded at the composer's field sink.
fn jql_field(config_key: &str) -> &str {
    match config_key {
        "label" => "labels",
        "state" => "status",
        other => other,
    }
}

/// Whether a scope names any search target at all — a base, an additional
/// entity, or the whole workspace. An empty keyed scope names nothing.
const fn names_target(entities: &EntityScope) -> bool {
    match entities {
        EntityScope::Keyed { base, additional } => {
            base.is_some() || !additional.is_empty()
        }
        EntityScope::WholeWorkspace => true,
    }
}

/// One `discover_projects` entry as a [`VisibleEntity`]: a Jira project's key
/// is both its config-facing key and its search identifier. Drops an entry
/// missing a key.
fn visible_project(project: &Value) -> Option<VisibleEntity> {
    let key = project.get("key").and_then(Value::as_str)?.to_owned();
    let name = project
        .get("name")
        .and_then(Value::as_str)
        .unwrap_or_default()
        .to_owned();
    Some(VisibleEntity {
        identifier: key.clone(),
        key,
        name,
    })
}

/// Lowers an [`EntityScope`] to the [`Search`] project fields: the base project
/// and the additional projects for a keyed scope, or `all_projects` for a
/// whole-workspace scope. The engine's pre-search resolver has already mapped
/// each entity key to its search identifier (a Jira project key is its own
/// identifier), so this is a pure shape change.
fn project_fields(
    entities: &EntityScope,
) -> (Option<String>, Vec<String>, bool) {
    match entities {
        EntityScope::Keyed { base, additional } => {
            (base.clone(), additional.clone(), false)
        }
        EntityScope::WholeWorkspace => (None, Vec::new(), true),
    }
}

/// Groups a flat `(key, value)` filter bag into one [`Family`] per JQL field,
/// preserving first-seen key order, so same-key values compose to one
/// multi-value `IN` (values OR'd) rather than repeated single-value clauses
/// (values AND'd, an empty result).
fn families_from_filters(filters: &[(String, String)]) -> Vec<Family> {
    let mut families: Vec<Family> = Vec::new();
    for (key, value) in filters {
        let field = jql_field(key).to_owned();
        if let Some(family) =
            families.iter_mut().find(|family| family.field == field)
        {
            family.values.push(value.clone());
        } else {
            families.push(Family {
                field,
                values: vec![value.clone()],
            });
        }
    }
    families
}

impl JiraClient {
    fn edit_summary_and_body(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: Option<&str>,
    ) -> Result<(), TrackerError> {
        let custom = serde_json::Map::new();
        let edit = crate::mutation::UpdateFields {
            summary: title,
            body,
            priority: None,
            assignee: None,
            reporter: None,
            parent: None,
            labels: None,
            add_labels: &[],
            remove_labels: &[],
            components: None,
            add_components: &[],
            remove_components: &[],
            custom: &custom,
            no_notify: false,
        };
        self.update_op(id, &edit).map_err(TrackerError::from)
    }
}

impl BodyDialect for JiraClient {
    fn local_body(&self, description: &str) -> Result<String, Unrenderable> {
        JiraBodyDialect.local_body(description)
    }

    fn as_pushed<'a>(&self, body: &'a str) -> Cow<'a, str> {
        JiraBodyDialect.as_pushed(body)
    }

    fn rejects(&self, body: &str) -> bool {
        JiraBodyDialect.rejects(body)
    }

    fn unstorable(&self, body: &str) -> Option<Unstorable> {
        JiraBodyDialect.unstorable(body)
    }

    fn is_wire_document(&self, body: &str) -> bool {
        JiraBodyDialect.is_wire_document(body)
    }
}

impl RemoteTracker for JiraClient {
    fn create(
        &self,
        title: &str,
        body: &str,
        kind: &str,
    ) -> Result<ExternalId, TrackerError> {
        let issue_type = if kind.is_empty() {
            crate::mutation::IssueType::Default
        } else {
            crate::mutation::IssueType::Name(kind)
        };
        let custom = serde_json::Map::new();
        let fields = crate::mutation::CreateFields {
            summary: title,
            body,
            issue_type,
            project: None,
            assignee: None,
            reporter: None,
            priority: None,
            labels: &[],
            components: &[],
            parent: None,
            custom: &custom,
        };
        self.create_op(&fields).map_err(TrackerError::from)
    }

    fn update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: &str,
    ) -> Result<(), TrackerError> {
        self.edit_summary_and_body(id, title, Some(body))
    }

    fn retitle(
        &self,
        id: &ExternalId,
        title: &str,
    ) -> Result<(), TrackerError> {
        self.edit_summary_and_body(id, Some(title), None)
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
        // The request is a set: duplicates are ignored.
        let mut seen = BTreeSet::new();
        let requested: Vec<&ExternalId> = ids
            .iter()
            .filter(|id| seen.insert(id.as_str().to_owned()))
            .collect();
        // An empty request makes no remote call: composing `key in ()` would
        // produce malformed JQL and fail the whole sync.
        if requested.is_empty() {
            return Ok(outcome);
        }
        for id in &requested {
            tracker_support::identifier_is_safe(id.as_str()).map_err(
                |refusal| {
                    TrackerError::from(JiraFailure::UnsafeQueryId {
                        identifier: id.as_str().to_owned(),
                        reason: refusal.to_string(),
                    })
                },
            )?;
        }

        let deadline = self.transport.deadline();
        for chunk in requested.chunks(CHUNK) {
            match self.fetch_chunk(chunk, &deadline) {
                Ok(found) => {
                    for id in chunk {
                        let stamp = found
                            .iter()
                            .find(|(key, _)| key == id.as_str())
                            .map(|(_, stamp)| stamp.clone());
                        match stamp {
                            Some(stamp) => {
                                outcome.found.push(((*id).clone(), stamp));
                            }
                            None => outcome.absent.push((*id).clone()),
                        }
                    }
                }
                Err(stop) => {
                    let (reason, class) = match stop {
                        ChunkStop::CapHit(reason) => {
                            (reason, Completeness::CapHit)
                        }
                        ChunkStop::Transient(reason) => {
                            (reason, Completeness::Transient)
                        }
                    };
                    outcome.completeness = outcome.completeness.merge(class);
                    tracing::warn!(
                        reason = %reason,
                        keys = chunk.len(),
                        "jira fetch_all: chunk unaccounted for"
                    );
                    outcome
                        .indeterminate
                        .extend(chunk.iter().map(|id| (*id).clone()));
                }
            }
        }
        // Absence is only provable from a complete retrieval: a cap-hit or a
        // transient failure anywhere demotes every would-be-absent id to
        // indeterminate.
        if !outcome.completeness.is_complete() {
            outcome.indeterminate.append(&mut outcome.absent);
        }
        Ok(outcome)
    }

    fn resolve_scope(
        &self,
        scope: &SearchScope,
    ) -> Result<SearchScope, ScopeError> {
        // Jira project keys are their own search identifiers, so resolution is
        // the structural target check alone — no key substitution.
        if !names_target(&scope.entities) {
            return Err(ScopeError {
                detail: "E_JQL_NO_PROJECT: specify a project or all_projects, \
                         or run --push-only to push without discovery"
                    .to_owned(),
            });
        }
        Ok(scope.clone())
    }

    fn search(&self, scope: &SearchScope) -> Result<Discovery, TrackerError> {
        self.discover(scope)
    }

    fn enumerate_visible_entities(
        &self,
    ) -> Result<Vec<VisibleEntity>, TrackerError> {
        let discovered = self.discover_projects().map_err(|error| {
            TrackerError::from(JiraFailure::ReadFailure {
                detail: error.to_string(),
            })
        })?;
        Ok(discovered
            .get("projects")
            .and_then(Value::as_array)
            .map(|projects| {
                projects.iter().filter_map(visible_project).collect()
            })
            .unwrap_or_default())
    }

    fn preview_create(
        &self,
        kind: &str,
    ) -> Result<CreatePreview, TrackerError> {
        let project = self.resolve_project()?;
        let issue_type = if kind.is_empty() {
            FieldResolution::Unset
        } else {
            FieldResolution::Resolved(kind.to_owned())
        };
        Ok(CreatePreview {
            project,
            issue_type,
        })
    }

    fn validate_update(
        &self,
        _id: &ExternalId,
        title: Option<&str>,
        body: Option<&str>,
    ) -> ValidationOutcome {
        let mut reasons = Vec::new();
        if title.is_some_and(|title| title.trim().is_empty()) {
            reasons.push(
                "summary is required but the payload leaves it empty"
                    .to_owned(),
            );
        }
        if let Some(Err(error)) =
            body.map(|body| markdown_to_document(body, None))
        {
            reasons.push(format!("description could not be composed: {error}"));
        }
        if reasons.is_empty() {
            ValidationOutcome::Valid
        } else {
            ValidationOutcome::Rejected { reasons }
        }
    }
}
