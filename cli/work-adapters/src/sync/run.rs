//! The whole-corpus sync run: plan-then-apply over the gathered facts.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;

use corpus::body::BodyParser;
use time::format_description::well_known::Rfc3339;
use time::OffsetDateTime;
use tracker::Ceiling;
use tracker::Completeness;
use tracker::ExternalId;
use tracker::Located;
use tracker::RemoteTimestamp;
use tracker::RemoteTracker;
use tracker::SearchScope;
use tracker::TrackerError;
use tracker::Unrenderable;
use vcs::tracking::RepositoryTracking;
use work::draft_id::DraftId;
use work::inventory::CorpusInventory;
use work::section_diff::SectionDiff;
use work::sync::plan as compute_plan;
use work::sync::Action;
use work::sync::FieldDelivery;
use work::sync::ItemDigests;
use work::sync::LocalFingerprints;
use work::sync::PendingPush;
use work::sync::PendingPushOrder;
use work::sync::PlanOrders;
use work::sync::PlannedAction;
use work::sync::PushFidelity;
use work::sync::Resolution;
use work::sync::RunClock;
use work::sync::SyncDirection;
use work::sync::SyncPlan;
use work::sync::SyncState;

use crate::create_request_fields;
use crate::sync::adoption_records::AdoptionRecords;
use crate::sync::adoption_records::UnretiredRecord;
use crate::sync::apply::issue_title;
use crate::sync::apply::unordered_create_decision;
use crate::sync::apply::ApplierPorts;
use crate::sync::apply::ApplyError;
use crate::sync::apply::CreateFromLocalRequest;
use crate::sync::apply::IncompleteCorpusDeferral;
use crate::sync::apply::ItemApplier;
use crate::sync::apply::KeyCarrier;
use crate::sync::apply::MarkerReading;
use crate::sync::apply::OrderRefusal;
use crate::sync::apply::PullRequest;
use crate::sync::apply::PushRequest;
use crate::sync::apply::RecordRequest;
use crate::sync::apply::RetitleRequest;
use crate::sync::apply::UnchangedSinceSync;
use crate::sync::attempt::ItemAttempt;
use crate::sync::attempt::StepError;
use crate::sync::baseline::Degradation;
use crate::sync::baseline::Entry;
use crate::sync::baseline_digester::BaselineDigester;
use crate::sync::baseline_store::BaselineStore;
use crate::sync::baseline_store::RunSettlement;
use crate::sync::body_comparison::BodyComparison;
use crate::sync::create::canonical_external_key;
use crate::sync::create::LocalAuthor;
use crate::sync::dossiers::dossiers_gone_stale;
use crate::sync::dossiers::dossiers_to_refresh;
use crate::sync::fetch;
use crate::sync::fetch::GatheredFacts;
use crate::sync::fetch::GatheredRemote;
use crate::sync::fetch::LocalItem;
use crate::sync::fetch::RetrievalStrategy;
use crate::sync::fetch::WorkingCopyStatus;
use crate::sync::files::SyncFiles;
use crate::sync::item_snapshot::ItemSnapshot;
use crate::sync::item_snapshot::UnreadContent;
use crate::sync::operation::SyncOperation;
use crate::sync::ordering;
use crate::sync::pending_push::Marker;
use crate::sync::recovery_label::RecoveryLabel;
use crate::sync::recovery_label::RecoveryLabels;
use crate::sync::report::Adoption;
use crate::sync::report::CorpusScope;
use crate::sync::report::DiscoveryDeferral;
use crate::sync::report::Finalisation;
pub use crate::sync::report::ItemOutcome;
use crate::sync::report::PendingPushDeferral;
pub use crate::sync::report::ReportedItem;
pub use crate::sync::report::RunReport;
use crate::sync::scope;
use crate::sync::send_refusal::legacy_unrenderable;
use crate::sync::send_refusal::send_refusal;
use crate::sync::send_refusal::EntryShape;
use crate::sync::send_refusal::SendRefusal;
use crate::sync::synced_fields::remote_fields;
use work::sync::RewriteNotice;

#[derive(Debug)]
pub enum RunError {
    /// The plan's writes exceed a bound. `pulls`/`pushes` are the totals per
    /// direction; `new_local_files`/`new_remote_issues` break out how many of
    /// each total are brand-new artefacts (untracked-remote imports and
    /// unsynced-local creates respectively), so the operator sees the creation
    /// blast within the dimension that tripped.
    Refused {
        pulls: usize,
        pushes: usize,
        max_pulls: Ceiling,
        max_pushes: Ceiling,
        new_local_files: usize,
        new_remote_issues: usize,
    },
    /// A discovery query was cut short. Refused rather than acted on: an
    /// incomplete untracked set is a lower bound. `completeness` distinguishes
    /// a `max_pages` cap-hit (raise the cap) from a transient cutoff (retry),
    /// so the caller's guidance names the right remedy.
    DiscoveryIncomplete {
        found: usize,
        completeness: Completeness,
    },
    /// The discovery scope names no valid search target — a missing or
    /// unresolvable key. Caught pre-flight, before the apply/push phase, so
    /// nothing was sent; the operator fixes the config and re-runs.
    DiscoveryUnconfigured {
        detail: String,
    },
    /// The bulk keyed reconcile read hit its `max_pages` cap, so the remote
    /// state of the un-read items is unknown. Aborted before any write,
    /// all-or-nothing across both directions: the read feeds pull and push
    /// planning alike, so proceeding could push against unknown remote state or
    /// import a stale view. The remedy — raise `<tracker>.pull.max_pages` (its
    /// `keyed_read` override), or set it to `unlimited` — is named by the
    /// caller, which resolves the cap and the config file it came from.
    KeyedReadCapped,
    /// A retirement failed and could not restore every path it had written,
    /// so the corpus is not known to be consistent. Nothing after it ran.
    RetirementIncomplete {
        message: String,
    },
    Read(TrackerError),
    Internal(kernel::Error),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RunMode {
    Preview,
    Apply,
}

pub struct SyncPorts<'a> {
    pub tracker: &'a dyn RemoteTracker,
    pub parser: &'a dyn BodyParser,
    pub status: &'a dyn WorkingCopyStatus,
    pub files: SyncFiles<'a>,
    pub clock: &'a dyn RunClock,
    /// Authors the local files the two create paths need: a work-item file
    /// for a discovered remote issue, and the `external_id` write-back for an
    /// unsynced local draft. Behind a port because both need config, an id
    /// scheme, and a frontmatter renderer that live in the binary layer.
    pub author: &'a dyn LocalAuthor,
    pub recovery_labels: &'a dyn RecoveryLabels,
}

/// Which of the discovered corpus a run reconciles.
///
/// `All` is payload-free so `SyncRequest::corpus` is the single source of the
/// reconciled set — a construction site cannot desync the two, and the
/// invariant `reconciled() ⊆ corpus` holds structurally. `Targeted` gates the
/// untracked-remote *search* off, so a narrowed set can never re-import the
/// items it left out, and carries a third set beyond `corpus` and the
/// reconciled `items`: `pull_ids`, confirmed remote-only ids the run imports
/// by id in place of a discovery search. An id already bound to a local file
/// must not appear in `pull_ids`; the engine enforces this at the injection
/// point (see the discovery branch), so a caller need not pre-filter.
pub enum ItemSelection<'a> {
    All,
    Targeted {
        items: &'a [LocalItem],
        pull_ids: &'a [ExternalId],
    },
    /// A whole-corpus run after the identity pass, reconciling only the
    /// items the pass gathered facts for. Discovery and the document
    /// watermark behave as under `All`.
    Settled {
        items: &'a [LocalItem],
    },
}

pub struct SyncRequest<'a> {
    /// The full discovered set, always. Whole-corpus reads — the double-binding
    /// guard and untracked-remote discovery — read this regardless of the
    /// selection, or a narrowed run would misjudge what the corpus already
    /// carries.
    pub corpus: &'a [LocalItem],
    /// What discovery found beside `corpus`: the files it could not use.
    pub inventory: &'a CorpusInventory,
    /// The reconciliation scope. Reconciliation reads go through
    /// [`SyncRequest::reconciled`].
    pub selection: ItemSelection<'a>,
    pub direction: SyncDirection,
    pub strategy: RetrievalStrategy,
    pub resolutions: &'a BTreeMap<String, Resolution>,
    /// How a person settled each refused pending push, by item id.
    pub pending_push_orders: &'a BTreeMap<String, PendingPushOrder>,
    pub max_pulls: Ceiling,
    pub max_pushes: Ceiling,
    pub mode: RunMode,
    /// Where the pending-push markers for unsynced-local creates live.
    pub integrations_root: &'a Path,
    /// The active tracker's name, naming the marker directory alongside the
    /// baseline.
    pub integration: &'a str,
    /// The scope untracked-remote discovery searches. Team/project-scoped by
    /// default so the untracked set stays bounded on a shared workspace.
    pub scope: SearchScope,
    /// Whether a run under a tracker-owned pattern promotes its drafts.
    pub promote: bool,
}

impl ItemSelection<'_> {
    #[must_use]
    pub const fn corpus_scope(&self) -> CorpusScope {
        match self {
            Self::All | Self::Settled { .. } => CorpusScope::WholeCorpus,
            Self::Targeted { .. } => CorpusScope::Targeted,
        }
    }
}

impl<'a> SyncRequest<'a> {
    #[must_use]
    pub const fn reconciled(&self) -> &'a [LocalItem] {
        match self.selection {
            ItemSelection::All => self.corpus,
            ItemSelection::Targeted { items, .. }
            | ItemSelection::Settled { items } => items,
        }
    }

    /// Whether the untracked-remote *search* is suppressed. A targeted run
    /// reaches remote-only items by id through `pull_ids`, not through the
    /// unkeyed discovery search, so the search is always off under `Targeted`.
    #[must_use]
    pub const fn discovery_search_suppressed(&self) -> bool {
        matches!(self.selection, ItemSelection::Targeted { .. })
    }
}

/// What untracked-remote discovery did on a run that got past the pre-flight
/// scope check, so a skip is never mistaken for a search that found nothing.
///
/// A config fault never reaches here — it is refused pre-flight as
/// [`RunError::DiscoveryUnconfigured`] before a report exists — so there is no
/// unconfigured variant.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DiscoveryStatus {
    /// The search ran and completed, seeing `found` untracked issues. `found ==
    /// 0` is a real, distinguishable "searched and found nothing".
    Ran { found: usize },
    /// The run was push-only, so discovery was deliberately not run.
    SkippedPushOnly,
    /// The run named explicit targets, so the untracked-remote search was
    /// deliberately not run and no remote-only target was pulled by id.
    SkippedTargeted,
    /// The run named explicit targets and pulled `attempted` confirmed
    /// remote-only ids by id, in place of an untracked search. `attempted` is
    /// the count gated into the run, not the count that applied — a per-item
    /// `CreateFromRemote` failure still counts here.
    TargetedPull { attempted: usize },
    /// The search failed transiently (network). Maps to `RETRYABLE` (70), the
    /// fate a failed read carries.
    Failed { detail: String },
    /// The corpus held a work file the run could not use, so its
    /// `external_id`s are not all known and nothing was imported.
    SkippedIncompleteCorpus,
    /// A pending push was unsettled or its issue unchecked, so an issue it
    /// created might be imported as a second item; nothing was imported.
    SkippedPendingPush,
}

/// What the identity pass settled before the engine planned, so the engine
/// treats a key it saw move as tracked even when the move was not applied.
///
/// Obtained only from a settlement; a run with nothing to settle uses the
/// empty view.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct SettledView {
    followed_keys: BTreeSet<String>,
    promoted_keys: BTreeSet<String>,
}

impl SettledView {
    pub(crate) fn following(
        keys: impl IntoIterator<Item = ExternalId>,
    ) -> Self {
        Self {
            followed_keys: keys
                .into_iter()
                .map(|key| canonical_external_key(&key))
                .collect(),
            promoted_keys: BTreeSet::new(),
        }
    }

    /// The same view, also knowing the keys this run promoted drafts onto:
    /// the engine leaves those items for the next run.
    pub(crate) fn promoting(
        self,
        keys: impl IntoIterator<Item = ExternalId>,
    ) -> Self {
        Self {
            promoted_keys: keys
                .into_iter()
                .map(|key| canonical_external_key(&key))
                .collect(),
            ..self
        }
    }

