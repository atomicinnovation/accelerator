//! The port a remote issue tracker satisfies, and the vocabulary it speaks.
//!
//! The provider clients that implement it and the sync engine that calls it
//! both live elsewhere; this crate is the seam between them and holds only
//! the port and the vocabulary trackers speak, tracker-key shape included.

use std::borrow::Cow;
use std::fmt::Display;
use std::fmt::Formatter;

/// The identifier a remote tracker gave an issue.
///
/// The same value the local work item carries in its `external_id`
/// frontmatter field. The port neither parses nor validates it.
///
/// Opaque to the port is not opaque to the client. The value is written
/// unquoted into a work item's YAML frontmatter, so an implementation must
/// reject an identifier it cannot safely persist — control characters, a
/// newline, a leading `---` or `#` — rather than returning it.
#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub struct ExternalId(String);

impl ExternalId {
    #[must_use]
    pub const fn new(value: String) -> Self {
        Self(value)
    }

    #[must_use]
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl Display for ExternalId {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        formatter.write_str(&self.0)
    }
}

/// A tracker's own last-modified stamp, or the reason there is none.
///
/// A cache key, not a clock: an unequal stamp means the body must be
/// re-hashed, never that the remote is newer. Hence no `PartialOrd` or `Ord`,
/// and no conversion surface beyond construction and read-back.
///
/// The three variants are exhaustive over what a sync run can know, and stay
/// distinct rather than collapsing into one absent value: a sync report tells a
/// user "the tracker has no stamp for this issue" and "the push landed but its
/// stamp could not be read back" differently.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RemoteTimestamp {
    /// The stamp the tracker reported, held verbatim.
    ///
    /// The bytes must survive unchanged — providers emit mutually incompatible
    /// formats, and a date-library round-trip would rewrite a numeric offset,
    /// reclassifying every item whose baseline holds the original spelling.
    ///
    /// Nothing validates the bytes, so an empty string is constructible here
    /// and means nothing. A tracker that answers with a blank or null stamp is
    /// reporting no stamp: map it to `NotReported`.
    Reported(String),
    /// The tracker holds no stamp for the issue.
    ///
    /// A property of the remote record, established by a retrieval that
    /// succeeded — so a client returns this, and it is the only unknown a
    /// client can return.
    NotReported,
    /// A push landed, and the read that would have learned the new stamp
    /// failed.
    ///
    /// No port operation returns this: `show` and `fetch_all` either answer or
    /// fail. The sync engine writes it into a baseline when its post-push
    /// read-back does not come back, recording that the remote moved by an
    /// unknown amount. The next run re-reads rather than trusting the baseline.
    NotRead,
}

impl RemoteTimestamp {
    /// The bytes the tracker reported, if it reported any.
    #[must_use]
    pub fn reported(&self) -> Option<&str> {
        match self {
            Self::Reported(stamp) => Some(stamp),
            Self::NotReported | Self::NotRead => None,
        }
    }

    /// Whether this stamp, read against `baseline`, proves the issue has not
    /// changed — and so that its body need not be re-hashed.
    ///
    /// Only two reported stamps holding identical bytes can prove it. An
    /// unknown on either side proves nothing, whichever kind it is — so use
    /// this rather than `==`, which reports two identical unknowns as equal and
    /// would classify an item whose baseline was never written as already
    /// synced.
    #[must_use]
    pub fn proves_unchanged_since(&self, baseline: &Self) -> bool {
        matches!(
            (self, baseline),
            (Self::Reported(stamp), Self::Reported(known)) if stamp == known
        )
    }
}

/// What a tracker reports about one issue, in full.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RemoteIssue {
    /// The key the tracker holds the issue under now, which differs from the
    /// requested one when the issue has moved to another project or team.
    pub key: ExternalId,
    /// The tracker's own last-modified stamp, stored as `remote_updated_at`
    /// in the sync baseline. The two names refer to one value.
    pub updated: RemoteTimestamp,
    /// The already-projected domain body: the issue's title line, then its
    /// description, with no blank line between them and a trailing newline.
    /// A structured description is canonicalised first — key-sorted and
    /// compact — so equal content hashes equally; a Markdown one is carried
    /// verbatim.
    ///
    /// An absent description projects as the literal token `null` when
    /// structured and as an empty line when Markdown. Neither is inferable
    /// from a JSON deserialiser's natural output, and either wrong choice
    /// reclassifies every such item.
    ///
    /// The value is the *un-normalised* projection. The caller normalises
    /// before hashing, and an interior blank line survives that.
    ///
    /// This is **not** the body a caller supplies when pushing: it carries the
    /// title line as well, so a push followed by a read is not the identity.
    ///
    /// Projection sits behind the port, so reproducing the recipe exactly is
    /// the implementing client's obligation. A body differing by so much as
    /// whitespace reclassifies every synced item as remotely modified.
    pub body: String,
}

