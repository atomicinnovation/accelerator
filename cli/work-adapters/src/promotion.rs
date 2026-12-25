//! Promoting a draft onto the issue a tracker creates for it.
//!
//! The service creates the remote issue, carries the tracker key into the
//! issue's H1, retires the draft ID to the key, and records the sync
//! baseline, recording each stage before the next, so any run can finish a
//! promotion another left.

use std::path::Path;
use std::path::PathBuf;

use corpus::body::BodyParser;
use corpus::StoreError;
use tracker::ExternalId;
use tracker::Located;
use tracker::RemoteIssue;
use tracker::RemoteTracker;
use work::draft_id::DraftId;
use work::identity::ItemIdentity;
use work::promotion::intended_baseline;
use work::promotion::next_step;
use work::promotion::retitling;
use work::promotion::without_ids;
use work::promotion::IntendedBaseline;
use work::promotion::LocalDigests;
use work::promotion::NotPromoted;
use work::promotion::Promotion;
use work::promotion::PromotionMode;
use work::promotion::PromotionRecord;
use work::promotion::PromotionStage;
use work::promotion::PromotionStep;
use work::promotion::ReadBack;
use work::promotion::RecordState;
use work::promotion::RemoteKeptReason;
use work::promotion::Retitling;
use work::retirement::retired_content;
use work::retirement::Retirement;
use work::retirement::RetirementCause;
use work::retirement::RetirementCauseKind;
use work::retirement::RetirementFailure;
use work::retirement::RetirementRefusal;
use work::sync::BodyEquivalence;
use work::sync::RequestFingerprint;
use work::sync::SyncedTrackerFields;
use work::tracker_key::TrackerKey;

use crate::create_request_fields;
use crate::promotion_records::PromotionRecords;
use crate::promotion_records::StoredRecord;
use crate::remote_create::send_create;
use crate::remote_create::CreateRequest;
use crate::remote_create::RemoteCreate;
use crate::retirement::acquire_retirement_lock;
use crate::retirement::corpus_identities;
use crate::retirement::finish_retirement;
use crate::retirement::plan_from_corpus;
use crate::retirement::retirement_outstanding;
use crate::retirement::FinishFailure;
use crate::retirement::RetirementLockGuard;
use crate::retirement::RetirementPorts;
use crate::sync::baseline_digester::BaselineDigester;
use crate::sync::created_baseline::record_created_baseline;
use crate::sync::digest;
use crate::sync::item_snapshot::ItemSnapshot;
use crate::sync::pending_push;
use crate::sync::synced_fields;
use work::identity_run::IdentityRunGuard;
use work::sync::PushOrigin;
use work::sync::PushVerdict;
use work::sync::PushedItem;
use work::sync::RewriteNotice;

/// What became of one draft a run set out to promote.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PromotionOutcome {
    Previewed,
    Promoted(Promotion),
    /// `held_key` names the issue the draft's record holds, once one
    /// exists.
    NotPromoted {
        reason: NotPromoted,
        held_key: Option<ExternalId>,
    },
}

