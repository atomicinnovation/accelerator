//! The Sources section of each topic-research document whose body was read.

use std::collections::BTreeMap;

use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
use corpus::set::page::SetSnapshot;
use research::topic::sources_section::SourcesSection;

#[must_use]
pub fn documents_of(set: &SetSnapshot) -> Vec<String> {
    std::iter::once(&set.root)
        .chain(&set.members)
        .map(|record| record.path.clone())
        .collect()
}

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct MemberSources<'body>(BTreeMap<String, SourcesSection<'body>>);

impl<'body> MemberSources<'body> {
    #[must_use]
    pub fn read_from(set: &SetSnapshot, bodies: &'body Bodies) -> Self {
        Self(
            documents_of(set)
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
    pub fn section(&self, path: &str) -> Option<&SourcesSection<'body>> {
        self.0.get(path)
    }
}
