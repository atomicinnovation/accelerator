//! A recording fake for `tracker::RemoteTracker`, plus the contract harness
//! in [`contract`] that every implementation — this fake included — must
//! satisfy.
//!
//! The `ContractSubject` accessors panic when a subject was not configured
//! for the condition they supply: that is a test-setup mistake in the
//! caller, not a runtime condition to recover from.
#![allow(clippy::expect_used, clippy::missing_panics_doc)]

pub mod contract;
mod dotted_tokens;
pub mod evidence;
mod linear_autolinker;
mod linear_escapes;
mod rewrite;
pub mod seed;
mod shared;

pub use crate::dotted_tokens::dotted_tokens;
pub use crate::linear_autolinker::linear_leaves_bare;
pub use crate::linear_escapes::hand_escaped_for_linear;
pub use crate::linear_escapes::BOTH_LINEAR_ESCAPES;
pub use crate::linear_escapes::NEEDS_BOTH_LINEAR_ESCAPES;
pub use crate::rewrite::Rewrite;

pub use crate::shared::SharedTracker;

use std::borrow::Cow;
use std::cell::RefCell;
use std::sync::Arc;
use std::sync::Condvar;
use std::sync::Mutex;
use std::sync::PoisonError;

use tracker::BodyDialect;
use tracker::Completeness;
use tracker::CreatePreview;
use tracker::Discovery;
use tracker::ExternalId;
use tracker::FetchOutcome;
use tracker::Located;
use tracker::PlainDialect;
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

/// One call the fake observed, carrying enough of the request for a test to
/// assert the whole-content contract rather than only the call count.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Call {
    Create {
        title: String,
        body: String,
        kind: String,
    },
    Update {
        id: ExternalId,
        title: Option<String>,
        body: String,
    },
    Retitle {
        id: ExternalId,
        title: String,
    },
    Show {
        id: ExternalId,
    },
    Locate {
        id: ExternalId,
    },
    FetchAll {
        ids: Vec<ExternalId>,
    },
    Search {
        scope: SearchScope,
    },
    ResolveScope {
        scope: SearchScope,
    },
    EnumerateVisibleEntities,
    PreviewCreate {
        kind: String,
    },
    ValidateUpdate {
        id: ExternalId,
        title: Option<String>,
        body: Option<String>,
    },
}

#[derive(Debug, Default)]
struct ParkState {
    parked: bool,
    released: bool,
}

/// Holds a parked `create` until released. Clones share one parking spot.
#[derive(Debug, Clone, Default)]
pub struct ParkHandle(Arc<(Mutex<ParkState>, Condvar)>);

impl ParkHandle {
    fn park(&self) {
        let (state, signal) = &*self.0;
        state.lock().unwrap_or_else(PoisonError::into_inner).parked = true;
        signal.notify_all();
        let held = state.lock().unwrap_or_else(PoisonError::into_inner);
        drop(
            signal
                .wait_while(held, |parking| !parking.released)
                .unwrap_or_else(PoisonError::into_inner),
        );
    }

    /// Blocks until a `create` has parked.
    pub fn wait_parked(&self) {
        let (state, signal) = &*self.0;
        let held = state.lock().unwrap_or_else(PoisonError::into_inner);
        drop(
            signal
                .wait_while(held, |parking| !parking.parked)
                .unwrap_or_else(PoisonError::into_inner),
        );
    }

    /// Lets the parked `create`, and any later one, continue.
    pub fn release(&self) {
        let (state, signal) = &*self.0;
        state
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .released = true;
        signal.notify_all();
    }
}

/// What runs after a write to an issue lands.
type WriteHook = Box<dyn Fn(&ExternalId) + Send>;

