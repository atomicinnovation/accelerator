//! What counts as an acceptance criterion in a work item's Markdown, and
//! where each one lies in the file.

use work::criteria::change_criteria;
use work::criteria::move_criteria;
use work::criteria::BoxChanges;
use work::criteria::BoxState;
use work::criteria::CriteriaReader as _;
use work::criteria::CriteriaRefusal;
use work::criteria::CriteriaSection;
use work::criteria::CriterionReference;
use work::criteria::ItemDocuments;
use work::criteria::ItemRole;
use work::criteria::MoveRequest;
use work_adapters::criteria::MarkdownCriteria;

type TestError = Box<dyn std::error::Error>;

const TICKED: Option<BoxState> = Some(BoxState::Ticked);
const UNTICKED: Option<BoxState> = Some(BoxState::Unticked);
const NO_BOX: Option<BoxState> = None;

fn section_of(document: &str) -> Result<CriteriaSection, TestError> {
    MarkdownCriteria
        .read(document)
        .ok_or_else(|| format!("no section in {document:?}").into())
}

fn criteria_of(
    document: &str,
) -> Result<Vec<(String, Option<BoxState>)>, TestError> {
    Ok(section_of(document)?
        .numbered()
        .into_iter()
        .map(|criterion| (criterion.text, criterion.state))
        .collect())
}

fn sources_of(document: &str) -> Result<Vec<&str>, TestError> {
    Ok(section_of(document)?
        .criteria
        .into_iter()
        .map(|criterion| &document[criterion.span])
        .collect())
}

fn item(section: &str) -> String {
    format!(
        "---\nid: \"0001\"\n---\n# 0001: An item\n\n## Acceptance Criteria\n\
         \n{section}"
    )
}

fn assert_criteria(
    section: &str,
    expected: &[(&str, Option<BoxState>)],
) -> Result<(), TestError> {
    let expected: Vec<_> = expected
        .iter()
        .map(|(text, state)| ((*text).to_owned(), *state))
        .collect();
    assert_eq!(criteria_of(&item(section))?, expected, "{section:?}");
    Ok(())
}

#[test]
fn numbering_runs_on_across_subheadings_and_lists() -> Result<(), TestError> {
    assert_criteria(
        "### Searching\n\n- [ ] one\n- [x] two\n\nSome prose.\n\n\
         - [ ] three\n\n### Listing\n\n- four\n",
        &[
            ("one", UNTICKED),
            ("two", TICKED),
            ("three", UNTICKED),
            ("four", NO_BOX),
        ],
    )
}

#[test]
fn every_form_of_box_is_read() -> Result<(), TestError> {
    assert_criteria(
        "- [ ] unticked\n- [x] ticked\n- [X] capital\n- [ ]joined\n- [ ]\n\
         - [-] dash\n",
        &[
            ("unticked", UNTICKED),
            ("ticked", TICKED),
            ("capital", TICKED),
            ("[ ]joined", NO_BOX),
            ("", UNTICKED),
            ("[-] dash", NO_BOX),
        ],
    )
}

#[test]
fn the_state_offset_is_the_byte_between_the_brackets() -> Result<(), TestError>
{
    let document = item("- [ ] é\n  1. [ ] nested\n- [x] two\n  * three\n");

    let states: Vec<_> = section_of(&document)?
        .criteria
        .into_iter()
        .filter_map(|criterion| criterion.tick_box)
        .map(|tick_box| {
            let at = tick_box.state_offset;
            &document[at - 1..at + 2]
        })
        .collect();

    assert_eq!(states, ["[ ]", "[x]"]);
    Ok(())
}

#[test]
fn wrapped_lines_belong_to_the_criterion() -> Result<(), TestError> {
    let document = item("- [ ] one\n  goes on\nlazily\n\n  and on\n- two\n");

    assert_eq!(
        criteria_of(&document)?,
        [
            ("one goes on lazily and on".to_owned(), UNTICKED),
            ("two".to_owned(), NO_BOX)
        ]
    );
    assert_eq!(
        sources_of(&document)?,
        ["- [ ] one\n  goes on\nlazily\n\n  and on\n", "- two\n"]
    );
    Ok(())
}

