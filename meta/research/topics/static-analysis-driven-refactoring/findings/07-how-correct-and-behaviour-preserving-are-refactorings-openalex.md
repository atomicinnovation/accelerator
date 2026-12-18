---
type: "topic-research"
id: "07-how-correct-and-behaviour-preserving-are-refactorings-openalex"
title: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?

## Question

How correct and behaviour-preserving are refactorings applied by large
language models, and which safeguards (tests, refactoring engines, static
verification, human review) make LLM-applied refactoring safe?

## Findings

### Summary

The scholarly record catalogued in OpenAlex gives a consistent answer. Large
language models are good at deciding *what* to refactor, because they have
learned how developers shape code. They are unreliable at *performing* the
transformation on their own. Unaided LLM refactorings range from mostly
invalid, for non-local refactorings such as Move Method, to mostly acceptable
with a small but real share that breaks behaviour or syntax, for general
refactoring tasks. No single safeguard is sufficient. The safest documented
configuration is layered:

1. The LLM selects the refactoring.
2. A deterministic, precondition-checked refactoring engine applies it,
   wherever the engine supports that refactoring type.
3. Compilation and tests, run in an automated repair loop, act as the
   behaviour oracle where no engine applies.
4. Formal equivalence checking is added only in domains with formal
   semantics and an automatic checker.
5. Human review guards design intent, which tests cannot see.

Most quantitative results sit in full texts whose OpenAlex abstracts are
truncated or absent. The figures below should be read as headline results
and checked against the papers before being relied on as precise numbers.

### How often LLM refactorings go wrong

**Validity before testing.** For non-local refactorings, raw LLM output is
mostly unusable. A formative study of 2,016 LLM Move Method recommendations
found the suggestions "expert" in character, yet "up to 80% of the
suggestions are hallucinations": methods or target classes that are invalid
or not movable (Bellur et al., ICSME 2025). The Extract Method work from the
same group reports that most raw LLM extraction suggestions were likewise
hallucinated, with invalid ranges or extractions the IDE could not legally
apply (Pomian et al., ICSME 2024).

**Behaviour after the change.** Where LLM output is valid, the share of unsafe
refactorings is smaller but non-zero:

- Liu et al. (*Automated Software Engineering*, 2025) studied ChatGPT and
  Gemini on 180 real refactorings from 20 projects. Most of the 176
  LLM-proposed solutions were comparable to or better than the developers'
  own, but 7 of 176 were unsafe: they changed functionality or introduced
  syntax errors.
- Cordeiro, Noei and Zou (ACM TOSEM, 2026) compared StarCoder2 with
  developer refactorings in Java projects. The model did well on systematic,
  local smells and worse on context-dependent, design-level ones such as
  modularisation problems. Sampling five candidates rather than one (pass@5
  against pass@1) markedly raised the unit-test pass rate.
- Direct prompting for method-level refactoring compiled and passed tests in
  only single-digit percentages of cases in the MANTRA evaluation (Xu et al.,
  arXiv 2025).
- RefactorAssist (Cordeiro, Noei and Zou, 2026 preprint) reports that
  LLM-produced refactorings "often introduce subtle errors, leading to
  functional behavior changes and failed unit tests", and that this limits
  adoption in practice.
- DePalma et al. (*Expert Systems with Applications*, 2024) on ChatGPT and
  Shirafuji et al. (APSEC 2023) on few-shot GPT-3.5 simplification of Python
  programs, a study motivated by "the risks of breaking the working
  programs", also measure whether LLM refactorings stay correct. Their
  proportions are not stated in the catalogue records.

**Other domains show the same pattern.** Unguided LLM rewriting of SQL
queries "often causes logic degradation" (Demir and Tek, UBMK 2026). Naive
LLM refactoring of natural-language requirements introduces new issues and
hallucinated content (Feneberger and Plösch, REW 2026). C/C++ code refactored
by LLMs for high-level synthesis still needs targeted repair (Xu et al., ACM
TODAES 2026). In test-suite refactoring, direct LLM generation compiled only
51 to 78% of the time (Ouédraogo et al., 2026 preprint), and ClariTest
(Gothenburg University archive, 2026) names "semantic drift", where the model
"hallucinates and unintentionally alters" the code it refactors, as the main
obstacle. A general study of code hallucinations extends the analysis beyond
code generation to other coding tasks (Kavathekar et al., 2026 preprint).

