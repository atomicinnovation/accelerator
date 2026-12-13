//! A member of a topic-research set: its set-relative path and the fields
//! its frontmatter records, each read through its rule.

use corpus::frontmatter::FrontmatterState;

use crate::topic::counts::StoredCount;
use crate::topic::frontmatter_key::KIND;
use crate::topic::frontmatter_key::PRIMARY;
use crate::topic::frontmatter_key::QUESTION;
use crate::topic::frontmatter_key::ROUND;
use crate::topic::frontmatter_key::ROUNDS_COVERED;
use crate::topic::frontmatter_key::ROUND_COUNT;
use crate::topic::frontmatter_key::SOURCE_PROFILE;
use crate::topic::frontmatter_key::SOURCE_PROFILES;
use crate::topic::frontmatter_key::STATUS;
use crate::topic::stored::StoredValue;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Member {
    pub path: String,
    pub frontmatter: Frontmatter,
}

impl Member {
    #[must_use]
    pub fn of(path: &str, frontmatter: &FrontmatterState) -> Self {
        let frontmatter = match frontmatter {
            FrontmatterState::Parsed(mapping) => {
                Frontmatter::Parsed(Box::new(Fields::read(|key| {
                    mapping
                        .get(key)
                        .map_or(StoredValue::Absent, StoredValue::from)
                })))
            }
            FrontmatterState::Malformed => Frontmatter::Malformed,
            FrontmatterState::Absent => Frontmatter::Absent,
        };
        Self {
            path: path.to_owned(),
            frontmatter,
        }
    }

