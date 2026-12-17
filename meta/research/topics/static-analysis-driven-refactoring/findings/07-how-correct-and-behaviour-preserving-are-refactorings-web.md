---
type: "topic-research"
id: "07-how-correct-and-behaviour-preserving-are-refactorings-web"
title: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
date: "2026-12-18T00:14:44+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe?"
source_profile: "web"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:14:44+00:00"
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

Unchecked LLM refactoring is not behaviour-preserving often enough to trust.
Depending on the task, the model and how correctness is measured, between
about one in ten and several in ten outputs fail to compile, are not the
requested refactoring, or silently change behaviour. Cross-file and compound
refactorings do worst. Passing tests catch most of these failures, but about
a fifth of behaviour-changing refactorings still pass the existing suite.
The safest designs layer their defences:

- The LLM chooses *what* to refactor, and a precondition-checking refactoring
  engine performs the edit. Alternatively, the LLM's edit is detected and
  replayed through an engine.
- Every change must compile, pass a test suite that covers the touched code,
  and be confirmed by a structural detector as the intended refactoring with
  nothing else mixed in.
- Where the stakes justify it, the refactored code is checked against the
  original directly, through differential testing or fuzzing.
- Human review comes last. It is kept tractable by bounding change size and
  giving reviewers executable evidence rather than raw diffs.

No published system gives general source-level LLM refactorings a formal
equivalence guarantee. SMT-based translation validation exists only for
narrower domains, such as compilers.

### How often raw LLM refactorings go wrong

Independent studies agree that raw output is not safe to apply unchecked,
though the rates vary widely.

- **Chat models on real Java refactorings.** Liu et al. gave ChatGPT and
  Gemini 180 real-world refactorings from 20 Java projects. Of 313 proposed
  solutions (176 from ChatGPT, 137 from Gemini), 22 were unsafe, about 7%.
  Eighteen changed semantics and four failed to compile. Examples include a
  null-checked `if` rewritten as a ternary that can throw a null pointer
  exception, and an extracted variable declared inside a `try` block but used
  in its `catch`. Most other suggestions were good: 63.6% of ChatGPT's were
  judged comparable to or better than the human expert's.
- **Hallucinated recommendations.** Up to 76.3% of LLM Extract Method
  suggestions were hallucinations across 1,752 scenarios: 57.4% were invalid
  (they would break compilation or scoping rules) and 18.9% were not useful.
  For Move Method, up to 80% of 2,016 recommendations were hallucinated.
- **Success rates for single-prompt refactoring.** On 703 pure Java
  refactorings, plain GPT prompting produced output that compiled, passed
  tests and was confirmed as the intended refactoring in only 8.7% of cases.
  The multi-agent MANTRA pipeline reached 82.8%. On SWE-Refactor (1,099
  behaviour-preserving Java refactorings), the best single-prompt models
  succeeded on about 40% (DeepSeek-V3 41.6%, GPT-4o-mini 39.9%), and small
  open code models on almost none. An agentic Codex run passed 75.5% of a
  sample overall but only 39.4% of compound refactorings.
- **Smell reduction does not imply correctness.** StarCoder2 reduced code
  smells by 20.1% more than developers did, but its unit-test pass rate was
  low. It improved markedly only with one-shot prompting (+6.15%) and with
  five candidates per input (+28.8%).
- **Multi-file work is the weak point.** On RefactorBench (100 multi-file
  Python tasks), language agents solved 22% of tasks from base instructions,
  against 87% for a time-limited human developer. SWE-Refactor attributes
  most failures to cross-file and compound refactorings, such as methods
  moved into files that do not exist, or compound refactorings done only in
  part. A 2026 study of 1,455 LLM refactoring candidates in 15 Java
  repositories found that 7.3% broke at least one downstream caller, even
  though each candidate looked correct within its own file. For coordinated
  renames, a vanilla LLM editing text reached only 10–17% recall. Between 45%
  and 92% of the files it touched had compile errors.