    pub(crate) fn promoted(&self, id: &str) -> bool {
        self.promoted_keys
            .contains(&canonical_external_key(&ExternalId::new(id.to_owned())))
    }

    fn follows(&self, key: &ExternalId) -> bool {
        self.followed_keys.contains(&canonical_external_key(key))
    }
}

/// Writes the run's baseline bookkeeping: blanks each unreconciled conflict's
/// local hash, advances the reconciled items' watermarks, and — only for a
/// whole-corpus run — advances the document-level fallback watermark.
///
/// An item left for a human (conflict, skipped-dirty, remote-absent), one
/// whose remote read was indeterminate, or one whose apply failed keeps the
/// watermark of the last run that did reconcile it, so a local edit predating
/// this run is not buried.
fn finalise_baseline(
    baseline: &mut BaselineStore<'_>,
    reported: &[ReportedItem],
    blank_local_hash: &[String],
    judged: &[(String, PushFidelity)],
    run_start_epoch: u64,
    selection: &ItemSelection<'_>,
) -> Finalisation {
    let blank_refs: Vec<&str> =
        blank_local_hash.iter().map(String::as_str).collect();
    let advance_ids: Vec<&str> = reported
        .iter()
        .filter(|item| definitively_reconciled(item))
        .map(|item| item.planned.id())
        .collect();
    let advance_document = matches!(
        selection,
        ItemSelection::All | ItemSelection::Settled { .. }
    );
    baseline
        .finalise_run(&RunSettlement {
            blank: &blank_refs,
            judged,
            advance: &advance_ids,
            run_start_epoch,
            advance_document,
        })
        .map_or_else(
            |error| Finalisation::Failed(error.to_string()),
            |()| Finalisation::Finalised,
        )
}

/// The verdicts on items whose entry in `recorded` holds none, each against
/// the remote body this run read. Only an item classification found synced
/// is judged, since its file still holds the body the tracker was last sent.
fn judging_unjudged_entries(
    reported: &[ReportedItem],
    recorded: &crate::sync::baseline::Baseline,
    knowledge: &RunKnowledge<'_>,
) -> Vec<(String, PushFidelity)> {
    reported
        .iter()
        .filter(|row| {
            row.planned.state() == SyncState::Synced
                && !matches!(row.outcome, ItemOutcome::Failed(_))
        })
        .filter_map(|row| {
            let id = row.planned.id();
            recorded.get(id).filter(|entry| entry.awaits_judgement())?;
            let sent = knowledge.snapshot(id)?.read().ok()?;
            let stored = knowledge.projection(id)?;
            Some((
                id.to_owned(),
                knowledge.comparison.push_fidelity(sent, stored),
            ))
        })
        .collect()
}

/// The notice for a conflicted item whose last push was never read back,
/// when its file has not changed since: the remote it conflicts with may be
/// the tracker's own rewrite of that push.
fn suspected_rewrite(
    entry: &Entry,
    item: &LocalItem,
    external_id: &ExternalId,
    knowledge: &RunKnowledge<'_>,
) -> Option<RewriteNotice> {
    let was_never_read_back = entry.awaits_judgement()
        && entry.split().is_some_and(|split| split.remote.is_none());
    if !was_never_read_back
        || knowledge.unchanged_since_sync(&item.id) == UnchangedSinceSync::No
    {
        return None;
    }
    RewriteNotice::suspected(
        knowledge.comparison.push_fidelity(
            knowledge.local_content(item).ok()?,
            knowledge.projection(&item.id)?,
        ),
        &item.path,
        external_id,
    )
}

/// Settles each reported item's rewrite notice against its recorded entry:
/// silenced while the entry holds an accepted rewrite, else the push's own,
/// else the rewrite the entry still stands on.
fn settling_rewrite_notices(
    reported: &mut [ReportedItem],
    recorded: &crate::sync::baseline::Baseline,
    knowledge: &RunKnowledge<'_>,
) {
    for row in reported.iter_mut() {
        let Some(item) = knowledge.item(row.planned.id()) else {
            continue;
        };
        let Some(external_id) = item.external_id.as_ref() else {
            continue;
        };
        let Some(entry) = recorded.get(&item.id) else {
            continue;
        };
        row.rewrite = entry.rewrite_after_push(
            row.rewrite.take(),
            &item.path,
            external_id,
        );
        if row.rewrite.is_none() && row.planned.state() == SyncState::Conflict {
            row.rewrite =
                suspected_rewrite(entry, item, external_id, knowledge);
        }
    }
}

/// Whether a run settled `item`, so its watermark may move. A change the run
/// leaves pending, such as a local edit under `--pull-only`, keeps the old
/// watermark, or the next run's mtime pre-filter would hide it.
const fn definitively_reconciled(item: &ReportedItem) -> bool {
    let deferred = matches!(item.planned.action(), Action::Noop)
        && matches!(
            item.planned.state(),
            SyncState::LocallyModified | SyncState::RemotelyModified
        );
    !deferred
        && !matches!(item.outcome, ItemOutcome::Failed(_))
        && !matches!(
            item.planned.action(),
            Action::Prompt | Action::SkipConflict | Action::SkipDirty
        )
        && !matches!(
            item.planned.state(),
            SyncState::RemoteAbsent | SyncState::Indeterminate
        )
}

/// A local work item whose frontmatter parses, so its title and body can be
/// sent and its body replaced by a pull.
struct LocalWorkItem {
    frontmatter: String,
    title: String,
    body: String,
}

impl LocalWorkItem {
    fn parse(content: &str) -> Result<Self, String> {
        let (frontmatter, body) =
            crate::sync::digest::split_frontmatter_and_body(content)
                .map_err(|error| error.to_string())?;
        let title = create_request_fields::read(content)
            .map_err(|error| error.to_string())?
            .title;
        Ok(Self {
            frontmatter,
            title,
            body,
        })
    }

    fn with_body(&self, body: &str) -> String {
        format!("---\n{}\n---\n\n{body}", self.frontmatter)
    }
}

fn unparseable_local(item_id: &str, detail: String) -> ApplyError {
    ApplyError::LocalUnparseable {
        item_id: item_id.to_owned(),
        operation: SyncOperation::ParseLocal,
        detail,
    }
}

/// The six fields a user needs to choose a side of one conflict, gathered
/// from the run's own facts. Structured: rendering the sections to text is a
/// separate, injectable step.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ConflictDossier {
    pub id: String,
    pub title: String,
    /// The remote's title, when it was read.
    pub remote_title: Option<String>,
    pub local_modified: Option<u64>,
    pub remote_updated: RemoteTimestamp,
    pub sections: Vec<SectionDiff>,
    pub unrenderable: Option<UnrenderableReason>,
    /// The key an adopt linked that no sync has recorded, so resolving
    /// against it may be resolving against the wrong issue.
    pub unconfirmed_link: Option<ExternalId>,
}

/// Why a dossier's sections cannot be shown. A remote-side reason carries
/// the content the remote holds that has no Markdown form.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum UnrenderableReason {
    LocalUnreadable,
    /// Reported under the `local-unreadable` keyword, which the sync skill
    /// documents as covering a file whose frontmatter does not parse.
    LocalUnparseable(String),
    RemoteUnrenderable(Unrenderable),
    LocalPullResidue(Unrenderable),
    /// The remote has no Markdown form and the item's legacy entry cannot
    /// show which local change is unsent, so no local overwrite is safe.
    LegacyUnrenderable(Unrenderable),
}

impl UnrenderableReason {
    const fn keyword(&self) -> &'static str {
        match self {
            Self::LocalUnreadable | Self::LocalUnparseable(_) => {
                "local-unreadable"
            }
            Self::RemoteUnrenderable(_) => "remote-unrenderable",
            Self::LocalPullResidue(_) => "local-pull-residue",
            Self::LegacyUnrenderable(_) => "legacy-unrenderable",
        }
    }

    fn cause(&self) -> Option<&str> {
        match self {
            Self::LocalUnreadable => None,
            Self::LocalUnparseable(detail) => Some(detail),
            Self::RemoteUnrenderable(cause)
            | Self::LocalPullResidue(cause)
            | Self::LegacyUnrenderable(cause) => Some(&cause.detail),
        }
    }

    fn remedy(&self, id: &str) -> String {
        match self {
            Self::LocalUnparseable(_) => format!(
                "This conflict could not be rendered: the local file's \
                 frontmatter does not parse. Item {id} was left unresolved. \
                 Fix the frontmatter and re-run the sync, or edit the work \
                 item by hand."
            ),
            Self::LocalUnreadable => format!(
                "This conflict could not be rendered: the local file could \
                 not be read. Item {id} was left unresolved. Fix the file and \
                 re-run the sync, or edit the work item by hand."
            ),
            Self::RemoteUnrenderable(_) => format!(
                "This conflict could not be rendered: the remote description \
                 holds content with no Markdown form. Item {id} was left \
                 unresolved. Either edit the description in Jira until it \
                 renders and re-run the sync, or resolve with --resolve \
                 {id}=local, which replaces the remote description with the \
                 local body."
            ),
            Self::LocalPullResidue(_) => format!(
                "This conflict could not be rendered: the local file still \
                 holds the raw tracker document an earlier pull wrote, and \
                 the remote description holds content with no Markdown form. \
                 Item {id} was left unresolved. If the file holds the \
                 remote's current document and only its frontmatter changed, \
                 revert that edit, sync once so the item's baseline is \
                 rewritten, then reapply it. Otherwise edit the description \
                 in Jira until it renders, then resolve with --resolve \
                 {id}=remote."
            ),
            Self::LegacyUnrenderable(_) => format!(
                "This conflict could not be rendered: the remote description \
                 holds content with no Markdown form, and the item's baseline \
                 predates the current digest recipe, so it cannot show which \
                 local change is unsent. Item {id} was left unresolved, and \
                 --resolve {id}=local is refused. If only the frontmatter \
                 changed and the remote description has not, revert that \
                 edit, sync once so the item's baseline is rewritten, then \
                 reapply it. Otherwise edit the description in Jira until it \
                 renders, then resolve with --resolve {id}=remote."
            ),
        }
    }
}

/// A dossier rendered to text, tagged by whether its sections could be
/// shown.
pub enum DossierRender {
    Renderable(String),
    Unrenderable(String),
}

fn format_epoch_utc(epoch: u64) -> String {
    i64::try_from(epoch)
        .ok()
        .and_then(|secs| OffsetDateTime::from_unix_timestamp(secs).ok())
        .and_then(|instant| instant.format(&Rfc3339).ok())
        .unwrap_or_else(|| "(unavailable)".to_owned())
}

fn render_stamp(stamp: &RemoteTimestamp) -> String {
    stamp
        .reported()
        .map_or_else(|| "(unavailable)".to_owned(), str::to_owned)
}

fn render_local_modified(local_modified: Option<u64>) -> String {
    local_modified.map_or_else(|| "(unavailable)".to_owned(), format_epoch_utc)
}

fn render_titles(dossier: &ConflictDossier) -> String {
    match &dossier.remote_title {
        Some(remote) if *remote != dossier.title => {
            format!("{} → {remote}", dossier.title)
        }
        _ => dossier.title.clone(),
    }
}

fn dossier_header(dossier: &ConflictDossier, status_lines: &str) -> String {
    let banner = dossier
        .unconfirmed_link
        .as_ref()
        .map(|key| {
            format!(
                "This item was linked to {key} without a recorded sync; if \
                 {key} is the wrong issue, re-adopt or create instead of \
                 resolving\n\n"
            )
        })
        .unwrap_or_default();
    format!(
        "{banner}# Conflict: {}\n{status_lines}title: {}\nlocal modified: \
         {}\nremote updated: {}\n\n",
        dossier.id,
        render_titles(dossier),
        render_local_modified(dossier.local_modified),
        render_stamp(&dossier.remote_updated),
    )
}

fn renderable_header(dossier: &ConflictDossier) -> String {
    dossier_header(dossier, "status: renderable\n")
}

fn unrenderable_header(
    dossier: &ConflictDossier,
    reason: &UnrenderableReason,
) -> String {
    let cause_line = reason
        .cause()
        .map(|cause| format!("cause: {cause}\n"))
        .unwrap_or_default();
    let status_lines = format!(
        "status: unrenderable\nreason: {}\n{cause_line}",
        reason.keyword()
    );
    format!(
        "{}{}\n\n",
        dossier_header(dossier, &status_lines),
        reason.remedy(&dossier.id),
    )
}

