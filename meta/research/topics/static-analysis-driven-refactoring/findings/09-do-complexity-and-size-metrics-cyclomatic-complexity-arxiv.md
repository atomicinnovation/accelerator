---
type: "topic-research"
id: "09-do-complexity-and-size-metrics-cyclomatic-complexity-arxiv"
title: "Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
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

The arXiv record gives no clear "yes". It shows mostly a measurement problem.
Complexity metrics and size are so tightly linked in most defect-prediction
data that the record cannot show either metric adds much the other does not
already explain. None of the retrieved abstracts reports a direct test of
complexity's added value once lines of code is held fixed. That holds for
defects at file or method level, for comprehension, for effort, and for the
effects of refactoring. So the claim that complexity metrics predict defects
or maintenance effort beyond size is **unsupported** by these sources. So is
the opposite claim. The sources do support three cautious conclusions, and
they name the confounds any real answer would have to control.

### Size and complexity are confounded, and aggregation makes it worse

Code metrics are usually computed per method. Defect data mostly exists per
file or per package, so studies sum method-level metrics up to that level.
Abou Assi's study builds on Landman et al., who found that this summing is
likely to inflate the correlation between size and complexity. The study tests
nine aggregation techniques on lines of code, McCabe (cyclomatic) and Halstead
metrics. In practice, a file's total cyclomatic complexity is largely a proxy
for its length. A file-level model that finds "complexity predicts defects"
may really be detecting size. Any claim of extra predictive power needs size
controlled for and must say how the metric was aggregated.

Fitting models at method level avoids the aggregation step. Method-level
defect prediction is an active and growing field, because practitioners find
class- and file-level predictions of limited practical value (Friesen et al.;
Opu et al.). Friesen et al. also note that current method-level models treat
all buggy methods as equally fault-prone. They characterise and predict
"extremely bug-prone" methods, the ones that get fixed repeatedly. Their
retrieved abstract is cut off before it names the metrics that drive the
prediction. Method-level source code metrics are routine inputs to these
models. Some studies use them alone. Others combine them with static analysis
warnings or LLM code representations to predict bug *severity* rather than
bug presence (Mashhadi et al.; Mashhadi, Ahmadvand and Hemmati). Dervişoğlu et
al. repeat that setup with privacy-preserving training. None of these
abstracts reports a partial correlation, a nested-model comparison or a
feature ablation that isolates cyclomatic complexity from lines of code. So
whether complexity keeps any signal at method level once size is fixed is
**unsupported** here.

Method-level labels have their own threat. Opu et al. show that tangled
commits, which mix bug fixes with refactorings and enhancements, add noise to
method-level bug labels and make prediction models worse. A comparison of size
against complexity built on uncleaned labels could misstate what each metric
contributes. How large that effect is for this comparison is unsupported by
the records.

Complexity metrics remain standard predictors, sometimes in new forms.
Cernau, Dioşan and Şerban propose a "hybrid" cyclomatic complexity measure
and evaluate it as a feature in defect prediction models. Other work drops
hand-built complexity features altogether. Dam et al. learn tree-based
representations of code. Pham and Nguyen use content features such as words,
topics and package names, partly because lines of code and complexity metrics
miss semantic information. That motivation suggests classic size and
complexity metrics have a limited predictive ceiling. The retrieved abstracts
do not say whether complexity beats size alone.

### Understandability: cognitive complexity is validated, but not against size

