//! The focus areas an `outline.md` asks for, and the profiles each is
//! researched through.

use std::ops::RangeInclusive;

use crate::topic::layout::slug::QuestionSlug;
use crate::topic::layout::stem::Stem;

/// The profile an outline item is researched through when it names none.
pub const DEFAULT_PROFILE: &str = "web";

const ROUND_HEADING: &str = "## Round ";
const SUFFIX_KEYWORD: &str = "profiles:";
const SUFFIX_SEPARATORS: [&str; 3] = ["—", "–", "--"];

/// One focus area researched through one source profile.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Pair {
    pub question: String,
    pub profile: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Outline {
    pub items: Vec<OutlineItem>,
    groups: Vec<RoundGroup>,
    highest_round: Option<u32>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
struct RoundGroup {
    number: Option<u32>,
    heading_line: Option<usize>,
    first_item: usize,
}

/// The items under one `## Round N` heading, or those written before the
/// first heading, which belong to no round.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OutlineRound<'a> {
    pub number: Option<u32>,
    pub items: &'a [OutlineItem],
}

impl Outline {
    /// Every `- [ ]` or `- [x]` checkbox line, ticked or not.
    #[must_use]
    pub fn parse(text: &str) -> Self {
        let mut items = Vec::new();
        let mut groups = vec![RoundGroup {
            number: None,
            heading_line: None,
            first_item: 0,
        }];
        let mut round = None;
        for (index, line) in text.lines().enumerate() {
            if let Some(number) = round_numbered(line) {
                round = Some(number);
                groups.push(RoundGroup {
                    number: round,
                    heading_line: Some(index + 1),
                    first_item: items.len(),
                });
            } else if let Some(item) =
                OutlineItem::parse(index + 1, line, round)
            {
                items.push(item);
            }
        }
        let highest_round =
            groups.iter().filter_map(|group| group.number).max();
        Self {
            items,
            groups,
            highest_round,
        }
    }

    #[must_use]
    pub const fn highest_round(&self) -> Option<u32> {
        self.highest_round
    }

    #[must_use]
    pub fn round_lines(&self) -> Option<RangeInclusive<usize>> {
        let first_item = self.items.first()?.line;
        let last_item = self.items.last()?.line;
        let headings =
            self.groups.iter().filter_map(|group| group.heading_line);
        let first = headings
            .clone()
            .min()
            .map_or(first_item, |heading| heading.min(first_item));
        let last = headings
            .max()
            .map_or(last_item, |heading| heading.max(last_item));
        Some(first..=last)
    }

    /// The leading group, when it holds items, then one group per round
    /// heading in written order, empty or not.
    pub fn rounds(&self) -> impl Iterator<Item = OutlineRound<'_>> {
        let ends = self
            .groups
            .iter()
            .skip(1)
            .map(|group| group.first_item)
            .chain([self.items.len()]);
        self.groups.iter().zip(ends).filter_map(|(group, end)| {
            let items =
                self.items.get(group.first_item..end).unwrap_or_default();
            (group.number.is_some() || !items.is_empty()).then_some(
                OutlineRound {
                    number: group.number,
                    items,
                },
            )
        })
    }
}

fn round_numbered(line: &str) -> Option<u32> {
    line.trim().strip_prefix(ROUND_HEADING)?.trim().parse().ok()
}

/// One focus area: the one-based line it is on, its question, and the
/// profiles it names.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OutlineItem {
    pub line: usize,
    pub question: String,
    suffix: ProfilesSuffix,
    round: Option<u32>,
    ticked: bool,
}

#[derive(Debug, Clone, PartialEq, Eq)]
enum ProfilesSuffix {
    Absent,
    Named(Vec<String>),
    Unseparated,
}

impl OutlineItem {
    fn parse(line: usize, text: &str, round: Option<u32>) -> Option<Self> {
        let rest = text.trim_start().strip_prefix("- [")?;
        let (mark, text) = rest.split_at_checked(1)?;
        let text = text.strip_prefix(']')?;
        if !matches!(mark, " " | "x" | "X") {
            return None;
        }
        let (question, suffix) = split_suffix(text.trim());
        Some(Self {
            line,
            question,
            suffix,
            round,
            ticked: mark != " ",
        })
    }

    #[must_use]
    pub const fn round(&self) -> Option<u32> {
        self.round
    }

    #[must_use]
    pub const fn ticked(&self) -> bool {
        self.ticked
    }

