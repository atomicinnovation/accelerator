//! The focus areas an outline asks for, one per question however often it
//! is asked, and where a finding belongs among them.

use crate::topic::outline::Outline;
use crate::topic::outline::OutlineItem;
use crate::topic::question::NormalisedQuestion;
use crate::topic::question::UnicodeText;

/// A focus area's place among those of one outline, valid only beside
/// the focus areas it was taken from.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct FocusAreaIndex(pub usize);

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FocusArea {
    question: String,
    normalised: NormalisedQuestion,
    rounds: Vec<u32>,
    profiles: Vec<String>,
}

impl FocusArea {
    fn first_asked_by(
        item: &OutlineItem,
        normalised: NormalisedQuestion,
    ) -> Self {
        Self {
            question: item.question.clone(),
            normalised,
            rounds: Vec::new(),
            profiles: Vec::new(),
        }
    }

    fn asked_by(&mut self, item: &OutlineItem) {
        if let Some(round) = item.round() {
            if let Err(at) = self.rounds.binary_search(&round) {
                self.rounds.insert(at, round);
            }
        }
        for profile in item.profiles() {
            if !self.assigns(profile) {
                self.profiles.push(profile.to_owned());
            }
        }
    }

    /// The question as its first item writes it.
    #[must_use]
    pub fn question(&self) -> &str {
        &self.question
    }

    #[must_use]
    pub fn rounds(&self) -> &[u32] {
        &self.rounds
    }

    #[must_use]
    pub fn profiles(&self) -> &[String] {
        &self.profiles
    }

    #[must_use]
    pub fn assigns(&self, profile: &str) -> bool {
        self.profiles.iter().any(|assigned| assigned == profile)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FindingPlace {
    InFocusArea {
        index: FocusAreaIndex,
        unassigned_profile: bool,
    },
    Unmatched,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlacedItem<'a> {
    pub item: &'a OutlineItem,
    pub focus_area: FocusAreaIndex,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlacedRound<'a> {
    pub number: Option<u32>,
    pub items: Vec<PlacedItem<'a>>,
}

#[derive(Debug, Clone)]
pub struct FocusAreas<'a> {
    areas: Vec<FocusArea>,
    rounds: Vec<PlacedRound<'a>>,
}

impl<'a> FocusAreas<'a> {
    #[must_use]
    pub fn of(outline: &'a Outline, unicode: &dyn UnicodeText) -> Self {
        let mut areas = Vec::new();
        let rounds = outline
            .rounds()
            .map(|round| PlacedRound {
                number: round.number,
                items: round
                    .items
                    .iter()
                    .map(|item| PlacedItem {
                        item,
                        focus_area: asked(&mut areas, item, unicode),
                    })
                    .collect(),
            })
            .collect();
        Self { areas, rounds }
    }

    pub fn rounds(&self) -> impl Iterator<Item = PlacedRound<'a>> + '_ {
        self.rounds.iter().cloned()
    }

    #[must_use]
    pub fn place(
        &self,
        question: Option<&str>,
        source_profile: Option<&str>,
        unicode: &dyn UnicodeText,
    ) -> FindingPlace {
        let Some(question) = question else {
            return FindingPlace::Unmatched;
        };
        let normalised = NormalisedQuestion::of(question, unicode);
        self.find(&normalised).map_or(
            FindingPlace::Unmatched,
            |(index, area)| FindingPlace::InFocusArea {
                index,
                unassigned_profile: !source_profile
                    .is_some_and(|profile| area.assigns(profile)),
            },
        )
    }

    pub fn iter(&self) -> impl Iterator<Item = &FocusArea> {
        self.areas.iter()
    }