/// Renders a dossier to text.
///
/// An infallible header, then each section through the injected `render`.
/// A dossier with an [`UnrenderableReason`] downgrades to
/// [`DossierRender::Unrenderable`] without rendering any section.
pub fn render_dossier(
    dossier: &ConflictDossier,
    render: &dyn Fn(&SectionDiff) -> String,
) -> DossierRender {
    if let Some(reason) = &dossier.unrenderable {
        return DossierRender::Unrenderable(unrenderable_header(
            dossier, reason,
        ));
    }
    let mut sections = String::new();
    for section in &dossier.sections {
        sections.push_str(&render(section));
    }
    DossierRender::Renderable(renderable_header(dossier) + &sections)
}

fn file_mtime_secs(path: &std::path::Path) -> Option<u64> {
    std::fs::metadata(path)
        .and_then(|metadata| metadata.modified())
        .ok()
        .and_then(|modified| {
            modified.duration_since(std::time::UNIX_EPOCH).ok()
        })
        .map(|duration| duration.as_secs())
}

/// Each reconciled item's baseline entry shape, read once per run.
struct EntryShapes(BTreeMap<String, EntryShape>);

impl EntryShapes {
    fn read(
        items: &[LocalItem],
        baseline: &crate::sync::baseline::Baseline,
    ) -> Self {
        Self(
            items
                .iter()
                .map(|item| {
                    (item.id.clone(), EntryShape::of(baseline.get(&item.id)))
                })
                .collect(),
        )
    }

    fn of(&self, id: &str) -> EntryShape {
        self.0.get(id).copied().unwrap_or(EntryShape::Legacy)
    }
}

/// What an item's baseline entry recorded of its local file at the last
/// sync, under the entry's own recipe.
enum RecordedLocal {
    RecipeOne {
        fingerprints: LocalFingerprints,
        legacy: Option<String>,
    },
    Legacy(String),
}

/// Each reconciled item's recorded local digest, read once per run; an item
/// without one has no entry, a blanked local hash, or an unknown recipe.
struct RecordedLocals(BTreeMap<String, RecordedLocal>);

impl RecordedLocals {
    fn read(
        items: &[LocalItem],
        baseline: &crate::sync::baseline::Baseline,
    ) -> Self {
        Self(
            items
                .iter()
                .filter_map(|item| {
                    let recorded = match baseline.get(&item.id)? {
                        Entry::Split(entry) => RecordedLocal::RecipeOne {
                            fingerprints: entry.split().local.clone()?,
                            legacy: entry.legacy().local.clone(),
                        },
                        Entry::Legacy { legacy, .. } => {
                            RecordedLocal::Legacy(legacy.local.clone()?)
                        }
                        Entry::Unsupported { .. } => return None,
                    };
                    Some((item.id.clone(), recorded))
                })
                .collect(),
        )
    }

    fn unchanged_since_sync(
        &self,
        id: &str,
        snapshot: &ItemSnapshot<'_>,
    ) -> UnchangedSinceSync {
        match self.0.get(id) {
            Some(RecordedLocal::RecipeOne {
                fingerprints,
                legacy,
            }) if snapshot.local().is_ok_and(|now| now == *fingerprints) => {
                let legacy_matches = legacy.as_ref().is_some_and(|recorded| {
                    snapshot.legacy_local().is_ok_and(|now| now == *recorded)
                });
                if legacy_matches {
                    UnchangedSinceSync::BothRecipes
                } else {
                    UnchangedSinceSync::RecipeOne
                }
            }
            Some(RecordedLocal::Legacy(recorded))
                if snapshot
                    .legacy_local()
                    .is_ok_and(|now| now == *recorded) =>
            {
                UnchangedSinceSync::Legacy
            }
            _ => UnchangedSinceSync::No,
        }
    }
}

/// Whether `item` is a conflict that keeps its local hash: one with no safe
/// local overwrite, whose remedy is to revert a metadata edit so the entry
/// migrates, which needs the hash it was recorded with.
fn keeps_local_hash(item: &LocalItem, knowledge: &RunKnowledge<'_>) -> bool {
    let Some(projected) = knowledge.projection(&item.id) else {
        return false;
    };
    knowledge.local_content(item).is_ok_and(|content| {
        LocalWorkItem::parse(content).is_ok_and(|local| {
            legacy_unrenderable(
                knowledge.comparison,
                knowledge.shape(&item.id),
                &local.body,
                projected,
            )
        })
    })
}

/// What this run knows about each reconciled item: its local file as the
/// run read it, the remote it was compared with, and its baseline entry's
/// shape. Each item and its snapshot are paired once, here.
struct RunKnowledge<'a> {
    facts: GatheredFacts,
    comparison: &'a BodyComparison<'a>,
    items: &'a [LocalItem],
    snapshots: Vec<ItemSnapshot<'a>>,
    shapes: EntryShapes,
    recorded_locals: RecordedLocals,
    by_id: BTreeMap<&'a str, usize>,
}

impl<'a> RunKnowledge<'a> {
    fn gather(
        facts: GatheredFacts,
        items: &'a [LocalItem],
        baseline: &crate::sync::baseline::Baseline,
        digester: &'a BaselineDigester<'a>,
    ) -> Self {
        let snapshots = items
            .iter()
            .map(|item| {
                let remote_content = facts
                    .per_id
                    .get(&item.id)
                    .and_then(|(remote, _)| remote.body.clone());
                ItemSnapshot::new(&item.path, remote_content, digester)
            })
            .collect();
        let by_id = items
            .iter()
            .enumerate()
            .map(|(position, item)| (item.id.as_str(), position))
            .collect();
        Self {
            facts,
            comparison: digester.comparison(),
            items,
            snapshots,
            shapes: EntryShapes::read(items, baseline),
            recorded_locals: RecordedLocals::read(items, baseline),
            by_id,
        }
    }

    fn plan(
        &self,
        baseline: &crate::sync::baseline::Baseline,
        request: &SyncRequest<'_>,
        unconfirmed_links: &BTreeSet<String>,
    ) -> SyncPlan {
        let plan_inputs =
            self.facts
                .plan_inputs(self.items, &self.snapshots, baseline);
        compute_plan(
            &plan_inputs,
            request.direction,
            &PlanOrders {
                resolutions: request.resolutions,
                pending_push: request.pending_push_orders,
                unconfirmed_links,
            },
        )
    }

    fn item(&self, id: &str) -> Option<&'a LocalItem> {
        self.by_id
            .get(id)
            .and_then(|&position| self.items.get(position))
    }

    fn snapshot(&self, id: &str) -> Option<&ItemSnapshot<'a>> {
        self.by_id
            .get(id)
            .and_then(|&position| self.snapshots.get(position))
    }

    fn shape(&self, id: &str) -> EntryShape {
        self.shapes.of(id)
    }

    fn unchanged_since_sync(&self, id: &str) -> UnchangedSinceSync {
        self.snapshot(id)
            .map_or(UnchangedSinceSync::No, |snapshot| {
                self.recorded_locals.unchanged_since_sync(id, snapshot)
            })
    }

    fn remote(&self, id: &str) -> Option<&GatheredRemote> {
        self.facts.per_id.get(id).map(|(remote, _)| remote)
    }

    fn projection(&self, id: &str) -> Option<&str> {
        self.remote(id).and_then(|remote| remote.body.as_deref())
    }

    /// `item`'s file as the run read it, before classifying it.
    fn local_content(&self, item: &LocalItem) -> Result<&str, ApplyError> {
        ItemAttempt::begin(&item.id).observe_local(
            SyncOperation::ReadLocal,
            || match self.snapshot(&item.id).map(ItemSnapshot::read) {
                None => Err(StepError::Failed(
                    "the run took no snapshot of the file".to_owned(),
                )),
                Some(Ok(content)) => Ok(content),
                Some(Err(UnreadContent::Undecodable)) => {
                    Err(StepError::Refused(ApplyError::LocalUnparseable {
                        item_id: item.id.clone(),
                        operation: SyncOperation::ReadLocal,
                        detail: UnreadContent::Undecodable.to_string(),
                    }))
                }
                Some(Err(unread)) => Err(StepError::Failed(unread.to_string())),
            },
        )
    }

    fn remote_updated(&self, id: &str) -> RemoteTimestamp {
        self.remote(id).map_or(RemoteTimestamp::NotRead, |remote| {
            remote.remote_updated.clone()
        })
    }
}

fn build_dossiers(
    items: &[ReportedItem],
    knowledge: &RunKnowledge<'_>,
    unconfirmed_links: &BTreeSet<String>,
) -> Vec<ConflictDossier> {
    dossiers_to_refresh(items)
        .into_iter()
        .filter_map(|id| {
            let item = knowledge.item(id)?;
            Some(ConflictDossier {
                unconfirmed_link: item
                    .external_id
                    .clone()
                    .filter(|_| unconfirmed_links.contains(&item.id)),
                ..dossier_for(id, item, knowledge)
            })
        })
        .collect()
}

fn stale_dossier_ids(items: &[ReportedItem]) -> Vec<String> {
    dossiers_gone_stale(items)
        .into_iter()
        .map(str::to_owned)
        .collect()
}

fn dossier_for(
    id: &str,
    item: &LocalItem,
    knowledge: &RunKnowledge<'_>,
) -> ConflictDossier {
    let Ok(content) = knowledge.local_content(item) else {
        return unreadable_dossier(
            id,
            knowledge.remote_updated(id),
            UnrenderableReason::LocalUnreadable,
        );
    };
    match LocalWorkItem::parse(content) {
        Ok(local) => readable_dossier(id, item, knowledge, content, &local),
        Err(detail) => unreadable_dossier(
            id,
            knowledge.remote_updated(id),
            UnrenderableReason::LocalUnparseable(detail),
        ),
    }
}

fn unreadable_dossier(
    id: &str,
    remote_updated: RemoteTimestamp,
    reason: UnrenderableReason,
) -> ConflictDossier {
    ConflictDossier {
        id: id.to_owned(),
        title: String::new(),
        remote_title: None,
        local_modified: None,
        remote_updated,
        sections: Vec::new(),
        unrenderable: Some(reason),
        unconfirmed_link: None,
    }
}

fn readable_dossier(
    id: &str,
    item: &LocalItem,
    knowledge: &RunKnowledge<'_>,
    local_content: &str,
    local: &LocalWorkItem,
) -> ConflictDossier {
    let comparison = knowledge.comparison;
    let remote_projection = knowledge.projection(id).unwrap_or("");
    let unrenderable_reason = |cause| {
        if comparison
            .pull_residue(&local.body, remote_projection)
            .is_some()
        {
            UnrenderableReason::LocalPullResidue(cause)
        } else if legacy_unrenderable(
            comparison,
            knowledge.shape(id),
            &local.body,
            remote_projection,
        ) {
            UnrenderableReason::LegacyUnrenderable(cause)
        } else {
            UnrenderableReason::RemoteUnrenderable(cause)
        }
    };
    let (sections, unrenderable) =
        comparison.local_body(remote_projection).map_or_else(
            |cause| (Vec::new(), Some(unrenderable_reason(cause))),
            |remote_body| {
                let reconstructed = local.with_body(&remote_body);
                (
                    comparison
                        .differing_sections(local_content, &reconstructed),
                    None,
                )
            },
        );
    ConflictDossier {
        id: id.to_owned(),
        title: local.title.clone(),
        remote_title: knowledge
            .projection(id)
            .map(|projection| remote_fields(projection).title),
        local_modified: file_mtime_secs(&item.path),
        remote_updated: knowledge.remote_updated(id),
        sections,
        unrenderable,
        unconfirmed_link: None,
    }
}

/// Reports the whole plan for a preview, attaching to each send either the
/// refusal the run would meet, as a failure, or a local payload-validation
/// outcome.
///
/// Every other planned action is reported `NotApplied`, so the report never
/// shrinks below the plan. The `validate_update` call is a local composition
/// check — it makes no remote call — so a `Rejected` outcome names a
/// locally-detectable missing field without reproducing the tracker's own
/// field validation.
fn validate_pushes(
    plan: &work::sync::SyncPlan,
    tracker: &dyn RemoteTracker,
    knowledge: &RunKnowledge<'_>,
) -> Vec<ReportedItem> {
    plan.actions
        .iter()
        .map(|planned| {
            let checked = if planned.action() == Action::Pull {
                check_pull(planned, knowledge)
            } else {
                planned
                    .action()
                    .sends_to_tracker()
                    .then(|| check_send(planned, tracker, knowledge))
                    .flatten()
            };
            match checked {
                Some(Err(refused)) => ReportedItem {
                    planned: planned.clone(),
                    outcome: ItemOutcome::Failed(refused),
                    validation: None,
                    kept_edits: None,
                    leftover_marker: None,
                    notice: None,
                    rewrite: None,
                },
                validated => ReportedItem {
                    planned: planned.clone(),
                    outcome: ItemOutcome::NotApplied,
                    validation: validated.and_then(Result::ok),
                    kept_edits: None,
                    leftover_marker: None,
                    notice: None,
                    rewrite: None,
                },
            }
        })
        .collect()
}

