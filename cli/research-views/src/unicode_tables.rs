use research::topic::question::UnicodeText;

#[derive(Debug, Clone, Copy, Default)]
pub struct UnicodeTables;

impl UnicodeText for UnicodeTables {
    fn fold(&self, text: &str) -> String {
        unicode_text::nfkc(text)
    }

    fn is_hidden(&self, character: char) -> bool {
        unicode_text::renders_as_nothing_or_a_break(character)
    }
}

#[cfg(test)]
mod tests {
    use research::topic::question::NormalisedQuestion;
    use research::topic::question::UnicodeText;

    use super::UnicodeTables;

    #[test]
    fn questions_differing_by_a_full_width_question_mark_compare_equal() {
        assert_eq!(
            NormalisedQuestion::of(
                "How do agents plan\u{FF1F}",
                &UnicodeTables
            ),
            NormalisedQuestion::of("How do agents plan?", &UnicodeTables)
        );
    }

    #[test]
    fn a_bidirectional_override_is_hidden() {
        assert!(UnicodeTables.is_hidden('\u{202E}'));
    }
}
