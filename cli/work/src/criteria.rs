//! The acceptance criteria of a work item: how one is named, and the changes
//! a request makes to their boxes.

use std::collections::BTreeMap;
use std::ops::Range;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BoxState {
    Ticked,
    Unticked,
}

impl BoxState {
    const fn mark(self) -> &'static str {
        match self {
            Self::Ticked => "x",
            Self::Unticked => " ",
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TickBox {
    pub state: BoxState,
    pub state_offset: usize,
}

/// `span` covers whole lines and leaves out the blank lines that follow.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Criterion {
    pub text: String,
    pub tick_box: Option<TickBox>,
    pub span: Range<usize>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CriteriaSection {
    pub span: Range<usize>,
    pub criteria: Vec<Criterion>,
}

impl CriteriaSection {
    #[must_use]
    pub fn numbered(&self) -> Vec<NumberedCriterion> {
        self.criteria
            .iter()
            .enumerate()
            .map(|(index, criterion)| NumberedCriterion {
                number: index + 1,
                text: normalised(&criterion.text),
                state: criterion.tick_box.map(|tick_box| tick_box.state),
            })
            .collect()
    }
}

/// Each run of spaces, tabs and line breaks read as one space, and none at
/// either end. A non-breaking space is part of the text.
fn normalised(text: &str) -> String {
    text.split([' ', '\t', '\r', '\n'])
        .filter(|word| !word.is_empty())
        .collect::<Vec<_>>()
        .join(" ")
}

pub trait CriteriaReader {
    /// `None` when the document has no Acceptance Criteria section.
    fn read(&self, document: &str) -> Option<CriteriaSection>;
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CriterionReference {
    Number(usize),
    Matching(String),
    Previewed {
        number: usize,
        text: String,
        state: Option<BoxState>,
    },
}

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CriteriaRequest {
    pub ticks: Vec<CriterionReference>,
    pub unticks: Vec<CriterionReference>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ItemRole {
    Source,
    FollowUp,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct NumberedCriterion {
    pub number: usize,
    pub text: String,
    pub state: Option<BoxState>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CriteriaRefusal {
    SectionMissing {
        item: ItemRole,
    },
    NotFound {
        reference: CriterionReference,
    },
    Ambiguous {
        matching: String,
        candidates: Vec<NumberedCriterion>,
    },
    Changed {
        previewed: NumberedCriterion,
        now: Option<NumberedCriterion>,
    },
    Conflict {
        criterion: NumberedCriterion,
    },
    NoBox {
        criterion: NumberedCriterion,
    },
    Misplaced {
        item: ItemRole,
        criterion: Option<NumberedCriterion>,
    },
}

impl CriteriaRefusal {
    const fn rank(&self) -> usize {
        match self {
            Self::SectionMissing { .. } => 0,
            Self::NotFound { .. } => 1,
            Self::Ambiguous { .. } => 2,
            Self::Changed { .. } => 3,
            Self::Conflict { .. } => 4,
            Self::NoBox { .. } => 5,
            Self::Misplaced { .. } => 6,
        }
    }
}

/// Ticks and unticks the criteria `request` names, changing nothing else.
///
/// # Errors
///
/// The [`CriteriaRefusal`] that ranks first, in the order of its variants,
/// among those the request gives rise to.
pub fn change_criteria(
    document: &str,
    request: &CriteriaRequest,
    reader: &dyn CriteriaReader,
) -> Result<String, CriteriaRefusal> {
    let section =
        reader
            .read(document)
            .ok_or(CriteriaRefusal::SectionMissing {
                item: ItemRole::Source,
            })?;
    let marks = marks(&section.numbered(), request)?;

    let mut changed = document.to_owned();
    let mut expected = section;
    for (index, state) in marks {
        if let Some(tick_box) = &mut expected.criteria[index].tick_box {
            if tick_box.state != state {
                tick_box.state = state;
                let at = tick_box.state_offset;
                changed.replace_range(at..=at, state.mark());
            }
        }
    }
    read_back(&changed, &expected, reader)?;
    Ok(changed)
}

/// The state each named criterion is to have, by its index.
fn marks(
    criteria: &[NumberedCriterion],
    request: &CriteriaRequest,
) -> Result<BTreeMap<usize, BoxState>, CriteriaRefusal> {
    let named = request
        .ticks
        .iter()
        .map(|reference| (reference, BoxState::Ticked))
        .chain(
            request
                .unticks
                .iter()
                .map(|reference| (reference, BoxState::Unticked)),
        );
    let mut marks = BTreeMap::new();
    let mut refusals = Vec::new();
    for (reference, state) in named {
        match resolve(criteria, reference) {
            Ok(index) => {
                let criterion = &criteria[index];
                if marks.insert(index, state).is_some_and(|by| by != state) {
                    refusals.push(CriteriaRefusal::Conflict {
                        criterion: criterion.clone(),
                    });
                }
                if criterion.state.is_none() {
                    refusals.push(CriteriaRefusal::NoBox {
                        criterion: criterion.clone(),
                    });
                }
            }
            Err(refusal) => refusals.push(refusal),
        }
    }
    refusals
        .into_iter()
        .min_by_key(CriteriaRefusal::rank)
        .map_or(Ok(marks), Err)
}

/// The index of the one criterion `reference` names.
fn resolve(
    criteria: &[NumberedCriterion],
    reference: &CriterionReference,
) -> Result<usize, CriteriaRefusal> {
    match reference {
        CriterionReference::Number(number) => number
            .checked_sub(1)
            .filter(|index| *index < criteria.len())
            .ok_or_else(|| CriteriaRefusal::NotFound {
                reference: reference.clone(),
            }),
        CriterionReference::Matching(part) => {
            let part = normalised(part);
            let candidates = indices_where(criteria, |criterion| {
                criterion.text.contains(&part)
            });
            match candidates.as_slice() {
                [] => Err(CriteriaRefusal::NotFound {
                    reference: reference.clone(),
                }),
                [index] => Ok(*index),
                several => Err(CriteriaRefusal::Ambiguous {
                    matching: part,
                    candidates: several
                        .iter()
                        .map(|index| criteria[*index].clone())
                        .collect(),
                }),
            }
        }
        CriterionReference::Previewed {
            number,
            text,
            state,
        } => resolve_previewed(
            criteria,
            NumberedCriterion {
                number: *number,
                text: normalised(text),
                state: *state,
            },
        ),
    }
}

fn resolve_previewed(
    criteria: &[NumberedCriterion],
    previewed: NumberedCriterion,
) -> Result<usize, CriteriaRefusal> {
    let with_text =
        indices_where(criteria, |criterion| criterion.text == previewed.text);
    let at_number = previewed.number.checked_sub(1);
    let meant = match with_text.as_slice() {
        [index] => Some(*index),
        several => several
            .iter()
            .copied()
            .find(|index| Some(*index) == at_number),
    };
    match meant {
        Some(index) if criteria[index].state == previewed.state => Ok(index),
        _ => Err(CriteriaRefusal::Changed {
            now: meant
                .or(at_number)
                .and_then(|index| criteria.get(index))
                .cloned(),
            previewed,
        }),
    }
}

fn indices_where(
    criteria: &[NumberedCriterion],
    is_meant: impl Fn(&NumberedCriterion) -> bool,
) -> Vec<usize> {
    criteria
        .iter()
        .enumerate()
        .filter(|(_, criterion)| is_meant(criterion))
        .map(|(index, _)| index)
        .collect()
}

fn read_back(
    changed: &str,
    expected: &CriteriaSection,
    reader: &dyn CriteriaReader,
) -> Result<(), CriteriaRefusal> {
    let misplaced = |criterion| CriteriaRefusal::Misplaced {
        item: ItemRole::Source,
        criterion,
    };
    let found = reader.read(changed).ok_or_else(|| misplaced(None))?;
    let differs = (0..expected.criteria.len()).find(|&index| {
        found.criteria.get(index) != expected.criteria.get(index)
    });
    if let Some(index) = differs {
        return Err(misplaced(expected.numbered().into_iter().nth(index)));
    }
    if found == *expected {
        Ok(())
    } else {
        Err(misplaced(None))
    }
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;

    use super::*;

    const DOCUMENT: &str = "\
Intro
- [ ] Searches by title
- [x] Lists the\n  matching items
- Has no box
- [ ] Searches by author
Outro
";

    /// Reads each line starting `- ` as a criterion, with the indented lines
    /// that follow it.
    struct LineReader;

    impl CriteriaReader for LineReader {
        fn read(&self, document: &str) -> Option<CriteriaSection> {
            if document.is_empty() {
                return None;
            }
            let mut criteria: Vec<Criterion> = Vec::new();
            let mut start = 0;
            for line in document.split_inclusive('\n') {
                let end = start + line.len();
                if let Some(item) = line.strip_prefix("- ") {
                    criteria.push(criterion(item, start, end));
                } else if line.starts_with("  ") {
                    if let Some(last) = criteria.last_mut() {
                        last.text.push_str(line);
                        last.span.end = end;
                    }
                }
                start = end;
            }
            Some(CriteriaSection {
                span: 0..document.len(),
                criteria,
            })
        }
    }

    fn criterion(item: &str, start: usize, end: usize) -> Criterion {
        let state = match item.get(..3) {
            Some("[ ]") => Some(BoxState::Unticked),
            Some("[x]" | "[X]") => Some(BoxState::Ticked),
            _ => None,
        };
        Criterion {
            text: state.map_or(item, |_| &item[3..]).to_owned(),
            tick_box: state.map(|state| TickBox {
                state,
                state_offset: start + 3,
            }),
            span: start..end,
        }
    }

    /// Reads the document faithfully once, then as `misread` changes it.
    struct MisreadsTheChange<F> {
        misread: F,
        has_read: RefCell<bool>,
    }

    impl<F: Fn(CriteriaSection) -> Option<CriteriaSection>> CriteriaReader
        for MisreadsTheChange<F>
    {
        fn read(&self, document: &str) -> Option<CriteriaSection> {
            let section = LineReader.read(document)?;
            if self.has_read.replace(true) {
                (self.misread)(section)
            } else {
                Some(section)
            }
        }
    }

    fn number(number: usize) -> CriterionReference {
        CriterionReference::Number(number)
    }

    fn matching(text: &str) -> CriterionReference {
        CriterionReference::Matching(text.to_owned())
    }

    fn previewed(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> CriterionReference {
        CriterionReference::Previewed {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn numbered(
        number: usize,
        text: &str,
        state: Option<BoxState>,
    ) -> NumberedCriterion {
        NumberedCriterion {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn tick(
        document: &str,
        ticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change(document, ticks, Vec::new())
    }

    fn untick(
        document: &str,
        unticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change(document, Vec::new(), unticks)
    }

    fn change(
        document: &str,
        ticks: Vec<CriterionReference>,
        unticks: Vec<CriterionReference>,
    ) -> Result<String, CriteriaRefusal> {
        change_criteria(
            document,
            &CriteriaRequest { ticks, unticks },
            &LineReader,
        )
    }

    fn with_first_ticked() -> String {
        DOCUMENT.replace("[ ] Searches by title", "[x] Searches by title")
    }

    #[test]
    fn criteria_are_numbered_from_one_with_their_white_space_folded() {
        let section = LineReader.read(DOCUMENT);

        assert_eq!(
            section.map(|section| section.numbered()),
            Some(vec![
                numbered(1, "Searches by title", Some(BoxState::Unticked)),
                numbered(2, "Lists the matching items", Some(BoxState::Ticked)),
                numbered(3, "Has no box", None),
                numbered(4, "Searches by author", Some(BoxState::Unticked)),
            ])
        );
    }

    #[test]
    fn a_non_breaking_space_is_not_folded() {
        let document = "- [ ] a\u{a0} \tb\n";

        assert_eq!(
            LineReader.read(document).map(|section| section.numbered()),
            Some(vec![numbered(1, "a\u{a0} b", Some(BoxState::Unticked))])
        );
        assert!(matches!(
            tick(document, vec![matching("a b")]),
            Err(CriteriaRefusal::NotFound { .. })
        ));
    }

    #[test]
    fn each_way_of_naming_ticks_the_criterion_it_names() {
        for reference in [
            number(1),
            matching("by title"),
            previewed(1, "Searches by title", Some(BoxState::Unticked)),
        ] {
            assert_eq!(
                tick(DOCUMENT, vec![reference.clone()]),
                Ok(with_first_ticked()),
                "{reference:?}"
            );
        }
    }

    #[test]
    fn unticking_clears_the_box() {
        assert_eq!(
            untick(DOCUMENT, vec![number(2)]),
            Ok(DOCUMENT.replace("[x]", "[ ]"))
        );
    }

    #[test]
    fn a_part_that_spans_a_wrapped_line_matches() {
        for part in ["the matching", "the\n  matching", "the \t matching"] {
            assert_eq!(
                untick(DOCUMENT, vec![matching(part)]),
                Ok(DOCUMENT.replace("[x]", "[ ]")),
                "{part:?}"
            );
        }
    }

    #[test]
    fn a_part_that_matches_nothing_is_not_found() {
        for part in ["Exports", "searches by title"] {
            assert_eq!(
                tick(DOCUMENT, vec![matching(part)]),
                Err(CriteriaRefusal::NotFound {
                    reference: matching(part)
                })
            );
        }
    }

    #[test]
    fn a_part_that_matches_several_lists_them_with_their_numbers() {
        assert_eq!(
            tick(DOCUMENT, vec![matching("Searches by")]),
            Err(CriteriaRefusal::Ambiguous {
                matching: "Searches by".to_owned(),
                candidates: vec![
                    numbered(1, "Searches by title", Some(BoxState::Unticked)),
                    numbered(4, "Searches by author", Some(BoxState::Unticked)),
                ],
            })
        );
    }

    #[test]
    fn a_number_outside_the_criteria_is_not_found() {
        for outside in [0, 5] {
            assert_eq!(
                tick(DOCUMENT, vec![number(outside)]),
                Err(CriteriaRefusal::NotFound {
                    reference: number(outside)
                })
            );
        }
    }

    #[test]
    fn a_previewed_criterion_is_followed_to_its_new_number() {
        let grown = DOCUMENT.replace("Intro\n", "Intro\n- [ ] Added above\n");

        assert_eq!(
            tick(
                &grown,
                vec![previewed(
                    1,
                    "Searches by title",
                    Some(BoxState::Unticked)
                )]
            ),
            Ok(grown.replace("[ ] Searches by title", "[x] Searches by title"))
        );
    }

    #[test]
    fn a_previewed_text_is_compared_with_its_white_space_folded() {
        assert_eq!(
            untick(
                DOCUMENT,
                vec![previewed(
                    2,
                    "Lists  the\nmatching items ",
                    Some(BoxState::Ticked)
                )]
            ),
            Ok(DOCUMENT.replace("[x]", "[ ]"))
        );
    }

    #[test]
    fn of_two_equal_texts_the_one_at_the_previewed_number_is_meant() {
        let twins = "- [ ] Same\n- [ ] Same\n- [ ] Other\n";
        let same =
            |number| vec![previewed(number, "Same", Some(BoxState::Unticked))];

        assert_eq!(
            tick(twins, same(2)),
            Ok("- [ ] Same\n- [x] Same\n- [ ] Other\n".to_owned())
        );
        assert_eq!(
            tick(twins, same(3)),
            Err(CriteriaRefusal::Changed {
                previewed: numbered(3, "Same", Some(BoxState::Unticked)),
                now: Some(numbered(3, "Other", Some(BoxState::Unticked))),
            })
        );
    }

    #[test]
    fn a_previewed_text_that_is_gone_shows_what_the_number_holds_now() {
        for (at, now) in [(3, Some(numbered(3, "Has no box", None))), (9, None)]
        {
            assert_eq!(
                tick(
                    DOCUMENT,
                    vec![previewed(at, "Reworded", Some(BoxState::Unticked))]
                ),
                Err(CriteriaRefusal::Changed {
                    previewed: numbered(
                        at,
                        "Reworded",
                        Some(BoxState::Unticked)
                    ),
                    now,
                })
            );
        }
    }

    #[test]
    fn a_previewed_part_of_a_text_is_not_that_text() {
        assert!(matches!(
            tick(
                DOCUMENT,
                vec![previewed(1, "Searches", Some(BoxState::Unticked))]
            ),
            Err(CriteriaRefusal::Changed { .. })
        ));
    }

    #[test]
    fn a_box_that_differs_from_the_preview_shows_that_criterion_now() {
        for (at, state) in [(1, Some(BoxState::Ticked)), (4, None)] {
            assert_eq!(
                tick(DOCUMENT, vec![previewed(at, "Searches by title", state)]),
                Err(CriteriaRefusal::Changed {
                    previewed: numbered(at, "Searches by title", state),
                    now: Some(numbered(
                        1,
                        "Searches by title",
                        Some(BoxState::Unticked)
                    )),
                })
            );
        }
    }

    #[test]
    fn ticking_and_unticking_one_criterion_conflicts() {
        assert_eq!(
            change(DOCUMENT, vec![number(1)], vec![matching("title")]),
            Err(CriteriaRefusal::Conflict {
                criterion: numbered(
                    1,
                    "Searches by title",
                    Some(BoxState::Unticked)
                )
            })
        );
    }

    #[test]
    fn a_criterion_without_a_box_is_neither_ticked_nor_unticked() {
        let refusal = Err(CriteriaRefusal::NoBox {
            criterion: numbered(3, "Has no box", None),
        });

        assert_eq!(tick(DOCUMENT, vec![number(1), number(3)]), refusal);
        assert_eq!(untick(DOCUMENT, vec![number(3)]), refusal);
    }

    #[test]
    fn a_box_already_in_the_wanted_state_is_left_alone() {
        let capital = DOCUMENT.replace("[x]", "[X]");

        assert_eq!(tick(&capital, vec![number(2)]), Ok(capital.clone()));
        assert_eq!(untick(DOCUMENT, vec![number(1)]), Ok(DOCUMENT.to_owned()));
        assert_eq!(
            tick(DOCUMENT, vec![number(1), number(2)]),
            Ok(with_first_ticked())
        );
    }

    #[test]
    fn naming_a_criterion_twice_is_naming_it_once() {
        assert_eq!(
            tick(DOCUMENT, vec![number(1), matching("title"), number(1)]),
            Ok(with_first_ticked())
        );
    }

    #[test]
    fn references_are_read_against_the_document_before_any_edit() {
        assert_eq!(
            change(
                DOCUMENT,
                vec![
                    number(1),
                    previewed(
                        4,
                        "Searches by author",
                        Some(BoxState::Unticked)
                    )
                ],
                vec![previewed(
                    2,
                    "Lists the matching items",
                    Some(BoxState::Ticked)
                )]
            ),
            Ok(DOCUMENT
                .replace("[x]", "[-]")
                .replace("[ ]", "[x]")
                .replace("[-]", "[ ]"))
        );
    }

    #[test]
    fn a_document_without_the_section_is_refused() {
        assert_eq!(
            tick("", vec![number(1)]),
            Err(CriteriaRefusal::SectionMissing {
                item: ItemRole::Source
            })
        );
    }

    #[test]
    fn the_refusal_that_ranks_first_is_given_whatever_the_request_order() {
        let gone = || previewed(1, "Gone", None);
        let ambiguous = || matching("Searches");

        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous(), number(9)]),
            Err(CriteriaRefusal::NotFound { .. })
        ));
        assert!(matches!(
            tick(DOCUMENT, vec![number(3), gone(), ambiguous()]),
            Err(CriteriaRefusal::Ambiguous { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3), gone()], vec![number(3)]),
            Err(CriteriaRefusal::Changed { .. })
        ));
        assert!(matches!(
            change(DOCUMENT, vec![number(3)], vec![number(3)]),
            Err(CriteriaRefusal::Conflict { .. })
        ));
    }

    fn misreading(
        misread: impl Fn(CriteriaSection) -> Option<CriteriaSection>,
    ) -> Result<String, CriteriaRefusal> {
        change_criteria(
            DOCUMENT,
            &CriteriaRequest {
                ticks: vec![number(1)],
                unticks: Vec::new(),
            },
            &MisreadsTheChange {
                misread,
                has_read: RefCell::new(false),
            },
        )
    }

    fn misplaced(
        criterion: Option<NumberedCriterion>,
    ) -> Result<String, CriteriaRefusal> {
        Err(CriteriaRefusal::Misplaced {
            item: ItemRole::Source,
            criterion,
        })
    }

    #[test]
    fn a_criterion_that_does_not_read_back_as_expected_is_misplaced() {
        let second =
            || numbered(2, "Lists the matching items", Some(BoxState::Ticked));
        let misreadings: [fn(&mut Criterion); 3] = [
            |criterion| criterion.text.push_str("and more"),
            |criterion| criterion.tick_box = None,
            |criterion| criterion.span.end += 1,
        ];

        for (case, misread) in misreadings.into_iter().enumerate() {
            assert_eq!(
                misreading(|mut section| {
                    misread(&mut section.criteria[1]);
                    Some(section)
                }),
                misplaced(Some(second())),
                "misreading {case}"
            );
        }
    }

    #[test]
    fn a_criterion_lost_from_the_read_back_is_misplaced() {
        assert_eq!(
            misreading(|mut section| {
                section.criteria.pop();
                Some(section)
            }),
            misplaced(Some(numbered(
                4,
                "Searches by author",
                Some(BoxState::Unticked)
            )))
        );
    }

    #[test]
    fn a_section_that_does_not_read_back_as_expected_is_misplaced() {
        assert_eq!(misreading(|_| None), misplaced(None));
        assert_eq!(
            misreading(|mut section| {
                section.span.end -= 1;
                Some(section)
            }),
            misplaced(None)
        );
        assert_eq!(
            misreading(|mut section| {
                section.criteria.push(section.criteria[2].clone());
                Some(section)
            }),
            misplaced(None)
        );
    }
}
