//! What `work checklists` reports when it refuses to change checklist items, or
//! when a move of them fails.

use std::path::Path;

use corpus::checklists::ItemIndex;
use corpus::checklists::ItemReference;
use corpus::checklists::SectionProblem;
use corpus::StoreError;
use work::checklists::ChecklistRefusal;
use work::checklists::HeldItem;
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
            if matches!(
                (work_item, problem),
                (WorkItemRole::FollowUp, SectionProblem::NotFound { .. })
            ) {
                refusal.message.push_str("\nA move creates no section.");
            }
            refusal
        }
        ChecklistRefusal::NotFound(reference) => Refusal::from(format!(
            "E_CHECKLIST_ITEM_NOT_FOUND: {path} has no item `{reference}`. \
             `accelerator work checklists list {path}` gives the reference of \
             each."
        )),
        ChecklistRefusal::NoBox(reference) => Refusal::from(format!(
            "E_CHECKLIST_ITEM_NO_BOX: `{reference}` of {path} has no box. \
             Leave it out, or put `[ ]` after its list marker."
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
fn for_a_person(cause: String) -> Refusal {
    Refusal {
        code: exit_codes::UNRESOLVED,
        ..Refusal::from(cause)
    }
}

fn misplaced(heading: Option<&str>, edited: &Path) -> Refusal {
    let section = heading.map_or_else(
        || "the text above the first heading".to_owned(),
        |heading| format!("section '{heading}'"),
    );
    Refusal::from(format!(
        "E_CHECKLIST_ITEM_MISPLACED: after the change, {section} of {} would \
         not read back as expected. Look there, and at the items to be moved, \
         for an indented item, a code fence that is not closed, or a line \
         such as `---` without a blank line before it.",
        edited.display()
    ))
}

fn already_held(
    items: &[HeldItem],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let cases = items.iter().map(|held| {
        let HeldItem {
            item, text, copy, ..
        } = held;
        if held.is_same {
            format!("`{item}` is the same as `{copy}` there: {text}")
        } else {
            format!(
                "`{item}` differs from `{copy}` there in its box or other \
                 lines: {text}"
            )
        }
    });
    for_a_person(format!(
        "E_CHECKLIST_ITEM_DUPLICATE: {} already holds items to be moved from \
         {}:{}\nDelete there, by its text, each copy that is the same and that \
         an interrupted move left, and run the move again. Leave the other \
         items out, or merge them by hand.",
        follow_up.display(),
        source.display(),
        indented(cases)
    ))
}

pub fn checklists_changed(item: &Path, listed: &str) -> Refusal {
    let item = item.display();
    for_a_person(format!(
        "E_CHECKLISTS_CHANGED: the checklists of {item} no longer have the \
         state '{listed}'. List them again with `accelerator work checklists \
         list {item}`, and check what each reference names now."
    ))
}

pub fn item_is_link(item: &Path, target: &Path) -> Refusal {
    Refusal::from(format!(
        "E_ITEM_IS_LINK: {} is a symbolic link, which a change would replace. \
         Name {} instead.",
        item.display(),
        target.display()
    ))
}

pub fn follow_up_not_a_file(follow_up: &Path) -> Refusal {
    Refusal::from(format!(
        "E_FOLLOW_UP_NOT_FOUND: {} is not an existing file. Correct the path, \
         or create the work item first.",
        follow_up.display()
    ))
}

pub fn follow_up_not_an_item(follow_up: &Path) -> Refusal {
    Refusal::from(format!(
        "E_FOLLOW_UP_NOT_FOUND: {} is not a work item, as it has no \
         frontmatter that can be read. Correct that, or name another file.",
        follow_up.display()
    ))
}

pub fn follow_up_is_source(follow_up: &Path) -> Refusal {
    Refusal::from(format!(
        "E_FOLLOW_UP_IS_SOURCE: {} is the work item to move from. Name another \
         one after `--to`.",
        follow_up.display()
    ))
}

pub fn move_failure(
    failure: &MoveFailure,
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let (from, to) = (source.display(), follow_up.display());
    match failure {
        MoveFailure::RolledBack {
            cause: MoveObstacle::SourceChanged,
        } => for_a_person(format!(
            "E_SOURCE_CHANGED: another program changed or removed {from} \
             during the move. That change is kept, and {to} is as it was. List \
             the items again with `accelerator work checklists list {from}` \
             before you run the move again."
        )),
        MoveFailure::RolledBack {
            cause: MoveObstacle::FailedWrite(error),
        } => Refusal::from(format!(
            "E_MOVE_UNDONE: the move failed, and {from} and {to} are as they \
             were: {}. Correct that cause and run the move again.",
            failed_write(error)
        )),
        MoveFailure::RestoreIncomplete { cause, unrestored } => {
            restore_incomplete(cause, unrestored, source, follow_up)
        }
        MoveFailure::FollowUpChanged => for_a_person(format!(
            "E_FOLLOW_UP_CHANGED: another program changed or removed {to} \
             during the move, which did not change {from}. Delete any copy of \
             the items from {to}, and run the move again."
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
            " {source} holds moved items again: delete there each one that \
             {follow_up} holds."
        )
    } else {
        String::new()
    };
    let gone_from_follow_up = if missing.is_empty() {
        String::new()
    } else {
        format!(
            " {follow_up} lacks the items below as they were moved: add each \
             one that neither file holds."
        )
    };
    let lines: String = missing
        .iter()
        .flat_map(|item| ["\n", item.trim_end_matches(['\r', '\n'])])
        .collect();
    for_a_person(format!(
        "E_MOVE_SAVED_OVER: another program saved over the finished move, and \
         nothing was put back.{back_in_source}{gone_from_follow_up}{lines}"
    ))
}

fn restore_incomplete(
    cause: &MoveObstacle,
    unrestored: &[Unrestored],
    source: &Path,
    follow_up: &Path,
) -> Refusal {
    let (source, follow_up) = (source.display(), follow_up.display());
    let obstacle = match cause {
        MoveObstacle::FailedWrite(error) => failed_write(error),
        MoveObstacle::SourceChanged => {
            format!("another program changed or removed {source}")
        }
    };
    for_a_person(format!(
        "E_MOVE_RESTORE_INCOMPLETE: the move from {source} to {follow_up} \
         failed ({obstacle}), and this could not be undone:{}\nAn item can now \
         be in both files. Delete it from one only when the other holds it.",
        indented(unrestored.iter().map(left_as))
    ))
}

fn left_as(item: &Unrestored) -> String {
    let state = match item.found {
        FoundOnDisk::NewContent => "holds what the move wrote",
        FoundOnDisk::OriginalNotDurable => {
            "holds what it held before, but may not after a crash"
        }
        FoundOnDisk::SomethingElse => "was changed by another program",
        FoundOnDisk::Missing => "is gone",
        FoundOnDisk::Unreadable => "cannot be read",
    };
    let path = item.path.display();
    item.failed_write.as_ref().map_or_else(
        || format!("{path} {state}"),
        |error| {
            format!(
                "{path} {state} (putting it back failed: {})",
                failed_write(error)
            )
        },
    )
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

    fn assert_refusal(refusal: &ChecklistRefusal, code: u8, message: &str) {
        let refusal = checklist_refusal(
            refusal,
            Path::new(SOURCE),
            Some(Path::new(FOLLOW_UP)),
        );

        assert_eq!(refusal.message, format!("Error: {message}"));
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

    #[test]
    fn a_misplaced_section_is_named_with_the_likely_causes() {
        for (heading, section) in [
            (Some("Parity"), "section 'Parity'"),
            (None, "the text above the first heading"),
        ] {
            assert_refusal(
                &ChecklistRefusal::Misplaced {
                    work_item: WorkItemRole::FollowUp,
                    heading: heading.map(str::to_owned),
                },
                exit_codes::ERROR,
                &format!(
                    "E_CHECKLIST_ITEM_MISPLACED: after the change, {section} \
                     of drafts/later.md would not read back as expected. Look \
                     there, and at the items to be moved, for an indented \
                     item, a code fence that is not closed, or a line such as \
                     `---` without a blank line before it."
                ),
            );
        }
    }

    #[test]
    fn an_item_that_cannot_be_changed_is_named_with_what_to_do() {
        for (refusal, message) in [
            (
                ChecklistRefusal::NotFound(at("parity:3")),
                "E_CHECKLIST_ITEM_NOT_FOUND: 0001.md has no item `parity:3`. \
                 `accelerator work checklists list 0001.md` gives the \
                 reference of each.",
            ),
            (
                ChecklistRefusal::NoBox(at("parity:1")),
                "E_CHECKLIST_ITEM_NO_BOX: `parity:1` of 0001.md has no box. \
                 Leave it out, or put `[ ]` after its list marker.",
            ),
            (
                ChecklistRefusal::NestedMove(at("parity:3.1.2")),
                "E_CHECKLIST_ITEM_NESTED: `parity:3.1.2` of 0001.md is nested \
                 in another item, and moves only with that. Move `parity:3`, \
                 or edit the file by hand.",
            ),
        ] {
            assert_refusal(&refusal, exit_codes::ERROR, message);
        }
    }

    #[test]
    fn a_missing_section_names_the_work_item_that_lacks_it() {
        for (given, known, remedy) in [
            (
                "speed",
                ["parity", "two/notes"].as_slice(),
                ". Use one of the references it has:\n    parity\n    \
                 two/notes",
            ),
            ("Two/Notes", &["two/notes"], ". Use 'two/notes'."),
            (
                "speed",
                &[],
                ", and no heading that names one. Add a heading with that \
                 name.",
            ),
        ] {
            for (work_item, path, rest) in [
                (WorkItemRole::Source, SOURCE, ""),
                (
                    WorkItemRole::FollowUp,
                    FOLLOW_UP,
                    "\nA move creates no section.",
                ),
            ] {
                assert_refusal(
                    &ChecklistRefusal::Section {
                        work_item,
                        reference: reference(given),
                        problem: SectionProblem::NotFound {
                            known: known
                                .iter()
                                .copied()
                                .map(reference)
                                .collect(),
                        },
                    },
                    exit_codes::ERROR,
                    &format!(
                        "E_SECTION_NOT_FOUND: {path} has no section \
                         '{given}'{remedy}{rest}"
                    ),
                );
            }
        }
    }

    #[test]
    fn an_ambiguous_section_is_refused_with_each_that_it_fits() {
        let candidates = [(1, Some(reference("one/speed"))), (3, None)].map(
            |(line, reference)| SectionCandidate {
                heading: "Speed".to_owned(),
                line,
                reference,
            },
        );

        assert_refusal(
            &ChecklistRefusal::Section {
                work_item: WorkItemRole::FollowUp,
                reference: reference("speed"),
                problem: SectionProblem::Ambiguous {
                    candidates: candidates.to_vec(),
                },
            },
            exit_codes::ERROR,
            "E_SECTION_AMBIGUOUS: 'speed' fits several sections of \
             drafts/later.md. Use the reference of the one that is meant:\
             \n    one/speed: 'Speed' on line 1\
             \n    no reference until it is renamed: 'Speed' on line 3",
        );
    }

    #[test]
    fn a_document_that_cannot_be_read_names_the_work_item() {
        for (work_item, path) in [
            (WorkItemRole::Source, SOURCE),
            (WorkItemRole::FollowUp, FOLLOW_UP),
        ] {
            assert_refusal(
                &ChecklistRefusal::Unreadable {
                    work_item,
                    problem: UnreadableDocument::UnclosedFrontmatter,
                },
                exit_codes::ERROR,
                &format!(
                    "YAML frontmatter opened but not closed in {path}. Add a \
                     '---' line after the last frontmatter key."
                ),
            );
        }
    }

    #[test]
    fn only_an_identical_copy_in_the_follow_up_may_be_deleted() {
        let held = |item: &str, copy: &str, is_same| HeldItem {
            item: at(item),
            text: "Is fast".to_owned(),
            copy: at(copy),
            is_same,
        };

        assert_refusal(
            &ChecklistRefusal::AlreadyHeld(vec![
                held("parity:1", "later:7", true),
                held("parity:3", "later:8", false),
            ]),
            exit_codes::UNRESOLVED,
            "E_CHECKLIST_ITEM_DUPLICATE: drafts/later.md already holds items \
             to be moved from 0001.md:\
             \n    `parity:1` is the same as `later:7` there: Is fast\
             \n    `parity:3` differs from `later:8` there in its box or other \
             lines: Is fast\
             \nDelete there, by its text, each copy that is the same and that \
             an interrupted move left, and run the move again. Leave the other \
             items out, or merge them by hand.",
        );
    }

    fn disk_full() -> StoreError {
        StoreError::Io {
            path: SOURCE.to_owned(),
            detail: "disk full".to_owned(),
        }
    }

    fn not_durable() -> StoreError {
        StoreError::NotDurable {
            path: SOURCE.to_owned(),
            detail: "input/output error".to_owned(),
        }
    }

    fn assert_move_failure(failure: &MoveFailure, code: u8, message: &str) {
        let refusal =
            move_failure(failure, Path::new(SOURCE), Path::new(FOLLOW_UP));

        assert_eq!(refusal.message, format!("Error: {message}"));
        assert_eq!(refusal.code, code);
    }

    #[test]
    fn a_move_that_was_undone_names_its_cause() {
        for (error, named) in [
            (disk_full(), "I/O error on '0001.md': disk full"),
            (
                not_durable(),
                "the directory of '0001.md' could not be synced: \
                 input/output error",
            ),
        ] {
            assert_move_failure(
                &MoveFailure::RolledBack {
                    cause: MoveObstacle::FailedWrite(error),
                },
                exit_codes::ERROR,
                &format!(
                    "E_MOVE_UNDONE: the move failed, and 0001.md and \
                     drafts/later.md are as they were: {named}. Correct that \
                     cause and run the move again."
                ),
            );
        }
    }

    #[test]
    fn a_move_that_could_not_be_undone_names_what_each_file_holds() {
        let unrestored = |path: &str, found, failed_write| Unrestored {
            path: PathBuf::from(path),
            found,
            failed_write,
        };
        for (cause, unrestored, obstacle, left) in [
            (
                MoveObstacle::FailedWrite(disk_full()),
                vec![
                    unrestored(SOURCE, FoundOnDisk::SomethingElse, None),
                    unrestored(FOLLOW_UP, FoundOnDisk::NewContent, None),
                ],
                "I/O error on '0001.md': disk full",
                "0001.md was changed by another program\n    \
                 drafts/later.md holds what the move wrote",
            ),
            (
                MoveObstacle::FailedWrite(not_durable()),
                vec![
                    unrestored(
                        SOURCE,
                        FoundOnDisk::OriginalNotDurable,
                        Some(not_durable()),
                    ),
                    unrestored(FOLLOW_UP, FoundOnDisk::Unreadable, None),
                ],
                "the directory of '0001.md' could not be synced: \
                 input/output error",
                "0001.md holds what it held before, but may not after a crash \
                 (putting it back failed: the directory of '0001.md' could not \
                 be synced: input/output error)\n    drafts/later.md cannot be \
                 read",
            ),
            (
                MoveObstacle::SourceChanged,
                vec![unrestored(FOLLOW_UP, FoundOnDisk::Missing, None)],
                "another program changed or removed 0001.md",
                "drafts/later.md is gone",
            ),
        ] {
            assert_move_failure(
                &MoveFailure::RestoreIncomplete { cause, unrestored },
                exit_codes::UNRESOLVED,
                &format!(
                    "E_MOVE_RESTORE_INCOMPLETE: the move from 0001.md to \
                     drafts/later.md failed ({obstacle}), and this could not \
                     be undone:\n    {left}\nAn item can now be in both \
                     files. Delete it from one only when the other holds it."
                ),
            );
        }
    }

    #[test]
    fn a_work_item_changed_during_the_move_is_named_with_what_to_do() {
        for (failure, message) in [
            (
                MoveFailure::RolledBack {
                    cause: MoveObstacle::SourceChanged,
                },
                "E_SOURCE_CHANGED: another program changed or removed 0001.md \
                 during the move. That change is kept, and drafts/later.md is \
                 as it was. List the items again with `accelerator work \
                 checklists list 0001.md` before you run the move again.",
            ),
            (
                MoveFailure::FollowUpChanged,
                "E_FOLLOW_UP_CHANGED: another program changed or removed \
                 drafts/later.md during the move, which did not change \
                 0001.md. Delete any copy of the items from drafts/later.md, \
                 and run the move again.",
            ),
        ] {
            assert_move_failure(&failure, exit_codes::UNRESOLVED, message);
        }
    }

    #[test]
    fn items_saved_over_after_the_move_are_given_as_they_were_written() {
        let missing = vec![
            "- [x] Lists the\n  matching items\n".to_owned(),
            "- Is fast".to_owned(),
        ];
        let back = " 0001.md holds moved items again: delete there each one \
                    that drafts/later.md holds.";
        let gone =
            " drafts/later.md lacks the items below as they were moved: \
                    add each one that neither file holds.\n\
                    - [x] Lists the\n  matching items\n- Is fast";
        for (missing, is_back_in_source, rest) in [
            (missing.clone(), false, gone.to_owned()),
            (Vec::new(), true, back.to_owned()),
            (missing, true, format!("{back}{gone}")),
        ] {
            assert_move_failure(
                &MoveFailure::SavedOver {
                    missing,
                    is_back_in_source,
                },
                exit_codes::UNRESOLVED,
                &format!(
                    "E_MOVE_SAVED_OVER: another program saved over the \
                     finished move, and nothing was put back.{rest}"
                ),
            );
        }
    }
}
