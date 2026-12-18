---
type: "topic-research"
id: "06-what-workflow-shapes-do-refactoring-recommendation-systems-web"
title: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
date: "2026-12-18T00:14:44+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?"
source_profile: "web"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:14:44+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice?

## Question

What workflow shapes do refactoring recommendation systems and technical-debt
prioritisation approaches use, from detection through recommendation and
planning to application, and how are they adopted in practice?

## Findings

### The overall shape

Research and industrial practice point to the same end-to-end workflow:

**detect → filter and prioritise → recommend in small, reviewable units →
deliver inside code review or as owner-routed pull requests → apply and
validate with automated builds and tests → guard against reintroduction and
learn from accept/reject feedback.**

Academic work frames refactoring as a staged pipeline: detect opportunities
(code smells, anti-patterns, architectural smells), recommend specific
refactorings, schedule them, apply the transformation, and verify that
behaviour is preserved. A review of 3,183 refactoring papers covering three
decades names these stages as the field's open challenges. Effort is uneven:
most research goes into detection and recommendation, and much less into
scheduling or applying refactorings inside a real team's workflow. Industry
has filled in the later stages. In practice, a workflow succeeds or fails on
two things: where its output enters the developer's day, and whether it
suppresses noise and blocks regressions afterwards.

### Detection and prioritisation

**Prioritisation criteria are fragmented.** A systematic review of
technical-debt prioritisation (Lenarduzzi, Besker, Taibi, Martini and Arcelli
Fontana) finds many approaches, each optimising different criteria. The
factors they measure capture only a small part of what practitioners weigh,
there is "no consensus on what are the important factors and how to measure
them", and empirically validated tools are lacking. The authors call the
research base preliminary.

**Change-frequency weighting is the approach practitioners have taken up
most.** CodeScene's hotspot workflow ranks files by how often they change and
overlays a 1–10 Code Health score based on complexity and smells. Files that
are both unhealthy and frequently changed become refactoring targets, and
coupling and developer fragmentation narrow the list further. The vendor says
prioritised hotspots are about 2–3% of the code but receive 11–16% of commits,
and that the top hotspots account for 25–70% of reported defects. These are
the vendor's own figures. Teams use the ranking to plan redesigns, to budget
extra time and testing for risky changes, and to focus exploratory testing.
In this model, "application" means human planning, not automated change. A
2026 industrial multi-case study proposes "technical-debt friction" as an
additional signal alongside code health, hotspots and coupling. In
practitioner walkthroughs, friction often matched known problem areas and
files that later received maintenance work, but its value depended heavily on
context. That supports reading prioritisation output as decision support
alongside team knowledge.

**How strong is the evidence for change-frequency weighting?** It falls into
three layers, each thinner than the last.

1. *Change history predicts where defects are.* Nagappan and Ball found that
   relative churn (normalised by size and time span) separated fault-prone
   Windows Server 2003 binaries with 89.0% accuracy, while absolute churn
   predicted poorly. Nagappan, Zeller, Zimmermann, Herzig and Murphy found that
   "change bursts" were the best predictors of defect-prone Windows Vista
   components, with precision and recall above 90%, beating complexity metrics
   and organisational structure. How churn is normalised and timed matters
   more than how much there is.
2. *Low-quality code costs more where it changes, but the evidence is
   correlational.* Palomba et al. studied 395 releases of 30 projects and found
   smelly classes more change-prone and fault-prone than clean ones. Secondary
   summaries say removing smells reduced change-proneness but did little for
   fault-proneness. That nuance is not in the abstract and is unverified.
   Tornhill and Borg's "Code Red" study of 39 proprietary codebases found 15
   times more defects in low-quality code, 124% longer issue resolution, and
   maximum cycle times nine times longer. A follow-up (Borg, Pruvost, Mones and
   Tornhill) found increasing, not diminishing, returns at the high-quality
   end, and recommends keeping smells out of high-churn files. Both studies are
   observational, compare different files rather than the same file before and
   after refactoring, and use the vendor's proprietary metric, by authors
   linked to the vendor. The widely quoted "4% of code, 72% of defects" figure
   is a single-project anecdote.
