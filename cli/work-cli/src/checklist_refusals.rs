//! What `work update --checklists` reports when it refuses a request, or when
//! a move of checklist items fails.

use std::cmp::Reverse;
use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::SectionReference;
use corpus::StoreError;
use work::checklists::ChecklistRefusal;
use work::checklists::HeldItem;
use work::checklists::ItemNaming;
use work::checklists::ItemReference;
use work::checklists::MisplacedPart;
use work::checklists::NumberedItem;
use work::checklists::PlacedItem;
use work::checklists::SectionName;
use work::checklists::WorkItemRole;
use work_adapters::item_changes::FoundOnDisk;
use work_adapters::item_changes::MoveFailure;
use work_adapters::item_changes::MoveObstacle;
use work_adapters::item_changes::Unrestored;

use crate::checklists::failed;
use crate::checklists::indented;
use crate::checklists::section_ambiguous;
use crate::checklists::section_not_found;
use crate::checklists::unreadable_document;
use crate::exit_codes;
use crate::refusal::Refusal;

/// `follow_up` is the other work item of a change that has one.
pub fn checklist_refusal(
    refusal: &ChecklistRefusal,
    source: &Path,
    follow_up: Option<&Path>,
) -> Refusal {
    let in_role = |role: &WorkItemRole| match role {
        WorkItemRole::Source => source,
        WorkItemRole::FollowUp => follow_up.unwrap_or(source),
    };
    let path = source.display();
    match refusal {
        ChecklistRefusal::Unreadable { work_item, problem } => {
            unreadable_document(in_role(work_item), *problem)
        }
        ChecklistRefusal::SectionNotFound {
            work_item: WorkItemRole::Source,
            reference,
            known,
        } => section_not_found(&reference.to_string(), source, known),
        ChecklistRefusal::SectionNotFound {
            work_item: WorkItemRole::FollowUp,
            reference,
            known,
        } => {
            target_not_found(reference, in_role(&WorkItemRole::FollowUp), known)
        }
        ChecklistRefusal::SectionAmbiguous {
            work_item,
            reference,
            candidates,
        } => section_ambiguous(
            &reference.to_string(),
            in_role(work_item),
            candidates,
        ),
        ChecklistRefusal::NotFound {
            reference,
            items: 0,
            nested_boxes: _,
        } => no_items(&reference.section, source),
        ChecklistRefusal::NotFound {
            reference,
            items: _,
            nested_boxes,
        } => item_not_found(reference, *nested_boxes, source),
        ChecklistRefusal::Ambiguous {
            matching,
            candidates,
        } => failed(&format!(
            "E_CHECKLIST_ITEM_AMBIGUOUS: {} items of one section of {path} \
             contain \"{matching}\". Name the one meant by its number:{}",
            candidates.len(),
            indented(candidates.iter().map(described))
        )),
        ChecklistRefusal::Changed { previewed, now } => {
            changed(previewed, now.as_deref(), source)
        }
        ChecklistRefusal::NotAtItsNumber {
            previewed,
            candidates,
        } => not_at_its_number(previewed, candidates, source),
        ChecklistRefusal::TickedAndUnticked { item } => failed(&format!(
            "E_CHECKLIST_ITEM_CONFLICT: the request both ticks and unticks \
             item \"{}\" of {path}. Drop one of the two.",
            described(item)
        )),
        ChecklistRefusal::MovedAndMarked { item } => failed(&format!(
            "E_CHECKLIST_ITEM_CONFLICT: the request moves item \"{}\" of \
             {path} and also ticks or unticks it. Tick or untick it first, \
             list the checklists again, then move it.",
            described(item)
        )),
        ChecklistRefusal::NoBox { item, nested_boxes } => failed(&format!(
            "E_CHECKLIST_ITEM_NO_BOX: item \"{}\" of {path} has no box {}",
            described(item),
            if *nested_boxes == 0 {
                "to tick or untick. Leave it out of the request, or put \
                 `[ ]` after its list marker."
            } else {
                "of its own, only boxes in a nested list. Change those in \
                 the file by hand, and leave the item out of the request."
            }
        )),
        ChecklistRefusal::MovedWithSameText { first, second } => {
            for_a_person(&format!(
                "E_CHECKLIST_ITEM_DUPLICATE: {} and {} of {path} have the \
                 same text, \"{}\", and the target section in {} can take \
                 only one of them. Move one, and leave the other out of the \
                 request.",
                placed(first),
                placed(second),
                first.text,
                in_role(&WorkItemRole::FollowUp).display()
            ))
        }
        ChecklistRefusal::AlreadyHeld { items } => {
            already_held(items, source, in_role(&WorkItemRole::FollowUp))
        }
        ChecklistRefusal::Misplaced { work_item, part } => {
            misplaced(in_role(work_item), part.as_ref(), |holder| {
                in_role(holder)
            })
        }
    }
}