/// A `RemoteTracker` fake that records every call it receives and can be
/// configured to fail in the shapes the sync engine must survive.
pub struct RecordingTracker {
    issues: RefCell<Vec<(ExternalId, RemoteIssue)>>,
    unprovable: Vec<ExternalId>,
    show_failures: Vec<(ExternalId, TrackerError)>,
    /// Keys an issue was once held under, each paired with the key it moved
    /// to: `show` and `locate` follow them, as Jira does, and `fetch_all`
    /// does not.
    moves: Vec<(ExternalId, ExternalId)>,
    /// Issues `fetch_all` finds under their held key but `show` answers
    /// under another — a move landing between the two reads.
    shown_under: Vec<(ExternalId, ExternalId)>,
    not_found: Vec<ExternalId>,
    locate_failures: Vec<(ExternalId, TrackerError)>,
    shows_before_failure: Option<(usize, TrackerError)>,
    update_failures: Vec<(ExternalId, TrackerError)>,
    create_failure: Option<(TrackerError, bool)>,
    /// How many creates fail before the rest succeed; `None` fails every one.
    create_failures_left: RefCell<Option<usize>>,
    park: Option<ParkHandle>,
    preview_failure: Option<TrackerError>,
    fetch_all_failure: Option<TrackerError>,
    scope_refusal: Option<ScopeError>,
    rewrites_scope_filters: bool,
    search_failure: Option<TrackerError>,
    /// The entities `enumerate_visible_entities` reports, for driving the
    /// broadened-scope resolver.
    visible_entities: Vec<VisibleEntity>,
    /// A transient failure `enumerate_visible_entities` reports instead of a
    /// visible set, for the degrade-around-enumeration-failure path.
    enumerate_failure: Option<TrackerError>,
    /// The completeness the bulk keyed read reports. `CapHit` drives the
    /// fail-loud abort path, distinct from `truncating`'s out-of-scope
    /// `indeterminate`.
    keyed_read_completeness: Completeness,
    search_result: RefCell<Option<Discovery>>,
    preview: RefCell<Option<CreatePreview>>,
    next_id: RefCell<u32>,
    /// The prefix created issues' keys take; `REC` when unset.
    key_prefix: Option<String>,
    dialect: Box<dyn BodyDialect + Send>,
    rewrite: Option<Rewrite>,
    after_write: Option<WriteHook>,
    calls: RefCell<Vec<Call>>,
}

impl RecordingTracker {
    #[must_use]
    pub fn holding(issues: Vec<(ExternalId, RemoteIssue)>) -> Self {
        Self {
            issues: RefCell::new(issues),
            unprovable: Vec::new(),
            show_failures: Vec::new(),
            moves: Vec::new(),
            shown_under: Vec::new(),
            not_found: Vec::new(),
            locate_failures: Vec::new(),
            shows_before_failure: None,
            update_failures: Vec::new(),
            create_failure: None,
            create_failures_left: RefCell::new(None),
            park: None,
            preview_failure: None,
            fetch_all_failure: None,
            scope_refusal: None,
            rewrites_scope_filters: false,
            search_failure: None,
            visible_entities: Vec::new(),
            enumerate_failure: None,
            keyed_read_completeness: Completeness::Complete,
            search_result: RefCell::new(None),
            preview: RefCell::new(None),
            next_id: RefCell::new(1),
            key_prefix: None,
            dialect: Box::new(PlainDialect),
            rewrite: None,
            after_write: None,
            calls: RefCell::new(Vec::new()),
        }
    }

    /// Holds `issues`, storing every description as Linear would once it
    /// applies `rewrite`, on `show` and on every write.
    #[must_use]
    pub fn rewriting(
        issues: Vec<(ExternalId, RemoteIssue)>,
        rewrite: Rewrite,
    ) -> Self {
        Self {
            rewrite: Some(rewrite),
            ..Self::holding(issues)
        }
    }

    /// `projected` with its description as this tracker stores it.
    fn stored(&self, projected: &str) -> String {
        match (self.rewrite, projected.split_once('\n')) {
            (Some(rewrite), Some((title, description))) => {
                format!("{title}\n{}", rewrite.apply(description))
            }
            _ => projected.to_owned(),
        }
    }

    /// Answers every body rule through `dialect`, so a test can drive a
    /// tracker whose stored descriptions differ from local Markdown.
    #[must_use]
    pub fn with_dialect(
        mut self,
        dialect: Box<dyn BodyDialect + Send>,
    ) -> Self {
        self.dialect = dialect;
        self
    }

    /// Runs `hook` with the issue's key after each `update` or `retitle`
    /// lands, so a test can change the local corpus mid-run.
    #[must_use]
    pub fn after_writing(
        mut self,
        hook: impl Fn(&ExternalId) + Send + 'static,
    ) -> Self {
        self.after_write = Some(Box::new(hook));
        self
    }

    fn landed(&self, id: &ExternalId) {
        if let Some(hook) = &self.after_write {
            hook(id);
        }
    }

    /// Creates each issue under `<prefix>-<n>`, as a tracker answering with
    /// a key of its own shape would.
    #[must_use]
    pub fn creating_under(mut self, prefix: &str) -> Self {
        self.key_prefix = Some(prefix.to_owned());
        self
    }

    /// A tracker whose bulk retrieval cannot account for `unprovable`: those
    /// ids come back `indeterminate`, never `absent`.
    #[must_use]
    pub fn truncating(
        issues: Vec<(ExternalId, RemoteIssue)>,
        unprovable: Vec<ExternalId>,
    ) -> Self {
        Self {
            unprovable,
            ..Self::holding(issues)
        }
    }

    /// A tracker whose write to any id in `lossy` goes unacknowledged: the
    /// fake cannot say whether the mutation applied, so it reports
    /// `Terminal`.
    #[must_use]
    pub fn losing(
        issues: Vec<(ExternalId, RemoteIssue)>,
        lossy: Vec<ExternalId>,
    ) -> Self {
        let mut tracker = Self::holding(issues);
        for id in lossy {
            let detail =
                format!("fake: update {id} failed, response lost after send");
            tracker
                .update_failures
                .push((id, TrackerError::Terminal { detail }));
        }
        tracker
    }