3. *Direct evidence that refactoring hotspots pays off is scarce and mixed.*
   Kim, Zimmermann and Nagappan's Windows 7 field study found that modules
   refactored by a dedicated team had significantly fewer inter-module
   dependencies and post-release defects. The extended version is more
   cautious: heavily refactored modules also grew more, and refactoring impact
   "requires multidimensional assessment". Those modules were chosen by the
   team, not by a hotspot ranking. Nayebi, Cai, Kazman et al. tracked one
   healthcare product through an architectural-debt analysis based partly on
   revision history, a refactoring it motivated, and a follow-up analysis. They
   report significantly better maintainability, but no defect or delivery
   figures.

Refactoring also carries risk of its own. A differentiated replication across
103 systems found that some refactoring types, such as pull-up method, often
induce bugs. A 2025 longitudinal study of 27,450 refactorings found refactored
code less bug-prone overall, but refactorings mixed with other edits in the
same commit were often bug-prone. The change signal is noisy too: an MSR 2026
study of 91 GitHub repositories found that line-level hotspots are dominated
by pinned version bumps (26%), long-line edits (17%) and formatting ping-pong
(9%), and that bots made 74% of hotspot edits. Raw change frequency therefore
needs cleaning before it is used as a weight.

Overall, hotspot weighting is a sound triage heuristic for where defects and
effort concentrate. No study found shows, prospectively or against a control
group, that refactorings chosen by hotspot ranking reduce defects or delivery
effort more than refactorings chosen another way. Each refactoring still needs
before-and-after validation.

### Recommendation: batch, interactive, or delivered as changes

Three recommendation shapes recur:

1. **Batch, fully automated.** A detector or search-based optimiser, often
   multi-objective (for example NSGA-II balancing quality against effort or
   semantic preservation), produces a complete refactoring sequence that a
   developer accepts or rejects as a whole.
2. **Interactive and feedback-driven.** Recommendations are ranked and shown
   one at a time. The developer approves, modifies or rejects each one, that
   feedback re-ranks the rest, and the search re-runs after enough changes.
   Alizadeh, Kessentini et al. report that this significantly outperformed
   four batch search-based techniques and one fully automated tool across
   eight open-source systems. It is the main empirical case for a human in the
   loop at recommendation time.
3. **Delivered as changes.** A bot or agent turns each recommendation into a
   pull request in the team's normal review flow.

LLM-based agents have moved the third shape to a standard loop: **plan →
generate → compile/test feedback → human review**. RefAgent splits the work
into planner, generator, compiler and tester agents. The planner uses
dependency analysis and metrics. The tester runs existing tests plus
EvoSuite-generated ones and feeds failures back. Across eight Java projects it
reports a median 90% test pass rate and 52.5% smell reduction, and much higher
compilation and test success than a single-agent baseline. MANTRA works at
method level, using retrieval-augmented context and collaborating agents. It
reached compile-and-pass for 82.8% of 703 pure refactorings, against 8.7% for
raw GPT, and 37 professional developers judged its output about as readable
and reusable as human refactorings.

The weak point is the validation oracle. A differential-fuzzing study found
that 19–35% of LLM-generated refactorings across six models were functionally
non-equivalent, and about 21% of those still passed the existing test suites.
A compile-and-test gate therefore overstates behaviour preservation.

### Application at scale: sharded, owner-routed change pipelines

When a refactoring spans a whole codebase, application becomes an explicit
change-management process. Google's large-scale change (LSC) process has four
phases:

1. **Authorisation.** A short design document reviewed by API owners and an
   oversight committee.
2. **Change creation.** Automated tooling generates the change, historically
   with ClangMR-style AST transformations. The change is kept re-runnable, so
   it can be regenerated after merge conflicts or as users slip back into old
   patterns, and it is formatted to read like human-written code.
3. **Sharding and submission.** The Rosie platform splits the change along
   project and ownership boundaries, routes each shard to a reviewer or to a
   global approver who checks expected shards with pattern tooling and looks
   closely at anomalies, and runs each shard through CI on the affected tests.
4. **Cleanup.** Preventing the old pattern from coming back.

