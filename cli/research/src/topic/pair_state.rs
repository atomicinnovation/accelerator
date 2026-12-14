//! Each pair of a focus area and one of its profiles, and whether it is
//! researched, outstanding or skipped.
//!
//! The planner's `outline::Pair` is keyed on an item's raw question; a
//! `FocusAreaPair` is keyed on the focus area every asking of it shares.

use crate::topic::brief::BriefProfiles;
use crate::topic::finding_order::finding_order;
use crate::topic::focus_area::FindingPlace;
use crate::topic::focus_area::FocusAreaIndex;
use crate::topic::focus_area::FocusAreas;
use crate::topic::member::Member;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PairState {
    Researched,
    Outstanding,
    Skipped,
}

impl PairState {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::Researched => "researched",
            Self::Outstanding => "outstanding",
            Self::Skipped => "skipped",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct FocusAreaPair {
    pub focus_area: FocusAreaIndex,
    pub profile: String,
}

#[derive(Debug, Clone)]
pub struct PairStates<'m> {
    pairs: Vec<PairStanding<'m>>,
}

#[derive(Debug, Clone)]
struct PairStanding<'m> {
    pair: FocusAreaPair,
    state: PairState,
    findings: Vec<&'m Member>,
}

impl<'m> PairStates<'m> {
    #[must_use]
    pub fn of(
        focus_areas: &FocusAreas<'_>,
        findings: &[(&'m Member, FindingPlace)],
        brief: &BriefProfiles,
    ) -> Self {
        let pairs = focus_areas
            .iter()
            .enumerate()
            .flat_map(|(at, area)| {
                area.profiles().iter().map(move |profile| FocusAreaPair {
                    focus_area: FocusAreaIndex(at),
                    profile: profile.clone(),
                })
            })
            .map(|pair| {
                let mut answering: Vec<&'m Member> = findings
                    .iter()
                    .filter(|(finding, place)| answers(finding, *place, &pair))
                    .map(|(finding, _)| *finding)
                    .collect();
                answering.sort_by(|a, b| finding_order(a, b));
                let state = if !answering.is_empty() {
                    PairState::Researched
                } else if brief.lists(&pair.profile) {
                    PairState::Outstanding
                } else {
                    PairState::Skipped
                };
                PairStanding {
                    pair,
                    state,
                    findings: answering,
                }
            })
            .collect();
        Self { pairs }
    }

    #[must_use]
    pub fn state(&self, pair: &FocusAreaPair) -> Option<PairState> {
        self.standing(pair).map(|standing| standing.state)
    }

    #[must_use]
    pub fn findings(&self, pair: &FocusAreaPair) -> &[&'m Member] {
        self.standing(pair)
            .map_or(&[], |standing| standing.findings.as_slice())
    }

    pub fn iter(&self) -> impl Iterator<Item = (&FocusAreaPair, PairState)> {
        self.pairs
            .iter()
            .map(|standing| (&standing.pair, standing.state))
    }

    fn standing(&self, pair: &FocusAreaPair) -> Option<&PairStanding<'m>> {
        self.pairs.iter().find(|standing| standing.pair == *pair)
    }
}

fn answers(
    finding: &Member,
    place: FindingPlace,
    pair: &FocusAreaPair,
) -> bool {
    let in_focus_area = matches!(
        place,
        FindingPlace::InFocusArea { index, .. } if index == pair.focus_area
    );
    in_focus_area
        && finding
            .fields()
            .and_then(|fields| fields.source_profile.as_deref())
            == Some(pair.profile.as_str())
}

#[cfg(test)]
mod tests {
    use super::FocusAreaPair;
    use super::PairState;
    use super::PairStates;
    use crate::topic::brief::BriefProfiles;
    use crate::topic::counts::StoredCount;
    use crate::topic::focus_area::FindingPlace;
    use crate::topic::focus_area::FocusAreaIndex;
    use crate::topic::focus_area::FocusAreas;
    use crate::topic::member::Fields;
    use crate::topic::member::Frontmatter;
    use crate::topic::member::Member;
    use crate::topic::outline::Outline;
    use crate::topic::question::FakeUnicode;

    fn member(path: &str, fields: Fields) -> Member {
        Member {
            path: path.to_owned(),
            frontmatter: Frontmatter::Parsed(Box::new(fields)),
        }
    }

    fn finding(path: &str, question: &str, profile: Option<&str>) -> Member {
        member(
            path,
            Fields {
                kind: Some("finding".to_owned()),
                question: Some(question.to_owned()),
                source_profile: profile.map(str::to_owned),
                ..Fields::default()
            },
        )
    }

    fn in_round(mut finding: Member, round: u32) -> Member {
        if let Frontmatter::Parsed(fields) = &mut finding.frontmatter {
            fields.round = StoredCount::Count(round);
        }
        finding
    }

    fn brief_listing(profiles: &[&str]) -> BriefProfiles {
        BriefProfiles::read(Some(&member(
            "brief.md",
            Fields {
                kind: Some("brief".to_owned()),
                source_profiles: Some(
                    profiles
                        .iter()
                        .map(|&profile| profile.to_owned())
                        .collect(),
                ),
                ..Fields::default()
            },
        )))
    }

