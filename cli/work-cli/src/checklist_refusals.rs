//! What `work checklists` reports when it refuses to change checklist items, or
//! when a move of them fails.

use std::path::Path;

use corpus::checklists::BoxState;
use corpus::checklists::ItemIndex;
use corpus::checklists::ItemReference;
use corpus::checklists::SectionProblem;
use corpus::StoreError;
use work::checklists::ChecklistRefusal;
use work::checklists::HeldItem;
use work::checklists::NamedItem;
use work::checklists::WorkItemRole;
use work_adapters::item_changes::FoundOnDisk;
use work_adapters::item_changes::MoveFailure;
use work_adapters::item_changes::MoveObstacle;
use work_adapters::item_changes::Unrestored;

use crate::checklists::indented;
use crate::checklists::section_refusal;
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
        ChecklistRefusal::Section {
            work_item,
            reference,
            problem,
        } => {
            let mut refusal =
                section_refusal(reference, problem, in_role(work_item));
            let has_sections = matches!(
                problem,
                SectionProblem::NotFound { known } if !known.is_empty()
            );
            if has_sections && *work_item == WorkItemRole::FollowUp {
                refusal.message.push_str(
                    "\nA move creates no section: add a heading only if no \
                     section there is the one meant.",
                );
            }
            refusal
        }
        ChecklistRefusal::NotFound(reference) => Refusal::from(format!(
            "E_CHECKLIST_ITEM_NOT_FOUND: {path} has no item `{reference}`. \
             `accelerator work checklists list {path}` gives the reference of \
             each."
        )),
        ChecklistRefusal::NoBox(item) => Refusal::from(format!(
            "E_CHECKLIST_ITEM_NO_BOX: item \"{}\" of {path} has no box to \
             tick or untick. Leave it out, or put `[ ]` after its list marker. \
             Items inside it have references of their own.",
            described(item)
        )),
        ChecklistRefusal::NestedMove(reference) => {
            let around = ItemReference {
                index: ItemIndex(reference.index.0[..1].to_vec()),
                ..reference.clone()
            };
            Refusal::from(format!(
                "E_CHECKLIST_ITEM_NESTED: `{reference}` of {path} is nested in \
                 another item, and moves only with that. Move `{around}`, or \
                 edit the file by hand."
            ))
        }
        ChecklistRefusal::AlreadyHeld(items) => {
            already_held(items, source, in_role(&WorkItemRole::FollowUp))
        }
        ChecklistRefusal::Misplaced { work_item, heading } => {
            misplaced(heading.as_deref(), in_role(work_item))
        }
    }
}

/// A refusal after which a person has to look at the work items again.
fn for_a_person(cause: &str) -> Refusal {
    Refusal {
        code: exit_codes::UNRESOLVED,
        ..Refusal::from(cause.to_owned())
    }
}

fn list_again(work_item: &Path) -> String {
    format!(
        "List the checklists with `accelerator work checklists list {}`",
        work_item.display()
    )
}

fn misplaced(heading: Option<&str>, edited: &Path) -> Refusal {
    let section = heading.map_or_else(
        || "text above the first heading".to_owned(),
        |heading| format!("section '{heading}'"),
    );
    Refusal::from(format!(
        "E_CHECKLIST_ITEM_MISPLACED: after the change, the {section} of {} \
         would not read back as expected. Look there, and at the items to be \
         moved, for an item that is indented, a code fence that is not \
         closed, or a line such as `---` without a blank line before it.",
        edited.display()
    ))
}

fn already_held(
    items: &[HeldItem],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let follow_up = follow_up.display();
    let cases = items.iter().map(|held| {
        let (item, copy) = (described(&held.item), &held.copy);
        if held.is_same {
            format!("\"{item}\" is `{copy}` there, the same in every line")
        } else {
            format!(
                "\"{item}\" has the text of `{copy}` there, but its box or \
                 its other lines differ"
            )
        }
    });
    let deletion = items.iter().find(|held| held.is_same).map(|held| {
        format!(
            "If an interrupted move left the identical copies, delete each of \
             them from section `{}` of {follow_up} by its text, and run the \
             move again. If not, leave those items out.",
            held.copy.section
        )
    });
    let comparison = items.iter().any(|held| !held.is_same).then(|| {
        "Compare each item that differs with its copy, and merge them by hand."
            .to_owned()
    });
    let advice: Vec<_> = deletion.into_iter().chain(comparison).collect();
    for_a_person(&format!(
        "E_CHECKLIST_ITEM_DUPLICATE: {follow_up} already holds items to be \
         moved from {}:{}\n{}",
        source.display(),
        indented(cases),
        advice.join(" ")
    ))
}