/// Why a pull would fail before writing anything, as the run would report it.
fn check_pull(
    planned: &PlannedAction,
    knowledge: &RunKnowledge<'_>,
) -> Option<Result<tracker::ValidationOutcome, ApplyError>> {
    let item = knowledge.item(planned.id())?;
    pulled_file(item, knowledge).err().map(Err)
}

/// What a send carries: the local title and body, either withheld.
struct Payload<'a> {
    title: Option<&'a str>,
    body: Option<&'a str>,
}

impl<'a> Payload<'a> {
    /// `None` for an action that sends nothing.
    const fn of(action: Action, title: &'a str, body: &'a str) -> Option<Self> {
        match action {
            Action::Push(FieldDelivery::Send) | Action::Overwrite => {
                Some(Self {
                    title: Some(title),
                    body: Some(body),
                })
            }
            Action::Push(FieldDelivery::Withhold) => Some(Self {
                title: None,
                body: Some(body),
            }),
            Action::Retitle => Some(Self {
                title: Some(title),
                body: None,
            }),
            _ => None,
        }
    }
}

/// A send that passed every refusal, ready to validate or to send, with the
/// local file it was composed from.
struct PreparedSend<'k> {
    action: Action,
    content: &'k str,
    local: LocalWorkItem,
}

impl PreparedSend<'_> {
    fn payload(&self) -> Option<Payload<'_>> {
        Payload::of(self.action, &self.local.title, &self.local.body)
    }
}

/// The one gate both a preview and a run put a send through, so each
/// reports the same failure.
fn prepare_send<'k>(
    planned: &PlannedAction,
    item: &LocalItem,
    external_id: &ExternalId,
    knowledge: &'k RunKnowledge<'_>,
) -> Result<PreparedSend<'k>, ApplyError> {
    let content = knowledge.local_content(item)?;
    let local = LocalWorkItem::parse(content)
        .map_err(|detail| unparseable_local(&item.id, detail))?;
    if let Some(refusal) = send_refusal(
        knowledge.comparison,
        planned.action(),
        knowledge.shape(&item.id),
        &local.body,
        knowledge.projection(&item.id),
    ) {
        return Err(refused_send(
            &item.id,
            planned.action(),
            external_id,
            refusal,
        ));
    }
    Ok(PreparedSend {
        action: planned.action(),
        content,
        local,
    })
}

/// The refusal a send would meet, or else the tracker's payload check of
/// exactly what the action sends.
fn check_send(
    planned: &PlannedAction,
    tracker: &dyn RemoteTracker,
    knowledge: &RunKnowledge<'_>,
) -> Option<Result<tracker::ValidationOutcome, ApplyError>> {
    let item = knowledge.item(planned.id())?;
    let external_id = item.external_id.as_ref()?;
    let prepared = match prepare_send(planned, item, external_id, knowledge) {
        Ok(prepared) => prepared,
        Err(refused) => return Some(Err(refused)),
    };
    let payload = prepared.payload()?;
    Some(Ok(tracker.validate_update(
        external_id,
        payload.title,
        payload.body,
    )))
}

const fn sending_operation(action: Action) -> SyncOperation {
    match action {
        Action::Retitle => SyncOperation::Retitle,
        _ => SyncOperation::Update,
    }
}

fn refused_send(
    item_id: &str,
    action: Action,
    external_id: &ExternalId,
    refusal: SendRefusal,
) -> ApplyError {
    let item_id = item_id.to_owned();
    let operation = sending_operation(action);
    match refusal {
        SendRefusal::PullResidue => ApplyError::LocalPullResidue {
            item_id,
            operation,
            external_id: external_id.clone(),
        },
        SendRefusal::RemoteUnrenderable(cause) => {
            ApplyError::RemoteUnrenderable {
                item_id,
                operation,
                cause,
            }
        }
        SendRefusal::RemoteUnfetched => {
            ApplyError::RemoteBodyUnavailable { item_id, operation }
        }
    }
}

struct Discovered {
    ids: Vec<ExternalId>,
    completeness: Completeness,
}

/// Who in `corpus` already carries `candidate` as its `external_id`,
/// compared by canonical key so a cosmetic spelling difference folds equal —
/// the same folding untracked discovery applies. Shared by the targeted-pull
/// filter (so a `pull_id` already bound locally is never re-imported) and
/// the create-from-local double-binding guard.
fn carrier_of(
    corpus: &[LocalItem],
    settled: &SettledView,
    candidate: &ExternalId,
) -> Option<KeyCarrier> {
    if settled.follows(candidate) {
        return Some(KeyCarrier::FollowedThisRun);
    }
    let key = canonical_external_key(candidate);
    corpus
        .iter()
        .find(|item| {
            item.external_id
                .as_ref()
                .is_some_and(|external| canonical_external_key(external) == key)
        })
        .map(|item| KeyCarrier::WorkItem(item.id.clone()))
}

/// The untracked remote issues: a `search` over `scope` minus the
/// canonicalised set of local `external_id`s. A stored id differing from a
/// search result only cosmetically folds equal and is excluded.
fn discover_untracked(
    tracker: &dyn RemoteTracker,
    scope: &SearchScope,
    items: &[LocalItem],
    settled: &SettledView,
) -> Result<Discovered, TrackerError> {
    let discovery = tracker.search(scope)?;
    let local: std::collections::BTreeSet<String> = items
        .iter()
        .filter_map(|item| item.external_id.as_ref())
        .map(canonical_external_key)
        .collect();
    // Dedup discovered-vs-discovered by canonical key — one issue reached via
    // several scopes appears once — before dropping those already local, then
    // reconcile in a total, deterministic order.
    let mut seen = std::collections::BTreeSet::new();
    let mut ids: Vec<ExternalId> = discovery
        .found
        .into_iter()
        .map(|(id, _)| id)
        .filter(|id| seen.insert(canonical_external_key(id)))
        .filter(|id| !local.contains(&canonical_external_key(id)))
        .filter(|id| !settled.follows(id))
        .collect();
    ids.sort_by(ordering::discovered_order);
    Ok(Discovered {
        ids,
        completeness: discovery.completeness,
    })
}

/// An unsynced item the run creates from local, with the planned action
/// that carries any order settling its pending push.
struct LocalCreate<'a> {
    item: &'a LocalItem,
    planned: PlannedAction,
}

impl LocalCreate<'_> {
    const fn relinks(&self) -> bool {
        matches!(self.planned.action(), Action::Relink)
    }

    const fn route(&self) -> CreateRoute<'_> {
        match (self.relinks(), self.planned.order()) {
            (_, None) => CreateRoute::Unordered,
            (true, Some(order)) => CreateRoute::Relink(order),
            (false, Some(order)) => CreateRoute::Ordered(order),
        }
    }

    const fn adopts(&self) -> bool {
        matches!(self.planned.order(), Some(PendingPushOrder::Adopt(_)))
    }

    /// The create's report line, carrying the order that settled it; a
    /// relink keeps its planned state.
    fn report(&self, outcome: ItemOutcome) -> ReportedItem {
        let row = create_report(
            self.item.id.clone(),
            Action::CreateFromLocal,
            outcome,
        );
        ReportedItem {
            planned: if self.relinks() {
                self.planned.clone()
            } else {
                row.planned.with_order_of(&self.planned)
            },
            ..row
        }
    }
}

/// How a create reaches the tracker. The run and the preview both route on
/// it, and a create's request carries exactly the order its route names.
#[derive(Clone, Copy)]
enum CreateRoute<'a> {
    Unordered,
    Ordered(&'a PendingPushOrder),
    Relink(&'a PendingPushOrder),
}

impl<'a> CreateRoute<'a> {
    const fn order(self) -> Option<&'a PendingPushOrder> {
        match self {
            Self::Unordered => None,
            Self::Ordered(order) | Self::Relink(order) => Some(order),
        }
    }
}

/// Takes the planned relinks out of `plan`, since they are applied beside
/// the creates; under `--pull-only` none is applied, and each order is
/// refused instead.
fn relinks<'a>(
    plan: &mut SyncPlan,
    items: &'a [LocalItem],
    direction: SyncDirection,
) -> Vec<LocalCreate<'a>> {
    let (relinks, actions): (Vec<PlannedAction>, Vec<PlannedAction>) =
        std::mem::take(&mut plan.actions)
            .into_iter()
            .partition(|planned| planned.action() == Action::Relink);
    plan.actions = actions;
    if matches!(direction, SyncDirection::PullOnly) {
        return Vec::new();
    }
    relinks
        .into_iter()
        .filter_map(|planned| {
            items
                .iter()
                .find(|item| item.id == planned.id())
                .map(|item| LocalCreate { item, planned })
        })
        .collect()
}

/// The issues a preview's adopt orders would link, read but not linked.
/// An issue the tracker cannot find under its key is left for the apply to
/// refuse.
fn previewed_adoptions(
    tracker: &dyn RemoteTracker,
    creates: &[LocalCreate<'_>],
) -> Vec<Adoption> {
    creates
        .iter()
        .filter_map(|create| match create.planned.order() {
            Some(PendingPushOrder::Adopt(key)) => {
                let key = ExternalId::from(key);
                match tracker.locate(&key) {
                    Ok(Located::Found(issue))
                        if canonical_external_key(&issue.key)
                            == canonical_external_key(&key) =>
                    {
                        Some(Adoption {
                            id: create.item.id.clone(),
                            title: issue_title(&issue),
                            key,
                        })
                    }
                    _ => None,
                }
            }
            _ => None,
        })
        .collect()
}

/// Takes the unsynced items a run creates from local out of `plan`, so each
/// is reported once, by its create.
fn unsynced_creates<'a>(
    plan: &mut SyncPlan,
    items: &'a [LocalItem],
    direction: SyncDirection,
) -> Vec<LocalCreate<'a>> {
    if matches!(direction, SyncDirection::PullOnly) {
        return Vec::new();
    }
    let mut creates = Vec::new();
    let mut remaining = Vec::new();
    for planned in std::mem::take(&mut plan.actions) {
        match creatable_item(&planned, items) {
            Some(item) => creates.push(LocalCreate { item, planned }),
            None => remaining.push(planned),
        }
    }
    plan.actions = remaining;
    creates
}

/// A draft is never created from local: it reaches the tracker only through
/// promotion, which retires its ID.
fn creatable_item<'a>(
    planned: &PlannedAction,
    items: &'a [LocalItem],
) -> Option<&'a LocalItem> {
    if planned.state() != SyncState::Unsynced
        || planned.action() != Action::Noop
        || DraftId::parse(planned.id()).is_some()
    {
        return None;
    }
    items.iter().find(|item| item.id == planned.id())
}

