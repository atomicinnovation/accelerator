//! What a push's read-back says, and what that means for the entry's
//! rewrite mark and the notice the push reports.

use std::path::Path;
use std::path::PathBuf;

use tracker::ExternalId;

use crate::sync::push_fidelity::PushFidelity;
use crate::sync::push_fidelity::RewrittenLines;
use crate::sync::rewrite_mark::MarkChange;

/// The issue whose read-back a push is judged by.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PushOrigin {
    /// One that already existed when this run pushed to it.
    Pushed,
    /// One created with the body, by this run or by an earlier run it
    /// resumes.
    Created,
}

/// A push's read-back judged for where its body came from; no fidelity when
/// the remote was not read back.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PushVerdict {
    origin: PushOrigin,
    fidelity: Option<PushFidelity>,
}

impl PushVerdict {
    /// `fidelity` as the verdict on a push from `origin`.
    #[must_use]
    pub const fn on(
        origin: PushOrigin,
        fidelity: Option<PushFidelity>,
    ) -> Self {
        Self { origin, fidelity }
    }

    /// The verdict when nothing could be read back.
    #[must_use]
    pub const fn unread(origin: PushOrigin) -> Self {
        Self::on(origin, None)
    }

    /// This verdict, unless `later` was reached by reading the remote again.
    #[must_use]
    pub fn superseded_by(self, later: Self) -> Self {
        if later.fidelity.is_some() {
            later
        } else {
            self
        }
    }

    /// How recording this push treats the entry's rewrite mark.
    #[must_use]
    pub const fn mark_change(&self) -> MarkChange<'_> {
        match (self.origin, self.fidelity.as_ref()) {
            (PushOrigin::Pushed, Some(fidelity)) => {
                MarkChange::Judged(fidelity)
            }
            (PushOrigin::Pushed, None) => MarkChange::Unread,
            (PushOrigin::Created, fidelity) => MarkChange::Created(fidelity),
        }
    }

    #[must_use]
    pub const fn is_rewritten(&self) -> bool {
        matches!(self.fidelity, Some(PushFidelity::Rewritten { .. }))
    }

    #[must_use]
    pub fn into_fidelity(self) -> Option<PushFidelity> {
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

/// Which push a notice is of, and how sure it is of a rewrite.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RewriteKind {
    /// The push this run made.
    OnPush,
    /// An earlier push, whose rewrite the tracker still holds.
    StillOnPush,
    /// An earlier push never read back: the remote differs from the body
    /// sent, by the tracker's rewrite or by a later edit.
    Suspected,
}

impl RewriteNotice {
    /// The notice a push's verdict calls for: one only when it was
    /// rewritten.
    #[must_use]
    pub fn on_push(
        fidelity: Option<PushFidelity>,
        path: &Path,
        external_id: &ExternalId,
    ) -> Option<Self> {
        Self::of(RewriteKind::OnPush, fidelity?, path, external_id)
    }

    /// The notice of a rewrite nothing proves is the tracker's.
    #[must_use]
    pub fn suspected(
        fidelity: PushFidelity,
        path: &Path,
        external_id: &ExternalId,
    ) -> Option<Self> {
        Self::of(RewriteKind::Suspected, fidelity, path, external_id)
    }

    fn of(
        kind: RewriteKind,
        fidelity: PushFidelity,
        path: &Path,
        external_id: &ExternalId,
    ) -> Option<Self> {
        let PushFidelity::Rewritten { changes } = fidelity else {
            return None;
        };
        Some(Self {
            kind,
            path: path.to_path_buf(),
            external_id: external_id.clone(),
            lines: RewrittenLines::bounded(&changes),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::PushOrigin;
    use super::PushVerdict;
    use crate::sync::push_fidelity::ChangedLine;
    use crate::sync::push_fidelity::ChangedLines;
    use crate::sync::push_fidelity::PushFidelity;
    use crate::sync::push_fidelity::RewriteDigest;

    fn rewritten() -> PushVerdict {
        PushVerdict::on(
            PushOrigin::Pushed,
            Some(PushFidelity::Rewritten {
                changes: ChangedLines::of(
                    ChangedLine::new("Notes", "a", "b"),
                    [],
                    |_| RewriteDigest::new("a to b".to_owned()),
                ),
            }),
        )
    }

    #[test]
    fn only_a_later_reading_supersedes_a_verdict() {
        let preserved =
            PushVerdict::on(PushOrigin::Pushed, Some(PushFidelity::Preserved));
        let unread = PushVerdict::unread(PushOrigin::Pushed);

        assert_eq!(rewritten().superseded_by(unread.clone()), rewritten());
        assert_eq!(rewritten().superseded_by(preserved.clone()), preserved);
        assert_eq!(unread.superseded_by(rewritten()), rewritten());
    }
}