    #[must_use]
    pub fn failing_update(
        mut self,
        id: ExternalId,
        error: TrackerError,
    ) -> Self {
        self.update_failures.push((id, error));
        self
    }

    #[must_use]
    pub fn failing_create(mut self, error: TrackerError) -> Self {
        self.create_failure = Some((error, false));
        self
    }

    /// Fails only the first create with `error`; later creates succeed.
    #[must_use]
    pub fn failing_create_once(mut self, error: TrackerError) -> Self {
        self.create_failure = Some((error, false));
        self.create_failures_left = RefCell::new(Some(1));
        self
    }

    /// Parks the next `create` until the returned handle releases it, so a
    /// test can hold one promotion mid-flight while another contends.
    pub fn parking_create(&mut self) -> ParkHandle {
        let handle = ParkHandle::default();
        self.park = Some(handle.clone());
        handle
    }

    /// The terminal-failure-that-in-fact-succeeded shape: the issue is
    /// recorded as created, then the call reports `error`.
    #[must_use]
    pub fn creating_then_failing(mut self, error: TrackerError) -> Self {
        self.create_failure = Some((error, true));
        self
    }

    /// A tracker whose `preview_create` cannot reach the remote and so
    /// reports the failure rather than a resolution — the transport-failure
    /// path the create-preview gate must degrade around, distinct from an
    /// `Unresolvable` field.
    #[must_use]
    pub fn failing_preview(mut self, error: TrackerError) -> Self {
        self.preview_failure = Some(error);
        self
    }

    /// A tracker whose `fetch_all` fails pre-flight, before any request is
    /// sent.
    #[must_use]
    pub fn failing_fetch_all(mut self, error: TrackerError) -> Self {
        self.fetch_all_failure = Some(error);
        self
    }

    #[must_use]
    pub fn failing_show(mut self, id: ExternalId, error: TrackerError) -> Self {
        self.show_failures.push((id, error));
        self
    }

    /// The first `succeeding` calls to `show` answer; each later one fails.
    #[must_use]
    pub fn failing_shows_after(
        mut self,
        succeeding: usize,
        error: TrackerError,
    ) -> Self {
        self.shows_before_failure = Some((succeeding, error));
        self
    }

    /// Moves the issue held under `old` to `new`: `fetch_all` no longer finds
    /// `old`, while `show` and `locate` answer `old` with the issue under
    /// `new`.
    #[must_use]
    pub fn moving(self, old: &ExternalId, new: &ExternalId) -> Self {
        for (held, _) in self.issues.borrow_mut().iter_mut() {
            if held == old {
                *held = new.clone();
            }
        }
        let mut tracker = self;
        tracker.moves.push((old.clone(), new.clone()));
        tracker
    }

    /// `fetch_all` still finds the issue under `held`, but `show` answers it
    /// under `shown`.
    #[must_use]
    pub fn showing_under(
        mut self,
        held: &ExternalId,
        shown: &ExternalId,
    ) -> Self {
        self.shown_under.push((held.clone(), shown.clone()));
        self
    }

    /// `locate(id)` answers that no issue has the key.
    #[must_use]
    pub fn not_found(mut self, id: &ExternalId) -> Self {
        self.not_found.push(id.clone());
        self
    }

    #[must_use]
    pub fn failing_locate(
        mut self,
        id: &ExternalId,
        error: TrackerError,
    ) -> Self {
        self.locate_failures.push((id.clone(), error));
        self
    }

    /// A tracker whose `resolve_scope` refuses with `error`, so a run can be
    /// driven into the pre-flight discovery refusal without a real client.
    #[must_use]
    pub fn refusing_scope(mut self, error: ScopeError) -> Self {
        self.scope_refusal = Some(error);
        self
    }

    /// A tracker whose `resolve_scope` resolves every filter value, as a
    /// provider that turns configured names into ids does, so a test can tell
    /// the resolved scope from the configured one wherever it is used.
    #[must_use]
    pub const fn rewriting_scope_filters(mut self) -> Self {
        self.rewrites_scope_filters = true;
        self
    }

    /// A tracker whose `search` refuses on configuration with `detail`.
    #[must_use]
    pub fn refusing_search_as_unconfigured(self, detail: &str) -> Self {
        self.failing_search(TrackerError::Unconfigured {
            detail: detail.to_owned(),
        })
    }

    /// A tracker whose `search` fails with `error`, so the discovery-failure
    /// and discovery-refusal report paths can be driven without a real client.
    /// The error must be `Retryable` or `Unconfigured` — the port contract
    /// forbids `Terminal` on a read.
    #[must_use]
    pub fn failing_search(mut self, error: TrackerError) -> Self {
        self.search_failure = Some(error);
        self
    }

