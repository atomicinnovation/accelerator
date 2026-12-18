---
type: "topic-research"
id: "10-what-evidence-links-coupling-cohesion-code-duplication-and-arxiv"
title: "What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects?

## Question

What empirical evidence connects structural properties of code (coupling,
cohesion and duplication) and architecture-level smells such as cyclic and
hub-like dependencies to maintenance cost or defects?

## Findings

The arXiv preprint evidence on this question is thin and uneven. It supports
one claim directly: architectural smells, taken as a class, are associated
with later defects and changes and can help predict them. Most of the
narrower questions remain open in these records: which smell types matter
most, whether the signal holds beyond size and change history, how much
duplication costs, what coupling and cohesion metrics show, and whether
removing smells pays off. Much of the literature treats harm as a premise
rather than something it measures.

### Architectural smells predict issue- and change-proneness

The strongest result comes from Le, Karthik, Laser and Medvidovic,
"Architectural Decay as Predictor of Issue- and Change-Proneness" (2021).
They describe architectural decay as costing developer effort, system
correctness and performance, and say these costs tend to show up over time
as implementation issues such as defects and feature changes. They report
that earlier empirical studies had already found a significant correlation
between architectural smells, which they treat as the visible signs of
decay, and such implementation issues. Their own study analyses development
data from 10 open-source systems. It shows that information about
architectural smells can predict which parts of a system will be
issue-prone and change-prone. That moves the evidence from co-occurrence
towards forecasting: smells indicate where future maintenance work and
defects will concentrate.

Sas, Avgeriou and Uyumaz add industrial context. They describe
architectural smells as "notorious for their long-term impact on the
Maintainability and Evolvability" of systems, and they tracked smells
across 9 industrial C and C++ embedded projects over more than 30 releases.
The visible abstract does not report measured defect or effort outcomes.

### What the smell evidence does not show

- **Which smell types matter most.** No retrieved record ranks cyclic,
  hub-like or unstable dependencies against one another by their association
  with defects or changes. Searches aimed directly at cyclic and hub-like
  dependency smells and defects found no arXiv records. The available Le et
  al. abstract is truncated. It does not say which smell types were studied
  or whether one type dominated. A claim that any particular smell type
  shows the strongest association is **unsupported** by these sources.
- **Whether smells add signal beyond size and history.** The Le et al.
  abstract does not say what baseline the smell-based predictors were
  compared against. It also does not say whether file size, lines of code,
  churn or past change and issue history were controlled for. So the claim
  that architectural smells predict issue- or change-proneness *beyond* what
  size and change history already explain is **unsupported**. It is neither
  confirmed nor refuted. None of the records report effect sizes,
  model-performance figures or a confounding analysis.

At the code level, a 2025 paper on automated smell detection (EnseSmells)
restates the field's working premise. In that premise, a smell is a
suboptimal design or implementation decision that can hinder understanding
and make a component more likely to be change- and fault-prone. Catching
smells early is said to reduce those problems. EnseSmells is a detection
study, not an outcome study. It shows that the premise is widely held, but
it does not measure the link independently.

### Code duplication: a plausible mechanism, unmeasured cost

No retrieved arXiv record compares cloned and non-cloned code on measured
defect rate, bug-fix density, change frequency or maintenance effort. Any
claim that cloned code is, on balance, more or less defect-prone than
non-cloned code is therefore **unsupported** here. The records do agree on
how and when cloning causes harm:

- **Incomplete change propagation.** Jebnoun et al., studying clones in deep
  learning code, report that developers often fail to propagate changes to
  every clone fragment during maintenance. They also find that copy-paste is
  common there: developers build on shared frameworks, repeat similar tasks,
  and work under tight timelines and growing complexity. The risk lies where
  a change such as a bug fix must reach several copies but reaches only some.
- **Conditional harm.** Assi, Hassan and Zou describe cloning in deep
  learning frameworks as having both positive and negative effects on
  maintenance, readability and bug propagation. Dou et al.'s survey of large
  language models for clone detection draws the same line: some reuse helps
  productivity, while excessive cloning hurts maintainability and introduces
  bugs. Neither abstract says where "excessive" begins.
- **Tool papers' motivating claims.** Clone-detection papers (StoneDetector
  for Java, a graph neural network detector over flow-augmented ASTs, and
  CC2Vec) justify their tools by asserting that clones bloat code, spread
  bugs or vulnerabilities, and raise maintenance cost. These are assumptions
  the papers start from, not results they measure.

The narrower reading these sources support is this. Duplication risk
concentrates where clones must change together and are not changed
consistently. Benign cloning, such as deliberate reuse of framework idioms,
is acknowledged to exist. How the risk varies with clone type, age, spread
or co-change behaviour is not established.

### Coupling and cohesion metrics

Targeted arXiv searches for coupling and cohesion metrics against
fault-proneness returned no records. A quantified link between coupling or
cohesion metrics and defects or maintenance cost is therefore
**unsupported** by this source profile. Within these records, the only
evidence on dependency structure comes indirectly, through dependency-based
architectural smells such as cyclic and hub-like dependencies.

### Does removing smells reduce cost or defects?

No retrieved record measures defect rates or maintenance effort before and
after architectural smells are refactored away. The claim that removing
smells gives a measurable improvement is therefore **unsupported**. That is
not evidence of no effect; the question has simply not been tested directly
in these records. The literature puts its effort into detection,
estimation and repair tooling:

