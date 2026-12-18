---
type: "topic-research"
id: "06-what-workflow-shapes-do-refactoring-recommendation-systems-arxiv"
title: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?

## Question

What workflow shapes do refactoring recommendation systems and
technical-debt prioritisation approaches use, from detection through
recommendation and planning to application, and how are they adopted in
practice?

## Findings

### Two traditions, one composite pipeline

The arXiv literature splits into two largely separate traditions. Code-level
refactoring recommenders own detection and recommendation, usually for one
refactoring type at a time. Technical-debt (TD) prioritisation approaches own
planning: deciding what debt to repay and when. Few records describe a single
system that spans every stage. Read together, the records describe this
composite workflow:

1. Detection of smells, clones, warnings or opportunities, by static
   analysis or learned models.
2. Recommendation of a specific refactoring, increasingly learned or
   LLM-generated.
3. Prioritisation, weighing developer relevance, history, defect risk or
   business value.
4. An optional gate: code review, or a compile, test or equivalence check.
5. Application, often delegated to IDE automation or delivered as a patch.

The evidence is strongest on stages 1 and 2. Business-driven prioritisation
has industrial case-study evidence. Adoption is the least solved concern.
Every conclusion here rests on arXiv preprint abstracts, several of them
truncated, so detail beyond what those abstracts state is unsupported.

### Detection and recommendation: per-refactoring-type pipelines

The dominant shape detects a smell or opportunity, then proposes a concrete
refactoring that an IDE refactoring engine can apply. JExtract is the
archetype. It is an Eclipse plug-in that uses structural similarity to find
Extract Method opportunities "directly automated by IDE-based refactoring
tools", so application is handed to the IDE. Its authors note that refactoring
tools "are often underused".

Move Method recommenders show how detection has changed. Earlier approaches
relied on software metrics whose "selection and thresholds ... heavily rely on
expert knowledge". Later ones replaced hand-tuned thresholds with learned
representations: path-based code embeddings, and in RMove a combination of
structural and semantic representations. Extract Method ranking has been
refined by asking whether a candidate fragment is a coherent chunk with a
predictable method name.

Adjacent recommenders cover other refactoring kinds. CREC learns which clones
to recommend for removal from both present-state and historical
(co-evolution) signals, because "not all clones are equally important to
developers". RENAS recommends identifiers to rename together with one a
developer has just renamed. VarNamer addresses the naming step of an applied
refactoring: about 70% of IDE-suggested names for Extract Local Variable
differ from the names developers choose, which adds renaming work and limits
how much the automation helps.

Newer work moves beyond fixed templates. ROSE treats fix selection for
detected architectural smells (God Class, Cyclic Dependency, Hub-like
Dependency) as classification over fine-tuned CodeBERT and CodeT5 models. It
is motivated by the observation that "existing tools detect such smells but
rarely suggest how to fix them". An API-replacement study likewise targets
opportunities that template-based tools miss. The recurring gap is the
hand-off from detection to an actionable fix: many tools stop at detection.

### Ranking: single signals, not a unified score

Recommenders prioritise opportunities using single, task-specific signals.
No retrieved record describes a recommender that fuses code metrics, change
history, defect data and developer perception into one ranking. That claim is
unsupported here, not refuted. The signals studied separately are:

- **Structural and lexical relatedness.** RENAS orders co-renaming candidates
  by priority scores computed from relationships and similarities among
  identifiers, not from defect or history data, as far as its abstract states.
- **Co-occurrence with design problems.** A study of 103 Java projects
  (72 million LOC) relates static-analysis warnings to architectural smells,
  so developers can focus on the warnings most prone to co-occur with
  architectural smells. Low-level findings are ranked by their association
  with higher-level design debt.
- **Defect risk.** One study asks whether the frequency of individual smell
  types relates to fault-proneness. This is evidence a ranker could use to
  weight smell types, but the abstract does not describe a recommender doing
  so.
- **Smell interaction.** Smells that interact through static dependencies
  change dependency distributions and may have a more severe combined impact,
  so ranking smells in isolation may miss severity arising from combination.
- **History.** CREC uses clone co-evolution history. Apart from that, the
  records hold no evidence on change-history (churn) weighting.
- **Developer perception.** Robredo et al. search for metrics that bring
  recommendations "closer to what developers perceive as relevant". They argue
  this would support adoption and drive prioritisation, because the time,
  resource and effort cost of continuous refactoring holds it back. Ranking is
  increasingly framed as a human-alignment problem rather than a purely
  metric-driven one. No record provides a developer-perception model of smell
  criticality.

