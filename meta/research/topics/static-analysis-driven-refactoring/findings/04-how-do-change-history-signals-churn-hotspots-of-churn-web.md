---
type: "topic-research"
id: "04-how-do-change-history-signals-churn-hotspots-of-churn-web"
title: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
date: "2026-12-18T00:14:44+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
source_profile: "web"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:14:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?

## Question

How do change-history signals compare with static code metrics, both for
predicting where defects will occur and for deciding which code to refactor
first? The change-history signals are churn, hotspots (high churn combined
with high complexity or low code health) and change coupling (files that tend
to be committed together). Static code metrics include size, cyclomatic
complexity, object-oriented design metrics and structural coupling.

## Findings

### Summary

- **Defect prediction.** Change-history ("process") metrics have predicted
  defects better than static ("product") metrics for two decades of studies.
  On size-blind measures such as AUC or recall the gap is large. Once models
  are charged for the code a developer must inspect, the advantage shrinks a
  lot. It survives mainly in how quickly the first real defect appears and in
  what process metrics add on top of static ones.
- **Refactoring prioritisation.** The best-supported practice combines the two
  signals. Static metrics show where code is structurally poor, and change
  history shows where that poor structure is costly because developers keep
  working there. Change coupling finds a class of design problems, such as
  Divergent Change, Shotgun Surgery and modularity violations, that
  structural metrics barely detect.
- **Limits.** Raw churn is noisy and needs filtering. No controlled or
  quasi-experimental study shows that refactoring hotspots reduces later
  defects or effort more than refactoring files chosen by static metrics
  alone. Hotspot ranking is a well-motivated heuristic with strong
  correlational support, not a validated intervention.

### Defect prediction: why history usually wins

The studies point the same way across very different systems:

- **Graves et al. (IEEE TSE, 2000)** studied a large, long-lived telecom
  system. A module's number of past changes predicted its fault count better
  than its length did. The best model weighted large and recent changes most.
- **Nagappan and Ball (ICSE 2005)** used Windows Server 2003. Relative churn,
  meaning churn normalised by size and file count, separated fault-prone
  binaries with 89% accuracy. Absolute churn predicted defect density poorly,
  so normalisation is what makes churn work.
- **Moser, Pedrycz and Succi (ICSE 2008)** found change metrics more efficient
  than static code attributes for classifying Eclipse files, across several
  learners including cost-sensitive ones.
- **Hassan (ICSE 2009)** measured how scattered a file's changes are with
  Shannon entropy. On six open-source projects this "change entropy"
  predicted faults better than counts of prior modifications or prior faults.
- **Nagappan et al. (ISSRE 2010)** found that change bursts predicted
  defect-prone Windows Vista components with precision and recall above 90%.
  Code complexity reached 79.3% precision and 66.0% recall.
- **Rahman and Devanbu (ICSE 2013)** studied 85 releases of 12 projects and
  found code metrics generally less useful than process metrics. Their
  explanation is **stasis**. Code metrics barely change between releases, so
  models built on them keep flagging the same large, complex files, which
  tend to be larger and less defect-dense than the files where new defects
  appear.
- **Majumder, Mody and Menzies (arXiv 2020; EMSE 2022)** repeated the
  comparison on 722,471 commits from 700 GitHub projects. Median AUC was about
  95% for process-metric models against about 54% for product-metric models,
  and median recall was 98% against 44%. They also warn that
  metric-importance rankings from small studies did not hold at this scale.

Change history also helps predict security problems. Shin et al. (IEEE TSE,
2010) found, on Firefox and the RHEL kernel, that churn and developer-activity
metrics added information about vulnerable files beyond what complexity
alone gave.

### How much of the advantage survives once file size is controlled

Size-blind measures flatter process metrics. Effort-aware evaluation charges
each prediction for the code that must be inspected:

- **Small-scale studies found the advantage survives.** Kamei et al. (ICSM
  2010) re-tested common findings on three Eclipse projects with effort-aware
  models. "Process beats product" held. "Package-level beats file-level" did
  not. Arisholm, Briand and Johannessen (JSS 2010) used a cost-effectiveness
  measure on an industrial system. The choice of metric set mattered much
  more than the modelling technique. Process measures cost the most to
  collect, but adding them to structural measures significantly improved
  cost-effectiveness.