Google's LLM-assisted migrations keep this shape and add an expert-seeded
discovery step. Code Search, Kythe reference-chasing and AST/regex/LLM filters
find candidate files. A fine-tuned Gemini model generates several variants per
group of files. Each candidate is built and tested, with an ML repair step for
failures. A human reviews the result "like any other code", and LSC tooling
shards it to code owners. In the JUnit3-to-JUnit4 migration, about 87% of
AI-generated code was committed unchanged, and review throughput became the
bottleneck. Across 39 migrations in twelve months, three developers completed
the work, the LLM produced about 74% of the submitted changes, and developers
estimated a 50% time saving. That figure is self-reported.

Adyen's OpenRewrite rollout shows the same shape at a smaller company, with a
**baseline-then-enforce** step added. An early CI bot that applied whole
recipes to any touched file produced unrelated rewrites and patches people
ignored. The team concluded that "you can't cleanly enforce a standard on new
code until the existing baseline already meets it". The revised workflow uses
a compliance service. A background agent applies one recipe per module and
opens a small merge request, usually under five files. The recipe is enabled
in that module's CI only once the module is compliant. A merge request closed
without merging is treated as a sign the recipe needs more work. With
meta-review of new recipes, auto-merge on approval, and muting of secondary AI
reviewers and strict lint rules on these merge requests, the service produced
over 4,000 automated merge requests in two months at a steady 70% merge rate,
with median review turnaround under two hours.

### Keeping the recommendation stream trusted

Recommendations lose their audience if noise builds up. Tools stop showing a
finding for one of four reasons:

- **The finding predates a baseline or falls outside a new-code window.**
  SonarQube separates new code from overall code. New code can be defined by
  version, by a number of days (default 30, maximum 90), by a specific
  analysis, or by a reference branch. Its default quality gate applies only to
  new code, and pull-request analysis reports only changed lines. Under the
  days-based definition, an issue nobody acts on simply ages out of the gate's
  attention. PHPStan and ESLint instead commit baseline files. PHPStan keys
  entries by message, path and count, not line number. ESLint records counts
  per file and rule, covers only error-level rules, and is meant to run after
  `--fix`. If a file goes over its recorded count, all of that file's
  violations for the rule are reported again. Both tools report stale entries,
  PHPStan as unmatched ignores and ESLint by exiting non-zero until
  `--prune-suppressions` is run. Baselines can therefore only shrink. PHPStan
  states that "the life goal of a baseline file is to not exist".
- **The finding matches a recorded dismissal.** GitHub code scanning records a
  reason and optional comment with each dismissal and applies it across
  branches. That memory depends on fingerprinting. In one documented case, a
  non-semantic edit changed an alert's line-hash fingerprint, so a "won't fix"
  decision was lost and the alert reopened. Research treats tracking warnings
  across revisions as its own problem: precise tracking lets review and CI show
  only recent, actionable warnings.
- **Its rule has been tuned or retired after "not useful" feedback.** Google's
  Tricorder shows results as code-review comments, each with a "Not useful"
  button that files a bug against the analyser's author. New checks must have
  under 10% effective false positives, meaning warnings developers take no
  action on. Checks that keep drawing complaints without improving are
  disabled, and the overall effective false-positive rate is reported as just
  under 5%. Google removed per-user customisation because it "resulted in
  hidden bugs and suppressing feedback", so feedback goes to the rule's owner
  rather than into private suppression.
- **A learned filter predicts it will not be acted on.** A survey of 51
  machine-learning studies on actionable-warning identification describes a
  common dataset → preprocess → model → evaluate pipeline. Semgrep Assistant's
  noise filter hides findings it judges false positives from developer views,
  removing about 20% of findings. It keeps them in a separate auditable view,
  and turns past triage decisions into reusable "memories". Its reported 92–96%
  agreement rates are vendor figures.

The mechanisms that keep noise low over time share three features: stale
exceptions are detected and pruned, every decision carries a reason and an
owner, and hidden findings stay available for audit. The main risks are
fragile fingerprints, which make dismissed findings reappear, and baselines
regenerated to absorb new debt.

### Guarding against reintroduction

Google's account treats backsliding after an LSC as expected. Its causes are
copy-paste from old examples, long-lived changes that land late, and old
habits. Deprecation warnings "can help prevent new uses, but rarely lead to
migration of existing systems", so a guard protects migrated code but does not
replace the migration. Five guard families recur:

