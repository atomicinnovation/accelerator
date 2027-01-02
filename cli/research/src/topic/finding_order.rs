//! The order a set's findings are read in: by round, then by path.

use std::cmp::Ordering;

use crate::topic::counts::StoredCount;
use crate::topic::member::Member;

#[must_use]
pub fn finding_order(a: &Member, b: &Member) -> Ordering {
    RoundRank::of(a)
        .cmp(&RoundRank::of(b))
        .then_with(|| a.path.cmp(&b.path))
}

#[derive(PartialEq, Eq, PartialOrd, Ord)]
enum RoundRank {
    Read(u32),
    Unread,
}

impl RoundRank {
    fn of(finding: &Member) -> Self {
        match finding.fields().map(|fields| &fields.round) {
            Some(StoredCount::Count(round)) => Self::Read(*round),
            Some(StoredCount::Missing | StoredCount::Unreadable(_)) | None => {
                Self::Unread
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::finding_order;
    use crate::topic::counts::StoredCount;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;

    fn finding(path: &str, round: StoredCount) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some("finding".to_owned()),
                round,
                ..Fields::default()
            })),
        }
    }

    fn ordered(mut findings: Vec<Member>) -> Vec<String> {
        findings.sort_by(finding_order);
        findings.into_iter().map(|finding| finding.path).collect()
    }

    #[test]
    fn findings_read_by_round_then_path() {
        let findings = vec![
            finding("findings/01-a-web.md", StoredCount::Count(2)),
            finding("findings/03-c-web.md", StoredCount::Count(1)),
            finding("findings/02-b-web.md", StoredCount::Count(1)),
            finding("findings/00-z-web.md", StoredCount::Count(10)),
        ];

        assert_eq!(
            ordered(findings),
            [
                "findings/02-b-web.md",
                "findings/03-c-web.md",
                "findings/01-a-web.md",
                "findings/00-z-web.md",
            ]
        );
    }

    #[test]
    fn a_finding_without_a_readable_round_reads_last() {
        let findings = vec![
            finding("findings/01-a-web.md", StoredCount::Missing),
            Member {
                path: "findings/00-malformed.md".to_owned(),
                frontmatter: Frontmatter::Malformed,
            },
            finding(
                "findings/02-b-web.md",
                StoredCount::Unreadable("two".to_owned()),
            ),
            finding("findings/09-c-web.md", StoredCount::Count(3)),
        ];

        assert_eq!(
            ordered(findings),
            [
                "findings/09-c-web.md",
                "findings/00-malformed.md",
                "findings/01-a-web.md",
                "findings/02-b-web.md",
            ]
        );
    }
}
