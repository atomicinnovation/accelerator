//! Which sections a document has, what counts as an item of one, and where
//! each lies in the file.

use corpus::checklists::BoxState;
use corpus::checklists::ChecklistItem;
use corpus::checklists::HeadedSection;
use corpus::checklists::SectionReader as _;
use corpus::checklists::UnreadableDocument;
use corpus_adapters::checklists::MarkdownSections;

type TestError = Box<dyn std::error::Error>;

const TICKED: Option<BoxState> = Some(BoxState::Ticked);
const UNTICKED: Option<BoxState> = Some(BoxState::Unticked);
const NO_BOX: Option<BoxState> = None;

fn sections_of(document: &str) -> Result<Vec<HeadedSection>, TestError> {
    let sections = MarkdownSections
        .read(document)
        .map_err(|error| format!("{error:?} in {document:?}"))?;
    Ok(sections.all().to_vec())
}

fn section_of(document: &str) -> Result<HeadedSection, TestError> {
    sections_of(document)?
        .into_iter()
        .find(|section| {
            section
                .headings
                .last()
                .is_some_and(|heading| heading == "Acceptance Criteria")
        })
        .ok_or_else(|| format!("no section in {document:?}").into())
}

fn texts_and_boxes(section: &HeadedSection) -> Vec<(String, Option<BoxState>)> {
    section
        .items
        .iter()
        .map(|item| {
            let state = item.tick_box.map(|tick_box| tick_box.state);
            (item.text.clone(), state)
        })
        .collect()
}

/// Each item of the section, nested ones behind their parent, as its index, its
/// box and its text.
fn indexed(section: &str) -> Result<Vec<String>, TestError> {
    fn list(items: &[ChecklistItem], around: &str, listed: &mut Vec<String>) {
        for (at, item) in items.iter().enumerate() {
            let index = format!("{around}{}", at + 1);
            let tick_box = match item.tick_box.map(|tick_box| tick_box.state) {
                TICKED => "[x] ",
                UNTICKED => "[ ] ",
                NO_BOX => "",
            };
            listed.push(format!("{index} {tick_box}{}", item.text));
            list(&item.nested, &format!("{index}."), listed);
        }
    }

    let mut listed = Vec::new();
    list(&section_of(&item(section))?.items, "", &mut listed);
    Ok(listed)
}

fn with_nested(items: &[ChecklistItem]) -> Vec<&ChecklistItem> {
    items
        .iter()
        .flat_map(|item| [vec![item], with_nested(&item.nested)].concat())
        .collect()
}

fn items_of(
    document: &str,
) -> Result<Vec<(String, Option<BoxState>)>, TestError> {
    Ok(texts_and_boxes(&section_of(document)?))
}

fn sources_of(document: &str) -> Result<Vec<&str>, TestError> {
    Ok(section_of(document)?
        .items
        .into_iter()
        .map(|item| &document[item.span])
        .collect())
}

/// Each section's own heading, and the texts of its items.
fn outline_of(document: &str) -> Result<Vec<(String, Vec<String>)>, TestError> {
    Ok(sections_of(document)?
        .iter()
        .map(|section| {
            let texts = texts_and_boxes(section)
                .into_iter()
                .map(|(text, _)| text)
                .collect();
            (section.headings.last().cloned().unwrap_or_default(), texts)
        })
        .collect())
}

fn assert_outline(
    document: &str,
    expected: &[(&str, &[&str])],
) -> Result<(), TestError> {
    let expected: Vec<_> = expected
        .iter()
        .map(|(heading, texts)| {
            let texts = texts.iter().map(|text| (*text).to_owned()).collect();
            ((*heading).to_owned(), texts)
        })
        .collect();
    assert_eq!(outline_of(document)?, expected, "{document:?}");
    Ok(())
}

fn headings_of(document: &str) -> Result<Vec<Vec<String>>, TestError> {
    Ok(sections_of(document)?
        .into_iter()
        .map(|section| section.headings)
        .collect())
}

fn item(section: &str) -> String {
    format!(
        "---\nid: \"0001\"\n---\n# 0001: An item\n\n## Acceptance Criteria\n\
         \n{section}"
    )
}

fn assert_items(
    section: &str,
    expected: &[(&str, Option<BoxState>)],
) -> Result<(), TestError> {
    let expected: Vec<_> = expected
        .iter()
        .map(|(text, state)| ((*text).to_owned(), *state))
        .collect();
    assert_eq!(items_of(&item(section))?, expected, "{section:?}");
    Ok(())
}