/// Whether a keyed read found the issue, as opposed to failing to read it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Located {
    /// The issue, under whatever key the tracker now holds it.
    Found(RemoteIssue),
    /// The tracker answered that no issue has the requested key.
    NotFound,
}

/// A failure reported by a remote tracker.
///
/// Four classes, and closed: `#[non_exhaustive]` is absent so that adding a
/// fifth is a compile-breaking change for every consumer.
///
/// The classes divide on two questions. The first is **could a remote change
/// have happened?** That makes classification operation-scoped, not a property
/// of the wire condition — the same provider status falls either way depending
/// on what was attempted, so a client must classify per call rather than from
/// one status table. A read cannot mutate, so a read never produces
/// `Terminal`. The second is what clears the fault:
///
/// | Class | Remote change possible | Cleared by |
/// |---|---|---|
/// | `Retryable` | no | a retry |
/// | `Terminal` | yes | a human checking the remote |
/// | `Unconfigured` | no | a configuration change |
/// | `Rejected` | no | a changed request |
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TrackerError {
    /// No remote change occurred, provably.
    ///
    /// For a mutating call the test is the *mutation*, not the transmission:
    /// a request that never left the machine qualifies, and so does one the
    /// tracker received and rejected before applying anything.
    ///
    /// The test is provability, not a list of statuses, and it varies by
    /// operation as well as by provider: the same wire condition can be
    /// provable on `create` and unprovable on `update` against one tracker. A
    /// single status-to-class table is therefore wrong — classify per
    /// operation, and when in doubt use `Terminal`.
    ///
    /// A read that fails, other than a `search` refused on configuration,
    /// is always this class, because there was nothing to mutate; the caller
    /// degrades rather than repeating blindly.
    Retryable {
        /// What failed, for a human reading a sync report. State the
        /// provider, the operation, the external id where one is known, and
        /// the underlying status or exit code.
        detail: String,
    },
    /// A remote change may have happened, and which is unknowable.
    ///
    /// The conservative default **for mutating calls**: a failure belongs in
    /// `Retryable` only when the absence of a remote change is *provable*, so
    /// a lost or unparseable response, a 5xx, or a connection dropped after
    /// the request went out all belong here — the tracker may have applied it.
    /// Reads never produce this class.
    Terminal {
        /// What failed, in the same shape `Retryable` asks for, and
        /// additionally whether a remote mutation may have applied — that is
        /// what the reader has to act on.
        detail: String,
    },
    /// The call was refused on configuration before anything was sent, and
    /// only a configuration change clears it.
    ///
    /// The read-side counterpart to [`ScopeError`]: a scope that, once its
    /// entities are known, names no valid target. Only
    /// [`RemoteTracker::search`] produces it. A write path that receives one
    /// treats it like `Retryable` — nothing was sent — but reports it as a
    /// configuration fault rather than inviting a retry.
    Unconfigured {
        /// What is misconfigured and how to fix it, for a human.
        detail: String,
    },
    /// The client refused the request before sending it, because the
    /// request itself is invalid — a body that cannot be converted, a path
    /// that cannot be composed. Nothing reached the tracker, but a retry
    /// would fail identically, so only changing the request clears it.
    ///
    /// Only mutating calls produce it; a read refused this way is
    /// `Retryable`, like every other read failure.
    Rejected {
        /// What was invalid about the request, for a human.
        detail: String,
    },
}

impl TrackerError {
    /// The inner `detail`, unwrapped from any class.
    ///
    /// Every variant carries the same field, so a caller wanting the message
    /// alone — a report line, not the `Display` wrapper's class prose — takes it
    /// through one exhaustive match here rather than destructuring each arm.
    #[must_use]
    pub fn into_detail(self) -> String {
        match self {
            Self::Retryable { detail }
            | Self::Terminal { detail }
            | Self::Unconfigured { detail }
            | Self::Rejected { detail } => detail,
        }
    }
}

impl Display for TrackerError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Retryable { detail } => write!(
                formatter,
                "tracker call failed with no remote change: {detail}"
            ),
            Self::Terminal { detail } => write!(
                formatter,
                "tracker call failed and a remote change may have applied, so \
                 the remote state is unknown: {detail}"
            ),
            Self::Unconfigured { detail } => write!(
                formatter,
                "tracker call refused on configuration, and nothing was sent: \
                 {detail}"
            ),
            Self::Rejected { detail } => write!(
                formatter,
                "tracker call rejected before anything was sent, and only a \
                 changed request clears it: {detail}"
            ),
        }
    }
}