### Planning sequences around review

A second shape treats recommendation as a search for a *sequence* of
refactorings that optimises several objectives. MORCoRA adds a workflow
constraint: the sequence "must undergo review before being applied and may not
be applied if the review fails or is postponed due to no proper reviewers". It
therefore optimises for an available reviewer with the right expertise and no
heavy workload, as well as for quality. Code review becomes an explicit gate
between recommendation and application, and reviewer availability is treated
as a cause of non-adoption.

### Gating application: validating LLM refactorings

LLM-based tools add an explicit validation stage before application, in four
broad forms:

- **Compile-and-test loops inside an agent.** MANTRA starts from the claim
  that earlier LLM refactoring solutions "lack mechanisms to guarantee code
  compilability and successful test execution". It answers with a multi-agent
  framework for method-level refactoring with retrieval-augmented context. A
  Haskell multi-agent system assigns separate agents to context analysis,
  refactoring, validation and testing. C2HLSC rewrites C over several rounds
  guided by feedback from a high-level-synthesis toolchain, which takes the
  place of a compiler and test gate.
- **Validation as a precondition for applying a change.** ACE frames TD
  remediation around *validated* LLM refactorings. Its retrieved abstract
  stops before describing the mechanism, so how ACE validates is unsupported
  here.
- **Moving the edit out of the LLM.** In a formative study of 2,016 LLM Move
  Method recommendations, Bellur et al. found suggestions expert-like but
  unreliable: up to 80% were hallucinations. Their response pairs the LLM
  with IDE tooling and semantic embeddings. The truncated abstract does not
  say exactly how the work is divided. EM-Assist and Pomian et al. similarly
  combine LLM suggestions with IDE static analysis for Extract Method.
- **Equivalence checking beyond existing tests.** Dristi and Dwyer note that
  prior work usually judges correctness by predefined tests. They propose
  differential fuzzing, which runs original and refactored code side by side
  on generated inputs. This is an evaluation method, not a built-in gate, but
  it shows that a passing test suite is a weak proxy for behaviour
  preservation.

Benchmarks measure the same concern. CodeTaste scores agent refactorings with
repository test suites plus checks its truncated abstract does not name.
SWE-Refactor argues that refactoring needs precise, semantics-preserving
edits, and that earlier benchmarks mixed refactorings with unrelated changes
and lacked repository-level context. Chand et al. assess the functional
correctness of Python Extract Method refactorings across five open-source LLMs
of 3B to 8B parameters. Liu et al. compare LLMs with human experts on 180
real-world refactorings. Cordeiro et al. evaluate StarCoder2 across 30 Java
projects. A systematic review by Martinez et al. surveys LLM refactoring
tooling. A related risk sits outside any gate: across 3,691 issue-resolution
patches from three agent frameworks and 12 LLMs, coding agents introduced
"tangled" refactorings that no dedicated validation step targeted.

How often LLM refactorings break compilation or tests is unsupported here.
None of the retrieved abstracts states a compile-failure or test-failure
rate. The only failure figure is the 80% hallucination ceiling for Move
Method recommendations, which is a failure in choosing what to refactor.

### Delivery channels and developer acceptance

Acceptance is treated as the central problem for recommenders, but the
records give a qualitative picture only. They contain no quantitative
acceptance or rejection rates, and no comparison of acceptance across IDE,
code-review and pull-request channels. Both are unsupported here.

The main recorded reason recommendations go unused is poor alignment with how
developers would refactor. Pomian et al. say Extract Method recommenders
"often fail to generate refactorings that align with developers' preferences
and acceptance criteria", and aim at "refactorings that developers are likely
to accept". EM-Assist says research tools produce "recommendations that do not
align with what a human developer would do". VarNamer's naming mismatch and
Robredo et al.'s relevance argument make the same point.

Tools try to raise acceptance in three ways:

- **Imitating developer practice**, with LLMs and learned naming.
- **Making suggestions immediate in the IDE.** EM-Assist is an IntelliJ IDEA
  plugin. Fernandes et al.'s Live Refactoring Environment identifies,
  recommends and applies Extract Method refactorings visually and in real
  time, because most tools "take too long to provide feedback". Its visible
  abstract does not report what the evaluation found about acceptance.
