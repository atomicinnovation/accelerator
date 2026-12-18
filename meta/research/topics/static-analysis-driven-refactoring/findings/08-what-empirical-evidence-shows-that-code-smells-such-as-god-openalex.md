---
type: "topic-research"
id: "08-what-empirical-evidence-shows-that-code-smells-such-as-god-openalex"
title: "What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?

## Question

What empirical evidence shows that code smells (such as God Class, Long
Method and Feature Envy) predict change-proneness, fault-proneness or
maintenance effort, and which smells carry the strongest effect?

## Findings

### Summary

The answer depends on which outcome is measured. Mining studies of
open-source histories consistently find that smelly classes change more often
and attract more fault fixes than other classes. Classes with several smells
fare worse still. Once class size, change activity and better fault
labelling are taken into account, the effect shrinks a great deal. A few
smell types keep a statistically significant but small link to faults.
Others, such as Switch Statements, keep none. In a controlled study of
maintenance effort, no smell had an independent effect once file size and
the number of changes were controlled for. Smells are useful markers for
deciding which code to inspect first. The evidence that they *cause*
faults or extra effort is weak and has only recently been tested directly.

### Change- and fault-proneness: a consistent raw association

Khomh, Di Penta, Guéhéneuc and Antoniol's exploratory study (Empirical
Software Engineering, published online 2011) is the study most of this
literature builds on. It analysed releases of several Java systems, including
ArgoUML and Eclipse. Classes taking part in antipatterns were more likely to
change and to be involved in fault fixes than other classes. The effect was
not uniform. Some antipatterns raised fault risk more than others, and
Message Chains did so most consistently. The study also related the *number*
of antipatterns in a class to its change-proneness.

The largest study is by Palomba, Bavota, Di Penta, Fasano, Oliveto and De
Lucia (Empirical Software Engineering, 2018, also summarised as an ICSE 2018
companion paper). It covers 395 releases of 30 open-source Java projects and
17,350 manually validated instances of 13 smell types. Its aim was to fix
weaknesses in the earlier evidence, such as small samples. It found that
smelly classes are markedly more change- and fault-prone than non-smelly
ones, and that classes with several smells fare worse. The study also warns
that the most widespread smells tend to be size-related. Class size and
smell co-occurrence explain much of the raw association.

A related line of work points the same way for static-analysis findings
generally. Lenarduzzi, Saarimäki and Taibi (Journal of Systems and Software,
2020) report that some SonarQube issues have a significant but small effect
on faults and changes.

### Size and change history explain much of the signal

Size is the main confounder. The methodological baseline comes from work on
object-oriented metrics. El Emam et al. (IEEE TSE, 2001) showed a strong
class-size confounding effect, which cast doubt on earlier studies that had
validated design metrics as fault predictors without adjusting for size.
Zhou, Leung and Xu (IEEE TSE, 2009) ran the same check for change-proneness.
Zhou et al. (ACM TOSEM, 2014) then studied in depth how large the size
confound is in fault prediction, which statistical methods remove it, and
what removing it does to model performance. Most structural smells are
partly defined by size and complexity thresholds, God Class or Blob above
all. So a model without a size term credits the smell with an effect that
belongs to size.

God Class shows this most clearly. Olbrich, Cruzes and Sjøberg (ICSM 2010)
followed God Classes and Brain Classes through the history of three
open-source systems. In absolute terms these classes changed more and held
more defects. Per unit of size, they were no more change- or fault-prone,
and in some cases less so. The authors concluded that not all smells are
harmful, and that a large class with many responsibilities may be a
reasonable design.

Smell-specific multivariate studies leave an uneven and modest residual
effect. Hall, Zhang, Bowes and Sun (ACM TOSEM, 2014) fitted Negative Binomial
regression models to five less-studied smells (Data Clumps, Switch
Statements, Speculative Generality, Message Chains and Middle Man) in
Eclipse, ArgoUML and Apache Commons, and reported McFadden effect sizes. As
their title says, *some* smells have a significant but *small* effect on
faults. Switch Statements had no effect. None of the studies reviewed here
gives a figure for the share of the raw association that is lost once size,
churn and change history are all controlled together.