impl std::error::Error for TrackerError {}

/// What a bulk retrieval could establish about each requested issue.
///
/// The partition is total over the requested ids: every distinct id appears in
/// exactly one of the three vectors. The request is a set, so duplicates in
/// `ids` are ignored; an empty request yields an empty outcome and makes no
/// remote call; and the three vectors are unordered, so a caller indexes rather
/// than zips.
///
/// `absent` carries the weight. An id belongs there only when the retrieval
/// was provably complete — a truncated page, an exhausted rate limit or a
/// partial failure puts its unseen ids in `indeterminate` instead. An
/// implementation that cannot distinguish the two must report every unseen id
/// as indeterminate: inferring absence from a fetch that may have been cut
/// short is what makes a sync delete an issue that still exists.
///
/// `completeness` says whether the retrieval reached everything in scope, and
/// why not when it did not. It exists so a caller can fail loud on a
/// [`Completeness::CapHit`] — a configured page cap the keyed read must not
/// silently truncate against — while still degrading around a
/// [`Completeness::Transient`] failure. When it is not
/// [`Completeness::Complete`] the retrieval was not provably complete, so
/// `absent` must be empty and every unseen id belongs in `indeterminate`.
///
/// Nothing here enforces totality — the type cannot, and this crate ships no
/// logic. It is an obligation on every implementation, as is reporting an id
/// `found` only under the key the tracker currently holds the issue under
/// (see [`RemoteTracker::fetch_all`]).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FetchOutcome {
    /// The issues the retrieval accounted for, each paired with the id it was
    /// requested under — bulk payloads carry no other way to associate a
    /// record with a local work item.
    ///
    /// An id is here only when the tracker held the issue under exactly that
    /// id when it answered; an issue moved to another key is never found
    /// under its old one.
    ///
    /// A stamp, not an issue: no provider's bulk query returns a projected
    /// body, so a `RemoteIssue` here could only ever hold a fabricated one.
    /// `show` fetches the body for the minority whose stamp moved.
    ///
    /// An issue the tracker returns without a timestamp still belongs here,
    /// paired with [`RemoteTimestamp::NotReported`]. Never drop it: an id
    /// missing from a complete retrieval reads as absence, so filtering out the
    /// null-stamped entries reports a live issue as deleted.
    pub found: Vec<(ExternalId, RemoteTimestamp)>,
    /// Provably not found under the requested key. Only ever drawn from a
    /// complete retrieval, so empty whenever `completeness` is not
    /// [`Completeness::Complete`]. Not found is not deleted: the issue may
    /// have moved to another key, and [`RemoteTracker::locate`] is the
    /// authority on which.
    pub absent: Vec<ExternalId>,
    /// Not accounted for, and the retrieval could not prove why.
    pub indeterminate: Vec<ExternalId>,
    /// Whether the retrieval saw everything it requested, and why not when it
    /// did not. A [`Completeness::CapHit`] is the fail-loud signal a keyed read
    /// aborts on; anything but [`Completeness::Complete`] means `absent` is
    /// empty.
    pub completeness: Completeness,
}

/// Which entities a discovery query looks across.
///
/// An exclusive sum type so the illegal combination a flat
/// `project` + `all_projects` pair allowed — a named entity *and* the whole
/// workspace — is unrepresentable. A named-entity scope broadens a base entity
/// with zero or more additional entities; a whole-workspace scope subsumes the
/// base entirely and carries no entities of its own.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum EntityScope {
    /// The keyed base entity, broadened by zero or more additional entities.
    ///
    /// `base` is the canonical scope key (a Jira project key, a Linear team
    /// key), absent only on an unkeyed run. `additional` names further entities
    /// to broaden discovery onto, never to narrow it. Before the engine's
    /// pre-search resolver runs, both hold config-facing keys; after it, both
    /// hold the identifiers a search lowers (Jira: the project key unchanged;
    /// Linear: the team UUID).
    Keyed {
        base: Option<String>,
        additional: Vec<String>,
    },
    /// Every entity the credential can see. Resolved to an enumerated
    /// identifier list before a search lowers it — never an unbounded,
    /// constraint-free query.
    WholeWorkspace,
}

impl Default for EntityScope {
    fn default() -> Self {
        Self::Keyed {
            base: None,
            additional: Vec::new(),
        }
    }
}

/// One entity a credential can see, as a live enumeration reports it.
///
/// `key` is the config-facing name a scope block and an identifier prefix use;
/// `identifier` is what a search lowers to — the same key for Jira, the team
/// UUID for Linear. `name` is the display label the committed entity index and
/// operator warnings carry.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct VisibleEntity {
    pub key: String,
    pub identifier: String,
    pub name: String,
}

