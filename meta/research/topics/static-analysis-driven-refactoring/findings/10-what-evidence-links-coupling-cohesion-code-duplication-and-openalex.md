---
type: "topic-research"
id: "10-what-evidence-links-coupling-cohesion-code-duplication-and-openalex"
title: "What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?

## Question

What empirical evidence connects structural code properties (coupling,
cohesion and code duplication) and architecture-level smells (such as cyclic
and hub-like dependencies) to maintenance cost or defects? How strong is that
evidence once confounders are controlled for, and does removing the
structures pay off?

## Findings

### Summary

All four kinds of structure have been linked to defects or maintenance cost.
The links differ a lot in strength and in what they actually show.

- **Coupling** has a real but modest association with fault-proneness. Most
  of its predictive value disappears once class size and change history are
  in the model.
- **Cohesion** metrics (the LCOM family) are the weakest of the class-level
  design metrics. They rarely survive adjustment for size.
- **Duplication** is costly mainly through *unintentional inconsistent
  change*: a fix or edit reaches one copy but not its siblings. Duplication
  volume by itself is a weak signal.
- **Architectural smells and architectural debt** concentrate error-prone and
  change-prone files and carry measurable extra maintenance cost. The
  best-validated results come from patterns that combine dependency structure
  with revision history. Purely static smells such as cyclic dependencies have
  supporting evidence, and hub-like dependency has the thinnest evidence.
- **Interventional evidence is sparse.** Few measured before-and-after studies
  show that refactoring these structures away lowered later defect rates or
  effort.

Almost all of the evidence is correlational. Several quantitative details in
the literature come from widely cited full-text results, not from the
abstracts the bibliographic records carry. These are flagged below.

### Coupling and cohesion

Basili, Briand and Melo were the first to test the Chidamber–Kemerer
object-oriented design metrics, which include coupling and lack-of-cohesion
measures, as predictors of fault-prone classes. They framed the metrics as
"early quality indicators", and placed the work alongside earlier studies
linking the same metrics to how often classes change. Later studies repeated
the design in other settings:

- an industrial case study testing hypotheses that tie size, coupling,
  cohesion, inheritance and reuse to fault-proneness (Yu, Systä and Müller);
- public multi-release datasets with machine-learning predictors (Rathore and
  Gupta);
- security vulnerabilities rather than general faults (Chowdhury and
  Zulkernine).

Gyimóthy, Ferenc and Siket validated the suite against faults in Mozilla.
Their paper is widely cited for finding coupling (CBO) among the most useful
single predictors, alongside lines of code. Cohesion (LCOM) was weaker and
inheritance metrics were of little use. Radjenović et al.'s systematic review
is commonly cited for the same pattern across many studies: CBO, RFC, WMC and
size are the most consistently useful object-oriented metrics, and LCOM and
inheritance metrics the least useful. Neither record's abstract carries these
details, so they rest on the papers' known results.

**Size confounding.** El Emam, Benlarbi, Goel and Rai showed that earlier
validation studies had not treated class size as a confounder. They found "a
strong size confounding effect". In their data, many metric–fault
associations weakened or vanished once size was in the model, so much of what
the metrics seemed to measure was simply that bigger classes have more faults.
Evanco objected that size is not a true confounder, because it is not
causally prior to the design properties the metrics capture. On that view,
adjusting for size isolates a metric's *incremental* information but may
understate its causal role if coupling drives size. Later studies confirmed
that size confounding is real and material:

- Zhou, Xu, Leung and Chen measured how far size confounding distorts fault
  prediction and compared methods for removing it.
- Zhou, Leung and Xu applied the same analysis to change-proneness.
- A meta-analysis over 127 C++ and 113 Java systems by Lu, Zhou and Xu, in a
  lower-tier venue, applied it to maintainability.

**History dominates.** Static metrics add little once process metrics such as
churn, revisions, authors and past defects are in the model.

- Moser, Pedrycz and Succi found change metrics more efficient predictors of
  defective Eclipse files. Their cost-sensitive models classified over 75% of
  files correctly.
- Rahman and Devanbu studied 85 releases of 12 projects. They found that
  process metrics beat code metrics because code metrics are "stagnant": they
  keep flagging the same large, complex files whether or not those files are
  still defect-prone.
- Arisholm, Briand and Johannessen are commonly cited for finding that, on an
  industrial Java system, structural design measures alone gave the weakest
  models. This also rests on the paper's known results.

