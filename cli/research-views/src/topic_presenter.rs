use corpus::set::page::Bodies;
use corpus::set::page::BodyRead;
use corpus::set::page::SetPageDocument;
use corpus::set::page::SetPresenter;
use corpus::set::page::SetSnapshot;
use corpus::set::SetDeclaration;
use research::topic::member::Member;
use research::topic::reading::TopicReading;
use research::topic::recognition::Recognitions;
use research::topic::round_documents::OutlineText;

use crate::member_sources::MemberSources;
use crate::topic_page::topic_page;
use crate::unicode_tables::UnicodeTables;

#[derive(Debug, Clone, Copy, Default)]
pub struct TopicPresenter;

impl SetPresenter for TopicPresenter {
    fn declaration(&self) -> &'static SetDeclaration {
        &research_declarations::topic::SET
    }

    fn name(&self) -> &'static str {
        "topic"
    }

    fn bodies_needed(&self, set: &SetSnapshot) -> Vec<String> {
        let (_, recognitions) = judged(set);
        OutlineText::path_to_read(&recognitions)
            .map(str::to_owned)
            .into_iter()
            .collect()
    }

    fn present(&self, set: &SetSnapshot, bodies: &Bodies) -> SetPageDocument {
        let (root, recognitions) = judged(set);
        let outline =
            OutlineText::read(&recognitions, |path| match bodies.body(path) {
                Some(BodyRead::Read(text)) => OutlineText::Read(text.clone()),
                Some(BodyRead::Unreadable) | None => OutlineText::Unreadable,
            });
        topic_page(
            &TopicReading::of(
                &set.set_id,
                &root,
                &recognitions,
                outline,
                &UnicodeTables,
            ),
            &MemberSources::read_from(set, bodies),
        )
    }
}

fn judged(set: &SetSnapshot) -> (Member, Recognitions) {
    let members: Vec<Member> = set
        .members
        .iter()
        .map(|record| Member::of(&record.path, &record.frontmatter))
        .collect();
    (
        Member::of(&set.root.path, &set.root.frontmatter),
        Recognitions::of(&members),
    )
}