    #[must_use]
    pub fn profiles(&self) -> Vec<&str> {
        match &self.suffix {
            ProfilesSuffix::Named(profiles) => {
                profiles.iter().map(String::as_str).collect()
            }
            ProfilesSuffix::Absent | ProfilesSuffix::Unseparated => {
                vec![DEFAULT_PROFILE]
            }
        }
    }

    /// Whether the item names `profiles:` with no separator before it, so
    /// the suffix is read as part of its question.
    #[must_use]
    pub fn names_profiles_unseparated(&self) -> bool {
        self.suffix == ProfilesSuffix::Unseparated
    }

    #[must_use]
    pub fn pair(&self, profile: &str) -> Pair {
        Pair {
            question: self.question.clone(),
            profile: profile.to_owned(),
        }
    }

    pub(crate) fn stem_at(&self, index: u32, profile: &str) -> Option<Stem> {
        let slug = QuestionSlug::from(self.question.as_str());
        Stem::allocated(index, slug.as_str(), profile)
    }

    pub(crate) fn pair_at(&self, stem: &Stem) -> Option<Pair> {
        self.profiles()
            .into_iter()
            .find(|profile| {
                self.stem_at(stem.index(), profile).as_ref() == Some(stem)
            })
            .map(|profile| self.pair(profile))
    }

    pub(crate) fn pair_ending(&self, stem: &Stem) -> Option<Pair> {
        self.profiles()
            .into_iter()
            .filter(|profile| stem.ends_with_profile(profile))
            .max_by_key(|profile| profile.len())
            .map(|profile| self.pair(profile))
    }
}

fn split_suffix(text: &str) -> (String, ProfilesSuffix) {
    let Some(keyword_at) = text.rfind(SUFFIX_KEYWORD) else {
        return (text.to_owned(), ProfilesSuffix::Absent);
    };
    let before = text[..keyword_at].trim_end();
    let named = text[keyword_at + SUFFIX_KEYWORD.len()..]
        .split(',')
        .map(str::trim)
        .filter(|profile| !profile.is_empty())
        .map(str::to_owned)
        .collect::<Vec<_>>();
    let question = SUFFIX_SEPARATORS
        .iter()
        .find_map(|separator| before.strip_suffix(separator));
    match question {
        Some(question) if !named.is_empty() => {
            (question.trim_end().to_owned(), ProfilesSuffix::Named(named))
        }
        _ => (text.to_owned(), ProfilesSuffix::Unseparated),
    }
}

#[cfg(test)]
mod tests {
    use super::Outline;
    use super::OutlineItem;
    use super::Pair;
    use crate::topic::layout::stem::Stem;

    fn only_item(line: &str) -> Option<OutlineItem> {
        Outline::parse(line).items.into_iter().next()
    }