    /// Seeds the visible entities `enumerate_visible_entities` reports, so the
    /// broadened-scope resolver can confirm (or fail to confirm) a configured
    /// `additional_*` entity against the credential's live set.
    #[must_use]
    pub fn seeing(mut self, entities: Vec<VisibleEntity>) -> Self {
        self.visible_entities = entities;
        self
    }

    /// A tracker whose `enumerate_visible_entities` fails transiently, so the
    /// resolver's degrade-around-enumeration-failure path can be driven. The
    /// error must be `Retryable` — a read never produces `Terminal`.
    #[must_use]
    pub fn failing_enumeration(mut self, error: TrackerError) -> Self {
        self.enumerate_failure = Some(error);
        self
    }

    /// Seeds the discovery `search` returns. `complete` maps to
    /// [`Completeness::Complete`]; an incomplete discovery is seeded as
    /// [`Completeness::Transient`] — enough to drive the engine's
    /// incomplete-discovery refusal, whose cap-hit-vs-transient message wording
    /// is exercised separately at its own unit.
    #[must_use]
    pub fn discovering(
        self,
        found: Vec<(ExternalId, RemoteTimestamp)>,
        complete: bool,
    ) -> Self {
        let completeness = if complete {
            Completeness::Complete
        } else {
            Completeness::Transient
        };
        *self.search_result.borrow_mut() = Some(Discovery {
            found,
            completeness,
        });
        self
    }

    /// A tracker whose bulk keyed read reports a `max_pages` cap-hit: every id
    /// it accounts for stays `found`, but the outcome carries
    /// [`Completeness::CapHit`] and no id is ever `absent`. Drives the
    /// fail-loud keyed-read abort, distinct from `truncating`'s out-of-scope
    /// `indeterminate`.
    #[must_use]
    pub fn capping_keyed_read(issues: Vec<(ExternalId, RemoteIssue)>) -> Self {
        Self {
            keyed_read_completeness: Completeness::CapHit,
            ..Self::holding(issues)
        }
    }

    /// A tracker whose bulk keyed read was cut short transiently: the outcome
    /// carries [`Completeness::Transient`] and any unseen id is
    /// `indeterminate`, never `absent`. Drives the degrade-and-proceed path,
    /// distinct from the fail-loud `capping_keyed_read`.
    #[must_use]
    pub fn transient_keyed_read(
        issues: Vec<(ExternalId, RemoteIssue)>,
    ) -> Self {
        Self {
            keyed_read_completeness: Completeness::Transient,
            ..Self::holding(issues)
        }
    }

    /// Seeds the create preview.
    #[must_use]
    pub fn previewing(self, preview: CreatePreview) -> Self {
        *self.preview.borrow_mut() = Some(preview);
        self
    }

    #[must_use]
    pub fn calls(&self) -> Vec<Call> {
        self.calls.borrow().clone()
    }

    /// Replaces the stored issue under `issue.key`, as an edit made in the
    /// tracker itself would, recording no call.
    pub fn edit_remotely(&self, issue: RemoteIssue) {
        let mut issues = self.issues.borrow_mut();
        match issues.iter_mut().find(|(known, _)| known == &issue.key) {
            Some(entry) => entry.1 = issue,
            None => issues.push((issue.key.clone(), issue)),
        }
    }

    fn issue(&self, id: &ExternalId) -> Option<RemoteIssue> {
        self.issues
            .borrow()
            .iter()
            .find(|(known, _)| known == id)
            .map(|(known, issue)| RemoteIssue {
                key: known.clone(),
                updated: issue.updated.clone(),
                body: self.stored(&issue.body),
            })
    }

    fn current_key(&self, requested: &ExternalId) -> ExternalId {
        self.moves
            .iter()
            .find(|(old, _)| old == requested)
            .map_or_else(|| requested.clone(), |(_, new)| new.clone())
    }

    fn read(&self, id: &ExternalId) -> Option<RemoteIssue> {
        let mut issue = self.issue(&self.current_key(id))?;
        if let Some((_, shown)) =
            self.shown_under.iter().find(|(held, _)| held == id)
        {
            issue.key = shown.clone();
        }
        Some(issue)
    }

    fn allocate_id(&self) -> ExternalId {
        let mut next = self.next_id.borrow_mut();
        let prefix = self.key_prefix.as_deref().unwrap_or("REC");
        let id = ExternalId::new(format!("{prefix}-{next}"));
        *next += 1;
        id
    }
}

impl BodyDialect for RecordingTracker {
    fn local_body(&self, description: &str) -> Result<String, Unrenderable> {
        self.dialect.local_body(description)
    }

