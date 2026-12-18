---
type: "topic-research"
id: "09-do-complexity-and-size-metrics-cyclomatic-complexity-openalex"
title: "Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains?

## Question

Do complexity and size metrics (cyclomatic complexity, cognitive complexity,
Halstead measures, lines of code) predict defects or maintenance effort beyond
what size alone explains?

## Findings

### Short answer

Only weakly and inconsistently. Lines of code (LOC) carry most of the
defect-predictive signal that cyclomatic complexity (CC) and Halstead measures
appear to carry. Many published validations of complexity metrics did not
control for size. Once size is controlled, what complexity adds is small,
varies from dataset to dataset, and sometimes disappears. In cross-project
prediction, models that use size alone are hard to beat. Process metrics, such
as change history and size-relative churn, usually outperform static complexity
metrics altogether. Cognitive complexity has some validation against
understandability, a proxy for maintenance effort, but none against defects
beyond size. No longitudinal study shows that reducing complexity through
refactoring lowers later defect rates or change effort. The literature
establishes association, largely mediated by size, and no causal effect.

No study in the record base reports a pooled, replicated effect size for
"complexity beyond LOC". None reports a consistent gain in a standard
performance measure, such as AUC or recall at fixed inspection effort, from
adding CC or Halstead terms to a model that already includes LOC. The
conclusions below are therefore built from association studies, size-only
baselines and head-to-head comparisons, not from a direct incremental test.

### Size confounds complexity–defect associations

El Emam, Benlarbi, Goel and Rai (IEEE TSE, 2001) set the methodological
template. They showed that earlier validations of object-oriented metrics had
not allowed for class size, demonstrated "a strong size confounding effect",
and questioned those earlier results. After size was controlled, many apparent
metric–fault associations weakened or vanished. Their metrics were
object-oriented design metrics rather than CC or Halstead, but the principle
carries over: a metric earns its place only through its association with
faults *after* size has been entered.

Zhou, Xu, Leung and Chen (ACM TOSEM, 2014) revisited the question for fault
prediction. They measured how far class size distorts metric–fault
associations, compared ways of removing the effect, and tested how removal
changes the performance of prediction models. They confirmed that size
confounds many associations, but found the extent depends on the dataset. They
treated removal as a modelling step whose cost to prediction has to be
measured, not assumed to be zero. Zhou, Leung and Xu (IEEE TSE, 2009) extended
the analysis to change-proneness using three size measures, two of them
available at design time. This shows that the apparent size confound also
depends on which size measure is chosen.

How to control for size is itself disputed. Evanco's published comment on El
Emam et al. (IEEE TSE, 2003) argued that size does not causally precede many
of these metrics, so it does not meet the definition of a confounder, and that
entering it as a covariate can misspecify the model. Whether "incremental power
over LOC" is the right test therefore depends partly on whether LOC is treated
as a confounder or as a competing measure of the same construct. The method of
adjustment (covariate, ratio or residual) can also change the apparent answer.
Gil and Lalouche (Empirical Software Engineering, 2017) are usually read as
showing that much of the apparent validity of code metrics comes from their
correlation with size, and that little predictive association remains once
metrics are normalised for size. OpenAlex holds no abstract for that paper,
so this reading rests on its title and venue.

Fenton and Neil (IEEE TSE, 1999) offer a broader critique. Most defect
prediction models rely on size and complexity metrics, and such models are
statistically and conceptually fragile. Defect counts are driven by factors
such as testing effort, process and usage, which static size and complexity
cannot capture.

### How redundant CC and Halstead are with LOC

The weak increment follows mostly from how closely complexity tracks size, and
that closeness depends on context and granularity.

- **Near-redundant at coarse grain.** Jay et al. (Journal of Software
  Engineering and Applications, 2009) ran a large regression study and found
  the CC–LOC relationship so linear and stable that CC "can be said to have
  absolutely no explanatory power of its own".
- **Less redundant at method grain.** Landman, Serebrenik and Vinju (ICSME,
  2014) studied 17.8 million Java methods in 13,000 projects. They found the
  method-level linear correlation between CC and source lines "only
  moderate", which they attribute to high variance. A journal extension by
  Landman, Serebrenik, Bouwers and Vinju (Journal of Software: Evolution and
  Process) surveyed published correlation results and measured 17.6 million
  Java methods and 6.3 million C functions, reaching the same conclusion. This
  challenges the redundancy claim, but it concerns correlation, not
  incremental defect prediction.