- **At scale, the main measure shows no gap.** On Popt20, the share of
  defects found after inspecting the first 20% of code by lines of code (LOC),
  Majumder et al. found "no significant difference across process, product,
  and process+product metrics". All learners fell into the same rank. The
  process advantage did survive on IFA, the number of false alarms before the
  first true defect, where many process-metric learners scored near zero.
- **Combining the two signals is most cost-effective.** Osman et al. (PROMISE
  2017) tested 60 configurations across five Java systems. A mix of
  source-code and change metrics was the most cost-effective set for every
  system. Change metrics alone were a good option. Static metrics alone were
  the weakest set, though still usable.
- **Effort-aware measures largely reward small size.** In just-in-time defect
  prediction, an unsupervised model that ranks changes smallest-first was
  reported to beat a supervised effort-aware model at 20% of LOC. Huang, Xia
  and Lo (ICSME 2017) showed that this ranking made developers inspect more
  than twice as many changes, with more context switches and early false
  alarms, and that it did not win on F1. Fu and Menzies (FSE 2017) found the
  unsupervised advantage disappears when results are examined project by
  project. Lavazza, Rotoloni and Morasca (2025) show that switching the effort
  driver from LOC to McCabe complexity can change effort-aware results,
  sometimes widely, and call these measures "size-aware, rather than
  effort-aware". A mapping of 152 studies (Çarka, Esposito and Falessi)
  found that most report a single effort-aware measure, some name measures
  inconsistently, and normalisation choices can move values by orders of
  magnitude.

Churn and complexity both correlate with size, so part of any metric family's
apparent power may simply be size. The process-versus-product comparison has
not been repeated with effort models other than LOC.

### Context dependence

- **Results generalise poorly.** D'Ambros, Lanza and Robbes (Empirical
  Software Engineering, 2012) built a public benchmark comparing change
  metrics, previous defects, object-oriented metrics, churn of code metrics
  and entropy measures. Some approaches did significantly better than others,
  but results did not generalise well across systems and learners. A
  secondary summary of the conference version reports simple process metrics
  as best overall. That claim was not checked against the full text.
- **Process maturity matters.** Change bursts worked on Windows Vista, which
  had a controlled change process. They were much less useful on Eclipse,
  where anyone can commit at any time.

### Change coupling compared with structural coupling

The two kinds of coupling measure different things and overlap only partly:

- **History finds dependencies that structure cannot see.** Across 79 Java
  projects, Ajienka and Capiluppi found "no strong evidence of a linear
  correlation" between the strength of logical (change) coupling and of
  structural coupling. Structurally coupled pairs usually co-change, but many
  co-changing pairs have no structural link. Oliva and Gerosa describe this
  as implicit connascence, for example two classes that must implement the
  same documented behaviour. D'Ambros, Lanza and Robbes (WCRE 2009) found
  change coupling associated with defects and complementary to structural
  coupling in prediction models.
- **History dominates for smells defined by how code changes.** HIST
  (Palomba et al., ASE 2013) compared history-based detectors with
  snapshot-based ones on eight Java systems:
  - Divergent Change, a sign of misplaced responsibilities: F-measure 76%
    against 10%, with no shared correct instances.
  - Shotgun Surgery, a sign of a missing abstraction: 100% against 0%.
  - Parallel Inheritance: 61% against 7%.
- **Structure still matters for smells defined by shape.** For Blob (god
  class), HIST scored 68% against 50% for DECOR. For Feature Envy it scored
  76% against 63% for JDeodorant. Overlap was small in both cases, so each
  approach finds instances the other misses. A god class that has never been
  modified cannot be found from history at all, and history-based detection
  needs enough commits before it can infer anything. The 2015 journal
  extension of HIST is reported to cover 20 projects, with developers
  confirming over 75% of its detections. That figure comes from the abstract
  only.
- **Disagreement between the two signals points to architectural flaws.**
  CLIO (Wong, Cai, Kim and Dalton, ICSE 2011) flags *modularity violations*:
  components that change together with no structural or design-rule link.
  In Hadoop and Eclipse JDT, hundreds of flagged violations were later
  recognised as design problems or refactored by developers. Mo et al. (IEEE
  TSE 2021, 19 projects) defined architecture anti-patterns from history and
  structure together. Files in more anti-patterns were more error-prone and
  change-prone. The history-informed patterns, Unstable Interface and
  Crossing, contributed "by far" the most.
