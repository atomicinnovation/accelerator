//! The counts a set's files give, and whether its manifest and synthesis
//! agree with them.

use crate::topic::frontmatter_key::FINDING_COUNT;
use crate::topic::frontmatter_key::REPORT_COUNT;
use crate::topic::frontmatter_key::ROUNDS_COVERED;
use crate::topic::frontmatter_key::ROUND_COUNT;
use crate::topic::layout::entry::is_finding_entry;
use crate::topic::layout::entry::is_report_entry;
use crate::topic::layout::MANIFEST;
use crate::topic::layout::SYNTHESIS;
use crate::topic::stored::StoredValue;
use crate::topic::stored::StructureKind;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CountedFindings {
    names: Vec<String>,
    round_count: u32,
}

impl CountedFindings {
    /// # Errors
    ///
    /// Returns the first error `round_of` returns, which ends the count.
    pub fn of<E>(
        entries: &[&str],
        mut round_of: impl FnMut(&str) -> Result<Option<u32>, E>,
    ) -> Result<Self, E> {
        let mut names = Vec::new();
        let mut round_count = 0;
        for name in entries.iter().filter(|name| is_finding_entry(name)) {
            if let Some(round) = round_of(name)? {
                round_count = round_count.max(round);
            }
            names.push((*name).to_owned());
        }
        Ok(Self { names, round_count })
    }

    #[must_use]
    pub fn names(&self) -> &[String] {
        &self.names
    }

    #[must_use]
    pub const fn round_count(&self) -> u32 {
        self.round_count
    }