**Passing tests is not proof.** No catalogued study directly measures how
often a passing test suite misses a behaviour change introduced by an LLM
refactoring; measuring that blindness, for example with mutation analysis of
the oracle suites, is an open gap. Two signals show that tests are an
incomplete oracle. First, an exploratory five-model comparison of sequential
multi-AI refactoring (Claude, Gemini, ChatGPT, Copilot, Grok) found that LLM
refactoring can keep externally observable behaviour while discarding
internal structures the developer specified (Suzukino, PhilPapers). Second,
running the formal checker Alive2 over LLVM's own unit tests found 47 new
bugs those tests had not exposed (Lopes et al., PLDI 2021).

### Why they go wrong

The literature converges on a small set of failure mechanisms:

1. **Rewriting instead of transforming.** An LLM regenerates code as text. It
   is not bound by the preconditions a refactoring engine checks, such as name
   capture, variable liveness, side-effect ordering and visibility (Liu et
   al. 2025).
2. **Hallucinated or inapplicable refactorings.** The model's sense of a good
   method boundary or target class is plausible but ignores the static
   preconditions that make the change legal (Pomian et al. 2024; Bellur et
   al. 2025).
3. **Missing project context.** Missing imports, unresolved symbols, broken
   call sites and signature mismatches come from a lack of cross-file
   context. MANTRA states that earlier LLM refactoring solutions "lack
   mechanisms to guarantee code compilability and successful test
   execution".
4. **Dependence on refactoring and smell type.** Design-level, context-heavy
   refactorings fail more often than local ones. The pass@k gain suggests
   many failures are stochastic slips rather than systematic incapacity
   (Cordeiro et al., TOSEM 2026).
5. **Drift under iteration.** Over five iterations of GPT-5.1 readability
   refactoring on 230 Java snippets, changes were "inconsistent and
   unpredictable", moving from restructuring towards stabilisation (Peitek,
   Hess and Apel, arXiv 2026). The same drift appears as loss of design
   intent across sequential multi-model edits (Suzukino). Iterating without
   an external oracle is therefore no safeguard in itself.

### Safeguard 1: delegate the transformation to a refactoring engine

The strongest and most consistent pattern is "LLM proposes, IDE disposes". It
comes mainly from one research line around Danny Dig and JetBrains Research.
The LLM chooses the refactoring; the IDE's deterministic engine checks its
preconditions, discards invalid candidates and applies the change
mechanically across all affected code.

- **EM-Assist (Extract Method)** filters LLM suggestions with IDE static
  analysis and applies the survivors through IntelliJ's own refactoring. The
  motivation is acceptance: older, non-LLM recommenders "often fail to
  generate refactorings that align with developers' preferences and
  acceptance criteria", while LLM choices are ones developers are "likely to
  accept" (Pomian et al. 2024).
- **The Move Method assistant** combines the LLM with IDE static checks and
  semantic embeddings, which rank target classes. The IDE screens out the
  hallucinations and performs the move (Bellur et al. 2025).
- **RefactoringMirror** works after the fact. It detects the refactorings
  present in an LLM's output and re-applies them with a trusted engine,
  discarding the LLM's text. Liu et al. report that this removed all the
  unsafe cases they observed.
- **Coordinated rename** extends the pattern to a multi-agent setting, in
  which agents propose related renames across files and the developer stays
  in the loop. The authors frame agents as extending a developer's reasoning,
  "not to supplant human involvement" (2026 arXiv preprint).

Behaviour preservation then rests on the engine's established guarantees
rather than on the model. The division of labour is clear: classical engines
are correct but pick refactorings developers do not want, and LLMs pick
refactorings developers want but apply them unreliably. Two limits apply.
None of the records reports a controlled, like-for-like comparison against
direct LLM rewriting. And engines themselves are not perfect: Soares et al.
(IEEE TSE, 2012) show that refactoring preconditions are hard to formalise,
are implemented ad hoc, and that mainstream engines still introduce
compilation errors and behavioural changes. Their remedy is automated program
generation plus behavioural testing of the engines.