#[test]
fn a_nested_list_ends_the_text_and_its_boxes_do_not_count(
) -> Result<(), TestError> {
    let document = item(
        "- one:\n  - [x] nested\n\n  after it\n- [ ] two\n  1. [x] nested\n",
    );

    assert_eq!(
        criteria_of(&document)?,
        [("one:".to_owned(), NO_BOX), ("two".to_owned(), UNTICKED)]
    );
    assert_eq!(
        sources_of(&document)?,
        [
            "- one:\n  - [x] nested\n\n  after it\n",
            "- [ ] two\n  1. [x] nested\n"
        ]
    );
    Ok(())
}

#[test]
fn the_first_of_several_nested_blocks_ends_the_text() -> Result<(), TestError> {
    assert_criteria(
        "- [ ] one\n  - nested\n\n  between\n\n  ```\n  code\n  ```\n- two\n",
        &[("one", UNTICKED), ("two", NO_BOX)],
    )
}

#[test]
fn a_list_that_is_the_whole_criterion_leaves_its_text_empty(
) -> Result<(), TestError> {
    assert_criteria("- - [x] nested\n- two\n", &[("", NO_BOX), ("two", NO_BOX)])
}

#[test]
fn a_fenced_line_is_never_a_criterion() -> Result<(), TestError> {
    assert_criteria(
        "- [ ] one\n\n  ```\n  - [ ] example\n  ```\n\n\
         ```\n- [ ] example\n## Example\n```\n\n- [ ] two\n",
        &[("one", UNTICKED), ("two", UNTICKED)],
    )
}

#[test]
fn an_item_in_an_html_comment_is_not_a_criterion() -> Result<(), TestError> {
    assert_criteria(
        "- [ ] one\n\n<!--\n- [ ] hidden\n-->\n\n- [ ] two\n",
        &[("one", UNTICKED), ("two", UNTICKED)],
    )
}

#[test]
fn a_list_in_a_quotation_holds_no_criterion() -> Result<(), TestError> {
    assert_criteria(
        "> - [ ] quoted\n\n- > [ ] quoted text\n",
        &[("> [ ] quoted text", NO_BOX)],
    )
}

#[test]
fn every_list_marker_is_left_out_of_the_text() -> Result<(), TestError> {
    assert_criteria(
        "1. [ ] one\n2. two\n\n10) [x] ten\n\n* [ ] star\n\n+ plus\n",
        &[
            ("one", UNTICKED),
            ("two", NO_BOX),
            ("ten", TICKED),
            ("star", UNTICKED),
            ("plus", NO_BOX),
        ],
    )
}

#[test]
fn an_indented_criterion_spans_its_whole_line() -> Result<(), TestError> {
    let document = item("  - [ ] one\n  - [x] two\n");

    assert_eq!(
        criteria_of(&document)?,
        [("one".to_owned(), UNTICKED), ("two".to_owned(), TICKED)]
    );
    assert_eq!(sources_of(&document)?, ["  - [ ] one\n", "  - [x] two\n"]);
    Ok(())
}

#[test]
fn blank_lines_after_a_criterion_are_not_its_own() -> Result<(), TestError> {
    let document = item("- one\n\n- two\n  \n\n## Next\n");

    assert_eq!(sources_of(&document)?, ["- one\n", "- two\n"]);
    Ok(())
}

#[test]
fn a_file_with_carriage_returns_is_read_alike() -> Result<(), TestError> {
    let document = item("- [ ] one\n  goes on\n\n- [x] two\n\n## Next\n- no\n")
        .replace('\n', "\r\n");

    assert_eq!(
        criteria_of(&document)?,
        [
            ("one goes on".to_owned(), UNTICKED),
            ("two".to_owned(), TICKED)
        ]
    );
    assert_eq!(
        sources_of(&document)?,
        ["- [ ] one\r\n  goes on\r\n", "- [x] two\r\n"]
    );
    Ok(())
}

