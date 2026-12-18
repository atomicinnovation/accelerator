---
type: "topic-research"
id: "07-how-correct-and-behaviour-preserving-are-refactorings-arxiv"
title: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?

## Question

How correct and behaviour-preserving are refactorings applied by large
language models, and which safeguards (tests, refactoring engines, static
verification, human review) make LLM-applied refactoring safe?

## Findings

### Short answer

Refactorings that an LLM applies with no safeguards are not reliably
behaviour-preserving. The arXiv literature consistently reports output that
looks plausible but does not compile, fails tests, quietly changes
behaviour, or mixes the refactoring with unrelated edits. The studies agree
on a layered, hybrid design:

- the LLM proposes;
- static analysis filters out invalid candidates;
- a deterministic refactoring engine applies the edit, or a refactoring
  detector checks the result;
- compile and test gates run;
- a human reviews whatever is left.

Each layer has known gaps. The engine is not a perfect oracle. Passing the
tests is a weak stand-in for equivalence. Detectors cover few languages and
are not fully accurate. Evaluation across whole repositories is immature. No
single safeguard is enough on its own.

All sources below are arXiv preprints (tier-2). Many of the retrieved
records had truncated abstracts. Proportions are therefore approximate where
they are given. Where a record did not show a figure, this finding says the
figure is unsupported and does not guess.

### How often unguarded LLM refactoring goes wrong

- **Proposals are often good, but some are unsafe.** Liu et al. compiled 180
  real-world refactorings from 20 projects and tested ChatGPT and Gemini on
  them. Most recommended solutions were as good as or better than the human
  experts' solutions. A minority were unsafe: they changed functionality or
  introduced syntax errors. That minority is enough to rule out applying LLM
  output directly.
- **Structural refactorings attract many hallucinations.** For Extract
  Method, the formative study behind EM-Assist found that most raw LLM
  suggestions were invalid or impossible to apply, at roughly three-quarters
  of them. For Move Method, which crosses class boundaries, Bellur et al.
  analysed 2,016 LLM recommendations. They found the LLMs "give expert
  suggestions, yet they are unreliable: up to 80% of the suggestions are
  hallucinations".
- **Plain LLMs rarely produce refactorings that compile and pass tests.** The
  MANTRA authors say existing approaches "lack mechanisms to guarantee code
  compilability and successful test execution". They report that a plain LLM
  baseline produced compilable, test-passing method-level refactorings in
  only a small fraction of cases. RefactorAssist likewise reports that LLM
  refactorings "often introduce subtle errors, leading to functional behavior
  changes and failed unit tests".
- **Quality gains are not correctness.** GPT-4o was studied on Python classes
  and StarCoder2 on 30 Java projects. Both studies found that LLMs can
  improve smell and readability metrics, sometimes more than developers do.
  Those metrics say little about semantic equivalence, so correctness has to
  be checked separately.

### Which kinds of refactoring are hardest

The sources do not give a ranked table of compile and test pass rates by
refactoring type. A head-to-head ranking of extract method, rename, move and
cross-file restructuring is therefore unsupported. No retrieved record
singles out rename. Some studies compare refactoring types: StarCoder2
against developers, Liu et al.'s 180-refactoring dataset, and a 2026
systematic literature review. Their per-type figures were not in the
retrieved text.

What the sources do support is a gradient. The further a refactoring reaches
beyond a single method body, the more unreliability the literature reports,
and the more external checking it adds.

- **Extract Method.** This stays inside one file, yet a comparative study of
  five open-source LLMs (3B to 8B parameters) on Python still calls automating
  it "challenging and largely manual". The study's pass rates were not in the
  retrieved text.
- **Move Method.** This changes a class's host and its call sites. It has
  the documented hallucination rate of up to 80%.
- **Multi-file refactoring.** RefactorBench has 100 handcrafted multi-file
  tasks. Agents solved far fewer of them than human developers did, because
  the tasks need dependencies tracked across many files.
