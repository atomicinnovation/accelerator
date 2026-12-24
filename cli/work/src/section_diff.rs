//! Section comparison for conflict-resolution diffing.
//!
//! Sections pair and compare by meaning, over each side's `compared` body,
//! and display the text each side's `shown` body holds.

use corpus::body::Body;
use corpus::body::CanonicalBody;
use corpus::body::Section;

use crate::normalise::trim_lines;

/// One side of a comparison: its raw frontmatter, the body a reader sees,
/// and the body whose meaning decides whether a section differs.
#[derive(Debug, Clone, Copy)]
pub struct ComparableItem<'a> {
    pub frontmatter: &'a str,
    pub shown: &'a Body,
    pub compared: &'a Body,
}

/// A section whose meaning differs between local and remote, carrying each
/// side's displayed text, heading included; empty where a side lacks it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SectionDiff {
    pub name: String,
    /// How many lines of the local body come before `local`; `None` where
    /// the local side lacks the section or is not shown as its file wrote it.
    pub local_line: Option<usize>,
    pub local: String,
    pub remote: String,
}

/// The raw frontmatter and body of a work-item-shaped document.
///
/// Content not opening with `---` is all body; frontmatter that never closes
/// leaves both empty.
#[must_use]
pub fn frontmatter_and_body(content: &str) -> (String, String) {
    let mut lines = content.lines();
    if lines.next().map(str::trim_end) != Some("---") {
        return (String::new(), content.to_owned());
    }
    let mut frontmatter = String::new();
    for line in lines.by_ref() {
        if line.trim_end() == "---" {
            let mut body = String::new();
            for line in lines {
                body.push_str(line);
                body.push('\n');
            }
            return (frontmatter, body);
        }
        frontmatter.push_str(line);
        frontmatter.push('\n');
    }
    (String::new(), String::new())
}

/// The sections that differ between `local` and `remote`: the frontmatter
/// by trimmed text, then the preamble and each level-2 section by meaning,
/// in local then remote order.
///
/// A change limited to `last_updated` or `revision` still shows as a
/// differing frontmatter.
#[must_use]
pub fn differing_sections(
    local: &ComparableItem<'_>,
    remote: &ComparableItem<'_>,
) -> Vec<SectionDiff> {
    let mut out = Vec::new();
    let local_frontmatter = trim_lines(local.frontmatter);
    let remote_frontmatter = trim_lines(remote.frontmatter);
    if local_frontmatter != remote_frontmatter {
        out.push(SectionDiff {
            name: "frontmatter".to_owned(),
            local_line: None,
            local: local_frontmatter,
            remote: remote_frontmatter,
        });
    }

    out.extend(differing_body_sections(
        local,
        remote,
        Purpose::ResolvingConflict,
    ));
    out
}

/// The body sections whose meaning differs between `local` and `remote`,
/// each as its own side wrote it, untrimmed, so a section can be read again.
///
/// A section with no counterpart under its heading pairs with the remote
/// section left unmatched at the same position, so a heading the remote
/// rewrote is one change rather than a deletion and an insertion.
#[must_use]
pub fn differing_sections_as_written(
    local: &ComparableItem<'_>,
    remote: &ComparableItem<'_>,
) -> Vec<SectionDiff> {
    differing_body_sections(local, remote, Purpose::ReadingAgain)
}

/// What differing sections are found for.
#[derive(Clone, Copy)]
enum Purpose {
    /// Each is displayed trimmed, a heading one side lacks as its own section.
    ResolvingConflict,
    /// Each is kept as written, a rewritten heading paired by its position.
    ReadingAgain,
}

impl Purpose {
    fn text(self, section: &KeyedSection<'_>) -> String {
        match self {
            Self::ResolvingConflict => section.displayed_text(),
            Self::ReadingAgain => section.written_text(),
        }
    }
}

fn differing_body_sections(
    local: &ComparableItem<'_>,
    remote: &ComparableItem<'_>,
    purpose: Purpose,
) -> Vec<SectionDiff> {
    let local_sections = KeyedSection::all(local);
    let remote_sections = KeyedSection::all(remote);
    let mut unmatched_remote = remote_sections.iter().filter(|section| {
        !local_sections
            .iter()
            .any(|candidate| candidate.pairs_with(section))
    });
    let mut out = Vec::new();
    for section in &local_sections {
        let counterpart = remote_sections
            .iter()
            .find(|candidate| candidate.pairs_with(section))
            .or_else(|| match purpose {
                Purpose::ResolvingConflict => None,
                Purpose::ReadingAgain => unmatched_remote.next(),
            });
        if counterpart.is_some_and(|other| other.meaning == section.meaning) {
            continue;
        }
        out.push(SectionDiff {
            name: section.name(),
            local_line: section.first_line,
            local: purpose.text(section),
            remote: counterpart
                .map(|other| purpose.text(other))
                .unwrap_or_default(),
        });
    }
    out.extend(unmatched_remote.map(|section| SectionDiff {
        name: section.name(),
        local_line: None,
        local: String::new(),
        remote: purpose.text(section),
    }));
    out
}