/// Where a person looks to act on a row.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DetailSource {
    /// The item already claiming the key, or the file in the target's way.
    Holder,
    /// A path to restore from version control.
    Vcs,
    /// A path to restore from its copy in the recovery directory at
    /// `location`.
    Recovery { location: PathBuf },
    /// The row's own item: the draft, or the promoted item a conflict will
    /// be raised for.
    Item,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Detail {
    pub source: DetailSource,
    pub path: PathBuf,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PromotionRow {
    pub draft: String,
    /// Where the draft was when the run began.
    pub path: PathBuf,
    pub outcome: PromotionOutcome,
    /// What a person needs to look at: every unpromoted draft names at
    /// least one path, and so does a promotion the next sync will find in
    /// conflict.
    pub details: Vec<Detail>,
    /// This run's retitle, or that of the promotion it finished, when the
    /// tracker stored it with a different meaning; reported whether or not
    /// the promotion then finished.
    pub rewrite: Option<RewriteNotice>,
}

/// One promotion's result, with the verdict on the remote its landed
/// retitle left, which stands whether or not the promotion then finished.
#[derive(Debug)]
pub struct PromotionAttempt {
    pub result: Result<Promotion, NotPromoted>,
    pub verdict: PushVerdict,
}

impl PromotionAttempt {
    /// An attempt that stopped before anything could be judged.
    const fn stopped(reason: NotPromoted) -> Self {
        Self {
            result: Err(reason),
            verdict: PushVerdict::unread(PushOrigin::Pushed),
        }
    }
}

impl From<FinishedPromotion> for PromotionAttempt {
    fn from(finished: FinishedPromotion) -> Self {
        Self {
            result: Ok(finished.promotion),
            verdict: finished.verdict,
        }
    }
}

impl PromotionRow {
    /// `outcome` of promoting `draft`, with nothing else to report.
    #[must_use]
    pub fn new(draft: &str, path: PathBuf, outcome: PromotionOutcome) -> Self {
        Self {
            draft: draft.to_owned(),
            path,
            outcome,
            details: Vec::new(),
            rewrite: None,
        }
    }

    #[must_use]
    pub fn previewed(draft: &DraftId, path: PathBuf) -> Self {
        Self::new(draft.as_str(), path, PromotionOutcome::Previewed)
    }

    /// The row for a promotion that ran over `ports`, naming the key its
    /// record holds when it stopped short, and the paths a person needs.
    /// `state_dir` is where recovery directories live.
    #[must_use]
    pub fn of(
        draft: &DraftId,
        path: PathBuf,
        attempt: PromotionAttempt,
        ports: &PromotionPorts<'_>,
        state_dir: &Path,
    ) -> Self {
        let (outcome, details, key) = match attempt.result {
            Ok(promotion) => {
                let (Promotion::Completed(key, _)
                | Promotion::AlreadyDone(key)) = &promotion;
                let key = key.clone();
                let details = conflict_subject(&promotion, ports.retirement);
                (PromotionOutcome::Promoted(promotion), details, Some(key))
            }
            Err(reason) => {
                let held_key = held_key(&reason, draft, ports.records);
                let details = unpromoted_subjects(
                    &reason,
                    draft,
                    held_key.as_ref(),
                    &path,
                    ports.retirement,
                    state_dir,
                );
                let key = held_key.clone();
                (
                    PromotionOutcome::NotPromoted { reason, held_key },
                    details,
                    key,
                )
            }
        };
        let rewrite =
            key.filter(|_| attempt.verdict.is_rewritten())
                .and_then(|key| {
                    let promoted = promoted_path(&key, ports.retirement)
                        .unwrap_or_else(|| path.clone());
                    attempt.verdict.into_notice(PushedItem {
                        path: &promoted,
                        external_id: &key,
                    })
                });
        Self {
            details,
            rewrite,
            ..Self::new(draft.as_str(), path, outcome)
        }
    }
}

/// Where the item now carrying `key` lives, once the draft has taken it.
pub(crate) fn promoted_path(
    key: &ExternalId,
    ports: &RetirementPorts<'_>,
) -> Option<PathBuf> {
    corpus_identities(ports)
        .ok()?
        .into_iter()
        .find(|item| same(&item.id, key.as_str()))
        .map(|item| item.path)
}

fn conflict_subject(
    promotion: &Promotion,
    ports: &RetirementPorts<'_>,
) -> Vec<Detail> {
    let Promotion::Completed(key, work::sync::SyncState::Conflict) = promotion
    else {
        return Vec::new();
    };
    corpus_identities(ports)
        .ok()
        .and_then(|items| {
            items.into_iter().find(|item| same(&item.id, key.as_str()))
        })
        .map(|item| Detail {
            source: DetailSource::Item,
            path: item.path,
        })
        .into_iter()
        .collect()
}

fn unpromoted_subjects(
    reason: &NotPromoted,
    draft: &DraftId,
    held_key: Option<&ExternalId>,
    draft_path: &Path,
    ports: &RetirementPorts<'_>,
    state_dir: &Path,
) -> Vec<Detail> {
    let detail = |source, path: &Path| Detail {
        source,
        path: path.to_path_buf(),
    };
    match reason {
        NotPromoted::Refused(
            RetirementRefusal::IdTaken { holder, .. }
            | RetirementRefusal::KeyLinked { holder }
            | RetirementRefusal::TargetExists(holder),
        ) => vec![detail(DetailSource::Holder, holder)],
        NotPromoted::RetirementFailed(
            RetirementFailure::RestoreIncomplete { unrestored, .. },
        ) => {
            let recovery_dir = held_key
                .and_then(|key| TrackerKey::parse_any_supported(key.as_str()))
                .map(|key| {
                    Retirement::onto(draft.as_str(), &key).recovery_dir()
                });
            unrestored
                .iter()
                .map(|path| {
                    let copied = recovery_dir.as_ref().filter(|dir| {
                        !crate::retirement::copy_settled(
                            ports.files.recovery,
                            dir,
                            path,
                        )
                    });
                    detail(
                        copied.map_or(DetailSource::Vcs, |dir| {
                            DetailSource::Recovery {
                                location: state_dir.join(dir),
                            }
                        }),
                        path,
                    )
                })
                .collect()
        }
        _ => vec![detail(DetailSource::Item, draft_path)],
    }
}

/// The issue a draft left unpromoted already has: named by the reason, or
/// held by the draft's record.
#[must_use]
pub fn held_key(
    reason: &NotPromoted,
    draft: &DraftId,
    records: &dyn PromotionRecords,
) -> Option<ExternalId> {
    let named = match reason {
        NotPromoted::ReadBackFailed(key)
        | NotPromoted::RecordUnwritable { key: Some(key), .. }
        | NotPromoted::AdoptConflictsWithRecordedKey { recorded: key } => {
            Some(key.clone())
        }
        _ => None,
    };
    named.or_else(|| records.read(draft).key())
}

pub struct PromotionPorts<'a> {
    pub tracker: &'a dyn RemoteTracker,
    pub parser: &'a dyn BodyParser,
    pub retirement: &'a RetirementPorts<'a>,
    pub records: &'a dyn PromotionRecords,
}