- **Effects across the repository.** Waseem et al. studied 1,500 generation
  attempts on 150 production Java files. They argue that evaluating one file
  at a time does "not reveal changes to contracts, dependencies, or caller
  assumptions affecting repository adoption".
- **Benchmark gaps.** SWE-Refactor and CodeTaste were built because earlier
  benchmarks covered few scenarios, mixed refactoring with unrelated changes,
  and lacked repository context. Taken together with Waseem et al., this
  suggests that breakage from cross-file refactoring is under-measured, not
  that it is rare. CodeTaste also separates two abilities: carrying out a
  specified refactoring reliably, and choosing the refactoring a human would
  choose.
- **Language-specific hazards.** A Rust workflow for extracting, inlining and
  moving methods has to respect ownership, borrowing and lifetimes. It checks
  results with compiler diagnostics and tests. These constraints are a
  compile-time hazard that garbage-collected languages do not have.

### Safeguard 1: let the LLM decide and an engine execute

The strongest pattern splits the work. The LLM recommends, and a
deterministic refactoring engine applies the change.

- **EM-Assist.** This IntelliJ IDEA plugin uses the IDE's static analysis to
  discard hallucinated Extract Method candidates. It applies the remaining
  candidates through the IntelliJ refactoring engine, so the edit is correct
  by construction for that refactoring type. EM-Assist starts from the view
  that IDEs can already apply Extract Method, and that the open problem is
  recommending what to extract.
- **RefactoringMirror.** Liu et al.'s detect-and-reapply strategy detects
  which refactorings an LLM's output performed. It then re-applies those
  refactorings with a verified engine and throws away the LLM's raw text. The
  authors report that this avoided the unsafe changes they had observed.
- **Move Method.** Bellur et al. combine the LLM with IDE checks, the IDE's
  refactoring machinery, and semantic embeddings that rank candidates.

The pattern has three limits.

- **Coverage.** Only refactoring types the engine supports can be protected
  this way. The pattern is evidenced for Extract Method and Move Method in the
  IntelliJ/JVM ecosystem. The sources hold no evaluation for Python,
  JavaScript, TypeScript, C# or other non-JVM languages, or for rename,
  inline, or cross-file restructuring beyond Move Method.
- **Missing results.** EM-Assist's quantitative results, its language
  coverage, and the final precision and recall of the Move Method system are
  unsupported here.
- **ACE.** ACE describes "validated" LLM refactorings for remediating
  technical debt. Whether its validation includes deterministic re-execution
  is unsupported.

The engine is also not a perfect oracle. Wang et al. give the first
systematic study of refactoring engine bugs. They note that engines "can
generate incorrect refactored programs, resulting in unexpected behaviors or
even crashes". RETESTER uses an LLM driven by historical bug reports to test
refactoring engines, which implies such defects are common enough to be
worth hunting. Gheyi et al. likewise note that IDE refactoring tools can
introduce behaviour changes or compilation errors. Which engines and
languages these studies cover is unsupported here, so engine reliability
outside Java is an open question.

### Safeguard 2: static verification and refactoring detection in a loop

- **MANTRA.** MANTRA combines context retrieval, several cooperating agents,
  and verification. The verification checks that the code compiles, that the
  tests pass, and that RefactoringMiner detects the intended refactoring
  type. Failures go back into the agent loop. The authors report a large
  majority of compilable, test-passing refactorings, compared with a small
  minority for the raw LLM.
- **Other tool-backed agents.** RefactorAssist builds an agent from an
  analysis of why LLM refactorings fail. RefAgent lets its agents use
  software tools during refactoring. In SmellCC, SonarQube's detection
  decides what to refactor and the LLM only drafts the fix.

Refactoring detection is not the same as checking that an edit is a pure
refactoring. A detector reports which refactoring operations occur in a
change. By its stated design, it does not certify that the rest of the
change preserves behaviour. Several points limit how far a detector can be
trusted in this role:

