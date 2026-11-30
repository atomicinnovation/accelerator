//! What every `research topic` subcommand shares: resolving the set a slug
//! names, and the output one call prints.

use std::path::Path;
use std::path::PathBuf;

use corpus::DocTypeKey;
use corpus_adapters::resolve::resolve_document;
use corpus_adapters::resolve::Resolution;

use crate::context::ProjectContext;

const DOC_TYPE: &str = "topic-research";

/// What one call prints: the plan on stdout, its warnings on stderr.
#[derive(Debug, Default)]
pub struct Printed {
    pub stdout: String,
    pub stderr: String,
}

/// Why no set root was resolved.
#[derive(Debug)]
pub enum SetError {
    UnreadableConfig(String),
    UnassembledCatalogue(String),
    Unresolved(String),
}

impl From<corpus::doc_type::CatalogueError> for SetError {
    fn from(error: corpus::doc_type::CatalogueError) -> Self {
        Self::UnassembledCatalogue(format!(
            "the doc type catalogue cannot be assembled: {error}"
        ))
    }
}

impl From<SetError> for String {
    fn from(error: SetError) -> Self {
        match error {
            SetError::UnreadableConfig(message)
            | SetError::UnassembledCatalogue(message)
            | SetError::Unresolved(message) => message,
        }
    }
}

/// The canonical root of the set `slug` names.
///
/// # Errors
///
/// [`SetError::UnreadableConfig`] when the configured directory cannot be
/// read, [`SetError::UnassembledCatalogue`] when the doc type catalogue
/// cannot be assembled, and [`SetError::Unresolved`] when `slug` resolves
/// to no set.
pub fn resolve_set(
    project: &ProjectContext,
    cwd: &Path,
    slug: &str,
) -> Result<PathBuf, SetError> {
    let sets = project
        .type_dir(DocTypeKey::TOPIC_RESEARCH)
        .map_err(SetError::UnreadableConfig)?;
    let catalogue = declarations::catalogue()?;
    let Resolution::Resolved(set_root) =
        resolve_document(&catalogue, cwd, DOC_TYPE, slug, |_| Ok(sets))
    else {
        return Err(SetError::Unresolved(format!(
            "E_TOPIC_RESEARCH_UNRESOLVED: no topic-research set '{slug}'"
        )));
    };
    Ok(set_root)
}

#[cfg(test)]
mod tests {
    use corpus::doc_type::CatalogueError;
    use corpus::DocTypeKey;

    use super::SetError;

    #[test]
    fn a_catalogue_that_cannot_be_assembled_is_not_a_config_fault() {
        let error = SetError::from(CatalogueError::KanbanSet {
            kind: DocTypeKey::TOPIC_RESEARCH,
        });

        assert!(
            matches!(&error, SetError::UnassembledCatalogue(_)),
            "{error:?}"
        );
        assert!(String::from(error)
            .starts_with("the doc type catalogue cannot be assembled: "));
    }
}