- **Vendor figure.** CodeScene reports that popular LLMs produced
  functionally correct refactorings in only 37% of cases on real-world code.

### Tests are necessary but overstate correctness

A passing suite is the most common correctness gate, and on its own it is
too weak. Dristi and Dwyer used differential fuzzing to check 3,538 LLM
refactorings from six models on HumanEval, MBPP and APPS. Between 19% and 35%
were not functionally equivalent to the original, depending on the model
(GPT-4o was lowest at 18.6%). Of the non-equivalent refactorings, 20.7%
(HumanEval), 21.7% (MBPP) and 22.4% (APPS) passed every existing test. This
is the roughly one-fifth gap. Prompting the models to return the code
unchanged when they could not refactor safely did not remove it.

More tests did not mean better tests. APPS averages about 21 tests per
problem, against about 8 for HumanEval and 3 for MBPP, yet it missed
non-equivalence at the same rate or slightly worse. The authors suggest that
extra tests repeat the same execution paths rather than probing new
behaviour. The same gap appears at repository scale: 60 of 65 candidates with
conclusive targeted-test results passed, and 50 of those were classified as
high risk. The opposite failure also occurs. SWE-Refactor saw a multi-agent
workflow produce empty methods that compiled and passed the tests but failed
structural verification. Benchmarks therefore exclude refactorings that no
test exercises. SWE-Refactor measured this with JaCoCo coverage.

**Strengthening the suite helps, but no study measures by how much for LLM
refactorings.** No study takes the non-equivalent refactorings that passed,
adds stronger tests, and measures how many still pass. The indirect evidence
is as follows:

- *Mutation-based augmentation is the best-supported route.* EvalPlus used
  LLM-seeded and mutation-based input generation to extend HumanEval's tests
  about 80-fold. The stronger suite exposed many previously undetected wrong
  programs and cut pass@k by 19.3–28.9% across 26 models. That was code
  generation, not refactoring. Because the one-fifth gap was measured against
  the original, weaker HumanEval tests, a suite of this strength would
  plausibly catch much of it.
- *Coverage is a poor target.* Once suite size is controlled for, coverage
  correlates only weakly to moderately with fault detection. Mutant detection
  correlates with real-fault detection better than statement coverage does:
  about 73% of 357 real faults were coupled to mutants. About 17% were coupled
  to none, so even a mutation-adequate suite would plausibly leave some
  behaviour changes undetected. That residual is an analogy from real faults,
  not a measured figure for LLM refactorings.
- *Generated regression tests in refactoring pipelines.* RefAgent runs
  EvoSuite on each class before refactoring and accepts a change only if both
  the developer tests and the generated tests pass. On a manually reviewed
  sample, 91% of the generated tests were correct. The paper does not report
  how many behaviour changes the generated tests caught that the developer
  tests missed. SafeRefactor is the older precedent. It generates tests for
  methods common to the original and refactored programs, runs them on both,
  and found a behaviour change in a JHotDraw refactoring that developers had
  missed. Generated tests encode what the original program does, so they
  detect change but cannot judge intent.
- *Cost at scale.* Meta's ACH generated 9,095 mutants and 571 hardening tests
  across 10,795 Kotlin classes, and engineers accepted 73% of the tests. It
  targets a few concern-specific mutants rather than full mutation adequacy,
  to keep costs down. Equivalent mutants remain a problem: ACH's LLM
  equivalence detector reached 0.79 precision and 0.47 recall, rising to 0.95
  and 0.96 with pre-processing.

The closest work therefore favours checking the refactored code against the
original directly, through differential fuzzing or SafeRefactor-style
differential tests, over relying on a fixed suite alone, however strong.

### Let a refactoring engine make the edit

The most robust pattern splits the work. The LLM chooses the refactoring, its
target and its names. A tested engine checks the preconditions and applies
the edit.