    fn as_pushed<'a>(&self, body: &'a str) -> Cow<'a, str> {
        self.dialect.as_pushed(body)
    }

    fn rejects(&self, body: &str) -> bool {
        self.dialect.rejects(body)
    }

    fn unstorable(&self, body: &str) -> Option<Unstorable> {
        self.dialect.unstorable(body)
    }

    fn is_wire_document(&self, body: &str) -> bool {
        self.dialect.is_wire_document(body)
    }
}

impl RemoteTracker for RecordingTracker {
    fn create(
        &self,
        title: &str,
        body: &str,
        kind: &str,
    ) -> Result<ExternalId, TrackerError> {
        self.calls.borrow_mut().push(Call::Create {
            title: title.to_owned(),
            body: body.to_owned(),
            kind: kind.to_owned(),
        });

        if let Some(park) = &self.park {
            park.park();
        }

        let fails = self.create_failure.is_some()
            && self
                .create_failures_left
                .borrow()
                .is_none_or(|left| left > 0);
        if let Some(left) = self.create_failures_left.borrow_mut().as_mut() {
            *left = left.saturating_sub(1);
        }
        if let Some((error, also_creates)) =
            self.create_failure.as_ref().filter(|_| fails)
        {
            if *also_creates {
                let id = self.allocate_id();
                self.issues.borrow_mut().push((
                    id.clone(),
                    RemoteIssue {
                        key: id,
                        updated: RemoteTimestamp::NotReported,
                        body: format!("{title}\n{body}"),
                    },
                ));
            }
            return Err(error.clone());
        }

        let id = self.allocate_id();
        self.issues.borrow_mut().push((
            id.clone(),
            RemoteIssue {
                key: id.clone(),
                updated: RemoteTimestamp::NotReported,
                body: format!("{title}\n{body}"),
            },
        ));
        Ok(id)
    }

