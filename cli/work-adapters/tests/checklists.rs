//! What a change of checklist items does to the Markdown of the work items it
//! is made to.

use std::cell::Cell;

use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::ItemReference;
use corpus::checklists::SectionProblem;
use corpus::checklists::SectionReader;
use corpus::checklists::SectionReference;
use corpus::checklists::Sections;
use corpus::checklists::UnreadableDocument;
use corpus_adapters::checklists::MarkdownSections;
use work::checklists::mark_items;
use work::checklists::move_items;
use work::checklists::ChecklistRefusal;
use work::checklists::HeldItem;
use work::checklists::MovedItems;
use work::checklists::WorkItemDocuments;
use work::checklists::WorkItemRole;

fn at(reference: &str) -> ItemReference {
    reference
        .parse()
        .unwrap_or_else(|_| unreachable!("{reference} is no reference"))
}

fn section(reference: &str) -> SectionReference {
    reference
        .parse()
        .unwrap_or_else(|_| unreachable!("{reference} is no reference"))
}

fn all(references: &[&str]) -> Vec<ItemReference> {
    references.iter().copied().map(at).collect()
}

fn tick(
    document: &str,
    references: &[&str],
) -> Result<String, ChecklistRefusal> {
    mark_items(
        document,
        &all(references),
        BoxState::Ticked,
        &MarkdownSections,
    )
}

fn untick(
    document: &str,
    references: &[&str],
) -> Result<String, ChecklistRefusal> {
    mark_items(
        document,
        &all(references),
        BoxState::Unticked,
        &MarkdownSections,
    )
}

const ITEM: &str = "\
---
id: 0001 # unquoted
---
- [ ] Above every heading

# Search

- [ ] Sorts
  - [ ] by title
    - [x] in both directions
  - [ ] by author
- Has no box
- [x] Lists the
  matching items

## Speed\r

```
- [ ] example
```
* [ ] Sorts
  in a second

# ???

- [ ] Below a heading without a name";

#[test]
fn ticking_then_unticking_restores_every_byte() {
    for (references, changes) in [
        (["search:1"].as_slice(), ["- [ ] Sorts"].as_slice()),
        (&["search:1.1"], &["[ ] by title"]),
        (&["search:1.2"], &["[ ] by author"]),
        (&["speed:1"], &["* [ ] Sorts"]),
        (
            &["search/speed:1", "search:1.1", "search:1", "speed:1"],
            &["* [ ] Sorts", "- [ ] Sorts", "[ ] by title"],
        ),
    ] {
        let expected =
            changes.iter().fold(ITEM.to_owned(), |document, change| {
                document.replace(change, &change.replace("[ ]", "[x]"))
            });

        assert_eq!(tick(ITEM, references).as_ref(), Ok(&expected));
        assert_eq!(untick(&expected, references), Ok(ITEM.to_owned()));
    }
}

#[test]
fn a_box_already_in_the_wanted_state_is_left_alone() {
    let capital = ITEM.replace("[x]", "[X]");

    assert_eq!(
        tick(&capital, &["search:3", "search:1.1.1"]),
        Ok(capital.clone())
    );
    assert_eq!(untick(ITEM, &["search:1"]), Ok(ITEM.to_owned()));
}

#[test]
fn of_several_items_at_fault_the_first_named_is_refused() {
    let no_box = Err(ChecklistRefusal::NoBox(at("search:2")));
    let not_found = |missing| Err(ChecklistRefusal::NotFound(at(missing)));

    assert_eq!(tick(ITEM, &["search:1", "search:2", "search:9"]), no_box);
    assert_eq!(untick(ITEM, &["search:2"]), no_box);
    for missing in ["search:4", "search:1.3", "search:1.2.1", "search:3.1"] {
        assert_eq!(
            tick(ITEM, &["search:1", missing, "search:2"]),
            not_found(missing)
        );
    }
}

/// Reads the document faithfully once, then as `misread` changes it.
struct MisreadsTheChange<F> {
    misread: F,
    has_read: Cell<bool>,
}

impl<F: Fn(&mut Vec<HeadedSection>)> SectionReader for MisreadsTheChange<F> {
    fn read(&self, document: &str) -> Result<Sections, UnreadableDocument> {
        let sections = MarkdownSections.read(document)?;
        if !self.has_read.replace(true) {
            return Ok(sections);
        }
        let mut sections = sections.all().to_vec();
        (self.misread)(&mut sections);
        Ok(Sections::new(sections))
    }
}