- **Context-dependent.** Afriyie and Labiche (QRS, 2021) found that the
  correlations between CC, LOC and Halstead Effort differ between production
  code and test code across 40 open-source and five industrial systems.

Halstead measures show the same pattern. An early exchange in IEEE Software
(Coulter, 1990) records the defence that Halstead's effort metric E flags
error-prone software largely because it correlates highly with LOC and CC. On
that account, its predictive value is itself mostly a size effect. Revilla
(ISSRE, 2007) related LOC, comments, Halstead Volume and CC to failure
probability and defect counts across thousands of independent small C/C++
programs written to the same specifications. Because functionality is held
constant, that design separates the metrics from problem size. A 2026
analysis of five NASA-PROMISE datasets (Vinh University Journal of Science)
reports weak linear but consistent positive monotonic associations between
defect density and LOC, CC, Halstead Volume, Halstead Difficulty and Essential
Complexity. LOC shows the strongest association. Neither study reports a
size-adjusted increment for complexity.

### Granularity changes both the association and the confound

No study in the record base fits the same size-controlled model at method,
file and class level and compares the results. The separate lines of evidence
suggest the following.

- **Class and file level.** The size confound is strongest and best
  documented here. Complexity metrics are highly correlated with size, and
  their fault associations shrink substantially, sometimes to nothing, once
  size is controlled. This is the most robust result in the literature found.
- **Method level.** Complexity and size overlap less, so a size-independent
  contribution is more plausible. Giger, D'Ambros, Pinzger and Gall (ESEM,
  2012) argued for method-level prediction because file-level models tend to
  rank large files as most bug-prone, which is itself a symptom of size. Hata,
  Mizuno and Kikuno (ICSE, 2012) reported that fine-grained, method-level
  history models perform well once quality-assurance effort is accounted for.
  But Pascarella, Palomba and Bacchelli (SANER, 2018) replicated method-level
  prediction under a more realistic evaluation and questioned whether the
  earlier promising results hold. Data is also scarce. Shippey, Hall, Counsell
  and Bowes (ESEM, 2016) note that most defect datasets are class-level, and
  found only 23 of about 50,000 candidate systems suitable for method-level
  fault data.
- **Aggregation.** Posnett, Filkov and Devanbu (ASE, 2011) brought the
  problem of ecological inference into empirical software engineering. An
  association measured on aggregated units such as files or packages need not
  hold for the units inside them, and the reverse is also true. Summing method
  metrics into file or class totals pushes complexity towards size, which
  makes the two harder to separate statistically. A size-adjusted result at
  one level should not be carried over to another.

So whatever complexity adds beyond LOC is more likely to appear in
method-level models than in file- or class-level ones. However, the evidence
does not support statements of the form "complexity adds X beyond size at
method level but Y at class level".

### Cross-project prediction: size alone is a strong baseline

Zhou et al. (ACM TOSEM, 2018) give the most direct cross-project evidence.
They observe that most published cross-project defect prediction models were
never compared against simple module-size models, and they run that
comparison. Their usual reading is that simple size-based models perform as
well as, or better than, many complex models built from the full static-metric
set, CC and Halstead included. If a size-only model matches multi-metric
models on new target projects, then the CC and Halstead terms add little
transferable power.

Menzies, Greenwald and Frank (IEEE TSE) found the same on the NASA MDP
datasets. They called the "McCabe versus Halstead versus lines of code"
debate "irrelevant", because *how* attributes are used (learner and
preprocessing) matters more than *which* attributes are used. The best
attribute subset varied between datasets, which is the instability expected if
CC and Halstead mostly carry a noisy copy of the size signal.

### Process metrics usually dominate static complexity

When change-history metrics are compared with static code metrics, process
metrics usually win, and adding complexity to a process-based model typically
adds little.

- Graves, Karr, Marron and Siy (IEEE TSE, 2000) used change data from a large,
  long-lived telecom system. Models built on past change activity, such as the
  number and age of past changes, predicted fault locations better than
  product measures. Once change history was in the model, size and complexity
  added little.
- Moser, Pedrycz and Succi (ICSE, 2008) found that change metrics beat static
  code attributes, size and complexity included, for classifying Eclipse
  files. Combining the two families gained little over change metrics alone.