fn newlines(text: &str) -> usize {
    text.matches('\n').count()
}

/// A section identified by its heading's meaning and its occurrence among
/// sections sharing that heading.
struct KeyedSection<'a> {
    heading: Option<CanonicalBody>,
    occurrence: usize,
    meaning: CanonicalBody,
    displayed: Section<'a>,
    /// How many lines of the shown body come before the section's first
    /// non-blank one.
    first_line: Option<usize>,
}

impl<'a> KeyedSection<'a> {
    /// The `compared` body's sections, each displayed by its `shown`
    /// counterpart when both bodies hold the same number of sections.
    fn all(item: &ComparableItem<'a>) -> Vec<Self> {
        let compared = item.compared.sections();
        let shown = item.shown.sections();
        let is_shown = shown.len() == compared.len();
        let mut lines_before = 0;
        let mut keyed: Vec<Self> = Vec::with_capacity(compared.len());
        for (index, section) in compared.iter().enumerate() {
            let heading = section.canonical_heading();
            let occurrence = keyed
                .iter()
                .filter(|earlier| earlier.heading == heading)
                .count();
            let displayed = if is_shown {
                shown.get(index).copied().unwrap_or(*section)
            } else {
                *section
            };
            let source = displayed.source;
            let blank =
                source.len() - source.trim_start_matches(['\n', '\r']).len();
            let first_line =
                is_shown.then(|| lines_before + newlines(&source[..blank]));
            lines_before += newlines(source);
            keyed.push(Self {
                heading,
                occurrence,
                meaning: section.canonical(),
                displayed,
                first_line,
            });
        }
        keyed
    }

    fn pairs_with(&self, other: &Self) -> bool {
        self.heading == other.heading && self.occurrence == other.occurrence
    }

    fn name(&self) -> String {
        self.displayed.heading.map_or_else(
            || "(preamble)".to_owned(),
            |heading| {
                heading
                    .lines()
                    .next()
                    .unwrap_or_default()
                    .trim()
                    .trim_matches('#')
                    .trim()
                    .to_owned()
            },
        )
    }

    /// The section's source between its first and last non-blank lines,
    /// every line otherwise as written.
    fn written_text(&self) -> String {
        let source = self
            .displayed
            .source
            .trim_start_matches(['\n', '\r'])
            .trim_end_matches(['\n', '\r']);
        if source.is_empty() {
            String::new()
        } else {
            format!("{source}\n")
        }
    }

    fn displayed_text(&self) -> String {
        trim_lines(self.displayed.source)
            .trim_start_matches('\n')
            .to_owned()
    }
}

#[cfg(test)]
mod tests {
    use corpus::body::Block;
    use corpus::body::Body;
    use corpus::body::Inline;
    use corpus::body::SourcedBlock;

    use super::differing_sections;
    use super::differing_sections_as_written;
    use super::frontmatter_and_body;
    use super::ComparableItem;
    use super::SectionDiff;

    fn text(text: &str) -> Inline {
        Inline::Text(text.to_owned())
    }

    fn heading(inlines: Vec<Inline>, source: &str) -> (Block, String) {
        (Block::Heading { level: 2, inlines }, source.to_owned())
    }

    fn titled(title: &str) -> (Block, String) {
        heading(vec![text(title)], &format!("## {title}\n"))
    }

    fn paragraph(content: &str) -> (Block, String) {
        (
            Block::Paragraph(vec![text(content)]),
            format!("{content}\n"),
        )
    }

    fn body(blocks: Vec<(Block, String)>) -> Body {
        let mut source = String::new();
        let mut sourced = Vec::new();
        for (block, text) in blocks {
            let start = source.len();
            source.push_str(&text);
            sourced.push(SourcedBlock {
                block,
                span: start..source.len(),
            });
        }
        Body::new(source, sourced)
    }

