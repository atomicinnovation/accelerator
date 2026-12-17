---
type: "topic-research"
id: "06-what-workflow-shapes-do-refactoring-recommendation-systems-openalex"
title: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?

## Question

What workflow shapes do refactoring recommendation systems and technical-debt
prioritisation approaches use, from detection through recommendation and
planning to application, and how are they adopted in practice?

## Findings

### The shared pipeline

Refactoring recommendation and technical-debt (TD) management converge on one
workflow. First, *identify* problems: code smells, debt items or refactoring
opportunities. Second, *recommend* a remedy. Third, *prioritise or plan*
which remedies to pursue and when. Fourth, *apply* (repay) them.

The TD literature states this shape outright. Alves et al.'s mapping study
(Information and Software Technology) separates identification from
management activities. An agile-focused review of 25 sources groups TD
strategies into four kinds: prevention, identification and monitoring,
prioritisation, and repayment. It ties each kind to agile practices such as
the definition of done and backlog refinement. A mapping study of TD tools
(ICEIS) classifies tools by the activities they support. It shows that
tooling is uneven across the stages and concentrated on identification. A
tertiary review of code smells and refactoring confirms that smell detection
is still the main way into the pipeline.

Across the evidence below, the stages are not equally mature. Research effort
is concentrated on detection and recommendation. Prioritisation is a separate
decision-support layer with its own literature on criteria. Application is
the weakest and least measured link.

### Detection and recommendation engines

**Metric-coupled recommenders.** The classic design couples a detector to one
specific remedy. Tsantalis and Chatzigeorgiou's Move Method work (IEEE TSE)
is the archetype. It computes a distance between entities and classes and
flags misplaced members (feature envy). It then recommends Move Method
refactorings that reduce coupling and raise cohesion. In this design,
detection and recommendation are a single step grounded in a design metric.

**Classical machine-learning recommenders.** These keep the pipeline but
change the engine. They treat recommendation as a classification task.
Kumar, Satapathy and Murthy (ISEC) use 25 method-level metrics as features to
predict which methods need refactoring. Nyamawe and colleagues learn from
feature requests (Empirical Software Engineering) and from commit messages
(Machine Learning with Applications) to predict which type of refactoring to
apply. The output is a location or a refactoring type, not an edited program.

Systematic reviews of this line of work note why ML is attractive:
refactoring opportunities are often neglected or deferred, which lets debt
accumulate, because spotting them takes developer time and willingness. The
reviews include a Zenodo preprint, its SBES 2024 published version and an
SBQS 2022 extended-proceedings paper. They present ML as a way to automate
the identification step, but call the approaches "still immature".

**Broadening scope.** The 30-year refactoring review by Abid, Kessentini, Dig
and others (arXiv) records how the field has grown:

- beyond source code, to the architecture, model and requirements levels
- to multiple objectives

A University of Michigan dissertation argues that recommenders should be
explainable, security-aware and dependency-aware. Opaque recommendations, or
recommendations that interact with each other, limit uptake.

**LLM-based recommenders.** These produce concrete code or move suggestions
rather than labels, so they can be wrong in new ways. Bellur, Dig, Tsantalis
and colleagues studied 2,016 Move Method recommendations from an LLM (ICSM
2025). The suggestions looked expert-like, but up to 80% were hallucinations.

### Behaviour preservation and how errors are counted

Behaviour preservation is checked at different points depending on the kind
of recommender.

**Search-based recommenders.** These treat behaviour preservation as a
*constraint* on each operation: by definition, a refactoring keeps external
behaviour. The thing they actually optimise is a softer property, whether the
resulting design still makes sense. Ouni, Kessentini, Sahraoui, Inoue and Deb
(ACM TOSEM) make this explicit. They preserve "semantics of the software
design and not only its behavior". The records show no search-based
recommender running tests during the search. Preservation rests on the
preconditions of each operation. Design semantics are estimated from proxies
such as co-change history and similarity.

**Classical ML recommenders.** These have no preservation step of their own.
They leave it to whatever applies the change, usually an IDE refactoring
engine with its preconditions, or the developer. They report precision,
recall, F-measure, accuracy or AUC against labels mined from project history.
A "false positive" therefore means disagreement with what developers actually
did, not a change that would break behaviour.

**LLM-era tools.** These place validation gates outside the model:

- **IDE checks.** Bellur et al. combine the LLM with the IDE and semantic
  embeddings. The IDE's refactoring machinery filters the suggestions and
  carries them out, and its preconditions do the validity checking.
- **Compilation and tests.** RefactorAssist (arXiv preprint) reports that LLM
  refactorings "often introduce subtle errors, leading to functional behavior
  changes and failed unit tests". It adds an agentic loop that compiles the
  code, runs the existing unit tests and feeds failures back to the model.
- **Guideline checks.** Outside code, naive LLM refactoring of requirements
  introduced new issues and hallucinated content (REW 2026). The response was
  a semi-automated workflow with checks based on guidelines.

These tools report errors as a hallucination share or a test-failure rate. No
record describes formal equivalence checking for an ML recommender. None
reports a false-positive metric that is comparable across tools.

### Planning: sequencing refactorings and prioritising debt

Planning takes two distinct forms in the literature.

**Search-based sequence scheduling.** Multi-objective recommenders search for
an ordered *sequence* of refactorings. They use Pareto-based evolutionary
algorithms, chiefly NSGA-II and, when there are many objectives, NSGA-III.
The output is a front of non-dominated sequences for a developer to choose
from, not a single plan. The objectives kept separate include:

- **Quality gain.** This is measured as the number and severity of smells
  removed, or as design metrics. Mkaouer et al. optimise 15 metrics as
  separate objectives with NSGA-III. Earlier approaches capped out at about
  five. Keeping the metrics separate keeps their trade-offs visible but
  enlarges the front. Hou et al. use a smaller NSGA-II model: smells removed,
  their severity and their importance, plus a cost-like term.
- **Change effort.** Ouni et al. minimise the number of code changes. As a
  result, the front runs from cheap, modest improvements to invasive, large
  ones.
- **Design-semantic coherence and consistency with history.** Ouni et al.
  also maintain consistency with refactorings applied earlier. A related
  GECCO paper uses development history as a signal: elements that changed
  together are likely related, and elements refactored often are likely
  candidates again.
- **Robustness.** Smell severity and class importance are uncertain in
  practice. Mkaouer, Kessentini, Bechikh, Ó Cinnéide and Deb's robust NSGA-II
  model prefers sequences whose benefit holds when those values are
  perturbed. It appeared at SSBSE (LNCS) and GECCO Companion, and in an
  extended version in Empirical Software Engineering.

Cortellessa and Di Pompeo show that results for architecture-level
refactoring depend heavily on how the algorithm is configured. The trade-offs
a recommender reports therefore partly reflect its tuning, not only the code.
Model-level work extends the same framing in two directions. One trades
performance against reliability for performance antipatterns. The other
searches for sequences that resemble refactorings applied to earlier models.
The records do not quantify how much quality is typically given up for a
given reduction in changes.

**TD prioritisation as a separate decision step.** Lenarduzzi, Besker, Taibi,
Martini and Arcelli Fontana's review (Journal of Systems and Software)
screened 557 papers down to 44. It frames prioritisation as deciding *if and
when* refactoring debt should come before feature work and bug fixing. It
catalogues strategies, processes, decision factors and tools.

Two mapping studies take a similar view:

- Pina, Goldman and Tonin (SEAA) give a taxonomy of prioritisation methods.
  They start from the premise that not every debt item needs repaying, so a
  ranked list is the key input to the decision.
- Ribeiro et al. (ICEIS) collect criteria for deciding when to pay debt.
  These weigh the short-term benefit of deferring against the long-term cost.

A separate mapping covers architecture debt. The proposed criteria are mostly
cost, benefit or "interest" factors: change-proneness, defect association,
effort to fix, and business or customer impact. The reviews report these as
*proposed* inputs, not validated predictors.

In both forms, planning is a separate step. It consumes the detector's output
and weighs it against business and process factors. The detector does not do
the planning itself.

### Application and adoption in practice

**Tool use is weaker than assumed.** Murphy-Hill, Parnin and Black (IEEE TSE)
sampled real code changes from Eclipse and Mylyn developers. They found that
many common assumptions about refactoring practice, including tool use,
lacked empirical support. A review of industrial refactoring studies notes
that the quality benefit of refactoring, though widely believed, is contested
in empirical work. This is one reason practitioners hesitate to act on
recommendations. Wyrich and Bogner report earlier findings that automated
refactoring tools see little uptake. Developers want tools that support
reviewing the changes and need little configuration.