    fn update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: &str,
    ) -> Result<(), TrackerError> {
        self.calls.borrow_mut().push(Call::Update {
            id: id.clone(),
            title: title.map(str::to_owned),
            body: body.to_owned(),
        });

        if let Some((_, error)) =
            self.update_failures.iter().find(|(known, _)| known == id)
        {
            return Err(error.clone());
        }

        let mut issues = self.issues.borrow_mut();
        match issues.iter_mut().find(|(known, _)| known == id) {
            Some(entry) => {
                let title = title.map_or_else(
                    || stored_title(&entry.1.body).to_owned(),
                    str::to_owned,
                );
                entry.1.body = format!("{title}\n{body}");
                drop(issues);
                self.landed(id);
                Ok(())
            }
            None => Err(TrackerError::Retryable {
                detail: format!("fake: update {id} rejected, no such issue"),
            }),
        }
    }

    fn retitle(
        &self,
        id: &ExternalId,
        title: &str,
    ) -> Result<(), TrackerError> {
        self.calls.borrow_mut().push(Call::Retitle {
            id: id.clone(),
            title: title.to_owned(),
        });

        if let Some((_, error)) =
            self.update_failures.iter().find(|(known, _)| known == id)
        {
            return Err(error.clone());
        }

        let mut issues = self.issues.borrow_mut();
        match issues.iter_mut().find(|(known, _)| known == id) {
            Some(entry) => {
                let description = entry
                    .1
                    .body
                    .split_once('\n')
                    .map_or("", |(_, description)| description);
                entry.1.body = format!("{title}\n{description}");
                drop(issues);
                self.landed(id);
                Ok(())
            }
            None => Err(TrackerError::Retryable {
                detail: format!("fake: retitle {id} rejected, no such issue"),
            }),
        }
    }

    fn show(&self, id: &ExternalId) -> Result<RemoteIssue, TrackerError> {
        self.calls.borrow_mut().push(Call::Show { id: id.clone() });

        if let Some((succeeding, error)) = &self.shows_before_failure {
            let shown = self
                .calls
                .borrow()
                .iter()
                .filter(|call| matches!(call, Call::Show { .. }))
                .count();
            if shown > *succeeding {
                return Err(error.clone());
            }
        }

        if let Some((_, error)) =
            self.show_failures.iter().find(|(known, _)| known == id)
        {
            return Err(error.clone());
        }

        self.read(id).ok_or_else(|| TrackerError::Retryable {
            detail: format!("fake: show {id} failed, connection refused"),
        })
    }

    fn locate(&self, id: &ExternalId) -> Result<Located, TrackerError> {
        self.calls
            .borrow_mut()
            .push(Call::Locate { id: id.clone() });

        if let Some((_, error)) =
            self.locate_failures.iter().find(|(known, _)| known == id)
        {
            return Err(error.clone());
        }
        if self.not_found.contains(id) {
            return Ok(Located::NotFound);
        }
        self.read(id).map(Located::Found).ok_or_else(|| {
            TrackerError::Retryable {
                detail: format!("fake: locate {id} failed, connection refused"),
            }
        })
    }

    fn fetch_all(
        &self,
        ids: &[ExternalId],
    ) -> Result<FetchOutcome, TrackerError> {
        self.calls
            .borrow_mut()
            .push(Call::FetchAll { ids: ids.to_vec() });
        if let Some(error) = &self.fetch_all_failure {
            return Err(error.clone());
        }

        let mut outcome = FetchOutcome {
            found: Vec::new(),
            absent: Vec::new(),
            indeterminate: Vec::new(),
            completeness: self.keyed_read_completeness,
        };
        let mut requested: Vec<&ExternalId> = ids.iter().collect();
        requested.sort_by(|a, b| a.as_str().cmp(b.as_str()));
        requested.dedup();
        for id in requested {
            match self.issue(id) {
                Some(issue) => {
                    outcome.found.push((id.clone(), issue.updated));
                }
                None if self.unprovable.contains(id) => {
                    outcome.indeterminate.push(id.clone());
                }
                // A cap-hit read is not provably complete, so an unseen id is
                // indeterminate, never absent.
                None if !outcome.completeness.is_complete() => {
                    outcome.indeterminate.push(id.clone());
                }
                None => outcome.absent.push(id.clone()),
            }
        }
        Ok(outcome)
    }

    fn search(&self, scope: &SearchScope) -> Result<Discovery, TrackerError> {
        self.calls.borrow_mut().push(Call::Search {
            scope: scope.clone(),
        });
        if let Some(error) = &self.search_failure {
            return Err(error.clone());
        }
        Ok(self.search_result.borrow().clone().unwrap_or(Discovery {
            found: Vec::new(),
            completeness: Completeness::Complete,
        }))
    }

    fn resolve_scope(
        &self,
        scope: &SearchScope,
    ) -> Result<SearchScope, ScopeError> {
        self.calls.borrow_mut().push(Call::ResolveScope {
            scope: scope.clone(),
        });
        if let Some(refusal) = &self.scope_refusal {
            return Err(refusal.clone());
        }
        let mut resolved = scope.clone();
        if self.rewrites_scope_filters {
            for (_, value) in &mut resolved.filters {
                *value = format!("resolved:{value}");
            }
        }
        Ok(resolved)
    }

    fn enumerate_visible_entities(
        &self,
    ) -> Result<Vec<VisibleEntity>, TrackerError> {
        self.calls.borrow_mut().push(Call::EnumerateVisibleEntities);
        if let Some(error) = &self.enumerate_failure {
            return Err(error.clone());
        }
        Ok(self.visible_entities.clone())
    }

    fn preview_create(
        &self,
        kind: &str,
    ) -> Result<CreatePreview, TrackerError> {
        self.calls.borrow_mut().push(Call::PreviewCreate {
            kind: kind.to_owned(),
        });
        if let Some(error) = &self.preview_failure {
            return Err(error.clone());
        }
        Ok(self.preview.borrow().clone().unwrap_or(CreatePreview {
            project: tracker::FieldResolution::Unset,
            issue_type: tracker::FieldResolution::Unset,
        }))
    }

    fn validate_update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: Option<&str>,
    ) -> ValidationOutcome {
        self.calls.borrow_mut().push(Call::ValidateUpdate {
            id: id.clone(),
            title: title.map(str::to_owned),
            body: body.map(str::to_owned),
        });
        validate_local_payload(title)
    }
}

fn stored_title(projected: &str) -> &str {
    projected
        .split_once('\n')
        .map_or(projected, |(title, _)| title)
}

/// Both providers' `validate_update` is a local composition check whose only
/// locally-detectable omission is an empty title: the composed payload's
/// summary/title field would be blank.
fn validate_local_payload(title: Option<&str>) -> ValidationOutcome {
    if title.is_some_and(|title| title.trim().is_empty()) {
        ValidationOutcome::Rejected {
            reasons: vec![
                "title is required but the payload leaves it empty".to_owned()
            ],
        }
    } else {
        ValidationOutcome::Valid
    }
}

impl contract::ContractSubject for RecordingTracker {
    fn tracker(&self) -> &dyn RemoteTracker {
        self
    }

    fn unaccountable_id(&self) -> ExternalId {
        self.unprovable
            .first()
            .cloned()
            .expect("configure this subject with `truncating` first")
    }

    fn unreadable_id(&self) -> ExternalId {
        self.show_failures
            .first()
            .map(|(id, _)| id.clone())
            .expect("configure this subject with `failing_show` first")
    }

    fn moved_issue(&self) -> Option<(ExternalId, ExternalId)> {
        self.moves.first().cloned()
    }
}

#[cfg(test)]
#[allow(clippy::expect_used, clippy::unwrap_used)]
mod tests {
    use super::*;