Coupling metrics therefore keep a small, sometimes significant, independent
association with defects after size adjustment. Their added predictive value
over size plus history is marginal: a few points of accuracy at most, and
often none. Cohesion metrics contribute essentially nothing once history is
present. Structural metrics are better justified by their design and
changeability rationale than by how much they add to defect prediction.

### Code duplication

Cloning is commonly "assumed to inflate maintenance costs". The evidence
supports a narrower claim.

**How common inconsistent change is.** Krinke measured consistent and
inconsistent changes to clone groups across versions of open-source systems.
He found that about half of the changes to clone groups are inconsistent.
Inconsistency alone is therefore a weak alarm, because many divergent edits
are deliberate specialisations. Kapser and Godfrey reached a related
conclusion. In "'Cloning considered harmful' considered harmful" they
catalogue cloning patterns that are reasonable engineering choices.

**Where the faults are.** Juergens, Deissenboeck, Hummel and Wagner ("Do code
clones matter?") ran a large study on industrial and open-source systems.
They noted that no substantial earlier study of cloning's effect on
correctness existed, and asked whether inconsistent changes to clones
indicate faults. The paper is widely cited for finding that inconsistent
changes were frequent. Among the *unintentionally* inconsistent ones, roughly
half were confirmed as faults by the developers. The record did not carry
that figure, so treat it as indicative. The key distinction stands either
way: faults concentrate in the inconsistencies the developers did not intend.

**Late propagation.** In late propagation, one clone is modified, the pair
diverges, and a sibling is patched later to match. This evolution pattern is
the one most associated with faults. Barbour, Khomh and Zou characterised
which forms of late propagation are risky, and later examined the
fault-proneness of clone evolution patterns more broadly. Ehsan et al. asked
again whether late propagation is harmful.

**Conflicting results.** Results conflict across studies. Mondal et al. note
that some studies find clones attract extra changes and faults, while others
find cloned code more stable than non-cloned code. They attribute the
contradiction to differences in method, clone detector and subject system.
Mondal, Roy and Schneider's comparisons by clone type show that
bug-proneness and late-propagation tendency are not uniform across clone
types.

For practical tooling, this means clone groups should be flagged by their
change history (divergent edits followed by catch-up edits), not by
duplication percentage alone. When an inconsistent change is found, the
deciding question is whether the developer intended it.

### Architecture-level smells and architectural debt

**History-informed patterns are the strongest evidence.** The clearest link
between structure and maintenance cost comes from Cai, Kazman and
colleagues. Their "hotspot patterns" (Mo, Cai, Kazman and Xiao) are detected
"by the combination of history and architecture information". They include
Unstable Interface and Implicit Cross-module Dependency, and they pinpoint the
most error-prone and change-prone files. Xiao, Cai, Kazman, Mo and Feng start
from the observation that most error-prone files are architecturally
connected and that flawed relations propagate defects among them. They model
such file groups as *architectural debt* and quantify how its maintenance
cost grows over time "just like debts accumulate interest". Mo et al.'s
architecture anti-pattern suite mixes purely structural anti-patterns,
including dependency cycles among files and packages, with history-informed
ones. The suite as a whole is validated as being "involved in high
maintenance costs". In all of these studies, part of the cost signal comes
from co-change and bug-fix churn, not from static structure alone.

**Cyclic dependencies.** The most targeted evidence for a purely static smell
is Oyetoyan, Cruzes and Conradi's work.

- One study examined the defect profile of components according to whether
  they sit in dependency cycles.
- A follow-up tracked components moving into and out of cycles across
  releases, comparing defect-proneness across those transitions. Its stated
  motivation is that breaking cycles is costly, so refactoring needs evidence
  of a quality payoff.

This pair is the closest the literature comes to isolating cycle membership
as a history-free defect predictor, although the record for the first study
carries no abstract or effect sizes. Le, Medvidović and colleagues report
"a significant correlation between architectural smells … and implementation
issues" across prior studies. Over 10 open-source systems, they show that
current architectural-decay information, including dependency-cycle smells,
predicts future issue-proneness and change-proneness.

**Hub-like dependency.** Hub-like dependency has the thinnest evidence. It is
studied mainly through the Arcan tool family, which detects Cyclic, Unstable
and Hub-Like Dependency smells. The PageRank/criticality work ranks smells
for refactoring priority and does not measure outcomes. The outcome study by
Sas et al. describes itself as a first attempt to measure the "interest" on
architectural smells, by correlating smell presence with the frequency and
size of code changes. As of 2021 the authors described change-cost evidence
for these smells as not "thoroughly investigated", and the record's abstract
did not allow per-smell results to be confirmed. A large study of 782 Java and
Python projects found that architectural smells co-locate on the same
components. This confounds any attribution to a single smell: a hub's
apparent effect may be partly carried by cycles on the same component.

No study surfaced that controls for component size and change history and
then shows cycle or hub membership adding predictive power. That question
remains open.

### Does removing these structures pay off?

The claim that refactoring structural or architectural problems reduces later
defects or effort is mostly projected, not measured.

- **Projected savings.** Kazman et al. state that refactoring benefits "have
  historically been difficult for architects to quantify or justify". In an
  industrial case study, they located the architectural roots of bugginess
  and built a cost-benefit case from the affected files' historical bug and
  change costs. The projection persuaded the company to refactor, but it is
  not a controlled post-refactoring measurement.
- **Diagnosis and buy-in.** Mo et al. applied the same family of tools
  (Decoupling Level, Propagation Cost, flaw and root detection) to 8
  industrial projects. They report that practitioners found the results
  actionable and planned refactoring. This is an experience report, not
  outcome data.
- **Smells versus effort.** Sjøberg et al. ran a controlled study of
  professional developers doing maintenance tasks on four functionally
  equivalent Java systems. Code smells as a group were not significantly
  associated with higher effort once file size and number of changes were
  accounted for, so removing smells is unlikely to yield large effort savings
  by itself. This concerns code-level rather than architecture-level smells,
  but it shows that size and change-history controls are essential in any
  before-and-after evaluation. A related thesis on whether code smells can
  support maintainability assessments was also found, though only its title
  and metadata were available.
- **Refactoring in practice.** Bavota et al. found that refactorings often do
  not target the classes metrics or smells flag. When they do, they rarely
  remove the smell. A separate study by Bavota et al. found that a non-trivial
  share of refactorings induce later bug fixes, and some refactoring types,
  notably hierarchy-related ones, are particularly risky.

### Implications for static-analysis-driven refactoring

- Coupling and cohesion scores alone are weak defect-triage signals. A ranking
  that combines size with change frequency captures most of the predictive
  signal.
- Duplication findings should be prioritised by inconsistent-change and
  late-propagation history, not by clone volume.
- Statically detected cycles and hubs point at a real, empirically supported
  risk. Prioritising them by overlap with change hotspots is the
  better-evidenced way to find where structure is actually costing effort and
  defects.
- The benefit of removing these structures should be treated as a
  hypothesis. Teams should measure bug-fix and change rates on refactored
  files before and after, against comparable untouched files, with size and
  history controlled.

## Sources

- [A validation of object-oriented design metrics as quality indicators](https://doi.org/10.1109/32.544352) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.544352
  - openalex_id: W2121866145
  - published: 1996-10-01
  - accessed: 2026-12-18
- [Predicting fault-proneness using OO metrics. An industrial case study](https://doi.org/10.1109/csmr.2002.995794) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2002.995794
  - openalex_id: W2156292929
  - published: 2003-06-25
  - accessed: 2026-12-18
- [Investigating object-oriented design metrics to predict fault-proneness of software modules](https://doi.org/10.1109/conseg.2012.6349484) — tier-1 — CSI International Conference on Software Engineering (CONSEG)
  - doi: 10.1109/conseg.2012.6349484
  - openalex_id: W2025659008
  - published: 2012-09-01
  - accessed: 2026-12-18
- [Using complexity, coupling, and cohesion metrics as early indicators of vulnerabilities](https://doi.org/10.1016/j.sysarc.2010.06.003) — tier-1 — Journal of Systems Architecture
  - doi: 10.1016/j.sysarc.2010.06.003
  - openalex_id: W2004758929
  - published: 2010-06-21
  - accessed: 2026-12-18
- [Empirical validation of object-oriented metrics on open source software for fault prediction](https://doi.org/10.1109/tse.2005.112) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2005.112
  - openalex_id: W2128666163
  - published: 2005-10-01
  - accessed: 2026-12-18
- [Software fault prediction metrics: A systematic literature review](https://doi.org/10.1016/j.infsof.2013.02.009) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2013.02.009
  - openalex_id: W2160988203
  - published: 2013-02-21
  - accessed: 2026-12-18
- [The confounding effect of class size on the validity of object-oriented metrics](https://doi.org/10.1109/32.935855) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.935855
  - openalex_id: W2160538621
  - published: 2001-07-01
  - accessed: 2026-12-18
- [Comments on "The confounding effect of class size on the validity of object-oriented metrics"](https://doi.org/10.1109/tse.2003.1214331) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2003.1214331
  - openalex_id: W2100157906
  - published: 2003-07-01
  - accessed: 2026-12-18
- [An in-depth study of the potentially confounding effect of class size in fault prediction](https://doi.org/10.1145/2556777) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2556777
  - openalex_id: W1985797722
  - published: 2014-02-01
  - accessed: 2026-12-18
- [Examining the Potentially Confounding Effect of Class Size on the Associations between Object-Oriented Metrics and Change-Proneness](https://doi.org/10.1109/tse.2009.32) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2009.32
  - openalex_id: W2122475259
  - published: 2009-05-27
  - accessed: 2026-12-18
- [Meta-analysis of Potentially Confounding Effect of Class Size on Associations between object-oriented Metrics and Maintainability](https://openalex.org/W2255451367) — tier-3 — Journal of Southeast University
  - openalex_id: W2255451367
  - published: 2008-09-01
  - accessed: 2026-12-18
- [A comparative analysis of the efficiency of change metrics and static code attributes for defect prediction](https://doi.org/10.1145/1368088.1368114) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/1368088.1368114
  - openalex_id: W2132887549
  - published: 2008-05-10
  - accessed: 2026-12-18
- [How, and why, process metrics are better](https://doi.org/10.1109/icse.2013.6606589) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2013.6606589
  - openalex_id: W4206600618
  - published: 2013-05-01
  - accessed: 2026-12-18
- [A systematic and comprehensive investigation of methods to build and evaluate fault prediction models](https://doi.org/10.1016/j.jss.2009.06.055) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2009.06.055
  - openalex_id: W1975040830
  - published: 2009-07-12
  - accessed: 2026-12-18
- [A Study of Consistent and Inconsistent Changes to Code Clones](https://doi.org/10.1109/wcre.2007.7) — tier-1 — Working Conference on Reverse Engineering (WCRE)
  - doi: 10.1109/wcre.2007.7
  - openalex_id: W2145891223
  - published: 2007-10-01
  - accessed: 2026-12-18
- [Do code clones matter?](https://doi.org/10.1109/icse.2009.5070547) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2009.5070547
  - openalex_id: W2119887272
  - published: 2009-01-01
  - accessed: 2026-12-18
- [“Cloning considered harmful” considered harmful: patterns of cloning in software](https://doi.org/10.1007/s10664-008-9076-6) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-008-9076-6
  - openalex_id: W2090432523
  - published: 2008-07-24
  - accessed: 2026-12-18
- [Late propagation in software clones](https://doi.org/10.1109/icsm.2011.6080794) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2011.6080794
  - openalex_id: W2018890516
  - published: 2011-09-01
  - accessed: 2026-12-18
- [An investigation of the fault-proneness of clone evolutionary patterns](https://doi.org/10.1007/s11219-017-9375-5) — tier-1 — Software Quality Journal
  - doi: 10.1007/s11219-017-9375-5
  - openalex_id: W2626932320
  - published: 2017-06-13
  - accessed: 2026-12-18
- [Is Late Propagation a Harmful Code Clone Evolutionary Pattern? An Empirical Study](https://doi.org/10.1007/978-981-16-1927-4_11) — tier-3 — Springer eBooks
  - doi: 10.1007/978-981-16-1927-4_11
  - openalex_id: W3191599275
  - published: 2021-08-04
  - accessed: 2026-12-18
- [An Empirical Study of the Impacts of Clones in Software Maintenance](https://doi.org/10.1109/icpc.2011.14) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2011.14
  - openalex_id: W2100868036
  - published: 2011-06-01
  - accessed: 2026-12-18
- [A comparative study on the bug-proneness of different types of code clones](https://doi.org/10.1109/icsm.2015.7332455) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2015.7332455
  - openalex_id: W2171368158
  - published: 2015-09-01
  - accessed: 2026-12-18
- [Bug-proneness and late propagation tendency of code clones: A Comparative study on different clone types](https://doi.org/10.1016/j.jss.2018.05.028) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2018.05.028
  - openalex_id: W2804316997
  - published: 2018-05-19
  - accessed: 2026-12-18
- [Hotspot Patterns: The Formal Definition and Automatic Detection of Architecture Smells](https://doi.org/10.1109/wicsa.2015.12) — tier-1 — Working IEEE/IFIP Conference on Software Architecture (WICSA)
  - doi: 10.1109/wicsa.2015.12
  - openalex_id: W1933119144
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Identifying and quantifying architectural debt](https://doi.org/10.1145/2884781.2884822) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/2884781.2884822
  - openalex_id: W2359516361
  - published: 2016-05-14
  - accessed: 2026-12-18
- [Architecture Anti-Patterns: Automatically Detectable Violations of Design Principles](https://doi.org/10.1109/tse.2019.2910856) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2019.2910856
  - openalex_id: W2941318293
  - published: 2019-04-24
  - accessed: 2026-12-18
- [A study of cyclic dependencies on defect profile of software components](https://doi.org/10.1016/j.jss.2013.07.039) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2013.07.039
  - openalex_id: W2083971713
  - published: 2013-07-27
  - accessed: 2026-12-18
- [Transition and defect patterns of components in dependency cycles during software evolution](https://doi.org/10.1109/csmr-wcre.2014.6747180) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/csmr-wcre.2014.6747180
  - openalex_id: W1979859315
  - published: 2014-02-01
  - accessed: 2026-12-18
- [On the relation between architectural smells and source code changes](https://doi.org/10.1002/smr.2398) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.2398
  - openalex_id: W3209353953
  - published: 2021-10-27
  - accessed: 2026-12-18
- [PageRank and criticality of architectural smells](https://doi.org/10.1145/3344948.3344982) — tier-1 — European Conference on Software Architecture
  - doi: 10.1145/3344948.3344982
  - openalex_id: W2971808104
  - published: 2019-09-09
  - accessed: 2026-12-18
- [Empirical study on the correlation among architectural smells](https://doi.org/10.1016/j.infsof.2026.108283) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2026.108283
  - openalex_id: W7172393291
  - published: 2026-08-04
  - accessed: 2026-12-18
- [Architectural Decay as Predictor of Issue- and Change-Proneness](https://doi.org/10.1109/icsa51549.2021.00017) — tier-1 — IEEE International Conference on Software Architecture (ICSA)
  - doi: 10.1109/icsa51549.2021.00017
  - openalex_id: W3131424883
  - published: 2021-03-01
  - accessed: 2026-12-18
- [Relating Architectural Decay and Sustainability of Software Systems](https://doi.org/10.1109/wicsa.2016.15) — tier-1 — Working IEEE/IFIP Conference on Software Architecture (WICSA)
  - doi: 10.1109/wicsa.2016.15
  - openalex_id: W2494335138
  - published: 2016-04-01
  - accessed: 2026-12-18
- [A Case Study in Locating the Architectural Roots of Technical Debt](https://doi.org/10.1109/icse.2015.146) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2015.146
  - openalex_id: W4229635402
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Experiences applying automated architecture analysis tool suites](https://doi.org/10.1145/3238147.3240467) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1145/3238147.3240467
  - openalex_id: W2888334439
  - published: 2018-09-03
  - accessed: 2026-12-18
- [Quantifying the Effect of Code Smells on Maintenance Effort](https://doi.org/10.1109/tse.2012.89) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2012.89
  - openalex_id: W2014418158
  - published: 2013-07-25
  - accessed: 2026-12-18
- [An experimental investigation on the innate relationship between quality and refactoring](https://doi.org/10.1016/j.jss.2015.05.024) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2015.05.024
  - openalex_id: W1524601730
  - published: 2015-05-21
  - accessed: 2026-12-18
- [When Does a Refactoring Induce Bugs? An Empirical Study](https://doi.org/10.1109/scam.2012.20) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam.2012.20
  - openalex_id: W2000679946
  - published: 2012-09-01
  - accessed: 2026-12-18
- [Assessing the Capability of Code Smells to Support Software Maintainability Assessments : Empirical Inquiry and Methodological Approach](https://openalex.org/W2200579066) — tier-2 — NVA (Nasjonalt vitenarkiv)
  - openalex_id: W2200579066
  - published: 2012-01-01
  - accessed: 2026-12-18