- ROSE (Nursapa et al.) starts from the premise that smells such as God
  Class, Cyclic Dependency and Hub-like Dependency "degrade software quality
  and maintainability". It then evaluates refactoring-recommendation
  accuracy (CodeT5 at 96.9%) on over 2 million refactoring instances mined
  from 11,149 Java projects. It does not evaluate what happened to the code
  afterwards.
- SmellBench describes architectural smells as eroding maintainability and
  being "costly to repair manually". It evaluates whether LLM agents can
  carry out the repair, not whether the repair lowers later cost.
- Sas and Avgeriou propose an architectural technical debt index that uses
  machine learning and architectural smells to estimate debt principal. The
  index models what a smell costs. The retrieved abstract does not check it
  against savings measured after refactoring.
- Díaz-Pace, Tommasel and Godoy propose anticipating smells with link
  prediction, so that teams can plan maintenance or refactoring and prevent
  degradation. The benefit is assumed, not measured.
- Brogi et al.'s multivocal review maps microservice architectural smells
  to the refactorings that resolve them. It is a catalogue with no outcome
  measurement.

### Overall

Taken together, the arXiv evidence links architectural smells as a class to
later issues and changes. The best support is the 10-system predictive
study. Code duplication is linked to defects through a plausible,
repeatedly cited mechanism: changes that fail to reach every copy. That cost
is not quantified. These records give no measured evidence for coupling and
cohesion metrics, for rankings of individual smell types, for value added
beyond size and change history, or for gains after refactoring. That
evidence would have to come from the full text of the studies cited here,
from peer-reviewed venues outside this profile, or from instrumenting one's
own projects.

## Sources

- [Architectural Decay as Predictor of Issue- and Change-Proneness](https://arxiv.org/abs/2102.09835) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2102.09835v1
  - published: 2021-02-19
  - updated: 2021-02-19
  - accessed: 2026-12-18
- [EnseSmells: Deep ensemble and programming language models for automated code smells detection](https://arxiv.org/abs/2502.05012) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2502.05012v1
  - published: 2025-02-07
  - updated: 2025-02-07
  - accessed: 2026-12-18
- [Clones in Deep Learning Code: What, Where, and Why?](https://arxiv.org/abs/2107.13614) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2107.13614v1
  - published: 2021-07-28
  - updated: 2021-07-28
  - accessed: 2026-12-18
- [Unraveling Code Clone Dynamics in Deep Learning Frameworks](https://arxiv.org/abs/2404.17046) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2404.17046v1
  - published: 2024-04-25
  - updated: 2024-04-25
  - accessed: 2026-12-18
- [Towards Understanding the Capability of Large Language Models on Code Clone Detection: A Survey](https://arxiv.org/abs/2308.01191) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2308.01191v3
  - published: 2023-08-02
  - updated: 2023-08-06
  - accessed: 2026-12-18
- [StoneDetector: Conventional and versatile code clone detection for Java](https://arxiv.org/abs/2508.03435) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2026.112799
  - arxiv_id: 2508.03435v2
  - published: 2025-08-05
  - updated: 2026-01-31
  - accessed: 2026-12-18
- [Detecting Code Clones with Graph Neural Networkand Flow-Augmented Abstract Syntax Tree](https://arxiv.org/abs/2002.08653) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2002.08653v1
  - published: 2020-02-20
  - updated: 2020-02-20
  - accessed: 2026-12-18
- [CC2Vec: Combining Typed Tokens with Contrastive Learning for Effective Code Clone Detection](https://arxiv.org/abs/2405.00428) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2405.00428v1
  - published: 2024-05-01
  - updated: 2024-05-01
  - accessed: 2026-12-18
- [ROSE: Transformer-Based Refactoring Recommendation for Architectural Smells](https://arxiv.org/abs/2507.12561) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2507.12561v2
  - published: 2025-07-16
  - updated: 2025-07-20
  - accessed: 2026-12-18
- [SmellBench: Evaluating LLM Agents on Architectural Code Smell Repair](https://arxiv.org/abs/2605.07001) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2605.07001v2
  - published: 2026-05-07
  - updated: 2026-05-12
  - accessed: 2026-12-18
- [On the evolution and impact of Architectural Smells -- An industrial case study](https://arxiv.org/abs/2203.08702) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2203.08702v1
  - published: 2022-03-16
  - updated: 2022-03-16
  - accessed: 2026-12-18
- [An architectural technical debt index based on machine learning and architectural smells](https://arxiv.org/abs/2301.06341) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2301.06341v2
  - published: 2023-01-16
  - updated: 2023-10-17
  - accessed: 2026-12-18
- [Towards Anticipation of Architectural Smells using Link Prediction Techniques](https://arxiv.org/abs/1808.06362) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1808.06362v1
  - published: 2018-08-20
  - updated: 2018-08-20
  - accessed: 2026-12-18
- [Design principles, architectural smells and refactorings for microservices: A multivocal review](https://arxiv.org/abs/1906.01553) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s00450-019-00407-8
  - arxiv_id: 1906.01553v2
  - published: 2019-06-04
  - updated: 2019-09-10
  - accessed: 2026-12-18
