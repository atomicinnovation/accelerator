//! Dotted tokens as the README of `linear-autolink-probes` describes them,
//! read without the production tokenizer so the simulator can disagree
//! with it.

use std::collections::HashSet;
use std::ops::Range;
use std::sync::LazyLock;

const IANA_ROOT_ZONE: &str =
    include_str!("../../markdown/src/linear/tlds-alpha-by-domain.txt");

const RECORDED_NON_ASCII_SEPARATORS: [char; 11] =
    ['—', '–', '‘', '’', '“', '”', '«', '»', '…', '。', '·'];

/// The byte range of each `label.label…` in `text`, with its port, whatever
/// its last label names.
#[must_use]
pub fn dotted_tokens(text: &str) -> Vec<Range<usize>> {
    let mut tokens = Vec::new();
    let mut start = 0;
    while let Some(opening) = text[start..].chars().next() {
        let host = host_length(&text[start..]);
        if text[start..start + host].contains('.') {
            let end = start + host + port_length(&text[start + host..]);
            tokens.push(start..end);
            start = end;
        } else {
            start += host.max(opening.len_utf8());
        }
    }
    tokens
}

/// Whether the last label of `host` names a top-level domain, which the root
/// zone lists by its punycode.
pub fn ends_in_a_top_level_domain(host: &str) -> bool {
    static LABELS: LazyLock<HashSet<&str>> = LazyLock::new(|| {
        IANA_ROOT_ZONE
            .lines()
            .filter(|line| !line.starts_with('#'))
            .collect()
    });
    host.rsplit('.')
        .next()
        .and_then(|label| idna::domain_to_ascii(label).ok())
        .is_some_and(|label| LABELS.contains(&*label.to_ascii_uppercase()))
}

fn host_length(text: &str) -> usize {
    let mut length = label_length(text);
    while length > 0 && text[length..].starts_with('.') {
        let label = label_length(&text[length + 1..]);
        if label == 0 {
            break;
        }
        length += 1 + label;
    }
    length
}

fn label_length(text: &str) -> usize {
    text.find(|character: char| !belongs_to_a_label(character))
        .unwrap_or(text.len())
}

fn belongs_to_a_label(character: char) -> bool {
    if character.is_ascii() {
        character.is_ascii_alphanumeric() || "-_".contains(character)
    } else {
        !character.is_whitespace()
            && !RECORDED_NON_ASCII_SEPARATORS.contains(&character)
    }
}

fn port_length(text: &str) -> usize {
    text.strip_prefix(':').map_or(0, |digits| {
        let length = digits.len()
            - digits
                .trim_start_matches(|c: char| c.is_ascii_digit())
                .len();
        if length == 0 {
            0
        } else {
            1 + length
        }
    })
}

#[cfg(test)]
mod tests {
    use super::dotted_tokens;
    use super::ends_in_a_top_level_domain;

    fn texts(text: &str) -> Vec<&str> {
        dotted_tokens(text)
            .into_iter()
            .map(|token| &text[token])
            .collect()
    }

    #[test]
    fn a_token_is_two_or_more_labels_with_their_port() {
        assert_eq!(
            texts("see jql.rs:167, a.b.c: io then www.foo."),
            ["jql.rs:167", "a.b.c", "www.foo"]
        );
    }

    #[test]
    fn a_combining_mark_belongs_to_its_label() {
        assert_eq!(texts("cafe\u{301}.io"), ["cafe\u{301}.io"]);
    }

    #[test]
    fn a_recorded_separator_ends_a_label() {
        assert_eq!(texts("a·b.io—c.rs。"), ["b.io", "c.rs"]);
    }

    #[test]
    fn a_top_level_domain_is_known_in_either_script() {
        assert!(ends_in_a_top_level_domain("foo.рф"));
        assert!(ends_in_a_top_level_domain("foo.xn--p1ai"));
        assert!(!ends_in_a_top_level_domain("foo.café"));
    }
}