1. **Hard ban after a full cleanup.** Google's Clang and Error Prone teams run
   a new check across the codebase, apply the fixes as a sharded LSC, and only
   then enable it as a compiler error. They avoid warnings, which developers
   ignored. They describe this as ratcheting quality "one small step at a time,
   without regressions", and reserve it for checks with no effective false
   positives. .NET's BannedApiAnalyzers (RS0030) gives the same declarative
   ban. It is a warning by default, and teams raise its severity to break the
   build.
2. **Review-time diagnostics on changed lines.** Tricorder flags new uses of
   deprecated symbols during review. Error Prone and clang-tidy findings are
   limited to changed lines. Reviewers typically withhold approval until
   "Please fix" comments are resolved, so review approval is the enforcement
   point. Semgrep's remediation policy lets a custom rule either block merge
   and comment, or only comment.
3. **Dependency allowlists.** Bazel visibility restricts a deprecated target to
   its current dependents, so any new dependency fails the build. Google
   periodically prunes these lists as dependents migrate.
4. **Ratchets.** Notion keeps a TSV file of allowed violation counts per file
   and rule. It moved from JSON to reduce merge conflicts. A custom ESLint
   processor downgrades errors to warnings within the allowance, pre-commit
   hooks lower counts automatically, CI blocks increases, and any rise needs
   explicit approval. Notion also runs the autofixer when a rule ships, so the
   ratchet holds only complex cases, and notes that a bare codemod cannot stop
   recurrence without a lint rule. Betterer generalises this with a committed
   results file that is reviewed like a snapshot, plus `precommit`, `ci` and
   `merge` commands.
5. **Frozen violation stores and baselines.** ArchUnit's `FreezingArchRule`
   records existing violations and fails on new ones. Apache Flink requires
   such rules to be frozen, and makes recording a new violation a deliberate,
   reviewable refreeze-and-commit step. PHPStan's baseline lets teams raise
   rule levels while checking only new and changed code.

Shopify shows a weaker variant, a floor rather than a ratchet. Custom RuboCop
cops require a minimum Sorbet strictness sigil on every file, and Sorbet runs
on every pull request. The sources do not say whether this stops an
individual file from being downgraded.

These guards sit at four points, often combined: compiler or build, which is
hardest to bypass; code review, scoped to changed lines; pre-commit, which
keeps baselines in step with fixes; and the CI merge gate, which fails on
anything beyond the committed baseline. The common design is a committed,
reviewable record of tolerated debt that can only shrink without approval,
paired with automated fixes for everything mechanical. Where cleanup can be
completed, the record disappears and the check becomes a hard error. A limit
remains: diff-scoped checks do not see code nobody edits. Most of the evidence
here is practitioner or vendor documentation rather than controlled
comparison.

### Adoption in practice

The clearest lesson from industry is that **recommendations get acted on when
they arrive inside an existing workflow step at the moment of change, and get
ignored when they come as a separate list.**

- **Facebook.** Infer and Zoncolan run on every code modification and take
  part in code review as bots. Over 100,000 Infer-reported issues were fixed
  before reaching production. Facebook's account contrasts a fix rate of
  roughly 70% at diff time with close to 0% for an earlier offline batch of
  bug lists. This is a single-company report, not a controlled study.
- **Google.** Tricorder grew out of failed attempts to surface FindBugs results
  in batch. Most engineers now use the platform daily and fix many flagged
  issues voluntarily before commit, helped by the "not useful" feedback loop.
- **IDE refactoring tools.** Murphy-Hill, Parnin and Black found automated
  refactoring tools used for only about 11% (Eclipse) and 9% (Mylyn) of
  refactorings. Developers mostly refactor by hand, mixed in with other
  edits, so offering a correct automated transformation is not enough on its
  own.
- **Refactoring bots.** In a 41-day deployment, developers found a refactoring
  bot helpful and not disruptive, and reviewed its changes no more critically
  than human ones. But only a few team members felt responsible for it, so
  its pull requests could sit unreviewed. Ownership and reviewer routing,
  which Rosie handles at Google, is the recurring bottleneck.