/// A refusal after which a person has to look at the work items again.
fn for_a_person(cause: &str) -> Refusal {
    Refusal {
        code: exit_codes::UNRESOLVED,
        ..failed(cause)
    }
}

fn changed(
    previewed: &NumberedItem,
    now: Option<&NumberedItem>,
    work_item: &Path,
) -> Refusal {
    let now = now.map_or_else(
        || format!("there is no item {} now", previewed.number),
        |now| format!("the section now holds \"{}\"", described(now)),
    );
    for_a_person(&format!(
        "E_CHECKLIST_ITEM_CHANGED: item \"{}\" of {} has changed since the \
         preview: {now}. {} and preview again.",
        described(previewed),
        work_item.display(),
        list_again(work_item)
    ))
}

fn not_at_its_number(
    previewed: &NumberedItem,
    candidates: &[NumberedItem],
    work_item: &Path,
) -> Refusal {
    for_a_person(&format!(
        "E_CHECKLIST_ITEM_CHANGED: item \"{}\" of {} is no longer at that \
         number, and several have its text:{}\n{} and preview again.",
        described(previewed),
        work_item.display(),
        indented(candidates.iter().map(described)),
        list_again(work_item)
    ))
}

fn list_again(work_item: &Path) -> String {
    format!(
        "List the checklists with `accelerator work checklists {}`",
        work_item.display()
    )
}

fn target_not_found(
    reference: &SectionReference,
    follow_up: &Path,
    known: &[SectionReference],
) -> Refusal {
    let refusal = section_not_found(&reference.to_string(), follow_up, known);
    if known.is_empty() {
        return refusal;
    }
    Refusal {
        message: format!(
            "{}\nA move creates no section: add a heading to {} only if no \
             section there is the one meant.",
            refusal.message,
            follow_up.display()
        ),
        ..refusal
    }
}

fn no_items(section: &SectionReference, work_item: &Path) -> Refusal {
    failed(&format!(
        "E_CHECKLIST_ITEM_NOT_FOUND: section '{section}' of {} has no items \
         of its own. Items under a heading below it belong to that heading. \
         {}.",
        work_item.display(),
        list_again(work_item)
    ))
}

fn item_not_found(
    reference: &ItemReference,
    nested_boxes: usize,
    work_item: &Path,
) -> Refusal {
    let ItemReference { section, item } = reference;
    let path = work_item.display();
    let cause = match item {
        ItemNaming::Number(number) | ItemNaming::Previewed { number, .. } => {
            format!("section '{section}' of {path} has no item {number}.")
        }
        ItemNaming::Matching(part) => format!(
            "no item of section '{section}' of {path} contains \"{part}\" \
             (case counts).{}",
            if nested_boxes == 0 {
                ""
            } else {
                " Its nested lists hold boxes too, which are not searched: \
                 change those in the file by hand."
            }
        ),
    };
    failed(&format!(
        "E_CHECKLIST_ITEM_NOT_FOUND: {cause} List its items with \
         `accelerator work checklists {path} --section {section}`."
    ))
}

fn misplaced<'a>(
    edited: &Path,
    part: Option<&MisplacedPart>,
    path_in: impl Fn(&WorkItemRole) -> &'a Path,
) -> Refusal {
    match part {
        Some(MisplacedPart::Heading(text)) => misplaced_heading(edited, text),
        Some(MisplacedPart::Item(PlacedItem { work_item, item })) => {
            misplaced_item(edited, path_in(work_item), item)
        }
        None => misplaced_items(edited),
    }
}

fn misplaced_heading(edited: &Path, text: &str) -> Refusal {
    let edited = edited.display();
    failed(&format!(
        "E_CHECKLIST_ITEM_MISPLACED: after the change, the heading \"{text}\" \
         would appear, go or read differently in {edited}. There, put a blank \
         line before a line such as `---`, and remove the spaces before an \
         indented heading."
    ))
}

/// `holder` is the file that has the item now, where its own lines are to be
/// corrected.
fn misplaced_item(
    edited: &Path,
    holder: &Path,
    item: &NumberedItem,
) -> Refusal {
    let holder = holder.display();
    misread(
        edited,
        &format!("item \"{}\" of {holder}", described(item)),
        &format!("its indentation in {holder}"),
    )
}

fn misplaced_items(edited: &Path) -> Refusal {
    misread(edited, "the checklists", "the indentation of their items")
}

fn misread(edited: &Path, part: &str, indentation: &str) -> Refusal {
    let edited = edited.display();
    failed(&format!(
        "E_CHECKLIST_ITEM_MISPLACED: after the change, {part} would not read \
         back as expected in {edited}. Check {indentation}, and look \
         further up in {edited} for a code fence that is not closed or a \
         missing blank line."
    ))
}