    fn issue(stamp: &str, body: &str) -> RemoteIssue {
        RemoteIssue {
            key: ExternalId::new("REC-1".to_owned()),
            updated: RemoteTimestamp::Reported(stamp.to_owned()),
            body: body.to_owned(),
        }
    }

    #[test]
    fn truncating_omits_the_ids_it_claims_to() {
        let seen = ExternalId::new("REC-1".to_owned());
        let unseen = ExternalId::new("REC-2".to_owned());
        let tracker = RecordingTracker::truncating(
            vec![(seen.clone(), issue("t", "body"))],
            vec![unseen.clone()],
        );

        let outcome = tracker
            .fetch_all(&[seen.clone(), unseen.clone()])
            .expect("fetch_all never fails against this fake");

        assert_eq!(
            outcome.found.iter().map(|(id, _)| id).collect::<Vec<_>>(),
            vec![&seen]
        );
        assert!(outcome.absent.is_empty());
        assert_eq!(outcome.indeterminate, vec![unseen]);
    }

    #[test]
    fn losing_drops_the_write() {
        let id = ExternalId::new("REC-1".to_owned());
        let tracker = RecordingTracker::losing(
            vec![(id.clone(), issue("t", "body"))],
            vec![id.clone()],
        );

        let result = tracker.update(&id, Some("New title"), "New body");

        assert_eq!(
            result,
            Err(TrackerError::Terminal {
                detail: format!(
                    "fake: update {id} failed, response lost after send"
                )
            })
        );
    }

    #[test]
    fn calls_records_each_operation_once_and_in_order() {
        let id = ExternalId::new("REC-1".to_owned());
        let tracker =
            RecordingTracker::holding(vec![(id.clone(), issue("t", "body"))]);

        tracker
            .create("Title", "Body", "story")
            .expect("create succeeds against this fake");
        tracker
            .update(&id, Some("New title"), "New body")
            .expect("update succeeds against this fake");
        tracker.show(&id).expect("show succeeds against this fake");
        tracker
            .fetch_all(std::slice::from_ref(&id))
            .expect("fetch_all never fails against this fake");

        let calls = tracker.calls();
        assert_eq!(calls.len(), 4);
        assert!(matches!(calls[0], Call::Create { .. }));
        assert!(matches!(calls[1], Call::Update { .. }));
        assert!(matches!(calls[2], Call::Show { .. }));
        assert!(matches!(calls[3], Call::FetchAll { .. }));
    }

    #[test]
    fn an_edit_made_remotely_is_shown_and_records_no_call() {
        let id = ExternalId::new("REC-1".to_owned());
        let tracker = RecordingTracker::holding(Vec::new());
        let edited = RemoteIssue {
            key: id.clone(),
            updated: RemoteTimestamp::Reported("later".to_owned()),
            body: "Title\nEdited\n".to_owned(),
        };

        tracker.edit_remotely(edited.clone());

        assert!(tracker.calls().is_empty());
        assert_eq!(tracker.show(&id), Ok(edited));
    }

    #[test]
    fn each_failure_seam_returns_the_class_it_was_built_with() {
        let update_target = ExternalId::new("REC-1".to_owned());
        let show_target = ExternalId::new("REC-2".to_owned());
        let retryable = TrackerError::Retryable {
            detail: "boom".to_owned(),
        };
        let terminal = TrackerError::Terminal {
            detail: "boom".to_owned(),
        };

        let update_failing = RecordingTracker::holding(vec![(
            update_target.clone(),
            issue("t", "body"),
        )])
        .failing_update(update_target.clone(), retryable.clone());
        assert_eq!(
            update_failing.update(&update_target, Some("t"), "b"),
            Err(retryable.clone())
        );

        let show_failing = RecordingTracker::holding(Vec::new())
            .failing_show(show_target.clone(), terminal.clone());
        assert_eq!(show_failing.show(&show_target), Err(terminal.clone()));

        let create_failing = RecordingTracker::holding(Vec::new())
            .failing_create(retryable.clone());
        assert_eq!(create_failing.create("t", "b", "story"), Err(retryable));
        assert!(create_failing.calls().len() == 1);

        let creating_then_failing = RecordingTracker::holding(Vec::new())
            .creating_then_failing(terminal.clone());
        assert_eq!(
            creating_then_failing.create("t", "b", "story"),
            Err(terminal)
        );
        let outcome = creating_then_failing
            .fetch_all(&[ExternalId::new("REC-1".to_owned())])
            .expect("fetch_all never fails against this fake");
        assert_eq!(outcome.found.len(), 1);
    }

    #[test]
    fn records_resolve_then_enumerate_in_order() {
        let tracker = RecordingTracker::holding(Vec::new());
        let scope = SearchScope {
            entities: tracker::EntityScope::WholeWorkspace,
            filters: vec![("label".to_owned(), "bug".to_owned())],
        };

        tracker
            .resolve_scope(&scope)
            .expect("the fake accepts the scope");
        tracker
            .enumerate_visible_entities()
            .expect("the fake enumerates");

        assert_eq!(
            tracker.calls(),
            vec![Call::ResolveScope { scope }, Call::EnumerateVisibleEntities,]
        );
    }