### Safeguard 2: compile, test and repair loops

Where no engine supports the refactoring, approaches fall back to the LLM
performing the rewrite, guarded by after-the-fact checks.

- **Multi-agent repair with retrieval.** MANTRA combines retrieval of
  contextual and historical refactoring examples with Developer, Reviewer
  and Repair agents. The Repair agent uses compiler and test feedback in a
  reflection loop, and RefactoringMiner verifies the refactoring type. About
  83% of roughly 700 method-level refactorings compiled and passed tests,
  against single-digit percentages for direct prompting. RefAgent (Oueslati,
  Lamothe and Khomh, ICSE Companion 2026) splits the work into planner,
  generator, compiler and tester agents with tool calls and self-reflection,
  reporting high unit-test pass rates and gains over single-agent baselines.
  RefactorGPT (PeerJ Computer Science, 2025) adds a dedicated "Fixer" agent,
  treating failure of the refactoring step as a routine case to repair.
- **Root-cause-driven refinement.** RefactorAssist uses unit-test failures
  and root-cause analysis to refine the LLM's output in an agentic loop.
- **Execution-aware self-correction.** The SQL work uses execution feedback
  to correct query rewrites (Demir and Tek 2026).
- **Language-specific checks.** For Rust extract, inline and move, where IDE
  assists cover only some operations and behaviour must respect ownership,
  borrowing and lifetimes, a multi-agent workflow checks results with
  compiler diagnostics and tests (2026 arXiv preprint).
- **Multi-sample selection.** Generating several candidates and keeping one
  that passes tests is a cheap, effective defence against stochastic failures
  (Cordeiro et al., TOSEM 2026).

These loops lift success from rare to typical, but their guarantee is only as
strong as the test suite: a refactoring that compiles and passes tests is not
thereby proven to preserve behaviour.

### Safeguard 3: static and formal verification

Static verification mostly appears indirectly, as the precondition checks of
refactoring engines and as compilation gates. Lighter structural checks also
occur: Refactor Flow (Zenodo, 2026) names "semantic drift and lack of formal
verification" as the limits of direct LLM refactoring and adds AST-based
structural validation to LLM-driven legacy modernisation.

Formal equivalence checking fits refactoring well in principle. Regression
verification (Godlin and Strichman, DAC 2009) shows that proving two closely
related program versions equivalent, though undecidable in general, needs no
specification and is often cheaper than functional verification. A
refactoring is exactly such a pair, so its "spec" is simply the original
program. SymDiff (Lahiri et al., 2012) carries this into a language-agnostic
semantic-diff tool for imperative programs.

In practice it verifies LLM rewrites at scale only in narrow domains:

- **Compiler IR.** LLM-VeriOpt (CGO 2026) treats semantic equivalence as a
  prerequisite for LLM-transformed LLVM IR and uses verification as a
  reinforcement-learning signal, noting that LLM output is often "so far away
  from being correct" that repair is hard. A 2026 arXiv preprint builds
  Alive2 into a feedback loop for LLVM IR lazification, enforcing
  correctness externally rather than trusting the model.
- **Regular expressions.** Query4Regex (EACL Findings 2026) uses regex
  transformations because their correctness "can be mathematically
  verified".
- **Dafny.** The Prometheus (Dissect-and-Restore) artifact refactors code
  transiently for verification, then restores it through AST-driven
  restoration, an executable-AST equivalence check, a specification-identity
  check and final re-verification. Its equivalence check is syntactic, a
  cheap gate before the full verifier.

Even mature checkers have built-in limits. Alive2 is a *bounded* translation
validator that unrolls loops only to a bound and can therefore miss bugs; it
trades completeness for freedom from false alarms. Outside formalised
domains, the records turn to empirical equivalence: LASSI-Verify (SC26
Correctness workshop) checks LLM-generated CUDA kernel refactorings through
adaptive empirical verification, and SAFuzzer confirms that LLM-generated,
refactoring-derived code mutators preserve semantics through dynamic
equivalence checking, not proof. No record shows formal equivalence checking
verifying source-level refactorings of general-purpose application code at
scale.

