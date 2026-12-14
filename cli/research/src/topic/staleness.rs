//! Whether the synthesis or a report is stale against a trusted manifest,
//! and why.

use crate::topic::counts::StoredCount;
use crate::topic::lifecycle::Manifest;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StaleCause {
    BehindRounds {
        rounds_covered: u32,
        manifest_round_count: u32,
    },
    WrittenBeforeReopening,
}

impl StaleCause {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::BehindRounds { .. } => "behind-rounds",
            Self::WrittenBeforeReopening => "written-before-reopening",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Staleness {
    pub causes: Vec<StaleCause>,
}

impl Staleness {
    #[must_use]
    pub fn of_synthesis(
        manifest: &Manifest,
        rounds_covered: &StoredCount,
    ) -> Self {
        let causes = [
            behind_rounds(manifest, rounds_covered),
            manifest
                .reopened
                .then_some(StaleCause::WrittenBeforeReopening),
        ]
        .into_iter()
        .flatten()
        .collect();
        Self { causes }
    }

    #[must_use]
    pub fn of_report(
        manifest: &Manifest,
        rounds_covered: &StoredCount,
    ) -> Self {
        let causes = behind_rounds(manifest, rounds_covered)
            .into_iter()
            .collect();
        Self { causes }
    }

    #[must_use]
    pub const fn is_stale(&self) -> bool {
        !self.causes.is_empty()
    }
}

fn behind_rounds(
    manifest: &Manifest,
    rounds_covered: &StoredCount,
) -> Option<StaleCause> {
    let rounds_covered = rounds_covered.or_zero();
    (rounds_covered < manifest.round_count).then_some(
        StaleCause::BehindRounds {
            rounds_covered,
            manifest_round_count: manifest.round_count,
        },
    )
}

#[cfg(test)]
mod tests {
    use super::StaleCause;
    use super::Staleness;
    use crate::topic::counts::StoredCount;
    use crate::topic::lifecycle::Manifest;
    use crate::topic::lifecycle::SetStatus;

    fn manifest(round_count: u32, reopened: bool) -> Manifest {
        Manifest {
            status: if reopened {
                SetStatus::Researching
            } else {
                SetStatus::Synthesised
            },
            reopened,
            round_count,
            primary: Some("synthesis.md".to_owned()),
            title: None,
        }
    }

    const fn behind(
        rounds_covered: u32,
        manifest_round_count: u32,
    ) -> StaleCause {
        StaleCause::BehindRounds {
            rounds_covered,
            manifest_round_count,
        }
    }

    #[test]
    fn a_synthesis_covering_fewer_rounds_than_the_manifest_is_behind() {
        let staleness = Staleness::of_synthesis(
            &manifest(3, false),
            &StoredCount::Count(2),
        );

        assert_eq!(staleness.causes, [behind(2, 3)]);
        assert!(staleness.is_stale());
    }

    #[test]
    fn a_synthesis_of_a_reopened_set_was_written_before_reopening() {
        let staleness =
            Staleness::of_synthesis(&manifest(2, true), &StoredCount::Count(2));

        assert_eq!(staleness.causes, [StaleCause::WrittenBeforeReopening]);
        assert!(staleness.is_stale());
    }

    #[test]
    fn a_synthesis_both_behind_and_reopened_carries_both_causes_behind_first() {
        let staleness =
            Staleness::of_synthesis(&manifest(3, true), &StoredCount::Count(1));

        assert_eq!(
            staleness.causes,
            [behind(1, 3), StaleCause::WrittenBeforeReopening]
        );
    }

    #[test]
    fn a_report_is_stale_only_for_rounds() {
        let reopened =
            Staleness::of_report(&manifest(2, true), &StoredCount::Count(2));
        let behind_and_reopened =
            Staleness::of_report(&manifest(3, true), &StoredCount::Count(2));

        assert!(!reopened.is_stale(), "{reopened:?}");
        assert_eq!(behind_and_reopened.causes, [behind(2, 3)]);
    }

    #[test]
    fn a_missing_or_unreadable_rounds_covered_covers_no_round() {
        for rounds_covered in [
            StoredCount::Missing,
            StoredCount::Unreadable("two".to_owned()),
        ] {
            let synthesis =
                Staleness::of_synthesis(&manifest(2, false), &rounds_covered);
            let report =
                Staleness::of_report(&manifest(2, false), &rounds_covered);

            assert_eq!(synthesis.causes, [behind(0, 2)], "{rounds_covered:?}");
            assert_eq!(report.causes, [behind(0, 2)], "{rounds_covered:?}");
        }
    }

    #[test]
    fn a_document_covering_every_round_of_an_unopened_set_is_fresh() {
        let covered = StoredCount::Count(2);

        let synthesis = Staleness::of_synthesis(&manifest(2, false), &covered);
        let report = Staleness::of_report(&manifest(2, false), &covered);

        assert!(!synthesis.is_stale(), "{synthesis:?}");
        assert!(synthesis.causes.is_empty());
        assert!(!report.is_stale(), "{report:?}");
    }

    #[test]
    fn a_document_covering_more_rounds_than_the_manifest_is_fresh() {
        let ahead = StoredCount::Count(4);

        let synthesis = Staleness::of_synthesis(&manifest(2, false), &ahead);
        let report = Staleness::of_report(&manifest(2, false), &ahead);

        assert!(!synthesis.is_stale(), "{synthesis:?}");
        assert!(!report.is_stale(), "{report:?}");
    }

    #[test]
    fn each_cause_has_its_name() {
        assert_eq!(behind(1, 2).name(), "behind-rounds");
        assert_eq!(
            StaleCause::WrittenBeforeReopening.name(),
            "written-before-reopening"
        );
    }
}
