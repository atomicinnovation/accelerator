//! How a change of checklist items leaves the Markdown of the work items it
//! is made to.

use corpus::checklists::SectionReader as _;
use corpus::checklists::SectionReference;
use corpus_adapters::checklists::MarkdownSections;
use work::checklists::change_checklists;
use work::checklists::move_items;
use work::checklists::BoxChanges;
use work::checklists::ChecklistRefusal;
use work::checklists::HeadingChange;
use work::checklists::ItemNaming;
use work::checklists::ItemReference;
use work::checklists::MisplacedPart;
use work::checklists::MoveRequest;
use work::checklists::SectionName;
use work::checklists::WorkItemDocuments;
use work::checklists::WorkItemRole;

fn item(section: &str) -> String {
    format!(
        "---\nid: \"0001\"\n---\n# 0001: An item\n\n## Acceptance Criteria\n\
         \n{section}"
    )
}

fn ticked(
    document: &str,
    item: ItemReference,
) -> Result<String, ChecklistRefusal> {
    let changes = BoxChanges {
        ticks: vec![item],
        unticks: Vec::new(),
    };
    change_checklists(document, &changes, &MarkdownSections)
}

fn unticked(
    document: &str,
    item: ItemReference,
) -> Result<String, ChecklistRefusal> {
    let changes = BoxChanges {
        ticks: Vec::new(),
        unticks: vec![item],
    };
    change_checklists(document, &changes, &MarkdownSections)
}

#[test]
fn ticking_then_unticking_restores_every_byte() {
    let document = "---\nid: 0001 # unquoted\n---\n\n## Acceptance Criteria\n\
         \n### Searching\n\n- [ ] one\n  - [ ] nested\n\n\n### Listing\r\n\n\
         ```\n- [ ] example\n```\n* [ ] two\n  wrapped\n  * [ ] two\n\n\
         ## Next\n\n- [ ] other";
    for (section, before, after) in [
        ("listing", "* [ ] two\n  wrapped", "* [x] two\n  wrapped"),
        ("next", "- [ ] other", "- [x] other"),
    ] {
        let changed = ticked(document, numbered(section, 1));

        assert_eq!(changed, Ok(document.replace(before, after)));
        assert_eq!(
            changed.and_then(|changed| {
                unticked(&changed, numbered(section, 1))
            }),
            Ok(document.to_owned())
        );
    }
}

fn reference(text: &str) -> SectionReference {
    text.parse()
        .unwrap_or_else(|_| unreachable!("{text:?} is no reference"))
}

fn numbered(section: &str, number: usize) -> ItemReference {
    ItemReference {
        section: reference(section),
        item: ItemNaming::Number(number),
    }
}

fn numbers(numbers: &[usize]) -> Vec<ItemReference> {
    numbers
        .iter()
        .map(|number| numbered("acceptance-criteria", *number))
        .collect()
}

fn moved(
    source: &str,
    follow_up: &str,
    moves: &[usize],
    ticks: &[usize],
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    move_items(
        &WorkItemDocuments {
            source: source.to_owned(),
            follow_up: follow_up.to_owned(),
        },
        &MoveRequest {
            moves: numbers(moves),
            target: reference("acceptance-criteria"),
            changes: BoxChanges {
                ticks: numbers(ticks),
                unticks: Vec::new(),
            },
        },
        &MarkdownSections,
    )
}

fn assert_moved(
    source: &str,
    follow_up: &str,
    moves: &[usize],
    expected_source: &str,
    expected_follow_up: &str,
) {
    assert_eq!(
        moved(source, follow_up, moves, &[]),
        Ok(WorkItemDocuments {
            source: expected_source.to_owned(),
            follow_up: expected_follow_up.to_owned(),
        }),
        "moving {moves:?} of {source:?} to {follow_up:?}"
    );
}