- **Delivering ready-made patches.** Sorald addresses why developers ignore
  static-analysis warnings: many must be interpreted to decide whether they
  are real flaws, and analysers do not present them actionably. It generates
  fix patches from metaprogramming templates, so developers receive a concrete
  change rather than a warning. Its visible abstract does not report how many
  patches maintainers accepted.

### TD prioritisation: from backlog to business-aligned plan

On the planning side, Lenarduzzi et al.'s systematic review of 384 papers up
to 2018 catalogues prioritisation approaches from research and industry. It
frames the core question as whether and when TD refactoring should take
precedence over features and bug fixes. The retrieved abstract does not state
its conclusions, or how many approaches were adopted in practice.

The most fully described workflow comes from a design-science line of work by
Rebouças de Almeida and colleagues. A multiple-case study at two companies
found that technical-business misalignment hampers prioritisation. The Tracy
framework then prioritises TD items "on top of business processes". A
five-month industrial case study reported better alignment of business
criteria between stakeholders and "a downward trend in the amount of technical
debt that affects high-value business assets". The shape is: identify TD
items, usually from static analysis; map them to business assets and
processes; then rank them with business and technical stakeholders together.

Static-analysis tooling feeds this stage. SoHist extends SonarQube with
retrospective, history-based analysis, because SonarQube alone did not meet
industrial requirements for prioritising TD. How debt is described also
shapes prioritisation. An experiment with 59 respondents studied whether
negative sentiment in self-admitted TD (SATD) descriptions changes its
priority, and work on scientific software ranks SATD with a classifier and
semantic embeddings.

### Adoption and sustainment in practice

Adoption is the weak link on both sides. Biazotto et al. note that TD
management tasks are often skipped because of their time and cost, and that
"the adoption of tools remains low". They mine Stack Exchange to find which TD
activities practitioners want automated. Peruma et al., studying refactoring
questions on Stack Overflow, say "little is known about [the] adoption in
practice" of refactoring detection and recommendation research. JExtract's
note that refactoring tools are underused is the recommender-side mirror.

Introducing TD management is itself reported as hard. An industrial
experience report from a large company found introducing systematic TD
management "very challenging". Its authors propose a framework for managing
several debt categories, and their interplay, across the whole product
development value stream. Avgeriou et al.'s roadmap frames unmanaged TD as a
risk that can "bankrupt" large, long-lived systems, so sustained management
remains an open problem. A family of industry surveys reports that, according
to recent studies, about 25% of development effort goes on issues caused by
TD.

The reported routes to uptake are facilitated processes. Wiese et al.
establish TD management through a five-step workshop concept, evaluated by
action research over five cycles in 16 months with one industrial team. They
report which research approaches the team adopted for each TD activity and
the effect on TD awareness. The TAP framework argues that prevention should
be preferred over repayment, because later refactoring is expensive and
project management tends to favour customer benefit over internal quality. It
aims to make teams TD-aware. This suggests repayment is the activity most
exposed to being crowded out, but the abstract does not report which
activities teams kept up.

Other signals on sustainment:

- **Identification tooling decays.** Many SATD detection tools face
  technological obsolescence, poor maintenance and limited platform support,
  so tool-supported identification can lapse because the tools are not kept
  alive. An embedded-systems case study notes that industrial SATD management
  had been largely unexplored.
- **TD work is folded into existing routines.** A practitioner survey
  classifies how agile practices accommodate or mitigate TD management. Its
  abstract does not detail which activities.
- **Continual improvement without a named TD process.** A study of Meta finds
  a range of continual code-improvement practices, revealed by analysing
  change history with engineers. This is the closest record to evidence of
  improvement sustained over years. The abstract does not map those practices
  onto identification, measurement, prioritisation, repayment and monitoring.

No record reports longitudinal persistence rates for individual TD
activities, so a ranked answer such as "identification persists, monitoring
lapses" is unsupported here. That gap, together with the absence of measured
acceptance rates for recommended refactorings and of compile or test break
rates for LLM refactorings, is the main open question about how these
workflows fare in practice.

## Sources