**Engine-backed tools available to agents today.** Rename is universal,
because the Language Server Protocol standardises it. gopls added a
`go_rename_symbol` MCP tool in November 2025. Generic bridges such as
`mcp-language-server` expose `rename_symbol` alongside definition, references,
diagnostics and hover for gopls, rust-analyzer, pyright,
typescript-language-server and clangd. `cclsp` adds safeguards: its rename
refuses to act when a name matches several symbols, a position-based strict
variant resolves the ambiguity, and a dry-run mode previews every change
before anything is written. Kiro exposes VS Code's semantic rename, and a
"smart relocate" that moves a file and rewrites the imports that depend on
it. It lists Extract Method, Inline, Change Signature and Convert to Arrow
Function as planned but not shipped. Outside TypeScript and JavaScript, tool
quality depends on the installed language server. Research tools built on
IntelliJ go further. EM-Assist (Extract Method) and MM-Assist (Move Method)
filter the LLM's proposals through IDE preconditions (variable scope, return
values, side effects, control flow) and execute the chosen proposal as an IDE
refactoring. CoRenameAgent's execution agent cannot edit source at all. It
has five IntelliJ-backed renames, each checked for shadowing and override
conflicts, plus a find-and-replace restricted to comments.

**Evidence that engine execution improves correctness.** No study runs a
controlled head-to-head comparison of tool calls against free-form edits on
the same tasks, but the indirect evidence points one way:

- Filtering through IDE preconditions removed the invalid half of the Extract
  Method suggestions. Recall on 1,752 real refactorings rose to 53.4%,
  against 39.4% for the earlier tool JExtract. Move Method recall improved
  1.7x on a standard benchmark.
- CoRenameAgent reached an F1 of 54.6% (RenasBench) and 48.5%
  (Co-renameBench), and its renames compiled without errors. In one Flink
  example it applied 19 of 24 renames correctly, against 6 of 24 for Claude
  Code editing freely. The vanilla LLM was more *precise* on Co-renameBench
  (71% against 45%). The tool removes errors in *applying* a rename, not in
  *choosing* what to rename.
- CodeStruct replaces line-number and string-match edits with edits on named,
  syntax-checked AST nodes. Pass@1 on SWE-Bench Verified rose by 1.2–5.0%
  across six models, and token use fell by 12–38%. GPT-5-nano's failures to
  produce a valid patch fell from 46.6% to 7.2%.

**Detect-and-reapply.** RefactoringMirror applies the same idea after the
fact. A detector (ReExtractor) diffs the original against the LLM's code.
Custom algorithms recover each refactoring's parameters, and the refactorings
are replayed on the *original* code through IntelliJ's engine. Across the 22
unsafe cases in Liu et al.'s study, three experts found every introduced bug
avoided, with no functional changes or compile errors. Of 35 refactorings, 33
were detected and 32 replayed, about 91%. The paper's 94.3% appears to count
detected refactorings as reapplied. The one that failed was a "replace if-else
with ternary", which IntelliJ cannot perform. The mechanism discards behaviour
changes rather than detecting them: any drift the LLM mixed into its edit is
dropped along with every edit the detector does not recognise. This has three
consequences:

- *Coverage is bounded by the detector's catalogue.* RefactoringMiner
  explained only about 34% of the edits in behaviour-preserving method
  changes. A catalogue extended with 67 operations raised that to about
  77.5%. Guard clauses, library substitutions and algorithm substitutions
  remain hard to decompose, so much of a free-form rewrite would vanish on
  replay.
- *Safe is not the same as useful.* A replayed rename to a meaningless
  identifier still passes.
- *The evidence is thin.* It comes from one small study: Java only, IntelliJ
  only, checked manually by experts.

