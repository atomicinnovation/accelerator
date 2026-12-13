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
    use research::topic::question::plain_question_breach;
    use research::topic::question::PlainQuestionRule;

    use super::UnicodeTables;

    #[test]
    fn the_real_tables_refuse_a_halfwidth_dotted_host() {
        assert_eq!(
            plain_question_breach("see evil\u{FF61}example/q", &UnicodeTables),
            Some(PlainQuestionRule::Link)
        );
    }
}