/// Where an unkeyed discovery query looks.
///
/// A discovery has no requested id set — it asks the tracker which issues exist
/// within a scope — so it needs its own scoping vocabulary rather than the id
/// slice `fetch_all` takes.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct SearchScope {
    /// The entities discovery searches, as an exclusive base-or-workspace
    /// scope.
    pub entities: EntityScope,
    /// Extra provider-specific field filters, each a `(field, value)` pair.
    pub filters: Vec<(String, String)>,
}

/// A ceiling on a counted quantity: a finite bound, or none at all.
///
/// One value object for both pull ceilings — the pull-direction write bound and
/// the transport page cap — so `unlimited` is representable rather than a
/// magic number, and a bound is compared through [`Ceiling::exceeds`] /
/// [`Ceiling::reached`] rather than open-coding the `Unlimited` case at each
/// call. Carried on the request and the transport config; a value here has
/// already been accepted by the one ceiling-string conversion in
/// `tracker-support`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Ceiling {
    /// At most this many.
    Bounded(usize),
    /// No bound.
    Unlimited,
}

impl Ceiling {
    /// Whether `count` is over the bound. `Unlimited` is never exceeded.
    ///
    /// The write-bound test: a plan of exactly `Bounded(n)` writes is allowed,
    /// `n + 1` is refused.
    #[must_use]
    pub const fn exceeds(self, count: usize) -> bool {
        match self {
            Self::Bounded(cap) => count > cap,
            Self::Unlimited => false,
        }
    }

    /// Whether a paging loop at its `page`th page has hit the bound.
    /// `Unlimited` never has, so a loop guarded by this pages to exhaustion.
    #[must_use]
    pub const fn reached(self, page: usize) -> bool {
        match self {
            Self::Bounded(cap) => page >= cap,
            Self::Unlimited => false,
        }
    }
}

/// The word a `Ceiling::Unlimited` is written and read as, in config and at the
/// CLI. The one spelling both [`Display`] and the ceiling-string conversion
/// share, so a rendered ceiling always parses back.
pub const UNLIMITED_TOKEN: &str = "unlimited";

impl Display for Ceiling {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Bounded(cap) => write!(formatter, "{cap}"),
            Self::Unlimited => formatter.write_str(UNLIMITED_TOKEN),
        }
    }
}

/// The write bound in either direction when its `max_items` key is unset.
///
/// Matches the `--max-pulls` / `--max-pushes` flag default, so an unconfigured
/// pull or push keeps the same write ceiling.
pub const DEFAULT_MAX_ITEMS: Ceiling = Ceiling::Bounded(25);

/// The transport page cap when a `<tracker>.pull.max_pages` cap is unset.
///
/// Generous enough that the keyed reconcile read does not cap-abort on organic
/// corpus growth; per-operation overrides tune either lane independently.
pub const DEFAULT_MAX_PAGES: Ceiling = Ceiling::Bounded(50);

/// Why a paginated read stopped, and so whether its result is the whole of what
/// the tracker holds in scope.
///
/// A read that reached its `max_pages` cap is not the same as one a deadline or
/// a wire failure cut short. The cap is a configured ceiling an operator
/// raises; the transient condition is a passing failure a retry may clear.
/// Collapsing the two into one boolean either mis-blames the cap for a network
/// blip or hides a genuine cap-hit behind a retry that never clears it — so a
/// caller that must fail loud on one and degrade on the other reads this rather
/// than a flag.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Completeness {
    /// The read saw everything in scope: pagination reached cursor exhaustion
    /// within the cap.
    Complete,
    /// The read stopped at its `max_pages` cap. A configured ceiling, not a
    /// passing condition — the result is a lower bound until the cap is raised.
    CapHit,
    /// The read was cut short by a transient condition — a deadline, a rate
    /// limit, a wire failure. The result is a lower bound; a retry may clear
    /// it.
    Transient,
}

impl Completeness {
    /// Whether the read saw everything in scope.
    #[must_use]
    pub const fn is_complete(self) -> bool {
        matches!(self, Self::Complete)
    }

    /// The cap-hit-dominant combination of two sub-read outcomes.
    ///
    /// A keyed read is many sub-reads — Jira chunks its ids, Linear pages each
    /// catalogued team — so several completeness signals fold into one. A
    /// cap-hit anywhere wins over a co-occurring transient failure (a mixed
    /// outcome aborts deterministically rather than silently degrading), and a
    /// transient in turn wins over a clean read.
    #[must_use]
    pub const fn merge(self, other: Self) -> Self {
        match (self, other) {
            (Self::CapHit, _) | (_, Self::CapHit) => Self::CapHit,
            (Self::Transient, _) | (_, Self::Transient) => Self::Transient,
            (Self::Complete, Self::Complete) => Self::Complete,
        }
    }
}

