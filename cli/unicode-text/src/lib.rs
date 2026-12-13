//! Unicode facts a text needs before it is compared or shown: its
//! compatibility form, and the characters that render as nothing.

use icu_normalizer::ComposingNormalizerBorrowed;
use icu_properties::props::DefaultIgnorableCodePoint;
use icu_properties::props::GeneralCategory;
use icu_properties::CodePointMapData;
use icu_properties::CodePointSetData;

#[must_use]
pub fn nfkc(text: &str) -> String {
    ComposingNormalizerBorrowed::new_nfkc()
        .normalize(text)
        .into_owned()
}

#[must_use]
pub fn renders_as_nothing_or_a_break(character: char) -> bool {
    matches!(
        CodePointMapData::<GeneralCategory>::new().get(character),
        GeneralCategory::Control
            | GeneralCategory::Format
            | GeneralCategory::PrivateUse
            | GeneralCategory::Unassigned
            | GeneralCategory::LineSeparator
            | GeneralCategory::ParagraphSeparator
    ) || CodePointSetData::new::<DefaultIgnorableCodePoint>()
        .contains(character)
}

#[cfg(test)]
mod tests {
    use super::nfkc;
    use super::renders_as_nothing_or_a_break;

    #[test]
    fn every_refused_class_renders_as_nothing_or_a_break() {
        for hidden in [
            '\u{7}',
            '\u{202E}',
            '\u{E0041}',
            '\u{FE0F}',
            '\u{E0100}',
            '\u{034F}',
            '\u{3164}',
            '\u{2028}',
            '\u{E000}',
            '\u{0378}',
        ] {
            assert!(
                renders_as_nothing_or_a_break(hidden),
                "{:04X}",
                u32::from(hidden)
            );
        }
        for shown in ['é', 'ï', 'Ж', 'я', 'a', ' ', '?', '注'] {
            assert!(!renders_as_nothing_or_a_break(shown), "{shown}");
        }
    }

    #[test]
    fn compatibility_forms_fold_to_their_plain_form() {
        assert_eq!(nfkc("\u{FF0E}"), ".");
        assert_eq!(nfkc("\u{FF0F}"), "/");
        assert_eq!(nfkc("\u{FF61}"), "\u{3002}");
    }

    #[test]
    fn a_combining_sequence_folds_to_its_composed_form() {
        assert_eq!(nfkc("e\u{0301}"), "\u{E9}");
        assert_eq!(nfkc("\u{FB01}\u{0301}"), "f\u{ED}");
    }
}