**Surfacing recommendations in code review works best.** The strongest
evidence on adoption concerns where recommendations are shown:

- **Facebook.** Distefano et al.'s report on Infer (Communications of the ACM)
  contrasts two deployments. Batch lists of findings, delivered outside the
  workflow, were largely ignored. Findings reported on the diff at review
  time were mostly acted on. The authors credit the timing: the author still
  has the change in mind, the code is code they are already changing, and
  there is no context switch. Facebook's deadlock detector follows the same
  design. It runs at review time, only on the modified code and its
  dependents, and aims to report within 15 minutes.
- **Google Tricorder (ICSE).** Analyses run as a platform ecosystem and
  appear as code-review comments. Each comment has a "Not useful" link and,
  where possible, a suggested fix that can be applied in one step. Google
  uses the not-useful rate as a running measure of effective false positives
  and disables analysers that exceed a threshold. It reports low not-useful
  rates for review-time findings, many of which are readability and
  simplification checks close to small refactorings.
- **Google lessons.** Sadowski et al.'s "Lessons" paper (Communications of
  the ACM) says that earlier dashboard and bug-list attempts were not acted
  on. Its conclusion is that results are worth showing only where developers
  are already making decisions about a change.

**Pull-request delivery.** Sorald (IEEE TDSC) turns SonarQube violations into
patches. Many of the rules are maintainability rules whose fixes are small,
behaviour-preserving refactorings. Sorald submitted the patches to
open-source projects as pull requests, and maintainers merged a majority of
them. The sample was small and self-selected. Wyrich and Bogner's
Refactoring-Bot design opens pull requests that remove smells, so developers
review them like a human change. It reports no acceptance figures. Studies of
bot pull requests at ecosystem scale, such as an analysis of npm pull
requests, concern dependency-update bots, not refactoring bots.

**What gets repaid in practice.** Repository-mining studies suggest that
repayment is driven by context and happens incidentally, rather than by
deliberate prioritisation:

- **Some flagged debt is never repaid.** Maldonado et al. (ICSME) found that
  some self-admitted technical debt (SATD) survives for over a decade. Most
  removals are made by the developer who introduced the debt, often during
  bug-fix or feature work.
- **Many removals are accidental.** Zampetti, Serebrenik and Di Penta (MSR)
  found that a substantial fraction of apparent SATD removals are accidental,
  for example when the surrounding code is rewritten. Few are acknowledged in
  commit messages.
- **Debt type matters most.** Digkas et al. (SANER) studied debt detected by
  static analysis across the Apache ecosystem. Repayment is concentrated in a
  few issue types, so the type of rule violation predicts repayment better
  than any project-level priority signal.

Practitioner studies add deadlines, client expectations, resources,
organisational authority and team sustainability as the criteria that
actually drive decisions. Bittencourt and Maciel's taxonomy (arXiv preprint)
finds that debt decisions are "rarely just technical". It also notes that
criteria are reported under inconsistent labels, which makes them hard to
test. The agile review suggests that what gets repaid follows what reaches
the backlog, not a computed score.

### Conclusions and open gaps

The workflow is a pipeline: detection, then recommendation, then
prioritisation or planning, then application. Each stage has a different
dominant mechanism:

- **Detection and recommendation:** metric, ML or LLM engines.
- **Planning:** Pareto search over sequences of refactorings, or a separate
  layer of TD decision criteria.
- **Application:** IDE engines, bot pull requests or one-click fixes in code
  review, with behaviour checked by operation preconditions or, for LLM
  tools, by compilation and tests.

Adoption depends on a few factors:

- delivering recommendations within existing workflows, mainly code review
  on the changed code and also backlog refinement and the definition of done
- keeping recommendations small and mechanically applicable
- making them explainable and aware of dependencies
- credible evidence that acting on them pays off

The evidence leaves several gaps:

- **Surface comparison.** No study holds a refactoring recommendation
  constant and varies only where it is shown: IDE, review comment, bot pull
  request or dashboard.
- **Acceptance measures.** "Fixed", "not marked not useful" and "merged" are
  not comparable measures.
- **Structural refactorings.** Larger refactorings such as extract class and
  move method have no published acceptance data for review-time delivery.
- **Prioritisation criteria.** No proposed criterion has been validated
  against observed repayment. This covers change frequency, defect proneness
  and business value. Tools that rank debt by these criteria rest on an
  untested assumption about which debt teams will actually pay.