    fn find(
        &self,
        normalised: &NormalisedQuestion,
    ) -> Option<(FocusAreaIndex, &FocusArea)> {
        let index = find_in(&self.areas, normalised)?;
        Some((index, self.areas.get(index.0)?))
    }
}

fn asked(
    areas: &mut Vec<FocusArea>,
    item: &OutlineItem,
    unicode: &dyn UnicodeText,
) -> FocusAreaIndex {
    let normalised = NormalisedQuestion::of(&item.question, unicode);
    let index = find_in(areas, &normalised).unwrap_or_else(|| {
        areas.push(FocusArea::first_asked_by(item, normalised));
        FocusAreaIndex(areas.len() - 1)
    });
    if let Some(area) = areas.get_mut(index.0) {
        area.asked_by(item);
    }
    index
}

fn find_in(
    areas: &[FocusArea],
    normalised: &NormalisedQuestion,
) -> Option<FocusAreaIndex> {
    areas
        .iter()
        .position(|area| area.normalised == *normalised)
        .map(FocusAreaIndex)
}

#[cfg(test)]
mod tests {
    use super::FindingPlace;
    use super::FocusArea;
    use super::FocusAreaIndex;
    use super::FocusAreas;
    use crate::topic::outline::Outline;
    use crate::topic::question::question_comparisons;
    use crate::topic::question::FakeUnicode;
    use crate::topic::question::QUESTION_COMPARISON_ROWS;

    fn focus_areas(outline: &Outline) -> FocusAreas<'_> {
        FocusAreas::of(outline, &FakeUnicode)
    }

    fn questions(areas: &FocusAreas<'_>) -> Vec<String> {
        areas
            .iter()
            .map(|area| area.question().to_owned())
            .collect()
    }