fn assert_misplaced(
    misread: impl Fn(&mut Vec<HeadedSection>),
    heading: Option<&str>,
) {
    let reader = MisreadsTheChange {
        misread,
        has_read: Cell::new(false),
    };

    assert_eq!(
        mark_items(ITEM, &[at("search:1")], BoxState::Ticked, &reader),
        Err(ChecklistRefusal::Misplaced {
            work_item: WorkItemRole::Source,
            heading: heading.map(str::to_owned),
        })
    );
}

#[test]
fn an_item_that_does_not_read_back_as_expected_is_misplaced() {
    let misreadings: [fn(&mut Vec<ChecklistItem>); 10] = [
        |items| items[1].text.push_str("and more"),
        |items| items[2].tick_box = None,
        |items| items[1].span.end += 1,
        |items| items.truncate(2),
        |items| items.push(items[1].clone()),
        |items| items[0].nested.truncate(1),
        |items| items[0].nested[0].text.push_str("and more"),
        |items| items[0].nested[0].nested[0].tick_box = None,
        |items| items[0].nested[0].nested[0].span.start += 1,
        |items| {
            let deepest = items[0].nested[0].nested.remove(0);
            items[0].nested.insert(1, deepest);
        },
    ];

    for misread in misreadings {
        assert_misplaced(
            |sections| misread(&mut sections[1].items),
            Some("Search"),
        );
    }
}

#[test]
fn a_section_that_does_not_read_back_as_expected_is_misplaced() {
    type Misreading = fn(&mut Vec<HeadedSection>);
    let misreadings: [(Misreading, Option<&str>); 7] = [
        (|sections| sections[2].span.end -= 1, Some("Speed")),
        (|sections| sections[0].items[0].tick_box = None, None),
        (
            |sections| sections.insert(2, sections[1].clone()),
            Some("Speed"),
        ),
        (
            |sections| sections.push(sections[1].clone()),
            Some("Search"),
        ),
        (|sections| sections.truncate(3), Some("???")),
        (
            |sections| sections[2].headings[1].push_str(" it"),
            Some("Speed"),
        ),
        (
            |sections| {
                sections[2].headings.remove(0);
            },
            Some("Speed"),
        ),
    ];

    for (misread, heading) in misreadings {
        assert_misplaced(misread, heading);
    }
}

fn item(section: &str) -> String {
    format!(
        "---\nid: \"0001\"\n---\n# 0001: An item\n\n## Acceptance Criteria\n\
         \n{section}"
    )
}

/// A work item whose Acceptance Criteria heading is followed by `rest` at once.
fn headed(rest: &str) -> String {
    format!("---\nid: \"0002\"\n---\n\n## Acceptance Criteria{rest}")
}

fn documents(source: &str, follow_up: &str) -> WorkItemDocuments {
    WorkItemDocuments {
        source: source.to_owned(),
        follow_up: follow_up.to_owned(),
    }
}

fn moved_items(
    source: &str,
    follow_up: &str,
    references: &[&str],
    target: &str,
) -> Result<MovedItems, ChecklistRefusal> {
    move_items(
        &documents(source, follow_up),
        &all(references),
        &section(target),
        &MarkdownSections,
    )
}

fn moved_to(
    source: &str,
    follow_up: &str,
    references: &[&str],
    target: &str,
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    moved_items(source, follow_up, references, target).map(|moved| moved.after)
}

/// A move of the items at `indexes` between the sections of one name.
fn moved(
    source: &str,
    follow_up: &str,
    indexes: &[usize],
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    let references: Vec<_> = indexes
        .iter()
        .map(|index| format!("acceptance-criteria:{index}"))
        .collect();
    let references: Vec<_> = references.iter().map(String::as_str).collect();
    moved_to(source, follow_up, &references, "acceptance-criteria")
}

fn assert_moved(
    source: &str,
    follow_up: &str,
    indexes: &[usize],
    expected_source: &str,
    expected_follow_up: &str,
) {
    assert_eq!(
        moved(source, follow_up, indexes),
        Ok(documents(expected_source, expected_follow_up)),
        "moving {indexes:?} of {source:?} to {follow_up:?}"
    );
}

#[test]
fn every_line_of_an_item_moves_with_it() {
    let lines = "- [x] two\n  goes on\n  - [ ] nested\n\n    deeper\n";

    assert_moved(
        &item(&format!("- one\n{lines}- three\n\n## Next\n")),
        &item("- a\n\n## Next\n"),
        &[2],
        &item("- one\n- three\n\n## Next\n"),
        &item(&format!("- a\n{lines}\n## Next\n")),
    );
}