- Rahman and Devanbu (ICSE, 2013) found the same across 85 releases of 12
  open-source projects. Their explanation matters here. Code metrics are
  stable from release to release, so models built on them keep flagging the
  same large, complex files, which are not necessarily where new defects
  land. Because code metrics correlate strongly with size, much of their
  signal is size.
- D'Ambros, Lanza and Robbes (Empirical Software Engineering, 2012) built a
  public benchmark. Process-based approaches performed best, but the margins
  were sometimes small and varied by system and evaluation measure.

Size enters these comparisons implicitly, seldom as an explicit mandatory
covariate. Where it is handled explicitly, the conclusion holds or
strengthens. Nagappan and Ball (ICSE, 2005) showed that absolute churn predicts
defect density poorly, while relative churn, normalised by component size and
time span, predicts it well. Raw churn largely restates size, so any "process
beats static" claim must say whether churn was normalised. Arisholm, Briand and
Johannessen (Journal of Systems and Software, 2010) studied an industrial Java
system. Under conventional accuracy measures the metric families looked alike.
Under a cost-effectiveness measure, which charges a model for the lines it asks
developers to inspect, process measures pulled clearly ahead and structural
code measures alone did poorly. Size-blind evaluation rewards models that
simply rank big files first, and static size and complexity metrics fall into
that trap most easily. Some details of these studies come from their
well-known full texts rather than their record abstracts, and effect sizes are
not quoted.

Process metrics need version history and say nothing about code that has not
yet changed. Static complexity may therefore still be useful for new code, or
as a target for refactoring rather than for prediction.

### Maintenance effort and understandability

For maintenance effort, the most studied proxy is how well developers
understand code. Scalabrino et al. (ASE, 2017) tested many existing metrics,
complexity and size among them, against developers' measured understanding of
code snippets. No single metric captured understandability well, and
combinations did only modestly better.

Muñoz Barón, Wyrich and Wagner (ESEM, 2020) validated SonarSource's Cognitive
Complexity through a systematic literature search and meta-analysis of
existing comprehension datasets. It correlated with comprehension time and
subjective difficulty ratings, but the evidence on comprehension correctness
was mixed. The study did not partial out size, so whether cognitive complexity
predicts understandability beyond LOC remains open. Dissem et al. (ICPC, 2023)
reported that asymptotic path complexity correlates with comprehension-effort
indicators, including fMRI brain activation. This suggests path-oriented
measures may capture something beyond size, but the experimental setting was
small.

### Does reducing complexity through refactoring pay off?

No study in the record base isolates *complexity reduction* as the treatment
and measures later defects or change effort as the outcome. No record studies
cognitive complexity this way at all. The nearest evidence treats
*refactoring* as the intervention, with complexity at most one of several
quality indicators, and it does not support a confident yes.

- **Refactoring does not reliably improve quality indicators.** Bavota and
  colleagues (Journal of Systems and Software, 2015) examined in version
  histories whether refactorings land on low-quality code and improve its
  quality indicators. Alshayeb (Information and Software Technology, 2009) is
  commonly cited as finding no consistent improvement in adaptability,
  maintainability or testability after refactoring. OpenAlex holds no
  abstract for either record, so these characterisations rest on titles and
  venues and should be checked against the full texts.
- **Refactoring can introduce defects.** Bavota et al. (SCAM, 2012) measured
  how far refactorings induce faults in Apache Ant, Xerces and ArgoUML. Any
  defect reduction from lower complexity has to outweigh this short-term risk.
- **Refactoring may not reduce bug-proneness.** Ferreira's longitudinal
  multi-project dissertation (PUC-Rio, 2018) concludes that "applying
  refactorings might not suffice to reduce the bug-proneness" of degraded
  program elements. It concerns refactoring of smelly code, not complexity
  reduction specifically.
- **Industrial benefits are perceived rather than isolated.** Kim, Zimmermann
  and Nagappan (IEEE TSE, 2014) combined a survey, interviews and
  version-history analysis at Microsoft. They note that refactoring is
  "widely believed" to improve quality but that "few empirical studies
  quantitatively assess refactoring benefits". In their analysis, complexity
  is one outcome among several, not the controlled variable.
- **Change activity confounds before-and-after comparisons.** Palomba et al.
  (ICPC, 2017) found that refactoring is mainly a consequence of requirement
  changes rather than of quality signals. Refactored code is code under active
  change, which is itself associated with defects, so a naive before-and-after
  comparison confounds the refactoring with that change activity.