fn described(item: &NamedItem) -> String {
    let tick_box = match item.state {
        Some(BoxState::Ticked) => "[x] ",
        Some(BoxState::Unticked) => "[ ] ",
        None => "",
    };
    format!("{} {tick_box}{}", item.reference, item.text)
}

pub fn checklists_changed(item: &Path, listed: &str) -> Refusal {
    let item = item.display();
    for_a_person(&format!(
        "E_CHECKLISTS_CHANGED: the checklists of {item} have changed since \
         they were listed with the state '{listed}'. Nothing was changed. List \
         them again with `accelerator work checklists list {item}`, and check \
         what each reference names before you run this again."
    ))
}

pub fn item_is_link(item: &Path, target: &Path) -> Refusal {
    Refusal::from(format!(
        "E_ITEM_IS_LINK: {} is a symbolic link, so a change of its \
         checklists would replace the link and not reach the file. Name {} \
         instead.",
        item.display(),
        target.display()
    ))
}

pub fn follow_up_not_a_file(source: &Path, follow_up: &Path) -> Refusal {
    Refusal::from(format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move checklist items of {}: {} is not an \
         existing file. Correct the path (a relative one starts at the \
         working directory), or create the item first.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_not_an_item(source: &Path, follow_up: &Path) -> Refusal {
    Refusal::from(format!(
        "E_FOLLOW_UP_NOT_FOUND: cannot move checklist items of {}: {} has no \
         frontmatter, so it is not a work item. Name another file.",
        source.display(),
        follow_up.display()
    ))
}

pub fn follow_up_is_source(source: &Path, follow_up: &Path) -> Refusal {
    Refusal::from(format!(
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
    Refusal::from(format!(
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
        } => Refusal::from(format!(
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

#[cfg(test)]
mod tests {
    use std::path::PathBuf;

    use corpus::checklists::SectionCandidate;
    use corpus::checklists::SectionReference;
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

    fn at(text: &str) -> ItemReference {
        text.parse()
            .unwrap_or_else(|_| unreachable!("{text} is no reference"))
    }

    fn named_item(
        reference: &str,
        state: Option<BoxState>,
        text: &str,
    ) -> NamedItem {
        NamedItem {
            reference: at(reference),
            text: text.to_owned(),
            state,
        }
    }

    #[test]
    fn a_misplaced_section_is_named_with_the_likely_causes() {
        for (heading, section) in [
            (Some("Acceptance Criteria"), "section 'Acceptance Criteria'"),
            (None, "text above the first heading"),
        ] {
            assert_refusal(
                &ChecklistRefusal::Misplaced {
                    work_item: WorkItemRole::FollowUp,
                    heading: heading.map(str::to_owned),
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_CHECKLIST_ITEM_MISPLACED: after the change, the \
                     {section} of drafts/later.md would not read back as \
                     expected. Look there, and at the items to be moved, for \
                     an item that is indented, a code fence that is not \
                     closed, or a line such as `---` without a blank line \
                     before it."
                ),
            );
        }
    }

    #[test]
    fn an_item_without_a_box_is_named_with_what_to_do() {
        assert_refusal(
            &ChecklistRefusal::NoBox(named_item("parity:1", None, "Group")),
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_NO_BOX: item \"parity:1 Group\" of \
             0001.md has no box to tick or untick. Leave it out, or put \
             `[ ]` after its list marker. Items inside it have references of \
             their own.",
        );
    }

    #[test]
    fn a_nested_item_to_move_is_named_with_the_one_that_can() {
        assert_refusal(
            &ChecklistRefusal::NestedMove(at("parity:3.1.2")),
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_NESTED: `parity:3.1.2` of 0001.md is \
             nested in another item, and moves only with that. Move \
             `parity:3`, or edit the file by hand.",
        );
    }

    #[test]
    fn an_item_that_is_not_there_says_where_to_look() {
        assert_refusal(
            &ChecklistRefusal::NotFound(at("parity:3")),
            exit_codes::ERROR,
            "Error: E_CHECKLIST_ITEM_NOT_FOUND: 0001.md has no item \
             `parity:3`. `accelerator work checklists list 0001.md` gives the \
             reference of each.",
        );
    }

    #[test]
    fn a_missing_section_names_the_work_item_that_lacks_it() {
        let missing = |work_item, given: &str, known: &[&str]| {
            ChecklistRefusal::Section {
                work_item,
                reference: reference(given),
                problem: SectionProblem::NotFound {
                    known: known.iter().copied().map(reference).collect(),
                },
            }
        };

        assert_refusal(
            &missing(WorkItemRole::Source, "speed", &["parity", "two/notes"]),
            exit_codes::ERROR,
            "Error: E_SECTION_NOT_FOUND: 0001.md has no section 'speed'. Use \
             one of the references it has:\n    parity\n    two/notes",
        );
        assert_refusal(
            &missing(WorkItemRole::FollowUp, "speed", &["parity", "two/notes"]),
            exit_codes::ERROR,
            "Error: E_SECTION_NOT_FOUND: drafts/later.md has no section \
             'speed'. Use one of the references it has:\
             \n    parity\n    two/notes\n\
             A move creates no section: add a heading only if no section there \
             is the one meant.",
        );
        assert_refusal(
            &missing(WorkItemRole::FollowUp, "speed", &[]),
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
                "\nA move creates no section: add a heading only if no section \
                 there is the one meant.",
            ),
        ] {
            assert_refusal(
                &missing(work_item, "Two/Notes", &["parity", "two/notes"]),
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
            let candidates = [(1, Some(reference("one/speed"))), (3, None)]
                .map(|(line, reference)| SectionCandidate {
                    heading: "Speed".to_owned(),
                    line,
                    reference,
                });

            assert_refusal(
                &ChecklistRefusal::Section {
                    work_item,
                    reference: reference("speed"),
                    problem: SectionProblem::Ambiguous {
                        candidates: candidates.to_vec(),
                    },
                },
                exit_codes::ERROR,
                &format!(
                    "Error: E_SECTION_AMBIGUOUS: 'speed' fits several \
                     sections of {path}:\n    one/speed: 'Speed' on line 1\
                     \n    no reference: 'Speed' on line 3\nUse the reference \
                     of the one that is meant. To change one without a \
                     reference, give its heading another name."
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
    fn only_an_identical_copy_in_the_follow_up_may_be_deleted() {
        let held = |item: &str, copy: &str, is_same| HeldItem {
            item: named_item(item, Some(BoxState::Unticked), "Text"),
            copy: at(copy),
            is_same,
        };
        let deletion = "If an interrupted move left the identical copies, \
                        delete each of them from section `later` of \
                        drafts/later.md by its text, and run the move again. \
                        If not, leave those items out.";
        let comparison = "Compare each item that differs with its copy, and \
                          merge them by hand.";
        let same =
            "\n    \"parity:1 [ ] Text\" is `later:7` there, the same in \
                    every line";
        let differs = "\n    \"parity:3 [ ] Text\" has the text of `later:8` \
                       there, but its box or its other lines differ";
        for (items, rest) in [
            (
                vec![
                    held("parity:1", "later:7", true),
                    held("parity:1", "later:7", true),
                ],
                format!("{same}{same}\n{deletion}"),
            ),
            (
                vec![held("parity:3", "later:8", false)],
                format!("{differs}\n{comparison}"),
            ),
            (
                vec![
                    held("parity:1", "later:7", true),
                    held("parity:3", "later:8", false),
                ],
                format!("{same}{differs}\n{deletion} {comparison}"),
            ),
        ] {
            assert_refusal(
                &ChecklistRefusal::AlreadyHeld(items),
                exit_codes::UNRESOLVED,
                &format!(
                    "Error: E_CHECKLIST_ITEM_DUPLICATE: drafts/later.md \
                     already holds items to be moved from 0001.md:{rest}"
                ),
            );
        }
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
             checklists with `accelerator work checklists list 0001.md` and run \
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
