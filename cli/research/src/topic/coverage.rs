//! How fully a report says it answers its question.

use crate::topic::stored::StoredValue;
use crate::topic::stored::StructureKind;

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Coverage {
    Answered,
    Partial,
    Unrecognised(String),
}

impl Coverage {
    #[must_use]
    pub fn read(value: &StoredValue) -> Option<Self> {
        match value {
            StoredValue::Absent | StoredValue::Null => None,
            StoredValue::Text(text) if text.trim().is_empty() => None,
            StoredValue::Text(text) => Some(match text.as_str() {
                ANSWERED => Self::Answered,
                PARTIAL => Self::Partial,
                other => Self::Unrecognised(other.to_owned()),
            }),
            StoredValue::Integer(number) => {
                Some(Self::Unrecognised(number.to_string()))
            }
            StoredValue::Scalar(text) => Some(Self::Unrecognised(text.clone())),
            StoredValue::TextList(_) => {
                Some(Self::Unrecognised(StructureKind::List.name().to_owned()))
            }
            StoredValue::Structure(kind) => {
                Some(Self::Unrecognised(kind.name().to_owned()))
            }
        }
    }

    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::Answered => ANSWERED,
            Self::Partial => PARTIAL,
            Self::Unrecognised(_) => "unrecognised",
        }
    }
}

const ANSWERED: &str = "answered";
const PARTIAL: &str = "partial";

#[cfg(test)]
mod tests {
    use super::Coverage;
    use crate::topic::stored::StoredValue;
    use crate::topic::stored::StructureKind;

    fn text(text: &str) -> StoredValue {
        StoredValue::Text(text.to_owned())
    }

    #[test]
    fn answered_and_partial_are_coverage() {
        assert_eq!(Coverage::read(&text("answered")), Some(Coverage::Answered));
        assert_eq!(Coverage::read(&text("partial")), Some(Coverage::Partial));
    }

    #[test]
    fn any_other_value_is_unrecognised_keeping_its_text() {
        for (value, kept) in [
            (text("bogus"), "bogus"),
            (text("Answered"), "Answered"),
            (StoredValue::Integer(3), "3"),
            (StoredValue::Scalar("true".to_owned()), "true"),
            (StoredValue::TextList(vec!["answered".to_owned()]), "a list"),
            (StoredValue::Structure(StructureKind::Mapping), "a mapping"),
        ] {
            assert_eq!(
                Coverage::read(&value),
                Some(Coverage::Unrecognised(kept.to_owned())),
                "{value:?}"
            );
        }
    }

    #[test]
    fn absent_or_null_coverage_is_none() {
        for value in [StoredValue::Absent, StoredValue::Null] {
            assert_eq!(Coverage::read(&value), None, "{value:?}");
        }
    }

    #[test]
    fn blank_coverage_is_none() {
        for blank in ["", "  "] {
            assert_eq!(Coverage::read(&text(blank)), None, "{blank:?}");
        }
    }

    #[test]
    fn each_coverage_has_its_name() {
        assert_eq!(Coverage::Answered.name(), "answered");
        assert_eq!(Coverage::Partial.name(), "partial");
        assert_eq!(
            Coverage::Unrecognised("bogus".to_owned()).name(),
            "unrecognised"
        );
    }
}