#[test]
fn a_file_without_a_final_newline_is_read_to_its_last_byte(
) -> Result<(), TestError> {
    for (last, text) in [("- [ ] two", "two"), ("- [ ]", "")] {
        let document = item(&format!("- one\n{last}"));

        assert_eq!(
            criteria_of(&document)?,
            [("one".to_owned(), NO_BOX), (text.to_owned(), UNTICKED)]
        );
        assert_eq!(sources_of(&document)?, ["- one\n", last]);
        assert_eq!(section_of(&document)?.span.end, document.len());
    }
    Ok(())
}

#[test]
fn a_section_can_hold_no_criteria() -> Result<(), TestError> {
    for section in ["To be agreed.\n\n## Next\n\n- no\n", "## Next\n", ""] {
        assert_criteria(section, &[])?;
    }
    Ok(())
}

#[test]
fn the_section_ends_at_the_next_heading_of_its_level_or_above(
) -> Result<(), TestError> {
    for next in ["## Next", "# Next", "Next\n===="] {
        let document = item(&format!("- one\n\n### Sub\n\n{next}\n\n- no\n"));

        assert_eq!(
            &document[section_of(&document)?.span],
            "## Acceptance Criteria\n\n- one\n\n### Sub\n\n"
        );
        assert_eq!(sources_of(&document)?, ["- one\n"]);
    }
    Ok(())
}

#[test]
fn a_heading_inside_a_list_or_a_quotation_ends_no_section(
) -> Result<(), TestError> {
    assert_criteria(
        "- one\n\n  ## Inner\n\n> ## Quoted\n\n- two\n",
        &[("one ## Inner", NO_BOX), ("two", NO_BOX)],
    )
}

#[test]
fn only_the_first_section_is_read() -> Result<(), TestError> {
    assert_criteria(
        "- one\n\n## Acceptance Criteria\n\n- no\n",
        &[("one", NO_BOX)],
    )
}

#[test]
fn a_document_without_the_section_has_none() {
    for document in [
        "",
        "# An item\n\n- [ ] one\n",
        "### Acceptance Criteria\n\n- [ ] one\n",
        "# Acceptance Criteria\n\n- [ ] one\n",
        "## Acceptance criteria\n\n- [ ] one\n",
        "```\n## Acceptance Criteria\n\n- [ ] one\n```\n",
        "> ## Acceptance Criteria\n>\n> - [ ] one\n",
        "- ## Acceptance Criteria\n\n  - [ ] one\n",
        "---\nid: \"0001\"\n## Acceptance Criteria\n\n- [ ] one\n",
    ] {
        assert_eq!(MarkdownCriteria.read(document), None, "{document:?}");
    }
}

#[test]
fn a_document_without_frontmatter_is_read_from_its_start(
) -> Result<(), TestError> {
    let document = "## Acceptance Criteria\n- [ ] one\n";

    assert_eq!(criteria_of(document)?, [("one".to_owned(), UNTICKED)]);
    assert_eq!(section_of(document)?.span, 0..document.len());
    Ok(())
}

#[test]
fn a_criterion_keeps_its_markup() -> Result<(), TestError> {
    assert_criteria(
        "- [ ] Given `a  b`, when **bold** \\_ and $x, then \"c\"\n",
        &[(
            "Given `a b`, when **bold** \\_ and $x, then \"c\"",
            UNTICKED,
        )],
    )
}

#[test]
fn ticking_then_unticking_restores_every_byte() -> Result<(), TestError> {
    let document = "---\nid: 0001 # unquoted\n---\n\n## Acceptance Criteria\n\
         \n### Searching\n\n- [ ] one\n  - [ ] nested\n\n\n### Listing\r\n\n\
         ```\n- [ ] example\n```\n  * [ ] two\n    wrapped\n\n## Next\n\n\
         - [ ] other";
    let request = |ticks, unticks| BoxChanges { ticks, unticks };
    let second = || vec![CriterionReference::Number(2)];
    let refused = |refusal| format!("{refusal:?}");

    let ticked = change_criteria(
        document,
        &request(second(), Vec::new()),
        &MarkdownCriteria,
    )
    .map_err(refused)?;
    let unticked = change_criteria(
        &ticked,
        &request(Vec::new(), second()),
        &MarkdownCriteria,
    )
    .map_err(refused)?;

    assert_eq!(ticked, document.replace("* [ ] two", "* [x] two"));
    assert_eq!(unticked, document);
    Ok(())
}

