---
type: "topic-research"
id: "04-how-do-change-history-signals-churn-hotspots-of-churn-arxiv"
title: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets?

## Question

How do change-history signals (churn, hotspots of churn combined with
complexity, change coupling) compare with static code metrics for predicting
defects and prioritising refactoring targets?

## Findings

### Short answer

For defect prediction, the arXiv literature consistently reports that
change-history ("process") metrics, such as churn, change entropy and
co-change, are stronger and more portable than static code ("product")
metrics. The best-performing models still combine both families. For
refactoring prioritisation, the two families answer different questions.
Static metrics measure how hard a piece of code is to work with. Change
history measures how often that difficulty costs effort. The literature
therefore favours intersecting them and prioritising low-health code that
changes often. That recommendation rests on cost models, regression studies
and practitioner tooling, not on controlled trials. Several claims a
practitioner might expect to find are not supported by the arXiv records
reviewed: that churn-weighting beats severity-only ranking, that change
coupling has an effect independent of churn and size, that process models
are more stable over time than product models, and that churn's advantage
survives size controls. Each of these is set out below.

### Defect prediction: process metrics lead, combined models win

The defect-prediction literature treats process metrics and product metrics
as the two main families of predictor, with developer or ownership metrics
as a third. Recent work states as an established result that process
metrics outperform product metrics. They are valued because they are
language-independent and cheap to collect from version control. Hassan's
change entropy, which measures how widely changes scatter across files, is
described as widely used and highly effective at file level (Hrishikesh et
al., 2025). Large mined datasets for continuous defect prediction are built
around process metrics because earlier research found them useful (Madeyski
and Kawalerowicz, 2017). In the arXiv records reviewed, this advantage is
restated as background rather than re-derived. Its foundational evidence
appears to sit outside arXiv.

No source treats the choice as either-or, and strong recent models mix the
families. A cross-project study of post-release ("residual") faults in
Python used 83 product, process, statistical and Python-specific metrics.
Supervised metric-based ensembles (RandomForest, XGBoost, CatBoost)
separated residual from non-residual faults, while LLMs and unsupervised
models did not (De Rosa and Liguori, 2026). Other studies add
static-analysis signals to a base metric set:

- code-smell metrics from a static analyser, in an industrial project
  (Hryszko et al., 2017);
- source-code similarity metrics (Okutan, 2018);
- programming-language "knowledge units", alongside product, process and
  ownership metrics (Ahasanuzzaman et al., 2024);
- class-dependency embeddings in place of static code metrics, in
  cross-version prediction (Cohen et al., 2022).

One line of work argues that both conventional families miss how modules
evolve. It proposes metrics that link a module's measurements from one
version to the next (Liu et al., 2017). An older industrial study compares
product metrics such as size and complexity with early inspection data. It
suggests that historical quality signals can complement static measures
when deciding where to focus quality assurance (Elberzhager et al., 2013).

### How much of churn's advantage is real

The records reviewed do not measure how much of churn's advantage comes
from file size or developer activity rather than from churn itself. No
retrieved record reports a size-controlled or activity-controlled
comparison. Any specific figure, such as the claim that churn's advantage
largely vanishes once lines of code are controlled for, is **unsupported**
by these sources.

The records do show that churn's measured value is tied up with how
datasets are built. Herbold, Trautsch, Trautsch and Ledel examine how
defect-prediction data is collected. They analyse the defect labels the SZZ
algorithm produces and the effect of commonly used features on results.
They note that most defect-prediction datasets provide only static code
metrics, while research indicates that other features, such as
change-history features, also matter. SZZ labels are themselves derived
from change history. Labelling noise and feature choice are therefore
confounds that need separating, alongside size and activity, when churn is
compared with static metrics. The retrieved abstract gives no magnitudes.
The common practice of mixing feature families, as in the residual-fault
study above, also makes it hard to credit any advantage to churn alone.

### Change coupling: a distinct signal, not shown to be independent

Co-change patterns, meaning files that repeatedly change together, are
reported as a useful indicator of software quality. Co-Change Graph Entropy
models co-changes as a graph to quantify how scattered a file's co-changes
are. On eight Apache projects it correlates significantly with defects, and
its authors propose it as a process metric that complements change entropy
(Hrishikesh et al., 2025). The abstract does not say whether the
association survives adjustment for churn or size. Nor does it say how much
the metric adds over change entropy.

Related work argues that file-level process metrics "often overlook commit
size, the number of files changed per commit, despite its strong
association with software quality". It recasts process metrics as
commit-size-aware vectors and combines them with centrality measures on a
hyper co-change graph (Kumar, Hrishikesh and Agarwal, 2026). Commit size is
what creates co-change links in the first place, so co-change effects and
change-volume effects are entangled. The abstract reports no controlled
separation of the two. That change coupling predicts defects independently
of churn and size is **unsupported** by these sources: they neither confirm
nor refute it. The literature positions co-change as a complementary
process signal used alongside churn-style metrics.