/// What an unkeyed discovery established.
///
/// Distinct from [`FetchOutcome`]: a discovery has no requested id set to
/// partition over, so it carries a [`Completeness`] rather than an `absent`
/// vector. Anything but [`Completeness::Complete`] means the query was cut
/// short — a page cap or a transient condition — and the caller must treat the
/// result as a lower bound, never as the whole of what the tracker holds.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Discovery {
    /// The issues the query saw, each with the stamp the tracker reported.
    pub found: Vec<(ExternalId, RemoteTimestamp)>,
    /// Whether the query saw everything in scope, and why not when it did not.
    pub completeness: Completeness,
}

/// A discovery scope that names no valid search target for this tracker — a
/// missing or unresolvable key.
///
/// A configuration fault, distinct from a transient read failure. It carries
/// its own type rather than overloading [`TrackerError::Retryable`] so it can
/// never be routed through a caller's tracker-error path and mis-exit as a
/// transient failure: `resolve_scope` mutates nothing, so a scope fault is
/// always something the operator must fix before any request goes out.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ScopeError {
    /// What is wrong with the scope, for a human. Names the missing or
    /// unresolvable key and how to supply it.
    pub detail: String,
}

impl Display for ScopeError {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        write!(
            formatter,
            "the discovery scope names no valid target: {}",
            self.detail
        )
    }
}

impl std::error::Error for ScopeError {}

/// One create-preview field, resolved to one of three states.
///
/// The three stay distinct because the create skill renders each field's
/// *source*, and a two-state `Option` would collapse `Unset` and `Unresolvable`
/// into one `None` and lose the distinction the create-preview must flag.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FieldResolution {
    /// A configured value that the tracker confirmed exists.
    Resolved(String),
    /// Nothing configured — a benign default applies.
    Unset,
    /// A configured value the tracker does not hold. The state the
    /// create-preview exists to surface, carrying the offending value.
    Unresolvable(String),
}

/// The fields a create would resolve, previewed without creating anything.
///
/// Both the project and the issue type are three-state [`FieldResolution`]s so
/// the caller can distinguish a benign default from a configured value absent
/// remotely, and recover each field's source for rendering.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CreatePreview {
    pub project: FieldResolution,
    pub issue_type: FieldResolution,
}

/// Whether a composed update payload would be accepted.
///
/// Distinguishes a valid payload from a rejected one carrying *why*, rather
/// than folding rejection into an error class — the reasons are shown to the
/// operator before any mutation.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ValidationOutcome {
    Valid,
    Rejected { reasons: Vec<String> },
}

/// A description the tracker holds content in that has no local Markdown form.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Unrenderable {
    /// What could not be rendered, for a human.
    pub detail: String,
}

impl Display for Unrenderable {
    fn fmt(&self, formatter: &mut Formatter<'_>) -> std::fmt::Result {
        write!(
            formatter,
            "the tracker description has no Markdown form: {}",
            self.detail
        )
    }
}

impl std::error::Error for Unrenderable {}

/// How a tracker's descriptions relate to the Markdown bodies of local work
/// items.
///
/// A tracker that stores Markdown verbatim keeps the identity defaults; one
/// that stores a structured document overrides them. Separate from
/// [`RemoteTracker`] so the rules can be applied without a client able to
/// mutate anything.
pub trait BodyDialect {
    /// The local Markdown body for a description, as the tracker's projection
    /// carries it.
    ///
    /// # Errors
    ///
    /// [`Unrenderable`] when the description holds content with no Markdown
    /// form, or cannot be read as the tracker's own format.
    fn local_body(&self, description: &str) -> Result<String, Unrenderable> {
        Ok(description.to_owned())
    }

    /// The body as the tracker would hold it once pushed and read back.
    fn as_pushed<'a>(&self, body: &'a str) -> Cow<'a, str> {
        Cow::Borrowed(body)
    }

    /// Whether the tracker would refuse to store `body`. A refused body is
    /// never equivalent to any description.
    fn rejects(&self, _body: &str) -> bool {
        false
    }

    /// What the tracker stores in place of the characters of `body` it cannot
    /// keep as text, however they are escaped; `None` when it keeps them all.
    fn unstorable(&self, _body: &str) -> Option<Unstorable> {
        None
    }

    /// Whether `body` is the tracker's own stored document rather than local
    /// Markdown.
    ///
    /// No default, so an implementer delegating to a dialect cannot silently
    /// answer for it.
    fn is_wire_document(&self, body: &str) -> bool;
}