Change history is a harder covariate to handle. Some smells, such as
Divergent Change, Shotgun Surgery and Parallel Inheritance, are *defined* by
co-change. Palomba et al.'s HIST approach (IEEE TSE, 2015) detects them from
version history. As predictors of change-proneness they are therefore partly
circular, and adjusting for change history would partly remove the smell
itself. So the question of how much of the effect survives has no single
answer across smell types.

### Maintenance effort: little independent effect

Sjøberg, Yamashita, Anda, Mockus and Dybå (IEEE TSE, 2013) ran the most
direct test. Six professional developers each spent three to four weeks on
three maintenance tasks across four functionally equivalent Java systems.
They modified 298 files, and an IDE plug-in logged the time spent on each
file. The study measured twelve smells. Once file size and the number of
changes were controlled for, no smell was significantly associated with
more effort. Refused Bequest was associated with slightly *less* effort.
File size and change count explained effort far better than smells did. A
companion comparison of the same four systems by Sjøberg, Anda and Mockus
(ESEM 2012) found that common maintainability surrogates disagreed with each
other and predicted system-level maintenance effort poorly. These surrogates
included the Maintainability Index, structural measures, Feature Envy and
God Class. System size was the most consistent predictor.

Interactions between smells tell a somewhat different story. Yamashita and
Moonen (ICSE 2013) studied professional developers implementing change
requests on four medium-sized Java systems. They examined how 12 smells
interact, whether in the same artefact or coupled across artefacts, and
linked those interactions to the maintenance problems observed each day.
They concluded that smell interactions, not only individual smells, relate
to maintenance problems. The outcome here was problems the developers ran
into, not field faults. Martins, Bezerra and Uchôa (SBSI 2019) applied the
same framing to software product lines, at a more modest scale.

### Co-occurring and interrelated smells

Smells usually appear together. Palomba, Oliveto and De Lucia's replicated
association-rule study (MaLTeSQuE 2017) mined which smell types co-occur in
the same code elements. Because co-occurrence is common, any effect
reported for a single smell partly absorbs the smells that come with it.
Several studies treat the interaction between smells as structural, beyond
two smells sitting in the same class. Jaafar et al. (Empirical Software
Engineering, 2016) found that classes with static dependencies on
antipattern classes are more fault- and change-prone than other classes. So
fault risk spreads along relationships that a per-class smell flag does not
capture. Jaafar et al. (QRS 2017) report that classes where anti-patterns
coincide with code clones are more fault-prone.

Palomba et al. (IEEE TSE, 2018) measured how severe a class's smells are
instead of counting them. They added a *code smell intensity* measure to
bug-prediction models built on product and process metrics, and report that
the smell-aware model predicts bugs better for smelly classes. Even so, no
study reviewed here tests a named combination, such as God Class with
Feature Envy or God Class with Message Chains, against its single-smell
baselines with size controlled. Multi-smell classes are almost always large.

### How robust the fault evidence is

The foundational fault evidence rests on heuristic labelling. Khomh et al.
and Saboury et al. found fault-fixing commits by keyword heuristics, and
traced fault-inducing changes with SZZ-style steps. Palomba et al. validated
the smell side manually, but the fault side still came from mined fix
history. Work on SZZ itself shows that this mapping is noisy. Rosa et al.
(ICSE 2021) built an oracle from commits in which developers name the
change that introduced a bug, and used it to compare SZZ implementations.
Rani, Petrulio and Bacchelli (Empirical Software Engineering, 2024) say SZZ
still struggles with accuracy, and refine it with bug discussion data.
Perez-Rosero et al. (Empirical Software Engineering, 2025) make it aware of
work items instead of single commits. Any smell-fault correlation computed
on heuristic labels inherits their false positives and false negatives.
Examples include blaming refactorings, formatting changes or unrelated
lines.