    fn item<'a>(frontmatter: &'a str, body: &'a Body) -> ComparableItem<'a> {
        ComparableItem {
            frontmatter,
            shown: body,
            compared: body,
        }
    }

    fn names(diffs: &[SectionDiff]) -> Vec<&str> {
        diffs.iter().map(|d| d.name.as_str()).collect()
    }

    #[test]
    fn a_document_splits_into_its_frontmatter_and_body() {
        assert_eq!(
            frontmatter_and_body("---\nstatus: draft\n---\n# Title\n"),
            ("status: draft\n".to_owned(), "# Title\n".to_owned())
        );
    }

    #[test]
    fn a_document_without_frontmatter_is_all_body() {
        assert_eq!(
            frontmatter_and_body("# Title\ntext"),
            (String::new(), "# Title\ntext".to_owned())
        );
    }

    #[test]
    fn an_unclosed_frontmatter_leaves_both_empty() {
        assert_eq!(
            frontmatter_and_body("---\nstatus: draft\n# Title\n"),
            (String::new(), String::new())
        );
    }

    #[test]
    fn frontmatter_only_change_is_reported() {
        let same = body(vec![titled("Summary"), paragraph("text")]);
        assert_eq!(
            names(&differing_sections(
                &item("status: draft\n", &same),
                &item("status: ready\n", &same)
            )),
            vec!["frontmatter"]
        );
    }

    #[test]
    fn frontmatter_only_last_updated_change_is_still_reported() {
        let same = body(vec![paragraph("text")]);
        assert_eq!(
            names(&differing_sections(
                &item("last_updated: \"2026-01-01T00:00:00Z\"\n", &same),
                &item("last_updated: \"2026-01-02T00:00:00Z\"\n", &same)
            )),
            vec!["frontmatter"]
        );
    }

    #[test]
    fn frontmatter_differing_only_in_trailing_whitespace_is_not_reported() {
        let same = body(vec![paragraph("text")]);
        assert!(differing_sections(
            &item("status: draft   \n", &same),
            &item("status: draft\n", &same)
        )
        .is_empty());
    }

    #[test]
    fn preamble_change_is_reported() {
        let local = body(vec![paragraph("local"), titled("Summary")]);
        let remote = body(vec![paragraph("remote"), titled("Summary")]);
        assert_eq!(
            names(&differing_sections(&item("", &local), &item("", &remote))),
            vec!["(preamble)"]
        );
    }

    #[test]
    fn a_displayed_section_drops_its_leading_blank_lines() {
        let local = body(vec![(
            Block::Paragraph(vec![text("local")]),
            "\n\nlocal\n".to_owned(),
        )]);
        let remote = body(vec![paragraph("remote")]);
        let diffs = differing_sections(&item("", &local), &item("", &remote));
        assert_eq!(diffs[0].local, "local\n");
    }

    #[test]
    fn an_equivalent_section_is_omitted() {
        let local = body(vec![
            titled("Summary"),
            (Block::Paragraph(vec![text("a b")]), "a b\n".to_owned()),
            titled("Notes"),
            paragraph("local"),
        ]);
        let remote = body(vec![
            titled("Summary"),
            (
                Block::Paragraph(vec![text("a"), Inline::SoftBreak, text("b")]),
                "a\nb\n".to_owned(),
            ),
            titled("Notes"),
            paragraph("remote"),
        ]);
        let diffs = differing_sections(&item("", &local), &item("", &remote));
        assert_eq!(names(&diffs), vec!["Notes"]);
        assert_eq!(diffs[0].local, "## Notes\nlocal\n");
        assert_eq!(diffs[0].remote, "## Notes\nremote\n");
    }

    #[test]
    fn a_section_absent_on_one_side_is_listed() {
        let local = body(vec![
            titled("Summary"),
            paragraph("same"),
            titled("Local only"),
            paragraph("mine"),
        ]);
        let remote = body(vec![
            titled("Summary"),
            paragraph("same"),
            titled("Remote only"),
            paragraph("theirs"),
        ]);
        let diffs = differing_sections(&item("", &local), &item("", &remote));
        assert_eq!(names(&diffs), vec!["Local only", "Remote only"]);
        assert_eq!(diffs[0].remote, "");
        assert_eq!(diffs[1].local, "");
        assert_eq!(diffs[1].remote, "## Remote only\ntheirs\n");
    }

