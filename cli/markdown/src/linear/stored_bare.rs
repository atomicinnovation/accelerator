//! Text no escape keeps from Linear's parser: it decodes an escaped `<`, `>`
//! or `&` before storing it, and splits a table cell at any `|`.

use std::ops::Range;

use document::markdown::{events, MarkdownEvent, MarkdownTag};

use crate::{spliced, Splice};

/// A body with each such character as Linear stores it. Its lines are those
/// of the body sent.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StoredBare {
    pub markdown: String,
    /// Each character whose bare form can read as something other than text,
    /// with the index of its line.
    pub lost: Vec<(usize, char)>,
}

/// `markdown` as Linear stores what it cannot keep as text; `None` when it
/// holds nothing of the kind.
#[must_use]
pub fn stored_bare(markdown: &str) -> Option<StoredBare> {
    let escaped = escaped_characters(markdown);
    if escaped.is_empty() {
        return None;
    }
    let lost = escaped
        .iter()
        .filter(|escaped| escaped.bare != ">")
        .flat_map(|escaped| {
            let line = markdown[..escaped.written.start].matches('\n').count();
            escaped.bare.chars().map(move |character| (line, character))
        })
        .collect();
    Some(StoredBare {
        markdown: spliced(
            markdown,
            escaped.into_iter().map(|escaped| Splice {
                replaced: escaped.written,
                with: escaped.bare,
            }),
        ),
        lost,
    })
}

struct Escaped {
    written: Range<usize>,
    bare: &'static str,
}

fn escaped_characters(markdown: &str) -> Vec<Escaped> {
    let mut escaped = Vec::new();
    let mut in_cell = false;
    let mut read_to = 0;
    for (event, range) in events(markdown) {
        match event {
            MarkdownEvent::Start(MarkdownTag::TableCell) => in_cell = true,
            MarkdownEvent::End(MarkdownTag::TableCell) => in_cell = false,
            MarkdownEvent::Start(_) | MarkdownEvent::End(_) => {}
            MarkdownEvent::Text(text) => {
                let written =
                    as_escape(markdown, &text, range.clone(), read_to);
                if let (Some(written), Some(bare)) =
                    (written, bare_form(&text, in_cell))
                {
                    escaped.push(Escaped { written, bare });
                }
                read_to = range.end;
            }
            _ => read_to = range.end,
        }
    }
    escaped
}

/// Where `text`'s first character is written when it is an entity or stands
/// behind a backslash that no earlier text ending at `read_to` holds.
fn as_escape(
    markdown: &str,
    text: &str,
    range: Range<usize>,
    read_to: usize,
) -> Option<Range<usize>> {
    if markdown.get(range.clone()) != Some(text) {
        return Some(range);
    }
    let backslash = range.start.checked_sub(1)?;
    let is_escaped =
        markdown.as_bytes()[backslash] == b'\\' && read_to <= backslash;
    let first = text.chars().next()?;
    is_escaped.then(|| backslash..range.start + first.len_utf8())
}

fn bare_form(text: &str, in_cell: bool) -> Option<&'static str> {
    match text.chars().next()? {
        '<' => Some("<"),
        '>' => Some(">"),
        '&' => Some("&"),
        '|' if in_cell => Some("|"),
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use super::stored_bare;

    fn stored(markdown: &str) -> Option<(String, String)> {
        stored_bare(markdown).map(|stored| {
            (
                stored.markdown,
                stored.lost.iter().map(|(_, lost)| lost).collect(),
            )
        })
    }

    #[track_caller]
    fn assert_stored(sent: &str, bare: &str, lost: &str) {
        assert_eq!(
            stored(sent),
            Some((bare.to_owned(), lost.to_owned())),
            "{sent}"
        );
    }

    #[test]
    fn an_escaped_angle_bracket_is_stored_bare() {
        for sent in [
            "x &lt;b&gt; y",
            "x \\<b\\> y",
            "x &#60;b&#62; y",
            "x &#060;b&#x3E; y",
        ] {
            assert_stored(sent, "x <b> y", "<");
        }
    }

    #[test]
    fn an_escaped_ampersand_is_stored_bare_and_decoded_once() {
        for sent in ["x &amp;lt; y", "x \\&lt; y", "x &#0038;lt; y"] {
            assert_stored(sent, "x &lt; y", "&");
        }
    }

    #[test]
    fn a_literal_ampersand_before_an_escaped_one_is_kept() {
        assert_stored("x &&amp;lt; y", "x &&lt; y", "&");
    }

    #[test]
    fn an_escaped_pipe_in_a_table_cell_is_stored_bare() {
        for row in ["| x \\| y | z |", "| x &#124; y | z |", "x &vert; y | z"] {
            let sent = format!("| a | b |\n|---|---|\n{row}\n");
            let lost = stored_bare(&sent).map(|stored| stored.lost);
            assert_eq!(lost, Some(vec![(2, '|')]), "{row}");
        }
    }

    #[test]
    fn what_a_reader_sees_as_code_or_markup_is_not_an_escape() {
        for sent in [
            "Use `&amp;` here",
            "C:\\\\<dir>",
            "a \\\\& b",
            "x <b>bold</b> y",
            "fish & chips",
            "| note \\| more",
            "See crates.io.",
        ] {
            assert_eq!(stored(sent), None, "{sent}");
        }
    }

    #[test]
    fn each_character_lost_names_its_line() {
        assert_eq!(
            stored_bare("one\n&lt;a\nthree &amp;b\n").map(|stored| stored.lost),
            Some(vec![(1, '<'), (2, '&')])
        );
    }
}