fn numbers(numbers: &[usize]) -> Vec<CriterionReference> {
    numbers
        .iter()
        .copied()
        .map(CriterionReference::Number)
        .collect()
}

fn moved(
    source: &str,
    follow_up: &str,
    moves: &[usize],
    ticks: &[usize],
) -> Result<ItemDocuments, CriteriaRefusal> {
    move_criteria(
        &ItemDocuments {
            source: source.to_owned(),
            follow_up: follow_up.to_owned(),
        },
        &MoveRequest {
            moves: numbers(moves),
            changes: BoxChanges {
                ticks: numbers(ticks),
                unticks: Vec::new(),
            },
        },
        &MarkdownCriteria,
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
        Ok(ItemDocuments {
            source: expected_source.to_owned(),
            follow_up: expected_follow_up.to_owned(),
        }),
        "moving {moves:?} of {source:?} to {follow_up:?}"
    );
}

/// An item whose Acceptance Criteria heading is followed by `rest` at once.
fn headed(rest: &str) -> String {
    format!("---\nid: \"0002\"\n---\n\n## Acceptance Criteria{rest}")
}

#[test]
fn every_line_of_a_criterion_moves_with_it() {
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
fn a_moved_criterion_goes_under_the_last_subheading_with_criteria() {
    assert_moved(
        &item("### Here\n\n- no box\n"),
        &item("### One\n\n- a\n\n### Two\n\n- b\n\nProse.\n\n### Three\n"),
        &[1],
        &item("### Here\n\n"),
        &item(
            "### One\n\n- a\n\n### Two\n\n- b\n- no box\n\nProse.\n\n\
             ### Three\n",
        ),
    );
}

#[test]
fn taking_a_criterion_out_leaves_no_doubled_blank_line() {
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
fn a_moved_criterion_keeps_the_blank_lines_around_its_new_place() {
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
fn moved_criteria_keep_their_order_whatever_the_request_order() {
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
        Ok(ItemDocuments {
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
fn an_ordered_criterion_moves_after_a_bullet_list() {
    assert_moved(
        &item("1. a\n2. b\n3. c\n"),
        &item("- z\n"),
        &[3],
        &item("1. a\n2. b\n"),
        &item("- z\n3. c\n"),
    );
}

#[test]
fn a_move_that_would_not_read_back_names_the_criterion_out_of_place() {
    for (source, follow_up, text) in [
        ("  - [ ] indented\n", item("- a\n"), "indented"),
        ("- first\n  - n\n", item("1. a\n\n  Prose.\n"), "first"),
        ("- a\n", item("```\nnever closed\n"), "a"),
        ("- a\n", item("<!--\nnever closed\n"), "a"),
    ] {
        let refusal = moved(&item(source), &follow_up, &[1], &[]);

        let Err(CriteriaRefusal::Misplaced {
            item: ItemRole::FollowUp,
            criterion: Some(criterion),
        }) = &refusal
        else {
            unreachable!("{source:?} gave {refusal:?}");
        };
        assert_eq!(criterion.item, ItemRole::Source);
        assert_eq!(criterion.criterion.text, text);
    }
}

#[test]
fn a_criterion_that_stays_is_not_nested_by_the_removal_of_another() {
    let refusal = moved(&item("- a\n - b\n  - c\n"), &item("- z\n"), &[2], &[]);

    let Err(CriteriaRefusal::Misplaced {
        item: ItemRole::Source,
        criterion: Some(criterion),
    }) = &refusal
    else {
        unreachable!("{refusal:?}");
    };
    assert_eq!(criterion.item, ItemRole::Source);
    assert_eq!(
        (criterion.criterion.number, &*criterion.criterion.text),
        (3, "c")
    );
}

#[test]
fn a_criterion_the_follow_up_holds_is_compared_line_by_line() {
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

        let Err(CriteriaRefusal::AlreadyHeld { criteria }) = &refusal else {
            unreachable!("{held:?} gave {refusal:?}");
        };
        let compared: Vec<_> =
            criteria.iter().map(|held| held.is_same).collect();
        assert_eq!(compared, [same], "{held:?}");
    }
}