- **Coding agents.** Agent-authored refactoring pull requests merge at roughly
  70–87%, similar to human pull requests:
  - 73.5% of 438 Python refactoring pull requests merged.
  - 71.5% of 33,596 agentic pull requests of all task types merged.
  - 86.9% of 12,256 Java pull requests containing refactorings merged.
  - Per-agent acceptance ranged from 55% to 86%, against a human baseline of
    82.6%.

  Per-agent figures are confounded by sample size, because Codex dominates the
  corpora. Agents state a refactoring intent in only 26.1% of commits, favour
  low-level edits such as renames and type changes, and leave the median smell
  count unchanged.

A high merge rate is not evidence of careful review. 54% of merged Python
refactoring pull requests with usable lint output added at least one new
Pylint issue. Only 1,501 of 6,819 accepted agentic pull requests received any
review comment. Most rejections carry no stated reason, and in one sample of
600 rejections, reviewer abandonment (38%) and duplicates (23%) far
outnumbered CI or test failures (17%). Rejected pull requests are larger and
touch more files, and each additional failed CI check lowers the odds of
merging by about 15%. Merging tracks review attention, small change size and
green CI more than verified behaviour preservation.

### Conclusion

The workflows that succeed in practice share these features:

- prioritisation weighted by change activity and ownership, with noisy churn
  cleaned out and team judgement applied
- recommendations cut into small, attributable units
- delivery at diff or review time, or as owner-routed pull requests
- validation through builds and tests, ideally backed by stronger equivalence
  checks
- noise kept down through baselines, durable dismissals and rule-level
  feedback
- regressions blocked by ratchets or hard bans once cleanup is done

Workflows that skip prioritisation or feedback, or that deliver findings as
batch reports outside the change flow, show the weakest uptake. The main gaps
in the evidence are that no study prospectively validates hotspot-chosen
refactorings, and that agent-generated refactorings lack strong equivalence
oracles.

## Sources