    #[test]
    fn sections_whose_headings_differ_only_cosmetically_pair_and_show_their_own_headings(
    ) {
        let local = body(vec![
            heading(
                vec![Inline::Strong(vec![text("Open questions")])],
                "## **Open questions**\n",
            ),
            paragraph("local"),
        ]);
        let remote = body(vec![
            heading(
                vec![
                    Inline::Strong(vec![text("Open")]),
                    text(" "),
                    Inline::Strong(vec![text("questions")]),
                ],
                "## **Open** **questions**\n",
            ),
            paragraph("remote"),
        ]);
        let diffs = differing_sections(&item("", &local), &item("", &remote));
        assert_eq!(names(&diffs), vec!["**Open questions**"]);
        assert_eq!(diffs[0].local, "## **Open questions**\nlocal\n");
        assert_eq!(diffs[0].remote, "## **Open** **questions**\nremote\n");
    }

    #[test]
    fn the_compared_body_decides_and_the_shown_body_is_displayed() {
        let shown = body(vec![
            titled("Table"),
            paragraph("| a |\n|:-|"),
            titled("Notes"),
            paragraph("local as written"),
        ]);
        let compared = body(vec![
            titled("Table"),
            paragraph("| a |\n|-|"),
            titled("Notes"),
            paragraph("local as pushed"),
        ]);
        let remote = body(vec![
            titled("Table"),
            paragraph("| a |\n|-|"),
            titled("Notes"),
            paragraph("remote"),
        ]);
        let local = ComparableItem {
            frontmatter: "",
            shown: &shown,
            compared: &compared,
        };
        let diffs = differing_sections(&local, &item("", &remote));
        assert_eq!(names(&diffs), vec!["Notes"]);
        assert_eq!(diffs[0].local, "## Notes\nlocal as written\n");
    }

    #[test]
    fn a_section_as_written_keeps_its_indentation_and_trailing_spaces() {
        let local = body(vec![paragraph("- owned by\n  0160.")]);
        let remote = body(vec![paragraph("* owned by\n  160. ")]);
        let diffs = differing_sections_as_written(
            &item("", &local),
            &item("", &remote),
        );
        assert_eq!(diffs[0].local, "- owned by\n  0160.\n");
        assert_eq!(diffs[0].remote, "* owned by\n  160. \n");
    }

    #[test]
    fn a_section_as_written_drops_its_surrounding_blank_lines() {
        let local = body(vec![(
            Block::Paragraph(vec![text("local")]),
            "\n\nlocal\n\n\n".to_owned(),
        )]);
        let remote = body(vec![paragraph("remote")]);
        let diffs = differing_sections_as_written(
            &item("", &local),
            &item("", &remote),
        );
        assert_eq!(diffs[0].local, "local\n");
    }

    #[test]
    fn a_section_whose_heading_was_rewritten_pairs_with_the_remote_section_at_its_position(
    ) {
        let local = body(vec![
            titled("Summary"),
            paragraph("same"),
            titled("Changes to config.rs"),
            paragraph("text"),
        ]);
        let remote = body(vec![
            titled("Summary"),
            paragraph("same"),
            heading(
                vec![
                    text("Changes to "),
                    Inline::Text("[config.rs]".to_owned()),
                ],
                "## Changes to [config.rs](<http://config.rs>)\n",
            ),
            paragraph("text"),
        ]);
        let diffs = differing_sections_as_written(
            &item("", &local),
            &item("", &remote),
        );
        assert_eq!(names(&diffs), vec!["Changes to config.rs"]);
        assert_eq!(diffs[0].local, "## Changes to config.rs\ntext\n");
        assert_eq!(
            diffs[0].remote,
            "## Changes to [config.rs](<http://config.rs>)\ntext\n"
        );
    }

    #[test]
    fn a_section_only_the_remote_holds_is_listed_as_written() {
        let local = body(vec![titled("Summary"), paragraph("same")]);
        let remote = body(vec![
            titled("Summary"),
            paragraph("same"),
            titled("Added"),
            paragraph("  theirs"),
        ]);
        let diffs = differing_sections_as_written(
            &item("", &local),
            &item("", &remote),
        );
        assert_eq!(names(&diffs), vec!["Added"]);
        assert_eq!(diffs[0].local, "");
        assert_eq!(diffs[0].remote, "## Added\n  theirs\n");
    }

    #[test]
    fn frontmatter_is_not_a_section_as_written() {
        let same = body(vec![paragraph("text")]);
        assert!(differing_sections_as_written(
            &item("status: draft\n", &same),
            &item("status: ready\n", &same)
        )
        .is_empty());
    }
}