#[test]
fn taking_an_item_out_leaves_no_doubled_blank_line() {
    for (source, indexes, left) in [
        ("- a\n- b\n- c\n", vec![1], "- b\n- c\n"),
        ("- a\n- b\n- c\n", vec![2], "- a\n- c\n"),
        ("- a\n- b\n- c\n", vec![3], "- a\n- b\n"),
        ("- a\n- b\n\n## Next\n", vec![2], "- a\n\n## Next\n"),
        ("- a\n\n- b\n\n- c\n", vec![1], "- b\n\n- c\n"),
        ("- a\n\n- b\n\n- c\n", vec![2], "- a\n\n- c\n"),
        ("- a\n\n- b\n\n- c\n", vec![3], "- a\n\n- b\n\n"),
        ("- a\n\n- b\n\n## Next\n", vec![2], "- a\n\n## Next\n"),
        ("- a\n\n- b\n\n- c\n\n- d\n", vec![2, 3], "- a\n\n- d\n"),
        ("- a\n\n\n- b\n- c\n", vec![2], "- a\n\n\n- c\n"),
        ("- a\n\n- b\n\n\n- c\n", vec![2], "- a\n\n\n- c\n"),
        ("- a\n", vec![1], ""),
        ("- a\n\n## Next\n", vec![1], "## Next\n"),
    ] {
        assert_eq!(
            moved(&item(source), &item("- z\n"), &indexes)
                .map(|after| after.source),
            Ok(item(left)),
            "moving {indexes:?} of {source:?}"
        );
    }
}

#[test]
fn a_moved_item_keeps_the_blank_lines_around_its_new_place() {
    for (before, after) in [
        ("\n\n- a\n## Next\n", "\n\n- a\n- m\n## Next\n"),
        ("\n\n- a\n\n## Next\n", "\n\n- a\n- m\n\n## Next\n"),
        ("\n\n- a\n\n\n## Next\n", "\n\n- a\n- m\n\n\n## Next\n"),
        ("\n\n- a\n\nProse.\n", "\n\n- a\n- m\n\nProse.\n"),
        ("\n\n- a\n", "\n\n- a\n- m\n"),
        ("\n\n- a\n\n", "\n\n- a\n- m\n\n"),
        ("\n\n- a", "\n\n- a\n- m\n"),
        ("\n## Next\n", "\n\n- m\n\n## Next\n"),
        ("\n### Deeper\n\n- b\n", "\n\n- m\n\n### Deeper\n\n- b\n"),
        ("\n\n## Next\n", "\n\n- m\n\n## Next\n"),
        ("\n\n\n## Next\n", "\n\n- m\n\n\n## Next\n"),
        (
            "\n\nTo be agreed.\n## Next\n",
            "\n\nTo be agreed.\n\n- m\n\n## Next\n",
        ),
        (
            "\n\nTo be agreed.\n\n## Next\n",
            "\n\nTo be agreed.\n\n- m\n\n## Next\n",
        ),
        ("\nProse", "\nProse\n\n- m\n"),
        ("", "\n\n- m\n"),
        ("\n", "\n\n- m\n"),
        ("\n\n", "\n\n- m\n"),
    ] {
        for (source, index) in [("- m\n- n\n", 1), ("- n\n- m", 2)] {
            assert_moved(
                &item(source),
                &headed(before),
                &[index],
                &item("- n\n"),
                &headed(after),
            );
        }
    }
}

#[test]
fn a_file_may_end_in_a_nested_item_without_a_line_break() {
    let deep = "- [ ] a\n  - [ ] b\n    - [x] c";

    assert_moved(
        &item(&format!("- m\n{deep}")),
        &item("- z\n"),
        &[2],
        &item("- m\n"),
        &item(&format!("- z\n{deep}\n")),
    );
    assert_moved(
        &item("- m\n"),
        &item(deep),
        &[1],
        &item(""),
        &item(&format!("{deep}\n- m\n")),
    );
}

#[test]
fn moved_items_keep_the_order_of_the_source_whatever_their_texts() {
    assert_eq!(
        moved_items(
            "# Search\n\n- [ ] a\n- [ ] Same\n- [ ] c\n- [x] Same\n",
            "# Later\n\n- [ ] z\n",
            &["search:4", "search:2", "search:4"],
            "later"
        ),
        Ok(MovedItems {
            after: documents(
                "# Search\n\n- [ ] a\n- [ ] c\n",
                "# Later\n\n- [ ] z\n- [ ] Same\n- [x] Same\n"
            ),
            items: vec!["- [ ] Same\n".to_owned(), "- [x] Same\n".to_owned()],
        })
    );
}