Several abstracts in the underlying records were truncated. Some figures and
objective formulations are therefore drawn from how the papers frame their
results rather than from complete record detail.

## Sources

- [Identification and management of technical debt: A systematic mapping study](https://doi.org/10.1016/j.infsof.2015.10.008) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2015.10.008
  - openalex_id: W1826514372
  - published: 2015-11-01
  - accessed: 2026-12-18
- [Technical Debt Management Strategies in Agile Software Development: A Literature-Based Review](https://doi.org/10.66635/k0xw3s80) — tier-1 — Journal of Asia Entrepreneurship and Sustainability
  - doi: 10.66635/k0xw3s80
  - openalex_id: W7252623449
  - published: 2026-12-14
  - accessed: 2026-12-18
- [Technical Debt Tools: A Systematic Mapping Study](https://doi.org/10.5220/0010459100880098) — tier-1 — International Conference on Enterprise Information Systems
  - doi: 10.5220/0010459100880098
  - openalex_id: W3159704990
  - published: 2021-01-01
  - accessed: 2026-12-18
- [Code Smells And Refactoring: A Tertiary Systematic Literature Review](https://doi.org/10.1504/ijsse.2024.135914) — tier-1 — International Journal of System of Systems Engineering
  - doi: 10.1504/ijsse.2024.135914
  - openalex_id: W4366995251
  - published: 2023-04-25
  - accessed: 2026-12-18
- [Identification of Move Method Refactoring Opportunities](https://doi.org/10.1109/tse.2009.1) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2009.1
  - openalex_id: W2089910927
  - published: 2009-01-20
  - accessed: 2026-12-18
- [Method Level Refactoring Prediction on Five Open Source Java Projects using Machine Learning Techniques](https://doi.org/10.1145/3299771.3299777) — tier-1 — Innovations in Software Engineering Conference (ISEC)
  - doi: 10.1145/3299771.3299777
  - openalex_id: W2912148900
  - published: 2019-02-14
  - accessed: 2026-12-18
- [Feature requests-based recommendation of software refactorings](https://doi.org/10.1007/s10664-020-09871-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-020-09871-2
  - openalex_id: W3082081667
  - published: 2020-08-28
  - accessed: 2026-12-18
- [Mining commit messages to enhance software refactorings recommendation: A machine learning approach](https://doi.org/10.1016/j.mlwa.2022.100316) — tier-1 — Machine Learning with Applications
  - doi: 10.1016/j.mlwa.2022.100316
  - openalex_id: W4280653264
  - published: 2022-05-14
  - accessed: 2026-12-18
- [Refactoring Recommendations Employing Machine Learning: A Systematic Literature Review](https://doi.org/10.5281/zenodo.7608584) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.7608584
  - openalex_id: W4320516383
  - published: 2023-02-06
  - accessed: 2026-12-18
- [On the Employment of Machine Learning for Recommending Refactorings: A Systematic Literature Review](https://doi.org/10.5753/sbes.2024.3436) — tier-1 — Simpósio Brasileiro de Engenharia de Software (SBES)
  - doi: 10.5753/sbes.2024.3436
  - openalex_id: W4403605982
  - published: 2024-09-30
  - accessed: 2026-12-18
- [Refactoring Recommendations with Machine Learning](https://doi.org/10.5753/sbqs_estendido.2022.227650) — tier-3 — SBQS (extended proceedings; venue not recorded)
  - doi: 10.5753/sbqs_estendido.2022.227650
  - openalex_id: W4320806712
  - published: 2022-11-07
  - accessed: 2026-12-18
- [30 Years of Software Refactoring Research:A Systematic Literature Review](https://doi.org/10.48550/arxiv.2007.02194) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2007.02194
  - openalex_id: W3037493490
  - published: 2020-07-04
  - accessed: 2026-12-18
- [Explainable, Security-Aware and Dependency-Aware Framework for Intelligent Software Refactoring](https://doi.org/10.7302/3758) — tier-2 — Deep Blue (University of Michigan)
  - doi: 10.7302/3758
  - openalex_id: W4286849783
  - published: 2021-11-30
  - accessed: 2026-12-18
- [Together We are Better: LLM, IDE and Semantic Embedding to Assist Move Method Refactoring](https://doi.org/10.1109/icsme64153.2025.00046) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme64153.2025.00046
  - openalex_id: W4415746005
  - published: 2025-09-07
  - accessed: 2026-12-18
- [RefactorAssist: Agentic Refinement for Reliable Code Refactoring](https://doi.org/10.48550/arxiv.2608.00924) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2608.00924
  - openalex_id: W7172388266
  - published: 2026-08-02
  - accessed: 2026-12-18
- [Semi-Automated Requirement Refactoring for INCOSE Guideline Compliance](https://doi.org/10.1109/rew72749.2026.00018) — tier-1 — IEEE International Requirements Engineering Conference Workshops (REW)
  - doi: 10.1109/rew72749.2026.00018
  - openalex_id: W7213411980
  - published: 2026-08-01
  - accessed: 2026-12-18
- [Multi-Criteria Code Refactoring Using Search-Based Software Engineering: An Industrial Case Study](https://doi.org/10.1145/2932631) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2932631
  - openalex_id: W2475137645
  - published: 2016-06-30
  - accessed: 2026-12-18
- [The use of development history in software refactoring using a multi-objective evolutionary algorithm](https://doi.org/10.1145/2463372.2463554) — tier-1 — Genetic and Evolutionary Computation Conference (GECCO)
  - doi: 10.1145/2463372.2463554
  - openalex_id: W1985559452
  - published: 2013-07-06
  - accessed: 2026-12-18
- [High dimensional search-based software engineering: finding tradeoffs among 15 objectives for automating software refactoring using NSGA-III](https://doi.org/10.1145/2576768.2598366) — tier-1 — Genetic and Evolutionary Computation Conference (GECCO)
  - doi: 10.1145/2576768.2598366
  - openalex_id: W2163648239
  - published: 2014-07-12
  - accessed: 2026-12-18
- [Software Refactoring Scheme Based on NSGA-II Algorithm](https://doi.org/10.1109/dsa51864.2020.00076) — tier-1 — International Conference on Dependable Systems and Their Applications (DSA)
  - doi: 10.1109/dsa51864.2020.00076
  - openalex_id: W3124650531
  - published: 2020-11-01
  - accessed: 2026-12-18
- [Software refactoring under uncertainty: a robust multi-objective approach](https://doi.org/10.1145/2598394.2598499) — tier-1 — Genetic and Evolutionary Computation Conference Companion (GECCO Companion)
  - doi: 10.1145/2598394.2598499
  - openalex_id: W1982806931
  - published: 2014-07-12
  - accessed: 2026-12-18
- [A Robust Multi-objective Approach for Software Refactoring under Uncertainty](https://doi.org/10.1007/978-3-319-09940-8_12) — tier-1 — Lecture notes in computer science
  - doi: 10.1007/978-3-319-09940-8_12
  - openalex_id: W162631536
  - published: 2014-01-01
  - accessed: 2026-12-18
- [A robust multi-objective approach to balance severity and importance of refactoring opportunities](https://doi.org/10.1007/s10664-016-9426-8) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-016-9426-8
  - openalex_id: W2293974326
  - published: 2016-03-04
  - accessed: 2026-12-18
- [Analyzing the sensitivity of multi-objective software architecture refactoring to configuration characteristics](https://doi.org/10.1016/j.infsof.2021.106568) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2021.106568
  - openalex_id: W3136436871
  - published: 2021-03-13
  - accessed: 2026-12-18
- [On the impact of Performance Antipatterns in multi-objective software model refactoring optimization](https://doi.org/10.1109/seaa53835.2021.00036) — tier-1 — Euromicro Conference on Software Engineering and Advanced Applications (SEAA)
  - doi: 10.1109/seaa53835.2021.00036
  - openalex_id: W3181588956
  - published: 2021-09-01
  - accessed: 2026-12-18
- [Model refactoring by example: A multi‐objective search based software engineering approach](https://doi.org/10.1002/smr.1916) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.1916
  - openalex_id: W2770367167
  - published: 2017-11-28
  - accessed: 2026-12-18
- [A systematic literature review on Technical Debt prioritization: Strategies, processes, factors, and tools](https://doi.org/10.1016/j.jss.2020.110827) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2020.110827
  - openalex_id: W3087104250
  - published: 2020-10-14
  - accessed: 2026-12-18
- [Technical Debt Prioritization: Taxonomy, Methods Results, and Practical Characteristics](https://doi.org/10.1109/seaa53835.2021.00034) — tier-1 — Euromicro Conference on Software Engineering and Advanced Applications (SEAA)
  - doi: 10.1109/seaa53835.2021.00034
  - openalex_id: W3208519802
  - published: 2021-09-01
  - accessed: 2026-12-18
- [Decision Criteria for the Payment of Technical Debt in Software Projects: A Systematic Mapping Study](https://doi.org/10.5220/0005914605720579) — tier-1 — International Conference on Enterprise Information Systems
  - doi: 10.5220/0005914605720579
  - openalex_id: W2386541338
  - published: 2016-01-01
  - accessed: 2026-12-18
- [Architecture Technical Debt Management and Prioritization: A Systematic Mapping Study](https://doi.org/10.1007/978-3-031-95127-5_20) — tier-1 — Communications in computer and information science
  - doi: 10.1007/978-3-031-95127-5_20
  - openalex_id: W4413240271
  - published: 2025-08-10
  - accessed: 2026-12-18
- [How We Refactor, and How We Know It](https://doi.org/10.1109/tse.2011.41) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2011.41
  - openalex_id: W2113157806
  - published: 2011-12-29
  - accessed: 2026-12-18
- [Empirical Studies on Software Refactoring Techniques in the Industrial Setting](https://doi.org/10.17762/turcomat.v12i3.995) — tier-1 — Türk bilgisayar ve matematik eğitimi dergisi
  - doi: 10.17762/turcomat.v12i3.995
  - openalex_id: W3152899575
  - published: 2021-04-11
  - accessed: 2026-12-18
- [Scaling static analyses at Facebook](https://doi.org/10.1145/3338112) — tier-1 — Communications of the ACM
  - doi: 10.1145/3338112
  - openalex_id: W2964232059
  - published: 2019-07-24
  - accessed: 2026-12-18
- [A Compositional Deadlock Detector for Android Java](https://doi.org/10.1109/ase51524.2021.9678572) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase51524.2021.9678572
  - openalex_id: W4206637743
  - published: 2021-11-01
  - accessed: 2026-12-18
- [Tricorder: Building a Program Analysis Ecosystem](https://doi.org/10.1109/icse.2015.76) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse.2015.76
  - openalex_id: W4254666025
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Lessons from building static analysis tools at Google](https://doi.org/10.1145/3188720) — tier-1 — Communications of the ACM
  - doi: 10.1145/3188720
  - openalex_id: W2784876765
  - published: 2018-03-26
  - accessed: 2026-12-18
- [Sorald: Automatic Patch Suggestions for SonarQube Static Analysis Violations](https://doi.org/10.1109/tdsc.2022.3167316) — tier-1 — IEEE Transactions on Dependable and Secure Computing
  - doi: 10.1109/tdsc.2022.3167316
  - openalex_id: W3138622308
  - published: 2022-04-13
  - accessed: 2026-12-18
- [Towards an Autonomous Bot for Automatic Source Code Refactoring](https://doi.org/10.1109/botse.2019.00015) — tier-1 — IEEE/ACM International Workshop on Bots in Software Engineering (BotSE)
  - doi: 10.1109/botse.2019.00015
  - openalex_id: W2953543126
  - published: 2019-05-01
  - accessed: 2026-12-18
- [Characterizing Support for a Third-party Library: A Study of External Pull Requests for npm packages](https://doi.org/10.5281/zenodo.5886704) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.5886704
  - openalex_id: W4393665252
  - published: 2022-01-21
  - accessed: 2026-12-18
- [An Empirical Study on the Removal of Self-Admitted Technical Debt](https://doi.org/10.1109/icsme.2017.8) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2017.8
  - openalex_id: W2767729231
  - published: 2017-09-01
  - accessed: 2026-12-18
- [Was self-admitted technical debt removal a real removal? an in-depth perspective](https://doi.org/10.1145/3196398.3196423) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/3196398.3196423
  - openalex_id: W2805357019
  - published: 2018-05-28
  - accessed: 2026-12-18
- [How do developers fix issues and pay back technical debt in the Apache ecosystem?](https://doi.org/10.1109/saner.2018.8330205) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2018.8330205
  - openalex_id: W2797635743
  - published: 2018-03-01
  - accessed: 2026-12-18
- [Stakeholder Criteria in Technical Debt Decision-Making: A Practitioner-Informed Taxonomy](https://doi.org/10.48550/arxiv.2606.20935) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2606.20935
  - openalex_id: W7165692483
  - published: 2026-06-18
  - accessed: 2026-12-18