/// One refusal per pending-push order that reaches no create, so an order
/// is never silently ignored. An unclassifiable item already fails on its
/// own row.
fn refused_orders(
    request: &SyncRequest<'_>,
    plan: &SyncPlan,
    creates_from_local: &[LocalCreate<'_>],
) -> Vec<ApplyError> {
    request
        .pending_push_orders
        .iter()
        .filter(|(id, _)| {
            !creates_from_local
                .iter()
                .any(|create| &create.item.id == *id)
        })
        .filter(|(id, _)| {
            !plan.unclassifiable.iter().any(|item| &item.id == *id)
        })
        .map(|(id, order)| ApplyError::OrderRefused {
            item_id: id.clone(),
            order: order.clone(),
            refusal: Box::new(why_no_create(request, id)),
        })
        .collect()
}

fn why_no_create(request: &SyncRequest<'_>, id: &str) -> OrderRefusal {
    let named = || id.to_owned();
    if matches!(request.direction, SyncDirection::PullOnly) {
        return OrderRefusal::PullOnly;
    }
    let Some(item) = request.corpus.iter().find(|item| item.id == id) else {
        return OrderRefusal::NoSuchItem { id: named() };
    };
    if !request.reconciled().iter().any(|item| item.id == id) {
        return match request.selection {
            ItemSelection::Targeted { .. } => {
                OrderRefusal::TargetedOut { id: named() }
            }
            ItemSelection::All | ItemSelection::Settled { .. } => {
                OrderRefusal::DeferredByIdentity { id: named() }
            }
        };
    }
    if DraftId::parse(id).is_some() {
        return OrderRefusal::Draft { id: named() };
    }
    item.external_id.as_ref().map_or_else(
        || OrderRefusal::NoSuchItem { id: named() },
        |key| OrderRefusal::ConfirmedLink {
            id: named(),
            key: key.clone(),
            path: item.path.clone(),
        },
    )
}

fn read_local_content(item: &LocalItem) -> Result<String, ApplyError> {
    ItemAttempt::begin(&item.id).observe_local(SyncOperation::ReadLocal, || {
        std::fs::read_to_string(&item.path).map_err(|error| {
            if error.kind() == std::io::ErrorKind::InvalidData {
                StepError::Refused(ApplyError::LocalUnparseable {
                    item_id: item.id.clone(),
                    operation: SyncOperation::ReadLocal,
                    detail: UnreadContent::Undecodable.to_string(),
                })
            } else {
                StepError::Failed(error)
            }
        })
    })
}

/// A create report line, always `Unsynced`-stated so it renders as an action
/// row rather than folding into the synced count, and never awaiting-human.
fn create_report(
    id: String,
    action: Action,
    outcome: ItemOutcome,
) -> ReportedItem {
    ReportedItem {
        planned: PlannedAction::new(id, SyncState::Unsynced, action),
        outcome,
        validation: None,
        kept_edits: None,
        leftover_marker: None,
        notice: None,
        rewrite: None,
    }
}

fn send_outcome(
    applier: &mut ItemApplier<'_, '_>,
    planned: &PlannedAction,
    item: &LocalItem,
    external_id: &ExternalId,
    knowledge: &RunKnowledge<'_>,
) -> (ItemOutcome, Option<RewriteNotice>) {
    let prepared = match prepare_send(planned, item, external_id, knowledge) {
        Ok(prepared) => prepared,
        Err(refused) => return (ItemOutcome::Failed(refused), None),
    };
    match prepared.payload() {
        Some(Payload {
            title: Some(title),
            body: None,
        }) => {
            let retitled = applier.retitle(&RetitleRequest {
                id: &item.id,
                external_id,
                title,
                sent_content: prepared.content,
                agreement: planned.body_agreement(),
            });
            (outcome_of(retitled.result), None)
        }
        Some(Payload {
            title,
            body: Some(body),
        }) => {
            let pushed = applier.push(&PushRequest {
                id: &item.id,
                external_id,
                title,
                body,
                sent_content: prepared.content,
            });
            let rewrite = pushed.rewrite_at(&item.path);
            (outcome_of(pushed.result), rewrite)
        }
        _ => (ItemOutcome::NotApplied, None),
    }
}

fn outcome_of<T>(result: Result<T, ApplyError>) -> ItemOutcome {
    match result {
        Ok(_) => ItemOutcome::Applied,
        Err(error) => ItemOutcome::Failed(error),
    }
}

/// The file a pull of `item` would write over the one it was classified
/// against, and the remote it came from.
struct PulledFile<'a> {
    classified_content: &'a str,
    content: String,
    projected_body: &'a str,
    remote_updated: RemoteTimestamp,
}

fn pulled_file<'a>(
    item: &LocalItem,
    knowledge: &'a RunKnowledge<'_>,
) -> Result<PulledFile<'a>, ApplyError> {
    let projected_body = knowledge.projection(&item.id).ok_or_else(|| {
        ApplyError::RemoteBodyUnavailable {
            item_id: item.id.clone(),
            operation: SyncOperation::Pull,
        }
    })?;
    let remote_body =
        knowledge
            .comparison
            .local_body(projected_body)
            .map_err(|cause| ApplyError::RemoteUnrenderable {
                item_id: item.id.clone(),
                operation: SyncOperation::Pull,
                cause,
            })?;
    let classified_content = knowledge.local_content(item)?;
    let local = LocalWorkItem::parse(classified_content)
        .map_err(|detail| unparseable_local(&item.id, detail))?;
    Ok(PulledFile {
        classified_content,
        content: local.with_body(&remote_body),
        projected_body,
        remote_updated: knowledge.remote_updated(&item.id),
    })
}

fn pull_outcome(
    applier: &mut ItemApplier<'_, '_>,
    item: &LocalItem,
    knowledge: &RunKnowledge<'_>,
    labels: &RunLabels<'_>,
) -> (ItemOutcome, Option<PathBuf>) {
    let pulled = match pulled_file(item, knowledge) {
        Ok(pulled) => pulled,
        Err(error) => return (ItemOutcome::Failed(error), None),
    };
    let attempt = applier.pull(&PullRequest {
        id: &item.id,
        file_path: &item.path,
        classified_content: pulled.classified_content,
        content: &pulled.content,
        projected_body: pulled.projected_body,
        remote_updated: pulled.remote_updated,
        unchanged_since_sync: knowledge.unchanged_since_sync(&item.id),
        recovery_label: labels.label_for(&item.id),
    });
    (outcome_of(attempt.result), attempt.kept_edits)
}

/// This run's way of naming the directory a pull keeps an item's edits in.
struct RunLabels<'a> {
    labels: &'a dyn RecoveryLabels,
    run_start_epoch: u64,
}

impl RunLabels<'_> {
    fn label_for(&self, id: &str) -> Option<RecoveryLabel> {
        self.labels.label_for(id, self.run_start_epoch)
    }
}

fn record_outcome(
    applier: &mut ItemApplier<'_, '_>,
    planned: &PlannedAction,
    item: &LocalItem,
    snapshot: &ItemSnapshot<'_>,
    knowledge: &RunKnowledge<'_>,
) -> ItemOutcome {
    let fingerprints = match ItemAttempt::begin(&item.id).observe_local(
        SyncOperation::HashLocal,
        || {
            snapshot
                .recorded()
                .map_err(|error| StepError::Failed(error.to_string()))
        },
    ) {
        Ok(fingerprints) => fingerprints,
        Err(error) => return ItemOutcome::Failed(error),
    };
    outcome_of(
        applier
            .record_baseline(&RecordRequest {
                id: &item.id,
                file_path: &item.path,
                fingerprints,
                remote_updated: knowledge.remote_updated(&item.id),
                agreement: planned.body_agreement(),
            })
            .result,
    )
}

/// `item` reported as untouched for want of a known digest recipe, when its
/// entry was recorded under one this binary does not know.
fn noting_unsupported_recipe(
    item: ReportedItem,
    unsupported_recipe: &BTreeSet<String>,
) -> ReportedItem {
    if unsupported_recipe.contains(item.planned.id())
        && matches!(item.outcome, ItemOutcome::NotApplied)
    {
        ReportedItem {
            outcome: ItemOutcome::UnsupportedRecipe,
            ..item
        }
    } else {
        item
    }
}

const fn not_applied(planned: PlannedAction) -> ReportedItem {
    ReportedItem {
        planned,
        outcome: ItemOutcome::NotApplied,
        validation: None,
        kept_edits: None,
        leftover_marker: None,
        notice: None,
        rewrite: None,
    }
}

/// Applies one id-keyed planned action, returning its report line. A `Conflict`
/// under any skip action records its id for baseline blanking, unless it
/// [keeps its local hash](keeps_local_hash). The two create actions are
/// unreachable: both create paths run out-of-band of this loop.
fn apply_planned_action(
    applier: &mut ItemApplier<'_, '_>,
    planned: PlannedAction,
    knowledge: &RunKnowledge<'_>,
    labels: &RunLabels<'_>,
    blank_local_hash: &mut Vec<String>,
) -> ReportedItem {
    let item = knowledge.item(planned.id());
    let mut kept_edits = None;
    let mut rewrite = None;
    let outcome = match planned.action() {
        Action::RecordBaseline => {
            match item.zip(knowledge.snapshot(planned.id())) {
                Some((item, snapshot)) => {
                    record_outcome(applier, &planned, item, snapshot, knowledge)
                }
                None => return not_applied(planned),
            }
        }
        Action::Push(_) | Action::Retitle | Action::Overwrite => match item
            .and_then(|item| item.external_id.as_ref().map(|id| (item, id)))
        {
            Some((item, external_id)) => {
                let (outcome, noticed) = send_outcome(
                    applier,
                    &planned,
                    item,
                    external_id,
                    knowledge,
                );
                rewrite = noticed;
                outcome
            }
            None => return not_applied(planned),
        },
        Action::Pull => match item {
            Some(item) => {
                let (outcome, kept) =
                    pull_outcome(applier, item, knowledge, labels);
                kept_edits = kept;
                outcome
            }
            None => return not_applied(planned),
        },
        Action::Prompt | Action::SkipConflict | Action::SkipDirty => {
            let keeps_hash =
                item.is_some_and(|item| keeps_local_hash(item, knowledge));
            if matches!(planned.state(), SyncState::Conflict) && !keeps_hash {
                blank_local_hash.push(planned.id().to_owned());
            }
            ItemOutcome::NotApplied
        }
        Action::Noop => ItemOutcome::NotApplied,
        Action::CreateFromRemote | Action::CreateFromLocal | Action::Relink => {
            unreachable!(
                "the create and relink actions are applied out-of-band beside \
             the creates, never through the id-keyed plan loop, and decide() \
             never produces them"
            )
        }
    };
    ReportedItem {
        planned,
        outcome,
        validation: None,
        kept_edits,
        leftover_marker: None,
        notice: None,
        rewrite,
    }
}

/// Where an item's create keeps its pending-push marker and its adoption
/// record, both named by the item's id.
struct CreateStatePaths {
    marker: PathBuf,
    adoption_record: PathBuf,
}

impl CreateStatePaths {
    fn for_item(request: &SyncRequest<'_>, id: &str) -> Option<Self> {
        Some(Self {
            marker: crate::sync::pending_push::for_item(
                request.integrations_root,
                request.integration,
                id,
            )?,
            adoption_record: crate::sync::adoption_records::path(
                request.integrations_root,
                request.integration,
                id,
            )?,
        })
    }
}

/// What a create-from-local is built from, read before any marker is: the
/// draft's own title, body and kind, and where its create keeps its state.
struct LocalCreateInputs {
    title: String,
    body: String,
    kind: String,
    paths: CreateStatePaths,
}

impl LocalCreateInputs {
    fn gather(
        create: &LocalCreate<'_>,
        request: &SyncRequest<'_>,
    ) -> Result<Self, ApplyError> {
        let item = create.item;
        let content = read_local_content(item)?;
        let (_, body) = crate::sync::digest::split_frontmatter_and_body(
            &content,
        )
        .map_err(|error| unparseable_local(&item.id, error.to_string()))?;
        let fields = create_request_fields::read(&content)
            .map_err(|error| unparseable_local(&item.id, error.to_string()))?;
        let paths =
            CreateStatePaths::for_item(request, &item.id).ok_or_else(|| {
                ItemAttempt::begin(&item.id).io_failure(
                    SyncOperation::MarkerWrite,
                    "id cannot name a pending-push marker",
                )
            })?;
        Ok(Self {
            title: fields.title,
            body,
            kind: fields.kind,
            paths,
        })
    }

    fn create_request<'a>(
        &'a self,
        create: &'a LocalCreate<'_>,
        sync: &'a SyncRequest<'_>,
        author: &'a dyn LocalAuthor,
        carrier_of: &'a dyn Fn(&ExternalId) -> Option<KeyCarrier>,
        attempted_at: u64,
    ) -> CreateFromLocalRequest<'a> {
        let item = create.item;
        CreateFromLocalRequest {
            item_id: &item.id,
            file_path: &item.path,
            title: &self.title,
            body: &self.body,
            kind: &self.kind,
            marker_path: &self.paths.marker,
            adoption_record_path: &self.paths.adoption_record,
            author,
            carrier_of,
            corpus_blocked_by: sync.inventory.blocking_fault(),
            order: create.route().order(),
            linked: item.external_id.as_ref(),
            tracker_name: sync.integration,
            attempted_at,
        }
    }
}