- **History is weak at recovering modules.** Bavota et al. (ICSE 2013) asked
  64 participants and 12 original developers to rate how coupled pairs of
  classes were. Semantic (lexical) coupling matched their judgement best, and
  structural coupling also captured many links. Logical coupling
  reconstructed the original package structure very poorly: mean MoJoFM of
  0.03–0.05, against 0.42–0.59 for structural and 0.46–0.68 for semantic
  coupling.
- **Not every cross-module co-change cluster is a defect.** Silva, Valente
  and Maia studied 133 GitHub projects and found that 95% of 1,802 co-change
  clusters fit six patterns. Developers often described the "Octopus" and
  "Crosscutting" clusters as expected spread of hard-to-encapsulate concerns,
  not as problems to fix. A co-change cluster suggests a possible
  refactoring but does not justify one on its own.

History can also show that a refactoring failed. In Evolution Radar work on
ArgoUML, change coupling exposed a god class and later showed that its
duplicated code had moved into a new god class rather than being
restructured.

### Prioritising refactoring targets

- **Hotspots combine both signals.** Tornhill's hotspot method ranks code
  where low code health overlaps with high change frequency. He argues that
  "the interest component in technical debt can never ever be calculated from
  code alone". On this view, complex code that rarely changes is low-interest
  debt that can wait, and the ranking keeps the work list short enough to act
  on. Rahman and Devanbu's stasis result explains why a static-only ranking
  is a poor guide on its own: it keeps surfacing the same large files,
  including stable ones nobody needs to change.
- **Static quality signals carry real cost.** In Tornhill and Borg's "Code
  Red" study (39 proprietary codebases, 30,737 files), low-health files had
  about 15 times more defects. Their issues took on average 124% longer to
  resolve, and maximum cycle times were about 9 times longer. Khomh et al.
  (Empirical Software Engineering, 2012) found classes in antipatterns more
  change-prone and fault-prone, and size alone did not explain this. A
  follow-up model by Borg, Pruvost, Mones and Tornhill (2024) recommends
  preventing code smells in high-churn files and offers the model as a
  starting point for discussing the return on refactoring.

### Noise in churn and how to filter it

Raw churn rankings are very sensitive to non-semantic and automated change:

- **Bots and version bumps dominate raw hotspots.** Muzammil, Rehman, Kotti
  and Spinellis mined 91 GitHub repositories and found 15 recurring causes of
  line-level hotspots. Automated accounts made about 74% of hotspot edits: 23
  bot accounts wrote 15,283 of 20,690 commits. Pinned version bumps were 26%
  of hotspots, long-line changes 17% and formatting "ping-pong" 9%. A
  separate dataset of 461 bots, each with more than 1,000 commits, totals
  13.8 million commits. Its BIMAN detector identifies bots with an AUC of
  about 0.9.
- **Non-essential and tangled edits distort counts and coupling.** Kawrykow
  and Robillard (ICSE 2011) found that up to 15.5% of method updates were
  purely non-essential, such as edits caused by a rename. These distort
  co-change mining as well as churn. Herzig and Zeller (MSR 2013) found that
  up to 15% of bug-fix commits tangle unrelated changes, and estimated that
  at least 16.6% of source files are wrongly linked to bug reports.
  Tangled and merge commits create false change couplings, and incomplete
  commits hide real ones.
- **Renames split a file's history.** Up to about 39% of files in the systems
  Steidl, Hummel and Juergens studied had an unrecorded move or rename. Their
  origin analysis recovered such moves at about 97% precision and 92% recall.
  Following all branches rather than only first-parent history gives
  consistently different file histories, but improves defect prediction only
  modestly (Kovalenko, Palomba and Bacchelli, ASE 2018).

These sources support a layered filter:

1. Exclude or separately report bot commits, matched by name patterns or a
   classifier and checked by hand.
2. Exclude lockfiles, generated code, vendored code and build artefacts, as
   tools such as CodeScene allow.
3. Exclude bulk-import commits and known formatting-only revisions. Git's
   `--ignore-revs-file` and `blame.ignoreRevsFile` lists can feed a churn
   pipeline too.
4. Turn on rename and copy detection (`-M`, `-C`), or use origin analysis.
5. Hide expected co-changes, such as a test with its unit, so they do not
   crowd out unexpected coupling.

No study measures how much filtering changes the top of a hotspot ranking. A
practical safeguard is to compare hotspot lists before and after filtering on
the repository at hand.

### The missing causal link

No randomised, controlled or quasi-experimental study compares refactoring
hotspot-ranked files with refactoring static-metric-ranked files and measures
later defects or effort. The available evidence is weaker:

- **Observational field studies.** In Windows 7 history, Kim, Zimmermann and
  Nagappan found that modules refactored by a dedicated team showed
  significant reductions in inter-module dependencies and post-release
  defects. The most-refactored modules also grew more in size. Modules were
  chosen by team judgement, not by any ranking.
- **Single-system case studies.** A longitudinal study of architecture debt
  at BrightSquid analysed the debt, refactored, and measured afterwards.
  Secondary summaries report fewer dependencies, higher productivity and
  faster bug fixes. There was no control group.
- **Vendor-linked correlational work.** Code Red, the 2024 value model and an
  ICSME 2026 study of "technical debt friction" come from authors tied to
  CodeScene, a hotspot tool vendor. The friction study rests on practitioner
  walkthroughs and reports no defect or effort outcomes.
- **Quasi-experiments with a different outcome or contrast.** Hamdi and
  Ouni's difference-in-differences study of 300 Android apps found that
  refactoring often had no significant effect on CK quality metrics. Where it
  had an effect it usually improved them, though LCOM got worse. Ferreira et
  al. (2025 preprint; 12 projects, 27,450 refactorings) found refactored
  code less bug-prone overall, but code refactored several times was no
  better than code refactored once. Neither study separates targets by churn.

Hotspot evidence is also open to **regression to the mean**. Hotspots are, by
construction, files in an unusual burst of activity, so their later churn and
defect counts would be expected to fall even without refactoring. None of the
sources controls for this.

### Bottom line

- **For defect prediction**, history-based signals consistently beat static
  metrics on size-blind measures. These signals include normalised churn,
  change entropy, change bursts, and change coupling used alongside other
  metrics. Under effort-aware evaluation the edge narrows to finding a true
  defect early and adding value on top of static metrics. Static metrics
  alone are the weakest option.
- **For refactoring**, the defensible default is a ranking that combines
  static quality with filtered churn. Use change coupling to find
  responsibility and abstraction problems that structure cannot reveal. Use
  structural detection for code without history, and judge any ranking on
  more than one effort-aware measure.
- **What is missing** is evidence that acting on such a ranking causes better
  outcomes than acting on a static-only ranking.

## Sources

