//! Adapter/binary wiring for `work criteria`, which lists a work item's
//! acceptance criteria as JSON, and what a refused change of criteria
//! reports.

use std::path::Path;

use corpus::StoreError;
use serde_json::json;
use work::criteria::BoxState;
use work::criteria::CriteriaReader as _;
use work::criteria::CriteriaRefusal;
use work::criteria::CriterionReference;
use work::criteria::HeldCriterion;
use work::criteria::ItemCriterion;
use work::criteria::ItemRole;
use work::criteria::NumberedCriterion;
use work_adapters::criteria::MarkdownCriteria;
use work_adapters::item_changes::FoundOnDisk;
use work_adapters::item_changes::MoveFailure;
use work_adapters::item_changes::Unrestored;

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
            listed(candidates)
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
        CriteriaRefusal::NotAtItsNumber {
            previewed,
            candidates,
        } => Refusal {
            message: format!(
                "Error: E_CRITERION_CHANGED: criterion \"{}\" of {item} is no \
                 longer at that number, and several have its text:\n    {}\n\
                 List the criteria with {list_again} and preview again.",
                described(previewed),
                listed(candidates)
            ),
            code: exit_codes::UNRESOLVED,
        },
        CriteriaRefusal::TickedAndUnticked { criterion } => failed(&format!(
            "E_CRITERION_CONFLICT: the request both ticks and unticks \
             criterion \"{}\" of {item}. Drop one of the two.",
            described(criterion)
        )),
        CriteriaRefusal::MovedAndMarked { criterion } => failed(&format!(
            "E_CRITERION_CONFLICT: the request moves criterion \"{}\" of \
             {item} and also ticks or unticks it. Tick or untick it first, \
             list the criteria again, then move it.",
            described(criterion)
        )),
        CriteriaRefusal::NoBox { criterion } => failed(&format!(
            "E_CRITERION_NO_BOX: criterion \"{}\" of {item} has no box to \
             tick or untick. Leave it out of the request, or put `[ ]` \
             after its list marker.",
            described(criterion)
        )),
        CriteriaRefusal::MovedWithSameText { first, second } => {
            duplicate(&format!(
            "criteria {} and {} of {item} have the same text, \"{}\", and {} \
             can take only one of them. Move one, and leave the other out of \
             the request.",
            first.number,
            second.number,
            first.text,
            item_at(ItemRole::FollowUp).display()
        ))
        }
        CriteriaRefusal::AlreadyHeld { criteria } => {
            already_held(criteria, source, item_at(ItemRole::FollowUp))
        }
        CriteriaRefusal::Misplaced { item, criterion } => misplaced(
            item_at(*item),
            criterion.as_ref().map(|ItemCriterion { item, criterion }| {
                (item_at(*item), criterion)
            }),
        ),
    }
}