fn previewed_outcome(
    create: &LocalCreate<'_>,
    request: &SyncRequest<'_>,
    author: &dyn LocalAuthor,
    tracking: &dyn RepositoryTracking,
    carrier_of: &dyn Fn(&ExternalId) -> Option<KeyCarrier>,
    attempted_at: u64,
) -> ItemOutcome {
    let CreateRoute::Unordered = create.route() else {
        return ItemOutcome::NotApplied;
    };
    let inputs = LocalCreateInputs::gather(create, request);
    let decision = inputs.and_then(|inputs| {
        let local_create = inputs.create_request(
            create,
            request,
            author,
            carrier_of,
            attempted_at,
        );
        let marker = MarkerReading::read(&local_create, tracking);
        unordered_create_decision(&local_create, &marker)
    });
    match decision {
        Ok(_) => ItemOutcome::NotApplied,
        Err(error) => ItemOutcome::Failed(error),
    }
}

fn apply_local_create(
    applier: &mut ItemApplier<'_, '_>,
    create: &LocalCreate<'_>,
    request: &SyncRequest<'_>,
    author: &dyn LocalAuthor,
    carrier_of: &dyn Fn(&ExternalId) -> Option<KeyCarrier>,
    attempted_at: u64,
) -> (ReportedItem, Option<Adoption>) {
    let inputs = match LocalCreateInputs::gather(create, request) {
        Ok(inputs) => inputs,
        Err(error) => return (create.report(ItemOutcome::Failed(error)), None),
    };
    let local_create = inputs.create_request(
        create,
        request,
        author,
        carrier_of,
        attempted_at,
    );
    let attempted = match create.route() {
        CreateRoute::Relink(order) => applier.relink(&local_create, order),
        CreateRoute::Ordered(_) | CreateRoute::Unordered => {
            applier.create_from_local(&local_create)
        }
    };
    let rewrite = attempted.rewrite_at(&create.item.path);
    match attempted.result {
        Ok(created) => (
            ReportedItem {
                leftover_marker: created.leftover_marker,
                notice: created.notice,
                rewrite,
                ..create.report(ItemOutcome::Applied)
            },
            created.adopted,
        ),
        Err(error) => (
            ReportedItem {
                rewrite,
                ..create.report(ItemOutcome::Failed(error))
            },
            None,
        ),
    }
}

/// The gathered facts and bounded plan a run acts on, shared verbatim by the
/// preview and apply paths so both report the same blast radius.
struct PreparedRun<'a> {
    run_start_epoch: u64,
    unsupported_recipe: BTreeSet<String>,
    degradation: Degradation,
    read_failure: Option<TrackerError>,
    keyed_read_budget_limited: bool,
    knowledge: RunKnowledge<'a>,
    plan: SyncPlan,
    untracked: Vec<ExternalId>,
    discovery: DiscoveryStatus,
    discovery_deferral: Option<DiscoveryDeferral>,
    creates_from_local: Vec<LocalCreate<'a>>,
    refused_orders: Vec<ApplyError>,
    leftover_attempts: Vec<PathBuf>,
    unconfirmed_links: BTreeSet<String>,
}

/// Maps the bulk keyed read's completeness to the run's fate. A cap-hit is the
/// fail-loud, zero-write abort; a transient cutoff is a soft signal the run
/// carries and proceeds; a complete read is silent. The one place the
/// completeness signal is turned into a decision, so a new completeness cause
/// routes here rather than at a scattered inline check.
const fn classify_keyed_read(
    completeness: Completeness,
) -> Result<bool, RunError> {
    match completeness {
        Completeness::Complete => Ok(false),
        Completeness::Transient => Ok(true),
        Completeness::CapHit => Err(RunError::KeyedReadCapped),
    }
}

/// The remote issues a run imports, how discovery found them, and why it
/// imported none it would otherwise have.
struct Imports {
    ids: Vec<ExternalId>,
    discovery: DiscoveryStatus,
    deferral: Option<DiscoveryDeferral>,
}

impl Imports {
    const fn none(discovery: DiscoveryStatus) -> Self {
        Self {
            ids: Vec::new(),
            discovery,
            deferral: None,
        }
    }

    fn deferred_by(deferral: Option<PendingPushDeferral>) -> Self {
        Self {
            deferral: deferral.map(DiscoveryDeferral::PendingPush),
            ..Self::none(DiscoveryStatus::SkippedPendingPush)
        }
    }
}

/// What the pending pushes outstanding when a run starts say about its
/// untracked import.
struct PendingPushes {
    /// Issues a create may have made for an item: the keys created markers
    /// record, by item id.
    created: Vec<(String, ExternalId)>,
    adopted: Vec<ExternalId>,
    /// Why import must wait, before any search is worth running.
    unsettled: Option<PendingPushDeferral>,
    /// Attempt markers left on items that have since been linked, which
    /// never create again.
    leftover: Vec<PathBuf>,
}

impl PendingPushes {
    fn outstanding(request: &SyncRequest<'_>) -> Self {
        let adopted = request
            .pending_push_orders
            .values()
            .filter_map(|order| match order {
                PendingPushOrder::Adopt(key) => Some(ExternalId::from(key)),
                PendingPushOrder::Create => None,
            })
            .collect();
        let mut pending = Self {
            created: Vec::new(),
            adopted,
            unsettled: None,
            leftover: Vec::new(),
        };
        let entries = match crate::sync::pending_push::outstanding(
            request.integrations_root,
            request.integration,
        ) {
            Ok(entries) => entries,
            Err(error) => {
                pending.unsettled =
                    Some(PendingPushDeferral::Unlisted(error.to_string()));
                return pending;
            }
        };
        let mut unsettled = Vec::new();
        for entry in entries {
            let (path, attempted, created) = match entry {
                Ok((
                    path,
                    Marker::Legacy(PendingPush::Created {
                        external_id, ..
                    }),
                )) => (path, false, Some(external_id)),
                Ok((path, Marker::Legacy(PendingPush::Attempted { .. }))) => {
                    (path, true, None)
                }
                Ok((_, Marker::Promotion(_))) => continue,
                Err(unreadable) => (unreadable.path, true, None),
            };
            let Some(id) = path.file_stem().and_then(|stem| stem.to_str())
            else {
                continue;
            };
            if let Some(key) = created {
                pending.created.push((id.to_owned(), key));
            }
            let Some(item) = request.corpus.iter().find(|item| item.id == id)
            else {
                continue;
            };
            if item.external_id.is_some() {
                if attempted {
                    pending.leftover.push(path);
                }
            } else if attempted && !request.pending_push_orders.contains_key(id)
            {
                unsettled.push(id.to_owned());
            }
        }
        if !unsettled.is_empty() {
            pending.unsettled = Some(PendingPushDeferral::Unsettled(unsettled));
        }
        pending
    }

    /// `discovered` without any issue a pending push may have made or an
    /// adopt order links: a marker's key, or the key its issue moved to.
    fn excluding(
        &self,
        tracker: &dyn RemoteTracker,
        request: &SyncRequest<'_>,
        discovered: Discovered,
    ) -> Result<Discovered, PendingPushDeferral> {
        let found: BTreeSet<String> =
            discovered.ids.iter().map(canonical_external_key).collect();
        let carried: BTreeSet<String> = request
            .corpus
            .iter()
            .filter_map(|item| item.external_id.as_ref())
            .map(canonical_external_key)
            .collect();
        let mut excluded: BTreeSet<String> = self
            .adopted
            .iter()
            .chain(self.created.iter().map(|(_, key)| key))
            .map(canonical_external_key)
            .collect();
        for (id, key) in &self.created {
            let canonical = canonical_external_key(key);
            if found.contains(&canonical) || carried.contains(&canonical) {
                continue;
            }
            match tracker.locate(key) {
                Ok(Located::Found(issue)) => {
                    excluded.insert(canonical_external_key(&issue.key));
                }
                Ok(Located::NotFound) => {}
                Err(error) => {
                    return Err(PendingPushDeferral::Unchecked {
                        id: id.clone(),
                        key: key.clone(),
                        cause: error.into_detail(),
                    });
                }
            }
        }
        Ok(Discovered {
            ids: discovered
                .ids
                .into_iter()
                .filter(|id| !excluded.contains(&canonical_external_key(id)))
                .collect(),
            ..discovered
        })
    }
}

/// The remote-side ids a run imports and the discovery line that describes how
/// they were found. A `Targeted` run pulls its confirmed `pull_ids` by id,
/// dropping any already bound in the corpus; a full run resolves its scope and
/// searches for untracked issues; a push-only full run does neither.
///
/// Computed from reads only, so the combined gate in [`prepare_run`] can bound
/// every write — planned pulls, planned pushes, and both create paths — before
/// a single one runs.
///
/// # Errors
///
/// [`RunError::DiscoveryUnconfigured`] when a full run's scope names no valid
/// target; [`RunError::DiscoveryIncomplete`] when the untracked search is cut
/// short.
fn untracked_to_import(
    ports: &SyncPorts<'_>,
    request: &SyncRequest<'_>,
    settled: &SettledView,
    pending: &PendingPushes,
) -> Result<Imports, RunError> {
    let blocked_by = request.inventory.blocking_fault();
    Ok(match &request.selection {
        ItemSelection::Targeted { pull_ids, .. } => {
            let confirmed: Vec<ExternalId> = pull_ids
                .iter()
                .filter(|id| carrier_of(request.corpus, settled, id).is_none())
                .cloned()
                .collect();
            match blocked_by {
                _ if confirmed.is_empty() => {
                    Imports::none(DiscoveryStatus::SkippedTargeted)
                }
                Some(blocking) => Imports {
                    ids: Vec::new(),
                    discovery: DiscoveryStatus::SkippedIncompleteCorpus,
                    deferral: Some(DiscoveryDeferral::CorpusIncomplete(
                        ApplyError::CorpusIncomplete {
                            subject: "-".to_owned(),
                            deferred: IncompleteCorpusDeferral::Import(
                                confirmed,
                            ),
                            blocking,
                        },
                    )),
                },
                None => {
                    let attempted = confirmed.len();
                    Imports {
                        ids: confirmed,
                        discovery: DiscoveryStatus::TargetedPull { attempted },
                        deferral: None,
                    }
                }
            }
        }
        ItemSelection::All | ItemSelection::Settled { .. }
            if matches!(request.direction, SyncDirection::PushOnly) =>
        {
            Imports::none(DiscoveryStatus::SkippedPushOnly)
        }
        ItemSelection::All | ItemSelection::Settled { .. }
            if blocked_by.is_some() =>
        {
            Imports::none(DiscoveryStatus::SkippedIncompleteCorpus)
        }
        ItemSelection::All | ItemSelection::Settled { .. }
            if pending.unsettled.is_some() =>
        {
            Imports::deferred_by(pending.unsettled.clone())
        }
        ItemSelection::All | ItemSelection::Settled { .. } => {
            searched_imports(ports, request, settled, pending)?
        }
    })
}

/// A whole-corpus run's untracked import: a search of the resolved scope,
/// less every issue a pending push may have made.
fn searched_imports(
    ports: &SyncPorts<'_>,
    request: &SyncRequest<'_>,
    settled: &SettledView,
    pending: &PendingPushes,
) -> Result<Imports, RunError> {
    let prepared = resolve_discovery_scope(ports, request)?;
    let resolved = if scope::is_broadened(&request.scope) {
        match scope::resolve_entities(ports.tracker, &prepared) {
            Ok(resolved) => resolved,
            Err(scope::EntityResolution::Unconfigured(error)) => {
                return Err(RunError::DiscoveryUnconfigured {
                    detail: error.detail,
                });
            }
            Err(scope::EntityResolution::Transient(error)) => {
                return Ok(Imports::none(DiscoveryStatus::Failed {
                    detail: error.into_detail(),
                }));
            }
        }
    } else {
        prepared
    };
    Ok(
        match discover_untracked(
            ports.tracker,
            &resolved,
            request.corpus,
            settled,
        ) {
            Ok(discovered) if !discovered.completeness.is_complete() => {
                return Err(RunError::DiscoveryIncomplete {
                    found: discovered.ids.len(),
                    completeness: discovered.completeness,
                });
            }
            Ok(discovered) => {
                match pending.excluding(ports.tracker, request, discovered) {
                    Ok(discovered) => {
                        let found = discovered.ids.len();
                        Imports {
                            ids: discovered.ids,
                            discovery: DiscoveryStatus::Ran { found },
                            deferral: None,
                        }
                    }
                    Err(deferral) => Imports::deferred_by(Some(deferral)),
                }
            }
            Err(TrackerError::Unconfigured { detail }) => {
                return Err(RunError::DiscoveryUnconfigured { detail });
            }
            Err(error) => Imports::none(DiscoveryStatus::Failed {
                detail: error.into_detail(),
            }),
        },
    )
}