/// A body a tracker cannot store as sent.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Unstorable {
    /// The body with each such character as the tracker stores it, on the
    /// lines it was sent on.
    pub as_stored: String,
    pub characters: Vec<UnstorableCharacter>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct UnstorableCharacter {
    /// The index of its line in the body.
    pub line: usize,
    pub character: char,
}

/// The dialect of a tracker that stores Markdown descriptions verbatim.
pub struct PlainDialect;

impl BodyDialect for PlainDialect {
    fn is_wire_document(&self, _body: &str) -> bool {
        false
    }
}

/// The operations a remote issue tracker exposes to the sync engine.
///
/// Synchronous and `&self`-taking so the trait stays dyn-compatible: the sync
/// engine selects its client at composition time from the `work.integration`
/// config key and holds it as `Box<dyn RemoteTracker>`. A native async fn in a
/// trait is not object-safe, and the crate's import rule forbids the
/// `async-trait` dependency that would restore it.
///
/// Every call blocks until it resolves. Timeouts, retries and backoff are
/// wholly the implementing client's responsibility, and a client must bound its
/// own calls, because a caller has no way to.
///
/// [`BodyDialect`] is a supertrait so the tracker's body rules travel with it.
pub trait RemoteTracker: BodyDialect {
    /// Creates a new remote issue and returns the identifier assigned to it.
    ///
    /// An identifier that cannot be safely written back to frontmatter is a
    /// [`TrackerError::Terminal`] failure, not an `Ok`: the issue exists
    /// remotely, so a repeat would duplicate it, and the caller must be told
    /// rather than handed a value that would corrupt the file.
    ///
    /// `title` and `body` are the local work item's, not a projected body.
    /// `kind` is the work item's `kind` value, taken opaquely: mapping it onto
    /// a Jira issue type or its Linear equivalent is the implementing client's
    /// business, and the empty string means "use the tracker's configured
    /// default".
    ///
    /// # Errors
    ///
    /// [`TrackerError::Retryable`] only when it is provable that no issue was
    /// created — which includes a tracker-side rejection, where the provider's
    /// protocol makes the rejection provable. A remote create is not
    /// idempotent, so once the request may have been *applied* the failure is
    /// [`TrackerError::Terminal`]: a repeat would duplicate the issue.
    /// [`TrackerError::Rejected`] when the client refused the request as
    /// invalid before sending it.
    fn create(
        &self,
        title: &str,
        body: &str,
        kind: &str,
    ) -> Result<ExternalId, TrackerError>;