#[test]
fn moved_lines_keep_their_endings_and_added_ones_take_the_follow_ups() {
    let crlf = |text: String| text.replace('\n', "\r\n");

    assert_moved(
        &crlf(item("- a\n  goes on\n\n- b\n")),
        &item("- z\n\n## Next\n"),
        &[1],
        &crlf(item("- b\n")),
        &item("- z\n- a\r\n  goes on\r\n\n## Next\n"),
    );
    assert_moved(
        &item("- a\n- b"),
        &crlf(headed("\n## Next\n")),
        &[1, 2],
        &item(""),
        &crlf(headed("\n\n- a")).replace("- a", "- a\n- b\r\n\r\n## Next\r\n"),
    );
    assert_moved(
        &item("- a\n- b\n"),
        &crlf(headed("\n\n- z")),
        &[1],
        &item("- b\n"),
        &format!("{}\r\n- a\n", crlf(headed("\n\n- z"))),
    );
}

#[test]
fn added_lines_take_the_ending_of_the_section_not_of_the_frontmatter() {
    let body = |section: &str| section.replace('\n', "\r\n");
    let head = "---\nid: \"0002\"\n---\n";

    assert_moved(
        &item("- a\n- b"),
        &format!("{head}{}", body("## Acceptance Criteria\n\n## Next\n")),
        &[2],
        &item("- a\n"),
        &format!(
            "{head}{}",
            body("## Acceptance Criteria\n\n- b\n\n## Next\n")
        ),
    );
    assert_moved(
        &item("- a\n- b\n"),
        &format!("{}## Acceptance Criteria", body(head)),
        &[2],
        &item("- a\n"),
        &format!("{}\r\n\r\n- b\n", body(head) + "## Acceptance Criteria"),
    );
}

#[test]
fn an_ordered_item_moves_after_a_bullet_list() {
    assert_moved(
        &item("1. a\n2. b\n3. c\n"),
        &item("- z\n"),
        &[3],
        &item("1. a\n2. b\n"),
        &item("- z\n3. c\n"),
    );
}

#[test]
fn a_nested_item_is_not_moved_by_itself() {
    for moves in [["search:1.2"].as_slice(), &["search:1", "search:1.2"]] {
        assert_eq!(
            moved_to(ITEM, "# Later\n", moves, "later"),
            Err(ChecklistRefusal::NestedMove(at("search:1.2")))
        );
    }
}

#[test]
fn a_move_that_would_not_read_back_names_the_section() {
    use WorkItemRole::{FollowUp, Source};

    for (items, rest, moved, work_item, heading) in [
        (
            "  - [ ] indented\n",
            "\n- a\n",
            "search:1",
            FollowUp,
            "Later",
        ),
        (
            "- first\n  - n\n",
            "\n1. a\n\n  Prose.\n",
            "search:1",
            FollowUp,
            "Later",
        ),
        (
            "- a\n",
            "\n```\nnever closed\n",
            "search:1",
            FollowUp,
            "Later",
        ),
        (
            "- a\n",
            "\n<!--\nnever closed\n",
            "search:1",
            FollowUp,
            "Later",
        ),
        (
            "- a\n",
            "  ## Swallowed\n\n- b\n",
            "search:1",
            FollowUp,
            "Later",
        ),
        (
            "- a\n - b\n  - would nest\n",
            "",
            "search:2",
            Source,
            "Search",
        ),
        (
            "Would be a heading.\n- a\n---\n",
            "",
            "search:1",
            Source,
            "Search",
        ),
    ] {
        assert_eq!(
            moved_to(
                &format!("# Search\n\n{items}"),
                &format!("# Later\n{rest}"),
                &[moved],
                "later"
            ),
            Err(ChecklistRefusal::Misplaced {
                work_item,
                heading: Some(heading.to_owned()),
            }),
            "{items:?} to {rest:?}"
        );
    }
}