impl PromotionPorts<'_> {
    const fn remote_reading(&self) -> RemoteReading<'_> {
        RemoteReading {
            tracker: self.tracker,
            parser: self.parser,
        }
    }
}

/// The draft as the tracker is asked to create it.
struct DraftContent {
    path: PathBuf,
    content: String,
    title: String,
    body: String,
    kind: String,
}

fn now_epoch() -> u64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|elapsed| elapsed.as_secs())
        .unwrap_or_default()
}

const fn store_failure(path: PathBuf, error: StoreError) -> NotPromoted {
    NotPromoted::RetirementFailed(RetirementFailure::RolledBack {
        cause: RetirementCause {
            path,
            kind: RetirementCauseKind::Store(error),
        },
    })
}

fn unwritable(key: Option<&TrackerKey>, error: &StoreError) -> NotPromoted {
    NotPromoted::RecordUnwritable {
        key: key.map(ExternalId::from),
        detail: error.to_string(),
    }
}

fn from_finish(failure: FinishFailure) -> NotPromoted {
    match failure {
        FinishFailure::Refused(refusal) => NotPromoted::Refused(refusal),
        FinishFailure::Failed(failure) => {
            NotPromoted::RetirementFailed(failure)
        }
    }
}

fn identities(
    ports: &RetirementPorts<'_>,
) -> Result<Vec<ItemIdentity>, NotPromoted> {
    corpus_identities(ports).map_err(from_finish)
}

const fn same(left: &str, right: &str) -> bool {
    left.eq_ignore_ascii_case(right)
}

fn read_draft(
    item: &ItemIdentity,
    ports: &RetirementPorts<'_>,
) -> Result<DraftContent, NotPromoted> {
    let unreadable = |detail: String| {
        store_failure(
            item.path.clone(),
            StoreError::Io {
                path: item.path.display().to_string(),
                detail,
            },
        )
    };
    let content = ports
        .files
        .reader
        .read(&item.path)
        .map_err(|error| unreadable(error.to_string()))?
        .ok_or_else(|| unreadable("the draft has gone".to_owned()))?;
    let (_, body) = digest::split_frontmatter_and_body(&content)
        .map_err(|error| unreadable(error.to_string()))?;
    let fields = create_request_fields::read(&content)
        .map_err(|error| unreadable(error.to_string()))?;
    Ok(DraftContent {
        path: item.path.clone(),
        title: fields.title,
        kind: fields.kind,
        body,
        content,
    })
}

fn read_back_of(
    digester: &BaselineDigester<'_>,
    issue: &RemoteIssue,
) -> ReadBack {
    let (hash, fingerprints) = digester.remote(&issue.body);
    ReadBack {
        hash,
        fingerprints: Some(fingerprints),
        updated: issue.updated.clone(),
    }
}