    /// Replaces the remote issue's description, and its title when one is
    /// given; with no title, the remote title is left as it is.
    ///
    /// Returns nothing: the caller that needs the resulting stamp for its sync
    /// baseline reads it back with `show`.
    ///
    /// # Errors
    ///
    /// [`TrackerError::Retryable`] only when it is provable that nothing was
    /// modified; otherwise [`TrackerError::Terminal`]. The operation is
    /// idempotent, so the hazard is not duplication but not knowing whether it
    /// landed. [`TrackerError::Rejected`] when the client refused the request
    /// as invalid before sending it.
    ///
    /// The two operations' provable sets are **not nested in either
    /// direction** for at least one provider — each is narrower than the other
    /// on some conditions — so derive each from that operation's own mapping
    /// rather than carrying a classification across.
    fn update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: &str,
    ) -> Result<(), TrackerError>;

    /// Replaces the remote issue's title, leaving its description untouched.
    ///
    /// No default: a tracker that rewrote the description to change the title
    /// would reintroduce the round-trip loss this operation exists to avoid.
    ///
    /// # Errors
    ///
    /// Classified as for [`RemoteTracker::update`].
    fn retitle(&self, id: &ExternalId, title: &str)
        -> Result<(), TrackerError>;

    /// Reads one remote issue in full, including its projected body.
    ///
    /// Absence is not discoverable here — a `RemoteIssue` or an error are the
    /// only outcomes. Establish that an id is gone with `locate`, and do not
    /// build a retry loop around a `show` that may be reading a deleted issue.
    ///
    /// # Errors
    ///
    /// Only [`TrackerError::Retryable`]. A read mutates nothing, so the
    /// terminal class — which means "a mutation may have applied" — cannot
    /// arise, and a keyed read has no scope to be unconfigured.
    ///
    /// Read the class as "nothing changed remotely", not as "call again". A
    /// deleted issue fails here indefinitely, so the caller degrades to
    /// presence-only rather than looping.
    fn show(&self, id: &ExternalId) -> Result<RemoteIssue, TrackerError>;

    /// Reads one remote issue, distinguishing a definitive not-found from a
    /// failed read — the authority on whether an issue `fetch_all` could not
    /// find under its key has moved or is missing.
    ///
    /// A moved issue is found: the returned [`RemoteIssue::key`] is its new
    /// key.
    ///
    /// # Errors
    ///
    /// Only [`TrackerError::Retryable`], for a read that failed without the
    /// tracker answering whether the issue exists.
    fn locate(&self, id: &ExternalId) -> Result<Located, TrackerError>;

    /// Reads the requested issues in bulk, partitioned by what the retrieval
    /// could establish.
    ///
    /// Returns stamps, not bodies. This is the cheap first tier of a two-tier
    /// read: compare each stamp against the sync baseline, then call `show`
    /// for the minority that moved.
    ///
    /// An implementation reports an id as `found` only when the tracker holds
    /// the issue under exactly that id at the time of the read. An issue moved
    /// to another key must report its old key as `absent` or `indeterminate`,
    /// never `found`, so the caller reaches [`locate`](Self::locate) and
    /// learns the current key. An id differing from the held key only in case
    /// may be reported `absent`; `locate` then finds the issue unmoved.
    ///
    /// # Errors
    ///
    /// Only [`TrackerError::Retryable`], and only on a **pre-flight** failure
    /// — one that stops any request being constructed, such as unresolvable
    /// credentials or a requested id the client cannot safely embed in its
    /// query.
    ///
    /// Once a request has been attempted, every outcome is an `Ok`. A partial
    /// retrieval puts its unproven ids in `indeterminate`; so does a total
    /// transport failure, which is an `Ok` with every id indeterminate rather
    /// than an `Err`. Degrading per id beats failing a whole sync run, and the
    /// partition can already say it.
    fn fetch_all(
        &self,
        ids: &[ExternalId],
    ) -> Result<FetchOutcome, TrackerError>;

    /// Discovers the issues within `scope`, without a requested id set.
    ///
    /// An unkeyed remote read: it asks the tracker which issues exist, rather
    /// than reporting on ids the caller already holds. A cap-hit or a truncated
    /// page is not a failure — it returns [`Discovery`] with `complete == false`
    /// so the caller treats the result as a lower bound.
    ///
    /// # Errors
    ///
    /// [`TrackerError::Retryable`] for a read that failed, and
    /// [`TrackerError::Unconfigured`] when the scope, once its entities are
    /// known, names no valid target — a filter value no entity in scope
    /// carries. Never [`TrackerError::Terminal`]: a read mutates nothing. A
    /// retrieval cut short reports `complete == false` rather than erroring.
    fn search(&self, scope: &SearchScope) -> Result<Discovery, TrackerError>;

    /// Resolves and validates a discovery `scope` for this tracker, without any
    /// network call, returning the scope ready for [`RemoteTracker::search`].
    ///
    /// The one deterministic, local step in the discovery path: it substitutes
    /// provider identity a search needs but a config only names — a Linear team
    /// *key* for its UUID — and validates that the scope names a target at all.
    /// A caller runs it before any mutation, so a scope fault refuses the run
    /// before a single request goes out.
    ///
    /// It runs for every scope shape. A broadened scope — additional entities,
    /// or the whole workspace — reaches it before the caller resolves those
    /// entities against the live enumeration, so it validates such a scope's
    /// filters and leaves its entity keys as configured.
    ///
    /// # Errors
    ///
    /// [`ScopeError`] when the scope names no valid target — a missing or
    /// unresolvable key.
    fn resolve_scope(
        &self,
        scope: &SearchScope,
    ) -> Result<SearchScope, ScopeError>;

    /// Enumerates every entity the credential can see — a Jira project, a
    /// Linear team — paginated to exhaustion.
    ///
    /// The live source the engine's pre-search resolver draws on to confirm a
    /// configured `additional_*` or whole-workspace entity is visible and to
    /// map its config key to the identifier a search lowers. A base-only pull
    /// does not call it, so a plain keyed discovery issues no extra request.
    ///
    /// # Errors
    ///
    /// Only [`TrackerError::Retryable`], never [`TrackerError::Terminal`] or
    /// [`TrackerError::Unconfigured`]: a read mutates nothing and takes no
    /// scope. A transient enumeration failure is retryable, so
    /// the caller degrades around it rather than treating a requested entity as
    /// not-visible; a genuinely absent entity is the resolver's concern, not an
    /// error here. The enumeration must be complete — a truncated one that
    /// dropped a visible entity would falsely abort a valid `additional_*` — so
    /// an implementation that cannot page to exhaustion fails rather than
    /// returning a subset.
    fn enumerate_visible_entities(
        &self,
    ) -> Result<Vec<VisibleEntity>, TrackerError>;

    /// Previews the fields a `create` of the given `kind` would resolve,
    /// without creating anything.
    ///
    /// Performs a remote existence check — a provider that resolves a project
    /// key against its live catalogue contacts the tracker — so it can fail on a
    /// transport failure. An unresolvable value is **not** a failure: it is a
    /// successful [`CreatePreview`] carrying [`FieldResolution::Unresolvable`],
    /// which is the state the caller must surface.
    ///
    /// `kind` is the work item's `kind`, taken opaquely as for
    /// [`RemoteTracker::create`]; the empty string means the tracker's
    /// configured default.
    ///
    /// # Errors
    ///
    /// Always [`TrackerError::Retryable`] and never [`TrackerError::Terminal`]:
    /// the check applies no mutation, so a read that provably changed nothing
    /// can only be retryable.
    fn preview_create(&self, kind: &str)
        -> Result<CreatePreview, TrackerError>;

    /// Validates the payload a `update` of this content would send, without
    /// sending it. A `None` title or body is a payload that omits it, so
    /// nothing is required of it.
    ///
    /// A **local payload-composition check** for both providers: it composes the
    /// update payload the way [`RemoteTracker::update`] would and reports whether
    /// it is locally well-formed, making no remote call. It detects
    /// locally-checkable omissions — a required field the composed payload leaves
    /// empty — and reports them as [`ValidationOutcome::Rejected`]. It does not
    /// reproduce a live-tracker field check; a clean outcome does not guarantee
    /// the tracker will accept the push.
    ///
    /// Returns [`ValidationOutcome`] directly rather than a `Result`: the check
    /// makes no remote call and so cannot fail with a [`TrackerError`], and the
    /// type makes a mutation unrepresentable.
    fn validate_update(
        &self,
        id: &ExternalId,
        title: Option<&str>,
        body: Option<&str>,
    ) -> ValidationOutcome;
}

