---
type: "topic-research"
id: "04-how-do-change-history-signals-churn-hotspots-of-churn-openalex"
title: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?

## Question

How do change-history signals (churn, hotspots of churn combined with
complexity, change coupling) compare with static code metrics for predicting
defects and prioritising refactoring targets?

## Findings

**Short answer.** In two decades of empirical work, change-history (process)
metrics predict where defects occur at least as well as static code (product)
metrics, and usually better. They keep that lead when inspection effort is
counted. The best models combine both families. Process metrics carry most of
the signal, and static metrics add modest increments. The evidence for
*refactoring prioritisation* is much thinner. No study in the OpenAlex record
tests the practitioner "hotspot" score (change frequency times complexity)
directly against its parts. None measures whether hotspot rankings agree with
developers' judgement. None runs a controlled comparison of refactoring
outcomes in hotspots against outcomes in stable code. What exists supports
the hotspot rationale only indirectly. It also shows that the history
signals are noisy unless the history is cleaned first.

### Defect prediction: history versus static metrics

Graves et al. (IEEE TSE, 2000) studied a large, long-lived telecom system.
They concluded that process measures drawn from change history predicted the
distribution of faults over modules better than product measures of the code.
Nagappan and Ball (ICSE, 2005) refined churn itself. Absolute churn predicted
defect density poorly. *Relative* churn, normalised by component size and by
the time span of the churn, gave useful early prediction. Raw "lines changed"
rankings largely track file size, so churn should be normalised before it is
used to rank anything.

Moser, Pedrycz and Succi (ICSE, 2008) compared change metrics with static code
attributes for classifying defective Eclipse files. Change metrics were the
more efficient predictor, and cost-sensitive models classified more than 75%
of files correctly. D'Ambros, Lanza and Robbes (MSR, 2010) published a public
benchmark comparing the main families like for like. The families were process
metrics, previous defects, source-code metrics, entropy of changes and churn
of source-code metrics. History-derived signals came out competitive with or
better than single-version code metrics. Rahman and Devanbu (ICSE, 2013)
examined 85 releases of 12 open-source projects and explained *why* process
metrics win. Code metrics stay fairly stable from release to release, so
models built on them keep flagging the same large, complex files. Process
metrics follow where development, and therefore defect injection, is
happening now.

Not every history signal is worth its collection cost. Madeyski and Jureczko
(Software Quality Journal, 2015), building on Jureczko and Madeyski's 2011
review, judged individual process metrics by how much they improve a
product-metric baseline. The metrics were number of revisions, distinct
committers, modified lines, class newness and previous defects. Only some of
them justified collection. Work in other settings, such as infrastructure as
code (Dalla Palma et al., IEEE TSE, 2021), likewise evaluates product and
process metrics side by side rather than treating either as sufficient.

### What counting effort does to the rankings

Mende and Koschke (CSMR, 2010) pointed out that most defect models assume
every module costs the same to inspect. Under that assumption, simply ordering
files by size looks strong. Once effort is counted, usually in lines of code,
large files become expensive to inspect, and a model has to be judged on
defects found per unit of effort. Any score that rises with size inherits
that cost. Complexity metrics are strongly correlated with size, so they
inherit it too. Kamei et al. (ICSM, 2010) re-ran common findings under
effort-aware models. The record's abstract is truncated, but the paper is
generally cited as showing that process metrics still beat product metrics
when effort is counted.

Simple, effort-normalised rankings are hard to beat. In just-in-time,
change-level prediction, Yang et al. (FSE, 2016) found that unsupervised
models matched or beat supervised ones. These models rank by a single metric,
smallest or least-changed first. Liu et al. (ESEM, 2017) showed that code
churn is an especially effective single ranking metric. Huang, Xia and Lo
(ICSME, 2017; EMSE, 2018) qualified this result. The unsupervised rankings
find more defective changes at 20% of lines inspected, but they raise many
more false alarms and require inspecting many more separate changes. On a
more holistic set of measures, a supervised model that combines signals while
accounting for effort did better. At file level, Zhou et al. (TOSEM, 2018)
found that simple size-ordered models, ascending under effort-aware settings,
match or beat many complex cross-project models.

**Implication for the hotspot product (inference, not a measured result).**
Multiplying change frequency by complexity promotes a file both for changing
often and for being large and complex. Under effort-aware measures the
complexity term mostly pushes expensive files up the list, the opposite of
what the strongest baselines do. The expected pattern is as follows:

- The product should beat complexity alone, because it adds the stronger
  process signal.
- It will probably do no better than churn or change frequency alone, and may
  do worse.