/// Both recipes' digests of `content`; only the legacy one when the
/// content cannot be fingerprinted.
fn local_digests(
    digester: &BaselineDigester<'_>,
    content: &str,
) -> LocalDigests {
    digester.local(content).map_or_else(
        |_| LocalDigests {
            legacy: digest::local(content).unwrap_or_default(),
            fingerprints: None,
        },
        |(legacy, fingerprints)| LocalDigests {
            legacy,
            fingerprints: Some(fingerprints),
        },
    )
}

const fn record_state(stored: &StoredRecord) -> RecordState<'_> {
    match stored {
        StoredRecord::Absent => RecordState::Absent,
        StoredRecord::Unreadable(_) => RecordState::Unreadable,
        StoredRecord::Present(record) => RecordState::Present(record),
    }
}

/// Promotes `draft`, resuming from wherever its record says an earlier run
/// stopped, under the retirement lock throughout.
///
/// # Errors
///
/// A [`NotPromoted`] naming why the draft is not yet promoted; the record
/// is left at the stage the next promotion resumes from.
pub fn promote(
    draft: &DraftId,
    mode: &PromotionMode,
    ports: &PromotionPorts<'_>,
    identity_run: &IdentityRunGuard,
) -> PromotionAttempt {
    let (items, lock) = match locked_items(ports, identity_run) {
        Ok(opened) => opened,
        Err(reason) => return PromotionAttempt::stopped(reason),
    };
    let Some(item) = items.iter().find(|item| same(&item.id, draft.as_str()))
    else {
        return match already_promoted(draft, &items, ports, &lock) {
            Ok(finished) => finished.into(),
            Err(reason) => PromotionAttempt::stopped(reason),
        };
    };
    let content = match read_draft(item, ports.retirement) {
        Ok(content) => content,
        Err(reason) => return PromotionAttempt::stopped(reason),
    };
    Promoting {
        draft,
        content: &content,
        ports,
        lock: &lock,
    }
    .run(mode)
}

fn locked_items(
    ports: &PromotionPorts<'_>,
    identity_run: &IdentityRunGuard,
) -> Result<(Vec<ItemIdentity>, RetirementLockGuard), NotPromoted> {
    let lock = acquire_retirement_lock(ports.retirement.lock, identity_run)
        .map_err(|error| {
            store_failure(ports.retirement.layout.work_dir.to_path_buf(), error)
        })?;
    Ok((identities(ports.retirement)?, lock))
}

/// How far one step carried a promotion.
enum Progress {
    Onward,
    /// The issue was retitled, and its new body judged; or the remote was
    /// kept, and nothing was.
    Retitled(PushVerdict),
    Finished(FinishedPromotion),
}

/// A draft ID no item holds as its `id`: promoted already when an item
/// carries it as an alias, whose outstanding record is finished first.
fn already_promoted(
    draft: &DraftId,
    items: &[ItemIdentity],
    ports: &PromotionPorts<'_>,
    lock: &RetirementLockGuard,
) -> Result<FinishedPromotion, NotPromoted> {
    let Some(holder) = items.iter().find(|item| {
        item.aliases.iter().any(|alias| same(alias, draft.as_str()))
    }) else {
        return Err(NotPromoted::Refused(RetirementRefusal::ItemNotFound(
            draft.as_str().to_owned(),
        )));
    };
    let verdict = match ports.records.read(draft) {
        StoredRecord::Present(record)
            if matches!(record.stage, PromotionStage::Retiring { .. }) =>
        {
            finish_promotion(
                &record,
                PushVerdict::unread(PushOrigin::Pushed),
                &ports.remote_reading(),
                ports.retirement,
                ports.records,
                lock,
            )?
            .verdict
        }
        _ => PushVerdict::unread(PushOrigin::Pushed),
    };
    Ok(FinishedPromotion {
        promotion: Promotion::AlreadyDone(ExternalId::new(holder.id.clone())),
        verdict,
    })
}

struct Promoting<'a> {
    draft: &'a DraftId,
    content: &'a DraftContent,
    ports: &'a PromotionPorts<'a>,
    lock: &'a RetirementLockGuard,
}

