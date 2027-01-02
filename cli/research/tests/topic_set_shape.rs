use std::num::NonZeroU32;

use corpus::set::MemberKind;
use corpus::set::MemberSlot;
use corpus::set::SetDeclaration;
use corpus::set::SetMatcher;
use corpus::set::SetPlace;
use corpus::set::SetShape;
use research::topic::layout::kind::RoundDocument;
use research::topic::layout::kind::TopicMemberKind;
use research::topic::layout::lineage::Lineage;
use research::topic::layout::note_ref::NoteRef;
use research::topic::layout::slug::ReportSlug;
use research::topic::layout::slug::TakenNames;
use research::topic::layout::stem::Stem;
use research::topic::layout::BRIEF;
use research::topic::layout::OUTLINE;
use research::topic::layout::SYNTHESIS;
use research::topic::member::Fields;
use research::topic::member::Frontmatter;
use research::topic::member::Member;
use research::topic::recognition::Recognitions;
use research_declarations::topic::SET;

fn every_built_member() -> Option<Vec<(String, TopicMemberKind)>> {
    let finding = Stem::allocated(1, "cost-model", "web")?;
    let nested = Lineage::root()
        .child(NonZeroU32::MIN)
        .child(NonZeroU32::new(3)?);
    let report = ReportSlug::from("What does caching cost?");
    Some(vec![
        (BRIEF.to_owned(), TopicMemberKind::Brief),
        (OUTLINE.to_owned(), TopicMemberKind::Outline),
        (SYNTHESIS.to_owned(), TopicMemberKind::Synthesis),
        (finding.finding_path(), TopicMemberKind::Finding),
        (
            Stem::allocated(12, "latency", "scholarly")?.finding_path(),
            TopicMemberKind::Finding,
        ),
        (
            NoteRef {
                stem: finding.clone(),
                lineage: Lineage::root(),
            }
            .path(),
            TopicMemberKind::LevelNote,
        ),
        (
            NoteRef {
                stem: finding,
                lineage: nested,
            }
            .path(),
            TopicMemberKind::LevelNote,
        ),
        (
            report.free_report_path(&TakenNames::default()),
            TopicMemberKind::Report,
        ),
        (
            report.free_report_path(&TakenNames::listed(vec![
                "what-does-caching-cost.md".to_owned(),
            ])),
            TopicMemberKind::Report,
        ),
    ])
}

fn every_built_path() -> Option<Vec<String>> {
    Some(
        every_built_member()?
            .into_iter()
            .map(|(path, _)| path)
            .collect(),
    )
}

fn member_of_kind(path: &str, kind: TopicMemberKind) -> Member {
    Member {
        path: path.to_owned(),
        frontmatter: Frontmatter::Parsed(Box::new(Fields {
            kind: Some(kind.name().to_owned()),
            ..Fields::default()
        })),
    }
}

#[test]
fn every_path_a_topic_set_builds_is_a_document_member_of_its_shape(
) -> Result<(), String> {
    let set = SetMatcher::new(&SET).map_err(|error| format!("{error:?}"))?;
    let paths = every_built_path().ok_or("a path builder refused")?;
    assert_eq!(paths.len(), 9);
    for path in paths {
        assert_eq!(
            set.classify(&path),
            Some(SetPlace::Member(MemberKind::Document)),
            "{path}"
        );
    }
    Ok(())
}

fn alone(slot: &'static MemberSlot) -> &'static SetDeclaration {
    Box::leak(Box::new(SetDeclaration {
        shape: SetShape {
            root: SET.shape.root,
            member_slots: std::slice::from_ref(slot),
        },
        presentation: SET.presentation,
        status_ramp: None,
    }))
}

#[test]
fn every_slot_of_a_topic_set_holds_a_path_it_builds() -> Result<(), String> {
    let paths = every_built_path().ok_or("a path builder refused")?;
    for slot in SET.shape.member_slots {
        let matcher = SetMatcher::new(alone(slot))
            .map_err(|error| format!("{error:?}"))?;
        assert!(
            paths.iter().any(|path| {
                matcher.classify(path) == Some(SetPlace::Member(slot.kind))
            }),
            "no built path fills {}",
            slot.pattern
        );
    }
    Ok(())
}

#[test]
fn every_built_path_is_recognised_as_the_kind_it_was_built_as(
) -> Result<(), String> {
    let built = every_built_member().ok_or("a path builder refused")?;
    let members: Vec<Member> = built
        .iter()
        .map(|(path, kind)| member_of_kind(path, *kind))
        .collect();

    let recognitions = Recognitions::of(&members);

    for (path, kind) in &built {
        assert!(
            recognitions
                .recognised(*kind)
                .any(|member| member.path == *path),
            "{path} is not recognised as {kind:?}"
        );
    }
    assert!(recognitions.unrecognised().is_empty());
    Ok(())
}

const ROUND_DOCUMENT_CANDIDATES: [&str; 5] = [
    "outline.md",
    "outline.MD",
    "Outline.md",
    "brief.Md",
    "Brief.md",
];

#[test]
fn every_round_document_name_the_shape_admits_is_present() -> Result<(), String>
{
    let set = SetMatcher::new(&SET).map_err(|error| format!("{error:?}"))?;
    let admitted: Vec<&str> = ROUND_DOCUMENT_CANDIDATES
        .into_iter()
        .filter(|name| set.classify(name).is_some())
        .collect();

    assert_eq!(admitted, ["outline.md", "outline.MD", "brief.Md"]);
    for name in admitted {
        assert!(
            RoundDocument::ALL
                .iter()
                .any(|document| document.is_present_as(name)),
            "{name}"
        );
    }
    Ok(())
}

#[test]
fn a_stem_in_another_case_is_present_but_outside_the_shape(
) -> Result<(), String> {
    let set = SetMatcher::new(&SET).map_err(|error| format!("{error:?}"))?;
    for (name, document) in [
        ("Outline.md", RoundDocument::Outline),
        ("Brief.md", RoundDocument::Brief),
    ] {
        assert!(document.is_present_as(name), "{name}");
        assert_eq!(set.classify(name), None, "{name}");
    }
    Ok(())
}
