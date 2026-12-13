//! A value as a set's document stores it under one frontmatter key, read
//! before any rule judges it.

use corpus::value::FrontmatterValue;
use corpus::value::Scalar;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StructureKind {
    List,
    Mapping,
}

impl StructureKind {
    #[must_use]
    pub const fn name(self) -> &'static str {
        match self {
            Self::List => "a list",
            Self::Mapping => "a mapping",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum StoredValue {
    Absent,
    Null,
    Integer(i64),
    Text(String),
    Scalar(String),
    TextList(Vec<String>),
    Structure(StructureKind),
}

impl StoredValue {
    #[must_use]
    pub fn text(&self) -> Option<String> {
        match self {
            Self::Text(text) => Some(text.clone()),
            _ => None,
        }
    }

    #[must_use]
    pub fn rendered(&self) -> Option<String> {
        match self {
            Self::Integer(number) => Some(number.to_string()),
            Self::Text(text) | Self::Scalar(text) => Some(text.clone()),
            Self::Absent
            | Self::Null
            | Self::TextList(_)
            | Self::Structure(_) => None,
        }
    }

    #[must_use]
    pub fn text_list(&self) -> Option<Vec<String>> {
        match self {
            Self::TextList(items) => Some(items.clone()),
            _ => None,
        }
    }
}

impl From<&FrontmatterValue> for StoredValue {
    fn from(value: &FrontmatterValue) -> Self {
        match value {
            FrontmatterValue::Scalar(Scalar::Null) => Self::Null,
            FrontmatterValue::Scalar(Scalar::Int(number)) => {
                Self::Integer(*number)
            }
            FrontmatterValue::Scalar(Scalar::String(text)) => {
                Self::Text(text.clone())
            }
            FrontmatterValue::Scalar(Scalar::Float(number)) => {
                Self::Scalar(format!("{number:?}"))
            }
            FrontmatterValue::Scalar(Scalar::Bool(flag)) => {
                Self::Scalar(flag.to_string())
            }
            FrontmatterValue::Sequence(items) => text_list(items)
                .map_or(Self::Structure(StructureKind::List), Self::TextList),
            FrontmatterValue::Mapping(_) => {
                Self::Structure(StructureKind::Mapping)
            }
        }
    }
}

fn text_list(items: &[FrontmatterValue]) -> Option<Vec<String>> {
    items
        .iter()
        .map(|item| match item {
            FrontmatterValue::Scalar(Scalar::String(text)) => {
                Some(text.clone())
            }
            _ => None,
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::StoredValue;
    use super::StructureKind;

    fn every_kind_of_value() -> [StoredValue; 7] {
        [
            StoredValue::Absent,
            StoredValue::Null,
            StoredValue::Integer(3),
            StoredValue::Text("three".to_owned()),
            StoredValue::Scalar("true".to_owned()),
            StoredValue::TextList(vec!["a".to_owned()]),
            StoredValue::Structure(StructureKind::Mapping),
        ]
    }

    #[test]
    fn only_text_is_text() {
        let texts: Vec<Option<String>> = every_kind_of_value()
            .iter()
            .map(StoredValue::text)
            .collect();

        assert_eq!(
            texts,
            [None, None, None, Some("three".to_owned()), None, None, None]
        );
    }

    #[test]
    fn a_scalar_renders_as_its_text_and_a_structure_as_none() {
        let rendered: Vec<Option<String>> = every_kind_of_value()
            .iter()
            .map(StoredValue::rendered)
            .collect();

        assert_eq!(
            rendered,
            [
                None,
                None,
                Some("3".to_owned()),
                Some("three".to_owned()),
                Some("true".to_owned()),
                None,
                None,
            ]
        );
    }

    #[test]
    fn only_a_list_of_text_is_a_text_list() {
        let lists: Vec<Option<Vec<String>>> = every_kind_of_value()
            .iter()
            .map(StoredValue::text_list)
            .collect();

        assert_eq!(
            lists,
            [
                None,
                None,
                None,
                None,
                None,
                Some(vec!["a".to_owned()]),
                None
            ]
        );
    }

    #[test]
    fn an_empty_list_is_a_list_of_text() {
        assert_eq!(
            StoredValue::TextList(Vec::new()).text_list(),
            Some(Vec::new())
        );
    }

    #[test]
    fn each_structure_kind_has_its_name() {
        assert_eq!(StructureKind::List.name(), "a list");
        assert_eq!(StructureKind::Mapping.name(), "a mapping");
    }
}