/// A work item whose Acceptance Criteria heading is followed by `rest` at once.
fn headed(rest: &str) -> String {
    format!("---\nid: \"0002\"\n---\n\n## Acceptance Criteria{rest}")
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
fn a_moved_item_goes_under_the_named_heading_before_its_first_subheading() {
    assert_moved(
        &item("- no box\n"),
        &item("- a\n\nProse.\n\n### One\n\n- b\n\n### Two\n\n- c\n"),
        &[1],
        &item(""),
        &item(
            "- a\n- no box\n\nProse.\n\n### One\n\n- b\n\n### Two\n\n\
             - c\n",
        ),
    );
}

#[test]
fn taking_an_item_out_leaves_no_doubled_blank_line() {
    for (source, moves, left) in [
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
            moved(&item(source), &item("- z\n"), &moves, &[])
                .map(|after| after.source),
            Ok(item(left)),
            "moving {moves:?} of {source:?}"
        );
    }
}

#[test]
fn a_moved_item_keeps_the_blank_lines_around_its_new_place() {
    for (before, after) in [
        ("\n\n- a\n## Next\n", "\n\n- a\n- m\n## Next\n"),
        ("\n\n- a\n\n## Next\n", "\n\n- a\n- m\n\n## Next\n"),
        ("\n\n- a\n\n\n## Next\n", "\n\n- a\n- m\n\n\n## Next\n"),
        ("\n\n- a\n", "\n\n- a\n- m\n"),
        ("\n\n- a\n\n", "\n\n- a\n- m\n\n"),
        ("\n\n- a", "\n\n- a\n- m\n"),
        ("\n## Next\n", "\n\n- m\n\n## Next\n"),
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
        for source in ["- m\n- n\n", "- n\n- m"] {
            let number = if source.starts_with("- m") { 1 } else { 2 };
            assert_moved(
                &item(source),
                &headed(before),
                &[number],
                &item("- n\n"),
                &headed(after),
            );
        }
    }
}

#[test]
fn moved_items_keep_their_order_whatever_the_request_order() {
    assert_moved(
        &item("- [ ] a\n- [ ] b\n- [ ] c\n- [x] d\n- [ ] e\n"),
        &item("- [ ] z\n"),
        &[4, 2],
        &item("- [ ] a\n- [ ] c\n- [ ] e\n"),
        &item("- [ ] z\n- [ ] b\n- [x] d\n"),
    );
}