/// `criterion` comes with the file that holds it now, where its own lines are
/// to be corrected.
fn misplaced(
    edited: &Path,
    criterion: Option<(&Path, &NumberedCriterion)>,
) -> Refusal {
    let edited = edited.display();
    let (misread, indentation) = criterion.map_or_else(
        || ("the criteria".to_owned(), "their indentation".to_owned()),
        |(holder, criterion)| {
            let holder = holder.display();
            (
                format!("criterion \"{}\" of {holder}", described(criterion)),
                format!("its indentation in {holder}"),
            )
        },
    );
    failed(&format!(
        "E_CRITERION_MISPLACED: after the change, {misread} would not read \
         back as expected in {edited}. Check {indentation}, and look above \
         its place in {edited} for a code fence that is not closed or a \
         missing blank line."
    ))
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

fn listed(criteria: &[NumberedCriterion]) -> String {
    criteria
        .iter()
        .map(described)
        .collect::<Vec<_>>()
        .join("\n    ")
}

fn described(criterion: &NumberedCriterion) -> String {
    let tick_box = match criterion.state {
        Some(BoxState::Ticked) => "[x] ",
        Some(BoxState::Unticked) => "[ ] ",
        None => "",
    };
    format!("{}. {tick_box}{}", criterion.number, criterion.text)
}

pub fn item_is_link(item: &Path, target: &Path) -> Refusal {
    failed(&format!(
        "E_ITEM_IS_LINK: {} is a symbolic link, so a change of its criteria \
         would replace the link and not reach the file. Name {} instead.",
        item.display(),
        target.display()
    ))
}

pub fn follow_up_not_a_file(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move criteria of {}: {} is not an \
         existing file. Create the item first, or correct the path.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_not_an_item(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move criteria of {}: {} has no \
         frontmatter, so it is not a work item. Name another file.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_is_source(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_IS_SOURCE: cannot move criteria of {}: {} is the same \
         file. Name another item.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_unreadable(
    source: &Path,
    follow_up: &Path,
    problem: &str,
) -> Refusal {
    failed(&format!(
        "cannot move criteria of {} to {}: {problem}",
        source.display(),
        follow_up.display()
    ))
}

pub fn move_failure(
    failure: &MoveFailure,
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    match failure {
        MoveFailure::RolledBack { cause } => failed(&format!(
            "E_MOVE_UNDONE: no criterion was moved, and {} and {} are as \
             they were: {}. Correct that cause and run the move again.",
            source.display(),
            follow_up.display(),
            failed_write(cause)
        )),
        MoveFailure::RestoreIncomplete { cause, unrestored } => Refusal {
            message: restore_incomplete(cause, unrestored, source, follow_up),
            code: exit_codes::UNRESOLVED,
        },
    }
}

fn restore_incomplete(
    cause: &StoreError,
    unrestored: &[Unrestored],
    source: &Path,
    follow_up: &Path,
) -> String {
    let left: Vec<_> = unrestored
        .iter()
        .map(|item| format!("{} {}", item.path.display(), state_of(item.found)))
        .collect();
    let is_source_left = unrestored.iter().any(|item| item.path == source);
    let (source, follow_up) = (source.display(), follow_up.display());
    let advice = if is_source_left {
        format!(
            "The move wrote the criteria to {follow_up}: compare {source} \
             with it."
        )
    } else {
        format!(
            "{source} is as it was. Look in {follow_up} for a second copy of \
             the criteria."
        )
    };
    format!(
        "Error: E_MOVE_RESTORE_INCOMPLETE: the move failed ({}) and could \
         not be undone:\n    {}\n{advice} Before you delete a criterion from \
         one file, make sure that the other holds it.",
        failed_write(cause),
        left.join("\n    ")
    )
}

const fn state_of(found: FoundOnDisk) -> &'static str {
    match found {
        FoundOnDisk::NewContent => "holds what the move wrote",
        FoundOnDisk::OriginalNotDurable => {
            "holds what it held before, but may not after a crash"
        }
        FoundOnDisk::SomethingElse => "was changed by someone else meanwhile",
        FoundOnDisk::Missing => "is gone",
        FoundOnDisk::Unreadable => "cannot be read",
    }
}

fn failed_write(cause: &StoreError) -> String {
    match cause {
        StoreError::NotDurable { path, detail } => {
            format!("the directory of '{path}' could not be synced: {detail}")
        }
        other => other.to_string(),
    }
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
    use std::path::PathBuf;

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
                criterion: Some(ItemCriterion {
                    item: ItemRole::Source,
                    criterion,
                }),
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
    fn a_missing_section_names_the_item_that_lacks_it() {
        for (item, named) in [
            (ItemRole::Source, "0001.md has no"),
            (ItemRole::FollowUp, "0002.md has no"),
        ] {
            let refusal = criteria_refusal(
                &CriteriaRefusal::SectionMissing { item },
                Path::new("0001.md"),
                Some(Path::new("0002.md")),
            );

            assert!(refusal.message.contains(named), "{refusal:?}");
        }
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
            &CriteriaRefusal::MovedWithSameText {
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
    fn disk_full(path: &str) -> StoreError {
        StoreError::Io {
            path: path.to_owned(),
            detail: "disk full".to_owned(),
        }
    }

    fn assert_move_failure(failure: &MoveFailure, code: u8, message: &str) {
        let refusal = move_failure(
            failure,
            Path::new("0001.md"),
            Path::new("drafts/later.md"),
        );

        assert_eq!(refusal.message, message);
        assert_eq!(refusal.code, code);
    }

    #[test]
    fn a_move_that_was_undone_names_its_cause_and_changed_nothing() {
        let not_durable = StoreError::NotDurable {
            path: "0001.md".to_owned(),
            detail: "input/output error".to_owned(),
        };
        for (cause, named) in [
            (disk_full("0001.md"), "I/O error on '0001.md': disk full"),
            (
                not_durable,
                "the directory of '0001.md' could not be synced: \
                 input/output error",
            ),
        ] {
            assert_move_failure(
                &MoveFailure::RolledBack { cause },
                exit_codes::ERROR,
                &format!(
                    "Error: E_MOVE_UNDONE: no criterion was moved, and \
                     0001.md and drafts/later.md are as they were: {named}. \
                     Correct that cause and run the move again."
                ),
            );
        }
    }

    #[test]
    fn a_follow_up_left_changed_is_to_be_searched_for_a_second_copy() {
        for (found, state) in [
            (FoundOnDisk::NewContent, "holds what the move wrote"),
            (
                FoundOnDisk::OriginalNotDurable,
                "holds what it held before, but may not after a crash",
            ),
            (
                FoundOnDisk::SomethingElse,
                "was changed by someone else meanwhile",
            ),
            (FoundOnDisk::Missing, "is gone"),
            (FoundOnDisk::Unreadable, "cannot be read"),
        ] {
            assert_move_failure(
                &MoveFailure::RestoreIncomplete {
                    cause: disk_full("0001.md"),
                    unrestored: vec![Unrestored {
                        path: PathBuf::from("drafts/later.md"),
                        found,
                    }],
                },
                exit_codes::UNRESOLVED,
                &format!(
                    "Error: E_MOVE_RESTORE_INCOMPLETE: the move failed (I/O \
                     error on '0001.md': disk full) and could not be undone:\
                     \n    drafts/later.md {state}\n\
                     0001.md is as it was. Look in drafts/later.md for a \
                     second copy of the criteria. Before you delete a \
                     criterion from one file, make sure that the other holds \
                     it."
                ),
            );
        }
    }

    #[test]
    fn a_source_left_changed_is_to_be_compared_with_the_follow_up() {
        assert_move_failure(
            &MoveFailure::RestoreIncomplete {
                cause: disk_full("0001.md"),
                unrestored: vec![
                    Unrestored {
                        path: PathBuf::from("0001.md"),
                        found: FoundOnDisk::Missing,
                    },
                    Unrestored {
                        path: PathBuf::from("drafts/later.md"),
                        found: FoundOnDisk::NewContent,
                    },
                ],
            },
            exit_codes::UNRESOLVED,
            "Error: E_MOVE_RESTORE_INCOMPLETE: the move failed (I/O error on \
             '0001.md': disk full) and could not be undone:\n    \
             0001.md is gone\n    \
             drafts/later.md holds what the move wrote\n\
             The move wrote the criteria to drafts/later.md: compare 0001.md \
             with it. Before you delete a criterion from one file, make sure \
             that the other holds it.",
        );
    }
}