    #[must_use]
    pub fn fields(&self) -> Option<&Fields> {
        match &self.frontmatter {
            Frontmatter::Parsed(fields) => Some(fields),
            Frontmatter::Malformed | Frontmatter::Absent => None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Frontmatter {
    Parsed(Box<Fields>),
    Malformed,
    Absent,
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Fields {
    pub kind: Option<String>,
    pub status: Option<String>,
    pub primary: Option<String>,
    pub round_count: StoredCount,
    pub rounds_covered: StoredCount,
    pub round: StoredCount,
    pub question: Option<String>,
    pub source_profile: Option<String>,
    pub source_profiles: Option<Vec<String>>,
}

impl Fields {
    #[must_use]
    pub fn read(value_at: impl Fn(&str) -> StoredValue) -> Self {
        Self {
            kind: value_at(KIND).rendered(),
            status: value_at(STATUS).rendered(),
            primary: value_at(PRIMARY).text(),
            round_count: StoredCount::read(&value_at(ROUND_COUNT)),
            rounds_covered: StoredCount::read(&value_at(ROUNDS_COVERED)),
            round: StoredCount::read(&value_at(ROUND)),
            question: value_at(QUESTION).text(),
            source_profile: value_at(SOURCE_PROFILE).text(),
            source_profiles: value_at(SOURCE_PROFILES).text_list(),
        }
    }
}

#[cfg(test)]
mod tests {
    use corpus::frontmatter::FrontmatterState;

    use super::Fields;
    use super::Frontmatter;
    use super::Member;
    use crate::topic::counts::StoredCount;
    use crate::topic::stored::StoredValue;
    use crate::topic::stored::StructureKind;

    fn text(text: &str) -> StoredValue {
        StoredValue::Text(text.to_owned())
    }

    fn fields_of(stored: &[(&str, StoredValue)]) -> Fields {
        Fields::read(|key| {
            stored
                .iter()
                .find(|(stored_key, _)| *stored_key == key)
                .map_or(StoredValue::Absent, |(_, value)| value.clone())
        })
    }

    fn everywhere(value: &StoredValue) -> Fields {
        Fields::read(|_| value.clone())
    }

    #[test]
    fn fields_read_each_key_through_its_rule() {
        let fields = fields_of(&[
            ("kind", text("finding")),
            ("status", text("complete")),
            ("primary", text("synthesis.md")),
            ("round_count", StoredValue::Integer(3)),
            ("rounds_covered", text("2")),
            ("round", StoredValue::Integer(1)),
            ("question", text("What does caching cost?")),
            ("source_profile", text("web")),
            (
                "source_profiles",
                StoredValue::TextList(vec![
                    "web".to_owned(),
                    "arxiv".to_owned(),
                ]),
            ),
        ]);

        assert_eq!(
            fields,
            Fields {
                kind: Some("finding".to_owned()),
                status: Some("complete".to_owned()),
                primary: Some("synthesis.md".to_owned()),
                round_count: StoredCount::Count(3),
                rounds_covered: StoredCount::Count(2),
                round: StoredCount::Count(1),
                question: Some("What does caching cost?".to_owned()),
                source_profile: Some("web".to_owned()),
                source_profiles: Some(vec![
                    "web".to_owned(),
                    "arxiv".to_owned()
                ]),
            }
        );
    }

    #[test]
    fn a_null_or_structured_kind_is_no_kind() {
        for value in [
            StoredValue::Null,
            StoredValue::TextList(vec!["finding".to_owned()]),
            StoredValue::Structure(StructureKind::Mapping),
        ] {
            let fields = fields_of(&[("kind", value.clone())]);

            assert_eq!(fields.kind, None, "{value:?}");
        }
    }

    #[test]
    fn a_scalar_kind_or_status_is_read_as_its_text() {
        for (value, read) in [
            (StoredValue::Integer(3), "3"),
            (StoredValue::Scalar("true".to_owned()), "true"),
            (text("finding"), "finding"),
        ] {
            let fields = everywhere(&value);

            assert_eq!(fields.kind.as_deref(), Some(read), "{value:?}");
            assert_eq!(fields.status.as_deref(), Some(read), "{value:?}");
        }
    }

    #[test]
    fn a_question_source_profile_or_primary_is_read_only_from_text() {
        for value in [
            StoredValue::Integer(3),
            StoredValue::Scalar("true".to_owned()),
            StoredValue::Null,
            StoredValue::TextList(vec!["web".to_owned()]),
        ] {
            let fields = everywhere(&value);

            assert_eq!(fields.question, None, "{value:?}");
            assert_eq!(fields.source_profile, None, "{value:?}");
            assert_eq!(fields.primary, None, "{value:?}");
        }
        let fields = everywhere(&text("web"));
        assert_eq!(fields.question.as_deref(), Some("web"));
        assert_eq!(fields.source_profile.as_deref(), Some("web"));
        assert_eq!(fields.primary.as_deref(), Some("web"));
    }

    #[test]
    fn source_profiles_are_read_only_from_a_list_of_text() {
        for value in [
            text("web"),
            StoredValue::Null,
            StoredValue::Structure(StructureKind::List),
            StoredValue::Structure(StructureKind::Mapping),
        ] {
            let fields = fields_of(&[("source_profiles", value.clone())]);

            assert_eq!(fields.source_profiles, None, "{value:?}");
        }
        let empty = fields_of(&[(
            "source_profiles",
            StoredValue::TextList(Vec::new()),
        )]);
        assert_eq!(empty.source_profiles, Some(Vec::new()));
    }

    fn member_with(frontmatter: Frontmatter) -> Member {
        Member {
            path: "brief.md".to_owned(),
            frontmatter,
        }
    }

    #[test]
    fn a_member_with_parsed_frontmatter_has_fields() {
        let fields = fields_of(&[("kind", text("brief"))]);

        let member = member_with(Frontmatter::Parsed(Box::new(fields.clone())));

        assert_eq!(member.fields(), Some(&fields));
    }

    #[test]
    fn a_member_with_malformed_frontmatter_has_no_fields() {
        assert_eq!(member_with(Frontmatter::Malformed).fields(), None);
    }

    #[test]
    fn a_member_with_absent_frontmatter_has_no_fields() {
        assert_eq!(member_with(Frontmatter::Absent).fields(), None);
    }

    #[test]
    fn a_member_of_malformed_or_absent_frontmatter_has_no_fields() {
        for (state, frontmatter) in [
            (FrontmatterState::Malformed, Frontmatter::Malformed),
            (FrontmatterState::Absent, Frontmatter::Absent),
        ] {
            let member = Member::of("findings/01-a-web.md", &state);

            assert_eq!(
                member,
                Member {
                    path: "findings/01-a-web.md".to_owned(),
                    frontmatter,
                }
            );
        }
    }
}
