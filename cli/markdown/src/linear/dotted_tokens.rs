//! A bare host name, such as `crates.io` or `jql.rs:167`, which Linear's
//! parser links when its last label is a top-level domain, or when it is the
//! numeric host of an email address.

use std::ops::Range;

use icu_properties::props::GeneralCategory;
use icu_properties::CodePointMapData;

use super::scheme_urls::SchemeUrl;
use super::text_runs::{RunCharacter, TextRun};
use super::{is_top_level_domain, Escape, Parsed};

pub(super) fn escapes(markdown: &str, events: &Parsed) -> Vec<Escape> {
    let runs = TextRun::from_events(markdown, events);
    let urls = SchemeUrl::broken_by_markup(markdown, events, &runs);
    runs.iter()
        .flat_map(|run| {
            linkable_tokens(run)
                .flat_map(DottedToken::unescaped_dots)
                .filter(|dot| !urls.iter().any(|url| url.contains(dot)))
                .map(|before| Escape { before })
                .collect::<Vec<_>>()
        })
        .collect()
}

pub(super) fn linkable_tokens(
    run: &TextRun,
) -> impl Iterator<Item = DottedToken<'_>> {
    words(&run.characters).into_iter().flat_map(|word| {
        DottedToken::in_word(word.characters)
            .into_iter()
            .filter(move |token| token.is_linkable(&word))
    })
}

struct Word<'run> {
    characters: &'run [RunCharacter],
    follows_at_sign: bool,
}

fn words(characters: &[RunCharacter]) -> Vec<Word<'_>> {
    let mut in_url = vec![false; characters.len()];
    for span in SchemeUrl::spans(characters) {
        in_url[span].fill(true);
    }
    let mut words = Vec::new();
    let mut start = None;
    for (index, run) in characters.iter().enumerate() {
        let is_word_character =
            !in_url[index] && !run.from_entity && is_word(run.character);
        match (start, is_word_character) {
            (None, true) => start = Some(index),
            (Some(word_start), false) => {
                words.push(Word::of(characters, word_start..index));
                start = None;
            }
            _ => {}
        }
    }
    if let Some(word_start) = start {
        words.push(Word::of(characters, word_start..characters.len()));
    }
    words
}

impl<'run> Word<'run> {
    fn of(characters: &'run [RunCharacter], word: Range<usize>) -> Self {
        let follows_at_sign = word
            .start
            .checked_sub(1)
            .is_some_and(|preceding| characters[preceding].character == '@');
        Self {
            characters: &characters[word],
            follows_at_sign,
        }
    }
}

fn is_word(character: char) -> bool {
    is_label(character) || matches!(character, '.' | ':')
}

fn is_label(character: char) -> bool {
    character.is_alphanumeric()
        || matches!(character, '-' | '_')
        || matches!(
            CodePointMapData::<GeneralCategory>::new().get(character),
            GeneralCategory::NonspacingMark
                | GeneralCategory::SpacingMark
                | GeneralCategory::EnclosingMark
                | GeneralCategory::Format
        )
}

#[derive(Debug)]
pub(super) struct DottedToken<'run> {
    characters: &'run [RunCharacter],
    host_length: usize,
    starts_word: bool,
}

impl<'run> DottedToken<'run> {
    /// Each `label ( "." label )+ ( ":" digits )?` in `word`, scanning from
    /// the left and resuming after anything that ends a token.
    pub(super) fn in_word(word: &'run [RunCharacter]) -> Vec<Self> {
        let mut tokens = Vec::new();
        let mut start = 0;
        while start < word.len() {
            let host_end = host_end(word, start);
            let host = &word[start..host_end];
            if host.iter().any(|run| run.character == '.') {
                let end = port_end(word, host_end);
                tokens.push(Self {
                    characters: &word[start..end],
                    host_length: host.len(),
                    starts_word: start == 0,
                });
                start = end;
            } else {
                start = host_end.max(start + 1);
            }
        }
        tokens
    }

    fn last_label(&self) -> String {
        let host = &self.characters[..self.host_length];
        let last_dot = host
            .iter()
            .rposition(|run| run.character == '.')
            .unwrap_or_default();
        host[last_dot + 1..]
            .iter()
            .map(|run| run.character)
            .collect()
    }

    fn is_linkable(&self, word: &Word<'_>) -> bool {
        let last_label = self.last_label();
        is_top_level_domain(&last_label)
            || !last_label.is_ascii()
            || self.links_up_to_an_escape()
            || (word.follows_at_sign && self.starts_word && self.is_numeric())
    }

    /// Whether the labels before an escaped dot make a token of their own,
    /// since Linear ends a token at a backslash.
    fn links_up_to_an_escape(&self) -> bool {
        let host = &self.characters[..self.host_length];
        host.iter()
            .enumerate()
            .filter(|(_, run)| run.character == '.' && run.escaped)
            .any(|(end, _)| {
                let shorter = Self {
                    characters: &host[..end],
                    host_length: end,
                    starts_word: self.starts_word,
                };
                shorter.characters.iter().any(|run| run.character == '.')
                    && is_top_level_domain(&shorter.last_label())
            })
    }

    fn is_numeric(&self) -> bool {
        self.characters[..self.host_length]
            .iter()
            .all(|run| run.character == '.' || run.character.is_ascii_digit())
    }

    fn unescaped_dots(self) -> impl Iterator<Item = usize> + 'run {
        self.characters[..self.host_length]
            .iter()
            .filter(|run| run.character == '.' && !run.escaped)
            .map(|run| run.source)
    }

    #[cfg(test)]
    pub(super) fn source(&self) -> Range<usize> {
        let first = self.characters.first().map_or(0, |run| run.source);
        let end = self
            .characters
            .last()
            .map_or(first, |run| run.source + run.character.len_utf8());
        first..end
    }
}

/// Where `label ( "." label )*` ends when it opens at `start`; `start` when
/// no label opens there.
fn host_end(word: &[RunCharacter], start: usize) -> usize {
    let mut end = end_of_run(word, start, is_label);
    while end > start && character_at(word, end) == Some('.') {
        let label_end = end_of_run(word, end + 1, is_label);
        if label_end == end + 1 {
            break;
        }
        end = label_end;
    }
    end
}

/// Where `":" digits` ends when it opens at `host_end`; `host_end` when no
/// port opens there.
fn port_end(word: &[RunCharacter], host_end: usize) -> usize {
    if character_at(word, host_end) != Some(':') {
        return host_end;
    }
    let end =
        end_of_run(word, host_end + 1, |character| character.is_ascii_digit());
    if end == host_end + 1 {
        host_end
    } else {
        end
    }
}

fn character_at(word: &[RunCharacter], index: usize) -> Option<char> {
    word.get(index).map(|run| run.character)
}

fn end_of_run(
    word: &[RunCharacter],
    start: usize,
    belongs: impl Fn(char) -> bool,
) -> usize {
    start
        + word[start..]
            .iter()
            .take_while(|run| belongs(run.character))
            .count()
}