- It will probably do worse than a size-normalised score such as changes per
  line.

Where the goal is effort-insensitive, the product is reasonable. One such
goal is finding the code that carries the most absolute defect or maintenance
cost, which is what the hotspot heuristic aims at. The evaluation measure,
not the score, decides whether "frequency × complexity" wins.

### Change coupling: a history signal with no static equivalent

Change coupling (also called evolutionary or logical coupling) describes
artefacts that are repeatedly committed together. D'Ambros, Lanza and Robbes
(WCRE, 2009) found that it correlates with defects in three large systems.
They linked this to its known association with design problems such as
architectural decay. Kirbas et al. studied a legacy financial system and a
modern telecom system, covering 7 years and 176 thousand files (ESEM, 2014;
JSEP, 2017). They found a positive correlation between evolutionary coupling
and defects, but its strength varied between systems. Change coupling is
therefore a complementary, context-dependent predictor. It points at
*structural* refactoring targets, such as hidden dependencies or modules to
merge or split, rather than at single complex files.

### History signals are noisy and need cleaning

Each common noise source measurably distorts churn and co-change:

- **Tangled commits.** Herzig and Zeller (MSR, 2013) found that up to 15% of
  bug-fix commits in five Java projects bundled several unrelated changes.
  They estimated that at least 16.6% of files on average were wrongly
  associated with bug reports. Their extended study (Herzig, Just and Zeller,
  EMSE, 2015) follows the effect into defect prediction models; its record
  carries no abstract, so its figures are not repeated here. Dias et al.
  (SANER, 2015) showed that bug fixes are routinely committed together with
  refactorings, and proposed untangling at the level of fine-grained changes.
  Raw commits can therefore make a file a "hotspot" or "coupled" only because
  it shared commits with the file a fix actually touched.
- **Reformatting and non-essential changes.** Kawrykow and Robillard (ICSE,
  2011) found that important changes come with many non-essential edits, such
  as rename-induced textual differences. These edits inflate line churn and
  create spurious co-change. They applied a detector for such edits to more
  than 24,000 changes. Giger, Pinzger and Gall (MSR, 2011) argued that
  lines-modified churn is "rather imprecise". They compared counts of
  fine-grained AST-level changes, which ignore layout edits, with churn for
  bug prediction. Neto, da Costa and Kulesza (SANER, 2018) analysed 31,518
  bug-introducing changes. SZZ implementations can flag behaviour-preserving
  refactorings as bug-introducing, which corrupts training labels.
- **Renames and moves.** Steidl, Hummel and Juergens (MSR, 2014) found that up
  to 38.9% of files in the systems they studied had incomplete histories
  because version control did not record moves. A rename resets a hotspot's
  counts and splits its co-change links across two identities.

The supported remedies are these: untangle or down-weight multi-concern
commits; count AST-level edits or drop non-essential changes; use
refactoring-aware SZZ; and reconstruct file lineage before computing change
frequency. No study applies all four and measures how much a hotspot or
coupling ranking improves.

### Prioritising refactoring targets

**Combining structure with history.** The closest scholarly analogues to the
hotspot heuristic are prioritisation models that add change activity to
structural severity. Tsantalis and Chatzigeorgiou (CSMR, 2011) observed that
detectors return too many suggestions to act on. They ranked refactoring
suggestions by the historical volatility of the affected code, reasoning that
refactoring volatile code improves maintainability most. Husien, Harun and
Lichter (Procedia Computer Science, 2017) combine smell severity with the
smell's change activity in a "harmfulness" model. Rani and Chhabra (2017)
prioritise smelly classes so that refactoring effort can be selective. Santana
et al. (ICSME, 2024) link agglomerations of smells to lower code stability,
meaning more modifications over time. These works use history to filter
structural findings, but none shows that the combined ranking beats either
signal alone.

**Agreement with developers.** Structure-only rankings align poorly with
developer judgement. Schumacher et al. (ESEM, 2010) compared developers' and
metric-based god-class detection and found they do not coincide by default.
Palomba et al. (ICSME, 2014) and a replication by Taibi, Janes and Lenarduzzi
(IST, 2017) studied whether developers perceive detected smells as real
problems. Palomba et al. (TSE, 2017) compared how developers treat textually
and structurally detected smells. Counsell et al. (2010) found that smell
eradication is rarely carried out in practice. Volatility-based ranking was
evaluated against future change, not against developers. Where developer
judgement is modelled directly, history is one input among several.
Pecorelli et al. (MSR, 2020) note that metric-based severity rankings ignore
developer perception, and train a prioritisation model on developers' own
criticality ratings. Sae-Lim, Hayashi and Saeki (ICPC, 2016) argue that what
needs refactoring depends on the task at hand, and rank smells by relevance
to the developer's current change. A global hotspot list does not capture
that. Code-review studies of OpenStack and Qt (Han et al., ICPC, 2021; EMSE,
2022) record which smells reviewers actually raise. They offer an in-situ
signal that has not been compared with hotspot rankings. No study measures
agreement between hotspot rankings and developer judgement as such.