- [Predicting fault incidence using software change history](https://doi.org/10.1109/32.859533) — tier-1 — IEEE Transactions on Software Engineering
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Use of relative code churn measures to predict system defect density](https://doi.org/10.1145/1062455.1062514) — tier-1 — Proceedings of the 27th international conference on Software engineering - ICSE '05
  - publisher: ACM Press
- [A comparative analysis of the efficiency of change metrics and static code attributes for defect prediction](https://doi.org/10.1145/1368088.1368114) — tier-1 — Proceedings of the 30th international conference on Software engineering
  - doi: 10.1145/1368088.1368114
  - accessed: 2026-12-18
  - publisher: ACM
- [Predicting faults using the complexity of code changes](https://doi.org/10.1109/ICSE.2009.5070510) — tier-1 — 2009 IEEE 31st International Conference on Software Engineering
  - accessed: 2026-12-18
  - publisher: IEEE
- [Change bursts as defect predictors](https://doi.org/10.1109/ISSRE.2010.25) — tier-1 — 2010 IEEE 21st International Symposium on Software Reliability Engineering
  - accessed: 2026-12-18
  - publisher: IEEE
- [How, and why, process metrics are better](https://doi.org/10.1109/ICSE.2013.6606589) — tier-1 — 2013 35th International Conference on Software Engineering (ICSE)
  - accessed: 2026-12-18
  - publisher: IEEE
- [How, and Why, Process Metrics Are Better (ICSE 2013 programme abstract)](https://2013.icse-conferences.org/content/how-and-why-process-metrics-are-better.html) — tier-1 — 2013.icse-conferences.org
  - accessed: 2026-12-18
- [How, and Why, Process Metrics Are Better (review)](https://neverworkintheory.org/2013/07/07/how-and-why-process-metrics-are-better.html) — tier-2 — neverworkintheory.org
  - accessed: 2026-12-18
- [Revisiting Process versus Product Metrics: a Large Scale Analysis](https://arxiv.org/abs/2008.09569) — tier-2 — arxiv.org
  - doi: 10.1007/s10664-021-10068-4
  - published: 2020-08-21
  - accessed: 2026-12-18
- [Revisiting Process versus Product Metrics: a Large Scale Analysis (HTML rendering)](https://ar5iv.arxiv.org/html/2008.09569) — tier-2 — ar5iv.arxiv.org
- [Evaluating complexity, code churn, and developer activity metrics as indicators of software vulnerabilities](https://doi.org/10.1109/TSE.2010.81) — tier-1 — IEEE Transactions on Software Engineering
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Evaluating defect prediction approaches: a benchmark and an extensive comparison](https://doi.org/10.1007/s10664-011-9173-9) — tier-1 — Empirical Software Engineering
  - publisher: Springer Science and Business Media LLC
- [A systematic and comprehensive investigation of methods to build and evaluate fault prediction models](https://doi.org/10.1016/j.jss.2009.06.055) — tier-1 — Journal of Systems and Software
  - accessed: 2026-12-18
  - publisher: Elsevier BV
- [Revisiting common bug prediction findings using effort-aware models](https://doi.org/10.1109/ICSM.2010.5609530) — tier-1 — 2010 IEEE International Conference on Software Maintenance
  - accessed: 2026-12-18
  - publisher: IEEE
- [An Extensive Analysis of Efficient Bug Prediction Configurations](https://scg.unibe.ch/assets/archive/papers/Osma17f-EfficientBugPrediction.pdf) — tier-2 — scg.unibe.ch
- [Supervised vs Unsupervised Models: A Holistic Look at Effort-Aware Just-in-Time Defect Prediction](https://xin-xia.github.io/publication/icsme173.pdf) — tier-3 — xin-xia.github.io
- [Revisiting Unsupervised Learning for Defect Prediction](https://arxiv.org/abs/1703.00132) — tier-2 — arxiv.org
  - doi: 10.1145/3106237.3106257
  - published: 2017-03-01
  - accessed: 2026-12-18
- [Critical Considerations on Effort-aware Software Defect Prediction Metrics](https://arxiv.org/abs/2504.19181) — tier-2 — arxiv.org
  - published: 2025-04-27
  - accessed: 2026-12-18
- [On effort-aware metrics for defect prediction (ASE 2023 journal-first)](https://www.se.cs.uni-saarland.de/conferences/ASE/ase2023/details/ase-2023/ase-2023-journal-first-papers/18/On-effort-aware-metrics-for-defect-prediction.html) — tier-2 — se.cs.uni-saarland.de
  - accessed: 2026-12-18
- [On the relationship between change coupling and software defects](https://doi.org/10.1109/WCRE.2009.19) — tier-1 — 2009 16th Working Conference on Reverse Engineering
  - accessed: 2026-12-18
  - publisher: IEEE
- [Understanding the Interplay between the Logical and Structural Coupling of Software Classes (Ajienka, Capiluppi; JSS preprint)](https://bura.brunel.ac.uk/bitstream/2438/20225/1/FullText.pdf) — tier-2 — bura.brunel.ac.uk
- [Change Coupling Between Software Artifacts: Learning from Past Changes (Oliva, Gerosa; book chapter)](https://users.ime.usp.br/~gerosa/papers/changecoupling.pdf) — tier-2 — users.ime.usp.br
- [Detecting Bad Smells in Source Code using Change History Information (Palomba et al.; ASE 2013)](https://people.lu.usi.ch/bavotg/papers/ase2013.pdf) — tier-2 — people.lu.usi.ch
- [Detecting Software Modularity Violations (Wong, Cai, Kim, Dalton; ICSE 2011)](https://researchdiscovery.drexel.edu/esploro/outputs/conferenceProceeding/Detecting-Software-Modularity-Violations/991019170539404721) — tier-2 — researchdiscovery.drexel.edu
  - accessed: 2026-12-18
- [Architecture Anti-Patterns: Automatically Detectable Violations of Design Principles (Mo et al.; IEEE TSE 2021)](https://researchdiscovery.drexel.edu/esploro/outputs/journalArticle/Architecture-Anti-Patterns-Automatically-Detectable-Violations-of/991019167434804721) — tier-2 — researchdiscovery.drexel.edu
  - accessed: 2026-12-18
- [An Empirical Study on the Developers' Perception of Software Coupling (Bavota et al.; ICSE 2013)](https://people.lu.usi.ch/bavotg/papers/icse2013_Coupling.pdf) — tier-2 — people.lu.usi.ch
- [Co-Change Patterns: A Large Scale Empirical Study (Silva, Valente, Maia; JSS preprint)](https://homepages.dcc.ufmg.br/~mtov/pub/2019-jss.pdf) — tier-2 — homepages.dcc.ufmg.br
- [ModularityCheck: A Tool for Assessing Modularity using Co-Change Clusters](https://arxiv.org/pdf/1506.05754) — tier-2 — arxiv.org
- [The business impact of code quality](https://www.infoq.com/articles/business-impact-code-quality) — tier-2 — infoq.com
  - published: 2022-10-17
  - updated: 2022-10-17
  - accessed: 2026-12-18
- [Code Red: The Business Impact of Code Quality](https://arxiv.org/abs/2203.04374) — tier-2 — arxiv.org
  - published: 2022-03-08
  - accessed: 2026-12-18
- [An exploratory study of the impact of antipatterns on class change- and fault-proneness](https://doi.org/10.1007/s10664-011-9171-y) — tier-1 — Empirical Software Engineering
  - publisher: Springer Science and Business Media LLC
- [Increasing, not Diminishing: Investigating the Returns of Highly Maintainable Code](https://arxiv.org/abs/2401.13407) — tier-2 — arxiv.org
  - published: 2024-01-24
  - accessed: 2026-12-18
- [Source Code Hotspots: A Diagnostic Method for Quality Issues](https://arxiv.org/abs/2602.13170) — tier-2 — arxiv.org
  - doi: 10.1145/3793302.3793334
  - published: 2026-02-13
  - accessed: 2026-12-18
- [Detecting and Characterizing Bots that Commit Code](https://arxiv.org/abs/2003.03172) — tier-2 — arxiv.org
  - doi: 10.1145/3379597.3387478
  - published: 2020-03-02
  - accessed: 2026-12-18
- [Non-Essential Changes in Version Histories (ICSE 2011)](https://2011.icse-conferences.org/content/non-essential-changes-version-histories.html) — tier-1 — 2011.icse-conferences.org
  - accessed: 2026-12-18
- [The Impact of Tangled Code Changes (MSR 2013)](https://www.st.cs.uni-saarland.de/publications/details/herzig-msr-2013) — tier-2 — st.cs.uni-saarland.de
  - accessed: 2026-12-18
- [How we can learn from history (incremental origin analysis)](https://teamscale.com/en/news/blog/how-we-can-learn-from-history/) — tier-3 — teamscale.com
  - published: 2014-04-15
  - updated: 2025-02-03
  - accessed: 2026-12-18
- [Mining File Histories: Should We Consider Branches?](https://doi.org/10.1145/3238147.3238169) — tier-1 — Proceedings of the 33rd ACM/IEEE International Conference on Automated Software Engineering
  - publisher: ACM
- [git-blame documentation](https://git-scm.com/docs/git-blame) — tier-1 — git-scm.com
  - accessed: 2026-12-18
- [CodeScene Project Configuration](https://codescene.io/docs/configuration/project-config/index.html) — tier-1 — codescene.io
  - accessed: 2026-12-18
- [A Field Study of Refactoring Challenges and Benefits](https://www.microsoft.com/en-us/research/?p=163533) — tier-1 — microsoft.com (Microsoft Research; FSE 2012)
  - published: 2012-11-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [An Empirical Study of Refactoring Challenges and Benefits at Microsoft](https://www.microsoft.com/en-us/research/?p=167039) — tier-1 — microsoft.com (Microsoft Research; IEEE TSE 2014)
  - published: 2014-07-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [A Longitudinal Study of Identifying and Paying Down Architectural Debt](https://par.nsf.gov/biblio/10116992) — tier-1 — par.nsf.gov (NSF Public Access Repository; ICSE-SEIP 2019)
  - doi: 10.1109/icse-seip.2019.00026
  - published: 2019-05
  - accessed: 2026-12-18
- [Technical Debt Friction for Maintenance Prioritization: An Industrial Multi-Case Study](https://arxiv.org/abs/2607.01850) — tier-2 — arxiv.org
  - published: 2026-07-02
  - accessed: 2026-12-18
- [Impact of Refactoring on Quality Metrics in Android Applications](https://etsmtl.ca/en/news/impact-refactoring-quality-metrics-android-applications) — tier-2 — etsmtl.ca (ÉTS Montréal news)
  - published: 2021-11-24
  - updated: 2024-05-09
  - accessed: 2026-12-18
- [Assessing the Bug-Proneness of Refactored Code: A Longitudinal Multi-Project Study](https://arxiv.org/abs/2505.08005) — tier-2 — arxiv.org
  - published: 2025-05-12
  - accessed: 2026-12-18