impl Promoting<'_> {
    fn run(&self, mode: &PromotionMode) -> PromotionAttempt {
        let mut verdict = PushVerdict::unread(PushOrigin::Pushed);
        loop {
            match self.take_next_step(mode, &verdict) {
                Ok(Progress::Onward) => {}
                Ok(Progress::Retitled(retitled)) => {
                    verdict = verdict.superseded_by(retitled);
                }
                Ok(Progress::Finished(finished)) => return finished.into(),
                Err(reason) => {
                    return PromotionAttempt {
                        result: Err(reason),
                        verdict,
                    };
                }
            }
        }
    }

    fn take_next_step(
        &self,
        mode: &PromotionMode,
        verdict: &PushVerdict,
    ) -> Result<Progress, NotPromoted> {
        let stored = self.ports.records.read(self.draft);
        match next_step(record_state(&stored), mode) {
            PromotionStep::CreateIssue => {
                self.create_issue().map(|()| Progress::Onward)
            }
            PromotionStep::VerifyThenAdopt(key) => {
                self.adopt(&key, &stored).map(|()| Progress::Onward)
            }
            PromotionStep::RetitleRemote(key) => {
                self.retitle_remote(&key, &stored).map(Progress::Retitled)
            }
            PromotionStep::Retire(key) => self
                .retire(&key, &stored, verdict.clone())
                .map(Progress::Finished),
            PromotionStep::Finish => {
                let StoredRecord::Present(record) = stored else {
                    return Err(NotPromoted::CreateOutcomeUnknown);
                };
                self.finish(&record, verdict.clone())
                    .map(Progress::Finished)
            }
            PromotionStep::Stop(reason) => Err(reason),
        }
    }

    fn finish(
        &self,
        record: &PromotionRecord,
        verdict: PushVerdict,
    ) -> Result<FinishedPromotion, NotPromoted> {
        finish_promotion(
            record,
            verdict,
            &self.ports.remote_reading(),
            self.ports.retirement,
            self.ports.records,
            self.lock,
        )
    }

    fn record(
        &self,
        request: RequestFingerprint,
        stage: PromotionStage,
    ) -> PromotionRecord {
        let content = self.content;
        PromotionRecord {
            draft_id: self.draft.clone(),
            request,
            content_digest: pending_push::content_digest(
                &content.title,
                &content.body,
                &content.kind,
                self.draft.as_str(),
            ),
            stage,
        }
    }

    fn save(&self, record: &PromotionRecord) -> Result<(), NotPromoted> {
        self.ports
            .records
            .save(record)
            .map_err(|error| unwritable(record.stage.key(), &error))
    }

    fn advance(
        &self,
        stored: &StoredRecord,
        stage: PromotionStage,
    ) -> Result<(), NotPromoted> {
        let StoredRecord::Present(record) = stored else {
            return Err(NotPromoted::CreateOutcomeUnknown);
        };
        self.save(&PromotionRecord {
            stage,
            ..(**record).clone()
        })
    }

    fn fresh_request(&self) -> RequestFingerprint {
        let content = self.content;
        RequestFingerprint {
            title: content.title.clone(),
            digest: pending_push::request_digest(
                &content.title,
                &content.body,
                &content.kind,
            ),
            attempted_at: now_epoch(),
            failure: None,
        }
    }

    fn create_issue(&self) -> Result<(), NotPromoted> {
        let content = self.content;
        let request = self.fresh_request();
        self.save(&self.record(request.clone(), PromotionStage::Attempted))?;
        let created = send_create(
            &CreateRequest {
                title: &content.title,
                body: &content.body,
                kind: &content.kind,
            },
            self.ports.tracker,
        );
        let forget = || {
            let _ = self.ports.records.remove(self.draft);
        };
        match created {
            RemoteCreate::Created(answered) => {
                let Some(key) =
                    TrackerKey::parse_any_supported(answered.as_str())
                else {
                    let _ = self.save(&self.record(
                        RequestFingerprint {
                            failure: Some(format!(
                                "the issue was created as '{answered}', \
                                 which is not a tracker key"
                            )),
                            ..request
                        },
                        PromotionStage::Attempted,
                    ));
                    return Err(NotPromoted::CreateOutcomeUnknown);
                };
                let created_remote_hash = self
                    .ports
                    .tracker
                    .show(&answered)
                    .ok()
                    .map(|issue| digest::remote_body(&issue.body));
                self.save(&self.record(
                    request,
                    PromotionStage::Created {
                        key,
                        created_remote_hash,
                    },
                ))
            }
            RemoteCreate::TrackerUnreachable => {
                forget();
                Err(NotPromoted::TrackerUnreachable)
            }
            RemoteCreate::Rejected { detail } => {
                forget();
                Err(NotPromoted::RequestRejected { detail })
            }
            RemoteCreate::OutcomeUnknown { detail } => {
                // The attempted record written before sending already guards
                // against a second create; failing to add the failure detail
                // to it must not hide that an issue may exist.
                let _ = self.save(&self.record(
                    RequestFingerprint {
                        failure: Some(detail),
                        ..request
                    },
                    PromotionStage::Attempted,
                ));
                Err(NotPromoted::CreateOutcomeUnknown)
            }
        }
    }

    /// Records the issue the user named as the draft's, once the tracker
    /// confirms it and nothing local already claims its key. The issue is
    /// never rewritten: its content is the user's.
    fn adopt(
        &self,
        named: &TrackerKey,
        stored: &StoredRecord,
    ) -> Result<(), NotPromoted> {
        let issue = match self.ports.tracker.locate(&ExternalId::from(named)) {
            Ok(Located::Found(issue)) => issue,
            Ok(Located::NotFound) => {
                return Err(NotPromoted::AdoptedIssueMissing(
                    ExternalId::from(named),
                ));
            }
            Err(_) => return Err(NotPromoted::TrackerUnreachable),
        };
        plan_from_corpus(&self.retirement(named), self.ports.retirement)
            .map_err(from_finish)?;
        let request = match stored {
            StoredRecord::Present(record) => record.request.clone(),
            StoredRecord::Absent | StoredRecord::Unreadable(_) => {
                self.fresh_request()
            }
        };
        self.save(&self.record(
            request,
            PromotionStage::RemoteKept {
                key: named.clone(),
                reason: RemoteKeptReason::UserNamedAdopt {
                    read_back: read_back_of(&self.digester(), &issue),
                },
            },
        ))
    }

    fn digester(&self) -> BaselineDigester<'_> {
        BaselineDigester::new(self.ports.tracker, self.ports.parser)
    }

    /// Whether `issue` holds the draft's title exactly and a body meaning
    /// what `body` does, once the draft ID and `key` are set aside.
    fn agrees_but_for_ids(
        &self,
        issue: &RemoteIssue,
        key: &TrackerKey,
        body: &str,
    ) -> bool {
        let ids = [self.draft.as_str(), key.as_str()];
        let digester = self.digester();
        let comparison = digester.comparison();
        let Ok(rendered) = comparison.local_body(&issue.body) else {
            return false;
        };
        let titled = |title: &str| SyncedTrackerFields {
            title: without_ids(title, &ids),
        };
        titled(&self.content.title)
            == titled(&synced_fields::remote_fields(&issue.body).title)
            && comparison.equivalence_to_rendered(
                &without_ids(body, &ids),
                &without_ids(&rendered, &ids),
            ) == BodyEquivalence::Equivalent
    }

    fn retirement<'k>(&'k self, key: &'k TrackerKey) -> Retirement<'k> {
        Retirement::onto(self.draft.as_str(), key)
    }

    fn promoted_content(&self, key: &TrackerKey) -> String {
        retired_content(
            &self.content.content,
            &self.retirement(key),
            &self.content.path,
            self.ports.retirement.layout.work_dir,
        )
    }

    fn show(&self, key: &TrackerKey) -> Result<RemoteIssue, NotPromoted> {
        let id = ExternalId::from(key);
        self.ports
            .tracker
            .show(&id)
            .map_err(|_| NotPromoted::ReadBackFailed(id))
    }

    /// The promoted body's verdict once the retitle lands; unjudged when
    /// the remote is kept instead.
    fn retitle_remote(
        &self,
        key: &TrackerKey,
        stored: &StoredRecord,
    ) -> Result<PushVerdict, NotPromoted> {
        let StoredRecord::Present(record) = stored else {
            return Err(NotPromoted::CreateOutcomeUnknown);
        };
        let PromotionStage::Created {
            created_remote_hash,
            ..
        } = &record.stage
        else {
            return Err(NotPromoted::CreateOutcomeUnknown);
        };
        let issue = self.show(key)?;
        let read_back = read_back_of(&self.digester(), &issue);
        let matches_draft =
            self.agrees_but_for_ids(&issue, key, &self.content.body);
        match retitling(
            created_remote_hash.as_deref(),
            &read_back,
            matches_draft,
        ) {
            Retitling::Keep(reason) => self
                .advance(
                    stored,
                    PromotionStage::RemoteKept {
                        key: key.clone(),
                        reason,
                    },
                )
                .map(|()| PushVerdict::unread(PushOrigin::Pushed)),
            Retitling::Retitle => {
                let promoted = self.promoted_content(key);
                let (_, body) = digest::split_frontmatter_and_body(&promoted)
                    .unwrap_or_default();
                if self
                    .ports
                    .tracker
                    .update(
                        &ExternalId::from(key),
                        Some(&self.content.title),
                        &body,
                    )
                    .is_err()
                {
                    return self
                        .advance(
                            stored,
                            PromotionStage::RemoteKept {
                                key: key.clone(),
                                reason: RemoteKeptReason::UpdateFailed {
                                    read_back,
                                },
                            },
                        )
                        .map(|()| PushVerdict::unread(PushOrigin::Pushed));
                }
                let updated = self.show(key)?;
                let digester = self.digester();
                self.advance(
                    stored,
                    PromotionStage::RemoteRetitled {
                        key: key.clone(),
                        read_back: read_back_of(&digester, &updated),
                    },
                )?;
                Ok(digester.comparison().push_verdict(
                    PushOrigin::Pushed,
                    &promoted,
                    Some(&updated.body),
                ))
            }
        }
    }

    fn retire(
        &self,
        key: &TrackerKey,
        stored: &StoredRecord,
        verdict: PushVerdict,
    ) -> Result<FinishedPromotion, NotPromoted> {
        let StoredRecord::Present(record) = stored else {
            return Err(NotPromoted::CreateOutcomeUnknown);
        };
        let issue = self.show(key)?;
        let retirement = self.retirement(key);
        let plan = plan_from_corpus(&retirement, self.ports.retirement)
            .map_err(from_finish)?;
        let promoted = plan
            .retired_item
            .unwrap_or_else(|| self.promoted_content(key));
        let digester = self.digester();
        let local = |content: &str| local_digests(&digester, content);
        let (_, promoted_body) =
            digest::split_frontmatter_and_body(&promoted).unwrap_or_default();
        let matches_promoted =
            self.agrees_but_for_ids(&issue, key, &promoted_body);
        let Some(baseline) = intended_baseline(
            &record.stage,
            &local(&self.content.content),
            &local(&promoted),
            matches_promoted,
        ) else {
            return Err(NotPromoted::CreateOutcomeUnknown);
        };
        let recovery_dir =
            work::retirement::RecoveryDir::parse(&retirement.recovery_dir())
                .ok_or_else(|| {
                    NotPromoted::Refused(
                        RetirementRefusal::IdNotOnePathComponent {
                            id: key.as_str().to_owned(),
                        },
                    )
                })?;
        let retiring = PromotionRecord {
            stage: PromotionStage::Retiring {
                key: key.clone(),
                baseline: Box::new(baseline),
                recovery_dir,
                before: Box::new(record.stage.clone()),
            },
            ..(**record).clone()
        };
        self.save(&retiring)?;
        self.finish(&retiring, verdict)
    }
}

