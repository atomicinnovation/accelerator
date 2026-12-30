//! Adapter/binary wiring for `work criteria`, which lists a work item's
//! acceptance criteria as JSON, and what a refused change of criteria
//! reports.

use std::path::Path;

use serde_json::json;
use work::criteria::BoxState;
use work::criteria::CriteriaReader as _;
use work::criteria::CriteriaRefusal;
use work::criteria::CriterionReference;
use work::criteria::HeldCriterion;
use work::criteria::ItemRole;
use work::criteria::NumberedCriterion;
use work_adapters::criteria::MarkdownCriteria;

use crate::exit_codes;
use crate::refusal::Refusal;

/// The criteria of the item at `path`, as a JSON array with one criterion to
/// a line.
///
/// # Errors
///
/// A [`Refusal`] when the file cannot be read, its frontmatter never closes,
/// or it has no Acceptance Criteria section.
pub fn list(path: &Path) -> Result<String, Refusal> {
    let content = std::fs::read_to_string(path).map_err(|error| {
        failed(&format!("could not read {}: {error}", path.display()))
    })?;
    document::split(&content).map_err(|_| {
        failed(&format!(
            "YAML frontmatter opened but not closed in {}. Add a '---' line \
             after the last frontmatter key.",
            path.display()
        ))
    })?;
    let section = MarkdownCriteria
        .read(&content)
        .ok_or_else(|| section_missing(path))?;
    Ok(as_json(&section.numbered()))
}

fn failed(cause: &str) -> Refusal {
    Refusal {
        message: format!("Error: {cause}"),
        code: exit_codes::ERROR,
    }
}

fn section_missing(item: &Path) -> Refusal {
    failed(&format!(
        "E_CRITERIA_SECTION_MISSING: {} has no `## Acceptance Criteria` \
         section. Add the section to that item.",
        item.display()
    ))
}

fn as_json(criteria: &[NumberedCriterion]) -> String {
    if criteria.is_empty() {
        return "[]".to_owned();
    }
    let entries: Vec<String> = criteria
        .iter()
        .map(|criterion| {
            let entry = json!({
                "box": criterion.state.map(box_name),
                "number": criterion.number,
                "text": criterion.text,
            });
            format!("  {entry}")
        })
        .collect();
    format!("[\n{}\n]", entries.join(",\n"))
}

const fn box_name(state: BoxState) -> &'static str {
    match state {
        BoxState::Ticked => "ticked",
        BoxState::Unticked => "unticked",
    }
}

/// A refused change of criteria, as `work update` reports it. `follow_up` is
/// the other item of a change that has one.
pub fn criteria_refusal(
    refusal: &CriteriaRefusal,
    source: &Path,
    follow_up: Option<&Path>,
) -> Refusal {
    let item_at = |role: ItemRole| match role {
        ItemRole::Source => source,
        ItemRole::FollowUp => follow_up.unwrap_or(source),
    };
    let item = source.display();
    let list_again = format!("`accelerator work criteria {item}`");
    match refusal {
        CriteriaRefusal::SectionMissing { item } => {
            section_missing(item_at(*item))
        }
        CriteriaRefusal::NotFound { reference } => {
            let cause = match reference {
                CriterionReference::Number(number)
                | CriterionReference::Previewed { number, .. } => {
                    format!("{item} has no criterion {number}")
                }
                CriterionReference::Matching(part) => format!(
                    "no criterion of {item} contains \"{part}\" (case counts)"
                ),
            };
            failed(&format!(
                "E_CRITERION_NOT_FOUND: {cause}. List its criteria with \
                 {list_again}."
            ))
        }
        CriteriaRefusal::Ambiguous {
            matching,
            candidates,
        } => failed(&format!(
            "E_CRITERION_AMBIGUOUS: {} criteria of {item} contain \
             \"{matching}\". Name the one meant by its number:\n    {}",
            candidates.len(),
            candidates
                .iter()
                .map(described)
                .collect::<Vec<_>>()
                .join("\n    ")
        )),
        CriteriaRefusal::Changed { previewed, now } => {
            let now = now.as_ref().map_or_else(
                || format!("there is no criterion {} now", previewed.number),
                |now| format!("the item now holds \"{}\"", described(now)),
            );
            Refusal {
                message: format!(
                    "Error: E_CRITERION_CHANGED: criterion \"{}\" of {item} \
                     has changed since the preview: {now}. List the criteria \
                     with {list_again} and preview again.",
                    described(previewed)
                ),
                code: exit_codes::UNRESOLVED,
            }
        }
        CriteriaRefusal::Conflict { criterion } => failed(&format!(
            "E_CRITERION_CONFLICT: the request names criterion \"{}\" of \
             {item} for more than one of 'tick', 'untick' and 'move'. Drop \
             one of the two, or make two requests.",
            described(criterion)
        )),
        CriteriaRefusal::NoBox { criterion } => failed(&format!(
            "E_CRITERION_NO_BOX: criterion \"{}\" of {item} has no box to \
             tick or untick. Leave it out of the request.",
            described(criterion)
        )),
        CriteriaRefusal::MovedTwice { first, second } => duplicate(&format!(
            "criteria {} and {} of {item} have the same text, \"{}\", and {} \
             can take only one of them. Move one, and leave the other out of \
             the request.",
            first.number,
            second.number,
            first.text,
            item_at(ItemRole::FollowUp).display()
        )),
        CriteriaRefusal::AlreadyHeld { criteria } => {
            already_held(criteria, source, item_at(ItemRole::FollowUp))
        }
        CriteriaRefusal::Misplaced { item, criterion } => {
            let misread = criterion.as_ref().map_or_else(
                || "the criteria".to_owned(),
                |criterion| format!("criterion \"{}\"", described(criterion)),
            );
            failed(&format!(
                "E_CRITERION_MISPLACED: {misread} of {} would not read back \
                 as expected after the change. Check its indentation, and \
                 look above it for a code fence that is not closed.",
                item_at(*item).display()
            ))
        }
    }
}