**Does refactoring hotspots pay off?** Hotspot-like code is where the
potential payoff lies. Palomba et al. (ICSE, 2018) found that smelly classes
are significantly more change- and fault-prone. They also found these classes
become less so once the smells are removed, an observational before-and-after
association. Ratzinger, Sigmund and Gall (MSR, 2008) found that more
refactoring activity in a period was associated with fewer defects in the
following six months. Kim, Zimmermann and Nagappan (TSE, 2014) studied
Windows 7. The most-refactored modules showed larger reductions in
dependencies and some complexity measures. Their link to post-release defects
was confounded by concurrent changes, and developers perceived more benefit
than the history data could attribute to refactoring. Refactoring active code
also carries risk. Bavota et al. (SCAM, 2012) found that a non-trivial share
of refactorings induce later bug fixes, especially pull-up and push-down
moves within class hierarchies. Iannone et al. (EMSE, 2023) associated some
refactoring types with worse security outcomes. Bavota et al. (JSS, 2015)
found that refactorings often miss the classes quality indicators flag, and
often fail to remove the smell when they do target them. These associations
are confounded in three ways: hotspot files regress toward the mean, they
receive other changes at the same time, and developers choose what they
refactor. No study measures later change effort after refactoring hotspots
compared with stable files. That hotspot refactoring beats refactoring rarely
changed code is plausible, but no controlled comparison has shown it.

### Practical reading

- **Defect prediction.** Normalised churn, revisions, distinct authors, prior
  defects and change coupling form the stronger single family of signals.
  Static metrics complement them. Under effort-aware evaluation, size-
  normalised history signals are the ones to beat, and a raw
  frequency-times-complexity product is likely to underperform them.
- **Refactoring prioritisation.** Use static analysis to find *what* is wrong
  and change history to decide *which* of those problems to address first.
  Use change coupling to surface cross-file design debt that static metrics
  cannot see.
- **Data hygiene.** Clean the history first: untangle commits, ignore
  formatting-only edits and track renames.
- **Treat the ranking as a starting list.** It should be filtered by
  developer and task context, not read as a measure of developer consensus or
  as proof that refactoring will pay off. Prefer low-risk refactoring types in
  volatile code.

## Sources

