//! What a push's read-back says, and what that means for the entry's
//! rewrite mark and the notice the push reports.

use std::path::Path;
use std::path::PathBuf;

use tracker::ExternalId;

use crate::sync::push_fidelity::PushFidelity;
use crate::sync::push_fidelity::RewrittenLines;
use crate::sync::rewrite_mark::MarkChange;

/// Where the body a read-back is judged against came from.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PushOrigin {
    /// This run pushed the body to an issue that already existed.
    Pushed,
    /// This run created the issue with the body.
    Created,
    /// An earlier run created the issue, so this run sent nothing to judge.
    CreatedEarlier,
}

/// A push's read-back judged for where its body came from.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PushVerdict {
    origin: PushOrigin,
    fidelity: PushFidelity,
}

impl PushVerdict {
    /// `fidelity` as the verdict on a push from `origin`.
    #[must_use]
    pub const fn on(origin: PushOrigin, fidelity: PushFidelity) -> Self {
        Self { origin, fidelity }
    }

    /// The verdict when nothing could be read back.
    #[must_use]
    pub const fn unread(origin: PushOrigin) -> Self {
        Self {
            origin,
            fidelity: PushFidelity::Unjudged,
        }
    }

    /// How recording this push treats the entry's rewrite mark.
    #[must_use]
    pub const fn mark_change(&self) -> MarkChange<'_> {
        match self.origin {
            PushOrigin::Pushed => MarkChange::Judged(&self.fidelity),
            PushOrigin::Created | PushOrigin::CreatedEarlier => {
                MarkChange::Fresh(&self.fidelity)
            }
        }
    }

    #[must_use]
    pub fn into_fidelity(self) -> PushFidelity {
        self.fidelity
    }

    /// The notice this push reports for the item at `path` known remotely
    /// as `external_id`: one only when the tracker rewrote it.
    #[must_use]
    pub fn into_notice(
        self,
        path: &Path,
        external_id: &ExternalId,
    ) -> Option<RewriteNotice> {
        RewriteNotice::on_push(self.fidelity, path, external_id)
    }
}

/// A push the tracker stored with a different meaning, for a person to
/// act on.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RewriteNotice {
    pub kind: RewriteKind,
    pub path: PathBuf,
    pub external_id: ExternalId,
    pub lines: RewrittenLines,
}

/// Whether a notice is of the push this run made, or of an earlier push
/// whose rewrite the tracker still holds.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RewriteKind {
    OnPush,
    StillOnPush,
}

impl RewriteNotice {
    /// The notice a push's verdict calls for: one only when it was
    /// rewritten.
    #[must_use]
    pub fn on_push(
        fidelity: PushFidelity,
        path: &Path,
        external_id: &ExternalId,
    ) -> Option<Self> {
        let PushFidelity::Rewritten { changes } = fidelity else {
            return None;
        };
        Some(Self {
            kind: RewriteKind::OnPush,
            path: path.to_path_buf(),
            external_id: external_id.clone(),
            lines: RewrittenLines::bounded(changes.into_vec()),
        })
    }
}