    #[test]
    fn an_item_without_a_suffix_is_researched_on_the_web(
    ) -> Result<(), &'static str> {
        let item =
            only_item("- [ ] How do heads specialise?").ok_or("an item")?;
        assert_eq!(item.question, "How do heads specialise?");
        assert_eq!(item.profiles(), vec!["web"]);
        assert!(!item.names_profiles_unseparated());
        Ok(())
    }

    #[test]
    fn each_recognised_separator_introduces_the_profiles_suffix(
    ) -> Result<(), &'static str> {
        for separator in ["—", "–", "--"] {
            let line =
                format!("- [x] Why? {separator} profiles: web, openalex");
            let item = only_item(&line).ok_or("an item")?;
            assert_eq!(item.question, "Why?");
            assert_eq!(item.profiles(), vec!["web", "openalex"]);
        }
        Ok(())
    }

    #[test]
    fn an_unseparated_profiles_suffix_stays_in_the_question(
    ) -> Result<(), &'static str> {
        let item = only_item("- [ ] Why? profiles: arxiv").ok_or("an item")?;
        assert_eq!(item.question, "Why? profiles: arxiv");
        assert_eq!(item.profiles(), vec!["web"]);
        assert!(item.names_profiles_unseparated());
        Ok(())
    }

    #[test]
    fn a_line_that_is_not_a_checkbox_is_not_an_item() {
        for line in ["## Round 1", "- plain bullet", "- [y] Why?", ""] {
            assert!(only_item(line).is_none(), "{line:?}");
        }
    }

    #[test]
    fn the_round_lines_run_from_the_first_round_heading_to_the_last_item() {
        let outline = Outline::parse(
            "# Outline\n\nProse.\n## Round 1\n- [x] A?\n\n\
             ## Round 2\n- [ ] B?\n\n## Notes\n\nMore prose.\n",
        );

        assert_eq!(outline.round_lines(), Some(4..=8));
    }

    #[test]
    fn the_round_lines_start_at_a_leading_item() {
        let outline =
            Outline::parse("Prose.\n- [ ] A?\n## Round 1\n- [ ] B?\n");

        assert_eq!(outline.round_lines(), Some(2..=4));
    }

    #[test]
    fn an_outline_with_only_leading_items_has_round_lines() {
        let outline = Outline::parse("Prose.\n- [ ] A?\n- [x] B?\nEnd.\n");

        assert_eq!(outline.round_lines(), Some(2..=3));
    }

    #[test]
    fn leading_items_before_an_empty_round_heading_run_to_that_heading() {
        let outline = Outline::parse("- [ ] A?\n- [ ] B?\n\n## Round 1\n");

        assert_eq!(outline.round_lines(), Some(1..=4));
    }

    #[test]
    fn an_outline_without_items_has_no_round_lines() {
        let outline = Outline::parse("Prose.\n## Round 1\n## Round 2\n");

        assert_eq!(outline.round_lines(), None);
    }

    #[test]
    fn a_trailing_empty_round_heading_is_inside_the_round_lines() {
        let outline =
            Outline::parse("## Round 1\n- [x] A?\n## Round 2\n\nEnd.\n");

        assert_eq!(outline.round_lines(), Some(1..=3));
    }

    #[test]
    fn round_lines_count_a_crlf_line_once() {
        let outline = Outline::parse("Prose.\r\n## Round 1\r\n- [ ] A?\r\n");

        assert_eq!(outline.round_lines(), Some(2..=3));
    }

    #[test]
    fn an_outline_numbers_from_its_highest_round_heading() {
        let outline = Outline::parse(
            "## Round 1\n- [x] A?\n## Round 3\n- [ ] B?\n## Round 2\n",
        );
        assert_eq!(outline.highest_round(), Some(3));
    }

    #[test]
    fn an_outline_without_a_round_heading_has_no_highest_round() {
        for text in ["- [ ] A?", "## Round\n## Round two\n# Round 4", ""] {
            assert_eq!(Outline::parse(text).highest_round(), None, "{text:?}");
        }
    }

    #[test]
    fn items_carry_their_one_based_line_number() {
        let outline = Outline::parse("---\nkind: outline\n---\n- [ ] A?");
        assert_eq!(outline.items[0].line, 4);
    }

    fn round_numbers(outline: &Outline) -> Vec<Option<u32>> {
        outline.rounds().map(|round| round.number).collect()
    }

    fn questions_by_round(outline: &Outline) -> Vec<Vec<&str>> {
        outline
            .rounds()
            .map(|round| {
                round
                    .items
                    .iter()
                    .map(|item| item.question.as_str())
                    .collect()
            })
            .collect()
    }

    #[test]
    fn an_item_is_ticked_by_x_in_either_case() {
        let outline = Outline::parse("- [x] A?\n- [X] B?\n- [ ] C?");

        let ticked: Vec<bool> =
            outline.items.iter().map(OutlineItem::ticked).collect();

        assert_eq!(ticked, [true, true, false]);
    }

    #[test]
    fn an_item_belongs_to_the_round_heading_above_it() {
        let outline =
            Outline::parse("## Round 1\n- [ ] A?\n\n## Round 2\n- [ ] B?");

        let rounds: Vec<Option<u32>> =
            outline.items.iter().map(OutlineItem::round).collect();

        assert_eq!(rounds, [Some(1), Some(2)]);
        assert_eq!(questions_by_round(&outline), [["A?"], ["B?"]]);
    }

    #[test]
    fn items_before_any_round_heading_belong_to_no_round() {
        let outline = Outline::parse(
            "# Outline\n- [ ] A?\n- [ ] B?\n## Round 1\n- [ ] C?",
        );

        assert_eq!(outline.items[0].round(), None);
        assert_eq!(outline.items[1].round(), None);
        assert_eq!(round_numbers(&outline), [None, Some(1)]);
        assert_eq!(
            questions_by_round(&outline),
            [vec!["A?", "B?"], vec!["C?"]]
        );
    }

    #[test]
    fn no_leading_group_appears_when_no_item_precedes_the_first_heading() {
        let outline = Outline::parse("# Outline\nProse.\n## Round 1\n- [ ] A?");

        assert_eq!(round_numbers(&outline), [Some(1)]);
    }

    #[test]
    fn each_round_heading_starts_a_group_in_written_order() {
        let outline = Outline::parse(
            "## Round 2\n- [ ] A?\n## Round 1\n## Round 2\n- [ ] B?",
        );

        assert_eq!(round_numbers(&outline), [Some(2), Some(1), Some(2)]);
        assert_eq!(
            questions_by_round(&outline),
            [vec!["A?"], Vec::new(), vec!["B?"]]
        );
    }

    #[test]
    fn a_heading_that_names_no_number_starts_no_group() {
        let outline = Outline::parse(
            "## Round 1\n- [ ] A?\n## Round two\n- [ ] B?\n## Round\n- [ ] C?",
        );

        assert_eq!(round_numbers(&outline), [Some(1)]);
        assert_eq!(questions_by_round(&outline), [["A?", "B?", "C?"]]);
    }

    #[test]
    fn a_checkbox_under_a_later_heading_joins_the_last_round() {
        let outline =
            Outline::parse("## Round 1\n- [ ] A?\n## Notes\n- [ ] Follow up?");

        assert_eq!(outline.items[1].round(), Some(1));
        assert_eq!(questions_by_round(&outline), [["A?", "Follow up?"]]);
    }

    #[test]
    fn an_outline_without_headings_or_items_has_no_rounds() {
        assert_eq!(round_numbers(&Outline::parse("# Outline\nProse.")), []);
    }

    fn stem(text: &str) -> Option<Stem> {
        Stem::parse(text)
    }

    fn pair(question: &str, profile: &str) -> Pair {
        Pair {
            question: question.to_owned(),
            profile: profile.to_owned(),
        }
    }

    #[test]
    fn an_item_allocates_its_stem_from_its_slug_and_profile(
    ) -> Result<(), &'static str> {
        let item =
            only_item("- [ ] How do heads specialise? — profiles: openalex")
                .ok_or("an item")?;
        assert_eq!(
            item.stem_at(3, "openalex"),
            stem("03-how-do-heads-specialise-openalex")
        );
        assert_eq!(item.stem_at(3, "Web"), None);
        Ok(())
    }

    #[test]
    fn an_item_names_the_pair_whose_stem_it_rebuilds(
    ) -> Result<(), &'static str> {
        let item =
            only_item("- [ ] A? — profiles: web, openalex").ok_or("an item")?;
        let at = stem("07-a-openalex").ok_or("a stem")?;
        assert_eq!(item.pair_at(&at), Some(pair("A?", "openalex")));
        Ok(())
    }

    #[test]
    fn an_item_names_no_pair_for_a_stem_under_a_profile_it_lacks(
    ) -> Result<(), &'static str> {
        let item =
            only_item("- [ ] A? — profiles: web, openalex").ok_or("an item")?;
        let at = stem("07-a-arxiv").ok_or("a stem")?;
        assert_eq!(item.pair_at(&at), None);
        Ok(())
    }

    #[test]
    fn an_item_asks_a_pair_only_under_a_profile_it_names(
    ) -> Result<(), &'static str> {
        let at = stem("02-a-b-web").ok_or("a stem")?;
        let asking = only_item("- [ ] A b?").ok_or("an item")?;
        assert_eq!(asking.pair_at(&at), Some(pair("A b?", "web")));
        let not_asking =
            only_item("- [ ] A? — profiles: web").ok_or("an item")?;
        assert_eq!(not_asking.pair_at(&at), None);
        Ok(())
    }

    #[test]
    fn an_item_names_the_pair_whose_profile_ends_a_stem_its_slug_no_longer_rebuilds(
    ) -> Result<(), &'static str> {
        let item = only_item("- [ ] \u{FF21}? — profiles: web, openalex")
            .ok_or("an item")?;
        let at = stem("01-a-openalex").ok_or("a stem")?;
        assert_eq!(item.pair_at(&at), None);
        assert_eq!(item.pair_ending(&at), Some(pair("\u{FF21}?", "openalex")));
        let elsewhere = stem("01-a-arxiv").ok_or("a stem")?;
        assert_eq!(item.pair_ending(&elsewhere), None);
        Ok(())
    }

    #[test]
    fn an_item_names_the_longest_profile_ending_a_stem_after_its_slug(
    ) -> Result<(), &'static str> {
        let item = only_item("- [ ] \u{FF21}? — profiles: web, deep-web")
            .ok_or("an item")?;
        let ending =
            |text: &str| stem(text).and_then(|at| item.pair_ending(&at));
        assert_eq!(
            ending("01-a-deep-web"),
            Some(pair("\u{FF21}?", "deep-web"))
        );
        assert_eq!(ending("01-a-web"), Some(pair("\u{FF21}?", "web")));
        assert_eq!(ending("01-deep-web"), Some(pair("\u{FF21}?", "web")));
        Ok(())
    }
}