/// The watermark a promotion records: its local digests can describe the
/// draft rather than the retired file, so the next sync must hash the file
/// instead of trusting an mtime older than the promotion.
const UNSYNCED_WATERMARK: u64 = 0;

/// What `finish_promotion` reads the promoted issue with, to predict the
/// next sync as the classifier will compute it.
pub struct RemoteReading<'a> {
    pub tracker: &'a dyn RemoteTracker,
    pub parser: &'a dyn BodyParser,
}

impl RemoteReading<'_> {
    /// The state the next sync finds the promoted item at `path` in, and the
    /// verdict on the body the retitle sent, from one read of the remote. A
    /// read that fails predicts `Synced`, as nothing can be compared.
    ///
    /// `retitled` is the remote as the retitle left it. A remote that has
    /// moved since may hold a person's edit, so it is not judged.
    fn read_promoted(
        &self,
        baseline: &IntendedBaseline,
        key: &ExternalId,
        path: &Path,
        retitled: Option<&ReadBack>,
    ) -> (work::sync::SyncState, PushVerdict) {
        let digester = BaselineDigester::new(self.tracker, self.parser);
        let projection = self.tracker.show(key).ok().map(|issue| issue.body);
        let promoted = ItemSnapshot::new(path, projection.clone(), &digester);
        let as_retitled = projection.as_deref().filter(|current| {
            retitled.is_some_and(|retitled| {
                digester.remote(current).0 == retitled.hash
            })
        });
        let verdict = promoted.read().map_or_else(
            |_| PushVerdict::unread(PushOrigin::Pushed),
            |content| {
                digester.comparison().push_verdict(
                    PushOrigin::Pushed,
                    content,
                    as_retitled,
                )
            },
        );
        let next_sync = baseline
            .next_sync(key, &promoted, &promoted)
            .unwrap_or(work::sync::SyncState::Synced);
        (next_sync, verdict)
    }
}