### Stability over time and across projects

The records do not directly compare how stable process-metric models and
product-metric models are over time or across projects. A claim that
either family is more stable is **unsupported**. What the records do show
is that concept drift is a first-order problem for change-history models,
especially just-in-time defect prediction built on commit-level features:

- Chitsazian, Sedighian Kashi and Nikanjam say drift arises from changes in
  the development process, in software complexity or in user behaviour,
  and that it can undermine model stability over time. They add that class
  imbalance makes drift detection less accurate when the data is
  rebalanced, and they propose detecting drift through instance
  interpretation.
- Zhao and Chen argue that earlier incremental models addressed only one
  source of drift, the evolving class imbalance, and that class balancing
  can itself distort changeset data. Their framework, CPI-JIT, uses
  incremental learning to handle several sources of drift.
- Monteiro, Cabral and Oliveira's CodeFlowLM continually fine-tunes
  pretrained code language models to cope with drift, class imbalance and
  verification latency (the delay before a commit's defect label is known),
  without retraining from scratch. It is evaluated within and between
  projects against the incremental baseline BORB, with gains of up to 68%
  in G-Mean reported. Cross-project transfer is treated as a separate,
  harder setting. The abstract does not quantify a stability gap against
  static-metric models.

The practical implication is narrow. A churn-based or other change-history
ranking of refactoring targets will need periodic revalidation or
incremental updating. Because of label latency, the most recent history is
the least reliable. Whether static rankings hold up better over the same
period is not answered.

### Refactoring prioritisation: static quality times change frequency

Static severity alone is a weak guide to where faults arise. Lenarduzzi,
Saarimäki and Taibi studied 33 Apache Java projects (726 commits, 27K
faults, 12M changes) against 173 violated SonarQube rules. They considered
the type and severity of technical-debt items, and their impact on
change-proneness and fault-proneness. Some SonarQube issues have a
statistically significant but small effect on faults and changes. A
companion study arose because companies were not confident that
SonarQube's rules were actually fault-prone, and it set out to find out
which ones were (Lenarduzzi, Lomio, Huttunen and Taibi). Together these
results suggest that ranking by a tool's own rule severity does not reliably
point refactoring effort at the places where faults arise.

The arXiv work closest to "hotspot" prioritisation comes from the CodeScene
authors. Code Red studies 39 proprietary production codebases. It asks how
code quality, measured by a static code-health score, affects reported
defects and development time, with the stated aim of making code quality a
business concern (Tornhill and Borg, 2022). A follow-up combines two public
datasets and fits regressions of defect count and implementation time on
code quality. From these it builds a value-creation model. The associations
vary across quality intervals, and the returns from highly maintainable
code increase rather than diminish (Borg, Pruvost, Mones and Tornhill,
2024). These effects are measured per unit of development work, so the
payoff of improving a file grows with how much work the file receives. That
is the reasoning behind weighting static findings by change frequency: a
static metric shows how bad a file is, and change frequency shows how often
that badness costs anything.

No record reviewed contains a controlled comparison that ranks the same
static findings by severity alone and by severity weighted by change
frequency, then measures the defects or effort avoided after refactoring.
That churn-weighting improves the payoff over severity alone is therefore
**unsupported** as a measured result. The records support only the
direction it points in.

Industry practice already combines the signals but finds them incomplete.
An industrial multi-case study by Tverdal et al., with Martini, Borg and
Tornhill, calls code health, hotspots (complexity combined with change
frequency) and coupling valuable prioritisation signals. It also finds that
they "do not always capture the experienced burden of change". The authors
propose *technical debt friction*, the experienced cost of changing code,
as a concept for prioritisation. Even change-weighted static rankings may
therefore miss part of the effort cost that practitioners experience.

### Open questions

The sources leave four questions open:

- a head-to-head test of churn-times-complexity hotspots against
  static-only rankings as a guide to refactoring;
- a controlled estimate of what change coupling adds beyond churn, size and
  commit size;
- a direct comparison of how process-metric and product-metric models hold
  up under drift and cross-project transfer;
- a size-normalised or activity-controlled measure of churn's advantage
  over static metrics.

## Sources

- [Co-Change Graph Entropy: A New Process Metric for Defect Prediction](https://arxiv.org/abs/2504.18511) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2504.18511v1
  - published: 2025-04-25
  - updated: 2025-04-25
  - accessed: 2026-12-18
- [Continuous Defect Prediction: The Idea and a Related Dataset](https://arxiv.org/abs/1703.04142) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/msr.2017.46
  - arxiv_id: 1703.04142v2
  - published: 2017-03-12
  - updated: 2017-06-22
  - accessed: 2026-12-18
- [Will It Break in Production? Metric-Driven Prediction of Residual Defects in Python Systems](https://arxiv.org/abs/2604.26667) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2604.26667v1
  - published: 2026-04-29
  - updated: 2026-04-29
  - accessed: 2026-12-18
- [Defect prediction with bad smells in code](https://arxiv.org/abs/1703.06300) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1703.06300v1
  - published: 2017-03-18
  - updated: 2017-03-18
  - accessed: 2026-12-18
- [Use of Source Code Similarity Metrics in Software Defect Prediction](https://arxiv.org/abs/1808.10033) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1808.10033v1
  - published: 2018-08-29
  - updated: 2018-08-29
  - accessed: 2026-12-18
- [Predicting post-release defects with knowledge units (KUs) of programming languages: an empirical study](https://arxiv.org/abs/2412.02907) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2412.02907v2
  - published: 2024-12-03
  - updated: 2025-03-03
  - accessed: 2026-12-18
- [Cross Version Defect Prediction with Class Dependency Embeddings](https://arxiv.org/abs/2212.14404) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2212.14404v1
  - published: 2022-12-29
  - updated: 2022-12-29
  - accessed: 2026-12-18
- [Connecting Software Metrics across Versions to Predict Defects](https://arxiv.org/abs/1712.09835) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1712.09835v1
  - published: 2017-12-28
  - updated: 2017-12-28
  - accessed: 2026-12-18
- [Guiding Testing Activities by Predicting Defect-prone Parts Using Product and Inspection Metrics](https://arxiv.org/abs/1312.0713) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/seaa.2012.30
  - arxiv_id: 1312.0713v1
  - published: 2013-12-03
  - updated: 2013-12-03
  - accessed: 2026-12-18
- [Code Red: The Business Impact of Code Quality -- A Quantitative Study of 39 Proprietary Production Codebases](https://arxiv.org/abs/2203.04374) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2203.04374v1
  - published: 2022-03-08
  - updated: 2022-03-08
  - accessed: 2026-12-18
- [Increasing, not Diminishing: Investigating the Returns of Highly Maintainable Code](https://arxiv.org/abs/2401.13407) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2401.13407v1
  - published: 2024-01-24
  - updated: 2024-01-24
  - accessed: 2026-12-18
- [Technical Debt Friction for Maintenance Prioritization: An Industrial Multi-Case Study](https://arxiv.org/abs/2607.01850) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2607.01850v1
  - published: 2026-07-02
  - updated: 2026-07-02
  - accessed: 2026-12-18
- [Some SonarQube Issues have a Significant but SmallEffect on Faults and Changes. A large-scale empirical study](https://arxiv.org/abs/1908.11590) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2020.110750
  - arxiv_id: 1908.11590v1
  - published: 2019-08-30
  - updated: 2019-08-30
  - accessed: 2026-12-18
- [Are SonarQube Rules Inducing Bugs?](https://arxiv.org/abs/1907.00376) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1907.00376v2
  - published: 2019-06-30
  - updated: 2019-12-19
  - accessed: 2026-12-18
- [Detecting Concept Drift for the reliability prediction of Software Defects using Instance Interpretation](https://arxiv.org/abs/2305.16323) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2305.16323v1
  - published: 2023-05-06
  - updated: 2023-05-06
  - accessed: 2026-12-18
- [Deep Incremental Learning of Imbalanced Data for Just-In-Time Software Defect Prediction](https://arxiv.org/abs/2310.12289) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2310.12289v1
  - published: 2023-10-18
  - updated: 2023-10-18
  - accessed: 2026-12-18
- [CodeFlowLM: Incremental Just-In-Time Defect Prediction with Pretrained Language Models and Exploratory Insights into Defect Localization](https://arxiv.org/abs/2512.00231) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2512.00231v1
  - published: 2025-11-28
  - updated: 2025-11-28
  - accessed: 2026-12-18
- [Leveraging Commit Size Context and Hyper Co-Change Graph Centralities for Defect Prediction](https://arxiv.org/abs/2604.01132) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2604.01132v1
  - published: 2026-04-01
  - updated: 2026-04-01
  - accessed: 2026-12-18
- [Problems with SZZ and Features: An empirical study of the state of practice of defect prediction data collection](https://arxiv.org/abs/1911.08938) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10664-021-10092-4
  - arxiv_id: 1911.08938v3
  - published: 2019-11-20
  - updated: 2021-11-11
  - accessed: 2026-12-18