- [30 Years of Software Refactoring Research: A Systematic Literature Review](https://arxiv.org/abs/2007.02194) — tier-2 — arxiv.org
  - published: 2020-07-04
  - accessed: 2026-12-18
- [An Interactive and Dynamic Search-Based Approach to Software Refactoring Recommendations](https://doi.org/10.1109/TSE.2018.2872711) — tier-1 — IEEE Transactions on Software Engineering
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Technical Debt Prioritization: State of the Art. A Systematic Literature Review](https://arxiv.org/abs/1904.12538) — tier-2 — arxiv.org
  - published: 2019-04-29
  - accessed: 2026-12-18
- [Prioritize technical debt (CodeScene blog)](https://codescene.com/blog/prioritize-technical-debt/) — tier-3 — codescene.com
  - accessed: 2026-12-18
- [Technical Debt Friction for Maintenance Prioritization: An Industrial Multi-Case Study](https://arxiv.org/abs/2607.01850) — tier-2 — arxiv.org
  - published: 2026-07-02
  - accessed: 2026-12-18
- [Use of Relative Code Churn Measures to Predict System Defect Density](https://microsoft.com/en-us/research/?p=151819) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2005-05-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [Change Bursts as Defect Predictors](https://www.microsoft.com/en-us/research/publication/change-bursts-as-defect-predictors/) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2010-11-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [On the diffuseness and the impact on maintainability of code smells: A large scale empirical investigation](https://repository.tudelft.nl/record/uuid:230f66ba-8c64-410e-899a-fcbeb9b8f190) — tier-2 — repository.tudelft.nl
  - published: 2017
  - accessed: 2026-12-18
- [Code Red: The Business Impact of Code Quality -- A Quantitative Study of 39 Proprietary Production Codebases](https://arxiv.org/abs/2203.04374) — tier-2 — arxiv.org
  - published: 2022-03-08
  - accessed: 2026-12-18
- [Increasing, not Diminishing: Investigating the Returns of Highly Maintainable Code](https://arxiv.org/abs/2401.13407) — tier-2 — arxiv.org
  - published: 2024-01-24
  - accessed: 2026-12-18
- [A Field Study of Refactoring Challenges and Benefits](https://www.microsoft.com/en-us/research/?p=163533) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2012-11-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [An Empirical Study of Refactoring Challenges and Benefits at Microsoft](https://www.microsoft.com/en-us/research/?p=167039) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2014-07-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [A Longitudinal Study of Identifying and Paying Down Architectural Debt](https://arxiv.org/abs/1811.12904) — tier-2 — arxiv.org
  - published: 2018-11-30
  - accessed: 2026-12-18
- [On the Relationship between Refactoring Actions and Bugs: A Differentiated Replication](https://arxiv.org/abs/2009.11685) — tier-2 — arxiv.org
  - published: 2020-09-24
  - accessed: 2026-12-18
- [Assessing the Bug-Proneness of Refactored Code: A Longitudinal Multi-Project Study](https://arxiv.org/abs/2505.08005) — tier-2 — arxiv.org
  - published: 2025-05-12
  - accessed: 2026-12-18
- [Source Code Hotspots: A Diagnostic Method for Quality Issues](https://arxiv.org/abs/2602.13170) — tier-2 — arxiv.org
  - doi: 10.1145/3793302.3793334
  - published: 2026-02-13
  - accessed: 2026-12-18
- [RefAgent: A Multi-agent LLM-based Framework for Automatic Software Refactoring](https://arxiv.org/abs/2511.03153v1) — tier-2 — arxiv.org
  - published: 2025-11-05
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/abs/2503.14340) — tier-2 — arxiv.org
  - published: 2025-03-18
  - accessed: 2026-12-18
- [A Differential Fuzzing-Based Evaluation of Functional Equivalence in LLM-Generated Code Refactorings](https://arxiv.org/html/2602.15761) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Software Engineering at Google, Chapter 22: Large-Scale Changes](https://abseil.io/resources/swe-book/html/ch22.html) — tier-2 (also tier-1) — abseil.io
  - accessed: 2026-12-18
- [Migrating Code At Scale With LLMs At Google](https://arxiv.org/abs/2504.09691) — tier-2 — arxiv.org
  - doi: 10.1145/3696630.3728542
  - published: 2025-04-13
  - accessed: 2026-12-18
- [How is Google using AI for internal code migrations?](https://arxiv.org/html/2501.06972v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [How we automated code modernization with OpenRewrite](https://www.adyen.com/knowledge-hub/how-we-automated-code-modernization-with-openrewrite) — tier-2 — adyen.com
  - published: 2026-08-20
  - updated: 2026-08-20
  - accessed: 2026-12-18
- [About new code (SonarQube Server documentation)](https://docs.sonarsource.com/sonarqube-server/user-guide/about-new-code) — tier-1 — docs.sonarsource.com
  - published: 2026-10-27
  - updated: 2026-12-08
  - accessed: 2026-12-18
- [The Baseline (PHPStan user guide)](https://phpstan.org/user-guide/baseline) — tier-1 — phpstan.org
  - accessed: 2026-12-18
- [Bulk suppressions (ESLint documentation)](https://eslint.org/docs/head/use/suppressions) — tier-1 — eslint.org
  - accessed: 2026-12-18
- [Resolving code scanning alerts (GitHub Docs)](https://docs.github.com/en/code-security/how-tos/manage-security-alerts/manage-code-scanning-alerts/resolve-alerts) — tier-1 — docs.github.com
  - accessed: 2026-12-18
- [github/codeql-action issue 986: alert fingerprints and lost dismissals](https://github.com/github/codeql-action/issues/986) — tier-3 — github.com
  - accessed: 2026-12-18
- [Tracking the Evolution of Static Code Warnings: the State-of-the-Art and a Better Approach](https://arxiv.org/abs/2210.02651) — tier-2 — arxiv.org
  - published: 2022-10-06
  - accessed: 2026-12-18
- [Software Engineering at Google, Chapter 20: Static Analysis](https://abseil.io/resources/swe-book/html/ch20.html) — tier-2 — abseil.io
  - accessed: 2026-12-18
- [Machine Learning for Actionable Warning Identification: A Comprehensive Survey](https://arxiv.org/abs/2312.00324v2) — tier-2 — arxiv.org
  - published: 2023-12-01
  - accessed: 2026-12-18
- [Announcing an AI AppSec engineer that users agree with 95% of the time](https://semgrep.dev/blog/2025/announcing-ai-noise-filtering-and-triage-memories) — tier-2 — semgrep.dev
  - published: 2025-01-22
  - accessed: 2026-12-18
- [Software Engineering at Google, Chapter 15: Deprecation](https://abseil.io/resources/swe-book/html/ch15.html) — tier-1 — abseil.io
  - accessed: 2026-12-18
- [Lessons from Building Static Analysis Tools at Google](https://doi.org/10.1145/3188720) — tier-1 — Communications of the ACM
  - publisher: Association for Computing Machinery (ACM)
- [Lessons from Building Static Analysis Tools at Google](https://research.google/pubs/lessons-from-building-static-analysis-tools-at-google/) — tier-1 — research.google
  - published: 2018
  - accessed: 2026-12-18
- [RS0030: Do not use banned APIs (Microsoft.CodeAnalysis.BannedApiAnalyzers)](https://github.com/dotnet/roslyn-analyzers/blob/main/src/Microsoft.CodeAnalysis.BannedApiAnalyzers/Microsoft.CodeAnalysis.BannedApiAnalyzers.md) — tier-1 — github.com/dotnet
  - accessed: 2026-12-18
- [Semgrep: Custom guardrails rules](https://docs.semgrep.dev/secure-guardrails/custom-guardrails-rules) — tier-1 — docs.semgrep.dev
  - updated: 2026-11-12
  - accessed: 2026-12-18
- [Bazel: Visibility](https://bazel.build/concepts/visibility) — tier-1 — bazel.build
  - updated: 2026-11-14
  - accessed: 2026-12-18
- [How we evolved our code: Notion's ratcheting system using custom ESLint rules](https://www.notion.com/blog/how-we-evolved-our-code-notions-ratcheting-system-using-custom-eslint-rules) — tier-2 — notion.com
  - published: 2025-03-03
  - updated: 2025-03-03
  - accessed: 2026-12-18
- [Betterer: Workflow](https://phenomnomnominal.github.io/betterer/docs/workflow) — tier-1 — phenomnomnominal.github.io (Betterer official documentation)
  - accessed: 2026-12-18
- [Apache Flink architecture tests (flink-architecture-tests README)](https://apache.googlesource.com/flink/+/refs/heads/master/flink-architecture-tests/) — tier-1 — apache.googlesource.com
  - accessed: 2026-12-18
- [PHPStan's Baseline Feature Lets You Hold New Code to a Higher Standard](https://phpstan.org/blog/phpstans-baseline-feature-lets-you-hold-new-code-to-a-higher-standard) — tier-1 — phpstan.org
  - accessed: 2026-12-18
- [Adopting Sorbet at Scale](https://shopify.engineering/adopting-sorbet) — tier-2 — shopify.engineering
  - accessed: 2026-12-18
- [Scaling Static Analyses at Facebook](https://research.facebook.com/publications/scaling-static-analyses-at-facebook/) — tier-1 — research.facebook.com
  - published: 2019-07-29
  - updated: 2019-07-29
  - accessed: 2026-12-18
- [Tricorder: Building a Program Analysis Ecosystem](https://research.google/pubs/tricorder-building-a-program-analysis-ecosystem/) — tier-1 — research.google
  - published: 2015
  - accessed: 2026-12-18
- [How We Refactor, and How We Know It](https://doi.org/10.1109/TSE.2011.41) — tier-1 — IEEE Transactions on Software Engineering
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Perception and Acceptance of an Autonomous Refactoring Bot](https://arxiv.org/abs/2001.02553) — tier-2 — arxiv.org
  - doi: 10.5220/0009168803030310
  - published: 2020-01-08
  - accessed: 2026-12-18
- [Quality and Security Signals in AI-Generated Python Refactoring Pull Requests](https://arxiv.org/html/2605.21453v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Where Do AI Coding Agents Fail? An Empirical Study of Failed Agentic Pull Requests in GitHub](https://arxiv.org/html/2601.15195v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Agentic Refactoring: An Empirical Study of AI Coding Agents](https://arxiv.org/html/2511.04824v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Why Agentic-PRs Get Rejected: A Comparative Study of Coding Agents](https://arxiv.org/html/2602.04226v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Are We All Using Agents the Same Way? An Empirical Study of Core and Peripheral Developers' Use of Coding Agents](https://arxiv.org/html/2601.20106v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
