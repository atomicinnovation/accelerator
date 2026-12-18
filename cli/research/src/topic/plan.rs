//! Planning a `conduct` round: which pairs an outline asks for, which of them
//! a retained finding already answers, and what each outstanding pair needs
//! next.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use crate::topic::claims::ClaimedIndexes;
use crate::topic::claims::IndexClaim;
use crate::topic::evidence::Finding;
use crate::topic::evidence::LevelsDirectory;
use crate::topic::layout::entry::MisnamedExtension;
use crate::topic::layout::kind::RoundDocument;
use crate::topic::layout::note_ref::NoteRef;
use crate::topic::layout::stem::Stem;
use crate::topic::outline::Outline;
use crate::topic::outline::OutlineItem;
use crate::topic::outline::Pair;
use crate::topic::question::NormalisedQuestion;
use crate::topic::question::UnicodeText;
use crate::topic::round_documents::UnreadDocument;
use crate::topic::tree::derive;
use crate::topic::tree::Depth;
use crate::topic::tree::Derivation;
use crate::topic::tree::Stage;
use crate::topic::tree::Trim;
use crate::topic::tree::WorstCaseTree;

/// Everything a round plan is derived from, read from one set.
#[derive(Debug, Clone, Default)]
pub struct RoundInputs {
    pub outline: Outline,
    pub findings: Vec<Finding>,
    pub quarantined: Vec<IndexClaim>,
    /// The brief's `source_profiles`.
    pub source_profiles: Vec<String>,
    /// The profiles with an installed `<name>-profile` skill.
    pub available_profiles: Vec<String>,
    /// Installed profiles whose name no stem can end in, so none is offered.
    pub unallocatable_profiles: Vec<String>,
    pub levels: Vec<LevelsDirectory>,
    pub depth: Depth,
    /// The indexes the run planning this round has already claimed.
    pub claims: ClaimedIndexes,
    pub unread: Vec<UnreadDocument>,
    pub misnamed_extensions: Vec<MisnamedExtension>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RoundPlan {
    pub items: Vec<ItemStatus>,
    pub pairs: Vec<OutstandingPair>,
    pub skipped: Vec<Skip>,
    pub warnings: Vec<Warning>,
    pub shallow: Vec<ShallowFinding>,
    pub trims: Vec<Trim>,
    /// The index each focus area with an outstanding pair was planned at.
    pub claims: ClaimedIndexes,
    pub highest_round: Option<u32>,
    pub unread: Vec<UnreadDocument>,
}

/// Whether an outline item is complete: it has at least one eligible pair,
/// and a retained finding answers every one.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemStatus {
    pub line: usize,
    pub question: String,
    pub complete: bool,
    pub held_back: Option<HoldBack>,
}

/// Why `conduct` cannot finish an item, though it may have no pair left to
/// research.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum HoldBack {
    /// Every profile any asking of its question names is skipped. Only the
    /// question's first asking is held back, carrying every asking's skips.
    Skipped(Vec<Skip>),
    IndexesExhausted,
}

/// A pair no retained finding answers yet, under the stem its finding and
/// level notes are named by.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct OutstandingPair {
    pub pair: Pair,
    pub stem: Stem,
    pub stage: Stage,
    pub worst_case: WorstCaseTree,
}

/// A retained finding researched to less than the requested depth, which
/// `conduct` does not deepen again.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ShallowFinding {
    pub stem: Stem,
    pub depth: Depth,
}