/// The remote as the retitle left it, when `stage` shows one landed.
const fn landed_retitle(stage: &PromotionStage) -> Option<&ReadBack> {
    match stage {
        PromotionStage::RemoteRetitled { read_back, .. } => Some(read_back),
        _ => None,
    }
}

/// A promotion carried to its end, with the verdict on the remote its
/// retitle left.
pub struct FinishedPromotion {
    pub promotion: Promotion,
    pub verdict: PushVerdict,
}

/// The one tail every promotion ends with, whoever runs it.
///
/// Retires the draft ID to the key if that is still outstanding, records
/// the intended baseline once the draft ID is only an alias of the key's
/// item, then removes the record. When the record shows the retitle
/// landed and the remote has not moved since, the promoted file is judged
/// against it, so a finish resumed by a later run marks the key as the
/// retitling run's would have; else `verdict`, the retitling run's own,
/// stands. The completed promotion names the state that baseline leaves the
/// promoted item in.
///
/// A refused or rolled-back retirement rewinds the record to its stage
/// before `Retiring`, so no `Retiring` record stands for a retirement that
/// is not in progress.
///
/// # Errors
///
/// A [`NotPromoted`] when the retirement is refused or fails, or the
/// baseline or record cannot be written.
pub fn finish_promotion(
    record: &PromotionRecord,
    verdict: PushVerdict,
    remote: &RemoteReading<'_>,
    retirement_ports: &RetirementPorts<'_>,
    records: &dyn PromotionRecords,
    lock: &RetirementLockGuard,
) -> Result<FinishedPromotion, NotPromoted> {
    let PromotionStage::Retiring {
        key,
        baseline,
        before,
        ..
    } = &record.stage
    else {
        return Err(NotPromoted::CreateOutcomeUnknown);
    };
    let retirement = Retirement::onto(record.draft_id.as_str(), key);
    let rewind = |failure: NotPromoted| {
        let _ = records.save(&PromotionRecord {
            stage: (**before).clone(),
            ..record.clone()
        });
        failure
    };
    let outstanding = retirement_outstanding(&retirement, retirement_ports)
        .map_err(|failure| rewind(from_finish(failure)))?;
    if outstanding {
        match finish_retirement(&retirement, retirement_ports, lock) {
            Ok(()) => {}
            Err(FinishFailure::Failed(
                failure @ RetirementFailure::RestoreIncomplete { .. },
            )) => return Err(NotPromoted::RetirementFailed(failure)),
            Err(failure) => return Err(rewind(from_finish(failure))),
        }
    }
    let items = identities(retirement_ports)?;
    let promoted_item = items.iter().find(|item| {
        same(&item.id, key.as_str())
            && item
                .aliases
                .iter()
                .any(|alias| same(alias, record.draft_id.as_str()))
    });
    let (next_sync, reread) = promoted_item.map_or_else(
        || {
            (
                work::sync::SyncState::Synced,
                PushVerdict::unread(PushOrigin::Pushed),
            )
        },
        |item| {
            remote.read_promoted(
                baseline,
                &ExternalId::from(key),
                &item.path,
                landed_retitle(before),
            )
        },
    );
    let verdict = verdict.superseded_by(reread);
    if let (Some(_), Some(store)) = (promoted_item, retirement_ports.baseline) {
        record_created_baseline(
            key.as_str(),
            baseline,
            store,
            UNSYNCED_WATERMARK,
            verdict.mark_change(),
        )
        .map_err(|error| unwritable(Some(key), &error))?;
    }
    records
        .remove(&record.draft_id)
        .map_err(|error| unwritable(Some(key), &error))?;
    Ok(FinishedPromotion {
        promotion: Promotion::Completed(ExternalId::from(key), next_sync),
        verdict,
    })
}