Cognitive complexity (SonarSource's metric) was designed to measure
understandability, a proxy for maintenance effort, not defect-proneness. It is
widely used because popular static analysis tools include it. Muñoz Barón,
Wyrich and Wagner (ESEM 2020) validated it against comprehension data. Their
method starts with a systematic literature search, which suggests they pooled
existing comprehension datasets rather than running a new experiment. They
present the study as the first validation of a metric already in wide use.
The abstract returned is cut off before the results. It does not say which
outcomes the metric correlates with (time, correctness, subjective ratings or
physiological measures) or how strongly. No retrieved record compares
cognitive complexity with lines of code on the same comprehension outcomes,
or reports its correlation with length controlled. So whether cognitive
complexity explains understandability beyond length is **unsupported** here.

Related work suggests any such comparison would be fragile. Feitelson lists
methodological hazards in controlled code-comprehension experiments in four
areas: the subjects, the code used, the tasks set, and the performance
metrics. A correlation between a static metric and comprehension time or
errors depends on those design choices. A simple cross-study ranking of
"cognitive complexity versus LOC" would mix them together. Lin and Robles note
that most readability and understandability models rely on local code
characteristics, and that their predictive performance "is far from
satisfactory". So structural and size metrics alone seem to explain only part
of measured understandability. Trautsch et al. studied commits whose authors
said they meant to improve the code. They describe the link between quality
and static metrics (size, complexity, coupling) as "not well understood". They
also cite studies finding complexity metrics may be unreliable indicators of
understandability. That weakens the assumption that a lower complexity score
means more maintainable code. Politowski et al. measure how the Spaghetti Code
and Blob anti-patterns affect comprehension, rather than how metric values
do. Their retrieved abstract is cut off before the results.

### Maintenance effort: effort-aware evaluation assumes size is the answer

Effort-aware defect prediction ranks modules so that a fixed inspection and
testing budget finds as many defects as possible. It usually assumes a
module's effort is proportional to its lines of code. Lavazza, Rotoloni and
Morasca challenge that assumption. They cite program-analysis research
suggesting that the effort of understanding, inspecting and testing a module
may track code attributes other than size more closely. They test whether
assuming effort is proportional to lines of code distorts evaluation. The
field's own metrics therefore build in size as the answer to the question
asked here. Whether non-size metrics explain effort better is still open.

Fu and Menzies revisit a result by Yang et al. (FSE'16): unsupervised defect
predictors beat supervised ones in the effort-aware setting. Fu and Menzies
call the result startling, since supervised models are assumed to use more
project knowledge. The truncated abstract does not say which metric the
unsupervised rankers sort modules by, or what Fu and Menzies concluded. In
just-in-time defect prediction, which scores each new change for risk so that
review and testing effort can be prioritised, Bludau and Pretschner found that
combining feature sets improved MCC by 21% on average across six projects. MCC
is a classification measure, not an effort-aware one, and the abstract does
not single out complexity or size features. No retrieved record compares
complexity metrics with lines of code as predictors of inspection or testing
effort. Settling the question needs studies that report effort-aware results
metric by metric, or that measure effort directly instead of inferring it
from size.

### Does lowering complexity pay off?

A causal test would track files whose cyclomatic or cognitive complexity fell
after refactoring and compare their later defect or change rate with matched
files left untouched. No retrieved record reports such a comparison, so the
claim that complexity-reducing refactoring lowers later defects is
**unsupported**. It is neither confirmed nor refuted. Related evidence
complicates the simple expectation:

- **Refactoring is not uniformly defect-neutral.** Di Penta, Bavota and
  Zampetti replicate a 2012 study that found some refactoring types (for
  example, pull up method) prone to inducing faults. They use newer
  commit-level refactoring detection. The abstract does not say whether the
  original result held.
- **Refactoring tangles with bug-related changes.** Niu et al. show that
  refactoring often shares commits and statements with bug-fixing and
  bug-inducing changes, which biases just-in-time defect models that ignore
  it. Naive SZZ-style attribution may count refactoring edits as
  bug-inducing, which distorts before-and-after defect rates.
- **Metric change is not the same as outcome change.** AlOmar et al. find
  which quality models and design metrics match developers' stated intent to
  improve quality in self-affirmed refactorings. A separate AlOmar et al.
  study measures how reuse-motivated refactorings affect reusability metrics.
  Caldeira et al. relate developers' activity during refactoring to software
  complexity. All three concern internal metric movement or process, not
  later defect or change outcomes.

### Conclusions the sources support

1. At file and package level, much of the apparent defect signal in
   cyclomatic complexity and Halstead metrics comes from their correlation
   with size. Aggregation inflates that correlation. At method level, the
   added value of complexity over lines of code has not been shown either
   way in these records.
2. Cognitive complexity has some validation against understandability, a
   maintenance-effort proxy. It has no validation as a defect predictor, and
   none against lines of code.
3. Whether complexity predicts maintenance or inspection effort beyond size
   is still open. Effort-aware evaluation has assumed size, and is only now
   testing alternatives.

Any study that tries to settle the question must control for size, report
how it aggregated the metrics, clean tangled commits out of its labels, and
for comprehension outcomes, take account of experimental design choices. The
retrieved abstracts are truncated, so they do not show how large any
contribution beyond lines of code is.

## Sources

- [Investigating the Impact of Metric Aggregation Techniques on Defect Prediction](https://arxiv.org/abs/1503.08504) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1503.08504v1
  - published: 2015-03-29
  - updated: 2015-03-29
  - accessed: 2026-12-18
- [The Repeat Offenders: Characterizing and Predicting Extremely Bug-Prone Source Methods](https://arxiv.org/abs/2511.22726) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2511.22726v2
  - published: 2025-11-27
  - updated: 2026-02-27
  - accessed: 2026-12-18
- [LLM-Based Detection of Tangled Code Changes for Higher-Quality Method-Level Bug Datasets](https://arxiv.org/abs/2505.08263) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2505.08263v3
  - published: 2025-05-13
  - updated: 2025-10-25
  - accessed: 2026-12-18
- [An Empirical Study on Bug Severity Estimation using Source Code Metrics and Static Analysis](https://arxiv.org/abs/2206.12927) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2206.12927v2
  - published: 2022-06-26
  - updated: 2024-08-02
  - accessed: 2026-12-18
- [Method-Level Bug Severity Prediction using Source Code Metrics and LLMs](https://arxiv.org/abs/2309.03044) — tier-2 — arXiv (cs.SE)
  - doi: 10.5281/zenodo.8267597
  - arxiv_id: 2309.03044v1
  - published: 2023-09-06
  - updated: 2023-09-06
  - accessed: 2026-12-18
- [Privacy-Preserving Methods for Bug Severity Prediction](https://arxiv.org/abs/2506.22752) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2506.22752v1
  - published: 2025-06-28
  - updated: 2025-06-28
  - accessed: 2026-12-18
- [Unveiling Hybrid Cyclomatic Complexity: A Comprehensive Analysis and Evaluation as an Integral Feature in Automatic Defect Prediction Models](https://arxiv.org/abs/2504.00477) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2504.00477v1
  - published: 2025-04-01
  - updated: 2025-04-01
  - accessed: 2026-12-18
- [A deep tree-based model for software defect prediction](https://arxiv.org/abs/1802.00921) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1802.00921v1
  - published: 2018-02-03
  - updated: 2018-02-03
  - accessed: 2026-12-18
- [Defect Prediction with Content-based Features](https://arxiv.org/abs/2409.18365) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2409.18365v1
  - published: 2024-09-27
  - updated: 2024-09-27
  - accessed: 2026-12-18
- [An Empirical Validation of Cognitive Complexity as a Measure of Source Code Understandability](https://arxiv.org/abs/2007.12520) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3382494.3410636
  - arxiv_id: 2007.12520v1
  - published: 2020-07-24
  - updated: 2020-07-24
  - accessed: 2026-12-18
- [Considerations and Pitfalls in Controlled Experiments on Code Comprehension](https://arxiv.org/abs/2103.08769) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10664-022-10160-3
  - arxiv_id: 2103.08769v1
  - published: 2021-03-15
  - updated: 2021-03-15
  - accessed: 2026-12-18
- [Investigating the Impact of Vocabulary Difficulty and Code Naturalness on Program Comprehension](https://arxiv.org/abs/2308.13429) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2308.13429v1
  - published: 2023-08-25
  - updated: 2023-08-25
  - accessed: 2026-12-18
- [What really changes when developers intend to improve their source code: a commit-level study of static metric value and static analysis warning changes](https://arxiv.org/abs/2109.03544) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2109.03544v5
  - published: 2021-09-08
  - updated: 2022-05-30
  - accessed: 2026-12-18
- [A Large Scale Empirical Study of the Impact of Spaghetti Code and Blob Anti-patterns on Program Comprehension](https://arxiv.org/abs/2009.02438) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.infsof.2020.106278
  - arxiv_id: 2009.02438v1
  - published: 2020-09-05
  - updated: 2020-09-05
  - accessed: 2026-12-18
- [Critical Considerations on Effort-aware Software Defect Prediction Metrics](https://arxiv.org/abs/2504.19181) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2504.19181v1
  - published: 2025-04-27
  - updated: 2025-04-27
  - accessed: 2026-12-18
- [Revisiting Unsupervised Learning for Defect Prediction](https://arxiv.org/abs/1703.00132) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3106237.3106257
  - arxiv_id: 1703.00132v2
  - published: 2017-03-01
  - updated: 2017-06-24
  - accessed: 2026-12-18
- [Feature Sets in Just-in-Time Defect Prediction: An Empirical Evaluation](https://arxiv.org/abs/2209.13978) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3558489.3559068
  - arxiv_id: 2209.13978v1
  - published: 2022-09-28
  - updated: 2022-09-28
  - accessed: 2026-12-18
- [On the Relationship between Refactoring Actions and Bugs: A Differentiated Replication](https://arxiv.org/abs/2009.11685) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2009.11685v1
  - published: 2020-09-24
  - updated: 2020-09-24
  - accessed: 2026-12-18
- [Refactoring $\neq$ Bug-Inducing: Improving Defect Prediction with Code Change Tactics Analysis](https://arxiv.org/abs/2507.19714) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2507.19714v1
  - published: 2025-07-25
  - updated: 2025-07-25
  - accessed: 2026-12-18
- [Do Design Metrics Capture Developers Perception of Quality? An Empirical Study on Self-Affirmed Refactoring Activities](https://arxiv.org/abs/1907.04797) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/esem.2019.8870177
  - arxiv_id: 1907.04797v1
  - published: 2019-07-10
  - updated: 2019-07-10
  - accessed: 2026-12-18
- [Refactoring for Reuse: An Empirical Study](https://arxiv.org/abs/2111.07002) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2111.07002v1
  - published: 2021-11-13
  - updated: 2021-11-13
  - accessed: 2026-12-18
- [Unveiling process insights from refactoring practices](https://arxiv.org/abs/2010.15692) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.csi.2021.103587
  - arxiv_id: 2010.15692v1
  - published: 2020-10-29
  - updated: 2020-10-29
  - accessed: 2026-12-18