/// The configuration-only half of discovery's pre-flight: the scope must name
/// a valid target before anything is read or written.
fn resolve_discovery_scope(
    ports: &SyncPorts<'_>,
    request: &SyncRequest<'_>,
) -> Result<SearchScope, RunError> {
    ports
        .tracker
        .resolve_scope(&request.scope)
        .map_err(|error| RunError::DiscoveryUnconfigured {
            detail: error.detail,
        })
}

/// Refuses a run whose discovery is misconfigured, before the identity pass
/// changes anything.
///
/// # Errors
///
/// [`RunError::DiscoveryUnconfigured`] when a run that would search names no
/// valid target.
pub fn preflight(
    ports: &SyncPorts<'_>,
    request: &SyncRequest<'_>,
) -> Result<(), RunError> {
    if request.discovery_search_suppressed()
        || matches!(request.direction, SyncDirection::PushOnly)
    {
        return Ok(());
    }
    resolve_discovery_scope(ports, request).map(|_| ())
}

/// Gathers facts, plans, discovers both create sets, and refuses before any
/// write when the plan's pull or push count exceeds its bound.
///
/// # Errors
///
/// [`RunError::Internal`] for a clock, baseline-store or planning failure;
/// [`RunError::DiscoveryUnconfigured`] when the discovery scope names no valid
/// target; [`RunError::DiscoveryIncomplete`] when the untracked search is cut
/// short; [`RunError::Refused`] when the plan would exceed the write bounds.
fn prepare_run<'a>(
    ports: &SyncPorts<'_>,
    digester: &'a BaselineDigester<'a>,
    baseline: &BaselineStore<'_>,
    request: &SyncRequest<'a>,
    facts: Option<GatheredFacts>,
    settled: &SettledView,
) -> Result<PreparedRun<'a>, RunError> {
    let run_start_epoch =
        ports.clock.run_start_epoch().map_err(RunError::Internal)?;

    let (loaded_baseline, degradation) = baseline
        .load()
        .map_err(|error| RunError::Internal(error.into()))?;

    let facts = facts.unwrap_or_else(|| {
        fetch::gather(
            request.reconciled(),
            &loaded_baseline,
            ports.tracker,
            ports.status,
            request.strategy,
            digester,
        )
    });

    // A capped keyed read leaves the un-read items' remote state unknown for
    // both pull and push, so abort here — before any planning or write.
    let keyed_read_budget_limited = classify_keyed_read(facts.keyed_read)?;

    let knowledge = RunKnowledge::gather(
        facts,
        request.reconciled(),
        &loaded_baseline,
        digester,
    );
    let unconfirmed_links = AdoptionRecords::new(
        request.integrations_root,
        request.integration,
        ports.files.tracking,
    )
    .unconfirmed(request.reconciled(), &loaded_baseline);
    let mut plan =
        knowledge.plan(&loaded_baseline, request, &unconfirmed_links);
    let relinks = relinks(&mut plan, request.reconciled(), request.direction);
    let mut creates_from_local =
        unsynced_creates(&mut plan, request.reconciled(), request.direction);
    creates_from_local.extend(relinks);

    let read_failure = knowledge.facts.read_failure.clone();
    let unsupported_recipe = request
        .reconciled()
        .iter()
        .filter(|item| {
            matches!(
                loaded_baseline.get(&item.id),
                Some(Entry::Unsupported { .. })
            )
        })
        .map(|item| item.id.clone())
        .collect();

    let pending_pushes = PendingPushes::outstanding(request);
    let Imports {
        ids: untracked,
        discovery,
        deferral: discovery_deferral,
    } = untracked_to_import(ports, request, settled, &pending_pushes)?;

    // A create-from-remote authors a new local file (pull-direction); a
    // create-from-local issues a new remote issue (push-direction). Each folds
    // into the existing directional bound rather than a third knob.
    let pulls = plan.pull_count() + untracked.len();
    let new_remote_issues = creates_from_local
        .iter()
        .filter(|create| !create.adopts())
        .count();
    let pushes = plan.push_count() + new_remote_issues;
    if request.max_pulls.exceeds(pulls) || request.max_pushes.exceeds(pushes) {
        return Err(RunError::Refused {
            pulls,
            pushes,
            max_pulls: request.max_pulls,
            max_pushes: request.max_pushes,
            new_local_files: untracked.len(),
            new_remote_issues,
        });
    }

    let refused_orders = refused_orders(request, &plan, &creates_from_local);

    Ok(PreparedRun {
        run_start_epoch,
        unsupported_recipe,
        degradation,
        read_failure,
        keyed_read_budget_limited,
        knowledge,
        plan,
        untracked,
        discovery,
        discovery_deferral,
        creates_from_local,
        refused_orders,
        leftover_attempts: pending_pushes.leftover,
        unconfirmed_links,
    })
}

/// Runs a complete sync: gather, plan, and — under [`RunMode::Apply`] —
/// execute.
///
/// Refuses before any write, in both modes, when the plan's pull or push
/// count exceeds its bound: a preview that reported an over-threshold plan
/// and exited 0 would mispredict exactly the run with the largest blast
/// radius.
///
/// # Errors
///
/// [`RunError::Internal`] for a clock, baseline-store or planning failure;
/// [`RunError::Refused`] when the plan would exceed the write bounds.
pub fn run<'a>(
    ports: &SyncPorts<'a>,
    baseline: &mut BaselineStore<'a>,
    request: &SyncRequest<'_>,
) -> Result<RunReport, RunError> {
    execute(ports, baseline, request, None, &SettledView::default())
}

/// Runs the engine over facts an identity pass already gathered, so the
/// remote is read once per run. The facts carry each item's dirtiness, so
/// `ports.status` is not consulted.
///
/// # Errors
///
/// As [`run`].
pub fn run_with<'a>(
    ports: &SyncPorts<'a>,
    baseline: &mut BaselineStore<'a>,
    request: &SyncRequest<'_>,
    facts: GatheredFacts,
    settled: &SettledView,
) -> Result<RunReport, RunError> {
    execute(ports, baseline, request, Some(facts), settled)
}

/// Removes the adoption records whose items now have a baseline entry; a
/// baseline that cannot be read retires nothing.
fn retire_confirmed_adoptions(
    records: &AdoptionRecords<'_>,
    ports: &SyncPorts<'_>,
    baseline: &BaselineStore<'_>,
) -> Vec<UnretiredRecord> {
    baseline.load().map_or_else(
        |_| Vec::new(),
        |(loaded, _)| {
            records.retire_confirmed(ports.files.integration_state, &loaded)
        },
    )
}

#[allow(clippy::too_many_lines)]
fn execute<'a>(
    ports: &SyncPorts<'a>,
    baseline: &mut BaselineStore<'a>,
    request: &SyncRequest<'_>,
    facts: Option<GatheredFacts>,
    settled: &SettledView,
) -> Result<RunReport, RunError> {
    let digester = BaselineDigester::new(ports.tracker, ports.parser);
    let PreparedRun {
        run_start_epoch,
        unsupported_recipe,
        degradation,
        read_failure,
        keyed_read_budget_limited,
        knowledge,
        plan,
        untracked,
        discovery,
        discovery_deferral,
        creates_from_local,
        refused_orders,
        leftover_attempts,
        unconfirmed_links,
    } = prepare_run(ports, &digester, baseline, request, facts, settled)?;

    let reported_as = |item: ReportedItem| {
        noting_unsupported_recipe(item, &unsupported_recipe)
    };
    let carrier =
        |candidate: &ExternalId| carrier_of(request.corpus, settled, candidate);
    if matches!(request.mode, RunMode::Preview) {
        let mut reported: Vec<ReportedItem> =
            validate_pushes(&plan, ports.tracker, &knowledge)
                .into_iter()
                .map(reported_as)
                .collect();
        for external_id in &untracked {
            reported.push(create_report(
                external_id.as_str().to_owned(),
                Action::CreateFromRemote,
                ItemOutcome::NotApplied,
            ));
        }
        for create in &creates_from_local {
            reported.push(create.report(previewed_outcome(
                create,
                request,
                ports.author,
                ports.files.tracking,
                &carrier,
                run_start_epoch,
            )));
        }
        if let Ok((mut recorded, _)) = baseline.load() {
            for (id, fidelity) in
                judging_unjudged_entries(&reported, &recorded, &knowledge)
            {
                recorded.judge(&id, &fidelity);
            }
            settling_rewrite_notices(&mut reported, &recorded, &knowledge);
        }
        let adoptions = previewed_adoptions(ports.tracker, &creates_from_local);
        let dossiers =
            build_dossiers(&reported, &knowledge, &unconfirmed_links);
        let stale_dossier_ids = stale_dossier_ids(&reported);
        return Ok(RunReport {
            scope: request.selection.corpus_scope(),
            mode: request.mode,
            inventory: request.inventory.clone(),
            identity: Vec::new(),
            promotions: Vec::new(),
            deferred: 0,
            reported,
            unclassifiable: plan.unclassifiable,
            refused_orders,
            adoptions,
            unretired_adoptions: Vec::new(),
            read_failure,
            baseline_degradation: degradation,
            finalisation: Finalisation::NotAttempted,
            dossiers,
            stale_dossier_ids,
            discovery,
            discovery_deferral,
            keyed_read_budget_limited,
        });
    }

    for marker in &leftover_attempts {
        let _ = ports.files.integration_state.remove(marker);
    }
    let adoption_records = AdoptionRecords::new(
        request.integrations_root,
        request.integration,
        ports.files.tracking,
    );
    let mut unretired =
        retire_confirmed_adoptions(&adoption_records, ports, baseline);

    let mut reported = Vec::with_capacity(
        plan.actions.len() + untracked.len() + creates_from_local.len(),
    );
    let mut blank_local_hash: Vec<String> = Vec::new();
    let mut adoptions = Vec::new();

    {
        let mut applier = ItemApplier::new(
            ApplierPorts {
                tracker: ports.tracker,
                parser: ports.parser,
                status: ports.status,
                files: ports.files,
            },
            baseline,
            run_start_epoch,
        );

        for external_id in &untracked {
            let outcome = outcome_of(
                applier.create_from_remote(external_id, ports.author).result,
            );
            reported.push(create_report(
                external_id.as_str().to_owned(),
                Action::CreateFromRemote,
                outcome,
            ));
        }

        let labels = RunLabels {
            labels: ports.recovery_labels,
            run_start_epoch,
        };
        for planned in plan.actions {
            reported.push(reported_as(apply_planned_action(
                &mut applier,
                planned,
                &knowledge,
                &labels,
                &mut blank_local_hash,
            )));
        }

        for create in &creates_from_local {
            let (row, adopted) = apply_local_create(
                &mut applier,
                create,
                request,
                ports.author,
                &carrier,
                run_start_epoch,
            );
            reported.push(row);
            adoptions.extend(adopted);
        }
    }

    let judged = baseline
        .load()
        .map(|(recorded, _)| {
            judging_unjudged_entries(&reported, &recorded, &knowledge)
        })
        .unwrap_or_default();
    let finalisation = finalise_baseline(
        baseline,
        &reported,
        &blank_local_hash,
        &judged,
        run_start_epoch,
        &request.selection,
    );
    if finalisation == Finalisation::Finalised {
        unretired =
            retire_confirmed_adoptions(&adoption_records, ports, baseline);
    }
    let unretired_adoptions = unretired;
    if let Ok((recorded, _)) = baseline.load() {
        settling_rewrite_notices(&mut reported, &recorded, &knowledge);
    }
    let dossiers = build_dossiers(&reported, &knowledge, &unconfirmed_links);
    let stale_dossier_ids = stale_dossier_ids(&reported);

    Ok(RunReport {
        scope: request.selection.corpus_scope(),
        mode: request.mode,
        inventory: request.inventory.clone(),
        identity: Vec::new(),
        promotions: Vec::new(),
        deferred: 0,
        reported,
        unclassifiable: plan.unclassifiable,
        refused_orders,
        adoptions,
        unretired_adoptions,
        read_failure,
        baseline_degradation: degradation,
        finalisation,
        dossiers,
        stale_dossier_ids,
        discovery,
        discovery_deferral,
        keyed_read_budget_limited,
    })
}