fn duplicate(cause: &str) -> Refusal {
    Refusal {
        message: format!("Error: E_CRITERION_DUPLICATE: {cause}"),
        code: exit_codes::UNRESOLVED,
    }
}

fn already_held(
    criteria: &[HeldCriterion],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let follow_up = follow_up.display();
    let cases: Vec<_> = criteria
        .iter()
        .map(
            |HeldCriterion {
                 moved,
                 held,
                 is_same,
             }| {
                let moved = described(moved);
                let number = held.number;
                if *is_same {
                    format!(
                        "\"{moved}\" is criterion {number} there, the same in \
                     every line. If an interrupted move left it there, \
                     delete criterion {number} from {follow_up} and run the \
                     move again. If not, leave it out of the request."
                    )
                } else {
                    format!(
                    "\"{moved}\" has the text of criterion {number} there, \
                     but its box or its other lines differ. Compare the two \
                     and merge them by hand."
                )
                }
            },
        )
        .collect();
    duplicate(&format!(
        "{follow_up} already holds criteria to be moved from {}:\n    {}",
        source.display(),
        cases.join("\n    ")
    ))
}

fn described(criterion: &NumberedCriterion) -> String {
    let tick_box = match criterion.state {
        Some(BoxState::Ticked) => "[x] ",
        Some(BoxState::Unticked) => "[ ] ",
        None => "",
    };
    format!("{}. {tick_box}{}", criterion.number, criterion.text)
}

/// A `--criteria` request that cannot be read, refused before the item is.
pub fn request_refusal(problem: &str, item: &Path) -> Refusal {
    Refusal {
        message: format!(
            "Error: E_CRITERIA_REQUEST: cannot change the criteria of {}: \
             {problem}. See `accelerator work update --help`.",
            item.display()
        ),
        code: exit_codes::USAGE,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_misplaced_criterion_is_named_with_its_likely_cause() {
        let criterion = NumberedCriterion {
            number: 2,
            text: "Lists the items".to_owned(),
            state: Some(BoxState::Ticked),
        };

        let Refusal { message, code } = criteria_refusal(
            &CriteriaRefusal::Misplaced {
                item: ItemRole::Source,
                criterion: Some(criterion),
            },
            Path::new("work/0001.md"),
            None,
        );

        assert_eq!(code, exit_codes::ERROR);
        for part in [
            "Error: E_CRITERION_MISPLACED: ",
            "\"2. [x] Lists the items\" of work/0001.md",
            "indentation",
            "fence that is not closed",
        ] {
            assert!(message.contains(part), "{part:?} is not in: {message}");
        }
    }

    #[test]
    fn a_section_missing_from_the_follow_up_names_the_follow_up() {
        let refusal = criteria_refusal(
            &CriteriaRefusal::SectionMissing {
                item: ItemRole::FollowUp,
            },
            Path::new("0001.md"),
            Some(Path::new("0002.md")),
        );

        assert!(refusal.message.contains("0002.md has no"), "{refusal:?}");
    }
    fn numbered(
        number: usize,
        state: Option<BoxState>,
        text: &str,
    ) -> NumberedCriterion {
        NumberedCriterion {
            number,
            text: text.to_owned(),
            state,
        }
    }

    fn assert_duplicate(refusal: &CriteriaRefusal, message: &str) {
        let refusal = criteria_refusal(
            refusal,
            Path::new("0001.md"),
            Some(Path::new("drafts/later.md")),
        );

        assert_eq!(refusal.message, message);
        assert_eq!(refusal.code, exit_codes::UNRESOLVED);
    }

    #[test]
    fn two_moved_criteria_with_one_text_are_named_by_number() {
        assert_duplicate(
            &CriteriaRefusal::MovedTwice {
                first: numbered(2, Some(BoxState::Unticked), "Same"),
                second: numbered(5, Some(BoxState::Ticked), "Same"),
            },
            "Error: E_CRITERION_DUPLICATE: criteria 2 and 5 of 0001.md have \
             the same text, \"Same\", and drafts/later.md can take only one \
             of them. Move one, and leave the other out of the request.",
        );
    }

    #[test]
    fn only_an_identical_copy_in_the_follow_up_may_be_deleted() {
        assert_duplicate(
            &CriteriaRefusal::AlreadyHeld {
                criteria: vec![
                    HeldCriterion {
                        moved: numbered(2, Some(BoxState::Unticked), "One"),
                        held: numbered(7, Some(BoxState::Unticked), "One"),
                        is_same: true,
                    },
                    HeldCriterion {
                        moved: numbered(3, Some(BoxState::Unticked), "Two"),
                        held: numbered(8, Some(BoxState::Ticked), "Two"),
                        is_same: false,
                    },
                ],
            },
            "Error: E_CRITERION_DUPLICATE: drafts/later.md already holds \
             criteria to be moved from 0001.md:\n    \
             \"2. [ ] One\" is criterion 7 there, the same in every line. If \
             an interrupted move left it there, delete criterion 7 from \
             drafts/later.md and run the move again. If not, leave it out of \
             the request.\n    \
             \"3. [ ] Two\" has the text of criterion 8 there, but its box \
             or its other lines differ. Compare the two and merge them by \
             hand.",
        );
    }
}