#[test]
fn items_are_counted_on_across_the_lists_of_one_section(
) -> Result<(), TestError> {
    assert_items(
        "- [ ] one\n- [x] two\n\nSome prose.\n\n- [ ] three\n\n\
         ### Listing\n\n- four\n",
        &[("one", UNTICKED), ("two", TICKED), ("three", UNTICKED)],
    )
}

#[test]
fn each_section_counts_its_own_items() -> Result<(), TestError> {
    assert_outline(
        "# Title\n\n## One\n\n- [ ] a\n- b\n\n### Sub\n\n- [ ] c\n\n## Two\n\n- d\n",
        &[
            ("Title", &[]),
            ("One", &["a", "b"]),
            ("Sub", &["c"]),
            ("Two", &["d"]),
        ],
    )
}

#[test]
fn every_form_of_box_is_read() -> Result<(), TestError> {
    assert_items(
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
    let document = item(
        "- [ ] é\n  1. [x] nested\n     * [X] in it\n- [x] two\n  * three\n\
         -\t\t[ ] tabs\n-   \t[X] spaces and a tab\n\n  - [ ] after a gap\n",
    );

    let section = section_of(&document)?;
    let states: Vec<_> = with_nested(&section.items)
        .into_iter()
        .filter_map(|item| item.tick_box)
        .map(|tick_box| {
            let at = tick_box.state_offset;
            &document[at - 1..at + 2]
        })
        .collect();

    assert_eq!(states, ["[ ]", "[x]", "[X]", "[x]", "[ ]", "[X]", "[ ]"]);
    Ok(())
}

#[test]
fn wrapped_lines_belong_to_the_item() -> Result<(), TestError> {
    let document = item("- [ ] one\n  goes on\nlazily\n\n  and on\n- two\n");

    assert_eq!(
        items_of(&document)?,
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
fn a_nested_list_ends_the_text_and_has_items_of_its_own(
) -> Result<(), TestError> {
    let section = "- one:\n  - [x] nested\n\n  after it\n- [ ] two\n  \
                   1. [x] nested\n";

    assert_eq!(
        indexed(section)?,
        ["1 one:", "1.1 [x] nested", "2 [ ] two", "2.1 [x] nested"]
    );
    assert_eq!(
        sources_of(&item(section))?,
        [
            "- one:\n  - [x] nested\n\n  after it\n",
            "- [ ] two\n  1. [x] nested\n"
        ]
    );
    Ok(())
}

#[test]
fn nested_items_are_counted_in_the_item_around_them() -> Result<(), TestError> {
    for (section, expected) in [
        (
            "1. one\n   - a\n   1. b\n      * c\n2. two\n",
            vec!["1 one", "1.1 a", "1.2 b", "1.2.1 c", "2 two"],
        ),
        (
            "- one\n\n  ```\n  - [ ] no\n  ```\n\n  - a\n",
            vec!["1 one", "1.1 a"],
        ),
        (
            "- one\n  - a\n\n  between\n\n  - b\n  + c\n",
            vec!["1 one", "1.1 a", "1.2 b", "1.3 c"],
        ),
        (
            "- one\n  - a\nlazy\n  - b\n",
            vec!["1 one", "1.1 a lazy", "1.2 b"],
        ),
        (
            "- - a\n  - b\n- two\n",
            vec!["1 ", "1.1 a", "1.2 b", "2 two"],
        ),
        (
            "- one\n  - a\n    > - q\n  - b\n",
            vec!["1 one", "1.1 a >", "1.2 b"],
        ),
        ("- a\n\t- b\n\t\t- c\n", vec!["1 a", "1.1 b", "1.1.1 c"]),
        (
            "1. one\n  - two\n2. three\n",
            vec!["1 one", "2 two", "3 three"],
        ),
        ("- one\n  2. two\n", vec!["1 one 2. two"]),
    ] {
        assert_eq!(indexed(section)?, expected, "{section:?}");
    }
    Ok(())
}

#[test]
fn a_block_ends_the_text_of_the_item_it_stands_in_only() -> Result<(), TestError>
{
    assert_eq!(
        indexed(
            "- one\n  - [ ] a\n    goes on\n\n    and on\n\n        code\n\n  \
             ```\n  code\n  ```\n  - [x] b\n"
        )?,
        ["1 one", "1.1 [ ] a goes on and on", "1.2 [x] b"]
    );
    Ok(())
}

#[test]
fn a_nested_item_spans_from_its_marker_to_its_last_letter(
) -> Result<(), TestError> {
    let section = "- one\n\t- a\n\t  goes on\n\n\n\t- [x] b\n\t\t- c";
    for section in [section.to_owned(), section.replace('\n', "\r\n")] {
        let document = item(&section);

        let items = section_of(&document)?.items;
        let sources: Vec<_> = with_nested(&items)[1..]
            .iter()
            .map(|item| document[item.span.clone()].replace("\r\n", "\n"))
            .collect();

        assert_eq!(sources, ["- a\n\t  goes on", "- [x] b\n\t\t- c", "- c"]);
    }
    Ok(())
}

#[test]
fn the_first_of_several_nested_blocks_ends_the_text() -> Result<(), TestError> {
    assert_items(
        "- [ ] one\n  - nested\n\n  between\n\n  ```\n  code\n  ```\n- two\n",
        &[("one", UNTICKED), ("two", NO_BOX)],
    )
}

#[test]
fn a_nested_block_inside_a_quotation_ends_the_text_too() -> Result<(), TestError>
{
    for nested in ["> - quoted", "> ```\n  > code\n  > ```"] {
        assert_items(
            &format!("- [ ] one\n\n  > said\n  >\n  {nested}\n"),
            &[("one > said > >", UNTICKED)],
        )?;
    }
    Ok(())
}

#[test]
fn a_list_that_is_the_whole_item_leaves_its_text_empty() -> Result<(), TestError>
{
    assert_items("- - [x] nested\n- two\n", &[("", NO_BOX), ("two", NO_BOX)])
}

#[test]
fn a_fenced_line_is_never_an_item() -> Result<(), TestError> {
    assert_items(
        "- [ ] one\n\n  ```\n  - [ ] example\n  ```\n\n\
         ```\n- [ ] example\n## Example\n```\n\n- [ ] two\n",
        &[("one", UNTICKED), ("two", UNTICKED)],
    )
}

#[test]
fn a_line_in_an_html_comment_is_never_an_item() -> Result<(), TestError> {
    assert_items(
        "- [ ] one\n\n<!--\n- [ ] hidden\n-->\n\n- [ ] two\n",
        &[("one", UNTICKED), ("two", UNTICKED)],
    )
}

#[test]
fn a_list_in_a_quotation_holds_no_item() -> Result<(), TestError> {
    assert_items(
        "> - [ ] quoted\n\n- > [ ] quoted text\n",
        &[("> [ ] quoted text", NO_BOX)],
    )
}

#[test]
fn every_list_marker_is_left_out_of_the_text() -> Result<(), TestError> {
    assert_items(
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
fn an_indented_item_spans_its_whole_line() -> Result<(), TestError> {
    let document = item("  - [ ] one\n  - [x] two\n");

    assert_eq!(
        items_of(&document)?,
        [("one".to_owned(), UNTICKED), ("two".to_owned(), TICKED)]
    );
    assert_eq!(sources_of(&document)?, ["  - [ ] one\n", "  - [x] two\n"]);
    Ok(())
}

#[test]
fn blank_lines_after_an_item_are_not_its_own() -> Result<(), TestError> {
    let document = item("- one\n\n- two\n  \n\n## Next\n");

    assert_eq!(sources_of(&document)?, ["- one\n", "- two\n"]);
    Ok(())
}

#[test]
fn a_file_with_carriage_returns_is_read_alike() -> Result<(), TestError> {
    let document = item("- [ ] one\n  goes on\n\n- [x] two\n\n## Next\n- no\n")
        .replace('\n', "\r\n");

    assert_eq!(
        items_of(&document)?,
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
            items_of(&document)?,
            [("one".to_owned(), NO_BOX), (text.to_owned(), UNTICKED)]
        );
        assert_eq!(sources_of(&document)?, ["- one\n", last]);
        assert_eq!(section_of(&document)?.span.end, document.len());
    }
    Ok(())
}

#[test]
fn a_section_can_hold_no_items() -> Result<(), TestError> {
    for section in ["To be agreed.\n\n## Next\n\n- no\n", "## Next\n", ""] {
        assert_items(section, &[])?;
    }
    Ok(())
}

#[test]
fn a_heading_inside_a_list_or_a_quotation_ends_no_section(
) -> Result<(), TestError> {
    assert_items(
        "- one\n\n  ## Inner\n\n> ## Quoted\n\n- two\n",
        &[("one ## Inner", NO_BOX), ("two", NO_BOX)],
    )
}

#[test]
fn a_document_without_frontmatter_is_read_from_its_start(
) -> Result<(), TestError> {
    let document = "## Acceptance Criteria\n- [ ] one\n";

    assert_eq!(items_of(document)?, [("one".to_owned(), UNTICKED)]);
    assert_eq!(section_of(document)?.span, 0..document.len());
    Ok(())
}

#[test]
fn an_item_keeps_its_markup() -> Result<(), TestError> {
    assert_items(
        "- [ ] Given `a  b`, when **bold** \\_ and $x, then \"c\"\n",
        &[(
            "Given `a b`, when **bold** \\_ and $x, then \"c\"",
            UNTICKED,
        )],
    )
}

#[test]
fn a_section_ends_at_the_next_heading_of_any_level() -> Result<(), TestError> {
    for next in [
        "# Next",
        "## Next",
        "### Next",
        " ###### Next",
        "Next\n====",
        "Next\n---",
    ] {
        let document = item(&format!("- one\n\n{next}\n\n- no\n"));

        assert_eq!(
            &document[section_of(&document)?.span],
            "## Acceptance Criteria\n\n- one\n\n",
            "{next:?}"
        );
        assert_eq!(sources_of(&document)?, ["- one\n"]);
    }
    Ok(())
}

#[test]
fn the_sections_leave_out_nothing_from_the_first_heading_on(
) -> Result<(), TestError> {
    let document = item("- one\n\n### Sub\n\n## Next\n\nProse");

    let sources: Vec<_> = sections_of(&document)?
        .into_iter()
        .map(|section| document[section.span].to_owned())
        .collect();

    assert_eq!(
        sources,
        [
            "# 0001: An item\n\n",
            "## Acceptance Criteria\n\n- one\n\n",
            "### Sub\n\n",
            "## Next\n\nProse",
        ]
    );
    Ok(())
}

#[test]
fn a_section_has_the_line_of_the_file_that_it_starts_on(
) -> Result<(), TestError> {
    let document = "---\nid: 1\n---\n- [ ] a\n\n# One\n\nTwo\n---\n- b\n";
    for document in [document.to_owned(), document.replace('\n', "\r\n")] {
        let lines: Vec<_> = sections_of(&document)?
            .iter()
            .map(|section| section.line)
            .collect();

        assert_eq!(lines, [4, 6, 8]);
    }
    Ok(())
}

#[test]
fn every_section_of_one_name_is_read() -> Result<(), TestError> {
    assert_outline(
        "## Same\n\n- one\n\n## Same\n\n- two\n",
        &[("Same", &["one"]), ("Same", &["two"])],
    )
}

#[test]
fn a_document_without_a_heading_or_a_list_has_no_section(
) -> Result<(), TestError> {
    for document in [
        "",
        "Prose.\n",
        "```\n## Fenced\n\n- [ ] one\n```\n",
        "<!--\n## Hidden\n\n- [ ] one\n-->\n",
        "> ## Quoted\n>\n> - [ ] one\n",
        "---\nid: \"0001\"\n---\n\nProse.\n",
    ] {
        assert_eq!(headings_of(document)?, [[""; 0]; 0], "{document:?}");
    }
    Ok(())
}

#[test]
fn frontmatter_that_never_closes_is_an_error() {
    assert_eq!(
        MarkdownSections.read("---\nid: \"0001\"\n## One\n\n- [ ] one\n"),
        Err(UnreadableDocument::UnclosedFrontmatter)
    );
}

#[test]
fn a_carriage_return_without_a_line_feed_is_an_error() {
    for (document, line) in [
        ("text\r- [ ] a\r- [ ] b\n- [ ] c\n", 1),
        ("# One\r\n\r\n- [ ] a\r", 3),
        ("# One\n- [ ] a\r\r\n", 2),
    ] {
        assert_eq!(
            MarkdownSections.read(document),
            Err(UnreadableDocument::LoneCarriageReturn { line }),
            "{document:?}"
        );
    }
}

#[test]
fn a_box_is_read_under_a_heading_of_any_level() -> Result<(), TestError> {
    for level in 1..=6 {
        let document = format!("{} Deep\n\n- [ ] one\n", "#".repeat(level));

        let sections = sections_of(&document)?;

        assert_eq!(sections.len(), 1, "{document:?}");
        assert!(sections[0].holds_a_box(), "{document:?}");
        assert_eq!(
            texts_and_boxes(&sections[0]),
            [("one".to_owned(), UNTICKED)]
        );
    }
    Ok(())
}

#[test]
fn a_section_has_the_headings_above_it_whatever_levels_are_skipped(
) -> Result<(), TestError> {
    assert_eq!(
        headings_of(
            "### Early\n# Title\n#### Deep\n### Less deep\n###### Deepest\n\
             ## Two\n### Three\n# Other\n## Last\n"
        )?,
        [
            vec!["Early"],
            vec!["Title"],
            vec!["Title", "Deep"],
            vec!["Title", "Less deep"],
            vec!["Title", "Less deep", "Deepest"],
            vec!["Title", "Two"],
            vec!["Title", "Two", "Three"],
            vec!["Other"],
            vec!["Other", "Last"],
        ]
    );
    Ok(())
}

#[test]
fn a_heading_has_the_text_a_reader_sees() -> Result<(), TestError> {
    for (heading, text) in [
        (
            "## `config set` and the `store` crate",
            "config set and the store crate",
        ),
        (
            "## See [the *guide*](https://example.com/a-b)",
            "See the guide",
        ),
        ("## An ![image of it](a.png) here", "An image of it here"),
        ("## **Bold** _and_ ~~gone~~", "Bold and gone"),
        ("## H<sub>2</sub>O <!-- note -->", "H2O"),
        ("## Q &amp; A &eacute;", "Q & A é"),
        ("## Closed ##", "Closed"),
        ("## C\\# notes", "C# notes"),
        ("##   Spaced   out  ", "Spaced out"),
        ("##", ""),
        ("One line\n--------", "One line"),
        ("Two\nlines\n=====", "Two lines"),
        ("Two  \nlines\n=====", "Two lines"),
    ] {
        assert_eq!(
            headings_of(&format!("{heading}\n\n- [ ] one\n"))?,
            [[text]],
            "{heading:?}"
        );
    }
    Ok(())
}

#[test]
fn a_list_above_the_first_heading_stands_in_a_section_without_one(
) -> Result<(), TestError> {
    let document = "---\nid: 1\n---\nProse.\n\n- [ ] one\n\n# Title\n\n- two\n";

    let sections = sections_of(document)?;

    assert_eq!(headings_of(document)?, [vec![], vec!["Title"]]);
    assert_eq!(
        &document[sections[0].span.clone()],
        "Prose.\n\n- [ ] one\n\n"
    );
    assert_eq!(
        texts_and_boxes(&sections[0]),
        [("one".to_owned(), UNTICKED)]
    );
    assert!(sections[0].holds_a_box());
    assert!(!sections[1].holds_a_box());
    Ok(())
}

#[test]
fn text_without_a_list_above_the_first_heading_is_no_section(
) -> Result<(), TestError> {
    assert_eq!(headings_of("Prose.\n\n# Title\n")?, [["Title"]]);
    Ok(())
}

#[test]
fn a_box_counts_for_its_section_also_in_a_nested_list() -> Result<(), TestError>
{
    for (section, holds_a_box) in [
        ("- [ ] one\n", true),
        ("- one\n  - two\n    1. [x] nested\n", true),
        ("- one\n", false),
        ("Prose.\n", false),
        ("> - [ ] quoted\n", false),
        ("- one\n\n  > - [ ] quoted\n", false),
        ("```\n- [ ] fenced\n```\n", false),
        ("<!--\n- [ ] hidden\n-->\n", false),
        ("- one\n\n### Sub\n\n- [ ] two\n", false),
    ] {
        assert_eq!(
            section_of(&item(section))?.holds_a_box(),
            holds_a_box,
            "{section:?}"
        );
    }
    Ok(())
}

#[test]
fn a_heading_in_a_fence_a_comment_a_list_or_a_quotation_is_none(
) -> Result<(), TestError> {
    for section in [
        "```\n## Fenced\n```\n",
        "~~~md\n# Fenced\n~~~\n",
        "    ## Indented\n",
        "<!--\n## Hidden\n\n## Too\n-->\n",
        "- one\n\n  ## Inner\n",
        "> ## Quoted\n",
    ] {
        assert_eq!(
            headings_of(&item(&format!("{section}\n- [ ] after\n")))?,
            [
                vec!["0001: An item"],
                vec!["0001: An item", "Acceptance Criteria"]
            ],
            "{section:?}"
        );
    }
    Ok(())
}