/// Whose rules decide what an issue key looks like: one tracker's, or any
/// supported tracker's when no integration names one.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TrackerKeys {
    Jira,
    Linear,
    Shortcut,
    AnySupported,
}

impl TrackerKeys {
    /// The keys `integration` answers issues under.
    #[must_use]
    pub fn of_integration(integration: &str) -> Self {
        match integration {
            "jira" => Self::Jira,
            "linear" => Self::Linear,
            "shortcut" => Self::Shortcut,
            _ => Self::AnySupported,
        }
    }

    /// Whether these are one tracker's keys, stable, unique and file-safe
    /// enough for a work item to take as its `id`.
    #[must_use]
    pub const fn owns_ids(self) -> bool {
        !matches!(self, Self::AnySupported)
    }

    /// The grammar of an issue key under these rules, as a regular
    /// expression in the syntax Rust and JavaScript share.
    #[must_use]
    pub const fn regex_source(self) -> &'static str {
        match self {
            Self::Jira | Self::AnySupported => r"[A-Za-z][A-Za-z0-9_]*-\d+",
            Self::Linear => r"[A-Za-z][A-Za-z0-9]*-\d+",
            Self::Shortcut => r"(?:sc|epic)-\d+",
        }
    }

    /// Whether `token` is an issue key under these rules.
    #[must_use]
    pub fn is_key(self, token: &str) -> bool {
        match self {
            Self::Jira => is_jira_key(token),
            Self::Linear => is_linear_identifier(token),
            Self::Shortcut => is_shortcut_key(token),
            Self::AnySupported => {
                is_jira_key(token) || is_linear_identifier(token)
            }
        }
    }
}

/// A Jira key: a project key of a letter then letters, digits and `_`,
/// a hyphen, and the issue number.
fn is_jira_key(token: &str) -> bool {
    is_keyed_number(token, |c| c.is_ascii_alphanumeric() || c == '_')
}

/// A Linear identifier: a team key of a letter then letters and digits, a
/// hyphen, and the issue number.
fn is_linear_identifier(token: &str) -> bool {
    is_keyed_number(token, |c| c.is_ascii_alphanumeric())
}

/// A Shortcut key: `sc` for a story or `epic` for an epic, a hyphen, and
/// the entity's number.
fn is_shortcut_key(token: &str) -> bool {
    token.split_once('-').is_some_and(|(kind, number)| {
        matches!(kind, "sc" | "epic")
            && !number.is_empty()
            && number.chars().all(|c| c.is_ascii_digit())
    })
}

fn is_keyed_number(token: &str, is_key_character: fn(char) -> bool) -> bool {
    let Some((prefix, number)) = token.rsplit_once('-') else {
        return false;
    };
    let mut prefix_chars = prefix.chars();
    prefix_chars.next().is_some_and(|c| c.is_ascii_alphabetic())
        && prefix_chars.all(is_key_character)
        && !number.is_empty()
        && number.chars().all(|c| c.is_ascii_digit())
}