- **Mixed changes are hard to separate.** Commits often mix refactorings with
  other changes, and separating them from behaviour-altering changes "is
  often not a trivial task" (RefactoringMiner++). RAID notes that a
  refactoring such as Move Function appears in a textual diff as scattered
  deleted and added lines, sometimes in distant files, so it has to be
  reconstructed.
- **Accuracy and coverage are limited.** The RefactorHub authors call
  existing detection "insufficient in terms of their accuracy and coverage".
  A missed refactoring would show up as an apparent leftover change. A
  misdetection could hide a real edit.
- **Composite refactorings fall outside the catalogues.** Brito, Hora and
  Valente argue that many real refactorings are composite: sequences of
  operations on the same program element. Single-operation catalogues do not
  describe them, yet a multi-step LLM edit may contain exactly this.
- **Language coverage is narrow.** Most detectors are limited to Java, which
  is why RefactoringMiner 3 was ported to C++. Python, and machine-learning
  projects in particular, have limited tool support. An edit in a language
  the detector does not cover cannot be checked this way at all.
- **LLM-based detection is unproven.** Rule-based detectors such as
  RefactoringMiner, RefDiff and ReExtractor+ are hard to extend. RefModel
  tries foundation models as detectors instead. How its accuracy compares
  with RefactoringMiner is unsupported here.

No retrieved source measures RefactoringMiner, or any other detector, as a
checker of LLM-produced edits. Its reliability in that role is therefore
unsupported. A detector is one useful layer: it names the refactorings an
edit contains and exposes the leftover changes for review.

Behaviour preservation needs its own checks. Gheyi et al. note that the
usual way to detect faulty refactorings, handcrafted preconditions plus
static and dynamic analyses, "remain[s] limited in adaptability and can miss
subtle correctness issues". They test foundation models as zero-shot oracles
for refactoring bugs in Java. Oliveira et al. propose a static analysis that
detects type errors which refactoring implementations introduce in Python.
ReFD splits refactorings into microsteps and checks a code context for the
risks each step carries.

### Safeguard 3: tests as an oracle, used with caution

Compiling and passing the existing tests is the minimum acceptance check in
every benchmark here. It is not enough on its own.

- **Benchmarks add more checks.** The SWE-Refactor and CodeTaste authors add
  refactoring-specific checks because tests can pass while structure or
  behaviour has drifted.
- **Differential fuzzing.** Dristi and Dwyer argue that judging LLM
  refactorings against predefined test cases is not a sound basis for
  claiming functional equivalence. They propose differential fuzzing
  instead: the original and the refactored code run on generated inputs and
  their behaviour is compared. This needs no predefined tests and explores a
  much larger input space. The retrieved record stops before the results. So
  how often test-passing LLM refactorings are still non-equivalent, and how
  much more fuzzing catches, is unsupported here.
- **Mutation testing.** No retrieved source measured mutation testing as a
  check on LLM refactorings. None related a suite's mutation score to how
  many behaviour-changing refactorings it lets through. That question is
  unanswered.
- **LLM-generated tests.** Generating tests with an LLM to fill coverage gaps
  carries its own risk. Charoosaei et al. show that LLM-generated regression
  tests can encode faulty behaviour. Such tests protect existing bugs instead
  of catching regressions.

### Safeguard 4: human review

Human review is still needed, for two reasons.

- **Plausible but unwanted choices.** LLMs choose refactorings that are
  plausible but not what developers want. CodeTaste and EM-Assist both
  measure this as alignment with developer choices.
- **Gaps in the automated checks.** No automated check covers every
  refactoring type or language.

Refactoring-aware review tooling such as RAID helps reviewers rebuild the
refactorings hidden in a diff. That lets them focus on the changes that are
not refactorings.

### Conclusion