Only one study re-tests the smell-fault claim with these criticisms in mind:
Ikama et al.'s differentiated replication (SCAM 2022, with Khomh as a
co-author). The direction of the relationship broadly held, but its
strength depends on how faults are attributed. No study reviewed here
combines manually validated smells with a developer-validated oracle of
bug-inducing commits. The more accurate labelling techniques have so far
been used to evaluate SZZ, not to re-test smell effects.

The field has also begun to separate cause from correlation. Nocera, Vegas,
Scanniello, Di Penta and Juristo (ICSE Companion, 2026) applied the
epidemiological cohort-study design to repository mining. They reused the
Khomh et al. data to test whether smells *cause* changes in change- and
fault-proneness. Their data and scripts are published on Figshare. Their
framing makes clear that even well-adjusted regression models have shown
only correlation. Confounders those models leave out, such as developer
activity and how central a class is to the system, could still produce the
link. The indexed abstract is truncated before the results, so which smells
keep a causal effect remains open here.

### Does removing a smell help?

The removal evidence leans towards "yes, somewhat", but it is thin and
observational. Palomba et al.'s large-scale study compared the same classes
before and after a smell disappeared. Fault-proneness fell noticeably once
the smell was gone. The fall in change-proneness was smaller and less
consistent. The study does not separate smells removed by deliberate
refactoring from smells that disappeared through rewrites, feature work or
code moved elsewhere. It also does not control for the size reduction that
usually comes with removal.

Refactoring rarely removes smells in any case. Bavota, De Lucia, Di Penta,
Oliveto and Palomba (Journal of Systems and Software, 2015) mined thousands
of refactoring operations from three Java systems. Most refactorings did not
target classes with smells or poor metric values. Of those that did, only
about 7% removed the smell. Halepmollası and Tosun (Journal of Software:
Evolution and Process, 2022) note that empirical evidence linking
refactoring to reduced technical debt is still limited. Shetty and Sharma
(ESEM 2025) map which refactoring types remove which implementation and
design smells. They do not test whether removal reduces faults afterwards.
Smell-to-fault effects are small to begin with. So refactoring aimed at
smells can be expected to bring at most small-to-moderate gains, and these
will depend on the smell. The gains are likely to be largest in large,
frequently changed classes.

### Which smells carry the strongest effect

Across these studies, a ranking with caveats emerges:

- **Message Chains** has the most consistent link to fault-proneness. It
  stands out in Khomh et al. and in Palomba et al., and Hall et al. found it
  among the smells with a significant if small effect.
- **Size- and complexity-centred smells** (Complex Class, Large Class or
  Blob, Long Method) are most often reported as harmful in the large-scale
  mining study. They are also the most widespread smells and the ones most
  confounded with size.
- **Classes carrying several co-occurring or interrelated smells**, and
  classes depending on antipatterns, show more risk than classes with a
  single smell. Higher smell intensity improves bug prediction.
- **God Class** has the strongest *raw* association and the weakest
  *size-adjusted* one. Per unit of size it is no more change- or
  fault-prone, and sometimes less so.
- **Feature Envy** has mixed and generally modest evidence. It showed no
  independent effect on effort in the controlled study, and it predicted
  system-level effort poorly.
- **Change-history smells** (Divergent Change, Shotgun Surgery) are partly
  circular as predictors of change-proneness, because they are detected
  from co-change.
- **Switch Statements** showed no effect on faults, and **Refused Bequest**
  was linked to slightly *less* maintenance effort.

Any ranking of which smells are most fault-prone, and by how much, depends on
the fault-labelling technique and on whether size is controlled. It should
be treated as provisional until the results are replicated with stronger
labelling and causal designs.