    type AskedIn<'a> = (&'a str, usize);

    fn rounds_of<'a>(areas: &'a FocusAreas<'_>) -> Vec<&'a [u32]> {
        areas.iter().map(FocusArea::rounds).collect()
    }

    fn profiles_of<'a>(areas: &'a FocusAreas<'_>) -> Vec<&'a [String]> {
        areas.iter().map(FocusArea::profiles).collect()
    }

    fn in_focus_area(index: usize, unassigned_profile: bool) -> FindingPlace {
        FindingPlace::InFocusArea {
            index: FocusAreaIndex(index),
            unassigned_profile,
        }
    }

    #[test]
    fn items_asking_one_question_form_one_focus_area() {
        let outline = Outline::parse(
            "## Round 3\n- [ ] How do agents plan?\n\
             ## Round 1\n- [ ]  How do  agents plan？",
        );

        let areas = focus_areas(&outline);

        assert_eq!(questions(&areas), ["How do agents plan?"]);
        assert_eq!(rounds_of(&areas), [[1, 3]]);
    }

    #[test]
    fn a_focus_area_asked_twice_in_one_round_lists_that_round_once() {
        let outline = Outline::parse("## Round 2\n- [ ] A?\n- [x] A?");

        let areas = focus_areas(&outline);

        assert_eq!(rounds_of(&areas), [[2]]);
    }

    #[test]
    fn focus_areas_are_in_order_of_first_appearance() {
        let outline = Outline::parse(
            "## Round 1\n- [ ] B?\n- [ ] A?\n## Round 2\n- [ ] B?",
        );

        assert_eq!(questions(&focus_areas(&outline)), ["B?", "A?"]);
    }

    #[test]
    fn a_focus_area_lists_its_profiles_in_order_of_first_appearance() {
        let outline = Outline::parse(
            "## Round 1\n- [ ] A? — profiles: openalex, web\n\
             ## Round 2\n- [ ] A? — profiles: web, arxiv",
        );

        let areas = focus_areas(&outline);

        assert_eq!(profiles_of(&areas), [["openalex", "web", "arxiv"]]);
    }

    #[test]
    fn a_focus_area_asks_the_web_when_its_items_name_no_profile() {
        let outline = Outline::parse("- [ ] A?");

        let areas = focus_areas(&outline);

        assert_eq!(profiles_of(&areas), [["web"]]);
    }

    #[test]
    fn a_focus_area_asked_only_before_any_heading_has_no_rounds() {
        let outline = Outline::parse("- [ ] A?\n## Round 1\n- [ ] B?");

        let areas = focus_areas(&outline);

        assert_eq!(rounds_of(&areas), [&[][..], &[1][..]]);
    }

    #[test]
    fn every_outline_item_is_yielded_with_its_focus_area() {
        let outline = Outline::parse(
            "- [ ] A?\n## Round 1\n- [ ] B?\n## Round 2\n## Round 3\n\
             - [ ] A?\n- [ ] C?",
        );
        let areas = focus_areas(&outline);

        let rounds: Vec<(Option<u32>, Vec<AskedIn>)> = areas
            .rounds()
            .map(|round| {
                let items = round
                    .items
                    .iter()
                    .map(|placed| {
                        (placed.item.question.as_str(), placed.focus_area.0)
                    })
                    .collect();
                (round.number, items)
            })
            .collect();

        assert_eq!(
            rounds,
            [
                (None, vec![("A?", 0)]),
                (Some(1), vec![("B?", 1)]),
                (Some(2), Vec::new()),
                (Some(3), vec![("A?", 0), ("C?", 2)]),
            ]
        );
    }

    #[test]
    fn a_finding_belongs_to_the_focus_area_its_question_equals_after_folding() {
        let outline = Outline::parse("- [ ] A?\n- [ ] B?");
        let areas = focus_areas(&outline);

        let place = areas.place(Some("  B\u{FF1F}"), Some("web"), &FakeUnicode);

        assert_eq!(place, in_focus_area(1, false));
    }

    #[test]
    fn a_finding_whose_question_no_item_asks_is_unmatched() {
        let outline = Outline::parse("- [ ] A?");
        let areas = focus_areas(&outline);

        let place = areas.place(Some("b?"), Some("web"), &FakeUnicode);

        assert_eq!(place, FindingPlace::Unmatched);
    }

    #[test]
    fn a_finding_asking_no_question_is_unmatched() {
        let outline = Outline::parse("- [ ] A?");
        let areas = focus_areas(&outline);

        assert_eq!(
            areas.place(None, Some("web"), &FakeUnicode),
            FindingPlace::Unmatched
        );
    }

    #[test]
    fn a_finding_naming_a_profile_its_focus_area_does_not_assign_is_unassigned()
    {
        let outline = Outline::parse("- [ ] A? — profiles: web, arxiv");
        let areas = focus_areas(&outline);

        for profile in ["openalex", "Web"] {
            assert_eq!(
                areas.place(Some("A?"), Some(profile), &FakeUnicode),
                in_focus_area(0, true),
                "{profile:?}"
            );
        }
        assert_eq!(
            areas.place(Some("A?"), Some("arxiv"), &FakeUnicode),
            in_focus_area(0, false)
        );
    }

    #[test]
    fn a_finding_naming_no_profile_belongs_and_is_unassigned() {
        let outline = Outline::parse("- [ ] A?");
        let areas = focus_areas(&outline);

        assert_eq!(
            areas.place(Some("A?"), None, &FakeUnicode),
            in_focus_area(0, true)
        );
    }

    #[test]
    fn a_focus_area_assigns_exactly_the_profiles_its_items_name() {
        let outline = Outline::parse("- [ ] A? — profiles: web, arxiv");
        let areas = focus_areas(&outline);

        let assigns = |profile| areas.iter().any(|area| area.assigns(profile));

        assert!(assigns("web"));
        assert!(assigns("arxiv"));
        assert!(!assigns("Web"));
        assert!(!assigns("openalex"));
    }

    #[test]
    fn a_focus_area_places_findings_as_the_comparison_table_says(
    ) -> Result<(), String> {
        let comparisons = question_comparisons()?;
        assert_eq!(
            comparisons.len(),
            QUESTION_COMPARISON_ROWS,
            "the table lost or gained rows"
        );
        for comparison in comparisons {
            let outline =
                Outline::parse(&format!("- [ ] {}", comparison.first));
            let areas = focus_areas(&outline);

            let place = areas.place(
                Some(&comparison.second),
                Some("web"),
                &FakeUnicode,
            );

            let expected = if comparison.equal {
                in_focus_area(0, false)
            } else {
                FindingPlace::Unmatched
            };
            assert_eq!(
                place, expected,
                "{:?} against {:?}",
                comparison.first, comparison.second
            );
        }
        Ok(())
    }
}