**Engines are not bug-free.** A study of 518 refactoring-engine bugs in
Eclipse, IntelliJ IDEA and NetBeans found 242 compile errors, 106 crashes and
66 silent behaviour changes. Incorrect transformations were the leading root
cause (165 of 326 bugs with patches). The authors also found 130 new bugs in
current engine versions. Gheyi et al. separately catalogue 100 refactoring
bugs in widely used Java and Python IDEs. Engine execution therefore swaps
the LLM's error rate for the engine's much lower one, but still needs an
oracle. Engines also cover only the operations they implement. Dynamic
references, comments and strings lie outside what they analyse.

### Static and structural verification gates

- **Compile, test and detect.** MANTRA and SWE-Refactor count a refactoring
  as successful only when it compiles, passes the full suite, and is confirmed
  by RefactoringMiner (an AST-based detector) as the intended refactoring with
  no unrelated changes. Each check catches failures the others miss. Of 703
  MANTRA targets, 636 compiled and passed tests, but only 604 were verified
  by RefactoringMiner, and 582 (82.8%) passed both. MANTRA's ablation found
  the reviewer agent, which feeds these checks back to the LLM, to be its
  most valuable component. The detector confirms *which* refactoring was
  performed. It does not detect a semantic change inside a correctly
  detected Extract Method, so behaviour checking still rests on the tests.
- **Purity checking.** PurityChecker, built on RefactoringMiner, marks a
  detected method-level refactoring as pure only if it contains no
  behaviour-altering modifications. It covers eight types, including Extract,
  Inline, Move, Pull Up and Push Down Method, and its repository reports
  about 97–99% precision and 88–90% recall. It could gate LLM output without
  replaying it, but no evaluation on LLM-generated refactorings has been
  published.
- **Feedback loops and multiple candidates.** Feeding compiler and test
  failures back to the model raises final pass rates substantially. Sampling
  several candidates and keeping one that passes the checks is a cheap
  multiplier (+28.8% for StarCoder2 at five candidates).
- **Domain-specific checking models.** CodeScene passes each LLM refactoring
  through a "fact-checking" model trained on more than 100,000 JavaScript
  refactorings with known ground truth. The vendor reports that 98% of the
  refactorings that survive preserve behaviour and improve the code, but not
  how many are rejected. The checker covers only a few code smells in
  JavaScript and TypeScript.
- **Deterministic recipes for mass changes.** For well-defined repetitive
  changes, rules-based OpenRewrite recipes are deterministic. In a small
  vendor test, a recipe made the intended change with 100% accuracy where
  ChatGPT and StarChat-β sometimes did not. The recommended division of
  labour is for AI to help write or target recipes, which are validated
  before use at scale.

### Human review: necessary, often thin, and scalable only with evidence

**At scale, with automated gates first.** Google's LLM-driven migrations
(for example int32 to int64, and JUnit3 to JUnit4) build every changed file
and run its tests, apply an ML repair step to failures, and score several
variants before sending a change to human reviewers and code owners. About
80% of landed modifications in one migration were fully AI-authored, and
about 87% of JUnit migration code was committed unchanged. Humans still had
to revert some changes. Reviewer throughput became the bottleneck, so
generation was throttled.

**In practice, review is often skipped.** In 11,345 refactoring-related pull
requests from coding agents and humans, 59.4% of merged agent refactoring PRs
had no independent review, against 30.9% of human ones. Agent PRs merged in a
mean of about 26 hours, against about 176 hours for human PRs. The authors
read this as "less visible review rather than more efficient review". The
most common reason reviewers rejected an agent refactoring was a logical flaw
in the refactored code. In one case, a PR described as a "safe, incremental
refactoring" contained an unsafe cast that broke an integration test. A
broader study of 9,799 agentic PRs found explicit reviewer involvement in only
15.4% of merged ones. Teams often avoid the review bottleneck by
under-reviewing, and that is how behaviour changes get through.