LLMs are useful for finding and proposing refactorings, but it is unsafe to
apply their edits blindly. With engine execution, static filtering,
detector-backed verification and compile and test gates, the reported rate
of correct, behaviour-preserving refactorings rises from a small minority to
a large majority. That evidence is mostly from Java, and for Extract Method,
Move Method and method-level refactorings.

Several questions remain open:

- how well the safeguards work outside the JVM and beyond method scope;
- how large the gap is between passing the tests and actually being
  equivalent;
- how reliably detectors can certify that an edit is a pure refactoring.

## Sources

- [An Empirical Study on the Potential of LLMs in Automated Software Refactoring](https://arxiv.org/abs/2411.04444) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10515-025-00500-0
  - arxiv_id: 2411.04444v1
  - published: 2024-11-07
  - updated: 2024-11-07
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
- [Leveraging LLMs, IDEs, and Semantic Embeddings for Automated Move Method Refactoring](https://arxiv.org/abs/2503.20934) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2503.20934v2
  - published: 2025-03-26
  - updated: 2025-10-16
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/abs/2503.14340) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2503.14340v2
  - published: 2025-03-18
  - updated: 2025-03-27
  - accessed: 2026-12-18
- [RefactorAssist: Agentic Refinement for Reliable Code Refactoring](https://arxiv.org/abs/2608.00924) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2608.00924v1
  - published: 2026-08-02
  - updated: 2026-08-02
  - accessed: 2026-12-18
- [RefAgent: A Multi-agent LLM-based Framework for Automatic Software Refactoring](https://arxiv.org/abs/2511.03153) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2511.03153v2
  - published: 2025-11-05
  - updated: 2026-03-04
  - accessed: 2026-12-18
- [SmellCC: A Tool for Automated Code Smells Remediation](https://arxiv.org/abs/2608.09477) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3832783.3834611
  - arxiv_id: 2608.09477v1
  - published: 2026-08-10
  - updated: 2026-08-10
  - accessed: 2026-12-18
- [ACE: Automated Technical Debt Remediation with Validated Large Language Model Refactorings](https://arxiv.org/abs/2507.03536) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2507.03536v1
  - published: 2025-07-04
  - updated: 2025-07-04
  - accessed: 2026-12-18
- [RefactorBench: Evaluating Stateful Reasoning in Language Agents Through Code](https://arxiv.org/abs/2503.07832) — tier-2 — arXiv (cs.AI)
  - arxiv_id: 2503.07832v1
  - published: 2025-03-10
  - updated: 2025-03-10
  - accessed: 2026-12-18
- [SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring](https://arxiv.org/abs/2602.03712) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2602.03712v1
  - published: 2026-02-03
  - updated: 2026-02-03
  - accessed: 2026-12-18
- [CodeTaste: Can LLMs Generate Human-Level Code Refactorings?](https://arxiv.org/abs/2603.04177) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2603.04177v2
  - published: 2026-03-04
  - updated: 2026-06-08
  - accessed: 2026-12-18
- [When LLM-Generated Refactorings Ripple: An Empirical Study of Repository Adoption Readiness](https://arxiv.org/abs/2610.24790) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2610.24790v1
  - published: 2026-10-17
  - updated: 2026-10-17
  - accessed: 2026-12-18
- [Automated Extract Method Refactoring with Open-Source LLMs: A Comparative Study](https://arxiv.org/abs/2510.26480) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2510.26480v1
  - published: 2025-10-30
  - updated: 2025-10-30
  - accessed: 2026-12-18
- [Multi-Agent Coordinated Method-Level Refactoring of Rust Code](https://arxiv.org/abs/2611.29321) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2611.29321v2
  - published: 2026-11-22
  - updated: 2026-11-25
  - accessed: 2026-12-18
- [From Human to Machine Refactoring: Assessing GPT-4's Impact on Python Class Quality and Readability](https://arxiv.org/abs/2601.13139) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2601.13139v1
  - published: 2026-01-19
  - updated: 2026-01-19
  - accessed: 2026-12-18
- [An Empirical Study on the Code Refactoring Capability of Large Language Models](https://arxiv.org/abs/2411.02320) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2411.02320v1
  - published: 2024-11-04
  - updated: 2024-11-04
  - accessed: 2026-12-18
- [Software Refactoring Research with Large Language Models: A Systematic Literature Review](https://arxiv.org/abs/2611.14027) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2611.14027v1
  - published: 2026-11-10
  - updated: 2026-11-10
  - accessed: 2026-12-18
- [A Differential Fuzzing-Based Evaluation of Functional Equivalence in LLM-Generated Code Refactorings](https://arxiv.org/abs/2602.15761) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2602.15761v1
  - published: 2026-02-17
  - updated: 2026-02-17
  - accessed: 2026-12-18
- [On the Risks of using LLM-Generated Tests for Regression Testing](https://arxiv.org/abs/2610.11835) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2610.11835v1
  - published: 2026-10-08
  - updated: 2026-10-08
  - accessed: 2026-12-18
- [An Empirical Study of Refactoring Engine Bugs](https://arxiv.org/abs/2409.14610) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2409.14610v1
  - published: 2024-09-22
  - updated: 2024-09-22
  - accessed: 2026-12-18
- [Testing Refactoring Engine via Historical Bug Report driven LLM](https://arxiv.org/abs/2501.09879) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/forge66646.2025.00020
  - arxiv_id: 2501.09879v2
  - published: 2025-01-16
  - updated: 2025-01-22
  - accessed: 2026-12-18
- [Foundation Models as Oracles for Refactoring Correctness Detection](https://arxiv.org/abs/2605.02096) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2605.02096v3
  - published: 2026-05-03
  - updated: 2026-08-13
  - accessed: 2026-12-18
- [Bugs in the Shadows: Static Detection of Faulty Python Refactorings](https://arxiv.org/abs/2507.01103) — tier-2 — arXiv (cs.SE)
  - doi: 10.5753/sbes.2025.9889
  - arxiv_id: 2507.01103v1
  - published: 2025-07-01
  - updated: 2025-07-01
  - accessed: 2026-12-18
- [Diagnosing Refactoring Dangers](https://arxiv.org/abs/2411.08648) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2411.08648v1
  - published: 2024-11-13
  - updated: 2024-11-13
  - accessed: 2026-12-18
- [Refactoring Detection in C++ Programs with RefactoringMiner++](https://arxiv.org/abs/2502.17716) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2502.17716v1
  - published: 2025-02-24
  - updated: 2025-02-24
  - accessed: 2026-12-18
- [RAID: Tool Support for Refactoring-Aware Code Reviews](https://arxiv.org/abs/2103.11453) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2103.11453v1
  - published: 2021-03-21
  - updated: 2021-03-21
  - accessed: 2026-12-18
- [RefactorHub: A Commit Annotator for Refactoring](https://arxiv.org/abs/2103.11563) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/icpc52881.2021.00058
  - arxiv_id: 2103.11563v1
  - published: 2021-03-22
  - updated: 2021-03-22
  - accessed: 2026-12-18
- [Towards a Catalog of Composite Refactorings](https://arxiv.org/abs/2201.04599) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2201.04599v3
  - published: 2022-01-12
  - updated: 2022-11-15
  - accessed: 2026-12-18
- [Detecting Refactoring Commits in Machine Learning Python Projects: A Machine Learning-Based Approach](https://arxiv.org/abs/2404.06572) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2404.06572v1
  - published: 2024-04-09
  - updated: 2024-04-09
  - accessed: 2026-12-18
- [RefModel: Detecting Refactorings using Foundation Models](https://arxiv.org/abs/2507.11346) — tier-2 — arXiv (cs.SE)
  - doi: 10.5753/sbes.2025.11582
  - arxiv_id: 2507.11346v1
  - published: 2025-07-15
  - updated: 2025-07-15
  - accessed: 2026-12-18