Formal checking and testing therefore fail in complementary ways. Formal
checks need formal semantics, an automatic checker and transformations local
enough for bounded or SMT reasoning. They can miss behaviour beyond a bound,
lack models for heap, I/O and library semantics in mainstream languages, and
give little help with repair. Tests are cheap, broadly applicable and
diagnostic, but miss whatever their inputs do not exercise. The evidence
supports layered gates: syntactic or AST checks, then formal checks where a
checker exists, then differential or dynamic testing everywhere else.

### Safeguard 4: human review and specification

Tests and equivalence checks protect observable behaviour, not design intent.
Re-presenting the design specification at each step is examined as a guard
against intent drift in sequential multi-model refactoring (Suzukino).
Semi-automated, guideline-driven tooling that keeps a human in control
replaced naive LLM rewriting in requirements refactoring (Feneberger and
Plösch 2026), and the coordinated-rename work keeps the developer in the loop
by design. TestHumanizer shows a related constraint: the LLM is confined to a
readability layer (names and structure) over compilable, search-based-
generated tests, explicitly preserving behaviour and compilation validity
(Ouédraogo et al. 2026). Studies of developer conversations with ChatGPT
about refactoring (MSR 2024; CASCON 2025) describe how developers request
refactorings, but do not quantify how far review or tests can be trusted.

### Limits of the evidence

The engine-delegation evidence comes mainly from one research group, with
two tier-1 conference papers and otherwise preprints. No record reports a
head-to-head comparison of engine delegation against compile-test-repair
loops on one benchmark. The proportion of behaviour changes that passing
tests miss is unmeasured in the catalogued literature. Several key results,
including the Liu et al., MANTRA and Cordeiro et al. figures, go beyond the
text of their OpenAlex records and should be confirmed against the full
papers.

## Sources