**How reviewers calibrate trust.** In a survey of 239 practitioners, 64.9%
reported lower initial trust in AI-authored PRs and 61.1% higher evidence
requirements. The share who would block approval under residual uncertainty
rose from 19.4% to 43.9%. Trust cues shifted from the author's track record
to the prompter's expertise and a bounded change size. Reviewers reasoned
through critical cases themselves, inspected tests, ran the code locally and
sometimes partly reimplemented it. The authors recommend that tools expose
provenance, separate generated claims from human-validated evidence, and make
uncertainty visible before approval. A participatory design study with 17
practitioners described reviewing large multi-file LLM changes as "a
trust-calibration problem rather than a diffing problem". It proposes a
workflow that moves from overview to file to snippet, triaged by per-file and
per-line risk. Only practitioners' expectations support it so far: 63%
expected lower review effort. Borg similarly argues that IDEs should wrap LLM
refactoring in trustworthy safeguards and convey calibrated trust to the
developer. The repository-adoption study concludes that LLM refactorings
should be treated as "candidates requiring staged repository-level
verification".

**Reviewer aids that produce evidence.**

- *Refactoring-aware diffs.* RAID annotates a PR with the refactorings a
  detector found. In a three-month field study, the median number of lines a
  reviewer had to inspect fell from 14.5 to 2 for moves, and from 113 to 55
  for extractions. Attention then goes to the remaining edits, where
  LLM-introduced behaviour changes hide.
- *Behavioural differencing.* Testora generates tests for a PR, runs them on
  the old and new versions, and uses the PR's description to classify each
  difference as intended or not. It found 19 regressions, and developers
  confirmed 11 of the 13 reported, at about 12 minutes and under a cent of LLM
  cost per PR. A refactoring's stated intent is "no behaviour change", so it
  fits this approach well. ChangeGuard reached 77.1% precision and 69.5%
  recall on semantics-changing Python changes, against 7.6% recall for the
  projects' own regression tests. It explicitly targets behaviour changes
  from automated refactoring tools.
- *LLM oracles as triage.* Zero-shot foundation models classified 226 known
  Java refactoring bugs with 80.5–93.8% accuracy and produced short
  explanations. The authors present them as a way to flag suspicious changes
  for human inspection, not as a replacement for other checks.

AI-generated review *opinions* carry a risk. In a controlled experiment with
29 expert reviewers, those given LLM-generated reviews anchored on the
flagged locations. They found more low-severity issues but no more
high-severity ones, and saved no time. Aids that produce evidence, such as
behavioural diffs or a split between refactoring and logic edits, are better
placed than aids that produce opinions.

The evidence points to three practices: keep AI refactoring changes small,
separate the behaviour-preserving part from the rest mechanically, and attach
executable evidence of equivalence before a human looks at the change. The
reviewer then judges that evidence and the flagged remainder, which scales
better than reading every line. No study has yet measured how much this
combination reduces review time or missed defects on real agent refactoring
PRs.

### Gaps in the evidence

- No controlled comparison of engine-backed tool calls against free-form
  edits on the same refactoring tasks.
- No measurement of how much mutation-based or generated tests close the
  one-fifth gap for LLM refactorings.
- Detect-and-reapply has been evaluated on only one small Java study.
  Purity checking has not been evaluated on LLM output.
- No formal equivalence guarantee exists for general source-level LLM
  refactoring.
- Several headline figures come from vendors: CodeScene's 37% and 98%, and
  Moderne's recipe comparison.

