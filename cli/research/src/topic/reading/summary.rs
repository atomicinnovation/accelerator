//! The counts an outline's summary gives.

use std::collections::BTreeSet;

use crate::topic::outline::Outline;
use crate::topic::pair_state::PairState;
use crate::topic::pair_state::PairStates;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OutlineSummary {
    pub round_count: usize,
    pub item_count: usize,
    pub pair_count: usize,
    pub researched_pair_count: usize,
}

impl OutlineSummary {
    #[must_use]
    pub fn of(outline: &Outline, pair_states: &PairStates<'_>) -> Self {
        let round_numbers: BTreeSet<u32> =
            outline.rounds().filter_map(|round| round.number).collect();
        Self {
            round_count: round_numbers.len(),
            item_count: outline.items.len(),
            pair_count: pair_states.iter().count(),
            researched_pair_count: pair_states
                .iter()
                .filter(|(_, state)| *state == PairState::Researched)
                .count(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::OutlineSummary;
    use crate::topic::brief::BriefProfiles;
    use crate::topic::focus_area::FindingPlace;
    use crate::topic::focus_area::FocusAreas;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;
    use crate::topic::outline::Outline;
    use crate::topic::pair_state::PairStates;
    use crate::topic::question::FakeUnicode;

    fn finding(question: &str, profile: &str) -> Member {
        Member {
            path: "findings/01-a-web.md".to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(Fields {
                kind: Some("finding".to_owned()),
                question: Some(question.to_owned()),
                source_profile: Some(profile.to_owned()),
                ..Fields::default()
            })),
        }
    }

    fn summary_of(text: &str, findings: &[Member]) -> OutlineSummary {
        let outline = Outline::parse(text);
        let areas = FocusAreas::of(&outline, &FakeUnicode);
        let placed: Vec<(&Member, FindingPlace)> = findings
            .iter()
            .map(|finding| {
                let fields = finding.fields();
                let place = areas.place(
                    fields.and_then(|fields| fields.question.as_deref()),
                    fields.and_then(|fields| fields.source_profile.as_deref()),
                    &FakeUnicode,
                );
                (finding, place)
            })
            .collect();
        let brief = BriefProfiles::read(None);
        OutlineSummary::of(&outline, &PairStates::of(&areas, &placed, &brief))
    }

    #[test]
    fn the_summary_counts_a_pair_asked_in_two_rounds_once() {
        let summary = summary_of(
            "## Round 1\n- [x] A? — profiles: web, openalex\n\
             ## Round 2\n- [ ] A? — profiles: web\n",
            &[finding("A?", "web")],
        );

        assert_eq!(summary.pair_count, 2);
        assert_eq!(summary.researched_pair_count, 1);
    }

    #[test]
    fn the_summary_counts_distinct_round_numbers_and_every_item() {
        let summary = summary_of(
            "- [ ] Lead?\n## Round 1\n- [ ] A?\n- [ ] B?\n\
             ## Round 1\n- [ ] C?\n## Round 3\n",
            &[],
        );

        assert_eq!(summary.round_count, 2);
        assert_eq!(summary.item_count, 4);
    }
}