/// A pair `conduct` cannot research.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Skip {
    pub pair: Pair,
    pub reason: SkipReason,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SkipReason {
    NotInBrief,
    NotInstalled,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ConductStop {
    OutlineNotRead(UnreadDocument),
    MisnamedExtensions(Vec<MisnamedExtension>),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Warning {
    UnseparatedProfiles { line: usize },
    UnmatchedFinding { name: String, question: String },
    IndexesExhausted { question: String },
    UnallocatableProfile { name: String },
}

impl RoundPlan {
    #[must_use]
    pub fn of(inputs: &RoundInputs, unicode: &dyn UnicodeText) -> Self {
        Planner::new(inputs, unicode).plan()
    }

    pub(crate) fn rejects(&self, at: &NoteRef) -> bool {
        self.pairs
            .iter()
            .filter(|pair| pair.stem == at.stem)
            .any(|pair| match &pair.stage {
                Stage::ResearchNodes(nodes) => nodes.iter().any(|node| {
                    node.lineage == at.lineage && node.rejected.is_some()
                }),
                Stage::SinglePass | Stage::Compose(_) => false,
            })
    }
}

impl RoundInputs {
    #[must_use]
    pub fn stop(&self) -> Option<ConductStop> {
        if !self.misnamed_extensions.is_empty() {
            let mut misnamed = self.misnamed_extensions.clone();
            misnamed.sort_by(|a, b| a.path().cmp(b.path()));
            return Some(ConductStop::MisnamedExtensions(misnamed));
        }
        self.unread_outline()
            .cloned()
            .map(ConductStop::OutlineNotRead)
    }

    fn unread_outline(&self) -> Option<&UnreadDocument> {
        self.unread
            .iter()
            .find(|unread| unread.document == RoundDocument::Outline)
    }

    pub(crate) fn with_findings_quarantined(
        mut self,
        stems: &[Stem],
        unicode: &dyn UnicodeText,
    ) -> Self {
        let (set_aside, kept): (Vec<Finding>, Vec<Finding>) =
            self.findings.into_iter().partition(|finding| {
                finding.stem().is_some_and(|stem| stems.contains(stem))
            });
        self.findings = kept;
        self.quarantined.extend(
            set_aside
                .iter()
                .filter_map(|finding| finding.marker_claim(unicode)),
        );
        self
    }

    fn tree_claims(&self, unicode: &dyn UnicodeText) -> Vec<IndexClaim> {
        self.levels
            .iter()
            .map(|levels| levels.claim(unicode))
            .collect()
    }
}

fn item_statuses(
    planned: Vec<(&OutlineItem, ItemPlanning)>,
) -> Vec<ItemStatus> {
    let researchable: BTreeSet<NormalisedQuestion> = planned
        .iter()
        .filter(|(_, planning)| planning.researchable)
        .map(|(_, planning)| planning.question.clone())
        .collect();
    let mut skips_by_question = skips_by_question(&planned);
    let mut held_back_questions = BTreeSet::new();
    planned
        .into_iter()
        .map(|(item, planning)| {
            let reason = if planning.exhausted {
                Some(HoldBack::IndexesExhausted)
            } else if researchable.contains(&planning.question) {
                None
            } else {
                skips_by_question
                    .remove(&planning.question)
                    .map(HoldBack::Skipped)
            };
            let held_back = reason.filter(|_| {
                held_back_questions.insert(planning.question.clone())
            });
            ItemStatus {
                line: item.line,
                question: item.question.clone(),
                complete: planning.complete,
                held_back,
            }
        })
        .collect()
}

fn skips_by_question(
    planned: &[(&OutlineItem, ItemPlanning)],
) -> BTreeMap<NormalisedQuestion, Vec<Skip>> {
    let mut skips: BTreeMap<NormalisedQuestion, Vec<Skip>> = BTreeMap::new();
    for (_, planning) in planned {
        let question = skips.entry(planning.question.clone()).or_default();
        for skip in &planning.skips {
            if !question.contains(skip) {
                question.push(skip.clone());
            }
        }
    }
    skips
}

struct Planner<'a> {
    inputs: &'a RoundInputs,
    unicode: &'a dyn UnicodeText,
    tree_claims: Vec<IndexClaim>,
    next_unclaimed: Option<u32>,
    claimed: BTreeMap<NormalisedQuestion, Option<u32>>,
    seen: BTreeSet<(NormalisedQuestion, String)>,
}

struct ItemPlanning {
    question: NormalisedQuestion,
    complete: bool,
    researchable: bool,
    skips: Vec<Skip>,
    exhausted: bool,
}

impl<'a> Planner<'a> {
    fn new(inputs: &'a RoundInputs, unicode: &'a dyn UnicodeText) -> Self {
        let tree_claims = inputs.tree_claims(unicode);
        let highest = inputs
            .findings
            .iter()
            .filter_map(Finding::index)
            .chain(
                inputs
                    .quarantined
                    .iter()
                    .chain(&tree_claims)
                    .map(IndexClaim::index),
            )
            .chain(inputs.claims.indexes())
            .max();
        Self {
            inputs,
            unicode,
            tree_claims,
            next_unclaimed: highest
                .map_or(Some(1), |index| index.checked_add(1)),
            claimed: BTreeMap::new(),
            seen: BTreeSet::new(),
        }
    }

    fn normalised(&self, question: &str) -> NormalisedQuestion {
        NormalisedQuestion::of(question, self.unicode)
    }

    fn plan(mut self) -> RoundPlan {
        let mut plan = RoundPlan {
            items: Vec::new(),
            pairs: Vec::new(),
            skipped: Vec::new(),
            warnings: Vec::new(),
            shallow: Vec::new(),
            trims: Vec::new(),
            claims: ClaimedIndexes::default(),
            highest_round: self.inputs.outline.highest_round(),
            unread: self.inputs.unread.clone(),
        };
        let mut planned = Vec::new();
        for item in &self.inputs.outline.items {
            if item.names_profiles_unseparated() {
                plan.warnings
                    .push(Warning::UnseparatedProfiles { line: item.line });
            }
            planned.push((item, self.plan_item(item, &mut plan)));
        }
        plan.items = item_statuses(planned);
        if self.inputs.unread_outline().is_none() {
            plan.warnings.extend(self.unmatched_findings());
        }
        plan.warnings.extend(
            self.inputs.unallocatable_profiles.iter().map(|name| {
                Warning::UnallocatableProfile { name: name.clone() }
            }),
        );
        for (question, index) in &self.claimed {
            if let Some(index) = index {
                plan.claims.claim(question.clone(), *index);
            }
        }
        plan
    }

    fn plan_item(
        &mut self,
        item: &OutlineItem,
        plan: &mut RoundPlan,
    ) -> ItemPlanning {
        let question = self.normalised(&item.question);
        let mut eligible = 0;
        let mut outstanding = Vec::new();
        let mut unplanned = Vec::new();
        let mut skips = Vec::new();
        for profile in item.profiles() {
            let first_of_pair =
                self.seen.insert((question.clone(), profile.to_owned()));
            if let Some(reason) = self.ineligibility(profile) {
                let skip = Skip {
                    pair: item.pair(profile),
                    reason,
                };
                if first_of_pair {
                    plan.skipped.push(skip.clone());
                }
                skips.push(skip);
                continue;
            }
            eligible += 1;
            match self.answer(&question, profile) {
                Some(finding) if first_of_pair => {
                    plan.shallow.extend(self.shallow(finding));
                }
                Some(_) => {}
                None => {
                    outstanding.push(profile);
                    if first_of_pair {
                        unplanned.push(profile);
                    }
                }
            }
        }
        let index = if unplanned.is_empty() {
            *self.claimed.entry(question.clone()).or_insert(None)
        } else {
            self.index_for(&question)
        };
        if !unplanned.is_empty() && index.is_none() {
            plan.warnings.push(Warning::IndexesExhausted {
                question: item.question.clone(),
            });
        }
        if let Some(index) = index {
            self.plan_pairs(item, index, &unplanned, plan);
        }
        ItemPlanning {
            question,
            complete: eligible > 0 && outstanding.is_empty(),
            researchable: eligible > 0,
            skips,
            exhausted: !outstanding.is_empty() && index.is_none(),
        }
    }

    fn index_for(&mut self, question: &NormalisedQuestion) -> Option<u32> {
        if let Some(Some(index)) = self.claimed.get(question) {
            return Some(*index);
        }
        let index = self.claim_index(question);
        self.claimed.insert(question.clone(), index);
        index
    }

    fn plan_pairs(
        &self,
        item: &OutlineItem,
        index: u32,
        profiles: &[&str],
        plan: &mut RoundPlan,
    ) {
        for profile in profiles.iter().copied() {
            let Some(stem) = item.stem_at(index, profile) else {
                continue;
            };
            let Derivation {
                stage,
                trims,
                worst_case,
            } = self.derivation_for(&stem, &item.question);
            plan.trims.extend(trims);
            plan.pairs.push(OutstandingPair {
                pair: item.pair(profile),
                stem,
                stage,
                worst_case,
            });
        }
    }

    fn derivation_for(&self, stem: &Stem, question: &str) -> Derivation {
        let directory = self
            .inputs
            .levels
            .iter()
            .find(|directory| directory.stem() == stem);
        derive(stem, question, directory, self.inputs.depth, self.unicode)
    }

    fn shallow(&self, finding: &Finding) -> Option<ShallowFinding> {
        (finding.depth() < self.inputs.depth).then(|| {
            finding.stem().map(|stem| ShallowFinding {
                stem: stem.clone(),
                depth: finding.depth(),
            })
        })?
    }

    fn ineligibility(&self, profile: &str) -> Option<SkipReason> {
        let named = |profiles: &[String]| profiles.iter().any(|p| p == profile);
        if !named(&self.inputs.source_profiles) {
            Some(SkipReason::NotInBrief)
        } else if !named(&self.inputs.available_profiles) {
            Some(SkipReason::NotInstalled)
        } else {
            None
        }
    }

    fn answer(
        &self,
        question: &NormalisedQuestion,
        profile: &str,
    ) -> Option<&'a Finding> {
        self.inputs
            .findings
            .iter()
            .find(|finding| finding.answers(question, profile))
    }

    /// A tree outranks a marker because a tree holds research where a marker
    /// only reserves an index.
    fn claim_index(&mut self, question: &NormalisedQuestion) -> Option<u32> {
        let retained = || {
            self.inputs
                .findings
                .iter()
                .filter(|finding| {
                    finding
                        .answer()
                        .is_some_and(|answer| answer.normalised == *question)
                })
                .filter_map(Finding::index)
                .min()
        };
        let lowest_for = |claims: &[IndexClaim]| {
            claims
                .iter()
                .filter(|claim| claim.is_for(question))
                .map(IndexClaim::index)
                .min()
        };
        self.inputs
            .claims
            .index_for(question)
            .or_else(retained)
            .or_else(|| lowest_for(&self.tree_claims))
            .or_else(|| lowest_for(&self.inputs.quarantined))
            .or_else(|| {
                let index = self.next_unclaimed?;
                self.next_unclaimed = index.checked_add(1);
                Some(index)
            })
    }

    fn unmatched_findings(&self) -> Vec<Warning> {
        let asked: Vec<NormalisedQuestion> = self
            .inputs
            .outline
            .items
            .iter()
            .map(|item| self.normalised(&item.question))
            .collect();
        self.inputs
            .findings
            .iter()
            .filter_map(|finding| {
                let answer = finding.answer()?;
                (!asked.contains(&answer.normalised)).then(|| {
                    Warning::UnmatchedFinding {
                        name: finding.name().to_owned(),
                        question: answer.pair.question.clone(),
                    }
                })
            })
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use super::ConductStop;
    use super::HoldBack;
    use super::OutstandingPair;
    use super::RoundInputs;
    use super::RoundPlan;
    use super::ShallowFinding;
    use super::Skip;
    use super::SkipReason;
    use super::Warning;
    use crate::topic::claims::ClaimedIndexes;
    use crate::topic::claims::IndexClaim;
    use crate::topic::evidence::Digest;
    use crate::topic::evidence::Finding;
    use crate::topic::evidence::LevelNote;
    use crate::topic::evidence::LevelsDirectory;
    use crate::topic::evidence::NoteRejection;
    use crate::topic::layout::entry::MisnamedExtension;
    use crate::topic::layout::kind::RoundDocument;
    use crate::topic::layout::lineage::Lineage;
    use crate::topic::layout::note_ref::NoteRef;
    use crate::topic::layout::stem::Stem;
    use crate::topic::outline::Outline;
    use crate::topic::outline::Pair;
    use crate::topic::question::question_comparisons;
    use crate::topic::question::FakeUnicode;
    use crate::topic::question::NormalisedQuestion;
    use crate::topic::question::QUESTION_COMPARISON_ROWS;
    use crate::topic::recognition::UnrecognisedReason;
    use crate::topic::round_documents::DocumentRemedy;
    use crate::topic::round_documents::UnreadDocument;
    use crate::topic::tree::Depth;
    use crate::topic::tree::Stage;
    use crate::topic::tree::Trim;
    use crate::topic::tree::WorstCaseTree;

    const DIGEST: Digest = Digest::new([9; 32]);

    fn plan(inputs: &RoundInputs) -> RoundPlan {
        RoundPlan::of(inputs, &FakeUnicode)
    }

    fn lineage(text: &str) -> Lineage {
        Lineage::parse(text).unwrap_or_else(Lineage::root)
    }

    fn depth(levels: u32) -> Depth {
        Depth::new(levels).unwrap_or_default()
    }

    fn pair(question: &str, profile: &str) -> Pair {
        Pair {
            question: question.to_owned(),
            profile: profile.to_owned(),
        }
    }

    fn stems(plan: &RoundPlan) -> Vec<String> {
        plan.pairs
            .iter()
            .map(|pair| pair.stem.to_string())
            .collect()
    }

    fn note(at: &str, question: &str, follow_ups: &[&str]) -> LevelNote {
        LevelNote {
            lineage: lineage(at),
            question: question.to_owned(),
            follow_ups: follow_ups.iter().map(|&f| f.to_owned()).collect(),
            digest: DIGEST,
        }
    }

    fn levels(
        stem: &str,
        root_question: Option<&str>,
        notes: Vec<LevelNote>,
    ) -> Vec<LevelsDirectory> {
        Stem::parse(stem)
            .map(|stem| {
                LevelsDirectory::new(
                    stem,
                    root_question.map(str::to_owned),
                    notes,
                    BTreeMap::new(),
                )
            })
            .into_iter()
            .collect()
    }

    fn claims(entries: &[(&str, u32)]) -> ClaimedIndexes {
        let mut claims = ClaimedIndexes::default();
        for (question, index) in entries {
            claims
                .claim(NormalisedQuestion::of(question, &FakeUnicode), *index);
        }
        claims
    }

    fn quarantined(name: &str, question: Option<&str>) -> Vec<IndexClaim> {
        IndexClaim::quarantined(name, question, &FakeUnicode)
            .into_iter()
            .collect()
    }

    fn stage(plan: &RoundPlan) -> Option<&Stage> {
        plan.pairs.first().map(|pair| &pair.stage)
    }

    fn researched_nodes(plan: &RoundPlan) -> Vec<String> {
        match stage(plan) {
            Some(Stage::ResearchNodes(nodes)) => {
                nodes.iter().map(|node| node.lineage.to_string()).collect()
            }
            _ => Vec::new(),
        }
    }

    fn outline(lines: &[&str]) -> Outline {
        Outline::parse(&lines.join("\n"))
    }

    fn retained(name: &str, question: &str, profile: &str) -> Finding {
        Finding::retained(name, pair(question, profile), &FakeUnicode)
    }

    fn inputs(outline: Outline) -> RoundInputs {
        RoundInputs {
            outline,
            findings: Vec::new(),
            quarantined: Vec::new(),
            source_profiles: vec![
                "web".into(),
                "openalex".into(),
                "arxiv".into(),
            ],
            available_profiles: vec![
                "web".into(),
                "openalex".into(),
                "arxiv".into(),
            ],
            unallocatable_profiles: Vec::new(),
            levels: Vec::new(),
            depth: Depth::default(),
            claims: ClaimedIndexes::default(),
            unread: Vec::new(),
            misnamed_extensions: Vec::new(),
        }
    }

    fn paths(plan: &RoundPlan) -> Vec<(String, String)> {
        plan.pairs
            .iter()
            .map(|pair| (pair.pair.profile.clone(), pair.stem.finding_path()))
            .collect()
    }

    fn expected(entries: &[(&str, &str)]) -> Vec<(String, String)> {
        entries
            .iter()
            .map(|(profile, path)| ((*profile).to_owned(), (*path).to_owned()))
            .collect()
    }

    #[test]
    fn an_installed_profile_no_stem_can_name_is_the_plans_last_warning() {
        let mut inputs = inputs(outline(&["- [ ] Why? profiles: arxiv"]));
        inputs.unallocatable_profiles = vec!["Web_X".into()];
        assert_eq!(
            plan(&inputs).warnings.last(),
            Some(&Warning::UnallocatableProfile {
                name: "Web_X".to_owned()
            })
        );
    }

    #[test]
    fn a_plan_numbers_from_its_outlines_highest_round() {
        let outline = outline(&["## Round 1", "- [ ] A?", "## Round 2"]);
        assert_eq!(plan(&inputs(outline)).highest_round, Some(2));
    }

    #[test]
    fn an_unseparated_profiles_suffix_is_a_warning_and_defaults_to_web() {
        let outline = outline(&["# O", "- [ ] Why? profiles: arxiv"]);
        let plan = plan(&inputs(outline));
        assert_eq!(plan.items[0].question, "Why? profiles: arxiv");
        assert_eq!(
            paths(&plan),
            expected(&[("web", "findings/01-why-profiles-arxiv-web.md")])
        );
        assert_eq!(
            plan.warnings,
            vec![Warning::UnseparatedProfiles { line: 2 }]
        );
    }

    #[test]
    fn a_fresh_multi_profile_item_shares_one_index() {
        let plan =
            plan(&inputs(outline(&["- [ ] How? — profiles: web, openalex"])));
        assert_eq!(
            paths(&plan),
            expected(&[
                ("web", "findings/01-how-web.md"),
                ("openalex", "findings/01-how-openalex.md"),
            ])
        );
        assert!(!plan.items[0].complete);
    }

    #[test]
    fn two_fresh_items_take_consecutive_indices() {
        let plan = plan(&inputs(outline(&["- [ ] A?", "- [ ] B?"])));
        assert_eq!(
            paths(&plan),
            expected(&[
                ("web", "findings/01-a-web.md"),
                ("web", "findings/02-b-web.md")
            ])
        );
    }

    #[test]
    fn a_gap_fill_reuses_the_index_of_the_retained_finding() {
        let mut inputs = inputs(outline(&[
            "- [ ] A?",
            "- [ ] B? — profiles: web, openalex",
        ]));
        inputs.findings = vec![
            retained("01-a-web.md", "A?", "web"),
            retained("03-b-web.md", "B?", "web"),
        ];
        let plan = plan(&inputs);
        assert_eq!(
            paths(&plan),
            expected(&[("openalex", "findings/03-b-openalex.md")])
        );
        assert!(plan.items[0].complete);
        assert!(!plan.items[1].complete);
    }

    #[test]
    fn a_quarantined_pair_reuses_its_markers_index() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] C?"]));
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        inputs.quarantined = quarantined(".04-c-web.md.invalid", Some("C?"));
        let plan = plan(&inputs);
        assert_eq!(paths(&plan), expected(&[("web", "findings/04-c-web.md")]));
    }

    #[test]
    fn a_new_focus_area_never_reuses_an_index_a_marker_holds() {
        let mut inputs = inputs(outline(&["- [ ] New?"]));
        inputs.quarantined = quarantined(".02-old-web.md.invalid", None);
        let plan = plan(&inputs);
        assert_eq!(
            paths(&plan),
            expected(&[("web", "findings/03-new-web.md")])
        );
    }

    #[test]
    fn an_invalid_finding_holds_its_index_but_leaves_its_pair_outstanding() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        inputs.findings = vec![Finding::invalid("01-a-web.md")];
        let plan = plan(&inputs);
        assert_eq!(
            paths(&plan),
            expected(&[
                ("web", "findings/02-a-web.md"),
                ("web", "findings/03-b-web.md")
            ])
        );
    }

    #[test]
    fn a_hand_named_invalid_finding_still_holds_its_index() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.findings = vec![Finding::invalid("05-Hand Named.md")];
        assert_eq!(stems(&plan(&inputs)), ["06-a-web"]);
    }

    #[test]
    fn a_profile_outside_the_brief_is_skipped() {
        let mut inputs = inputs(outline(&["- [ ] A? — profiles: web, arxiv"]));
        inputs.source_profiles = vec!["web".into()];
        let plan = plan(&inputs);
        assert_eq!(paths(&plan), expected(&[("web", "findings/01-a-web.md")]));
        assert_eq!(
            plan.skipped,
            vec![Skip {
                pair: pair("A?", "arxiv"),
                reason: SkipReason::NotInBrief,
            }]
        );
    }

    #[test]
    fn a_profile_with_no_skill_is_skipped() {
        let mut inputs = inputs(outline(&["- [ ] A? — profiles: crossref"]));
        inputs.source_profiles.push("crossref".into());
        let plan = plan(&inputs);
        assert!(plan.pairs.is_empty());
        assert_eq!(
            plan.skipped,
            vec![Skip {
                pair: pair("A?", "crossref"),
                reason: SkipReason::NotInstalled,
            }]
        );
    }

    #[test]
    fn an_item_whose_pairs_are_all_skipped_is_never_complete() {
        let mut inputs = inputs(outline(&["- [x] A? — profiles: arxiv"]));
        inputs.source_profiles = vec!["web".into()];
        let plan = plan(&inputs);
        assert!(!plan.items[0].complete);
    }

    #[test]
    fn a_skipped_pair_does_not_hold_back_an_otherwise_complete_item() {
        let mut inputs = inputs(outline(&["- [ ] A? — profiles: web, arxiv"]));
        inputs.source_profiles = vec!["web".into()];
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        let plan = plan(&inputs);
        assert!(plan.items[0].complete);
    }

    #[test]
    fn a_legacy_flat_finding_completes_its_web_pair() {
        let mut inputs =
            inputs(outline(&["- [x] What is the first focus area?"]));
        inputs.findings = vec![retained(
            "01-first-focus.md",
            "What is the first focus area?",
            "web",
        )];
        let plan = plan(&inputs);
        assert!(plan.pairs.is_empty());
        assert!(plan.items[0].complete);
        assert!(plan.warnings.is_empty());
    }

    #[test]
    fn a_non_latin_question_is_allocated_a_focus_area_slug() {
        let plan = plan(&inputs(outline(&["- [ ] 注意力机制？"])));
        assert_eq!(
            paths(&plan),
            expected(&[("web", "findings/01-focus-area-web.md")])
        );
    }

    #[test]
    fn questions_match_after_collapsing_whitespace() {
        let mut inputs =
            inputs(outline(&["- [ ] How   do heads\tspecialise?"]));
        inputs.findings =
            vec![retained("01-x.md", " How do heads specialise? ", "web")];
        let plan = plan(&inputs);
        assert!(plan.items[0].complete);
        assert!(plan.warnings.is_empty());
    }

    #[test]
    fn a_finding_answering_no_outline_question_is_a_warning() {
        let mut inputs = inputs(outline(&["- [ ] How do heads specialise?"]));
        inputs.findings =
            vec![retained("01-x.md", "How do the heads specialise?", "web")];
        let plan = plan(&inputs);
        assert!(!plan.items[0].complete);
        assert_eq!(
            paths(&plan),
            expected(&[("web", "findings/02-how-do-heads-specialise-web.md")])
        );
        assert_eq!(
            plan.warnings,
            vec![Warning::UnmatchedFinding {
                name: "01-x.md".into(),
                question: "How do the heads specialise?".into(),
            }]
        );
    }

    #[test]
    fn the_lowest_retained_index_of_a_focus_area_wins() {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex, arxiv"]));
        inputs.findings = vec![
            retained("05-a-web.md", "A?", "web"),
            retained("02-a-openalex.md", "A?", "openalex"),
        ];
        let plan = plan(&inputs);
        assert_eq!(
            paths(&plan),
            expected(&[("arxiv", "findings/02-a-arxiv.md")])
        );
    }

    #[test]
    fn a_ticked_item_that_is_newly_incomplete_reports_incomplete() {
        let plan =
            plan(&inputs(outline(&["- [x] A? — profiles: web, openalex"])));
        assert!(!plan.items[0].complete);
        assert_eq!(plan.pairs.len(), 2);
    }

    #[test]
    fn a_question_repeated_across_rounds_is_allocated_once() {
        let plan = plan(&inputs(outline(&["- [ ] A?", "- [ ] A?"])));
        assert_eq!(plan.items.len(), 2);
        assert_eq!(
            plan.pairs,
            Stem::parse("01-a-web")
                .map(|stem| OutstandingPair {
                    pair: pair("A?", "web"),
                    stem,
                    stage: Stage::SinglePass,
                    worst_case: WorstCaseTree::root(),
                })
                .into_iter()
                .collect::<Vec<_>>()
        );
    }

    #[test]
    fn a_repeat_naming_a_new_profile_plans_it_under_the_first_askings_index() {
        let mut inputs = inputs(outline(&[
            "- [x] A? — profiles: web",
            "- [ ] A? — profiles: web, openalex",
        ]));
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        let plan = plan(&inputs);
        assert_eq!(
            paths(&plan),
            expected(&[("openalex", "findings/01-a-openalex.md")])
        );
        let complete: Vec<bool> =
            plan.items.iter().map(|item| item.complete).collect();
        assert_eq!(complete, [true, false]);
    }

    #[test]
    fn a_repeat_plans_no_pair_an_earlier_asking_planned() {
        let plan = plan(&inputs(outline(&[
            "- [ ] A? — profiles: web",
            "- [ ] A?   — profiles: web, openalex",
        ])));
        assert_eq!(
            paths(&plan),
            expected(&[
                ("web", "findings/01-a-web.md"),
                ("openalex", "findings/01-a-openalex.md"),
            ])
        );
    }

    #[test]
    fn a_repeat_reports_a_skip_its_first_asking_does_not() {
        let mut inputs = inputs(outline(&[
            "- [x] A? — profiles: web",
            "- [ ] A? — profiles: web, crossref",
        ]));
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        inputs.source_profiles.push("crossref".into());
        assert_eq!(
            plan(&inputs).skipped,
            vec![Skip {
                pair: pair("A?", "crossref"),
                reason: SkipReason::NotInstalled,
            }]
        );
    }

    #[test]
    fn an_item_whose_pairs_are_all_skipped_is_held_back_by_its_skips() {
        let mut inputs = inputs(outline(&["- [ ] A? — profiles: arxiv"]));
        inputs.source_profiles = vec!["web".into()];
        assert_eq!(
            plan(&inputs).items[0].held_back,
            Some(HoldBack::Skipped(vec![Skip {
                pair: pair("A?", "arxiv"),
                reason: SkipReason::NotInBrief,
            }]))
        );
    }

    #[test]
    fn a_question_another_asking_can_research_is_never_held_back_by_skips() {
        let mut inputs = inputs(outline(&[
            "- [x] A? — profiles: web",
            "- [ ] A? — profiles: arxiv",
            "- [ ] B? — profiles: arxiv",
            "- [ ] B? — profiles: web",
        ]));
        inputs.source_profiles = vec!["web".into()];
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        let held_back: Vec<bool> = plan(&inputs)
            .items
            .iter()
            .map(|item| item.held_back.is_some())
            .collect();
        assert_eq!(held_back, [false, false, false, false]);
    }

    #[test]
    fn a_question_is_held_back_by_skips_once_however_often_it_is_asked() {
        let mut inputs = inputs(outline(&[
            "- [ ] A? — profiles: arxiv",
            "- [ ] A? — profiles: arxiv",
        ]));
        inputs.source_profiles = vec!["web".into()];
        let held_back: Vec<bool> = plan(&inputs)
            .items
            .iter()
            .map(|item| item.held_back.is_some())
            .collect();
        assert_eq!(held_back, [true, false]);
    }

    #[test]
    fn an_item_left_without_an_index_is_held_back_by_exhaustion() {
        let mut inputs = inputs(outline(&["- [ ] M?"]));
        inputs.levels = levels("4294967295-x-web", None, Vec::new());
        assert_eq!(
            plan(&inputs).items[0].held_back,
            Some(HoldBack::IndexesExhausted)
        );
    }

    #[test]
    fn a_question_exhausted_at_each_asking_is_held_back_once() {
        let mut inputs = inputs(outline(&["- [ ] M?", "- [ ] M?"]));
        inputs.levels = levels("4294967295-x-web", None, Vec::new());
        let plan = plan(&inputs);
        assert_eq!(
            plan.items
                .iter()
                .map(|item| item.held_back.clone())
                .collect::<Vec<_>>(),
            [Some(HoldBack::IndexesExhausted), None]
        );
    }

    #[test]
    fn a_question_skipped_at_each_asking_is_held_back_by_every_skip() {
        let mut inputs = inputs(outline(&[
            "- [ ] A? — profiles: crossref",
            "- [ ] A? — profiles: pubmed",
        ]));
        inputs
            .source_profiles
            .extend(["crossref".into(), "pubmed".into()]);
        let skip = |profile: &str| Skip {
            pair: pair("A?", profile),
            reason: SkipReason::NotInstalled,
        };
        let plan = plan(&inputs);
        assert_eq!(
            plan.items
                .iter()
                .map(|item| item.held_back.clone())
                .collect::<Vec<_>>(),
            [
                Some(HoldBack::Skipped(vec![skip("crossref"), skip("pubmed")])),
                None
            ]
        );
    }

    #[test]
    fn an_item_with_an_outstanding_pair_is_not_held_back() {
        let plan = plan(&inputs(outline(&["- [ ] A?"])));
        assert_eq!(plan.items[0].held_back, None);
    }

    #[test]
    fn a_pair_without_levels_at_depth_one_is_researched_in_a_single_pass() {
        let plan = plan(&inputs(outline(&["- [ ] A?"])));
        assert_eq!(stems(&plan), ["01-a-web"]);
        assert_eq!(stage(&plan), Some(&Stage::SinglePass));
        assert!(plan.trims.is_empty());
        assert!(plan.shallow.is_empty());
    }

    #[test]
    fn a_pair_at_depth_two_with_no_levels_researches_its_root_node() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(2);
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["01-a-web"]);
        assert_eq!(researched_nodes(&plan), ["1"]);
    }

    #[test]
    fn a_pair_whose_tree_is_complete_awaits_only_composition() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(2);
        inputs.levels = levels(
            "01-a-web",
            Some("A?"),
            vec![note("1", "A?", &["B?"]), note("2-1", "B?", &["C?"])],
        );
        let plan = plan(&inputs);
        assert_eq!(
            stage(&plan),
            Some(&Stage::Compose(vec![lineage("1"), lineage("2-1")]))
        );
    }

    #[test]
    fn a_pair_at_depth_one_with_a_root_note_composes_from_it() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.levels =
            levels("01-a-web", Some("A?"), vec![note("1", "A?", &["B?"])]);
        let plan = plan(&inputs);
        assert_eq!(stage(&plan), Some(&Stage::Compose(vec![lineage("1")])));
    }

    #[test]
    fn a_levels_directory_without_a_root_at_depth_one_researches_its_root() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.levels = levels("01-a-web", Some("A?"), Vec::new());
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["01-a-web"]);
        assert_eq!(researched_nodes(&plan), ["1"]);
    }

    #[test]
    fn a_levels_directory_holds_its_index_through_its_root_note() {
        let mut inputs = inputs(outline(&["- [ ] Z?", "- [ ] A?"]));
        inputs.levels =
            levels("04-a-web", Some("A?"), vec![note("1", "A?", &[])]);
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["05-z-web", "04-a-web"]);
    }

    #[test]
    fn a_levels_directory_holds_its_index_through_a_quarantined_root_note() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.levels = levels("04-a-web", Some("A?"), Vec::new());
        assert_eq!(stems(&plan(&inputs)), ["04-a-web"]);
    }

    #[test]
    fn a_levels_directory_holds_its_index_through_a_refused_root_note() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.levels = Stem::parse("04-a-web")
            .map(|stem| {
                LevelsDirectory::new(
                    stem,
                    Some("A?".into()),
                    Vec::new(),
                    BTreeMap::from([(
                        Lineage::root(),
                        NoteRejection::WrongKind,
                    )]),
                )
            })
            .into_iter()
            .collect();
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["04-a-web"]);
        let Some(Stage::ResearchNodes(nodes)) = stage(&plan) else {
            return assert_eq!(stage(&plan), None, "a research-nodes stage");
        };
        assert_eq!(nodes[0].rejected, Some(NoteRejection::WrongKind));
    }

    #[test]
    fn every_profile_of_a_focus_area_resumes_at_the_index_its_levels_directory_holds(
    ) {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex"]));
        inputs.levels = levels("04-a-web", Some("A?"), Vec::new());
        assert_eq!(stems(&plan(&inputs)), ["04-a-web", "04-a-openalex"]);
    }

    #[test]
    fn a_levels_directory_without_a_root_note_holds_its_index_only_against_new_allocations(
    ) {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        inputs.levels = levels("04-a-web", None, Vec::new());
        assert_eq!(stems(&plan(&inputs)), ["05-a-web", "06-b-web"]);
    }

    #[test]
    fn a_levels_directory_outranks_a_marker_for_its_question() {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex"]));
        inputs.quarantined = quarantined(".06-a-web.md.invalid", Some("A?"));
        inputs.levels = levels("04-a-openalex", Some("A?"), Vec::new());
        assert_eq!(stems(&plan(&inputs)), ["04-a-web", "04-a-openalex"]);
        inputs.quarantined = quarantined(".02-a-web.md.invalid", Some("A?"));
        assert_eq!(stems(&plan(&inputs)), ["04-a-web", "04-a-openalex"]);
    }

    #[test]
    fn the_lowest_index_among_markers_wins() {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex"]));
        inputs.quarantined = [
            quarantined(".06-a-web.md.invalid", Some("A?")),
            quarantined(".03-a-openalex.md.invalid", Some("A?")),
        ]
        .concat();
        assert_eq!(stems(&plan(&inputs)), ["03-a-web", "03-a-openalex"]);
    }

    #[test]
    fn the_lowest_index_among_levels_directories_wins() {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex"]));
        inputs.levels = [
            levels("06-a-web", Some("A?"), Vec::new()),
            levels("03-a-openalex", Some("A?"), Vec::new()),
        ]
        .concat();
        assert_eq!(stems(&plan(&inputs)), ["03-a-web", "03-a-openalex"]);
    }

    #[test]
    fn a_retained_findings_index_wins_over_one_a_file_holds() {
        let mut inputs =
            inputs(outline(&["- [ ] A? — profiles: web, openalex"]));
        inputs.findings = vec![retained("05-a-web.md", "A?", "web")];
        inputs.quarantined =
            quarantined(".02-a-openalex.md.invalid", Some("A?"));
        assert_eq!(stems(&plan(&inputs)), ["05-a-openalex"]);
    }

    #[test]
    fn an_index_at_the_ceiling_never_overflows_allocation() {
        let mut inputs = inputs(outline(&["- [ ] M?", "- [ ] N?"]));
        inputs.levels = levels("4294967295-x-web", None, Vec::new());
        let plan_at_ceiling = plan(&inputs);
        assert!(plan_at_ceiling.pairs.is_empty());
        assert_eq!(
            plan_at_ceiling.warnings,
            vec![
                Warning::IndexesExhausted {
                    question: "M?".into()
                },
                Warning::IndexesExhausted {
                    question: "N?".into()
                },
            ]
        );

        inputs.levels = levels("4294967294-x-web", None, Vec::new());
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["4294967295-m-web"]);
        assert_eq!(
            plan.warnings,
            vec![Warning::IndexesExhausted {
                question: "N?".into()
            }]
        );
    }

    #[test]
    fn a_new_focus_area_never_takes_an_index_a_levels_directory_holds() {
        let mut inputs = inputs(outline(&["- [ ] New?"]));
        inputs.levels = levels("02-old-web", Some("Old?"), Vec::new());
        assert_eq!(stems(&plan(&inputs)), ["03-new-web"]);
    }

    #[test]
    fn a_pair_with_a_retained_finding_is_never_deepened() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(3);
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        inputs.levels =
            levels("01-a-web", Some("A?"), vec![note("1", "A?", &["B?"])]);
        let plan = plan(&inputs);
        assert!(plan.pairs.is_empty());
        assert!(plan.items[0].complete);
    }

    #[test]
    fn a_retained_finding_below_the_requested_depth_is_reported_shallow() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(3);
        inputs.findings =
            vec![retained("01-a-web.md", "A?", "web").with_depth(depth(2))];
        let plan = plan(&inputs);
        assert_eq!(
            plan.shallow,
            Stem::parse("01-a-web")
                .map(|stem| ShallowFinding {
                    stem,
                    depth: depth(2)
                })
                .into_iter()
                .collect::<Vec<_>>()
        );
    }

    #[test]
    fn a_legacy_finding_is_reported_shallow_against_depth_two() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(2);
        inputs.findings = vec![retained("01-a-web.md", "A?", "web")];
        let plan_at_two = plan(&inputs);
        assert_eq!(plan_at_two.shallow.len(), 1);
        assert_eq!(plan_at_two.shallow[0].depth, Depth::default());
        inputs.depth = Depth::default();
        assert!(plan(&inputs).shallow.is_empty());
    }

    #[test]
    fn a_retained_finding_at_the_requested_depth_is_not_reported_shallow() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] A?"]));
        inputs.depth = depth(3);
        inputs.findings =
            vec![retained("01-a-web.md", "A?", "web").with_depth(depth(3))];
        assert!(plan(&inputs).shallow.is_empty());
        inputs.findings =
            vec![retained("01-a-web.md", "A?", "web").with_depth(depth(1))];
        assert_eq!(plan(&inputs).shallow.len(), 1);
    }

    #[test]
    fn a_failed_pairs_stem_survives_a_later_pair_writing_within_a_run() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        inputs.findings = vec![retained("02-b-web.md", "B?", "web")];
        assert_eq!(stems(&plan(&inputs)), ["03-a-web"]);
        inputs.claims = claims(&[("A?", 1), ("B?", 2)]);
        assert_eq!(stems(&plan(&inputs)), ["01-a-web"]);
    }

    #[test]
    fn a_pair_keeps_its_stem_when_its_root_note_records_another_question() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(2);
        inputs.levels =
            levels("01-a-web", Some("Other?"), vec![note("1", "Other?", &[])]);
        assert_eq!(stems(&plan(&inputs)), ["02-a-web"]);
        inputs.claims = claims(&[("A?", 1)]);
        let plan = plan(&inputs);
        assert_eq!(stems(&plan), ["01-a-web"]);
        let Some(Stage::ResearchNodes(nodes)) = stage(&plan) else {
            return assert_eq!(stage(&plan), None, "a research-nodes stage");
        };
        assert_eq!(
            nodes[0].rejected,
            Some(NoteRejection::QuestionDisagreesWithCandidate)
        );
    }

    #[test]
    fn a_new_focus_area_never_takes_a_claimed_index() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] New?"]));
        inputs.claims = claims(&[("A?", 5)]);
        assert_eq!(stems(&plan(&inputs)), ["05-a-web", "06-new-web"]);
    }

    #[test]
    fn a_plan_claims_the_index_each_planned_focus_area_holds() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?", "- [ ] C?"]));
        inputs.findings = vec![retained("02-b-web.md", "B?", "web")];
        let plan = plan(&inputs);
        assert_eq!(plan.claims, claims(&[("A?", 3), ("C?", 4)]));
    }

    #[test]
    fn trims_name_the_note_they_trim() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(2);
        inputs.levels = levels(
            "01-a-web",
            Some("A?"),
            vec![note("1", "A?", &["B?", "C?", "D?", "E?", "F?"])],
        );
        let plan = plan(&inputs);
        assert_eq!(
            plan.trims,
            Stem::parse("01-a-web")
                .map(|stem| Trim {
                    at: NoteRef {
                        stem,
                        lineage: Lineage::root(),
                    },
                    recorded: 5,
                    cap: 4,
                })
                .into_iter()
                .collect::<Vec<_>>()
        );
    }

    #[test]
    fn known_questions_render_candidate_text_not_a_notes_own_question() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.depth = depth(3);
        inputs.levels =
            levels("01-a-web", Some("A?"), vec![note("1", "  A?\n", &["B?"])]);
        let plan = plan(&inputs);
        let Some(Stage::ResearchNodes(nodes)) = stage(&plan) else {
            return assert_eq!(stage(&plan), None, "a research-nodes stage");
        };
        assert_eq!(nodes[0].lineage, lineage("2-1"));
        assert_eq!(nodes[0].known_questions, ["A?", "B?"]);
    }

    #[test]
    fn a_finding_answers_an_outline_item_equal_under_compatibility_folding() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.findings = vec![retained("01-a-web.md", "A\u{FF1F}", "web")];
        let plan = plan(&inputs);
        assert!(plan.items[0].complete);
        assert!(plan.pairs.is_empty());
        assert!(plan.warnings.is_empty());
    }

    #[test]
    fn a_finding_answers_an_item_exactly_when_the_comparison_table_says_their_questions_are_equal(
    ) -> Result<(), String> {
        let comparisons = question_comparisons()?;
        assert_eq!(
            comparisons.len(),
            QUESTION_COMPARISON_ROWS,
            "the table lost or gained rows"
        );
        for comparison in comparisons {
            let mut inputs =
                inputs(outline(&[&format!("- [ ] {}", comparison.first)]));
            inputs.findings =
                vec![retained("01-x.md", &comparison.second, "web")];

            let plan = plan(&inputs);

            assert_eq!(
                plan.items[0].complete, comparison.equal,
                "{:?} against {:?}",
                comparison.first, comparison.second
            );
            assert_eq!(
                plan.warnings.is_empty(),
                comparison.equal,
                "{:?} against {:?}",
                comparison.first,
                comparison.second
            );
        }
        Ok(())
    }

    fn note_ref(stem: &str, at: &str) -> Option<NoteRef> {
        Some(NoteRef {
            stem: Stem::parse(stem)?,
            lineage: Lineage::parse(at)?,
        })
    }

    fn refusing(
        stem: &str,
        root_question: &str,
        notes: Vec<LevelNote>,
        refused: &[&str],
    ) -> Option<LevelsDirectory> {
        Some(LevelsDirectory::new(
            Stem::parse(stem)?,
            Some(root_question.to_owned()),
            notes,
            refused
                .iter()
                .map(|at| (lineage(at), NoteRejection::WrongKind))
                .collect(),
        ))
    }

    fn stems_named(texts: &[&str]) -> Vec<Stem> {
        texts.iter().filter_map(|text| Stem::parse(text)).collect()
    }

    #[test]
    fn a_plan_rejects_only_the_node_it_lists_rejected(
    ) -> Result<(), &'static str> {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        inputs.depth = depth(2);
        inputs.levels = [
            refusing("01-a-web", "A?", Vec::new(), &["1"]),
            refusing(
                "02-b-web",
                "B?",
                vec![note("1", "B?", &["X?", "Y?"]), note("2-2", "Y?", &[])],
                &["2-1"],
            ),
        ]
        .into_iter()
        .flatten()
        .collect();
        let plan = plan(&inputs);
        let rejects = |stem, at| {
            note_ref(stem, at)
                .map(|at| plan.rejects(&at))
                .ok_or("a note ref")
        };
        assert!(rejects("01-a-web", "1")?);
        assert!(!rejects("02-b-web", "1")?);
        assert!(rejects("02-b-web", "2-1")?);
        assert!(!rejects("02-b-web", "2-2")?);
        Ok(())
    }

    #[test]
    fn a_misdirected_finding_read_as_quarantined_plans_as_its_marker_would() {
        let mut read = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        read.findings = vec![retained("02-b-web.md", "A?", "web")];
        let mut marked = read.clone();
        marked.findings = Vec::new();
        marked.quarantined = quarantined(".02-b-web.md.invalid", Some("A?"));
        let read = read.with_findings_quarantined(
            &stems_named(&["02-b-web"]),
            &FakeUnicode,
        );
        assert_eq!(plan(&read), plan(&marked));
        assert_eq!(stems(&plan(&read)), ["02-a-web", "03-b-web"]);
    }

    #[test]
    fn a_misdirected_finding_below_its_named_questions_tree_leaves_it_on_its_tree(
    ) {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        inputs.findings = vec![retained("01-b-web.md", "A?", "web")];
        inputs.levels = levels("02-a-web", Some("A?"), Vec::new());
        let inputs = inputs.with_findings_quarantined(
            &stems_named(&["01-b-web"]),
            &FakeUnicode,
        );
        assert_eq!(stems(&plan(&inputs)), ["02-a-web", "03-b-web"]);
    }

    #[test]
    fn a_finding_failing_validation_read_as_quarantined_holds_its_index_for_no_question(
    ) {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.findings = vec![Finding::invalid("01-a-web.md")];
        let inputs = inputs.with_findings_quarantined(
            &stems_named(&["01-a-web"]),
            &FakeUnicode,
        );
        assert!(inputs.findings.is_empty());
        assert_eq!(
            inputs.quarantined,
            [IndexClaim::new(1, None, &FakeUnicode)]
        );
        assert_eq!(stems(&plan(&inputs)), ["02-a-web"]);
    }

    #[test]
    fn a_finding_failing_validation_that_names_its_question_plans_as_its_marker_would(
    ) {
        let mut read = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        read.findings =
            vec![Finding::invalid("01-a-web.md").still_naming("A?".into())];
        let mut marked = read.clone();
        marked.findings = Vec::new();
        marked.quarantined = quarantined(".01-a-web.md.invalid", Some("A?"));
        let read = read.with_findings_quarantined(
            &stems_named(&["01-a-web"]),
            &FakeUnicode,
        );
        assert_eq!(plan(&read), plan(&marked));
        assert_eq!(stems(&plan(&read)), ["01-a-web", "02-b-web"]);
    }

    #[test]
    fn reading_findings_as_quarantined_leaves_every_other_finding() {
        let mut inputs = inputs(outline(&["- [ ] A?", "- [ ] B?"]));
        let kept = vec![
            retained("01-a-web.md", "A?", "web"),
            Finding::invalid("05-Hand Named.md"),
        ];
        inputs.findings =
            [kept.clone(), vec![retained("02-b-web.md", "B?", "web")]].concat();
        let inputs = inputs.with_findings_quarantined(
            &stems_named(&["02-b-web"]),
            &FakeUnicode,
        );
        assert_eq!(inputs.findings, kept);
    }

    fn unread(document: RoundDocument) -> UnreadDocument {
        UnreadDocument {
            document,
            path: document.file_name().to_owned(),
            reason: UnrecognisedReason::NoKind,
            remedy: DocumentRemedy::AddKind,
        }
    }

    fn misnamed(directory: &str, name: &str) -> Option<MisnamedExtension> {
        MisnamedExtension::of(directory, name, &[name.to_owned()])
    }

    fn with_an_unmatched_finding(outline: Outline) -> RoundInputs {
        let mut inputs = inputs(outline);
        inputs.findings = vec![retained("01-x.md", "Why?", "web")];
        inputs
    }

    #[test]
    fn an_unread_outline_raises_no_unmatched_finding() {
        let mut inputs = with_an_unmatched_finding(Outline::default());
        inputs.unread = vec![unread(RoundDocument::Outline)];

        assert_eq!(plan(&inputs).warnings, Vec::new());
    }

    #[test]
    fn an_unread_brief_still_warns_unmatched_findings() {
        let mut inputs = with_an_unmatched_finding(outline(&["- [ ] A?"]));
        inputs.unread = vec![unread(RoundDocument::Brief)];

        assert_eq!(
            plan(&inputs).warnings,
            vec![Warning::UnmatchedFinding {
                name: "01-x.md".into(),
                question: "Why?".into(),
            }]
        );
    }

    #[test]
    fn the_plan_carries_its_unread_documents() {
        let mut inputs = inputs(Outline::default());
        inputs.unread =
            vec![unread(RoundDocument::Brief), unread(RoundDocument::Outline)];

        assert_eq!(plan(&inputs).unread, inputs.unread);
    }

    #[test]
    fn an_unread_outline_stops_conduct() {
        let mut inputs = inputs(Outline::default());
        inputs.unread =
            vec![unread(RoundDocument::Brief), unread(RoundDocument::Outline)];

        assert_eq!(
            inputs.stop(),
            Some(ConductStop::OutlineNotRead(unread(RoundDocument::Outline)))
        );
    }

    #[test]
    fn an_unread_brief_does_not_stop_conduct() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.unread = vec![unread(RoundDocument::Brief)];

        assert_eq!(inputs.stop(), None);
    }

    #[test]
    fn a_misnamed_extension_stops_conduct_naming_each_rename() {
        let renamed: Vec<MisnamedExtension> =
            misnamed("findings", "07-a-web.MD").into_iter().collect();
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        inputs.misnamed_extensions.clone_from(&renamed);

        assert_eq!(
            inputs.stop(),
            Some(ConductStop::MisnamedExtensions(renamed))
        );
    }

    #[test]
    fn misnamed_extensions_stop_conduct_before_an_unread_outline() {
        let mut inputs = inputs(Outline::default());
        inputs.unread = vec![unread(RoundDocument::Outline)];
        inputs.misnamed_extensions =
            misnamed("reports", "cost.MD").into_iter().collect();

        assert!(matches!(
            inputs.stop(),
            Some(ConductStop::MisnamedExtensions(_))
        ));
    }

    #[test]
    fn misnamed_extensions_are_stopped_in_set_relative_path_order() {
        let mut inputs = inputs(outline(&["- [ ] A?"]));
        let finding = misnamed("findings", "01-a-web.MD");
        let level_note = misnamed("findings/07-b-web.levels", "1.MD");
        inputs.misnamed_extensions = [level_note.clone(), finding.clone()]
            .into_iter()
            .flatten()
            .collect();

        assert_eq!(
            inputs.stop(),
            Some(ConductStop::MisnamedExtensions(
                [finding, level_note].into_iter().flatten().collect()
            ))
        );
    }

    #[test]
    fn nothing_stops_conduct_when_every_document_is_read() {
        let inputs = inputs(outline(&["- [ ] A?"]));

        assert_eq!(inputs.stop(), None);
    }
}
