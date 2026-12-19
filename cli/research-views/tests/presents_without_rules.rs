//! A tripwire that `research-views` words what the topic reading carries
//! and reads no layout or frontmatter itself.

use std::path::Path;
use std::path::PathBuf;

use cli_test_support::source_scan::production_code;
use cli_test_support::source_scan::production_code_and_literals;
use cli_test_support::source_scan::rust_sources_under;
use research::topic::frontmatter_key;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::layout::FINDINGS;
use research::topic::layout::REPORTS;
use research_views::wording;

const LAYOUT_TEXT: [&str; 10] = [
    "## Round",
    "profiles:",
    "findings/",
    "reports/",
    ".levels",
    "manifest.md",
    "brief.md",
    "outline.md",
    "synthesis.md",
    ".md",
];

const FRONTMATTER_KEYS: [&str; 17] = [
    frontmatter_key::KIND,
    frontmatter_key::STATUS,
    frontmatter_key::PRIMARY,
    frontmatter_key::ROUND_COUNT,
    frontmatter_key::ROUNDS_COVERED,
    frontmatter_key::FINDING_COUNT,
    frontmatter_key::REPORT_COUNT,
    frontmatter_key::ROUND,
    frontmatter_key::QUESTION,
    frontmatter_key::SOURCE_PROFILE,
    frontmatter_key::SOURCE_PROFILES,
    frontmatter_key::DEPTH,
    frontmatter_key::LEVEL,
    frontmatter_key::COVERAGE,
    frontmatter_key::FOLLOW_UPS,
    frontmatter_key::TITLE,
    frontmatter_key::DATE,
];

fn bare_tokens() -> Vec<&'static str> {
    [FINDINGS, REPORTS]
        .into_iter()
        .chain(TopicMemberKind::ALL.map(TopicMemberKind::name))
        .chain(FRONTMATTER_KEYS)
        .collect()
}

fn exported_layout_labels() -> Vec<&'static str> {
    TopicMemberKind::ALL
        .into_iter()
        .filter(|kind| kind.home().is_some())
        .map(wording::expected_name)
        .collect()
}

fn sources() -> Vec<PathBuf> {
    rust_sources_under(Path::new(env!("CARGO_MANIFEST_DIR")))
}

/// Each string literal's text, with a line continuation joined up so a
/// token cannot hide across one.
fn literals(code: &str) -> Vec<String> {
    let mut literals = Vec::new();
    let mut rest = code;
    while let Some(start) = rest.find('"') {
        let hashes = rest[..start]
            .chars()
            .rev()
            .take_while(|&c| c == '#')
            .count();
        let raw = rest[..start - hashes].ends_with('r');
        let body = &rest[start + 1..];
        let end = if raw {
            body.find(&format!("\"{}", "#".repeat(hashes)))
        } else {
            closing_quote(body)
        };
        let Some(end) = end else {
            break;
        };
        literals.push(joined_continuations(&body[..end]));
        rest = &body[end + 1 + hashes..];
    }
    literals
}

fn closing_quote(body: &str) -> Option<usize> {
    let mut escaped = false;
    for (at, character) in body.char_indices() {
        match character {
            '\\' if !escaped => escaped = true,
            '"' if !escaped => return Some(at),
            _ => escaped = false,
        }
    }
    None
}

fn joined_continuations(text: &str) -> String {
    let mut joined = String::new();
    let mut lines = text.split("\\\n");
    if let Some(first) = lines.next() {
        joined.push_str(first);
    }
    for line in lines {
        joined.push_str(line.trim_start());
    }
    joined
}

/// Each `format!` whose positional `{}` are filled by literal arguments,
/// filled in, so a token split across its pieces is still seen.
fn formatted(code: &str) -> Vec<String> {
    code.match_indices("format!(")
        .filter_map(|(at, call)| {
            let arguments = &code[at + call.len()..];
            let end = closing_parenthesis(arguments)?;
            let mut pieces = literals(&arguments[..end]).into_iter();
            let template = pieces.next()?;
            Some(pieces.fold(template, |filled, piece| {
                filled.replacen("{}", &piece, 1)
            }))
        })
        .collect()
}

fn closing_parenthesis(text: &str) -> Option<usize> {
    let mut depth = 0_usize;
    for (at, character) in text.char_indices() {
        match character {
            '(' => depth += 1,
            ')' if depth == 0 => return Some(at),
            ')' => depth -= 1,
            _ => {}
        }
    }
    None
}

fn breaches(source: &str) -> Vec<String> {
    let code = production_code_and_literals(source);
    let bare = bare_tokens();
    let worded = literals(&code)
        .into_iter()
        .chain(formatted(&code))
        .filter(|text| !exported_layout_labels().contains(&text.as_str()))
        .filter(|text| {
            LAYOUT_TEXT.iter().any(|token| text.contains(token))
                || bare.contains(&text.as_str())
        });
    let reads = production_code(source)
        .lines()
        .filter(|line| line.contains("frontmatter_key::"))
        .map(|line| line.trim().to_owned())
        .collect::<Vec<_>>();
    worded.chain(reads).collect()
}

#[test]
fn research_views_holds_no_layout_text_and_reads_no_frontmatter() {
    let sources = sources();
    let names: Vec<String> = sources
        .iter()
        .filter_map(|path| path.file_name())
        .map(|name| name.to_string_lossy().into_owned())
        .collect();
    for scanned in [
        "topic_page.rs",
        "wording.rs",
        "topic_presenter.rs",
        "member_sources.rs",
    ] {
        assert!(
            names.iter().any(|name| name == scanned),
            "{scanned} {names:?}"
        );
    }

    for path in &sources {
        let source = std::fs::read_to_string(path).unwrap_or_default();
        assert!(!source.is_empty(), "{} was read", path.display());
        assert_eq!(
            breaches(&source),
            Vec::<String>::new(),
            "{}",
            path.display()
        );
    }
}

#[test]
fn every_layout_token_and_bare_token_is_flagged() {
    for token in LAYOUT_TEXT.into_iter().chain(bare_tokens()) {
        let source = format!("const X: &str = \"{token}\";\n");
        assert_eq!(breaches(&source).len(), 1, "{token}");
    }
}

#[test]
fn a_token_inside_a_longer_literal_is_flagged() {
    let source = "const X: &str = \"see findings/01-a-web.md first\";\n";
    assert!(!breaches(source).is_empty());
}

#[test]
fn a_format_that_splits_a_token_is_flagged() {
    let source = "fn x() -> String { format!(\"{}ings/{}\", \"find\", 1) }\n";
    assert!(!breaches(source).is_empty());
}

#[test]
fn a_token_split_across_a_line_continuation_is_flagged() {
    let source = "const X: &str = \"find\\\n    ings/\";\n";
    assert!(!breaches(source).is_empty());
}

#[test]
fn a_literal_inside_a_test_module_is_not_flagged() {
    let source = "#[cfg(test)]\nmod tests {\n    \
                  const X: &str = \"findings/01-a-web.md\";\n}\n";
    assert!(breaches(source).is_empty());
}

#[test]
fn reading_a_frontmatter_key_is_flagged() {
    let source = "fn x() -> &'static str { frontmatter_key::LEVEL }\n";
    assert!(!breaches(source).is_empty());
}

#[test]
fn an_exported_layout_label_is_allowed() {
    for label in exported_layout_labels() {
        let source = format!("const X: &str = \"{label}\";\n");
        assert!(breaches(&source).is_empty(), "{label}");
    }
}