    #[must_use]
    pub fn finding_count(&self) -> u32 {
        count_of(self.names.len())
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CountedReports {
    names: Vec<String>,
}

impl CountedReports {
    #[must_use]
    pub fn of(entries: &[&str]) -> Self {
        let names = entries
            .iter()
            .filter(|name| is_report_entry(name))
            .map(|name| (*name).to_owned())
            .collect();
        Self { names }
    }

    #[must_use]
    pub fn names(&self) -> &[String] {
        &self.names
    }

    #[must_use]
    pub fn report_count(&self) -> u32 {
        count_of(self.names.len())
    }
}

fn count_of(len: usize) -> u32 {
    u32::try_from(len).unwrap_or(u32::MAX)
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub enum StoredCount {
    Count(u32),
    #[default]
    Missing,
    Unreadable(String),
}

impl StoredCount {
    #[must_use]
    pub fn read(value: &StoredValue) -> Self {
        match value {
            StoredValue::Absent | StoredValue::Null => Self::Missing,
            StoredValue::Integer(number) => u32::try_from(*number).map_or_else(
                |_| Self::Unreadable(number.to_string()),
                Self::Count,
            ),
            StoredValue::Text(text) => whole_number(text)
                .map_or_else(|| Self::Unreadable(text.clone()), Self::Count),
            StoredValue::Scalar(text) => Self::Unreadable(text.clone()),
            StoredValue::TextList(_) => {
                Self::Unreadable(StructureKind::List.name().to_owned())
            }
            StoredValue::Structure(kind) => {
                Self::Unreadable(kind.name().to_owned())
            }
        }
    }

    #[must_use]
    pub const fn or_zero(&self) -> u32 {
        match self {
            Self::Count(count) => *count,
            Self::Missing | Self::Unreadable(_) => 0,
        }
    }
}

fn whole_number(text: &str) -> Option<u32> {
    if text.is_empty() || !text.bytes().all(|byte| byte.is_ascii_digit()) {
        return None;
    }
    text.parse().ok()
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StoredCounts {
    pub round_count: StoredCount,
    pub finding_count: StoredCount,
    pub report_count: StoredCount,
    pub rounds_covered: StoredCount,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FreshnessCount {
    RoundCount,
    FindingCount,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CountField {
    Manifest(FreshnessCount),
    ReportCount,
    RoundsCovered,
}

impl CountField {
    #[must_use]
    pub const fn key(self) -> &'static str {
        match self {
            Self::Manifest(FreshnessCount::RoundCount) => ROUND_COUNT,
            Self::Manifest(FreshnessCount::FindingCount) => FINDING_COUNT,
            Self::ReportCount => REPORT_COUNT,
            Self::RoundsCovered => ROUNDS_COVERED,
        }
    }

    #[must_use]
    pub const fn document(self) -> &'static str {
        match self {
            Self::Manifest(_) | Self::ReportCount => MANIFEST,
            Self::RoundsCovered => SYNTHESIS,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Mismatch {
    Missing {
        count: FreshnessCount,
    },
    Unreadable {
        field: CountField,
        raw: String,
    },
    Disagrees {
        count: FreshnessCount,
        stored: u32,
        derived: u32,
    },
    UncoveredRound {
        derived: u32,
        covered: u32,
    },
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Freshness {
    pub mismatches: Vec<Mismatch>,
}

impl Freshness {
    #[must_use]
    pub fn assess(stored: &StoredCounts, findings: &CountedFindings) -> Self {
        let mismatches = [
            compare(
                FreshnessCount::RoundCount,
                &stored.round_count,
                findings.round_count(),
            ),
            compare(
                FreshnessCount::FindingCount,
                &stored.finding_count,
                findings.finding_count(),
            ),
            uncovered(&stored.rounds_covered, findings.round_count()),
        ]
        .into_iter()
        .flatten()
        .collect();
        Self { mismatches }
    }

    #[must_use]
    pub const fn is_fresh(&self) -> bool {
        self.mismatches.is_empty()
    }
}

fn compare(
    count: FreshnessCount,
    stored: &StoredCount,
    derived: u32,
) -> Option<Mismatch> {
    match stored {
        StoredCount::Count(value) if *value == derived => None,
        StoredCount::Count(value) => Some(Mismatch::Disagrees {
            count,
            stored: *value,
            derived,
        }),
        StoredCount::Missing => Some(Mismatch::Missing { count }),
        StoredCount::Unreadable(raw) => Some(Mismatch::Unreadable {
            field: CountField::Manifest(count),
            raw: raw.clone(),
        }),
    }
}

fn uncovered(rounds_covered: &StoredCount, derived: u32) -> Option<Mismatch> {
    let covered = match rounds_covered {
        StoredCount::Count(covered) => *covered,
        StoredCount::Missing => 0,
        StoredCount::Unreadable(raw) => {
            return Some(Mismatch::Unreadable {
                field: CountField::RoundsCovered,
                raw: raw.clone(),
            });
        }
    };
    (derived > covered).then_some(Mismatch::UncoveredRound { derived, covered })
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CountsReading {
    pub stored: StoredCounts,
    pub findings: CountedFindings,
    pub reports: CountedReports,
}

/// A stored `report_count` that disagrees with the reports on disk: worth
/// telling the user, but never a reason to call the set stale, since a
/// report is not evidence a synthesis draws on.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ReportCountDrift {
    Disagrees { stored: u32, derived: u32 },
    Unreadable(String),
}

impl CountsReading {
    #[must_use]
    pub fn freshness(&self) -> Freshness {
        Freshness::assess(&self.stored, &self.findings)
    }

    #[must_use]
    pub fn report_count_drift(&self) -> Option<ReportCountDrift> {
        let derived = self.reports.report_count();
        match &self.stored.report_count {
            StoredCount::Count(stored) if *stored != derived => {
                Some(ReportCountDrift::Disagrees {
                    stored: *stored,
                    derived,
                })
            }
            StoredCount::Unreadable(raw) => {
                Some(ReportCountDrift::Unreadable(raw.clone()))
            }
            StoredCount::Count(_) | StoredCount::Missing => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::convert::Infallible;

    use super::CountField;
    use super::CountedFindings;
    use super::CountedReports;
    use super::CountsReading;
    use super::Freshness;
    use super::FreshnessCount;
    use super::Mismatch;
    use super::ReportCountDrift;
    use super::StoredCount;
    use super::StoredCounts;
    use crate::topic::stored::StoredValue;
    use crate::topic::stored::StructureKind;

    fn text(text: &str) -> StoredValue {
        StoredValue::Text(text.to_owned())
    }

    #[test]
    fn a_whole_number_is_a_count() {
        assert_eq!(
            StoredCount::read(&StoredValue::Integer(0)),
            StoredCount::Count(0)
        );
        assert_eq!(
            StoredCount::read(&StoredValue::Integer(i64::from(u32::MAX))),
            StoredCount::Count(u32::MAX)
        );
    }

    #[test]
    fn a_quoted_whole_number_is_a_count() {
        assert_eq!(StoredCount::read(&text("3")), StoredCount::Count(3));
        assert_eq!(StoredCount::read(&text("0")), StoredCount::Count(0));
    }

    #[test]
    fn a_number_outside_a_count_is_unreadable() {
        let beyond = i64::from(u32::MAX) + 1;
        assert_eq!(
            StoredCount::read(&StoredValue::Integer(-1)),
            StoredCount::Unreadable("-1".to_owned())
        );
        assert_eq!(
            StoredCount::read(&StoredValue::Integer(beyond)),
            StoredCount::Unreadable(beyond.to_string())
        );
        assert_eq!(
            StoredCount::read(&text(&beyond.to_string())),
            StoredCount::Unreadable(beyond.to_string())
        );
    }

    #[test]
    fn text_that_is_not_a_whole_number_is_unreadable() {
        for written in [" 2", "", "two", "-1", "+2"] {
            assert_eq!(
                StoredCount::read(&text(written)),
                StoredCount::Unreadable(written.to_owned()),
                "{written:?}"
            );
        }
    }

    #[test]
    fn an_absent_or_null_count_is_missing() {
        assert_eq!(
            StoredCount::read(&StoredValue::Absent),
            StoredCount::Missing
        );
        assert_eq!(StoredCount::read(&StoredValue::Null), StoredCount::Missing);
        assert_eq!(StoredCount::default(), StoredCount::Missing);
    }

    #[test]
    fn a_scalar_or_structure_count_is_unreadable_naming_it() {
        for (value, named) in [
            (StoredValue::Scalar("true".to_owned()), "true"),
            (StoredValue::Scalar("3.0".to_owned()), "3.0"),
            (StoredValue::TextList(vec!["1".to_owned()]), "a list"),
            (StoredValue::Structure(StructureKind::List), "a list"),
            (StoredValue::Structure(StructureKind::Mapping), "a mapping"),
        ] {
            assert_eq!(
                StoredCount::read(&value),
                StoredCount::Unreadable(named.to_owned()),
                "{value:?}"
            );
        }
    }

    #[test]
    fn a_missing_or_unreadable_count_reads_as_zero() {
        assert_eq!(StoredCount::Count(4).or_zero(), 4);
        assert_eq!(StoredCount::Missing.or_zero(), 0);
        assert_eq!(StoredCount::Unreadable("x".to_owned()).or_zero(), 0);
    }

    #[test]
    fn the_report_count_is_named_by_its_manifest_field() {
        assert_eq!(CountField::ReportCount.document(), "manifest.md");
        assert_eq!(CountField::ReportCount.key(), "report_count");
    }

    fn findings(rounds: &[(&str, Option<u32>)]) -> CountedFindings {
        let names: Vec<&str> = rounds.iter().map(|(name, _)| *name).collect();
        let round_of = |name: &str| -> Result<Option<u32>, Infallible> {
            Ok(rounds
                .iter()
                .find(|(entry, _)| *entry == name)
                .and_then(|(_, round)| *round))
        };
        match CountedFindings::of(&names, round_of) {
            Ok(counted) => counted,
            Err(never) => match never {},
        }
    }

    fn two_rounds_of_two_findings() -> CountedFindings {
        findings(&[("01-a-web.md", Some(1)), ("02-b-web.md", Some(2))])
    }

    fn stored(
        round_count: StoredCount,
        finding_count: StoredCount,
        rounds_covered: StoredCount,
    ) -> StoredCounts {
        StoredCounts {
            round_count,
            finding_count,
            report_count: StoredCount::Missing,
            rounds_covered,
        }
    }

    fn agreeing() -> StoredCounts {
        stored(
            StoredCount::Count(2),
            StoredCount::Count(2),
            StoredCount::Count(2),
        )
    }

    #[test]
    fn the_count_rule_counts_visible_numbered_markdown_findings() {
        let counted = findings(&[
            ("01-a-web.md", Some(1)),
            ("02-b-web.md", Some(2)),
            (".03-c-web.md.invalid", Some(3)),
            ("01-a-web.levels", Some(4)),
            ("notes.md", Some(5)),
        ]);

        assert_eq!(counted.names(), ["01-a-web.md", "02-b-web.md"]);
        assert_eq!(counted.round_count(), 2);
        assert_eq!(counted.finding_count(), 2);
    }

    #[test]
    fn only_a_counted_finding_s_round_is_read() {
        let asked = RefCell::new(Vec::new());
        let entries = [
            "01-a-web.md",
            ".03-c-web.md.invalid",
            "01-a-web.levels",
            "notes.md",
            "02-b-web.md",
        ];

        let counted = CountedFindings::of(&entries, |name| {
            asked.borrow_mut().push(name.to_owned());
            Ok::<_, Infallible>(Some(1))
        });

        assert!(counted.is_ok());
        assert_eq!(asked.into_inner(), ["01-a-web.md", "02-b-web.md"]);
    }

    #[test]
    fn an_upper_case_extension_is_not_counted() {
        let counted = findings(&[("07-a-web.MD", Some(1))]);

        assert_eq!(counted.finding_count(), 0);
        assert_eq!(counted.round_count(), 0);
    }

    #[test]
    fn a_finding_without_a_round_counts_but_reaches_no_round() {
        let counted =
            findings(&[("01-a-web.md", Some(1)), ("02-b-web.md", None)]);

        assert_eq!(counted.finding_count(), 2);
        assert_eq!(counted.round_count(), 1);
    }

    #[test]
    fn a_failed_round_read_propagates() {
        let counted =
            CountedFindings::of(&["01-a-web.md"], |_| Err("unreadable"));

        assert_eq!(counted, Err("unreadable"));
    }

    #[test]
    fn a_set_without_findings_reaches_round_zero() {
        let counted = findings(&[]);

        assert_eq!(counted.round_count(), 0);
        assert_eq!(counted.finding_count(), 0);
    }

    #[test]
    fn the_counted_reports_are_the_visible_markdown_reports() {
        let counted =
            CountedReports::of(&["a.md", "b-2.md", ".c.md", "notes.txt"]);

        assert_eq!(counted.names(), ["a.md", "b-2.md"]);
        assert_eq!(counted.report_count(), 2);
        assert_eq!(CountedReports::of(&[]).report_count(), 0);
    }

    #[test]
    fn a_set_whose_counts_agree_is_fresh() {
        let freshness =
            Freshness::assess(&agreeing(), &two_rounds_of_two_findings());

        assert!(freshness.is_fresh(), "{freshness:?}");
    }

    #[test]
    fn each_disagreement_is_its_own_mismatch() {
        let stale = stored(
            StoredCount::Count(3),
            StoredCount::Count(9),
            StoredCount::Count(1),
        );

        let freshness =
            Freshness::assess(&stale, &two_rounds_of_two_findings());

        assert_eq!(
            freshness.mismatches,
            [
                Mismatch::Disagrees {
                    count: FreshnessCount::RoundCount,
                    stored: 3,
                    derived: 2,
                },
                Mismatch::Disagrees {
                    count: FreshnessCount::FindingCount,
                    stored: 9,
                    derived: 2,
                },
                Mismatch::UncoveredRound {
                    derived: 2,
                    covered: 1,
                },
            ]
        );
    }

    #[test]
    fn an_unreadable_stored_count_is_a_mismatch() {
        let stale = stored(
            StoredCount::Unreadable("2".to_owned()),
            StoredCount::Missing,
            StoredCount::Count(2),
        );

        let freshness =
            Freshness::assess(&stale, &two_rounds_of_two_findings());

        assert_eq!(
            freshness.mismatches,
            [
                Mismatch::Unreadable {
                    field: CountField::Manifest(FreshnessCount::RoundCount),
                    raw: "2".to_owned(),
                },
                Mismatch::Missing {
                    count: FreshnessCount::FindingCount,
                },
            ]
        );
    }

    #[test]
    fn an_unreadable_rounds_covered_is_a_mismatch() {
        let stale = stored(
            StoredCount::Count(2),
            StoredCount::Count(2),
            StoredCount::Unreadable("two".to_owned()),
        );

        let freshness =
            Freshness::assess(&stale, &two_rounds_of_two_findings());

        assert_eq!(
            freshness.mismatches,
            [Mismatch::Unreadable {
                field: CountField::RoundsCovered,
                raw: "two".to_owned(),
            }]
        );
    }

    #[test]
    fn a_missing_rounds_covered_covers_round_zero() {
        let unsynthesised = stored(
            StoredCount::Count(2),
            StoredCount::Count(2),
            StoredCount::Missing,
        );

        let freshness =
            Freshness::assess(&unsynthesised, &two_rounds_of_two_findings());
        let empty = Freshness::assess(
            &stored(
                StoredCount::Count(0),
                StoredCount::Count(0),
                StoredCount::Missing,
            ),
            &findings(&[]),
        );

        assert_eq!(
            freshness.mismatches,
            [Mismatch::UncoveredRound {
                derived: 2,
                covered: 0,
            }]
        );
        assert!(empty.is_fresh(), "{empty:?}");
    }

    #[test]
    fn a_synthesis_covering_the_highest_round_is_fresh() {
        let ahead = stored(
            StoredCount::Count(2),
            StoredCount::Count(2),
            StoredCount::Count(3),
        );

        let equal =
            Freshness::assess(&agreeing(), &two_rounds_of_two_findings());
        let beyond = Freshness::assess(&ahead, &two_rounds_of_two_findings());

        assert!(equal.is_fresh(), "{equal:?}");
        assert!(beyond.is_fresh(), "{beyond:?}");
    }

    fn reading_with_report_count(report_count: StoredCount) -> CountsReading {
        CountsReading {
            stored: StoredCounts {
                report_count,
                ..agreeing()
            },
            findings: two_rounds_of_two_findings(),
            reports: CountedReports::of(&["a.md"]),
        }
    }

    #[test]
    fn a_disagreeing_report_count_drifts_but_stays_fresh() {
        let reading = reading_with_report_count(StoredCount::Count(3));

        assert_eq!(
            reading.report_count_drift(),
            Some(ReportCountDrift::Disagrees {
                stored: 3,
                derived: 1
            })
        );
        assert!(reading.freshness().is_fresh());
    }

    #[test]
    fn an_unreadable_report_count_drifts() {
        let reading =
            reading_with_report_count(StoredCount::Unreadable("x".into()));

        assert_eq!(
            reading.report_count_drift(),
            Some(ReportCountDrift::Unreadable("x".into()))
        );
    }

    #[test]
    fn an_agreeing_or_missing_report_count_does_not_drift() {
        for report_count in [StoredCount::Count(1), StoredCount::Missing] {
            assert_eq!(
                reading_with_report_count(report_count).report_count_drift(),
                None
            );
        }
    }
}