#[cfg(test)]
#[allow(
    clippy::panic,
    clippy::expect_used,
    clippy::unwrap_used,
    clippy::unnecessary_wraps
)]
mod tests {
    use tracker::RemoteTimestamp;
    use work::section_diff::SectionDiff;

    use super::render_dossier;
    use super::ConflictDossier;
    use super::DossierRender;

    fn section(name: &str, local: &str, remote: &str) -> SectionDiff {
        SectionDiff {
            name: name.to_owned(),
            local_line: None,
            local: local.to_owned(),
            remote: remote.to_owned(),
        }
    }

    fn dossier(
        local_modified: Option<u64>,
        remote_updated: RemoteTimestamp,
        sections: Vec<SectionDiff>,
    ) -> ConflictDossier {
        ConflictDossier {
            id: "0009".to_owned(),
            title: "The item's title".to_owned(),
            remote_title: None,
            local_modified,
            remote_updated,
            sections,
            unrenderable: None,
            unconfirmed_link: None,
        }
    }

    fn unsynced_item_0001() -> [crate::sync::fetch::LocalItem; 1] {
        [crate::sync::fetch::LocalItem {
            id: "0001".to_owned(),
            path: "0001.md".into(),
            external_id: None,
        }]
    }

    #[test]
    fn an_unsynced_noop_is_a_create_from_local() {
        use work::sync::Action;
        use work::sync::PlannedAction;
        use work::sync::SyncState;

        use super::creatable_item;

        let items = unsynced_item_0001();
        let noop =
            PlannedAction::new("0001", SyncState::Unsynced, Action::Noop);

        assert!(creatable_item(&noop, &items).is_some());
    }

    #[test]
    fn an_unsynced_relink_is_not_a_create_from_local() {
        use work::sync::Action;
        use work::sync::PlannedAction;
        use work::sync::SyncState;

        use super::creatable_item;

        let items = unsynced_item_0001();
        let relink =
            PlannedAction::new("0001", SyncState::Unsynced, Action::Relink);

        assert!(creatable_item(&relink, &items).is_none());
    }

    fn ok_renderer(section: &SectionDiff) -> String {
        format!("=== {} (- LOCAL / + REMOTE) ===\nbody\n\n", section.name)
    }

    #[test]
    fn classify_keyed_read_routes_each_completeness() {
        use tracker::Completeness;

        assert!(matches!(
            super::classify_keyed_read(Completeness::Complete),
            Ok(false)
        ));
        assert!(
            matches!(
                super::classify_keyed_read(Completeness::Transient),
                Ok(true)
            ),
            "a transient cutoff is a soft signal, not an abort"
        );
        assert!(
            matches!(
                super::classify_keyed_read(Completeness::CapHit),
                Err(super::RunError::KeyedReadCapped)
            ),
            "a cap-hit is the fail-loud abort"
        );
    }

    #[test]
    fn a_known_epoch_renders_as_iso_8601_utc() {
        assert_eq!(
            super::format_epoch_utc(1_700_000_000),
            "2023-11-14T22:13:20Z"
        );
    }

    #[test]
    fn both_absent_stamp_variants_and_absent_mtime_render_as_unavailable() {
        for stamp in [RemoteTimestamp::NotReported, RemoteTimestamp::NotRead] {
            let rendered =
                render_dossier(&dossier(None, stamp, Vec::new()), &ok_renderer);
            let DossierRender::Renderable(text) = rendered else {
                panic!("a section-free dossier renders");
            };
            assert!(text.contains("local modified: (unavailable)"), "{text}");
            assert!(text.contains("remote updated: (unavailable)"), "{text}");
            assert!(text.contains("status: renderable"), "{text}");
        }
    }

    #[test]
    fn a_reported_stamp_and_known_mtime_render_as_timestamps() {
        let rendered = render_dossier(
            &dossier(
                Some(1_700_000_000),
                RemoteTimestamp::Reported("2026-07-01T00:00:00Z".to_owned()),
                vec![section("(preamble)", "local body", "remote body")],
            ),
            &ok_renderer,
        );
        let DossierRender::Renderable(text) = rendered else {
            panic!("a section-free dossier renders");
        };
        assert!(
            text.contains("local modified: 2023-11-14T22:13:20Z"),
            "{text}"
        );
        assert!(
            text.contains("remote updated: 2026-07-01T00:00:00Z"),
            "{text}"
        );
        let (header, body) = text
            .split_once("=== (preamble) (- LOCAL / + REMOTE) ===")
            .expect("the section body lands under the header");
        assert!(header.contains("status: renderable"), "{text}");
        assert!(body.contains("body"), "{text}");
    }

    #[test]
    fn a_local_unreadable_dossier_is_unrenderable_without_rendering() {
        let must_not_render = |_: &SectionDiff| -> String {
            panic!("the renderer must not run for an unreadable local file")
        };
        let mut unreadable =
            dossier(None, RemoteTimestamp::NotRead, Vec::new());
        unreadable.unrenderable =
            Some(super::UnrenderableReason::LocalUnreadable);

        let rendered = render_dossier(&unreadable, &must_not_render);
        let DossierRender::Unrenderable(text) = rendered else {
            panic!("an unreadable local file downgrades to unrenderable");
        };
        assert!(text.contains("status: unrenderable"), "{text}");
        assert!(text.contains("reason: local-unreadable"), "{text}");
        assert!(text.contains("left unresolved"), "{text}");
    }

    #[test]
    fn a_send_from_an_unreadable_file_fails_as_the_read_it_needs() {
        let missing = tempfile::tempdir().expect("a temporary directory");
        let item = super::LocalItem {
            id: "0009".to_owned(),
            path: missing.path().join("0009-gone.md"),
            external_id: None,
        };
        let planned = work::sync::PlannedAction::new(
            "0009".to_owned(),
            work::sync::SyncState::LocallyModified,
            work::sync::Action::Push(work::sync::FieldDelivery::Send),
        );
        let facts = super::GatheredFacts {
            per_id: std::collections::BTreeMap::new(),
            identity: std::collections::BTreeMap::new(),
            read_failure: None,
            keyed_read: tracker::Completeness::Complete,
        };

        let digester = super::BaselineDigester::new(
            &tracker::PlainDialect,
            &corpus_adapters::CommonMarkBody,
        );
        let knowledge = super::RunKnowledge::gather(
            facts,
            std::slice::from_ref(&item),
            &crate::sync::baseline::Baseline::read(None).0,
            &digester,
        );

        let prepared = super::prepare_send(
            &planned,
            &item,
            &tracker::ExternalId::new("ENG-9".to_owned()),
            &knowledge,
        );

        assert!(
            matches!(
                prepared,
                Err(super::ApplyError::Io {
                    operation: super::SyncOperation::ReadLocal,
                    ..
                })
            ),
            "the send fails as the run's own read does"
        );
    }

    fn knowledge_of<'a>(
        item: &'a super::LocalItem,
        digester: &'a super::BaselineDigester<'a>,
    ) -> super::RunKnowledge<'a> {
        super::RunKnowledge::gather(
            super::GatheredFacts {
                per_id: std::collections::BTreeMap::new(),
                identity: std::collections::BTreeMap::new(),
                read_failure: None,
                keyed_read: tracker::Completeness::Complete,
            },
            std::slice::from_ref(item),
            &crate::sync::baseline::Baseline::read(None).0,
            digester,
        )
    }

    fn item_holding(dir: &std::path::Path, bytes: &[u8]) -> super::LocalItem {
        let path = dir.join("0009-item.md");
        std::fs::write(&path, bytes).expect("the item is written");
        super::LocalItem {
            id: "0009".to_owned(),
            path,
            external_id: Some(tracker::ExternalId::new("ENG-9".to_owned())),
        }
    }

    fn planned(action: work::sync::Action) -> work::sync::PlannedAction {
        work::sync::PlannedAction::new(
            "0009",
            work::sync::SyncState::LocallyModified,
            action,
        )
    }

    #[test]
    fn a_send_from_an_undecodable_file_is_unparseable_at_its_read() {
        let dir = tempfile::tempdir().expect("a temporary directory");
        let item = item_holding(dir.path(), &[0xff, 0xfe, b'\n']);
        let digester = super::BaselineDigester::new(
            &tracker::PlainDialect,
            &corpus_adapters::CommonMarkBody,
        );
        let knowledge = knowledge_of(&item, &digester);

        let refused = super::prepare_send(
            &planned(work::sync::Action::Push(work::sync::FieldDelivery::Send)),
            &item,
            &tracker::ExternalId::new("ENG-9".to_owned()),
            &knowledge,
        )
        .err()
        .expect("an undecodable file cannot be sent");

        assert_eq!(
            refused.class(),
            crate::sync::apply::FailureClass::Unparseable
        );
        assert_eq!(refused.operation(), super::SyncOperation::ReadLocal);
        assert!(refused.cause().contains("not UTF-8"), "{refused}");
    }

    #[test]
    fn each_refusal_names_the_operation_it_refused() {
        let dir = tempfile::tempdir().expect("a temporary directory");
        let unparseable = item_holding(dir.path(), b"---\nid: 0009\n");
        let digester = super::BaselineDigester::new(
            &tracker::PlainDialect,
            &corpus_adapters::CommonMarkBody,
        );
        let knowledge = knowledge_of(&unparseable, &digester);
        let external_id = tracker::ExternalId::new("ENG-9".to_owned());

        let unfetched = super::pulled_file(&unparseable, &knowledge)
            .err()
            .expect("a pull needs the remote body");
        assert_eq!(unfetched.operation(), super::SyncOperation::Pull);

        for (action, operation) in [
            (
                work::sync::Action::Push(work::sync::FieldDelivery::Send),
                super::SyncOperation::ParseLocal,
            ),
            (
                work::sync::Action::Retitle,
                super::SyncOperation::ParseLocal,
            ),
        ] {
            let refused = super::prepare_send(
                &planned(action),
                &unparseable,
                &external_id,
                &knowledge,
            )
            .err()
            .expect("unparseable frontmatter cannot be sent");
            assert_eq!(refused.operation(), operation, "{action:?}");
        }

        for (action, operation) in [
            (
                work::sync::Action::Push(work::sync::FieldDelivery::Send),
                super::SyncOperation::Update,
            ),
            (work::sync::Action::Overwrite, super::SyncOperation::Update),
            (work::sync::Action::Retitle, super::SyncOperation::Retitle),
        ] {
            let refused = super::refused_send(
                "0009",
                action,
                &external_id,
                super::SendRefusal::RemoteUnfetched,
            );
            assert_eq!(refused.operation(), operation, "{action:?}");
        }
    }

    #[test]
    fn an_unconfirmed_link_dossier_says_so() {
        for unrenderable in
            [None, Some(super::UnrenderableReason::LocalUnreadable)]
        {
            let linked = ConflictDossier {
                unconfirmed_link: Some(tracker::ExternalId::new(
                    "ENG-7".to_owned(),
                )),
                unrenderable,
                ..dossier(None, RemoteTimestamp::NotRead, Vec::new())
            };

            let (DossierRender::Renderable(text)
            | DossierRender::Unrenderable(text)) =
                render_dossier(&linked, &ok_renderer);

            assert!(
                text.starts_with(
                    "This item was linked to ENG-7 without a recorded sync; \
                     if ENG-7 is the wrong issue, re-adopt or create instead \
                     of resolving\n\n# Conflict: 0009\n"
                ),
                "{text}"
            );
        }
    }

    #[test]
    fn an_unrenderable_remote_dossier_names_its_cause_in_the_header() {
        let mut unrenderable =
            dossier(None, RemoteTimestamp::NotRead, Vec::new());
        unrenderable.unrenderable =
            Some(super::UnrenderableReason::RemoteUnrenderable(
                tracker::Unrenderable {
                    detail: "a panel has no Markdown form".to_owned(),
                },
            ));

        let DossierRender::Unrenderable(text) =
            render_dossier(&unrenderable, &ok_renderer)
        else {
            panic!("an unrenderable remote downgrades to unrenderable");
        };
        assert!(
            text.contains(
                "reason: remote-unrenderable\n\
                 cause: a panel has no Markdown form\n"
            ),
            "{text}"
        );
    }
}