On this evidence, the claim that lowering cyclomatic or cognitive complexity
through refactoring reduces defects or effort is unproven rather than
refuted.

### Implications for static-analysis-driven refactoring

- Treat complexity thresholds in static analysers as readability heuristics,
  not as defect predictors validated independently of size.
- With LOC already in a model, expect CC or Halstead terms to give small gains
  that do not transfer across projects. Any gain is more plausible at method
  level than at file or class level.
- Evaluate predictors with effort-aware measures that charge for inspected
  lines. Otherwise size masquerades as complexity.
- Where version history exists, process metrics such as prior changes and
  relative churn are stronger defect predictors than static complexity.
- Any claim that lowering CC or cognitive complexity reduces defects needs
  evidence that controls for LOC and for surrounding change activity. That
  evidence does not yet exist.
- Two studies are missing. The first is a pre-registered, multi-project
  replication that reports the performance increment (ΔAUC or effort-aware
  recall, with a confidence interval) from adding complexity to a LOC-only
  baseline. The second is a longitudinal study that treats complexity
  reduction itself as the intervention.

## Sources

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
- [On the correlation between size and metric validity](https://doi.org/10.1007/s10664-017-9513-5) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-017-9513-5
  - openalex_id: W2624900765
  - published: 2017-06-17
  - accessed: 2026-12-18
- [A critique of software defect prediction models](https://doi.org/10.1109/32.815326) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.815326
  - openalex_id: W2101728371
  - published: 1999-01-01
  - accessed: 2026-12-18
- [Cyclomatic Complexity and Lines of Code: Empirical Evidence of a Stable Linear Relationship](https://doi.org/10.4236/jsea.2009.23020) — tier-1 — Journal of Software Engineering and Applications
  - doi: 10.4236/jsea.2009.23020
  - openalex_id: W2117321536
  - published: 2009-01-01
  - accessed: 2026-12-18
- [Empirical Analysis of the Relationship between CC and SLOC in a Large Corpus of Java Methods](https://doi.org/10.1109/icsme.2014.44) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2014.44
  - openalex_id: W2123475055
  - published: 2014-09-01
  - accessed: 2026-12-18
- [Empirical analysis of the relationship between CC and SLOC in a large corpus of Java methods and C functions](https://doi.org/10.1002/smr.1760) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.1760
  - openalex_id: W2296620627
  - published: 2015-12-09
  - accessed: 2026-12-18
- [Predictors of Software Metric Correlation: A Non-parametric Analysis](https://doi.org/10.1109/qrs54544.2021.00063) — tier-1 — IEEE International Conference on Software Quality, Reliability and Security (QRS)
  - doi: 10.1109/qrs54544.2021.00063
  - openalex_id: W4225807728
  - published: 2021-12-01
  - accessed: 2026-12-18
- [Comments, with reply, on 'Predicting source-code complexity at the design state' by S. Henry and C. Selig](https://doi.org/10.1109/52.57885) — tier-1 — IEEE Software
  - doi: 10.1109/52.57885
  - openalex_id: W2034524128
  - published: 1990-09-01
  - accessed: 2026-12-18
- [Correlations between Internal Software Metrics and Software Dependability in a Large Population of Small C/C++ Programs](https://doi.org/10.1109/issre.2007.12) — tier-1 — Proceedings - International Symposium on Software Reliability Engineering
  - doi: 10.1109/issre.2007.12
  - openalex_id: W2110715265
  - published: 2007-11-01
  - accessed: 2026-12-18
- [AN EMPIRICAL ANALYSIS OF CODE COMPLEXITY AND ITS IMPACT ON SOFTWARE DEFECT DENSITY](https://doi.org/10.56824/vujs.2026a046a) — tier-1 — Vinh University Journal of Science
  - doi: 10.56824/vujs.2026a046a
  - openalex_id: W7213865494
  - published: 2026-06-20
  - accessed: 2026-12-18
- [Method-level bug prediction](https://doi.org/10.1145/2372251.2372285) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2372251.2372285
  - openalex_id: W2100310618
  - published: 2012-09-19
  - accessed: 2026-12-18
- [Bug prediction based on fine-grained module histories](https://doi.org/10.1109/icse.2012.6227193) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2012.6227193
  - openalex_id: W3149100806
  - published: 2012-06-01
  - accessed: 2026-12-18
- [Re-evaluating method-level bug prediction](https://doi.org/10.1109/saner.2018.8330264) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2018.8330264
  - openalex_id: W2795501259
  - published: 2018-03-01
  - accessed: 2026-12-18
- [So You Need More Method Level Datasets for Your Software Defect Prediction?](https://doi.org/10.1145/2961111.2962620) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2961111.2962620
  - openalex_id: W2523229043
  - published: 2016-09-08
  - accessed: 2026-12-18
- [Ecological inference in empirical software engineering](https://doi.org/10.1109/ase.2011.6100074) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase.2011.6100074
  - openalex_id: W2030857403
  - published: 2011-11-01
  - accessed: 2026-12-18
- [How Far We Have Progressed in the Journey? An Examination of Cross-Project Defect Prediction](https://doi.org/10.1145/3183339) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/3183339
  - openalex_id: W2802138742
  - published: 2018-01-31
  - accessed: 2026-12-18
- [Data Mining Static Code Attributes to Learn Defect Predictors](https://doi.org/10.1109/tse.2007.256941) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2007.256941
  - openalex_id: W3141989311
  - published: 2006-12-13
  - accessed: 2026-12-18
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
- [How, and why, process metrics are better](https://doi.org/10.1109/icse.2013.6606589) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse.2013.6606589
  - openalex_id: W4206600618
  - published: 2013-05-01
  - accessed: 2026-12-18
- [Evaluating defect prediction approaches: a benchmark and an extensive comparison](https://doi.org/10.1007/s10664-011-9173-9) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-011-9173-9
  - openalex_id: W2146338950
  - published: 2011-08-17
  - accessed: 2026-12-18
- [A systematic and comprehensive investigation of methods to build and evaluate fault prediction models](https://doi.org/10.1016/j.jss.2009.06.055) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2009.06.055
  - openalex_id: W1975040830
  - published: 2009-07-12
  - accessed: 2026-12-18
- [Automatically assessing code understandability: How far are we?](https://doi.org/10.1109/ase.2017.8115654) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase.2017.8115654
  - openalex_id: W2749460454
  - published: 2017-10-01
  - accessed: 2026-12-18
- [An Empirical Validation of Cognitive Complexity as a Measure of Source Code Understandability](https://doi.org/10.1145/3382494.3410636) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/3382494.3410636
  - openalex_id: W3044934120
  - published: 2020-10-05
  - accessed: 2026-12-18
- [Path Complexity Correlates with Source Code Comprehension Effort Indicators](https://doi.org/10.1109/icpc58990.2023.00041) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc58990.2023.00041
  - openalex_id: W4384158942
  - published: 2023-05-01
  - accessed: 2026-12-18
- [An experimental investigation on the innate relationship between quality and refactoring](https://doi.org/10.1016/j.jss.2015.05.024) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2015.05.024
  - openalex_id: W1524601730
  - published: 2015-05-21
  - accessed: 2026-12-18
- [Empirical investigation of refactoring effect on software quality](https://doi.org/10.1016/j.infsof.2009.04.002) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2009.04.002
  - openalex_id: W2024527596
  - published: 2009-04-20
  - accessed: 2026-12-18
- [When Does a Refactoring Induce Bugs? An Empirical Study](https://doi.org/10.1109/scam.2012.20) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam.2012.20
  - openalex_id: W2000679946
  - published: 2012-09-01
  - accessed: 2026-12-18
- [ASSESSING THE BUG-PRONENESS OF REFACTORED CODE: LONGITUDINAL MULTI-PROJECT STUDIES](https://doi.org/10.17771/pucrio.acad.35428) — tier-3 — PUC-Rio (dissertation)
  - doi: 10.17771/pucrio.acad.35428
  - openalex_id: W4230429384
  - published: 2018-07-16
  - accessed: 2026-12-18
- [An Empirical Study of RefactoringChallenges and Benefits at Microsoft](https://doi.org/10.1109/tse.2014.2318734) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2014.2318734
  - openalex_id: W2159725273
  - published: 2014-04-18
  - accessed: 2026-12-18
- [An Exploratory Study on the Relationship between Changes and Refactoring](https://doi.org/10.1109/icpc.2017.38) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2017.38
  - openalex_id: W2725758135
  - published: 2017-05-01
  - accessed: 2026-12-18