    #[test]
    fn a_rewriting_tracker_resolves_every_filter_value() {
        let tracker =
            RecordingTracker::holding(Vec::new()).rewriting_scope_filters();
        let scope = SearchScope {
            entities: tracker::EntityScope::WholeWorkspace,
            filters: vec![
                ("label".to_owned(), "bug".to_owned()),
                ("state".to_owned(), "Todo".to_owned()),
            ],
        };

        let resolved = tracker.resolve_scope(&scope).expect("resolved");

        assert_eq!(
            resolved.filters,
            vec![
                ("label".to_owned(), "resolved:bug".to_owned()),
                ("state".to_owned(), "resolved:Todo".to_owned()),
            ]
        );
    }

    struct StubDialect;

    impl BodyDialect for StubDialect {
        fn local_body(
            &self,
            description: &str,
        ) -> Result<String, tracker::Unrenderable> {
            if description == "unrenderable" {
                return Err(tracker::Unrenderable {
                    detail: "stub".to_owned(),
                });
            }
            Ok(format!("local:{description}"))
        }

        fn as_pushed<'a>(&self, body: &'a str) -> Cow<'a, str> {
            Cow::Owned(format!("pushed:{body}"))
        }

        fn is_wire_document(&self, body: &str) -> bool {
            body == "wire"
        }

        fn rejects(&self, body: &str) -> bool {
            body == "rejected"
        }
    }

    #[test]
    fn a_recording_tracker_answers_body_rules_through_its_dialect() {
        let tracker = RecordingTracker::holding(Vec::new())
            .with_dialect(Box::new(StubDialect));

        assert_eq!(tracker.local_body("body"), Ok("local:body".to_owned()));
        assert_eq!(
            tracker.local_body("unrenderable"),
            Err(tracker::Unrenderable {
                detail: "stub".to_owned()
            })
        );
        assert_eq!(tracker.as_pushed("body"), "pushed:body");
        assert!(tracker.is_wire_document("wire"));
        assert!(!tracker.is_wire_document("body"));
        assert!(tracker.rejects("rejected"));
        assert!(!tracker.rejects("body"));
    }

    #[test]
    fn a_plain_recording_tracker_uses_the_identity_dialect() {
        let tracker = RecordingTracker::holding(Vec::new());

        assert_eq!(tracker.local_body("body\n"), Ok("body\n".to_owned()));
        assert_eq!(tracker.as_pushed("body\n"), "body\n");
        assert!(!tracker.is_wire_document("{\"type\":\"doc\"}"));
    }

    #[test]
    fn the_after_writing_hook_runs_once_per_landed_write() {
        let id = ExternalId::new("REC-1".to_owned());
        let landed = Arc::new(Mutex::new(Vec::new()));
        let seen = Arc::clone(&landed);
        let tracker = RecordingTracker::holding(vec![(
            id.clone(),
            issue("t", "Title\nThe description\n"),
        )])
        .after_writing(move |written: &ExternalId| {
            seen.lock()
                .unwrap_or_else(PoisonError::into_inner)
                .push(written.clone());
        });

        tracker
            .update(&id, None, "New description\n")
            .expect("update succeeds");
        tracker.retitle(&id, "New title").expect("retitle succeeds");
        tracker
            .update(&ExternalId::new("REC-9".to_owned()), None, "x")
            .expect_err("no such issue");

        assert_eq!(
            *landed.lock().unwrap_or_else(PoisonError::into_inner),
            vec![id.clone(), id]
        );
    }

    #[test]
    fn retitle_is_recorded_and_leaves_the_stored_description() {
        let id = ExternalId::new("REC-1".to_owned());
        let tracker = RecordingTracker::holding(vec![(
            id.clone(),
            issue("t", "Old title\nThe description\n"),
        )]);

        tracker.retitle(&id, "New title").expect("retitle succeeds");

        assert_eq!(
            tracker.calls(),
            vec![Call::Retitle {
                id: id.clone(),
                title: "New title".to_owned(),
            }]
        );
        assert_eq!(
            tracker.show(&id).expect("held").body,
            "New title\nThe description\n"
        );
    }

    #[test]
    fn a_search_refused_as_unconfigured_carries_its_detail() {
        let tracker = RecordingTracker::holding(Vec::new())
            .refusing_search_as_unconfigured("unknown label");
        let scope = SearchScope {
            entities: tracker::EntityScope::WholeWorkspace,
            filters: Vec::new(),
        };

        assert_eq!(
            tracker.search(&scope),
            Err(TrackerError::Unconfigured {
                detail: "unknown label".to_owned()
            })
        );
    }
}
