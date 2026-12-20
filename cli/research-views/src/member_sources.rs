//! The Sources section of each topic-research document whose body was read.

use std::collections::BTreeMap;

use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
use corpus::set::page::SetSnapshot;
use research::topic::sources_section::SourcesSection;

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct MemberSources(BTreeMap<String, SourcesSection>);

impl MemberSources {
    #[must_use]
    pub fn read_from(set: &SetSnapshot, bodies: &Bodies) -> Self {
        Self(
            set.document_paths()
                .into_iter()
                .filter_map(|path| match bodies.body(&path) {
                    Some(BodyRead::Read(body)) => {
                        let section = SourcesSection::parse(body);
                        Some((path, section))
                    }
                    Some(BodyRead::Unreadable) | None => None,
                })
                .collect(),
        )
    }

    #[must_use]
    pub fn section(&self, path: &str) -> Option<&SourcesSection> {
        self.0.get(path)
    }
}