- [Predicting fault incidence using software change history](https://doi.org/10.1109/32.859533) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.859533
  - openalex_id: W2147105902
  - published: 2000-07-01
  - accessed: 2026-12-18
- [Use of relative code churn measures to predict system defect density](https://doi.org/10.1145/1062455.1062514) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/1062455.1062514
  - openalex_id: W2100945416
  - published: 2005-01-01
  - accessed: 2026-12-18
- [A comparative analysis of the efficiency of change metrics and static code attributes for defect prediction](https://doi.org/10.1145/1368088.1368114) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/1368088.1368114
  - openalex_id: W2132887549
  - published: 2008-05-10
  - accessed: 2026-12-18
- [An extensive comparison of bug prediction approaches](https://doi.org/10.1109/msr.2010.5463279) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1109/msr.2010.5463279
  - openalex_id: W2163732854
  - published: 2010-05-01
  - accessed: 2026-12-18
- [How, and why, process metrics are better](https://doi.org/10.1109/icse.2013.6606589) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse.2013.6606589
  - openalex_id: W4206600618
  - published: 2013-05-01
  - accessed: 2026-12-18
- [Which process metrics can significantly improve defect prediction models? An empirical study](https://doi.org/10.1007/s11219-014-9241-7) — tier-1 — Software Quality Journal
  - doi: 10.1007/s11219-014-9241-7
  - openalex_id: W2045116160
  - published: 2014-06-17
  - accessed: 2026-12-18
- [A review of process metrics in defect prediction studies](https://openalex.org/W189600981) — tier-3 — Metody Informatyki Stosowanej
  - openalex_id: W189600981
  - published: 2011-01-01
  - accessed: 2026-12-18
- [Within-Project Defect Prediction of Infrastructure-as-Code Using Product and Process Metrics](https://doi.org/10.1109/tse.2021.3051492) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2021.3051492
  - openalex_id: W3118657661
  - published: 2021-01-14
  - accessed: 2026-12-18
- [On the Relationship Between Change Coupling and Software Defects](https://doi.org/10.1109/wcre.2009.19) — tier-1 — Working Conference on Reverse Engineering (WCRE)
  - doi: 10.1109/wcre.2009.19
  - openalex_id: W2111517663
  - published: 2009-01-01
  - accessed: 2026-12-18
- [The relationship between evolutionary coupling and defects in large industrial software](https://doi.org/10.1002/smr.1842) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.1842
  - openalex_id: W2587703861
  - published: 2017-02-07
  - accessed: 2026-12-18
- [The effect of evolutionary coupling on software defects: an industrial case study on a legacy system](https://doi.org/10.1145/2652524.2652577) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2652524.2652577
  - openalex_id: W2002554536
  - published: 2014-09-18
  - accessed: 2026-12-18
- [Towards a Severity and Activity based Assessment of Code Smells](https://doi.org/10.1016/j.procs.2017.10.040) — tier-1 — Procedia Computer Science
  - doi: 10.1016/j.procs.2017.10.040
  - openalex_id: W2763663065
  - published: 2017-01-01
  - accessed: 2026-12-18
- [Prioritization of smelly classes: A two phase approach (Reducing refactoring efforts)](https://doi.org/10.1109/ciact.2017.7977311) — tier-1 — International Conference on Computational Intelligence & Communication Technology (CICT)
  - doi: 10.1109/ciact.2017.7977311
  - openalex_id: W2735119047
  - published: 2017-02-01
  - accessed: 2026-12-18
- [Unraveling the Impact of Code Smell Agglomerations on Code Stability](https://doi.org/10.1109/icsme58944.2024.00049) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme58944.2024.00049
  - openalex_id: W4405602474
  - published: 2024-10-06
  - accessed: 2026-12-18
- [Effort-Aware Defect Prediction Models](https://doi.org/10.1109/csmr.2010.18) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2010.18
  - openalex_id: W2149014999
  - published: 2010-03-01
  - accessed: 2026-12-18
- [Revisiting common bug prediction findings using effort-aware models](https://doi.org/10.1109/icsm.2010.5609530) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2010.5609530
  - openalex_id: W2051978688
  - published: 2010-09-01
  - accessed: 2026-12-18
- [Effort-aware just-in-time defect prediction: simple unsupervised models could be better than supervised models](https://doi.org/10.1145/2950290.2950353) — tier-1 — ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering (ESEC/FSE)
  - doi: 10.1145/2950290.2950353
  - openalex_id: W2548915941
  - published: 2016-11-01
  - accessed: 2026-12-18
- [Code Churn: A Neglected Metric in Effort-Aware Just-in-Time Defect Prediction](https://doi.org/10.1109/esem.2017.8) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1109/esem.2017.8
  - openalex_id: W2774919641
  - published: 2017-11-01
  - accessed: 2026-12-18
- [Supervised vs Unsupervised Models: A Holistic Look at Effort-Aware Just-in-Time Defect Prediction](https://doi.org/10.1109/icsme.2017.51) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2017.51
  - openalex_id: W2767894374
  - published: 2017-09-01
  - accessed: 2026-12-18
- [Revisiting supervised and unsupervised models for effort-aware just-in-time defect prediction](https://doi.org/10.1007/s10664-018-9661-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-018-9661-2
  - openalex_id: W2898383220
  - published: 2018-10-27
  - accessed: 2026-12-18
- [How Far We Have Progressed in the Journey? An Examination of Cross-Project Defect Prediction](https://doi.org/10.1145/3183339) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/3183339
  - openalex_id: W2802138742
  - published: 2018-01-31
  - accessed: 2026-12-18
- [Developer-Driven Code Smell Prioritization](https://doi.org/10.1145/3379597.3387457) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/3379597.3387457
  - openalex_id: W3089863335
  - published: 2020-06-29
  - accessed: 2026-12-18
- [Ranking Refactoring Suggestions Based on Historical Volatility](https://doi.org/10.1109/csmr.2011.7) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2011.7
  - openalex_id: W2108005439
  - published: 2011-03-01
  - accessed: 2026-12-18
- [Do They Really Smell Bad? A Study on Developers' Perception of Bad Code Smells](https://doi.org/10.1109/icsme.2014.32) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2014.32
  - openalex_id: W2140504739
  - published: 2014-09-01
  - accessed: 2026-12-18
- [How developers perceive smells in source code: A replicated study](https://doi.org/10.1016/j.infsof.2017.08.008) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2017.08.008
  - openalex_id: W2752705533
  - published: 2017-09-06
  - accessed: 2026-12-18
- [Context-based code smells prioritization for prefactoring](https://doi.org/10.1109/icpc.2016.7503705) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2016.7503705
  - openalex_id: W2472384644
  - published: 2016-05-01
  - accessed: 2026-12-18
- [Building empirical support for automated code smell detection](https://doi.org/10.1145/1852786.1852797) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/1852786.1852797
  - openalex_id: W1999993570
  - published: 2010-09-16
  - accessed: 2026-12-18
- [The Scent of a Smell: An Extensive Comparison Between Textual and Structural Smells](https://doi.org/10.1109/tse.2017.2752171) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2017.2752171
  - openalex_id: W4253136463
  - published: 2017-09-14
  - accessed: 2026-12-18
- [Exploring the Eradication of Code Smells: An Empirical and Theoretical Perspective](https://doi.org/10.1155/2010/820103) — tier-1 — Advances in Software Engineering
  - doi: 10.1155/2010/820103
  - openalex_id: W2156168162
  - published: 2010-03-17
  - accessed: 2026-12-18
- [Understanding Code Smell Detection via Code Review: A Study of the OpenStack Community](https://doi.org/10.1109/icpc52881.2021.00038) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc52881.2021.00038
  - openalex_id: W3175279244
  - published: 2021-05-01
  - accessed: 2026-12-18
- [Code smells detection via modern code review: a study of the OpenStack and Qt communities](https://doi.org/10.1007/s10664-022-10178-7) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-022-10178-7
  - openalex_id: W4280612920
  - published: 2022-07-04
  - accessed: 2026-12-18
- [On the diffuseness and the impact on maintainability of code smells: a large scale empirical investigation](https://doi.org/10.1145/3180155.3182532) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3180155.3182532
  - openalex_id: W2886644922
  - published: 2018-05-27
  - accessed: 2026-12-18
- [An Empirical Study of RefactoringChallenges and Benefits at Microsoft](https://doi.org/10.1109/tse.2014.2318734) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2014.2318734
  - openalex_id: W2159725273
  - published: 2014-04-18
  - accessed: 2026-12-18
- [On the relation of refactorings and software defect prediction](https://doi.org/10.1145/1370750.1370759) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/1370750.1370759
  - openalex_id: W1973306813
  - published: 2008-05-10
  - accessed: 2026-12-18
- [When Does a Refactoring Induce Bugs? An Empirical Study](https://doi.org/10.1109/scam.2012.20) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam.2012.20
  - openalex_id: W2000679946
  - published: 2012-09-01
  - accessed: 2026-12-18
- [Rubbing salt in the wound? A large-scale investigation into the effects of refactoring on security](https://doi.org/10.1007/s10664-023-10287-x) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-023-10287-x
  - openalex_id: W4378072131
  - published: 2023-05-24
  - accessed: 2026-12-18
- [An experimental investigation on the innate relationship between quality and refactoring](https://doi.org/10.1016/j.jss.2015.05.024) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2015.05.024
  - openalex_id: W1524601730
  - published: 2015-05-21
  - accessed: 2026-12-18
- [The impact of tangled code changes](https://doi.org/10.1109/msr.2013.6624018) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1109/msr.2013.6624018
  - openalex_id: W2139885493
  - published: 2013-05-01
  - accessed: 2026-12-18
- [The impact of tangled code changes on defect prediction models](https://doi.org/10.1007/s10664-015-9376-6) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-015-9376-6
  - openalex_id: W2093897789
  - published: 2015-04-16
  - accessed: 2026-12-18
- [Untangling fine-grained code changes](https://doi.org/10.1109/saner.2015.7081844) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2015.7081844
  - openalex_id: W2097227214
  - published: 2015-03-01
  - accessed: 2026-12-18
- [Non-essential changes in version histories](https://doi.org/10.1145/1985793.1985842) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/1985793.1985842
  - openalex_id: W2149672479
  - published: 2011-05-21
  - accessed: 2026-12-18
- [Comparing fine-grained source code changes and code churn for bug prediction](https://doi.org/10.1145/1985441.1985456) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/1985441.1985456
  - openalex_id: W2027806980
  - published: 2011-05-21
  - accessed: 2026-12-18
- [The impact of refactoring changes on the SZZ algorithm: An empirical study](https://doi.org/10.1109/saner.2018.8330225) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2018.8330225
  - openalex_id: W2796283679
  - published: 2018-03-01
  - accessed: 2026-12-18
- [Incremental origin analysis of source code files](https://doi.org/10.1145/2597073.2597111) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/2597073.2597111
  - openalex_id: W2049576151
  - published: 2014-05-31
  - accessed: 2026-12-18