### Note on the evidence base

Many of the OpenAlex records behind this finding carry truncated or missing
abstracts. Some quantitative details come from the published papers the
records identify, not from the record text alone. These include the named
strongest smells, the direction of the size-normalised effects, the
before-and-after removal comparison and the roughly 7% share of
refactorings that removed a smell. Check them against the full texts before
quoting them as numbers.

## Sources

- [On the diffuseness and the impact on maintainability of code smells: a large scale empirical investigation](https://doi.org/10.1007/s10664-017-9535-z) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-017-9535-z
  - openalex_id: W2742512005
  - published: 2017-08-07
  - accessed: 2026-12-18
- [On the diffuseness and the impact on maintainability of code smells: a large scale empirical investigation](https://doi.org/10.1145/3180155.3182532) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3180155.3182532
  - openalex_id: W2886644922
  - published: 2018-05-27
  - accessed: 2026-12-18
- [An exploratory study of the impact of antipatterns on class change- and fault-proneness](https://doi.org/10.1007/s10664-011-9171-y) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-011-9171-y
  - openalex_id: W2100925270
  - published: 2011-08-06
  - accessed: 2026-12-18
- [Quantifying the Effect of Code Smells on Maintenance Effort](https://doi.org/10.1109/tse.2012.89) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2012.89
  - openalex_id: W2014418158
  - published: 2013-07-25
  - accessed: 2026-12-18
- [Are all code smells harmful? A study of God Classes and Brain Classes in the evolution of three open source systems](https://doi.org/10.1109/icsm.2010.5609564) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2010.5609564
  - openalex_id: W2068321882
  - published: 2010-09-01
  - accessed: 2026-12-18
- [Questioning software maintenance metrics: a comparative case study](https://doi.org/10.1145/2372251.2372269) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2372251.2372269
  - openalex_id: W2134058295
  - published: 2012-09-19
  - accessed: 2026-12-18
- [Revisiting the Impact of Anti-patterns on Fault-Proneness: A Differentiated Replication](https://doi.org/10.1109/scam55253.2022.00012) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam55253.2022.00012
  - openalex_id: W4315815576
  - published: 2022-10-01
  - accessed: 2026-12-18
- [Mining Version Histories for Detecting Code Smells](https://doi.org/10.1109/tse.2014.2372760) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2014.2372760
  - openalex_id: W2071983648
  - published: 2014-11-20
  - accessed: 2026-12-18
- [The confounding effect of class size on the validity of object-oriented metrics](https://doi.org/10.1109/32.935855) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.935855
  - openalex_id: W2160538621
  - published: 2001-07-01
  - accessed: 2026-12-18
- [Examining the Potentially Confounding Effect of Class Size on the Associations between Object-Oriented Metrics and Change-Proneness](https://doi.org/10.1109/tse.2009.32) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2009.32
  - openalex_id: W2122475259
  - published: 2009-05-27
  - accessed: 2026-12-18
- [An in-depth study of the potentially confounding effect of class size in fault prediction](https://doi.org/10.1145/2556777) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2556777
  - openalex_id: W1985797722
  - published: 2014-02-01
  - accessed: 2026-12-18
- [Some Code Smells Have a Significant but Small Effect on Faults](https://doi.org/10.1145/2629648) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2629648
  - openalex_id: W2060561050
  - published: 2014-09-05
  - accessed: 2026-12-18
- [Causal or Correlational? A Cohort Study on the Effects of Code Smells on Class Change- and Fault-Proneness](https://doi.org/10.1145/3744916.3787786) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3744916.3787786
  - openalex_id: W7212313659
  - published: 2026-04-12
  - accessed: 2026-12-18
- [Causal or Correlational? A Cohort Study on the Effects of Code Smells on Class Change- and Fault-Proneness – Artifact](https://doi.org/10.6084/m9.figshare.29561867) — tier-2 — Figshare
  - doi: 10.6084/m9.figshare.29561867
  - openalex_id: W7119494978
  - published: 2026-01-01
  - accessed: 2026-12-18
- [An experimental investigation on the innate relationship between quality and refactoring](https://doi.org/10.1016/j.jss.2015.05.024) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2015.05.024
  - openalex_id: W1524601730
  - published: 2015-05-21
  - accessed: 2026-12-18
- [Exploring the relationship between refactoring and code debt indicators](https://doi.org/10.1002/smr.2447) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.2447
  - openalex_id: W4214834810
  - published: 2022-03-03
  - accessed: 2026-12-18
- [Mapping Code Smells and Refactorings Accurately: Insights from an Empirical Study](https://doi.org/10.1109/esem64174.2025.00044) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1109/esem64174.2025.00044
  - openalex_id: W7123340585
  - published: 2025-10-02
  - accessed: 2026-12-18
- [Some SonarQube issues have a significant but small effect on faults and changes. A large-scale empirical study](https://doi.org/10.1016/j.jss.2020.110750) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2020.110750
  - openalex_id: W2970665562
  - published: 2020-07-23
  - accessed: 2026-12-18
- [Evaluating the impact of design pattern and anti-pattern dependencies on changes and faults](https://doi.org/10.1007/s10664-015-9361-0) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-015-9361-0
  - openalex_id: W2072143380
  - published: 2015-03-10
  - accessed: 2026-12-18
- [Toward a Smell-Aware Bug Prediction Model](https://doi.org/10.1109/tse.2017.2770122) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2017.2770122
  - openalex_id: W2593156329
  - published: 2017-11-06
  - accessed: 2026-12-18
- [Exploring the impact of inter-smell relations on software maintainability: An empirical study](https://doi.org/10.1109/icse.2013.6606614) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse.2013.6606614
  - openalex_id: W4241233223
  - published: 2013-05-01
  - accessed: 2026-12-18
- [Investigating code smell co-occurrences using association rule learning: A replicated study](https://doi.org/10.1109/maltesque.2017.7882010) — tier-1 — IEEE Workshop on Machine Learning Techniques for Software Quality Evaluation (MaLTeSQuE)
  - doi: 10.1109/maltesque.2017.7882010
  - openalex_id: W2598631485
  - published: 2017-02-21
  - accessed: 2026-12-18
- [On the Analysis of Co-Occurrence of Anti-Patterns and Clones](https://doi.org/10.1109/qrs.2017.38) — tier-1 — IEEE International Conference on Software Quality, Reliability and Security (QRS)
  - doi: 10.1109/qrs.2017.38
  - openalex_id: W2744840371
  - published: 2017-07-01
  - accessed: 2026-12-18
- [Analyzing the Impact of Inter-smell Relations on Software Maintainability: An Empirical Study with Software Product Lines](https://doi.org/10.1145/3330204.3330254) — tier-1 — Anais do Simpósio Brasileiro de Sistemas de Informação (SBSI)
  - doi: 10.1145/3330204.3330254
  - openalex_id: W2967242669
  - published: 2019-05-20
  - accessed: 2026-12-18
- [Evaluating SZZ Implementations Through a Developer-Informed Oracle](https://doi.org/10.1109/icse43902.2021.00049) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse43902.2021.00049
  - openalex_id: W3162494388
  - published: 2021-05-01
  - accessed: 2026-12-18
- [On Refining the SZZ Algorithm with Bug Discussion Data](https://doi.org/10.1007/s10664-024-10511-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-024-10511-2
  - openalex_id: W4400959040
  - published: 2024-07-24
  - accessed: 2026-12-18
- [WIA-SZZ: Work item aware SZZ](https://doi.org/10.1007/s10664-025-10616-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-025-10616-2
  - openalex_id: W4408069583
  - published: 2025-03-01
  - accessed: 2026-12-18