fn already_held(
    items: &[HeldItem],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let cases = items.iter().map(
        |HeldItem {
             moved,
             held,
             is_same,
         }| {
            let (moved, held) = (described(moved), placed(held));
            if *is_same {
                format!("\"{moved}\" is {held} there, the same in every line")
            } else {
                format!(
                    "\"{moved}\" has the text of {held} there, but its box or \
                 its other lines differ"
                )
            }
        },
    );
    let differs = items.iter().any(|item| !item.is_same);
    let advice: Vec<_> = deletion_of_copies(items, follow_up)
        .into_iter()
        .chain(differs.then(|| {
            "Compare each item that differs with its copy, and merge them by \
             hand."
                .to_owned()
        }))
        .collect();
    for_a_person(&format!(
        "E_CHECKLIST_ITEM_DUPLICATE: {} already holds items to be moved from \
         {}:{}\n{}",
        follow_up.display(),
        source.display(),
        indented(cases),
        advice.join(" ")
    ))
}

fn deletion_of_copies(items: &[HeldItem], follow_up: &Path) -> Option<String> {
    let mut identical: Vec<_> = items
        .iter()
        .filter(|item| item.is_same)
        .map(|item| &item.held)
        .collect();
    identical.sort_unstable_by_key(|held| Reverse(held.number));
    let follow_up = follow_up.display();
    match identical.as_slice() {
        [] => None,
        [held] => Some(format!(
            "If an interrupted move left the identical copy there, delete {} \
             from {follow_up} and run the move again. If not, leave it out of \
             the request.",
            placed(held)
        )),
        [held, ..] => Some(format!(
            "If an interrupted move left the identical copies there, delete \
             items {} of {} from {follow_up}, in that order as each deletion \
             renumbers those below it, and run the move again. If not, leave \
             them out of the request.",
            identical
                .iter()
                .map(|held| held.number.to_string())
                .collect::<Vec<_>>()
                .join(", "),
            named(&held.section)
        )),
    }
}

fn named(section: &SectionName) -> String {
    match section {
        SectionName::Reference(reference) => reference.to_string(),
        SectionName::Unreferenced {
            heading: Some(heading),
            line,
        } => format!("'{heading}' (line {line})"),
        SectionName::Unreferenced { heading: None, .. } => {
            "(above the first heading)".to_owned()
        }
    }
}

fn placed(item: &NumberedItem) -> String {
    format!("item {} of {}", item.number, named(&item.section))
}

fn described(item: &NumberedItem) -> String {
    let tick_box = match item.state {
        Some(BoxState::Ticked) => "[x] ",
        Some(BoxState::Unticked) => "[ ] ",
        None => "",
    };
    format!(
        "{} {}. {tick_box}{}",
        named(&item.section),
        item.number,
        item.text
    )
}

pub fn item_is_link(item: &Path, target: &Path) -> Refusal {
    failed(&format!(
        "E_ITEM_IS_LINK: {} is a symbolic link, so a change of its \
         checklists would replace the link and not reach the file. Name {} \
         instead.",
        item.display(),
        target.display()
    ))
}

