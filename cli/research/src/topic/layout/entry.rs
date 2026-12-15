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
use crate::topic::layout::REPORTS;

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
    pub fn at(set_relative_path: &str) -> Option<Self> {
        Self::parse(
            set_relative_path
                .strip_prefix(FINDINGS)?
                .strip_prefix('/')?,
        )
    }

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

    #[must_use]
    pub fn finding_path(&self) -> String {
        format!("{FINDINGS}/{}.md", self.finding_basename)
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum NameRemedy {
    RenameTo(String),
    RemoveOrMergeInto(String),
}

impl NameRemedy {
    #[must_use]
    pub const fn of(target: String, taken: bool) -> Self {
        if taken {
            Self::RemoveOrMergeInto(target)
        } else {
            Self::RenameTo(target)
        }
    }

    #[must_use]
    pub const fn name(&self) -> &'static str {
        match self {
            Self::RenameTo(_) => "rename-to",
            Self::RemoveOrMergeInto(_) => "remove-or-merge-into",
        }
    }

    #[must_use]
    pub fn fix(&self) -> String {
        match self {
            Self::RenameTo(name) => format!("rename it to {name}"),
            Self::RemoveOrMergeInto(name) => {
                format!("remove it or merge it into {name}")
            }
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MisnamedExtension {
    path: String,
    remedy: NameRemedy,
}

impl MisnamedExtension {
    /// Judges `name` against the other names of its own directory listing,
    /// never a path probe, which a case-insensitive filesystem would answer
    /// with the entry itself.
    #[must_use]
    pub fn of(
        directory: &str,
        name: &str,
        siblings: &[String],
    ) -> Option<Self> {
        if is_markdown_name(name) {
            return None;
        }
        let target = with_lower_case_extension(name)?;
        if !is_entry_in(directory, &target) {
            return None;
        }
        let taken = siblings.contains(&target);
        Some(Self {
            path: format!("{directory}/{name}"),
            remedy: NameRemedy::of(target, taken),
        })
    }

    #[must_use]
    pub fn path(&self) -> &str {
        &self.path
    }

    #[must_use]
    pub const fn remedy(&self) -> &NameRemedy {
        &self.remedy
    }
}

fn with_lower_case_extension(name: &str) -> Option<String> {
    let (stem, extension) = name.rsplit_once('.')?;
    Some(format!("{stem}.{}", extension.to_ascii_lowercase()))
}

fn is_entry_in(directory: &str, name: &str) -> bool {
    match directory {
        FINDINGS => is_finding_entry(name),
        REPORTS => is_report_entry(name),
        _ => LevelNoteEntry::at(&format!("{directory}/{name}")).is_some(),
    }
}

fn is_visible_markdown(name: &str) -> bool {
    !name.starts_with('.') && is_markdown_name(name)
}

#[cfg(test)]
mod tests {
    use super::finding_stem;
    use super::is_finding_entry;
    use super::is_markdown_name;
    use super::is_report_entry;
    use super::LevelNoteEntry;
    use super::MisnamedExtension;
    use super::NameRemedy;
    use crate::topic::layout::lineage::Lineage;
    use crate::topic::layout::stem::Stem;

    #[test]
    fn a_numbered_visible_markdown_entry_is_a_finding() {
        assert!(is_finding_entry("01-a-web.md"));
    }

    #[test]
    fn a_finding_entry_needs_a_lower_case_md_extension() {
        for name in ["07-a-web.MD", "07-a-web.Md"] {
            assert!(!is_finding_entry(name), "{name:?}");
        }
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
    fn a_report_entry_needs_a_lower_case_md_extension() {
        for name in ["cost.MD", "cost.Md"] {
            assert!(!is_report_entry(name), "{name:?}");
        }
    }

    #[test]
    fn a_finding_entry_names_its_stem() {
        assert_eq!(finding_stem("07-a-web.md"), Stem::parse("07-a-web"));
    }

    #[test]
    fn a_finding_entry_with_an_upper_case_extension_names_no_stem() {
        for name in ["07-a-web.MD", "07-a-web.Md"] {
            assert_eq!(finding_stem(name), None, "{name:?}");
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
    fn a_name_remedy_renames_unless_the_name_is_taken() {
        let renamed = NameRemedy::of("cost.md".to_owned(), false);
        let merged = NameRemedy::of("cost.md".to_owned(), true);

        assert_eq!(
            [
                (renamed.name(), renamed.fix()),
                (merged.name(), merged.fix())
            ],
            [
                ("rename-to", "rename it to cost.md".to_owned()),
                (
                    "remove-or-merge-into",
                    "remove it or merge it into cost.md".to_owned()
                ),
            ]
        );
    }

    #[test]
    fn a_level_note_entry_is_found_only_below_findings() {
        assert_eq!(
            LevelNoteEntry::at("findings/01-a-web.levels/3-2-1.md"),
            LevelNoteEntry::parse("01-a-web.levels/3-2-1.md")
        );
        for path in [
            "01-a-web.levels/3-2-1.md",
            "reports/01-a-web.levels/1.md",
            "findingsx/01-a-web.levels/1.md",
        ] {
            assert_eq!(LevelNoteEntry::at(path), None, "{path:?}");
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

    fn listing(names: &[&str]) -> Vec<String> {
        names.iter().map(|name| (*name).to_owned()).collect()
    }

    fn judged(
        directory: &str,
        name: &str,
        siblings: &[&str],
    ) -> Option<(String, NameRemedy)> {
        MisnamedExtension::of(directory, name, &listing(siblings)).map(
            |misnamed| (misnamed.path().to_owned(), misnamed.remedy().clone()),
        )
    }

    fn renamed(path: &str, to: &str) -> (String, NameRemedy) {
        (path.to_owned(), NameRemedy::RenameTo(to.to_owned()))
    }

    #[test]
    fn an_entry_right_but_for_its_extension_case_is_a_misnamed_extension() {
        for (directory, name, path, to) in [
            (
                "findings",
                "07-a-web.MD",
                "findings/07-a-web.MD",
                "07-a-web.md",
            ),
            (
                "findings",
                "07-a-web.Md",
                "findings/07-a-web.Md",
                "07-a-web.md",
            ),
            (
                "findings/07-a-web.levels",
                "1.MD",
                "findings/07-a-web.levels/1.MD",
                "1.md",
            ),
            ("reports", "cost.MD", "reports/cost.MD", "cost.md"),
        ] {
            assert_eq!(
                judged(directory, name, &[name]),
                Some(renamed(path, to)),
                "{path:?}"
            );
        }
    }

    #[test]
    fn a_name_that_would_not_be_an_entry_in_any_case_is_no_misnamed_extension()
    {
        for (directory, name) in [
            ("findings", "notes.MD"),
            ("findings", ".07-a-web.MD"),
            ("findings", "07-a-web.md.invalid"),
            ("findings", "07-a-web.md"),
            ("reports", ".c.MD"),
            ("reports", "cost.md"),
            ("reports", "cost.txt"),
            ("findings/07-a-web.levels", "2-0.MD"),
            ("findings/07-a-web.levels", "1.md"),
            ("notes", "07-a-web.MD"),
        ] {
            assert_eq!(judged(directory, name, &[name]), None, "{name:?}");
        }
    }

    #[test]
    fn a_misnamed_extension_whose_lower_case_name_is_taken_is_removed_or_merged(
    ) {
        let merged = |path: &str, into: &str| {
            Some((
                path.to_owned(),
                NameRemedy::RemoveOrMergeInto(into.to_owned()),
            ))
        };
        assert_eq!(
            judged("findings", "07-a-web.MD", &["07-a-web.MD", "07-a-web.md"]),
            merged("findings/07-a-web.MD", "07-a-web.md")
        );
    }

    #[test]
    fn a_misnamed_extension_s_lower_case_name_is_taken_only_by_an_exact_match()
    {
        for name in ["07-a-web.MD", "07-a-web.Md"] {
            assert_eq!(
                judged("findings", name, &["07-a-web.MD", "07-a-web.Md"]),
                Some(renamed(&format!("findings/{name}"), "07-a-web.md")),
                "{name:?}"
            );
        }
        assert_eq!(
            judged(
                "findings",
                "07-Hand Named.MD",
                &["07-Hand Named.MD", "07-hand named.md"]
            ),
            Some(renamed("findings/07-Hand Named.MD", "07-Hand Named.md"))
        );
    }

    #[test]
    fn a_hand_named_entry_s_lower_case_name_is_taken_by_its_exact_twin() {
        assert_eq!(
            judged(
                "findings",
                "07-Hand Named.MD",
                &["07-Hand Named.MD", "07-Hand Named.md"]
            ),
            Some((
                "findings/07-Hand Named.MD".to_owned(),
                NameRemedy::RemoveOrMergeInto("07-Hand Named.md".to_owned()),
            ))
        );
    }
}