#[test]
fn a_text_the_follow_up_holds_is_refused_and_compared() {
    let source = item("- [ ] new\n- [ ] a\n  - nested\n");
    for (held, is_same) in [
        ("- [ ] a\n  - nested\n", true),
        ("- [ ] a\n  - nested", true),
        ("- [ ] a\r\n  - nested\r\n", false),
        ("- [ ] a\n  - nested\r\n", true),
        ("- [ ] a\n  - nested\n\n## Next\n", true),
        ("- [x] a\n  - nested\n", false),
        ("- a\n  - nested\n", false),
        ("- [ ] a\n  - other\n", false),
        ("- [ ] a\n", false),
    ] {
        assert_eq!(
            moved(&source, &item(&format!("- z\n{held}")), &[1, 2]),
            Err(ChecklistRefusal::AlreadyHeld(vec![HeldItem {
                item: at("acceptance-criteria:2"),
                text: "a".to_owned(),
                copy: at("acceptance-criteria:2"),
                is_same,
            }])),
            "{held:?}"
        );
    }
}

#[test]
fn every_item_the_follow_up_holds_is_reported() {
    let refusal =
        moved(&item("- a\n- b\n- c\n"), &item("- c\n- a\n"), &[3, 2, 1]);

    let Err(ChecklistRefusal::AlreadyHeld(items)) = refusal else {
        unreachable!("{refusal:?}");
    };
    let pairs: Vec<_> = items
        .iter()
        .map(|held| (&*held.text, held.copy.index.to_string()))
        .collect();
    assert_eq!(pairs, [("a", "2".to_owned()), ("c", "1".to_owned())]);
}

#[test]
fn a_text_in_another_section_of_the_follow_up_is_no_copy() {
    let follow_up = "# Later\n\n- [ ] a\n\n# Release\n\n- [ ] Tests pass\n";

    assert_eq!(
        moved_to(
            "# Search\n\n- [ ] Tests pass\n",
            follow_up,
            &["search:1"],
            "later",
        ),
        Ok(documents(
            "# Search\n\n",
            &follow_up.replace("- [ ] a\n", "- [ ] a\n- [ ] Tests pass\n"),
        ))
    );
}

#[test]
fn a_refusal_names_the_work_item_whose_section_it_is_about() {
    let not_found = |work_item, reference, known| {
        Err(ChecklistRefusal::Section {
            work_item,
            reference: section(reference),
            problem: SectionProblem::NotFound {
                known: vec![section(known)],
            },
        })
    };
    for (source, follow_up, refusal) in [
        (
            ITEM,
            "# Then\n",
            not_found(WorkItemRole::FollowUp, "later", "then"),
        ),
        (
            "# Found\n",
            "# Later\n",
            not_found(WorkItemRole::Source, "search", "found"),
        ),
        (
            ITEM,
            "---\n",
            Err(ChecklistRefusal::Unreadable {
                work_item: WorkItemRole::FollowUp,
                problem: UnreadableDocument::UnclosedFrontmatter,
            }),
        ),
    ] {
        assert_eq!(
            moved_to(source, follow_up, &["search:1"], "later"),
            refusal
        );
    }
}

#[test]
fn items_of_two_sections_move_into_one_of_another_name() {
    let source = "# Search\n\n## Parity\n\n- [ ] p1\n- Sorts:\n  - [x] p2\n\n\
                  ## Speed\n\n- [ ] s1\n\n## Notes\n\nNone.\n";
    let follow_up = "# Later\n\n- [ ] in later\n\n## Exports\n\n- [ ] a\n\n\
                     ### Deeper\n\n- [ ] deep\n\n## Notes\n";

    assert_eq!(
        moved_to(
            source,
            follow_up,
            &["speed:1", "parity:2", "search/speed:1"],
            "exports"
        ),
        Ok(documents(
            "# Search\n\n## Parity\n\n- [ ] p1\n\n## Speed\n\n## Notes\n\n\
             None.\n",
            &follow_up.replace(
                "- [ ] a\n",
                "- [ ] a\n- Sorts:\n  - [x] p2\n- [ ] s1\n"
            ),
        ))
    );
}

#[test]
fn an_item_moves_to_the_second_of_two_headings_of_one_name() {
    let source = "# Search\n\n- [ ] m\n";
    let follow_up = "# Same\n\n- a\n\n# Same\n\n- b\n";

    assert_eq!(
        moved_to(source, follow_up, &["search:1"], "same/2"),
        Ok(documents("# Search\n\n", &format!("{follow_up}- [ ] m\n")))
    );
    assert!(matches!(
        moved_to(source, follow_up, &["search:1"], "same"),
        Err(ChecklistRefusal::Section {
            work_item: WorkItemRole::FollowUp,
            problem: SectionProblem::Ambiguous { candidates },
            ..
        }) if candidates.len() == 2
    ));
}