#[test]
fn numbers_of_a_move_and_a_tick_both_count_from_the_file_as_it_was() {
    assert_eq!(
        moved(
            &item("- [ ] a\n- [ ] b\n- [ ] c\n"),
            &item("- [ ] z\n"),
            &[2],
            &[3]
        ),
        Ok(WorkItemDocuments {
            source: item("- [ ] a\n- [x] c\n"),
            follow_up: item("- [ ] z\n- [ ] b\n"),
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
fn a_move_that_would_not_read_back_names_the_item_out_of_place() {
    for (source, follow_up, text) in [
        ("  - [ ] indented\n", item("- a\n"), "indented"),
        ("- first\n  - n\n", item("1. a\n\n  Prose.\n"), "first"),
        ("- a\n", item("```\nnever closed\n"), "a"),
        ("- a\n", item("<!--\nnever closed\n"), "a"),
    ] {
        let refusal = moved(&item(source), &follow_up, &[1], &[]);

        let Err(ChecklistRefusal::Misplaced {
            work_item: WorkItemRole::FollowUp,
            part: Some(MisplacedPart::Item(item)),
        }) = &refusal
        else {
            unreachable!("{source:?} gave {refusal:?}");
        };
        assert_eq!(item.work_item, WorkItemRole::Source);
        assert_eq!(item.item.text, text);
    }
}

#[test]
fn an_item_that_stays_is_not_nested_by_the_removal_of_another() {
    let refusal = moved(&item("- a\n - b\n  - c\n"), &item("- z\n"), &[2], &[]);

    let Err(ChecklistRefusal::Misplaced {
        work_item: WorkItemRole::Source,
        part: Some(MisplacedPart::Item(item)),
    }) = &refusal
    else {
        unreachable!("{refusal:?}");
    };
    assert_eq!(item.work_item, WorkItemRole::Source);
    assert_eq!((item.item.number, &*item.item.text), (3, "c"));
}

#[test]
fn an_item_the_follow_up_holds_is_compared_line_by_line() {
    let source = item("- [ ] a\n  - nested\n");
    for (held, same) in [
        ("- [ ] a\n  - nested\n", true),
        ("- [ ] a\n  - nested", true),
        ("- [ ] a\n  - nested\n\n## Next\n", true),
        ("- [x] a\n  - nested\n", false),
        ("- a\n  - nested\n", false),
        ("- [ ] a\n  - other\n", false),
        ("- [ ] a\n", false),
    ] {
        let refusal = moved(&source, &item(held), &[1], &[]);

        let Err(ChecklistRefusal::AlreadyHeld { items }) = &refusal else {
            unreachable!("{held:?} gave {refusal:?}");
        };
        let compared: Vec<_> = items.iter().map(|held| held.is_same).collect();
        assert_eq!(compared, [same], "{held:?}");
    }
}

/// A move of items of the sections named, to `target`.
fn moved_to(
    source: &str,
    follow_up: &str,
    moves: &[(&str, usize)],
    target: &str,
) -> Result<WorkItemDocuments, ChecklistRefusal> {
    move_items(
        &WorkItemDocuments {
            source: source.to_owned(),
            follow_up: follow_up.to_owned(),
        },
        &MoveRequest {
            moves: moves
                .iter()
                .map(|(section, number)| numbered(section, *number))
                .collect(),
            target: reference(target),
            changes: BoxChanges::default(),
        },
        &MarkdownSections,
    )
}

fn documents(source: &str, follow_up: &str) -> WorkItemDocuments {
    WorkItemDocuments {
        source: source.to_owned(),
        follow_up: follow_up.to_owned(),
    }
}

/// Ticks and unticks each unticked item of `document` by its place in it.
fn assert_every_box_is_found(document: &str) {
    let sections = MarkdownSections
        .read(document)
        .unwrap_or_else(|_| unreachable!("{document:?} is not read"));
    for (index, section) in sections.all().iter().enumerate() {
        let name = sections
            .reference_of(index)
            .unwrap_or_else(|| unreachable!("no name for {section:?}"))
            .to_string();
        for (at, item) in section.items.iter().enumerate() {
            let place = || numbered(&name, at + 1);
            let line = &document[item.span.clone()];
            let changed = ticked(document, place());
            assert_eq!(
                changed,
                Ok(document.replace(line, &line.replacen("[ ]", "[x]", 1)))
            );
            assert_eq!(
                changed.and_then(|changed| unticked(&changed, place())),
                Ok(document.to_owned())
            );
        }
    }
}

#[test]
fn items_of_two_sections_move_into_one_of_another_name() {
    let source = "# Search\n\n## Parity\n\n- [ ] p1\n- [x] p2\n\n## Speed\n\n\
                  - [ ] s1\n\n## Notes\n\nNone.\n";
    let follow_up =
        "# Later\n\n## Acceptance Criteria\n\n- [ ] a\n\n## Notes\n";

    let after = moved_to(
        source,
        follow_up,
        &[("speed", 1), ("parity", 2)],
        "acceptance-criteria",
    );

    assert_eq!(
        after,
        Ok(documents(
            "# Search\n\n## Parity\n\n- [ ] p1\n\n## Speed\n\n## Notes\n\nNone.\n",
            "# Later\n\n## Acceptance Criteria\n\n- [ ] a\n- [x] p2\n- [ ] s1\n\n\
             ## Notes\n",
        ))
    );
}

#[test]
fn a_moved_item_joins_the_section_it_is_sent_to_and_no_other() {
    let follow_up = "# One\n\n- [ ] in one\n\n## Two\n\n- [ ] in two\n\n\
                     # Three\n\n- [ ] in three\n";
    for (target, last) in [
        ("one", "- [ ] in one\n"),
        ("two", "- [ ] in two\n"),
        ("three", "- [ ] in three\n"),
    ] {
        let after = moved_to(
            "# Search\n\n- [ ] m\n",
            follow_up,
            &[("search", 1)],
            target,
        );

        let expected = follow_up.replace(last, &format!("{last}- [ ] m\n"));
        assert_eq!(after, Ok(documents("# Search\n\n", &expected)));
        assert_every_box_is_found(&expected);
    }
}

#[test]
fn an_item_moves_into_an_empty_section_above_a_deeper_heading() {
    for blank_lines in ["", "\n", "\n\n"] {
        let after = moved_to(
            "# Search\n\n- [ ] m\n",
            &format!("# Later\n{blank_lines}## Deeper\n\n- [ ] deep\n"),
            &[("search", 1)],
            "later",
        );

        let kept = if blank_lines.is_empty() {
            "\n"
        } else {
            blank_lines
        };
        let expected =
            format!("# Later\n\n- [ ] m\n{kept}## Deeper\n\n- [ ] deep\n");
        assert_eq!(
            after.map(|after| after.follow_up),
            Ok(expected.clone()),
            "{blank_lines:?}"
        );
        assert_every_box_is_found(&expected);
    }
}

#[test]
fn a_section_emptied_between_two_others_keeps_its_heading() {
    let source =
        "# One\n\n- [ ] in one\n\n# Two\n\n- [ ] in two\n\n# Three\n\n\
                  - [ ] in three\n";

    let after = moved_to(source, "# Later\n", &[("two", 1)], "later");

    let expected = source.replace("- [ ] in two\n\n", "");
    assert_eq!(after, Ok(documents(&expected, "# Later\n\n- [ ] in two\n")));
    assert_every_box_is_found(&expected);
}

#[test]
fn one_text_moved_from_two_sections_is_refused_with_both() {
    let refusal = moved_to(
        "# One\n\n- [ ] Same\n\n# Two\n\n- [x] Same\n",
        "# Later\n",
        &[("two", 1), ("one", 1)],
        "later",
    );

    let Err(ChecklistRefusal::MovedWithSameText { first, second }) = refusal
    else {
        unreachable!("{refusal:?}");
    };
    let named = |name: &str| SectionName::Reference(reference(name));
    assert_eq!((first.section, first.number), (named("one"), 1));
    assert_eq!((second.section, second.number), (named("two"), 1));
}

#[test]
fn a_text_in_another_section_of_the_follow_up_is_no_copy() {
    let follow_up = "# Later\n\n- [ ] a\n\n# Release\n\n- [ ] Tests pass\n";

    let after = moved_to(
        "# Search\n\n- [ ] Tests pass\n",
        follow_up,
        &[("search", 1)],
        "later",
    );

    assert_eq!(
        after,
        Ok(documents(
            "# Search\n\n",
            &follow_up.replace("- [ ] a\n", "- [ ] a\n- [ ] Tests pass\n"),
        ))
    );
}

#[test]
fn an_item_whose_only_box_is_nested_moves_between_sections_without_one() {
    let lines = "- Sorts:\n  - [ ] by name\n";

    assert_eq!(
        moved_to(
            &format!("# Search\n\n- Lists\n{lines}"),
            "# Later\n\n- Exports\n",
            &[("search", 2)],
            "later",
        ),
        Ok(documents(
            "# Search\n\n- Lists\n",
            &format!("# Later\n\n- Exports\n{lines}"),
        ))
    );
}

#[test]
fn a_move_that_would_make_or_swallow_a_heading_names_it() {
    for (source, follow_up, work_item, text, change) in [
        (
            "# Search\n\nProse.\n- [ ] m\n---\n",
            "# Later\n",
            WorkItemRole::Source,
            "Prose.",
            HeadingChange::Appears,
        ),
        (
            "# Search\n\n- [ ] m\n",
            "# Later\n  ## Sub\n\n- [ ] a\n",
            WorkItemRole::FollowUp,
            "Sub",
            HeadingChange::Goes,
        ),
    ] {
        assert_eq!(
            moved_to(source, follow_up, &[("search", 1)], "later"),
            Err(ChecklistRefusal::Misplaced {
                work_item,
                part: Some(MisplacedPart::Heading {
                    text: text.to_owned(),
                    change,
                }),
            })
        );
    }
}

#[test]
fn a_target_that_no_reference_names_alone_is_refused() {
    let source = "# Search\n\n- [ ] m\n";
    let follow_up = "# ???\n\n# Same\n\n# Same\n\n# Other\n";

    assert_eq!(
        moved_to(source, follow_up, &[("search", 1)], "later"),
        Err(ChecklistRefusal::SectionNotFound {
            work_item: WorkItemRole::FollowUp,
            reference: reference("later"),
            known: vec![reference("other")],
        })
    );
    assert!(matches!(
        moved_to(source, follow_up, &[("search", 1)], "same"),
        Err(ChecklistRefusal::SectionAmbiguous {
            work_item: WorkItemRole::FollowUp,
            candidates,
            ..
        }) if candidates.len() == 2
    ));
}