pub fn follow_up_not_a_file(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move checklist items of {}: {} is not an \
         existing file. Correct the path (a relative one starts at the \
         working directory), or create the item first.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_not_an_item(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move checklist items of {}: {} has no \
         frontmatter, so it is not a work item. Name another file.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_is_source(source: &Path, follow_up: &Path) -> Refusal {
    failed(&format!(
        "E_FOLLOW_UP_IS_SOURCE: cannot move checklist items of {}: {} is the same \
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
        "cannot move checklist items of {} to {}: {problem}",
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
        MoveFailure::RolledBack {
            cause: MoveObstacle::SourceChanged,
        } => for_a_person(&format!(
            "E_SOURCE_CHANGED: another program changed or removed {source} \
             while its checklist items were moved. {source} is as that \
             program left it, and {} is as it was. {} and run the move again.",
            follow_up.display(),
            list_again(source),
            source = source.display()
        )),
        MoveFailure::RolledBack {
            cause: MoveObstacle::FailedWrite(error),
        } => failed(&format!(
            "E_MOVE_UNDONE: no checklist item was moved, and {} and {} are as \
             they were: {}. Correct that cause and run the move again.",
            source.display(),
            follow_up.display(),
            failed_write(error)
        )),
        MoveFailure::RestoreIncomplete { cause, unrestored } => {
            restore_incomplete(cause, unrestored, source, follow_up)
        }
        MoveFailure::FollowUpChanged => for_a_person(&format!(
            "E_FOLLOW_UP_CHANGED: another program changed or removed \
             {follow_up} while checklist items of {source} were moved to it. \
             The move did not change {source}. If {follow_up} holds a copy of \
             those items, delete it there. Then run the move again.",
            source = source.display(),
            follow_up = follow_up.display()
        )),
        MoveFailure::SavedOver {
            missing,
            is_back_in_source,
        } => saved_over(missing, *is_back_in_source, source, follow_up),
    }
}

/// The lines of the missing items come last and as they are, to be copied.
fn saved_over(
    missing: &[String],
    is_back_in_source: bool,
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let (source, follow_up) = (source.display(), follow_up.display());
    let back_in_source = if is_back_in_source {
        format!(
            " {source} holds moved items again, so other changes to it may be \
             gone too. Delete there each one that {follow_up} holds, and make \
             those changes again."
        )
    } else {
        String::new()
    };
    let gone_from_follow_up = if missing.is_empty() {
        String::new()
    } else {
        format!(
            " {follow_up} does not hold the items below as they were moved to \
             it from {source}. Add each one that neither file holds in \
             another form."
        )
    };
    let mut message = format!(
        "E_MOVE_SAVED_OVER: another program changed or removed a work item \
         just after the move had written it. Nothing was put \
         back.{back_in_source}{gone_from_follow_up}"
    );
    for item in missing {
        message.push('\n');
        message.push_str(without_line_ending(item));
    }
    for_a_person(&message)
}

fn without_line_ending(lines: &str) -> &str {
    lines.trim_end_matches(['\r', '\n'])
}

fn restore_incomplete(
    cause: &MoveObstacle,
    unrestored: &[Unrestored],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let left = unrestored.iter().map(left_as);
    let is_source_left = unrestored.iter().any(|item| item.path == source);
    let out_of_reach: Vec<_> = unrestored
        .iter()
        .filter(|item| {
            matches!(item.found, FoundOnDisk::Missing | FoundOnDisk::Unreadable)
        })
        .map(|item| item.path.display().to_string())
        .collect();
    let (source, follow_up) = (source.display(), follow_up.display());
    let (obstacle, source_now) = match cause {
        MoveObstacle::FailedWrite(error) => (failed_write(error), "it was"),
        MoveObstacle::SourceChanged => (
            format!("another program changed or removed {source}"),
            "that program left it",
        ),
    };
    let outcome = if is_source_left {
        format!("The move wrote the items to {follow_up}.")
    } else {
        format!("{source} is as {source_now}.")
    };
    let advice = if !out_of_reach.is_empty() {
        format!("Recover {} first.", out_of_reach.join(" and "))
    } else if is_source_left {
        format!("Compare {source} with it.")
    } else {
        format!("Look in {follow_up} for a second copy of the items.")
    };
    for_a_person(&format!(
        "E_MOVE_RESTORE_INCOMPLETE: the move failed ({obstacle}) and could \
         not be undone:{}\n{outcome} {advice} Before you delete an item from \
         one file, make sure that the other holds it.",
        indented(left)
    ))
}

fn left_as(item: &Unrestored) -> String {
    let state = format!("{} {}", item.path.display(), state_of(item.found));
    match &item.failed_write {
        Some(error) => {
            format!("{state} (putting it back failed: {})", failed_write(error))
        }
        None => state,
    }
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

/// A `--checklists` request that cannot be read, refused before the item is.
pub fn request_refusal(problem: &str, item: &Path) -> Refusal {
    Refusal {
        message: format!(
            "Error: E_CHECKLIST_REQUEST: cannot change the checklists of {}: \
             {problem}. See `accelerator work update --help`.",
            item.display()
        ),
        code: exit_codes::USAGE,
    }
}

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use corpus::checklists::SectionCandidate;
    use corpus::checklists::UnreadableDocument;

    use super::*;

    const SOURCE: &str = "0001.md";
    const FOLLOW_UP: &str = "drafts/later.md";

    fn refused(refusal: &ChecklistRefusal) -> Refusal {
        checklist_refusal(
            refusal,
            Path::new(SOURCE),
            Some(Path::new(FOLLOW_UP)),
        )
    }

    fn assert_refusal(refusal: &ChecklistRefusal, code: u8, message: &str) {
        let refusal = refused(refusal);

        assert_eq!(refusal.message, message);
        assert_eq!(refusal.code, code);
    }

    fn reference(text: &str) -> SectionReference {
        text.parse()
            .unwrap_or_else(|_| unreachable!("{text} is no reference"))
    }

    fn numbered(
        number: usize,
        state: Option<BoxState>,
        text: &str,
    ) -> NumberedItem {
        numbered_in("parity", number, state, text)
    }

    fn numbered_in(
        section: &str,
        number: usize,
        state: Option<BoxState>,
        text: &str,
    ) -> NumberedItem {
        NumberedItem {
            section: SectionName::Reference(reference(section)),
            number,
            text: text.to_owned(),
            state,
        }
    }

    #[test]
    fn a_misplaced_item_is_named_with_its_likely_cause() {
        assert_refusal(
            &ChecklistRefusal::Misplaced {
                work_item: WorkItemRole::FollowUp,
                part: Some(MisplacedPart::Item(PlacedItem {
                    work_item: WorkItemRole::Source,
                    item: numbered(2, Some(BoxState::Ticked), "Lists"),
                })),
            },
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_MISPLACED: after the change, item \
             \"parity 2. [x] Lists\" of 0001.md would not read back as \
             expected in drafts/later.md. Check its indentation in 0001.md, \
             and look further up in drafts/later.md for a code fence that is \
             not closed or a missing blank line.",
        );
    }

    #[test]
    fn an_item_of_an_unnamed_section_is_named_by_its_heading_and_line() {
        for (heading, named) in [
            (Some("???"), "\"'???' (line 7) 1. a\""),
            (None, "\"(above the first heading) 1. a\""),
        ] {
            let refusal = refused(&ChecklistRefusal::NoBox {
                item: NumberedItem {
                    section: SectionName::Unreferenced {
                        heading: heading.map(str::to_owned),
                        line: 7,
                    },
                    ..numbered(1, None, "a")
                },
                nested_boxes: 0,
            });

            assert!(refusal.message.contains(named), "{refusal:?}");
        }
    }

    #[test]
    fn an_item_without_a_box_of_its_own_says_whether_it_holds_nested_ones() {
        for (nested_boxes, rest) in [
            (
                0,
                "to tick or untick. Leave it out of the request, or put `[ ]` \
                 after its list marker.",
            ),
            (
                2,
                "of its own, only boxes in a nested list. Change those in the \
                 file by hand, and leave the item out of the request.",
            ),
        ] {
            assert_refusal(
                &ChecklistRefusal::NoBox {
                    item: numbered(1, None, "Group"),
                    nested_boxes,
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_CHECKLIST_ITEM_NO_BOX: item \"parity 1. Group\" \
                     of 0001.md has no box {rest}"
                ),
            );
        }
    }

    #[test]
    fn an_item_that_is_not_there_says_where_else_to_look() {
        let not_found = |item, items, nested_boxes, rest: &str| {
            assert_refusal(
                &ChecklistRefusal::NotFound {
                    reference: ItemReference {
                        section: reference("parity"),
                        item,
                    },
                    items,
                    nested_boxes,
                },
                exit_codes::ERROR,
                &format!("Error: E_CHECKLIST_ITEM_NOT_FOUND: {rest}"),
            );
        };
        let child = || ItemNaming::Matching("Child".to_owned());

        not_found(
            ItemNaming::Number(3),
            2,
            1,
            "section 'parity' of 0001.md has no item 3. List its items with \
             `accelerator work checklists 0001.md --section parity`.",
        );
        not_found(
            child(),
            2,
            0,
            "no item of section 'parity' of 0001.md contains \"Child\" (case \
             counts). List its items with `accelerator work checklists \
             0001.md --section parity`.",
        );
        not_found(
            child(),
            2,
            1,
            "no item of section 'parity' of 0001.md contains \"Child\" (case \
             counts). Its nested lists hold boxes too, which are not searched: \
             change those in the file by hand. List its items with \
             `accelerator work checklists 0001.md --section parity`.",
        );
        for item in [ItemNaming::Number(1), child()] {
            not_found(
                item,
                0,
                0,
                "section 'parity' of 0001.md has no items of its own. Items \
                 under a heading below it belong to that heading. List the \
                 checklists with `accelerator work checklists 0001.md`.",
            );
        }
    }

    #[test]
    fn a_misplaced_heading_is_named_with_its_likely_cause() {
        assert_refusal(
            &ChecklistRefusal::Misplaced {
                work_item: WorkItemRole::Source,
                part: Some(MisplacedPart::Heading("Prose.".to_owned())),
            },
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_MISPLACED: after the change, the \
             heading \"Prose.\" would appear, go or read differently in \
             0001.md. There, put a blank line before a line such as `---`, \
             and remove the spaces before an indented heading.",
        );
    }

    #[test]
    fn a_change_that_moves_no_item_and_no_heading_is_misplaced_as_a_whole() {
        assert_refusal(
            &ChecklistRefusal::Misplaced {
                work_item: WorkItemRole::FollowUp,
                part: None,
            },
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_MISPLACED: after the change, the \
             checklists would not read back as expected in drafts/later.md. \
             Check the indentation of their items, and look further up in \
             drafts/later.md for a code fence that is not closed or a \
             missing blank line.",
        );
    }

    #[test]
    fn a_missing_section_names_the_work_item_that_lacks_it() {
        let missing =
            |work_item, known: &[&str]| ChecklistRefusal::SectionNotFound {
                work_item,
                reference: reference("speed"),
                known: known.iter().copied().map(reference).collect(),
            };

        assert_refusal(
            &missing(WorkItemRole::Source, &["parity", "two/notes"]),
            exit_codes::ERROR,
            "Error: E_SECTION_NOT_FOUND: 0001.md has no section 'speed'. Use \
             one of the references it has:\n    parity\n    two/notes",
        );
        assert_refusal(
            &missing(WorkItemRole::FollowUp, &["parity", "two/notes"]),
            exit_codes::ERROR,
            "Error: E_SECTION_NOT_FOUND: drafts/later.md has no section \
             'speed'. Use one of the references it has:\
             \n    parity\n    two/notes\n\
             A move creates no section: add a heading to drafts/later.md \
             only if no section there is the one meant.",
        );
        assert_refusal(
            &missing(WorkItemRole::FollowUp, &[]),
            exit_codes::ERROR,
            "Error: E_SECTION_NOT_FOUND: drafts/later.md has no section \
             'speed', and no heading that names one. Add a heading with \
             that name.",
        );
        for (work_item, path, rest) in [
            (WorkItemRole::Source, SOURCE, ""),
            (
                WorkItemRole::FollowUp,
                FOLLOW_UP,
                "\nA move creates no section: add a heading to \
                 drafts/later.md only if no section there is the one meant.",
            ),
        ] {
            assert_refusal(
                &ChecklistRefusal::SectionNotFound {
                    work_item,
                    reference: reference("Two/Notes"),
                    known: vec![reference("parity"), reference("two/notes")],
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_SECTION_NOT_FOUND: {path} has no section \
                     'Two/Notes'. Use 'two/notes', which is how a reference \
                     to that heading is written.{rest}"
                ),
            );
        }
    }

    #[test]
    fn an_ambiguous_section_names_the_work_item_it_is_of() {
        for (work_item, path) in [
            (WorkItemRole::Source, SOURCE),
            (WorkItemRole::FollowUp, FOLLOW_UP),
        ] {
            let candidates =
                [("one/speed", 1), ("two/speed", 3)].map(|(full, line)| {
                    SectionCandidate {
                        reference: reference(full),
                        line,
                    }
                });

            assert_refusal(
                &ChecklistRefusal::SectionAmbiguous {
                    work_item,
                    reference: reference("speed"),
                    candidates: candidates.to_vec(),
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_SECTION_AMBIGUOUS: 'speed' fits several \
                     sections of {path}, because its heading stands there \
                     more than once:\n    one/speed (line 1)\
                     \n    two/speed (line 3)\nUse one that stands here \
                     once and is not the end of another. To name a section by \
                     any of the rest, one of those headings must be renamed \
                     first."
                ),
            );
        }
    }

    #[test]
    fn frontmatter_that_never_closes_names_the_work_item_that_has_it() {
        for (work_item, path) in [
            (WorkItemRole::Source, SOURCE),
            (WorkItemRole::FollowUp, FOLLOW_UP),
        ] {
            let refusal = refused(&ChecklistRefusal::Unreadable {
                work_item,
                problem: UnreadableDocument::UnclosedFrontmatter,
            });

            assert!(
                refusal.message.contains(&format!("not closed in {path}.")),
                "{refusal:?}"
            );
        }
    }

    #[test]
    fn two_moved_items_with_one_text_are_named_by_section_and_number() {
        assert_refusal(
            &ChecklistRefusal::MovedWithSameText {
                first: numbered(2, Some(BoxState::Unticked), "Same"),
                second: Box::new(numbered_in(
                    "release/speed",
                    5,
                    Some(BoxState::Ticked),
                    "Same",
                )),
            },
            exit_codes::UNRESOLVED,
            "Error: E_CHECKLIST_ITEM_DUPLICATE: item 2 of parity and item 5 \
             of release/speed of 0001.md have the same text, \"Same\", and \
             the target section in drafts/later.md can take only one of \
             them. Move one, and leave the other out of the request.",
        );
    }

    fn held(number: usize, at: usize, is_same: bool) -> HeldItem {
        let text = format!("Text {number}");
        HeldItem {
            moved: numbered(number, Some(BoxState::Unticked), &text),
            held: numbered_in("later", at, Some(BoxState::Unticked), &text),
            is_same,
        }
    }

    #[test]
    fn only_an_identical_copy_in_the_follow_up_may_be_deleted() {
        assert_refusal(
            &ChecklistRefusal::AlreadyHeld {
                items: vec![held(2, 7, true), held(3, 8, false)],
            },
            exit_codes::UNRESOLVED,
            "Error: E_CHECKLIST_ITEM_DUPLICATE: drafts/later.md already \
             holds items to be moved from 0001.md:\n    \
             \"parity 2. [ ] Text 2\" is item 7 of later there, the same in \
             every line\n    \
             \"parity 3. [ ] Text 3\" has the text of item 8 of later there, \
             but its box or its other lines differ\n\
             If an interrupted move left the identical copy there, delete \
             item 7 of later from drafts/later.md and run the move again. If \
             not, leave it out of the request. Compare each item that \
             differs with its copy, and merge them by hand.",
        );
    }

    #[test]
    fn several_identical_copies_are_deleted_from_the_highest_number_down() {
        let refusal = refused(&ChecklistRefusal::AlreadyHeld {
            items: vec![held(1, 4, true), held(2, 9, true), held(3, 7, true)],
        });

        assert!(
            refusal.message.ends_with(
                "\nIf an interrupted move left the identical copies there, \
                 delete items 9, 7, 4 of later from drafts/later.md, in that \
                 order as each deletion renumbers those below it, and run \
                 the move again. If not, leave them out of the request."
            ),
            "{refusal:?}"
        );
    }

    fn disk_full(path: &str) -> StoreError {
        StoreError::Io {
            path: path.to_owned(),
            detail: "disk full".to_owned(),
        }
    }

    fn not_durable(path: &str) -> StoreError {
        StoreError::NotDurable {
            path: path.to_owned(),
            detail: "input/output error".to_owned(),
        }
    }

    fn assert_move_failure(failure: &MoveFailure, code: u8, message: &str) {
        let refusal =
            move_failure(failure, Path::new(SOURCE), Path::new(FOLLOW_UP));

        assert_eq!(refusal.message, message);
        assert_eq!(refusal.code, code);
    }

    #[test]
    fn a_move_that_was_undone_names_its_cause_and_changed_nothing() {
        for (cause, named) in [
            (disk_full("0001.md"), "I/O error on '0001.md': disk full"),
            (
                not_durable("0001.md"),
                "the directory of '0001.md' could not be synced: \
                 input/output error",
            ),
        ] {
            assert_move_failure(
                &MoveFailure::RolledBack {
                    cause: MoveObstacle::FailedWrite(cause),
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_MOVE_UNDONE: no checklist item was moved, and \
                     0001.md and drafts/later.md are as they were: {named}. \
                     Correct that cause and run the move again."
                ),
            );
        }
    }

    const CHECK: &str = "Before you delete an item from one file, make \
                         sure that the other holds it.";

    fn unrestored(path: &str, found: FoundOnDisk) -> Unrestored {
        Unrestored {
            path: PathBuf::from(path),
            found,
            failed_write: None,
        }
    }

    fn assert_restore_incomplete(
        unrestored: Vec<Unrestored>,
        left: &str,
        advice: &str,
    ) {
        assert_restore_incomplete_after(
            MoveObstacle::FailedWrite(disk_full("0001.md")),
            "I/O error on '0001.md': disk full",
            unrestored,
            &format!("{left}\n{advice}"),
        );
    }

    fn assert_restore_incomplete_after(
        cause: MoveObstacle,
        named: &str,
        unrestored: Vec<Unrestored>,
        rest: &str,
    ) {
        assert_move_failure(
            &MoveFailure::RestoreIncomplete { cause, unrestored },
            exit_codes::UNRESOLVED,
            &format!(
                "Error: E_MOVE_RESTORE_INCOMPLETE: the move failed ({named}) \
                 and could not be undone:\n    {rest} {CHECK}"
            ),
        );
    }

    #[test]
    fn a_move_that_could_not_be_undone_names_what_stopped_it() {
        for (cause, named, source) in [
            (
                MoveObstacle::FailedWrite(not_durable("0001.md")),
                "the directory of '0001.md' could not be synced: \
                 input/output error",
                "0001.md is as it was.",
            ),
            (
                MoveObstacle::SourceChanged,
                "another program changed or removed 0001.md",
                "0001.md is as that program left it.",
            ),
        ] {
            assert_restore_incomplete_after(
                cause,
                named,
                vec![unrestored(FOLLOW_UP, FoundOnDisk::NewContent)],
                &format!(
                    "drafts/later.md holds what the move wrote\n{source} Look \
                     in drafts/later.md for a second copy of the items."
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
        ] {
            assert_restore_incomplete(
                vec![unrestored(FOLLOW_UP, found)],
                &format!("drafts/later.md {state}"),
                "0001.md is as it was. Look in drafts/later.md for a second \
                 copy of the items.",
            );
        }
    }

    #[test]
    fn an_undo_that_failed_says_why() {
        assert_restore_incomplete(
            vec![Unrestored {
                failed_write: Some(StoreError::Io {
                    path: FOLLOW_UP.to_owned(),
                    detail: "permission denied".to_owned(),
                }),
                ..unrestored(FOLLOW_UP, FoundOnDisk::NewContent)
            }],
            "drafts/later.md holds what the move wrote (putting it back \
             failed: I/O error on 'drafts/later.md': permission denied)",
            "0001.md is as it was. Look in drafts/later.md for a second copy \
             of the items.",
        );
    }

    #[test]
    fn a_source_left_changed_is_to_be_compared_with_the_follow_up() {
        assert_restore_incomplete(
            vec![
                unrestored(SOURCE, FoundOnDisk::NewContent),
                unrestored(FOLLOW_UP, FoundOnDisk::NewContent),
            ],
            "0001.md holds what the move wrote\n    \
             drafts/later.md holds what the move wrote",
            "The move wrote the items to drafts/later.md. Compare 0001.md \
             with it.",
        );
    }

    #[test]
    fn a_file_that_cannot_be_looked_into_is_to_be_recovered_first() {
        use FoundOnDisk::{Missing, NewContent, Unreadable};

        for (left, state, advice) in [
            (
                vec![unrestored(FOLLOW_UP, Missing)],
                "drafts/later.md is gone",
                "0001.md is as it was. Recover drafts/later.md first.",
            ),
            (
                vec![
                    unrestored(SOURCE, Unreadable),
                    unrestored(FOLLOW_UP, NewContent),
                ],
                "0001.md cannot be read\n    \
                 drafts/later.md holds what the move wrote",
                "The move wrote the items to drafts/later.md. Recover \
                 0001.md first.",
            ),
            (
                vec![
                    unrestored(SOURCE, Missing),
                    unrestored(FOLLOW_UP, Missing),
                ],
                "0001.md is gone\n    drafts/later.md is gone",
                "The move wrote the items to drafts/later.md. Recover \
                 0001.md and drafts/later.md first.",
            ),
        ] {
            assert_restore_incomplete(left, state, advice);
        }
    }

    #[test]
    fn a_follow_up_changed_during_the_move_is_to_be_cleared_of_the_copy() {
        assert_move_failure(
            &MoveFailure::FollowUpChanged,
            exit_codes::UNRESOLVED,
            "Error: E_FOLLOW_UP_CHANGED: another program changed or removed \
             drafts/later.md while checklist items of 0001.md were moved to it. \
             The move did not change 0001.md. If drafts/later.md holds a copy \
             of those items, delete it there. Then run the move again.",
        );
    }

    #[test]
    fn a_source_changed_during_the_move_is_kept_and_to_be_listed_again() {
        assert_move_failure(
            &MoveFailure::RolledBack {
                cause: MoveObstacle::SourceChanged,
            },
            exit_codes::UNRESOLVED,
            "Error: E_SOURCE_CHANGED: another program changed or removed \
             0001.md while its checklist items were moved. 0001.md is as that \
             program left it, and drafts/later.md is as it was. List the \
             checklists with `accelerator work checklists 0001.md` and run \
             the move again.",
        );
    }

    #[test]
    fn items_saved_over_after_the_move_are_given_as_they_were_written() {
        assert_move_failure(
            &MoveFailure::SavedOver {
                missing: vec![
                    "- [x] Lists the\n  matching items\n".to_owned(),
                    "- Is fast".to_owned(),
                ],
                is_back_in_source: false,
            },
            exit_codes::UNRESOLVED,
            "Error: E_MOVE_SAVED_OVER: another program changed or removed a \
             work item just after the move had written it. Nothing was put \
             back. drafts/later.md does not hold the items below as they \
             were moved to it from 0001.md. Add each one that neither file \
             holds in another form.\n\
             - [x] Lists the\n  matching items\n- Is fast",
        );
    }

    #[test]
    fn items_back_in_the_source_after_the_move_are_to_be_looked_for() {
        let cause = "Error: E_MOVE_SAVED_OVER: another program changed or \
                     removed a work item just after the move had written it. \
                     Nothing was put back. 0001.md holds moved items again, \
                     so other changes to it may be gone too. Delete there \
                     each one that drafts/later.md holds, and make those \
                     changes again.";
        for (missing, rest) in [
            (Vec::new(), ""),
            (
                vec!["- Is fast\n".to_owned()],
                " drafts/later.md does not hold the items below as they were \
                 moved to it from 0001.md. Add each one that neither file \
                 holds in another form.\n- Is fast",
            ),
        ] {
            assert_move_failure(
                &MoveFailure::SavedOver {
                    missing,
                    is_back_in_source: true,
                },
                exit_codes::UNRESOLVED,
                &format!("{cause}{rest}"),
            );
        }
    }
}