- [JExtract: An Eclipse Plug-in for Recommending Automated Extract Method Refactorings](https://arxiv.org/abs/1506.06086) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1506.06086v1
  - published: 2015-06-19
  - updated: 2015-06-19
  - accessed: 2026-12-18
- [Recommendation of Move Method Refactoring Using Path-Based Representation of Code](https://arxiv.org/abs/2002.06392) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2002.06392v1
  - published: 2020-02-15
  - updated: 2020-02-15
  - accessed: 2026-12-18
- [RMove: Recommending Move Method Refactoring Opportunities using Structural and Semantic Representations of Code](https://arxiv.org/abs/2212.12195) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icsme55016.2022.00033
  - arxiv_id: 2212.12195v1
  - published: 2022-12-23
  - updated: 2022-12-23
  - accessed: 2026-12-18
- [Recommending Extract Method Refactoring Based on Confidence of Predicted Method Name](https://arxiv.org/abs/2108.11011) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2108.11011v2
  - published: 2021-08-25
  - updated: 2021-08-30
  - accessed: 2026-12-18
- [Automatic Clone Recommendation for Refactoring Based on the Present and the Past](https://arxiv.org/abs/1807.11184) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1807.11184v1
  - published: 2018-07-30
  - updated: 2018-07-30
  - accessed: 2026-12-18
- [Recommending Variable Names for Extract Local Variable Refactorings](https://arxiv.org/abs/2507.00413) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3712191
  - arxiv_id: 2507.00413v1
  - published: 2025-07-01
  - updated: 2025-07-01
  - accessed: 2026-12-18
- [ROSE: Transformer-Based Refactoring Recommendation for Architectural Smells](https://arxiv.org/abs/2507.12561) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2507.12561v2
  - published: 2025-07-16
  - updated: 2025-07-20
  - accessed: 2026-12-18
- [From Custom Logic to APIs: Understanding and Recommending API Replacement Refactorings](https://arxiv.org/abs/2606.06912) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2606.06912v1
  - published: 2026-06-05
  - updated: 2026-06-05
  - accessed: 2026-12-18
- [RENAS: Prioritizing Co-Renaming Opportunities of Identifiers](https://arxiv.org/abs/2408.09716) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icsme58944.2024.00057
  - arxiv_id: 2408.09716v2
  - published: 2024-08-19
  - updated: 2024-08-20
  - accessed: 2026-12-18
- [On the correlation between Architectural Smells and Static Analysis Warnings](https://arxiv.org/abs/2406.17354) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2406.17354v2
  - published: 2024-06-25
  - updated: 2025-09-01
  - accessed: 2026-12-18
- [Does Code Smell Frequency Have a Relationship with Fault-proneness?](https://arxiv.org/abs/2305.05572) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2305.05572v1
  - published: 2023-04-28
  - updated: 2023-04-28
  - accessed: 2026-12-18
- [Analyzing Dependency Distribution Changes Arising from Code Smell Interactions](https://arxiv.org/abs/2509.03896) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2509.03896v4
  - published: 2025-09-04
  - updated: 2026-03-04
  - accessed: 2026-12-18
- [In Search of Metrics to Guide Developer-Based Refactoring Recommendations](https://arxiv.org/abs/2407.18169) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2407.18169v1
  - published: 2024-07-25
  - updated: 2024-07-25
  - accessed: 2026-12-18
- [MORCoRA: Multi-Objective Refactoring Recommendation Considering Review Availability](https://arxiv.org/abs/2408.06568) — tier-2 — arXiv (cs.SE)
  - doi: 10.1142/s0218194024500438
  - arxiv_id: 2408.06568v2
  - published: 2024-08-13
  - updated: 2026-03-08
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/abs/2503.14340) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2503.14340v2
  - published: 2025-03-18
  - updated: 2025-03-27
  - accessed: 2026-12-18
- [Distributed Approach to Haskell Based Applications Refactoring with LLMs Based Multi-Agent Systems](https://arxiv.org/abs/2502.07928) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2502.07928v1
  - published: 2025-02-11
  - updated: 2025-02-11
  - accessed: 2026-12-18
- [C2HLSC: Leveraging Large Language Models to Bridge the Software-to-Hardware Design Gap](https://arxiv.org/abs/2412.00214) — tier-2 — arXiv (cs.AR)
  - doi: 10.1145/3734524
  - arxiv_id: 2412.00214v2
  - published: 2024-11-29
  - updated: 2025-05-17
  - accessed: 2026-12-18
- [ACE: Automated Technical Debt Remediation with Validated Large Language Model Refactorings](https://arxiv.org/abs/2507.03536) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2507.03536v1
  - published: 2025-07-04
  - updated: 2025-07-04
  - accessed: 2026-12-18
- [Leveraging LLMs, IDEs, and Semantic Embeddings for Automated Move Method Refactoring](https://arxiv.org/abs/2503.20934) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2503.20934v2
  - published: 2025-03-26
  - updated: 2025-10-16
  - accessed: 2026-12-18
- [Together We Go Further: LLMs and IDE Static Analysis for Extract Method Refactoring](https://arxiv.org/abs/2401.15298) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2401.15298v2
  - published: 2024-01-27
  - updated: 2024-04-24
  - accessed: 2026-12-18
- [EM-Assist: Safe Automated ExtractMethod Refactoring with LLMs](https://arxiv.org/abs/2405.20551) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3663529.3663803
  - arxiv_id: 2405.20551v1
  - published: 2024-05-31
  - updated: 2024-05-31
  - accessed: 2026-12-18
- [A Differential Fuzzing-Based Evaluation of Functional Equivalence in LLM-Generated Code Refactorings](https://arxiv.org/abs/2602.15761) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2602.15761v1
  - published: 2026-02-17
  - updated: 2026-02-17
  - accessed: 2026-12-18
- [CodeTaste: Can LLMs Generate Human-Level Code Refactorings?](https://arxiv.org/abs/2603.04177) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2603.04177v2
  - published: 2026-03-04
  - updated: 2026-06-08
  - accessed: 2026-12-18
- [SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring](https://arxiv.org/abs/2602.03712) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2602.03712v1
  - published: 2026-02-03
  - updated: 2026-02-03
  - accessed: 2026-12-18
- [Automated Extract Method Refactoring with Open-Source LLMs: A Comparative Study](https://arxiv.org/abs/2510.26480) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2510.26480v1
  - published: 2025-10-30
  - updated: 2025-10-30
  - accessed: 2026-12-18
- [An Empirical Study on the Potential of LLMs in Automated Software Refactoring](https://arxiv.org/abs/2411.04444) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10515-025-00500-0
  - arxiv_id: 2411.04444v1
  - published: 2024-11-07
  - updated: 2024-11-07
  - accessed: 2026-12-18
- [An Empirical Study on the Code Refactoring Capability of Large Language Models](https://arxiv.org/abs/2411.02320) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2411.02320v1
  - published: 2024-11-04
  - updated: 2024-11-04
  - accessed: 2026-12-18
- ["Refactoring Runaway": Understanding and Mitigating Tangled Refactorings in Coding Agents for Issue Resolution](https://arxiv.org/abs/2605.22526) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2605.22526v1
  - published: 2026-05-21
  - updated: 2026-05-21
  - accessed: 2026-12-18
- [Software Refactoring Research with Large Language Models: A Systematic Literature Review](https://arxiv.org/abs/2611.14027) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2611.14027v1
  - published: 2026-11-10
  - updated: 2026-11-10
  - accessed: 2026-12-18
- [Empirical Evaluation of a Live Environment for Extract Method Refactoring](https://arxiv.org/abs/2307.11010) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2307.11010v1
  - published: 2023-07-20
  - updated: 2023-07-20
  - accessed: 2026-12-18
- [Sorald: Automatic Patch Suggestions for SonarQube Static Analysis Violations](https://arxiv.org/abs/2103.12033) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/tdsc.2022.3167316
  - arxiv_id: 2103.12033v2
  - published: 2021-03-22
  - updated: 2022-01-11
  - accessed: 2026-12-18
- [How Do I Refactor This? An Empirical Study on Refactoring Trends and Topics in Stack Overflow](https://arxiv.org/abs/2110.12229) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10664-021-10045-x
  - arxiv_id: 2110.12229v1
  - published: 2021-10-23
  - updated: 2021-10-23
  - accessed: 2026-12-18
- [Technical Debt Prioritization: State of the Art. A Systematic Literature Review](https://arxiv.org/abs/1904.12538) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1904.12538v2
  - published: 2019-04-29
  - updated: 2020-01-30
  - accessed: 2026-12-18
- [Aligning Technical Debt Prioritization with Business Objectives: A Multiple-Case Study](https://arxiv.org/abs/1807.05582) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icsme.2018.00075
  - arxiv_id: 1807.05582v1
  - published: 2018-07-15
  - updated: 2018-07-15
  - accessed: 2026-12-18
- [Tracy: A Business-driven Technical Debt Prioritization Framework](https://arxiv.org/abs/1908.00150) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icsme.2019.00028
  - arxiv_id: 1908.00150v1
  - published: 2019-07-31
  - updated: 2019-07-31
  - accessed: 2026-12-18
- [Business-Driven Technical Debt Prioritization](https://arxiv.org/abs/1908.01347) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icsme.2019.00096
  - arxiv_id: 1908.01347v1
  - published: 2019-08-01
  - updated: 2019-08-01
  - accessed: 2026-12-18
- [Business-Driven Technical Debt Prioritization: An Industrial Case Study](https://arxiv.org/abs/2010.09711) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/techdebt52882.2021.00017
  - arxiv_id: 2010.09711v2
  - published: 2020-10-19
  - updated: 2021-03-22
  - accessed: 2026-12-18
- [SoHist: A Tool for Managing Technical Debt through Retro Perspective Code Analysis](https://arxiv.org/abs/2304.14464) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3593434.3593460
  - arxiv_id: 2304.14464v1
  - published: 2023-04-27
  - updated: 2023-04-27
  - accessed: 2026-12-18
- [Negativity in Self-Admitted Technical Debt: How Sentiment Influences Prioritization](https://arxiv.org/abs/2501.01068) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2501.01068v1
  - published: 2025-01-02
  - updated: 2025-01-02
  - accessed: 2026-12-18
- [Self-Admitted Technical Debt in Scientific Software: Prioritization, Sentiment, and Propagation Across Artifacts](https://arxiv.org/abs/2603.15883) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2603.15883v2
  - published: 2026-03-16
  - updated: 2026-06-25
  - accessed: 2026-12-18
- [Automating Technical Debt Management: Insights from Practitioner Discussions in Stack Exchange](https://arxiv.org/abs/2502.03153) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2502.03153v1
  - published: 2025-02-05
  - updated: 2025-02-05
  - accessed: 2026-12-18
- [The Need for Holistic Technical Debt Management across the Value Stream: Lessons Learnt and Open Challenges](https://arxiv.org/abs/2104.08075) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2104.08075v1
  - published: 2021-04-16
  - updated: 2021-04-16
  - accessed: 2026-12-18
- [Technical Debt Management: The Road Ahead for Successful Software Delivery](https://arxiv.org/abs/2403.06484) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icse-fose59343.2023.00007
  - arxiv_id: 2403.06484v1
  - published: 2024-03-11
  - updated: 2024-03-11
  - accessed: 2026-12-18
- [Prevalence, Common Causes and Effects of Technical Debt: Results from a Family of Surveys with the IT Industry](https://arxiv.org/abs/2109.13771) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2021.111114
  - arxiv_id: 2109.13771v1
  - published: 2021-09-28
  - updated: 2021-09-28
  - accessed: 2026-12-18
- [Establishing Technical Debt Management -- A Five-Step Workshop Approach and an Action Research Study](https://arxiv.org/abs/2508.15570) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2508.15570v1
  - published: 2025-08-21
  - updated: 2025-08-21
  - accessed: 2026-12-18
- [Preventing technical debt with the TAP framework for Technical Debt Aware Management](https://arxiv.org/abs/2204.09623) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.infsof.2022.106926
  - arxiv_id: 2204.09623v1
  - published: 2022-04-20
  - updated: 2022-04-20
  - accessed: 2026-12-18
- [Development and Adoption of SATD Detection Tools: A State-of-practice Report](https://arxiv.org/abs/2412.14217) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2412.14217v1
  - published: 2024-12-18
  - updated: 2024-12-18
  - accessed: 2026-12-18
- [Self-Admitted Technical Debt in the Embedded Systems Industry: An Exploratory Case Study](https://arxiv.org/abs/2205.13872) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2205.13872v2
  - published: 2022-05-27
  - updated: 2022-11-21
  - accessed: 2026-12-18
- [Technical debt and agile software development practices and processes: An industry practitioner survey](https://arxiv.org/abs/2104.14761) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.infsof.2017.11.015
  - arxiv_id: 2104.14761v1
  - published: 2021-04-30
  - updated: 2021-04-30
  - accessed: 2026-12-18
- [Code Improvement Practices at Meta](https://arxiv.org/abs/2504.12517) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2504.12517v2
  - published: 2025-04-16
  - updated: 2025-04-23
  - accessed: 2026-12-18
