//! Which names directly in a set's `findings/` and `reports/` a reader takes
//! as a finding or a report, and which paths under `findings/` it takes as a
//! level note.
//!
//! A reader admits any visible numbered Markdown name;
//! `finding_path::is_finding_path` is the stricter rule for the stems a
//! writer may create.

use std::path::Path;

use crate::topic::layout::lineage::Lineage;
use crate::topic::layout::stem::Stem;
use crate::topic::layout::FINDINGS;
use crate::topic::layout::LEVELS_SUFFIX;

#[must_use]
pub fn is_markdown_name(name: &str) -> bool {
    Path::new(name)
        .extension()
        .is_some_and(|extension| extension == "md")
}

#[must_use]
pub fn is_finding_entry(name: &str) -> bool {
    is_visible_markdown(name) && Stem::index_of(name).is_some()
}

/// The stem whose `.levels/` tree a finding entry was composed from, when
/// its name is one the planner could have allocated.
#[must_use]
pub fn finding_stem(name: &str) -> Option<Stem> {
    if !is_finding_entry(name) {
        return None;
    }
    let (stem, _) = name.rsplit_once('.')?;
    Stem::parse(stem)
}

#[must_use]
pub fn is_report_entry(name: &str) -> bool {
    is_visible_markdown(name)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LevelNoteEntry {
    pub finding_basename: String,
    pub lineage: Lineage,
}

impl LevelNoteEntry {
    #[must_use]
    pub fn parse(under_findings: &str) -> Option<Self> {
        let (levels, note) = under_findings.split_once('/')?;
        let finding_basename = levels.strip_suffix(LEVELS_SUFFIX)?;
        if !is_finding_entry(&format!("{finding_basename}.md"))
            || !is_markdown_name(note)
        {
            return None;
        }
        let lineage = Lineage::parse(note.strip_suffix(".md")?)?;
        Some(Self {
            finding_basename: finding_basename.to_owned(),
            lineage,
        })
    }

    /// The set-relative path of the finding this level note was composed
    /// for.
    #[must_use]
    pub fn finding_path(&self) -> String {
        format!("{FINDINGS}/{}.md", self.finding_basename)
    }
}

fn is_visible_markdown(name: &str) -> bool {
    !name.starts_with('.')
        && Path::new(name)
            .extension()
            .is_some_and(|extension| extension.eq_ignore_ascii_case("md"))
}

#[cfg(test)]
mod tests {
    use super::finding_stem;
    use super::is_finding_entry;
    use super::is_markdown_name;
    use super::is_report_entry;
    use super::LevelNoteEntry;
    use crate::topic::layout::lineage::Lineage;
    use crate::topic::layout::stem::Stem;

    #[test]
    fn a_numbered_visible_markdown_entry_is_a_finding() {
        assert!(is_finding_entry("01-a-web.md"));
        assert!(is_finding_entry("07-a-web.MD"));
    }

    #[test]
    fn an_unnumbered_or_hidden_entry_is_no_finding() {
        for name in ["notes.md", ".03-c-web.md.invalid", "01-a-web.levels"] {
            assert!(!is_finding_entry(name), "{name:?}");
        }
    }

    #[test]
    fn a_visible_markdown_entry_is_a_report() {
        assert!(is_report_entry("a.md"));
        assert!(!is_report_entry(".c.md"));
        assert!(!is_report_entry("notes.txt"));
    }

    #[test]
    fn a_finding_entry_names_its_stem_whatever_its_extension_s_case() {
        for name in ["07-a-web.md", "07-a-web.MD"] {
            assert_eq!(finding_stem(name), Stem::parse("07-a-web"), "{name:?}");
        }
    }

    #[test]
    fn an_entry_outside_the_stem_alphabet_names_no_stem() {
        for name in ["notes.md", "01-A-Web.md", ".01-a-web.md", "01-a-web"] {
            assert_eq!(finding_stem(name), None, "{name:?}");
        }
    }

    #[test]
    fn a_markdown_name_has_a_lower_case_md_extension() {
        assert!(is_markdown_name("a.md"));
        for name in ["a.MD", "a.Md", "a.txt", "a", "a.md.bak"] {
            assert!(!is_markdown_name(name), "{name:?}");
        }
    }

    #[test]
    fn a_level_note_entry_names_its_finding_and_lineage() {
        let entry = LevelNoteEntry::parse("01-a-web.levels/3-2-1.md");

        assert_eq!(
            entry,
            Lineage::parse("3-2-1").map(|lineage| LevelNoteEntry {
                finding_basename: "01-a-web".to_owned(),
                lineage,
            })
        );
        assert_eq!(
            entry.map(|entry| entry.finding_path()).as_deref(),
            Some("findings/01-a-web.md")
        );
    }

    #[test]
    fn a_level_note_entry_joins_a_hand_named_finding() {
        assert_eq!(
            LevelNoteEntry::parse("07-Hand Named.levels/1.md")
                .map(|entry| entry.finding_path())
                .as_deref(),
            Some("findings/07-Hand Named.md")
        );
    }

    #[test]
    fn a_level_note_entry_needs_a_lower_case_md_extension() {
        for path in ["01-a-web.levels/1.MD", "01-a-web.levels/1.Md"] {
            assert_eq!(LevelNoteEntry::parse(path), None, "{path:?}");
        }
    }

    #[test]
    fn a_level_note_entry_needs_a_finding_entry_name_and_a_lineage() {
        for path in [
            "notes.levels/1.md",
            ".01-a-web.levels/1.md",
            "01-a-web.levels/2.md",
            "01-a-web.levels/2-0.md",
            "01-a-web/1.md",
            "01-a-web.LEVELS/1.md",
            "01-a-web.levels/sub/1.md",
            "01-a-web.levels/.1.md",
            "01-a-web.md",
            "",
        ] {
            assert_eq!(LevelNoteEntry::parse(path), None, "{path:?}");
        }
    }
}