- [Together We are Better: LLM, IDE and Semantic Embedding to Assist Move Method Refactoring](https://doi.org/10.1109/icsme64153.2025.00046) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme64153.2025.00046
  - openalex_id: W4415746005
  - published: 2025-09-07
  - accessed: 2026-12-18
- [Next-Generation Refactoring: Combining LLM Insights and IDE Capabilities for Extract Method](https://doi.org/10.1109/icsme58944.2024.00034) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme58944.2024.00034
  - openalex_id: W4405602392
  - published: 2024-10-06
  - accessed: 2026-12-18
- [Exploring the potential of general purpose LLMs in automated software refactoring: an empirical study](https://doi.org/10.1007/s10515-025-00500-0) — tier-1 — Automated Software Engineering
  - doi: 10.1007/s10515-025-00500-0
  - openalex_id: W4408077546
  - published: 2025-03-01
  - accessed: 2026-12-18
- [An Empirical Study on the Code Refactoring Capability of Large Language Models](https://doi.org/10.1145/3801158) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/3801158
  - openalex_id: W7134947125
  - published: 2026-11-18
  - accessed: 2026-12-18
- [Exploring ChatGPT’s code refactoring capabilities: An empirical study](https://doi.org/10.1016/j.eswa.2024.123602) — tier-1 — Expert Systems with Applications
  - doi: 10.1016/j.eswa.2024.123602
  - openalex_id: W4392519453
  - published: 2024-03-06
  - accessed: 2026-12-18
- [Refactoring Programs Using Large Language Models with Few-Shot Examples](https://doi.org/10.1109/apsec60848.2023.00025) — tier-1 — Asia-Pacific Software Engineering Conference (APSEC)
  - doi: 10.1109/apsec60848.2023.00025
  - openalex_id: W4393407110
  - published: 2023-12-04
  - accessed: 2026-12-18
- [RefAgent: A Multi-agent LLM-based Framework for Automatic Software Refactoring](https://doi.org/10.1145/3744916.3773153) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3744916.3773153
  - openalex_id: W4416018599
  - published: 2026-04-12
  - accessed: 2026-12-18
- [RefactorGPT: a ChatGPT-based multi-agent framework for automated code refactoring](https://doi.org/10.7717/peerj-cs.3257) — tier-1 — PeerJ Computer Science
  - doi: 10.7717/peerj-cs.3257
  - openalex_id: W4415170355
  - published: 2025-10-14
  - accessed: 2026-12-18
- [HLSRewriter: Efficient Refactoring and Optimization of C/C++ Code with LLMs for High-Level Synthesis](https://doi.org/10.1145/3749986) — tier-1 — ACM Transactions on Design Automation of Electronic Systems
  - doi: 10.1145/3749986
  - openalex_id: W4412960910
  - published: 2026-03-19
  - accessed: 2026-12-18
- [Semi-Automated Requirement Refactoring for INCOSE Guideline Compliance](https://doi.org/10.1109/rew72749.2026.00018) — tier-1 — IEEE International Requirements Engineering Conference Workshops (REW)
  - doi: 10.1109/rew72749.2026.00018
  - openalex_id: W7213411980
  - published: 2026-08-01
  - accessed: 2026-12-18
- [Iterative Cost Optimization in Text-to-SQL: A Self-Correcting LLM System for Safe Query Refactoring](https://doi.org/10.1109/ubmk71847.2026.11745290) — tier-1 — International Conference on Computer Science and Engineering (UBMK)
  - doi: 10.1109/ubmk71847.2026.11745290
  - openalex_id: W7224895012
  - published: 2026-09-01
  - accessed: 2026-12-18
- [How to refactor this code? An exploratory study on developer-ChatGPT refactoring conversations](https://doi.org/10.1145/3643991.3645081) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/3643991.3645081
  - openalex_id: W4401543487
  - published: 2024-04-15
  - accessed: 2026-12-18
- [ChatGPT for Code Refactoring: Analyzing Topics, Interaction, and Effective Prompts](https://doi.org/10.1109/cascon66301.2025.00068) — tier-1 — IEEE International Conference on Collaborative Advances in Software and Computing (CASCON)
  - doi: 10.1109/cascon66301.2025.00068
  - openalex_id: W7125587998
  - published: 2025-11-10
  - accessed: 2026-12-18
- [Regression verification](https://doi.org/10.1145/1629911.1630034) — tier-1 — ACM/IEEE Design Automation Conference (DAC)
  - doi: 10.1145/1629911.1630034
  - openalex_id: W2293092623
  - published: 2009-07-26
  - accessed: 2026-12-18
- [SYMDIFF: A Language-Agnostic Semantic Diff Tool for Imperative Programs](https://doi.org/10.1007/978-3-642-31424-7_54) — tier-1 — Lecture notes in computer science
  - doi: 10.1007/978-3-642-31424-7_54
  - openalex_id: W1545038039
  - published: 2012-01-01
  - accessed: 2026-12-18
- [Alive2: bounded translation validation for LLVM](https://doi.org/10.1145/3453483.3454030) — tier-1 — ACM SIGPLAN Conference on Programming Language Design and Implementation (PLDI)
  - doi: 10.1145/3453483.3454030
  - openalex_id: W3164004581
  - published: 2021-06-18
  - accessed: 2026-12-18
- [LLM-VeriOpt: Verification-Guided Reinforcement Learning for LLM-Based Compiler Optimization](https://doi.org/10.1109/cgo68049.2026.11395239) — tier-1 — Proceedings of the CGO
  - doi: 10.1109/cgo68049.2026.11395239
  - openalex_id: W7131071118
  - published: 2026-01-31
  - accessed: 2026-12-18
- [Query4Regex: Verifiable Regex Transformation through Formal Operations from NL and DSL Queries](https://doi.org/10.18653/v1/2026.findings-eacl.331) — tier-1 — Findings of the Association for Computational Linguistics: EACL
  - doi: 10.18653/v1/2026.findings-eacl.331
  - openalex_id: W7140101613
  - published: 2026-01-01
  - accessed: 2026-12-18
- [Automated Behavioral Testing of Refactoring Engines](https://doi.org/10.1109/tse.2012.19) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2012.19
  - openalex_id: W2019348938
  - published: 2012-04-11
  - accessed: 2026-12-18
- [RefactorAssist: Agentic Refinement for Reliable Code Refactoring](https://doi.org/10.48550/arxiv.2608.00924) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2608.00924
  - openalex_id: W7172388266
  - published: 2026-08-02
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://doi.org/10.48550/arxiv.2503.14340) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2503.14340
  - openalex_id: W4408938525
  - published: 2025-03-18
  - accessed: 2026-12-18
- [From Restructuring to Stabilization: A Large-Scale Experiment on Iterative Code Readability Refactoring with Large Language Models](https://doi.org/10.48550/arxiv.2602.21833) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2602.21833
  - openalex_id: W7131674884
  - published: 2026-02-25
  - accessed: 2026-12-18
- [Multi-Agent Coordinated Rename Refactoring](https://doi.org/10.48550/arxiv.2601.00482) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2601.00482
  - openalex_id: W7118262560
  - published: 2026-01-01
  - accessed: 2026-12-18
- [Multi-Agent Coordinated Method-Level Refactoring of Rust Code](https://doi.org/10.48550/arxiv.2611.29321) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2611.29321
  - openalex_id: W7239419610
  - published: 2026-11-22
  - accessed: 2026-12-18
- [Humanizing Automatically Generated Unit Test Suites with LLM-Based Refactoring](https://doi.org/10.48550/arxiv.2606.28229) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2606.28229
  - openalex_id: W7166539234
  - published: 2026-06-26
  - accessed: 2026-12-18
- [Measuring the Mistakes: Evaluating Code Hallucinations in LLMs](https://doi.org/10.48550/arxiv.2612.12651) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2612.12651
  - openalex_id: W7248879026
  - published: 2026-12-08
  - accessed: 2026-12-18
- [Verified Learning for Compiler Optimization: An LLM-Guided Architecture with Formal Control](https://doi.org/10.48550/arxiv.2609.27214) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2609.27214
  - openalex_id: W7214177293
  - published: 2026-09-23
  - accessed: 2026-12-18
- [ClariTest: An LLM-Based Tool for Context-Aware Test Case Readability Improvement - Utilizing Prompt Structure and RAG-Augmented Large Language Models to Improve the Readability of Generated Test Suites While Preserving Test Semantics](https://openalex.org/W7217123115) — tier-2 — Gothenburg University Publications Electronic Archive (Gothenburg University)
  - openalex_id: W7217123115
  - published: 2026-06-30
  - accessed: 2026-12-18
- [マルチAIによる逐次的コード修正における設計意図の伝達・保持・変容 ― 機能的正当性と設計仕様の乖離に関する5モデル探索的比較実験 ―](https://openalex.org/W7249218174) — tier-2 — PhilPapers (PhilPapers Foundation)
  - openalex_id: W7249218174
  - accessed: 2026-12-18
- [Refactor Flow: AI-Based Semantic-Preserving Code Translation for Legacy Modernization](https://doi.org/10.5281/zenodo.18366975) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.18366975
  - openalex_id: W7125641766
  - published: 2026-01-25
  - accessed: 2026-12-18
- [Prometheus: artifact of "Dissect-and-Restore: AI-based Code Verification with Transient Refactoring"](https://doi.org/10.5281/zenodo.19339225) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.19339225
  - openalex_id: W7143286419
  - published: 2026-03-30
  - accessed: 2026-12-18
- [LASSI-Verify: Adaptive empirical verification of LLM-generated parallel scientific code transformations](https://doi.org/10.5281/zenodo.24704760) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.24704760
  - openalex_id: W7242027834
  - published: 2026-12-01
  - accessed: 2026-12-18
- [Testing Static Analyzers via Semantic-Preserving Mutators Learned from Real-World Refactoring Practice](https://doi.org/10.5281/zenodo.19350076) — tier-2 — Zenodo (CERN European Organization for Nuclear Research)
  - doi: 10.5281/zenodo.19350076
  - openalex_id: W7147059933
  - published: 2026-03-31
  - accessed: 2026-12-18