    fn placed<'m>(
        areas: &FocusAreas<'_>,
        findings: &'m [Member],
    ) -> Vec<(&'m Member, FindingPlace)> {
        findings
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
            .collect()
    }

    fn pair(focus_area: usize, profile: &str) -> FocusAreaPair {
        FocusAreaPair {
            focus_area: FocusAreaIndex(focus_area),
            profile: profile.to_owned(),
        }
    }

    fn states_of<'m>(
        outline: &str,
        findings: &'m [Member],
        brief: &BriefProfiles,
    ) -> PairStates<'m> {
        let outline = Outline::parse(outline);
        let areas = FocusAreas::of(&outline, &FakeUnicode);
        PairStates::of(&areas, &placed(&areas, findings), brief)
    }

    #[test]
    fn an_answered_pair_is_researched_even_when_the_brief_omits_its_profile() {
        let findings = [finding("findings/01-a-arxiv.md", "A?", Some("arxiv"))];

        let states = states_of(
            "- [ ] A? — profiles: web, arxiv",
            &findings,
            &brief_listing(&["web"]),
        );

        assert_eq!(
            states.state(&pair(0, "arxiv")),
            Some(PairState::Researched)
        );
    }

    #[test]
    fn an_unanswered_pair_whose_profile_the_brief_omits_is_skipped() {
        let states = states_of(
            "- [ ] A? — profiles: web, arxiv",
            &[],
            &brief_listing(&["web"]),
        );

        assert_eq!(states.state(&pair(0, "arxiv")), Some(PairState::Skipped));
    }

    #[test]
    fn an_unanswered_pair_whose_profile_the_brief_lists_is_outstanding() {
        let states = states_of(
            "- [ ] A? — profiles: web, arxiv",
            &[],
            &brief_listing(&["web"]),
        );

        assert_eq!(states.state(&pair(0, "web")), Some(PairState::Outstanding));
    }

    #[test]
    fn a_pair_lists_the_findings_that_answer_it_in_finding_order() {
        let findings = [
            in_round(finding("findings/05-a-web.md", "A?", Some("web")), 2),
            in_round(
                finding("findings/01-a-openalex.md", "A?", Some("openalex")),
                1,
            ),
            in_round(finding("findings/09-a-web.md", "A?", Some("web")), 1),
            in_round(finding("findings/02-b-web.md", "B?", Some("web")), 1),
        ];

        let states = states_of(
            "- [ ] A? — profiles: web, openalex\n- [ ] B?",
            &findings,
            &brief_listing(&["web", "openalex"]),
        );

        let paths: Vec<&str> = states
            .findings(&pair(0, "web"))
            .iter()
            .map(|finding| finding.path.as_str())
            .collect();
        assert_eq!(paths, ["findings/09-a-web.md", "findings/05-a-web.md"]);
    }

    #[test]
    fn a_pair_of_no_focus_area_has_no_state_and_no_findings() {
        let states = states_of("- [ ] A?", &[], &brief_listing(&["web"]));

        assert_eq!(states.state(&pair(0, "arxiv")), None);
        assert_eq!(states.state(&pair(1, "web")), None);
        assert!(states.findings(&pair(1, "web")).is_empty());
    }

    #[test]
    fn a_finding_naming_no_profile_answers_no_pair() {
        let findings = [finding("findings/01-a.md", "A?", None)];

        let states = states_of("- [ ] A?", &findings, &brief_listing(&["web"]));

        assert_eq!(states.state(&pair(0, "web")), Some(PairState::Outstanding));
        assert!(states.findings(&pair(0, "web")).is_empty());
    }

    #[test]
    fn a_finding_naming_a_profile_in_another_letter_case_answers_no_pair() {
        let findings = [finding("findings/01-a-web.md", "A?", Some("Web"))];

        let states = states_of("- [ ] A?", &findings, &brief_listing(&["web"]));

        assert_eq!(states.state(&pair(0, "web")), Some(PairState::Outstanding));
    }

    #[test]
    fn each_focus_area_has_one_pair_per_profile_in_written_order() {
        let states = states_of(
            "## Round 1\n- [ ] A? — profiles: openalex, web\n- [ ] B?\n\
             ## Round 2\n- [ ] A? — profiles: web, arxiv",
            &[],
            &brief_listing(&["web", "openalex"]),
        );

        let pairs: Vec<(FocusAreaPair, PairState)> = states
            .iter()
            .map(|(pair, state)| (pair.clone(), state))
            .collect();

        assert_eq!(
            pairs,
            [
                (pair(0, "openalex"), PairState::Outstanding),
                (pair(0, "web"), PairState::Outstanding),
                (pair(0, "arxiv"), PairState::Skipped),
                (pair(1, "web"), PairState::Outstanding),
            ]
        );
    }

    #[test]
    fn each_state_has_its_name() {
        assert_eq!(
            [
                PairState::Researched,
                PairState::Outstanding,
                PairState::Skipped
            ]
            .map(PairState::name),
            ["researched", "outstanding", "skipped"]
        );
    }
}