## Sources
- [An Empirical Study on the Potential of LLMs in Automated Software Refactoring (Liu et al.)](https://arxiv.org/abs/2411.04444) — tier-2 — arxiv.org
  - doi: 10.1007/s10515-025-00500-0
  - published: 2024-11-07
  - accessed: 2026-12-18
- [An Empirical Study on the Potential of LLMs in Automated Software Refactoring (RefactoringMirror)](https://arxiv.org/html/2411.04444v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [A Differential Fuzzing-Based Evaluation of Functional Equivalence in LLM-Generated Code Refactorings](https://arxiv.org/html/2602.15761) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Together We Go Further: LLMs and IDE Static Analysis for Extract Method Refactoring (Pomian et al.)](https://arxiv.org/html/2401.15298v2) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Together We Go Further: LLMs and IDE Static Analysis for Extract Method Refactoring (EM-Assist)](https://arxiv.org/abs/2401.15298) — tier-2 — arxiv.org
  - published: 2024-01-27
  - accessed: 2026-12-18
- [Together We Are Better: LLM, IDE and Semantic Embedding to Assist Move Method Refactoring (MM-Assist)](https://arxiv.org/abs/2503.20934) — tier-2 — arxiv.org
  - published: 2025-03-26
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration (Xu et al.)](https://arxiv.org/abs/2503.14340) — tier-2 — arxiv.org
  - published: 2025-03-18
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/html/2503.14340v2) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring (Xu, Yang and Chen)](https://arxiv.org/html/2602.03712v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [RefactorBench: Evaluating Stateful Reasoning in Language Agents Through Code (Gautam et al.)](https://arxiv.org/abs/2503.07832) — tier-2 — arxiv.org
  - published: 2025-03-10
  - accessed: 2026-12-18
- [When LLM-Generated Refactorings Ripple: An Empirical Study of Repository Adoption Readiness (Waseem, Ahmad and Abrahamsson)](https://arxiv.org/abs/2610.24790) — tier-2 — arxiv.org
  - published: 2026-10-17
  - accessed: 2026-12-18
- [An Empirical Study on the Code Refactoring Capability of Large Language Models (Cordeiro, Noei and Zou)](https://arxiv.org/abs/2411.02320) — tier-2 — arxiv.org
  - published: 2024-11-04
  - accessed: 2026-12-18
- [Evaluating the Effectiveness of Small Language Models in Detecting Refactoring Bugs (Gheyi, Ribeiro and Oliveira)](https://arxiv.org/abs/2502.18454) — tier-2 — arxiv.org
  - published: 2025-02-25
  - accessed: 2026-12-18
- [An Empirical Study of Refactoring Engine Bugs](https://arxiv.org/html/2409.14610v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [How Much Can a Behavior-Preserving Changeset Be Decomposed into Refactoring Operations?](https://arxiv.org/html/2508.11993v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [PurityChecker (RefactoringMiner fork)](https://github.com/pedramnoori/RefactoringMiner) — tier-3 — github.com
  - accessed: 2026-12-18
- [Is Your Code Generated by ChatGPT Really Correct? Rigorous Evaluation of Large Language Models for Code Generation (EvalPlus)](https://arxiv.org/abs/2305.01210v3) — tier-2 — arxiv.org
  - published: 2023-05-02
  - accessed: 2026-12-18
- [Coverage is not strongly correlated with test suite effectiveness](https://doi.org/10.1145/2568225.2568271) — tier-1 — Proceedings of the 36th International Conference on Software Engineering
  - publisher: ACM
- [Are mutants a valid substitute for real faults in software testing?](https://doi.org/10.1145/2635868.2635929) — tier-1 — Proceedings of the 22nd ACM SIGSOFT International Symposium on Foundations of Software Engineering
  - publisher: ACM
- [RefAgent: A Multi-agent LLM-based Framework for Automatic Software Refactoring](https://arxiv.org/html/2511.03153) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Mutation-Guided LLM-based Test Generation at Meta](https://arxiv.org/abs/2501.12862) — tier-2 — arxiv.org
  - published: 2025-01-22
  - accessed: 2026-12-18
- [Making Program Refactoring Safer (SafeRefactor)](https://www.microsoft.com/en-us/research/?p=684657) — tier-2 — microsoft.com
  - published: 2010-08-01
  - accessed: 2026-12-18
- [Multi-Agent Coordinated Rename Refactoring (CoRenameAgent)](https://arxiv.org/html/2601.00482v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Refactoring made right: how program analysis makes AI agents safe and reliable](https://kiro.dev/blog/refactoring-made-right/) — tier-2 — kiro.dev
  - accessed: 2026-12-18
- [CODESTRUCT: Code Agents over Structured Action Spaces](https://arxiv.org/abs/2604.05407) — tier-2 — arxiv.org
  - published: 2026-04-07
  - accessed: 2026-12-18
- [gopls/internal/mcp: add go_rename_symbol MCP tool](https://go.googlesource.com/tools/+/102c174c52da132ec9067c93645d017c49b0c2d3) — tier-1 — go.googlesource.com
  - accessed: 2026-12-18
- [mcp-language-server](https://github.com/isaacphi/mcp-language-server) — tier-3 — github.com
  - accessed: 2026-12-18
- [cclsp README](https://cdn.jsdelivr.net/gh/ktnyt/cclsp@main/README.md) — tier-3 — cdn.jsdelivr.net
- [How is Google using AI for internal code migrations? (Nikolov et al.)](https://arxiv.org/html/2501.06972v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Trust Calibration in IDEs: Paving the Way for Widespread Adoption of AI Refactoring (Borg)](https://arxiv.org/abs/2412.15948) — tier-2 — arxiv.org
  - published: 2024-12-20
  - accessed: 2026-12-18
- [Trust-Calibrated Code Review: A Participatory Design Study of Review Workflows for LLM-Generated Multi-File Changes](https://arxiv.org/abs/2606.01969) — tier-2 — arxiv.org
  - published: 2026-06-01
  - accessed: 2026-12-18
- [Plausible Is Not Enough: Trust and Evidence in AI-Authored Pull Request Review](https://arxiv.org/abs/2610.21144) — tier-2 — arxiv.org
  - published: 2026-10-15
  - accessed: 2026-12-18
- [How AI Agents Refactor, and How We Perceive It](https://arxiv.org/abs/2612.17282) — tier-2 — arxiv.org
  - published: 2026-12-10
  - accessed: 2026-12-18
- [Why Are Agentic Pull Requests Merged or Rejected? An Empirical Study](https://arxiv.org/abs/2605.22534) — tier-2 — arxiv.org
  - published: 2026-05-21
  - accessed: 2026-12-18
- [RAID: Tool Support for Refactoring-Aware Code Reviews](https://arxiv.org/abs/2103.11453) — tier-2 — arxiv.org
  - published: 2021-03-21
  - accessed: 2026-12-18
- [Testora: Using Natural Language Intent to Detect Behavioral Regressions](https://arxiv.org/abs/2503.18597) — tier-2 — arxiv.org
  - published: 2025-03-24
  - accessed: 2026-12-18
- [ChangeGuard: Validating Code Changes via Pairwise Learning-Guided Execution](https://arxiv.org/abs/2410.16092) — tier-2 — arxiv.org
  - published: 2024-10-21
  - accessed: 2026-12-18
- [Foundation Models as Oracles for Refactoring Correctness Detection](https://arxiv.org/abs/2605.02096) — tier-2 — arxiv.org
  - published: 2026-05-03
  - accessed: 2026-12-18
- [Deep Learning-based Code Reviews: A Paradigm Shift or a Double-Edged Sword?](https://arxiv.org/abs/2411.11401) — tier-2 — arxiv.org
  - published: 2024-11-18
  - accessed: 2026-12-18
- [AI-generated code refactoring (CodeScene blog)](https://codescene.com/blog/ai-generated-code-refactoring) — tier-3 — codescene.com
  - accessed: 2026-12-18
- [How to use generative AI for automating code remediation at scale (Moderne blog)](https://moderne.ai/blog/generative-ai-for-automating-code-remediation-at-scale) — tier-3 — moderne.ai
  - published: 2023-07-21
  - accessed: 2026-12-18
