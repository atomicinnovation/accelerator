---
type: "topic-research"
id: "synthesis"
title: "Static-Analysis-Driven Refactoring Workflow"
date: "2026-12-18T00:41:32+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "synthesis"
rounds_covered: 1
parent: "work-item:PP-159"
tags: ["research", "topic-research", "synthesis"]
last_updated: "2026-12-18T12:37:54+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Static-Analysis-Driven Refactoring Workflow

## Overview

No static signal on its own is a strong guide to which code is worth
refactoring. Size explains most of what complexity, cohesion and many smells
appear to predict. Change history predicts defects better than any static
metric. Developers agree with only some kinds of tool-flagged smell. The
best-supported design therefore uses static analysis to say *what* is wrong
and cleaned change history to say *where* it costs the most. It ranks with
measures that are fair to file size, and it presents a short list for human
judgement.

The evidence ranks the candidate signals as follows, strongest first:

1. **Change-history signals.** Relative (size-normalised) churn, change
   bursts, change entropy, prior defects and change coupling. These have two
   decades of consistent evidence as defect predictors. Change coupling also
   finds design problems that no static metric can see.
2. **Size.** Lines of code are the most consistent single static predictor of
   defects and maintenance effort. Size is also the main confounder of every
   other static signal.
3. **Coupling and history-informed architectural smells.** Coupling (CBO,
   RFC) keeps a small association with faults after size is controlled.
   Architecture anti-patterns that combine dependency structure with
   co-change history concentrate error-prone and change-prone files.
4. **Clone groups with inconsistent-change history.** Duplication volume is a
   weak signal. Clones whose copies diverged without intent, or that show
   late propagation, are where clone-related faults concentrate.
5. **Size- and complexity-centred smells and severe smell co-occurrence.**
   Long Method, Large or Complex Class and classes with several interacting
   smells show raw links to changes and faults. Developers recognise these
   smells most readily. Most of their effect is size.
6. **Purely static architectural smells.** Cyclic dependencies have some
   targeted support. Hub-like dependency has the thinnest evidence.
7. **Complexity metrics beyond size.** Cyclomatic complexity, Halstead
   measures and cognitive complexity add little to a model that already holds
   size, and the gain does not transfer across projects. Cognitive complexity
   has some support as a measure of understandability, but none as a defect
   predictor beyond size.
8. **Responsibility-distribution smells, cohesion metrics and tool debt
   scores.** Feature Envy, Middle Man, Refused Bequest and similar smells have
   weak or null effects, and developers mostly dismiss them. LCOM rarely
   survives size adjustment. Only a small minority of SonarQube rules has any
   link to faults, and that link is small.

The recommended workflow **proposes and plans; it applies only narrowly**. It
detects with static analysis, ranks by the overlap of static findings with
cleaned, size-normalised change history, and delivers small recommendations
at review time on code the developer is already changing. Where it applies a
refactoring, the LLM should choose the change and a precondition-checked
refactoring engine should make the edit. Compilation, tests that cover the
touched code, a structural refactoring detector and a direct comparison
against the original code then gate the result, and a human reviews last.
Unaided LLM rewriting is not safe enough to apply without these gates: about
a fifth of behaviour-changing LLM refactorings pass the existing test suite.

No controlled study shows that refactoring code chosen by any of these signals
reduces later defects or effort. Every ranking is a well-motivated heuristic,
not a validated intervention. The workflow should therefore measure its own
outcomes.

The peer-reviewed literature, practitioner sources and arXiv preprints agree
on this picture. The preprint record adds little new measurement: several
classic studies were never deposited there, and many preprints restate
results such as "process beats product" as background rather than testing
them again. Where the preprints do add evidence, it sharpens the caveats:
summing method metrics to file level inflates the link between size and
complexity, change-history models lose accuracy as projects evolve, and
refactoring engines and detectors have bugs and coverage limits of their
own.

## Findings

### Static signals: what survives control for size

**Size is the central confounder.** El Emam and colleagues showed in 2001
that earlier validations of object-oriented design metrics had not controlled
for class size, and that many metric–fault associations weakened or vanished
once size entered the model. Zhou and colleagues confirmed the size confound
for fault prediction and for change-proneness, and showed that its extent
depends on the dataset and on which size measure is used. Evanco argued that
size is not a true confounder because it does not causally precede design
properties. This dispute matters for interpretation: adjusting for size
isolates what a metric adds, but it may understate a metric's causal role.
Either way, a static signal earns a place in a ranking only through what it
adds beyond size.

**Complexity metrics add little beyond size.** Cyclomatic complexity tracks
lines of code closely at file and class level; Jay and colleagues found the
relationship so linear that complexity had "absolutely no explanatory power
of its own". At method level the correlation is only moderate (Landman and
colleagues, over 17.8 million Java methods), so a size-independent
contribution is more plausible there. Halstead effort largely restates size.
In cross-project prediction, simple size-only models match or beat many
models built from the full static metric set (Zhou and colleagues, 2018), and
Menzies and colleagues found that *which* attributes are used matters less
than *how* they are used. No study reports a replicated gain in AUC or in
effort-aware recall from adding complexity to a model that already contains
lines of code. Part of the overlap is an artefact of measurement: defect data
mostly exists per file, so studies sum method metrics up to file level, and
that summing inflates the correlation between size and complexity (Abou
Assi, building on Landman and colleagues). Method-level prediction avoids
the summing, but its bug labels are noisy because tangled commits mix bug
fixes with refactorings and other edits (Opu and colleagues). Cognitive
complexity correlates with comprehension time and rated difficulty in a
meta-analysis (Muñoz Barón, Wyrich and Wagner), but that analysis did not
control for size and has no defect outcome. Lin and Robles describe the
predictive performance of readability and understandability models as far from
satisfactory, and Feitelson lists design hazards that make cross-study
comparisons of comprehension fragile. Effort-aware defect prediction itself
assumes that inspection effort is proportional to lines of code, an assumption
Lavazza, Rotoloni and Morasca have begun to test. Complexity thresholds are best
treated as readability heuristics.

**Code smells: consistent raw links, small adjusted effects.** Khomh and
colleagues, and the large study by Palomba and colleagues (395 releases of 30
projects, 17,350 manually validated smell instances), found smelly classes
markedly more change- and fault-prone, and classes with several smells worse
still. Much of that association is size. Olbrich, Cruzes and Sjøberg found God
and Brain Classes no more change- or fault-prone per unit of size, and
sometimes less. Hall and colleagues found that some smells have a
significant but small effect on faults, and that Switch Statements had none.
In the most direct test of maintenance effort, Sjøberg and colleagues logged
professional developers working on four equivalent systems: no smell was
significantly associated with more effort once file size and number of
changes were controlled, and Refused Bequest was linked to slightly *less*
effort. Message Chains has the most consistent residual link to faults across
studies. Concentrated responsibility has direct support in one domain: Lelli
and colleagues derived the Blob listener smell, a GUI listener that handles
too many commands, from change- and fault-proneness data across 13 Java
Swing systems. Whether that study controls for size is not known. Interacting
and co-occurring smells, and classes that depend on antipattern classes, carry
more risk than single smells, and a smell-intensity measure improves bug
prediction for smelly classes. The fault labels in most of these studies come
from SZZ-style heuristics, which are known to be noisy, and a 2026 cohort study
has begun testing whether smells *cause* change- and fault-proneness. Smell
rankings should be treated as provisional.

**Coupling, cohesion, duplication and architecture.** Coupling (CBO) is among
the most useful single object-oriented predictors alongside size, and it
keeps a small independent association after size adjustment. Cohesion (LCOM)
and inheritance metrics are the least useful. Once process metrics are in a
model, structural metrics add a few points of accuracy at most, and often
none. For duplication, about half of all changes to clone groups are
inconsistent (Krinke), and many of those are deliberate. Faults concentrate in
the *unintentionally* inconsistent changes (Juergens and colleagues) and in
late propagation, where a sibling clone is patched only later. Studies of
clones in deep-learning code describe the same mechanism: developers often
fail to carry a change to every copy (Jebnoun and colleagues). Results on
whether cloned code is more change- or fault-prone conflict across studies.
At architecture level, the strongest results come from patterns that combine
dependency structure with revision history: Mo, Cai, Kazman and colleagues
found that files in more architecture anti-patterns are more error-prone and
change-prone, and that the history-informed patterns, such as Unstable
Interface, contribute by far the most. Cyclic dependencies have targeted
studies of component defect profiles (Oyetoyan, Cruzes and Conradi), and
architectural decay predicts future issue- and change-proneness across 10
systems (Le, Medvidović and colleagues), although the baseline that
prediction was compared against is not reported in the sources reviewed.
Hub-like dependency is studied mainly
through the Arcan tools, with change-cost evidence its authors describe as
not yet thoroughly investigated. Architectural smells also co-locate, which
confounds attribution to any single smell. Newer tools recommend or apply
fixes for architectural smells, such as ROSE for God Class, Cyclic
Dependency and Hub-like Dependency, but they report recommendation accuracy,
not what happened to the code afterwards.

### Change history: the stronger signal, if cleaned and normalised

**Process metrics beat product metrics.** Graves and colleagues found that a
module's past changes predicted its faults better than its size. Nagappan and
Ball found that relative churn, normalised by size and time span, separated
fault-prone Windows Server 2003 binaries with 89% accuracy, while absolute
churn predicted defect density poorly. Change bursts predicted defect-prone
Windows Vista components with precision and recall above 90%, against 79.3%
precision and 66.0% recall for complexity. Hassan's change entropy beat prior
modifications and prior faults. Moser, Pedrycz and Succi, D'Ambros, Lanza
and Robbes, and Rahman and Devanbu found the same pattern. Rahman and Devanbu
explain it as *stasis*: code metrics barely change between releases, so models
built on them keep flagging the same large, stable files, while process
metrics follow where development, and so defect injection, is happening now.
Majumder, Mody and Menzies repeated the comparison on 700 GitHub projects and
722,471 commits, with median AUC of about 95% for process metrics against about
54% for product metrics.

Change-history models are not stable over time. Just-in-time defect models,
which score each commit for risk, suffer concept drift from changes in the
development process, in code complexity and in class balance. Approaches
such as CPI-JIT and CodeFlowLM retrain incrementally or continually to cope.
Defect labels also arrive late, so the most recent history is the least
reliable. No source compares how stable change-history and static-metric
models are over the same period. A ranking built on history will therefore
need periodic recomputation.

**Effort-aware evaluation narrows the gap.** Most size-blind measures reward
models that simply rank big files first. Mende and Koschke showed that once
inspection effort is counted, size-correlated scores inherit that cost.
Kamei and colleagues found that "process beats product" survives effort-aware
evaluation on three Eclipse projects. At scale, Majumder and colleagues found
no significant difference on Popt20 (defects found in the first 20% of
inspected code) across process, product and combined metrics; the process
advantage survived only on initial false alarms. A combination of source-code
and change metrics was the most cost-effective set in every system Osman and
colleagues studied, and static metrics alone were the weakest. Effort-aware
measures are themselves fragile: changing the effort driver from lines of
code to complexity can change results widely, and most studies report a
single measure. Unsupervised smallest-first rankings that look strong at 20%
of inspected lines make developers inspect more than twice as many changes.

**The hotspot product.** No study tests the practitioner hotspot score,
change frequency multiplied by complexity or low code health, directly
against its parts. By inference from the effort-aware results, the product
should beat complexity alone because it adds the stronger process signal. It
will probably do no better than size-normalised churn alone under
effort-aware measures, because the complexity term pushes expensive files up
the list. For finding where the most *absolute* defect or maintenance cost
sits, which is the hotspot method's stated goal, the product is reasonable.
Tornhill argues that the interest on technical debt cannot be calculated from
code alone, so complex code that rarely changes is low-interest debt that can
wait. Supporting figures for hotspots and for code health come from authors
linked to CodeScene: low-health files with about 15 times more defects and
124% longer issue resolution across 39 codebases, and prioritised hotspots
that cover 2–3% of the code but receive 11–16% of commits. These figures are
observational and use a proprietary metric.

**Change coupling sees what structure cannot.** Logical and structural
coupling show no strong linear correlation across 79 Java projects (Ajienka
and Capiluppi): many co-changing pairs have no structural link. Change
coupling correlates with defects, with strength varying by system. Co-change
graph entropy, which measures how scattered a file's co-changes are,
correlates significantly with defects across eight Apache projects. No
source shows that change coupling predicts defects independently of churn,
size and commit size, which creates co-change links in the first place. History
dominates the detection of smells defined by how code changes. HIST reached
an F-measure of 76% against 10% for Divergent Change, and 100% against 0% for
Shotgun Surgery, compared with snapshot-based detectors. Structural detection
still matters for smells defined by shape, and for code without history. CLIO
flags modularity violations, components that change together with no
structural link, and developers later recognised hundreds of them as design
problems in Hadoop and Eclipse JDT. Not every co-change cluster is a defect:
developers described many cross-module clusters as the expected spread of
hard-to-encapsulate concerns.

**History is noisy and must be cleaned first.** Bots made about 74% of
line-level hotspot edits across 91 GitHub repositories, and pinned version
bumps, long-line edits and formatting ping-pong made up much of the rest. Up
to 15% of bug-fix commits tangle unrelated changes, and at least 16.6% of
files are wrongly linked to bug reports (Herzig and Zeller). Up to 15.5% of
method updates are non-essential, such as rename-induced edits (Kawrykow and
Robillard). Up to about 39% of files in the systems Steidl, Hummel and
Juergens studied had an unrecorded move or rename, which splits a hotspot's
history. SZZ implementations can label behaviour-preserving refactorings as
bug-introducing. The supported remedies are to exclude bot, generated,
vendored and formatting-only commits, to enable rename and copy detection, to
untangle or down-weight multi-concern commits, and to hide expected
co-changes such as a test with its unit. No study measures how much this
filtering changes the top of a hotspot ranking.

### Agreement with developers and false positives

Developers fairly reliably endorse size, complexity and duplication smells:
God or Blob Class, Long Method, Complex Class, Spaghetti Code and Duplicated
Code. They mostly dismiss or fail to notice smells about how responsibility
is split between classes, such as Feature Envy, Middle Man, Lazy Class and
Refused Bequest (Palomba and colleagues, 2014; Taibi, Janes and Lenarduzzi).
Developers rate many smells as harmful in the abstract but fail to recognise
them in real code, so survey concern overstates endorsement of concrete flags.
Agreement between developers is itself limited (Hozano and colleagues).
Metric-based god-class detection does not coincide with developers' judgement
by default (Schumacher and colleagues).

No single false-positive rate transfers across tools, because rates depend on
the tool, the rule set, the language and above all on whether "false" is
judged against the rule definition or against developer intent. The one
quantified actionability figure in the corpus comes from a FindBugs
dataset, in which developers acted on 5,675 of 31,058 warnings, about 18%.
The violations developers fix also follow a different mix of categories from
the violations the tool reports (Liu and colleagues). Two failure
kinds need to be kept apart: flags on code that is not problematic, and
technically correct flags that are not worth acting on, such as
framework-imposed or generated code. Most alerts are never acted on. Only a
small subset of roughly two hundred SonarQube rules showed any
fault-proneness, and SonarQube's own rule types did not identify which ones;
more rules associate with change-proneness than with faults. Built-in
severity and aggregate debt indices are therefore poor guides to fault risk.
Classifiers that learn from developers' triage history looked near-perfect at
first, but Kang, Aw and Lo found those results inflated by data leakage and
duplicate warnings. LLM-based false-alarm filters show the same weakness:
Deshapriya, Licorish and Woodford report that they do well on public
datasets but underperform on datasets they have not seen. Neither kind of
filter has been shown to beat the other. Learned filters are a project-local
aid that must be validated on time-ordered data, not a solved problem.

Where findings appear matters more than how they are scored. At Facebook,
Infer findings delivered as batch lists had a fix rate close to zero, while
the same kind of finding on the developer's diff had a fix rate of around 70%.
Google's Tricorder shows findings as code-review comments on changed code,
with "Please fix" and "Not useful" controls; analysers above an effective
false-positive threshold are tuned or disabled, and the overall effective
false-positive rate is reported as just under 5%. Neither company ran a
controlled experiment, and both reports concern correctness analysers, not
smells. Given how often developers dismiss smells, these fix rates may not
carry over to maintainability findings.

### Workflow shapes

Research and practice converge on one pipeline: detect, then recommend, then
prioritise or plan, then apply, then guard against reintroduction. Research
effort is concentrated on detection and recommendation. Prioritisation is a
separate decision layer, and application is the weakest and least measured
stage.

**Detection and recommendation.** Classic recommenders couple a detector to
one remedy, such as Tsantalis and Chatzigeorgiou's Move Method recommender for
Feature Envy. Machine-learning recommenders predict a location or a
refactoring type, and are described by their own reviews as immature.
Interactive recommendation, where each suggestion is approved, modified or
rejected and the feedback re-ranks the rest, significantly outperformed batch
search-based techniques in Alizadeh, Kessentini and colleagues' evaluation.
This is the main empirical case for a human in the loop at recommendation
time. Recommenders rank by single signals, such as identifier relatedness,
co-occurrence with architectural smells or clone co-evolution; no
recommender in the corpus combines metrics, change history, defect data and
developer perception into one score. The main recorded reason developers
reject recommendations is that they do not match how the developer would
refactor. About 70% of the variable names IDEs suggest for Extract Local
Variable differ from the names developers choose, for example.

**Planning.** Search-based planners produce Pareto fronts of refactoring
sequences that trade quality gain against change effort and design
coherence, and their results depend heavily on algorithm configuration.
Technical-debt prioritisation reviews find many approaches, no consensus on
which factors matter or how to measure them, and few empirically validated
tools. Proposed criteria such as change-proneness, defect association and
fix effort have not been validated against observed repayment. The most
fully described planning workflow is Tracy, which maps debt items to the
business processes they affect and ranks them with business and technical
stakeholders together; a five-month industrial case study reported better
alignment and less debt affecting high-value business assets. MORCoRA treats
reviewer availability as a planning constraint, because a refactoring that
no reviewer approves is never applied. In practice,
repayment is driven by context, deadlines and debt type, and much of it is
incidental, made by the original author during bug-fix or feature work.
Adoption of debt-management tools and processes is low, and introducing
systematic debt management in a large company is reported as very
challenging. Facilitated workshops, evaluated through action research, are
the main reported way in. At Meta, code improvement shows up as continuous
practice in the change history rather than as a separate debt process.

**Delivery and application.** Recommendations get acted on when they arrive
inside an existing workflow step at the moment of change, and ignored when
they arrive as a separate list. IDE refactoring tools are used for only about
11% (Eclipse) and 9% (Mylyn) of refactorings; developers mostly refactor by
hand, mixed in with other edits. Bots that open refactoring pull requests are
reviewed like human changes, but their pull requests can sit unreviewed when
no one owns them. At scale, Google's large-scale change process authorises a
change, generates it with re-runnable tooling, shards it by code owner, runs
each shard through CI and then prevents backsliding. Its LLM-assisted
migrations keep that shape: about 87% of AI-generated JUnit migration code was
committed unchanged, and reviewer throughput became the bottleneck. Adyen's
OpenRewrite rollout adds a *baseline-then-enforce* step: one recipe per module,
small merge requests of usually fewer than five files, and the rule enabled in
a module's CI only once that module is compliant. It produced over 4,000
merge requests in two months at a steady 70% merge rate.

**Keeping the stream trusted and guarding against regression.** Durable
workflows keep noise low with new-code windows, committed baselines that can
only shrink (PHPStan, ESLint suppressions, ArchUnit's frozen rules), dismissals
that record a reason and survive across branches, and rule-level "not useful"
feedback that reaches the rule's owner. Once a cleanup is complete, ratchets
(Notion's per-file, per-rule counts) or hard bans (Google's Clang and Error
Prone checks promoted to errors) stop the old pattern returning. Diff-scoped
checks do not see code nobody edits, and fragile fingerprints can reopen
dismissed findings. Most of this evidence is practitioner documentation.

### How far an LLM-driven workflow should go towards applying refactorings

**Raw LLM refactorings are not safe to apply unchecked.** Up to 76.3% of LLM
Extract Method suggestions were hallucinations: 57.4% were invalid, because
they would break compilation or scoping rules, and 18.9% were not useful. Up
to 80% of Move Method suggestions were hallucinated, with invalid or
immovable targets. Of 313 refactorings that ChatGPT and Gemini proposed for 180
real Java refactorings, about 7% were unsafe: they changed semantics or failed
to compile. Single-prompt refactoring compiled, passed tests and was confirmed
as the intended refactoring in only 8.7% of 703 cases, and the best
single-prompt models succeeded on about 40% of a repository-level benchmark.
Cross-file and compound refactorings are the weak point: agents solved 22% of
multi-file refactoring tasks against 87% for a time-limited human, and 7.3% of
LLM refactoring candidates broke a downstream caller although each looked
correct in its own file. Iterating without an external oracle produces
inconsistent drift.

**Tests are necessary but overstate correctness.** Dristi and Dwyer used
differential fuzzing on 3,538 LLM refactorings from six models: 19–35% were
not functionally equivalent to the original, and about a fifth of those
non-equivalent refactorings (20.7–22.4%) passed every existing test. Larger
suites did not close the gap, because extra tests repeated the same execution
paths. Mutation-based test augmentation is the best-supported way to
strengthen a suite, and differential checks against the original code, such
as SafeRefactor, Testora or ChangeGuard, target refactoring's "no behaviour
change" intent directly. No study measures how much of the one-fifth gap
stronger tests close for LLM refactorings.

**Engines should make the edit where they can.** The most robust pattern is
that the LLM chooses the refactoring, its target and its names, and a
precondition-checked refactoring engine performs the edit. Filtering LLM
Extract Method suggestions through IntelliJ's preconditions raised recall on
1,752 real refactorings to 53.4%, against 39.4% for the earlier tool JExtract.
An engine-backed rename agent compiled without errors where free-form editing
broke many files. RefactoringMirror detects the refactorings in an LLM's
output and replays them on the original code through IntelliJ's engine; in
one small Java study it removed every unsafe case. Replay discards
unrecognised edits rather than checking them, so its coverage is bounded by
the detector's catalogue. Engines are not bug-free: a study of 518 engine bugs
in Eclipse, IntelliJ IDEA and NetBeans found compile errors, crashes and 66
silent behaviour changes. Engine execution swaps the LLM's error rate for a
much lower one, and still needs an oracle. Today, rename is available to
agents across languages through the Language Server Protocol; most other
refactorings are engine-backed only in particular IDEs. The evidence for
engine delegation covers Extract Method and Move Method in the IntelliJ and
JVM ecosystem; no source evaluates it for other languages.

**Layered gates.** Where no engine supports a refactoring, compile-test-repair
loops lift success from rare to typical: MANTRA's multi-agent pipeline reached
82.8% on 703 method-level refactorings, and RefAgent adds EvoSuite-generated
tests to the developer's suite. Each gate catches failures the others miss.
In MANTRA, 636 refactorings compiled and passed tests but only 604 were
confirmed by RefactoringMiner as the intended refactoring. Sampling several
candidates and keeping one that passes is a cheap multiplier. A detector
names the refactorings in a change, but does not certify that the rest of
the change keeps behaviour. Detectors miss composite refactorings, are
described as limited in accuracy and coverage, and mostly cover Java only.
Tests generated by an LLM to fill coverage gaps carry their own risk:
Charoosaei and colleagues show that such regression tests can encode faulty
behaviour. Language rules add hazards of their own; in Rust, ownership,
borrowing and lifetimes make extract and move refactorings harder to get
through the compiler. Formal
equivalence checking verifies LLM rewrites at scale only in narrow domains,
such as compiler IR; no published system gives general source-level LLM
refactorings a formal guarantee.

**Human review comes last, and is often thin.** Of merged agent refactoring
pull requests, 59.4% had no independent review, against 30.9% of human ones,
and reviewer involvement was explicit in only 15.4% of a broader sample of
merged agentic pull requests. Agent refactoring pull requests merge at
roughly 70–87%, similar to human ones, but 54% of merged Python refactoring
pull requests with usable lint output added a new Pylint issue, and agents
leave the median smell count unchanged. Merging tracks small change size and
green CI more than verified behaviour preservation. Reviewers ask for more
evidence for AI-authored changes and trust bounded change size. Aids that
produce evidence, such as refactoring-aware diffs (RAID cut the median lines
to inspect for moves from 14.5 to 2) and behavioural differencing, are better
placed than aids that produce opinions: reviewers given LLM-generated review
comments anchored on flagged locations and found no more high-severity
issues.

### Recommended workflow shape for PP-159

The evidence supports a workflow that proposes and plans by default, and
applies only within a narrow, gated envelope.

1. **Detect** with language-agnostic static analysis: size, coupling, clone
   groups, size- and complexity-centred smells, smell co-occurrence, and
   dependency cycles. Treat complexity thresholds as readability heuristics.
   Down-weight or omit responsibility-distribution smells, cohesion metrics
   and tool severity scores, or present them as candidates that need human
   judgement. Suppress flags on framework-imposed, generated and deliberate
   designs.
2. **Clean the history** before using it: exclude bots, generated, vendored
   and formatting-only commits, follow renames, and down-weight tangled
   commits. Recompute the history signals periodically, because
   change-history models drift as a project evolves.
3. **Rank** by the overlap of static findings with size-normalised change
   frequency. Add change coupling to surface cross-file design problems,
   inconsistent-change history to rank clones, and co-change to rank
   architectural smells. Judge any ranking on more than one effort-aware
   measure, and check the effect of history filtering on the top of the list.
4. **Propose** a short list in small, attributable units, scoped where
   possible to code the developer is already changing. Record accept,
   reject and "not useful" decisions with reasons, and feed them back to
   prune noisy signals.
5. **Plan** with the developer: sequence the accepted proposals, separate
   behaviour-preserving refactoring from behaviour change, and prefer
   low-risk refactoring types in volatile code.
6. **Apply** only where the gates exist: an engine-backed operation where one
   is available, otherwise an LLM edit that must compile, pass tests that cover
   the touched code, be confirmed by a refactoring detector as the intended
   change with nothing mixed in, and, where the stakes justify it, survive a
   differential check against the original. Keep changes small and present
   the evidence to a human reviewer.
7. **Guard and measure.** Once a cleanup is complete, add a ratchet or ban so
   the pattern cannot return, and compare later bug-fix and change rates on
   refactored files against comparable untouched files.

The main risks are that the ranking optimises a proxy with no causal link to
outcomes, that raw history makes bots and formatting look like hotspots, that
noisy smells erode developers' trust in the whole stream, and that an
LLM-applied refactoring passes tests while changing behaviour.

## Open Threads

- **Causal payoff.** No randomised, controlled or quasi-experimental study
  compares refactoring hotspot-ranked code with refactoring code chosen by
  static metrics, or with leaving it alone, and measures later defects or
  effort. Hotspots also regress to the mean by construction. A next round
  could look for difference-in-differences studies and industrial before-and-
  after measurements with matched controls.
- **The hotspot product against its parts.** No study evaluates change
  frequency multiplied by complexity against churn alone or against
  size-normalised churn, under effort-aware measures, or measures agreement
  between hotspot rankings and developer judgement.
- **Complexity beyond size.** No replicated, multi-project study reports the
  performance increment from adding complexity to a size-only baseline, or
  treats complexity reduction itself as the intervention.
- **Hub-like dependency and cycles beyond size and history.** No study shows
  cycle or hub membership adding predictive power after component size and
  change history are controlled.
- **Smell causality.** The 2026 cohort study of whether smells cause change-
  and fault-proneness reported its results beyond the indexed abstract; which
  smells keep a causal effect remains open.
- **History filtering.** No study measures how much bot, formatting, tangling
  and rename filtering changes the top of a hotspot or coupling ranking.
- **Delivery of maintainability findings.** The high diff-time fix rates
  concern correctness analysers. No study holds a refactoring recommendation
  constant and varies only where it is shown, and larger structural
  refactorings have no published acceptance data for review-time delivery.
- **LLM refactoring safety.** There is no head-to-head comparison of
  engine-backed tool calls against free-form edits on the same tasks, no
  measurement of how far mutation-based or generated tests close the
  one-fifth gap, and no evaluation of purity checking on LLM output.
  Detect-and-reapply rests on one small Java study. Engine delegation is
  evaluated only for the JVM, and no source measures a refactoring detector
  as a checker of LLM edits.
- **The preprint record.** In the arXiv profile, most searches returned no
  records and the fetched abstracts stopped before their results, so many
  figures there are marked unsupported. Reading the full papers behind
  those preprints, such as the six-tool comparison of static analysers and
  the Golden Features re-examination, would close several of these gaps.
- **Language-agnostic tooling.** The evidence is dominated by Java and
  object-oriented metrics. A next round could examine which signals and
  engine-backed refactorings are available across languages, through the
  Language Server Protocol and language-neutral clone and dependency
  analysers.
- **Vendor figures.** CodeScene's hotspot, code-health and LLM-correctness
  figures, Semgrep's agreement rates and Moderne's recipe comparison are
  vendor-reported and await independent replication.

## Sources

- [On the diffuseness and the impact on maintainability of code smells: a large scale empirical investigation](https://doi.org/10.1007/s10664-017-9535-z) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-017-9535-z
  - openalex_id: W2742512005
  - published: 2017-08-07
  - accessed: 2026-12-18
- [On the diffuseness and the impact on maintainability of code smells: a large scale empirical investigation](https://doi.org/10.1145/3180155.3182532) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3180155.3182532
  - openalex_id: W2886644922
  - published: 2018-05-27
  - accessed: 2026-12-18
- [An exploratory study of the impact of antipatterns on class change- and fault-proneness](https://doi.org/10.1007/s10664-011-9171-y) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-011-9171-y
  - openalex_id: W2100925270
  - published: 2011-08-06
  - accessed: 2026-12-18
  - publisher: Springer Science and Business Media LLC
- [Quantifying the Effect of Code Smells on Maintenance Effort](https://doi.org/10.1109/tse.2012.89) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2012.89
  - openalex_id: W2014418158
  - published: 2013-07-25
  - accessed: 2026-12-18
- [Are all code smells harmful? A study of God Classes and Brain Classes in the evolution of three open source systems](https://doi.org/10.1109/icsm.2010.5609564) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2010.5609564
  - openalex_id: W2068321882
  - published: 2010-09-01
  - accessed: 2026-12-18
- [Questioning software maintenance metrics: a comparative case study](https://doi.org/10.1145/2372251.2372269) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2372251.2372269
  - openalex_id: W2134058295
  - published: 2012-09-19
  - accessed: 2026-12-18
- [Revisiting the Impact of Anti-patterns on Fault-Proneness: A Differentiated Replication](https://doi.org/10.1109/scam55253.2022.00012) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam55253.2022.00012
  - openalex_id: W4315815576
  - published: 2022-10-01
  - accessed: 2026-12-18
- [Mining Version Histories for Detecting Code Smells](https://doi.org/10.1109/tse.2014.2372760) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2014.2372760
  - openalex_id: W2071983648
  - published: 2014-11-20
  - accessed: 2026-12-18
- [The confounding effect of class size on the validity of object-oriented metrics](https://doi.org/10.1109/32.935855) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.935855
  - openalex_id: W2160538621
  - published: 2001-07-01
  - accessed: 2026-12-18
- [Examining the Potentially Confounding Effect of Class Size on the Associations between Object-Oriented Metrics and Change-Proneness](https://doi.org/10.1109/tse.2009.32) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2009.32
  - openalex_id: W2122475259
  - published: 2009-05-27
  - accessed: 2026-12-18
- [An in-depth study of the potentially confounding effect of class size in fault prediction](https://doi.org/10.1145/2556777) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2556777
  - openalex_id: W1985797722
  - published: 2014-02-01
  - accessed: 2026-12-18
- [Some Code Smells Have a Significant but Small Effect on Faults](https://doi.org/10.1145/2629648) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/2629648
  - openalex_id: W2060561050
  - published: 2014-09-05
  - accessed: 2026-12-18
- [Causal or Correlational? A Cohort Study on the Effects of Code Smells on Class Change- and Fault-Proneness](https://doi.org/10.1145/3744916.3787786) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/3744916.3787786
  - openalex_id: W7212313659
  - published: 2026-04-12
  - accessed: 2026-12-18
- [Causal or Correlational? A Cohort Study on the Effects of Code Smells on Class Change- and Fault-Proneness – Artifact](https://doi.org/10.6084/m9.figshare.29561867) — tier-2 — Figshare
  - doi: 10.6084/m9.figshare.29561867
  - openalex_id: W7119494978
  - published: 2026-01-01
  - accessed: 2026-12-18
- [An experimental investigation on the innate relationship between quality and refactoring](https://doi.org/10.1016/j.jss.2015.05.024) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2015.05.024
  - openalex_id: W1524601730
  - published: 2015-05-21
  - accessed: 2026-12-18
- [Exploring the relationship between refactoring and code debt indicators](https://doi.org/10.1002/smr.2447) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.2447
  - openalex_id: W4214834810
  - published: 2022-03-03
  - accessed: 2026-12-18
- [Mapping Code Smells and Refactorings Accurately: Insights from an Empirical Study](https://doi.org/10.1109/esem64174.2025.00044) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1109/esem64174.2025.00044
  - openalex_id: W7123340585
  - published: 2025-10-02
  - accessed: 2026-12-18
- [Some SonarQube issues have a significant but small effect on faults and changes. A large-scale empirical study](https://doi.org/10.1016/j.jss.2020.110750) — tier-2 (also tier-1) — Journal of Systems and Software
  - doi: 10.1016/j.jss.2020.110750
  - arxiv_id: 1908.11590v1
  - openalex_id: W2970665562
  - published: 2020-07-23
  - updated: 2019-08-30
  - accessed: 2026-12-18
- [Evaluating the impact of design pattern and anti-pattern dependencies on changes and faults](https://doi.org/10.1007/s10664-015-9361-0) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-015-9361-0
  - openalex_id: W2072143380
  - published: 2015-03-10
  - accessed: 2026-12-18
- [Toward a Smell-Aware Bug Prediction Model](https://doi.org/10.1109/tse.2017.2770122) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2017.2770122
  - openalex_id: W2593156329
  - published: 2017-11-06
  - accessed: 2026-12-18
- [Exploring the impact of inter-smell relations on software maintainability: An empirical study](https://doi.org/10.1109/icse.2013.6606614) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse.2013.6606614
  - openalex_id: W4241233223
  - published: 2013-05-01
  - accessed: 2026-12-18
- [Investigating code smell co-occurrences using association rule learning: A replicated study](https://doi.org/10.1109/maltesque.2017.7882010) — tier-1 — IEEE Workshop on Machine Learning Techniques for Software Quality Evaluation (MaLTeSQuE)
  - doi: 10.1109/maltesque.2017.7882010
  - openalex_id: W2598631485
  - published: 2017-02-21
  - accessed: 2026-12-18
- [On the Analysis of Co-Occurrence of Anti-Patterns and Clones](https://doi.org/10.1109/qrs.2017.38) — tier-1 — IEEE International Conference on Software Quality, Reliability and Security (QRS)
  - doi: 10.1109/qrs.2017.38
  - openalex_id: W2744840371
  - published: 2017-07-01
  - accessed: 2026-12-18
- [Analyzing the Impact of Inter-smell Relations on Software Maintainability: An Empirical Study with Software Product Lines](https://doi.org/10.1145/3330204.3330254) — tier-1 — Anais do Simpósio Brasileiro de Sistemas de Informação (SBSI)
  - doi: 10.1145/3330204.3330254
  - openalex_id: W2967242669
  - published: 2019-05-20
  - accessed: 2026-12-18
- [Evaluating SZZ Implementations Through a Developer-Informed Oracle](https://doi.org/10.1109/icse43902.2021.00049) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1109/icse43902.2021.00049
  - openalex_id: W3162494388
  - published: 2021-05-01
  - accessed: 2026-12-18
- [On Refining the SZZ Algorithm with Bug Discussion Data](https://doi.org/10.1007/s10664-024-10511-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-024-10511-2
  - openalex_id: W4400959040
  - published: 2024-07-24
  - accessed: 2026-12-18
- [WIA-SZZ: Work item aware SZZ](https://doi.org/10.1007/s10664-025-10616-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-025-10616-2
  - openalex_id: W4408069583
  - published: 2025-03-01
  - accessed: 2026-12-18
- [Are SonarQube Rules Inducing Bugs?](https://arxiv.org/abs/1907.00376) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1907.00376v2
  - published: 2019-06-30
  - updated: 2019-12-19
  - accessed: 2026-12-18
- [Fault Prediction based on Software Metrics and SonarQube Rules. Machine or Deep Learning?](https://arxiv.org/abs/2103.11321) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2103.11321v1
  - published: 2021-03-21
  - updated: 2021-03-21
  - accessed: 2026-12-18
- [Does Code Smell Frequency Have a Relationship with Fault-proneness?](https://arxiv.org/abs/2305.05572) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2305.05572v1
  - published: 2023-04-28
  - updated: 2023-04-28
  - accessed: 2026-12-18
- [Are Multi-language Design Smells Fault-prone? An Empirical Study](https://arxiv.org/abs/2010.14331) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2010.14331v2
  - published: 2020-10-27
  - updated: 2020-11-02
  - accessed: 2026-12-18
- [Automatic Detection of GUI Design Smells: The Case of Blob Listener](https://arxiv.org/abs/1703.08803) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/2933242.2933260
  - arxiv_id: 1703.08803v1
  - published: 2017-03-26
  - updated: 2017-03-26
  - accessed: 2026-12-18
- [User Interface Design Smell: Automatic Detection and Refactoring of Blob Listeners](https://arxiv.org/abs/1703.10674) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.infsof.2018.05.005
  - arxiv_id: 1703.10674v3
  - published: 2017-03-30
  - updated: 2018-05-25
  - accessed: 2026-12-18
- [Developers perception on the severity of test smells: an empirical study](https://arxiv.org/abs/2107.13902) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2107.13902v1
  - published: 2021-07-29
  - updated: 2021-07-29
  - accessed: 2026-12-18
- [On the Relationship between Refactoring Actions and Bugs: A Differentiated Replication](https://arxiv.org/abs/2009.11685) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2009.11685v1
  - published: 2020-09-24
  - updated: 2020-09-24
  - accessed: 2026-12-18
- [PHP code smells in web apps: survival and anomalies](https://arxiv.org/abs/2101.00090) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2023.111644
  - arxiv_id: 2101.00090v1
  - published: 2020-12-31
  - updated: 2020-12-31
  - accessed: 2026-12-18
- [Code Smells and Refactoring: A Tertiary Systematic Review of Challenges and Observations](https://arxiv.org/abs/2004.10777) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2020.110610
  - arxiv_id: 2004.10777v1
  - published: 2020-04-22
  - updated: 2020-04-22
  - accessed: 2026-12-18
- [Evaluating the impact of code smell refactoring on the energy consumption of Android applications](https://arxiv.org/abs/2509.26031) — tier-2 — arXiv (cs.SE)
  - doi: 10.1109/seaa.2019.00021
  - arxiv_id: 2509.26031v1
  - published: 2025-09-30
  - updated: 2025-09-30
  - accessed: 2026-12-18
- [The Impact of Auto-Refactoring Code Smells on the Resource Utilization of Cloud Software](https://arxiv.org/abs/2008.06214) — tier-2 — arXiv (cs.SE)
  - doi: 10.18293/seke2020-138
  - arxiv_id: 2008.06214v1
  - published: 2020-08-14
  - updated: 2020-08-14
  - accessed: 2026-12-18
- [Comments on "The confounding effect of class size on the validity of object-oriented metrics"](https://doi.org/10.1109/tse.2003.1214331) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2003.1214331
  - openalex_id: W2100157906
  - published: 2003-07-01
  - accessed: 2026-12-18
- [On the correlation between size and metric validity](https://doi.org/10.1007/s10664-017-9513-5) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-017-9513-5
  - openalex_id: W2624900765
  - published: 2017-06-17
  - accessed: 2026-12-18
- [A critique of software defect prediction models](https://doi.org/10.1109/32.815326) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.815326
  - openalex_id: W2101728371
  - published: 1999-01-01
  - accessed: 2026-12-18
- [Cyclomatic Complexity and Lines of Code: Empirical Evidence of a Stable Linear Relationship](https://doi.org/10.4236/jsea.2009.23020) — tier-1 — Journal of Software Engineering and Applications
  - doi: 10.4236/jsea.2009.23020
  - openalex_id: W2117321536
  - published: 2009-01-01
  - accessed: 2026-12-18
- [Empirical Analysis of the Relationship between CC and SLOC in a Large Corpus of Java Methods](https://doi.org/10.1109/icsme.2014.44) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2014.44
  - openalex_id: W2123475055
  - published: 2014-09-01
  - accessed: 2026-12-18
- [Empirical analysis of the relationship between CC and SLOC in a large corpus of Java methods and C functions](https://doi.org/10.1002/smr.1760) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.1760
  - openalex_id: W2296620627
  - published: 2015-12-09
  - accessed: 2026-12-18
- [Predictors of Software Metric Correlation: A Non-parametric Analysis](https://doi.org/10.1109/qrs54544.2021.00063) — tier-1 — IEEE International Conference on Software Quality, Reliability and Security (QRS)
  - doi: 10.1109/qrs54544.2021.00063
  - openalex_id: W4225807728
  - published: 2021-12-01
  - accessed: 2026-12-18
- [Comments, with reply, on 'Predicting source-code complexity at the design state' by S. Henry and C. Selig](https://doi.org/10.1109/52.57885) — tier-1 — IEEE Software
  - doi: 10.1109/52.57885
  - openalex_id: W2034524128
  - published: 1990-09-01
  - accessed: 2026-12-18
- [Correlations between Internal Software Metrics and Software Dependability in a Large Population of Small C/C++ Programs](https://doi.org/10.1109/issre.2007.12) — tier-1 — Proceedings - International Symposium on Software Reliability Engineering
  - doi: 10.1109/issre.2007.12
  - openalex_id: W2110715265
  - published: 2007-11-01
  - accessed: 2026-12-18
- [AN EMPIRICAL ANALYSIS OF CODE COMPLEXITY AND ITS IMPACT ON SOFTWARE DEFECT DENSITY](https://doi.org/10.56824/vujs.2026a046a) — tier-1 — Vinh University Journal of Science
  - doi: 10.56824/vujs.2026a046a
  - openalex_id: W7213865494
  - published: 2026-06-20
  - accessed: 2026-12-18
- [Method-level bug prediction](https://doi.org/10.1145/2372251.2372285) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2372251.2372285
  - openalex_id: W2100310618
  - published: 2012-09-19
  - accessed: 2026-12-18
- [Bug prediction based on fine-grained module histories](https://doi.org/10.1109/icse.2012.6227193) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2012.6227193
  - openalex_id: W3149100806
  - published: 2012-06-01
  - accessed: 2026-12-18
- [Re-evaluating method-level bug prediction](https://doi.org/10.1109/saner.2018.8330264) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2018.8330264
  - openalex_id: W2795501259
  - published: 2018-03-01
  - accessed: 2026-12-18
- [So You Need More Method Level Datasets for Your Software Defect Prediction?](https://doi.org/10.1145/2961111.2962620) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2961111.2962620
  - openalex_id: W2523229043
  - published: 2016-09-08
  - accessed: 2026-12-18
- [Ecological inference in empirical software engineering](https://doi.org/10.1109/ase.2011.6100074) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase.2011.6100074
  - openalex_id: W2030857403
  - published: 2011-11-01
  - accessed: 2026-12-18
- [How Far We Have Progressed in the Journey? An Examination of Cross-Project Defect Prediction](https://doi.org/10.1145/3183339) — tier-1 — ACM Transactions on Software Engineering and Methodology
  - doi: 10.1145/3183339
  - openalex_id: W2802138742
  - published: 2018-01-31
  - accessed: 2026-12-18
- [Data Mining Static Code Attributes to Learn Defect Predictors](https://doi.org/10.1109/tse.2007.256941) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2007.256941
  - openalex_id: W3141989311
  - published: 2006-12-13
  - accessed: 2026-12-18
- [Predicting fault incidence using software change history](https://doi.org/10.1109/32.859533) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.859533
  - openalex_id: W2147105902
  - published: 2000-07-01
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Use of relative code churn measures to predict system defect density](https://doi.org/10.1145/1062455.1062514) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/1062455.1062514
  - openalex_id: W2100945416
  - published: 2005-01-01
  - accessed: 2026-12-18
  - publisher: ACM Press
- [A comparative analysis of the efficiency of change metrics and static code attributes for defect prediction](https://doi.org/10.1145/1368088.1368114) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/1368088.1368114
  - openalex_id: W2132887549
  - published: 2008-05-10
  - accessed: 2026-12-18
  - publisher: ACM
- [How, and why, process metrics are better](https://doi.org/10.1109/ICSE.2013.6606589) — tier-1 — 2013 35th International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2013.6606589
  - openalex_id: W4206600618
  - published: 2013-05-01
  - accessed: 2026-12-18
  - publisher: IEEE
- [Evaluating defect prediction approaches: a benchmark and an extensive comparison](https://doi.org/10.1007/s10664-011-9173-9) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-011-9173-9
  - openalex_id: W2146338950
  - published: 2011-08-17
  - accessed: 2026-12-18
  - publisher: Springer Science and Business Media LLC
- [A systematic and comprehensive investigation of methods to build and evaluate fault prediction models](https://doi.org/10.1016/j.jss.2009.06.055) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2009.06.055
  - openalex_id: W1975040830
  - published: 2009-07-12
  - accessed: 2026-12-18
  - publisher: Elsevier BV
- [Automatically assessing code understandability: How far are we?](https://doi.org/10.1109/ase.2017.8115654) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase.2017.8115654
  - openalex_id: W2749460454
  - published: 2017-10-01
  - accessed: 2026-12-18
- [An Empirical Validation of Cognitive Complexity as a Measure of Source Code Understandability](https://doi.org/10.1145/3382494.3410636) — tier-2 (also tier-1) — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/3382494.3410636
  - arxiv_id: 2007.12520v1
  - openalex_id: W3044934120
  - published: 2020-10-05
  - updated: 2020-07-24
  - accessed: 2026-12-18
- [Path Complexity Correlates with Source Code Comprehension Effort Indicators](https://doi.org/10.1109/icpc58990.2023.00041) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc58990.2023.00041
  - openalex_id: W4384158942
  - published: 2023-05-01
  - accessed: 2026-12-18
- [Empirical investigation of refactoring effect on software quality](https://doi.org/10.1016/j.infsof.2009.04.002) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2009.04.002
  - openalex_id: W2024527596
  - published: 2009-04-20
  - accessed: 2026-12-18
- [When Does a Refactoring Induce Bugs? An Empirical Study](https://doi.org/10.1109/scam.2012.20) — tier-1 — IEEE International Working Conference on Source Code Analysis and Manipulation (SCAM)
  - doi: 10.1109/scam.2012.20
  - openalex_id: W2000679946
  - published: 2012-09-01
  - accessed: 2026-12-18
- [ASSESSING THE BUG-PRONENESS OF REFACTORED CODE: LONGITUDINAL MULTI-PROJECT STUDIES](https://doi.org/10.17771/pucrio.acad.35428) — tier-3 — PUC-Rio (dissertation)
  - doi: 10.17771/pucrio.acad.35428
  - openalex_id: W4230429384
  - published: 2018-07-16
  - accessed: 2026-12-18
- [An Empirical Study of RefactoringChallenges and Benefits at Microsoft](https://doi.org/10.1109/tse.2014.2318734) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2014.2318734
  - openalex_id: W2159725273
  - published: 2014-04-18
  - accessed: 2026-12-18
- [An Exploratory Study on the Relationship between Changes and Refactoring](https://doi.org/10.1109/icpc.2017.38) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2017.38
  - openalex_id: W2725758135
  - published: 2017-05-01
  - accessed: 2026-12-18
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
- [A validation of object-oriented design metrics as quality indicators](https://doi.org/10.1109/32.544352) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/32.544352
  - openalex_id: W2121866145
  - published: 1996-10-01
  - accessed: 2026-12-18
- [Predicting fault-proneness using OO metrics. An industrial case study](https://doi.org/10.1109/csmr.2002.995794) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2002.995794
  - openalex_id: W2156292929
  - published: 2003-06-25
  - accessed: 2026-12-18
- [Investigating object-oriented design metrics to predict fault-proneness of software modules](https://doi.org/10.1109/conseg.2012.6349484) — tier-1 — CSI International Conference on Software Engineering (CONSEG)
  - doi: 10.1109/conseg.2012.6349484
  - openalex_id: W2025659008
  - published: 2012-09-01
  - accessed: 2026-12-18
- [Using complexity, coupling, and cohesion metrics as early indicators of vulnerabilities](https://doi.org/10.1016/j.sysarc.2010.06.003) — tier-1 — Journal of Systems Architecture
  - doi: 10.1016/j.sysarc.2010.06.003
  - openalex_id: W2004758929
  - published: 2010-06-21
  - accessed: 2026-12-18
- [Empirical validation of object-oriented metrics on open source software for fault prediction](https://doi.org/10.1109/tse.2005.112) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2005.112
  - openalex_id: W2128666163
  - published: 2005-10-01
  - accessed: 2026-12-18
- [Software fault prediction metrics: A systematic literature review](https://doi.org/10.1016/j.infsof.2013.02.009) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2013.02.009
  - openalex_id: W2160988203
  - published: 2013-02-21
  - accessed: 2026-12-18
- [Meta-analysis of Potentially Confounding Effect of Class Size on Associations between object-oriented Metrics and Maintainability](https://openalex.org/W2255451367) — tier-3 — Journal of Southeast University
  - openalex_id: W2255451367
  - published: 2008-09-01
  - accessed: 2026-12-18
- [A Study of Consistent and Inconsistent Changes to Code Clones](https://doi.org/10.1109/wcre.2007.7) — tier-1 — Working Conference on Reverse Engineering (WCRE)
  - doi: 10.1109/wcre.2007.7
  - openalex_id: W2145891223
  - published: 2007-10-01
  - accessed: 2026-12-18
- [Do code clones matter?](https://doi.org/10.1109/icse.2009.5070547) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2009.5070547
  - openalex_id: W2119887272
  - published: 2009-01-01
  - accessed: 2026-12-18
- [“Cloning considered harmful” considered harmful: patterns of cloning in software](https://doi.org/10.1007/s10664-008-9076-6) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-008-9076-6
  - openalex_id: W2090432523
  - published: 2008-07-24
  - accessed: 2026-12-18
- [Late propagation in software clones](https://doi.org/10.1109/icsm.2011.6080794) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2011.6080794
  - openalex_id: W2018890516
  - published: 2011-09-01
  - accessed: 2026-12-18
- [An investigation of the fault-proneness of clone evolutionary patterns](https://doi.org/10.1007/s11219-017-9375-5) — tier-1 — Software Quality Journal
  - doi: 10.1007/s11219-017-9375-5
  - openalex_id: W2626932320
  - published: 2017-06-13
  - accessed: 2026-12-18
- [Is Late Propagation a Harmful Code Clone Evolutionary Pattern? An Empirical Study](https://doi.org/10.1007/978-981-16-1927-4_11) — tier-3 — Springer eBooks
  - doi: 10.1007/978-981-16-1927-4_11
  - openalex_id: W3191599275
  - published: 2021-08-04
  - accessed: 2026-12-18
- [An Empirical Study of the Impacts of Clones in Software Maintenance](https://doi.org/10.1109/icpc.2011.14) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2011.14
  - openalex_id: W2100868036
  - published: 2011-06-01
  - accessed: 2026-12-18
- [A comparative study on the bug-proneness of different types of code clones](https://doi.org/10.1109/icsm.2015.7332455) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsm.2015.7332455
  - openalex_id: W2171368158
  - published: 2015-09-01
  - accessed: 2026-12-18
- [Bug-proneness and late propagation tendency of code clones: A Comparative study on different clone types](https://doi.org/10.1016/j.jss.2018.05.028) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2018.05.028
  - openalex_id: W2804316997
  - published: 2018-05-19
  - accessed: 2026-12-18
- [Hotspot Patterns: The Formal Definition and Automatic Detection of Architecture Smells](https://doi.org/10.1109/wicsa.2015.12) — tier-1 — Working IEEE/IFIP Conference on Software Architecture (WICSA)
  - doi: 10.1109/wicsa.2015.12
  - openalex_id: W1933119144
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Identifying and quantifying architectural debt](https://doi.org/10.1145/2884781.2884822) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/2884781.2884822
  - openalex_id: W2359516361
  - published: 2016-05-14
  - accessed: 2026-12-18
- [Architecture Anti-Patterns: Automatically Detectable Violations of Design Principles](https://doi.org/10.1109/tse.2019.2910856) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2019.2910856
  - openalex_id: W2941318293
  - published: 2019-04-24
  - accessed: 2026-12-18
- [A study of cyclic dependencies on defect profile of software components](https://doi.org/10.1016/j.jss.2013.07.039) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2013.07.039
  - openalex_id: W2083971713
  - published: 2013-07-27
  - accessed: 2026-12-18
- [Transition and defect patterns of components in dependency cycles during software evolution](https://doi.org/10.1109/csmr-wcre.2014.6747180) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/csmr-wcre.2014.6747180
  - openalex_id: W1979859315
  - published: 2014-02-01
  - accessed: 2026-12-18
- [On the relation between architectural smells and source code changes](https://doi.org/10.1002/smr.2398) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.2398
  - openalex_id: W3209353953
  - published: 2021-10-27
  - accessed: 2026-12-18
- [PageRank and criticality of architectural smells](https://doi.org/10.1145/3344948.3344982) — tier-1 — European Conference on Software Architecture
  - doi: 10.1145/3344948.3344982
  - openalex_id: W2971808104
  - published: 2019-09-09
  - accessed: 2026-12-18
- [Empirical study on the correlation among architectural smells](https://doi.org/10.1016/j.infsof.2026.108283) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2026.108283
  - openalex_id: W7172393291
  - published: 2026-08-04
  - accessed: 2026-12-18
- [Architectural Decay as Predictor of Issue- and Change-Proneness](https://doi.org/10.1109/icsa51549.2021.00017) — tier-1 — IEEE International Conference on Software Architecture (ICSA)
  - doi: 10.1109/icsa51549.2021.00017
  - openalex_id: W3131424883
  - published: 2021-03-01
  - accessed: 2026-12-18
- [Relating Architectural Decay and Sustainability of Software Systems](https://doi.org/10.1109/wicsa.2016.15) — tier-1 — Working IEEE/IFIP Conference on Software Architecture (WICSA)
  - doi: 10.1109/wicsa.2016.15
  - openalex_id: W2494335138
  - published: 2016-04-01
  - accessed: 2026-12-18
- [A Case Study in Locating the Architectural Roots of Technical Debt](https://doi.org/10.1109/icse.2015.146) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2015.146
  - openalex_id: W4229635402
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Experiences applying automated architecture analysis tool suites](https://doi.org/10.1145/3238147.3240467) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1145/3238147.3240467
  - openalex_id: W2888334439
  - published: 2018-09-03
  - accessed: 2026-12-18
- [Assessing the Capability of Code Smells to Support Software Maintainability Assessments : Empirical Inquiry and Methodological Approach](https://openalex.org/W2200579066) — tier-2 — NVA (Nasjonalt vitenarkiv)
  - openalex_id: W2200579066
  - published: 2012-01-01
  - accessed: 2026-12-18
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
- [Do They Really Smell Bad? A Study on Developers' Perception of Bad Code Smells](https://doi.org/10.1109/icsme.2014.32) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2014.32
  - openalex_id: W2140504739
  - published: 2014-09-01
  - accessed: 2026-12-18
- [Antipattern and Code Smell False Positives: Preliminary Conceptualization and Classification](https://doi.org/10.1109/saner.2016.84) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2016.84
  - openalex_id: W2403793401
  - published: 2016-03-01
  - accessed: 2026-12-18
- [Are SonarQube Rules Inducing Bugs?](https://doi.org/10.1109/saner48275.2020.9054821) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner48275.2020.9054821
  - openalex_id: W2995304420
  - published: 2020-02-01
  - accessed: 2026-12-18
- [A systematic literature review of actionable alert identification techniques for automated static code analysis](https://doi.org/10.1016/j.infsof.2010.12.007) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2010.12.007
  - openalex_id: W1984041362
  - published: 2010-12-25
  - accessed: 2026-12-18
- [Why don't software developers use static analysis tools to find bugs?](https://doi.org/10.1109/icse.2013.6606613) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2013.6606613
  - openalex_id: W4233410239
  - published: 2013-05-01
  - accessed: 2026-12-18
- [Case Studies of a Machine Learning Process for Improving the Accuracy of Static Analysis Tools](https://openalex.org/W2555255333) — tier-2 — UWSpace (University of Waterloo)
  - openalex_id: W2555255333
  - published: 2016-10-18
  - accessed: 2026-12-18
- [Do developers care about code smells? An exploratory survey](https://doi.org/10.1109/wcre.2013.6671299) — tier-1 — Working Conference on Reverse Engineering (WCRE)
  - doi: 10.1109/wcre.2013.6671299
  - openalex_id: W2083714857
  - published: 2013-10-01
  - accessed: 2026-12-18
- [How developers perceive smells in source code: A replicated study](https://doi.org/10.1016/j.infsof.2017.08.008) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2017.08.008
  - openalex_id: W2752705533
  - published: 2017-09-06
  - accessed: 2026-12-18
- [How Developers Perceive Code Smells and Antipatterns in Source Code: a Replicated Study - Raw Data](https://doi.org/10.17632/8n6k8dfw2f.1) — tier-2 — Data Archiving and Networked Services (DANS)
  - doi: 10.17632/8n6k8dfw2f.1
  - openalex_id: W2730429730
  - published: 2017-06-01
  - accessed: 2026-12-18
- [Do developers care about code smells? A replicated study from chile](https://doi.org/10.1109/chilecon.2017.8229526) — tier-1 — IEEE CHILEAN Conference on Electrical, Electronics Engineering, Information and Communication Technologies (CHILECON)
  - doi: 10.1109/chilecon.2017.8229526
  - openalex_id: W2781712527
  - published: 2017-10-01
  - accessed: 2026-12-18
- [Do Developers Focus on Severe Code Smells?](https://doi.org/10.1109/saner.2016.117) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2016.117
  - openalex_id: W2403814409
  - published: 2016-03-01
  - accessed: 2026-12-18
- [Are you smelling it? Investigating how similar developers detect code smells](https://doi.org/10.1016/j.infsof.2017.09.002) — tier-1 — Information and Software Technology
  - doi: 10.1016/j.infsof.2017.09.002
  - openalex_id: W2753082974
  - published: 2017-09-06
  - accessed: 2026-12-18
- [Developer-Driven Code Smell Prioritization](https://doi.org/10.1145/3379597.3387457) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/3379597.3387457
  - openalex_id: W3089863335
  - published: 2020-06-29
  - accessed: 2026-12-18
- [A Preliminary Interview Study on Developers’ Perceptions of Code Smell Detection in Industry](https://doi.org/10.1007/978-3-031-70245-7_24) — tier-1 — Communications in computer and information science
  - doi: 10.1007/978-3-031-70245-7_24
  - openalex_id: W4402400512
  - published: 2024-09-11
  - accessed: 2026-12-18
- [Investigating Developer Perception on Test Smells Using Better Code Hub : work in progress](https://openalex.org/W3000789082) — tier-2 — UvA-DARE (University of Amsterdam)
  - openalex_id: W3000789082
  - published: 2019-01-01
  - accessed: 2026-12-18
- [Developers perception on the severity of test smells: an empirical study](https://doi.org/10.48550/arxiv.2107.13902) — tier-2 — arXiv
  - doi: 10.48550/arxiv.2107.13902
  - openalex_id: W3183663780
  - published: 2021-07-29
  - accessed: 2026-12-18
- [A machine and deep learning analysis among SonarQube rules, product, and process metrics for fault prediction](https://doi.org/10.1007/s10664-022-10164-z) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-022-10164-z
  - openalex_id: W4298156561
  - published: 2022-10-01
  - accessed: 2026-12-18
- [Detecting false alarms from automatic static analysis tools: how far are we?](https://doi.org/10.1145/3510003.3510214) — tier-2 (also tier-1) — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/3510003.3510214
  - arxiv_id: 2202.05982v1
  - openalex_id: W4220988989
  - published: 2022-05-21
  - updated: 2022-02-12
  - accessed: 2026-12-18
- [Is there a "golden" feature set for static warning identification? an experimental evaluation](https://doi.org/10.1145/3239235.3239523) — tier-1 — ACM-IEEE International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/3239235.3239523
  - openalex_id: W2895443487
  - published: 2018-10-11
  - accessed: 2026-12-18
- [A Large-Scale Empirical Study of Actionable Warning Distribution Within Projects](https://doi.org/10.1109/tdsc.2024.3476315) — tier-1 — IEEE Transactions on Dependable and Secure Computing
  - doi: 10.1109/tdsc.2024.3476315
  - openalex_id: W4403209970
  - published: 2024-10-08
  - accessed: 2026-12-18
- [An Empirical Study of Class Rebalancing Methods for Actionable Warning Identification](https://doi.org/10.1109/tr.2023.3234982) — tier-1 — IEEE Transactions on Reliability
  - doi: 10.1109/tr.2023.3234982
  - openalex_id: W4319934114
  - published: 2023-01-24
  - accessed: 2026-12-18
- [An unsupervised feature selection approach for actionable warning identification](https://doi.org/10.1016/j.eswa.2023.120152) — tier-1 — Expert Systems with Applications
  - doi: 10.1016/j.eswa.2023.120152
  - openalex_id: W4367840771
  - published: 2023-05-03
  - accessed: 2026-12-18
- [AW4C: A Commit-Aware C Dataset for Actionable Warning Identification](https://doi.org/10.1145/3643991.3644885) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/3643991.3644885
  - openalex_id: W4400242270
  - published: 2024-04-15
  - accessed: 2026-12-18
- [Cross Project Actionable Warning Identification Using Hybrid PCA-MI with Machine Learning](https://doi.org/10.22266/ijies2024.1231.35) — tier-1 — International Journal of Intelligent Engineering and Systems
  - doi: 10.22266/ijies2024.1231.35
  - openalex_id: W4403775978
  - published: 2024-12-31
  - accessed: 2026-12-18
- [Tricorder: Building a Program Analysis Ecosystem](https://doi.org/10.1109/icse.2015.76) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1109/icse.2015.76
  - openalex_id: W4254666025
  - published: 2015-05-01
  - accessed: 2026-12-18
- [Lessons from Building Static Analysis Tools at Google](https://doi.org/10.1145/3188720) — tier-1 — Communications of the ACM
  - doi: 10.1145/3188720
  - openalex_id: W2784876765
  - published: 2018-03-26
  - accessed: 2026-12-18
  - publisher: Association for Computing Machinery (ACM)
- [Scaling static analyses at Facebook](https://doi.org/10.1145/3338112) — tier-1 — Communications of the ACM
  - doi: 10.1145/3338112
  - openalex_id: W2964232059
  - published: 2019-07-24
  - accessed: 2026-12-18
- [How Do Developers Act on Static Analysis Alerts? An Empirical Study of Coverity Usage](https://doi.org/10.1109/issre.2019.00040) — tier-1 — International Symposium on Software Reliability Engineering (ISSRE)
  - doi: 10.1109/issre.2019.00040
  - openalex_id: W3006613871
  - published: 2019-10-01
  - accessed: 2026-12-18
- [Visual Integration of Static and Dynamic Software Analysis in Code Reviews via Software City Visualization](https://doi.org/10.1109/vissoft64034.2024.00028) — tier-1 — IEEE Working Conference on Software Visualization (VISSOFT)
  - doi: 10.1109/vissoft64034.2024.00028
  - openalex_id: W4405522305
  - published: 2024-10-06
  - accessed: 2026-12-18
- [Learning to Recognize Actionable Static Code Warnings (is Intrinsically Easy)](https://arxiv.org/abs/2006.00444) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2006.00444v3
  - published: 2020-05-31
  - updated: 2021-01-10
  - accessed: 2026-12-18
- [Mining Fix Patterns for FindBugs Violations](https://arxiv.org/abs/1712.03201) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1712.03201v2
  - published: 2017-12-08
  - updated: 2018-10-09
  - accessed: 2026-12-18
- [Does Code Quality Affect Pull Request Acceptance? An empirical study](https://arxiv.org/abs/1908.09321) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1908.09321v1
  - published: 2019-08-25
  - updated: 2019-08-25
  - accessed: 2026-12-18
- [A Critical Comparison on Six Static Analysis Tools: Detection, Agreement, and Precision](https://arxiv.org/abs/2101.08832) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2101.08832v1
  - published: 2021-01-21
  - updated: 2021-01-21
  - accessed: 2026-12-18
- [Taking a Closer Look at Warnings Generated by PMD and SonarQube, their Rules and Compliance to Established Coding Standards](https://arxiv.org/abs/2603.00821) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2603.00821v1
  - published: 2026-02-28
  - updated: 2026-02-28
  - accessed: 2026-12-18
- [Machine Learning for Actionable Warning Identification: A Comprehensive Survey](https://arxiv.org/abs/2312.00324) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2312.00324v2
  - published: 2023-12-01
  - updated: 2024-10-06
  - accessed: 2026-12-18
- [Pre-trained Model-based Actionable Warning Identification: A Feasibility Study](https://arxiv.org/abs/2403.02716) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2403.02716v1
  - published: 2024-03-05
  - updated: 2024-03-05
  - accessed: 2026-12-18
- [SkipAnalyzer: A Tool for Static Code Analysis with Large Language Models](https://arxiv.org/abs/2310.18532) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2310.18532v2
  - published: 2023-10-27
  - updated: 2023-12-18
  - accessed: 2026-12-18
- [Utilizing Precise and Complete Code Context to Guide LLM in Automatic False Positive Mitigation](https://arxiv.org/abs/2411.03079) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2411.03079v2
  - published: 2024-11-05
  - updated: 2025-05-31
  - accessed: 2026-12-18
- [CodeCureAgent: Automatic Classification and Repair of Static Analysis Warnings](https://arxiv.org/abs/2509.11787) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2509.11787v5
  - published: 2025-09-15
  - updated: 2026-04-13
  - accessed: 2026-12-18
- [Beyond Benchmarks: Evaluating Large Language Models and Agentic Patterns for Static Code Analysis Warning Classification](https://arxiv.org/abs/2611.19086) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2611.19086v1
  - published: 2026-11-14
  - updated: 2026-11-14
  - accessed: 2026-12-18
- [Ghost Echoes Revealed: Benchmarking Maintainability Metrics and Machine Learning Predictions Against Human Assessments](https://arxiv.org/abs/2408.10754) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2408.10754v1
  - published: 2024-08-20
  - updated: 2024-08-20
  - accessed: 2026-12-18
- [SmellCC: A Tool for Automated Code Smells Remediation](https://arxiv.org/abs/2608.09477) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3832783.3834611
  - arxiv_id: 2608.09477v1
  - published: 2026-08-10
  - updated: 2026-08-10
  - accessed: 2026-12-18
- [Code Smells Detection via Modern Code Review: A Study of the OpenStack and Qt Communities](https://arxiv.org/abs/2205.07535) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2205.07535v1
  - published: 2022-05-16
  - updated: 2022-05-16
  - accessed: 2026-12-18
- [Understanding Code Smell Detection via Code Review: A Study of the OpenStack Community](https://arxiv.org/abs/2103.11446) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2103.11446v1
  - published: 2021-03-21
  - updated: 2021-03-21
  - accessed: 2026-12-18
- [Hearing the voice of experts: Unveiling Stack Exchange communities' knowledge of test smells](https://arxiv.org/abs/2305.03431) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2305.03431v1
  - published: 2023-05-05
  - updated: 2023-05-05
  - accessed: 2026-12-18
- [Untangling the Spaghetti Code in Game Development: A Review of Challenges and Academic Solutions](https://arxiv.org/abs/2609.30349) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2609.30349v1
  - published: 2026-09-24
  - updated: 2026-09-24
  - accessed: 2026-12-18
- ["Project smells" -- Experiences in Analysing the Software Quality of ML Projects with mllint](https://arxiv.org/abs/2201.08246) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2201.08246v1
  - published: 2022-01-20
  - updated: 2022-01-20
  - accessed: 2026-12-18
- [Empirical Characterization of Logging Smells in Machine Learning Code](https://arxiv.org/abs/2601.05540) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2601.05540v1
  - published: 2026-01-09
  - updated: 2026-01-09
  - accessed: 2026-12-18
- [Leveraging Game-Based Platform to Teach Code Refactoring: An Experience with Refactoria](https://arxiv.org/abs/2609.40086) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2609.40086v1
  - published: 2026-09-30
  - updated: 2026-09-30
  - accessed: 2026-12-18
- [An extensive comparison of bug prediction approaches](https://doi.org/10.1109/msr.2010.5463279) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1109/msr.2010.5463279
  - openalex_id: W2163732854
  - published: 2010-05-01
  - accessed: 2026-12-18
- [Which process metrics can significantly improve defect prediction models? An empirical study](https://doi.org/10.1007/s11219-014-9241-7) — tier-1 — Software Quality Journal
  - doi: 10.1007/s11219-014-9241-7
  - openalex_id: W2045116160
  - published: 2014-06-17
  - accessed: 2026-12-18
- [A review of process metrics in defect prediction studies](https://openalex.org/W189600981) — tier-3 — Metody Informatyki Stosowanej
  - openalex_id: W189600981
  - published: 2011-01-01
  - accessed: 2026-12-18
- [Within-Project Defect Prediction of Infrastructure-as-Code Using Product and Process Metrics](https://doi.org/10.1109/tse.2021.3051492) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2021.3051492
  - openalex_id: W3118657661
  - published: 2021-01-14
  - accessed: 2026-12-18
- [On the relationship between change coupling and software defects](https://doi.org/10.1109/WCRE.2009.19) — tier-1 — 2009 16th Working Conference on Reverse Engineering
  - doi: 10.1109/wcre.2009.19
  - openalex_id: W2111517663
  - published: 2009-01-01
  - accessed: 2026-12-18
  - publisher: IEEE
- [The relationship between evolutionary coupling and defects in large industrial software](https://doi.org/10.1002/smr.1842) — tier-1 — Journal of Software: Evolution and Process
  - doi: 10.1002/smr.1842
  - openalex_id: W2587703861
  - published: 2017-02-07
  - accessed: 2026-12-18
- [The effect of evolutionary coupling on software defects: an industrial case study on a legacy system](https://doi.org/10.1145/2652524.2652577) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/2652524.2652577
  - openalex_id: W2002554536
  - published: 2014-09-18
  - accessed: 2026-12-18
- [Towards a Severity and Activity based Assessment of Code Smells](https://doi.org/10.1016/j.procs.2017.10.040) — tier-1 — Procedia Computer Science
  - doi: 10.1016/j.procs.2017.10.040
  - openalex_id: W2763663065
  - published: 2017-01-01
  - accessed: 2026-12-18
- [Prioritization of smelly classes: A two phase approach (Reducing refactoring efforts)](https://doi.org/10.1109/ciact.2017.7977311) — tier-1 — International Conference on Computational Intelligence & Communication Technology (CICT)
  - doi: 10.1109/ciact.2017.7977311
  - openalex_id: W2735119047
  - published: 2017-02-01
  - accessed: 2026-12-18
- [Unraveling the Impact of Code Smell Agglomerations on Code Stability](https://doi.org/10.1109/icsme58944.2024.00049) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme58944.2024.00049
  - openalex_id: W4405602474
  - published: 2024-10-06
  - accessed: 2026-12-18
- [Effort-Aware Defect Prediction Models](https://doi.org/10.1109/csmr.2010.18) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2010.18
  - openalex_id: W2149014999
  - published: 2010-03-01
  - accessed: 2026-12-18
- [Revisiting common bug prediction findings using effort-aware models](https://doi.org/10.1109/ICSM.2010.5609530) — tier-1 — 2010 IEEE International Conference on Software Maintenance
  - doi: 10.1109/icsm.2010.5609530
  - openalex_id: W2051978688
  - published: 2010-09-01
  - accessed: 2026-12-18
  - publisher: IEEE
- [Effort-aware just-in-time defect prediction: simple unsupervised models could be better than supervised models](https://doi.org/10.1145/2950290.2950353) — tier-1 — ACM Joint European Software Engineering Conference and Symposium on the Foundations of Software Engineering (ESEC/FSE)
  - doi: 10.1145/2950290.2950353
  - openalex_id: W2548915941
  - published: 2016-11-01
  - accessed: 2026-12-18
- [Code Churn: A Neglected Metric in Effort-Aware Just-in-Time Defect Prediction](https://doi.org/10.1109/esem.2017.8) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1109/esem.2017.8
  - openalex_id: W2774919641
  - published: 2017-11-01
  - accessed: 2026-12-18
- [Supervised vs Unsupervised Models: A Holistic Look at Effort-Aware Just-in-Time Defect Prediction](https://doi.org/10.1109/icsme.2017.51) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme.2017.51
  - openalex_id: W2767894374
  - published: 2017-09-01
  - accessed: 2026-12-18
- [Revisiting supervised and unsupervised models for effort-aware just-in-time defect prediction](https://doi.org/10.1007/s10664-018-9661-2) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-018-9661-2
  - openalex_id: W2898383220
  - published: 2018-10-27
  - accessed: 2026-12-18
- [Ranking Refactoring Suggestions Based on Historical Volatility](https://doi.org/10.1109/csmr.2011.7) — tier-1 — Euromicro Conference on Software Maintenance and Reengineering (CSMR)
  - doi: 10.1109/csmr.2011.7
  - openalex_id: W2108005439
  - published: 2011-03-01
  - accessed: 2026-12-18
- [Context-based code smells prioritization for prefactoring](https://doi.org/10.1109/icpc.2016.7503705) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc.2016.7503705
  - openalex_id: W2472384644
  - published: 2016-05-01
  - accessed: 2026-12-18
- [Building empirical support for automated code smell detection](https://doi.org/10.1145/1852786.1852797) — tier-1 — International Symposium on Empirical Software Engineering and Measurement (ESEM)
  - doi: 10.1145/1852786.1852797
  - openalex_id: W1999993570
  - published: 2010-09-16
  - accessed: 2026-12-18
- [The Scent of a Smell: An Extensive Comparison Between Textual and Structural Smells](https://doi.org/10.1109/tse.2017.2752171) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2017.2752171
  - openalex_id: W4253136463
  - published: 2017-09-14
  - accessed: 2026-12-18
- [Exploring the Eradication of Code Smells: An Empirical and Theoretical Perspective](https://doi.org/10.1155/2010/820103) — tier-1 — Advances in Software Engineering
  - doi: 10.1155/2010/820103
  - openalex_id: W2156168162
  - published: 2010-03-17
  - accessed: 2026-12-18
- [Understanding Code Smell Detection via Code Review: A Study of the OpenStack Community](https://doi.org/10.1109/icpc52881.2021.00038) — tier-1 — IEEE International Conference on Program Comprehension (ICPC)
  - doi: 10.1109/icpc52881.2021.00038
  - openalex_id: W3175279244
  - published: 2021-05-01
  - accessed: 2026-12-18
- [Code smells detection via modern code review: a study of the OpenStack and Qt communities](https://doi.org/10.1007/s10664-022-10178-7) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-022-10178-7
  - openalex_id: W4280612920
  - published: 2022-07-04
  - accessed: 2026-12-18
- [On the relation of refactorings and software defect prediction](https://doi.org/10.1145/1370750.1370759) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/1370750.1370759
  - openalex_id: W1973306813
  - published: 2008-05-10
  - accessed: 2026-12-18
- [Rubbing salt in the wound? A large-scale investigation into the effects of refactoring on security](https://doi.org/10.1007/s10664-023-10287-x) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-023-10287-x
  - openalex_id: W4378072131
  - published: 2023-05-24
  - accessed: 2026-12-18
- [The impact of tangled code changes](https://doi.org/10.1109/msr.2013.6624018) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1109/msr.2013.6624018
  - openalex_id: W2139885493
  - published: 2013-05-01
  - accessed: 2026-12-18
- [The impact of tangled code changes on defect prediction models](https://doi.org/10.1007/s10664-015-9376-6) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-015-9376-6
  - openalex_id: W2093897789
  - published: 2015-04-16
  - accessed: 2026-12-18
- [Untangling fine-grained code changes](https://doi.org/10.1109/saner.2015.7081844) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2015.7081844
  - openalex_id: W2097227214
  - published: 2015-03-01
  - accessed: 2026-12-18
- [Non-essential changes in version histories](https://doi.org/10.1145/1985793.1985842) — tier-1 — ACM/IEEE International Conference on Software Engineering: Companion Proceedings (ICSE-Companion)
  - doi: 10.1145/1985793.1985842
  - openalex_id: W2149672479
  - published: 2011-05-21
  - accessed: 2026-12-18
- [Comparing fine-grained source code changes and code churn for bug prediction](https://doi.org/10.1145/1985441.1985456) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/1985441.1985456
  - openalex_id: W2027806980
  - published: 2011-05-21
  - accessed: 2026-12-18
- [The impact of refactoring changes on the SZZ algorithm: An empirical study](https://doi.org/10.1109/saner.2018.8330225) — tier-1 — IEEE International Conference on Software Analysis, Evolution and Reengineering (SANER)
  - doi: 10.1109/saner.2018.8330225
  - openalex_id: W2796283679
  - published: 2018-03-01
  - accessed: 2026-12-18
- [Incremental origin analysis of source code files](https://doi.org/10.1145/2597073.2597111) — tier-1 — International Conference on Mining Software Repositories (MSR)
  - doi: 10.1145/2597073.2597111
  - openalex_id: W2049576151
  - published: 2014-05-31
  - accessed: 2026-12-18
- [Predicting faults using the complexity of code changes](https://doi.org/10.1109/ICSE.2009.5070510) — tier-1 — 2009 IEEE 31st International Conference on Software Engineering
  - accessed: 2026-12-18
  - publisher: IEEE
- [Change bursts as defect predictors](https://doi.org/10.1109/ISSRE.2010.25) — tier-1 — 2010 IEEE 21st International Symposium on Software Reliability Engineering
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
- [An Extensive Analysis of Efficient Bug Prediction Configurations](https://scg.unibe.ch/assets/archive/papers/Osma17f-EfficientBugPrediction.pdf) — tier-2 — scg.unibe.ch
- [Supervised vs Unsupervised Models: A Holistic Look at Effort-Aware Just-in-Time Defect Prediction](https://xin-xia.github.io/publication/icsme173.pdf) — tier-3 — xin-xia.github.io
- [On effort-aware metrics for defect prediction (ASE 2023 journal-first)](https://www.se.cs.uni-saarland.de/conferences/ASE/ase2023/details/ase-2023/ase-2023-journal-first-papers/18/On-effort-aware-metrics-for-defect-prediction.html) — tier-2 — se.cs.uni-saarland.de
  - accessed: 2026-12-18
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
- [A Field Study of Refactoring Challenges and Benefits](https://www.microsoft.com/en-us/research/?p=163533) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2012-11-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [An Empirical Study of Refactoring Challenges and Benefits at Microsoft](https://www.microsoft.com/en-us/research/?p=167039) — tier-1 — microsoft.com (Microsoft Research)
  - published: 2014-07-01
  - updated: 2018-10-17
  - accessed: 2026-12-18
- [A Longitudinal Study of Identifying and Paying Down Architectural Debt](https://par.nsf.gov/biblio/10116992) — tier-1 — par.nsf.gov (NSF Public Access Repository; ICSE-SEIP 2019)
  - doi: 10.1109/icse-seip.2019.00026
  - published: 2019-05
  - accessed: 2026-12-18
- [Technical Debt Friction for Maintenance Prioritization: An Industrial Multi-Case Study](https://arxiv.org/abs/2607.01850) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2607.01850v1
  - published: 2026-07-02
  - updated: 2026-07-02
  - accessed: 2026-12-18
- [Impact of Refactoring on Quality Metrics in Android Applications](https://etsmtl.ca/en/news/impact-refactoring-quality-metrics-android-applications) — tier-2 — etsmtl.ca (ÉTS Montréal news)
  - published: 2021-11-24
  - updated: 2024-05-09
  - accessed: 2026-12-18
- [Assessing the Bug-Proneness of Refactored Code: A Longitudinal Multi-Project Study](https://arxiv.org/abs/2505.08005) — tier-2 — arxiv.org
  - published: 2025-05-12
  - accessed: 2026-12-18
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
- [How We Refactor, and How We Know It](https://doi.org/10.1109/TSE.2011.41) — tier-1 — IEEE Transactions on Software Engineering
  - doi: 10.1109/tse.2011.41
  - openalex_id: W2113157806
  - published: 2011-12-29
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Empirical Studies on Software Refactoring Techniques in the Industrial Setting](https://doi.org/10.17762/turcomat.v12i3.995) — tier-1 — Türk bilgisayar ve matematik eğitimi dergisi
  - doi: 10.17762/turcomat.v12i3.995
  - openalex_id: W3152899575
  - published: 2021-04-11
  - accessed: 2026-12-18
- [A Compositional Deadlock Detector for Android Java](https://doi.org/10.1109/ase51524.2021.9678572) — tier-1 — IEEE/ACM International Conference on Automated Software Engineering (ASE)
  - doi: 10.1109/ase51524.2021.9678572
  - openalex_id: W4206637743
  - published: 2021-11-01
  - accessed: 2026-12-18
- [Sorald: Automatic Patch Suggestions for SonarQube Static Analysis Violations](https://doi.org/10.1109/tdsc.2022.3167316) — tier-2 (also tier-1) — IEEE Transactions on Dependable and Secure Computing
  - doi: 10.1109/tdsc.2022.3167316
  - arxiv_id: 2103.12033v2
  - openalex_id: W3138622308
  - published: 2022-04-13
  - updated: 2022-01-11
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
- [30 Years of Software Refactoring Research: A Systematic Literature Review](https://arxiv.org/abs/2007.02194) — tier-2 — arxiv.org
  - published: 2020-07-04
  - accessed: 2026-12-18
- [An Interactive and Dynamic Search-Based Approach to Software Refactoring Recommendations](https://doi.org/10.1109/TSE.2018.2872711) — tier-1 — IEEE Transactions on Software Engineering
  - accessed: 2026-12-18
  - publisher: Institute of Electrical and Electronics Engineers (IEEE)
- [Technical Debt Prioritization: State of the Art. A Systematic Literature Review](https://arxiv.org/abs/1904.12538) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 1904.12538v2
  - published: 2019-04-29
  - updated: 2020-01-30
  - accessed: 2026-12-18
- [Prioritize technical debt (CodeScene blog)](https://codescene.com/blog/prioritize-technical-debt/) — tier-3 — codescene.com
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
- [A Longitudinal Study of Identifying and Paying Down Architectural Debt](https://arxiv.org/abs/1811.12904) — tier-2 — arxiv.org
  - published: 2018-11-30
  - accessed: 2026-12-18
- [RefAgent: A Multi-agent LLM-based Framework for Automatic Software Refactoring](https://arxiv.org/abs/2511.03153v1) — tier-2 — arxiv.org
  - published: 2025-11-05
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/abs/2503.14340) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2503.14340v2
  - published: 2025-03-18
  - updated: 2025-03-27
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
- [Exploring the potential of general purpose LLMs in automated software refactoring: an empirical study](https://doi.org/10.1007/s10515-025-00500-0) — tier-2 (also tier-1) — Automated Software Engineering
  - doi: 10.1007/s10515-025-00500-0
  - arxiv_id: 2411.04444v1
  - openalex_id: W4408077546
  - published: 2025-03-01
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
- [How Do I Refactor This? An Empirical Study on Refactoring Trends and Topics in Stack Overflow](https://arxiv.org/abs/2110.12229) — tier-2 — arXiv (cs.SE)
  - doi: 10.1007/s10664-021-10045-x
  - arxiv_id: 2110.12229v1
  - published: 2021-10-23
  - updated: 2021-10-23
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
- [Next-Generation Refactoring: Combining LLM Insights and IDE Capabilities for Extract Method](https://doi.org/10.1109/icsme58944.2024.00034) — tier-1 — IEEE International Conference on Software Maintenance (ICSM)
  - doi: 10.1109/icsme58944.2024.00034
  - openalex_id: W4405602392
  - published: 2024-10-06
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
- [An Empirical Study on the Potential of LLMs in Automated Software Refactoring (RefactoringMirror)](https://arxiv.org/html/2411.04444v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [Together We Go Further: LLMs and IDE Static Analysis for Extract Method Refactoring (Pomian et al.)](https://arxiv.org/html/2401.15298v2) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [MANTRA: Enhancing Automated Method-Level Refactoring with Contextual RAG and Multi-Agent LLM Collaboration](https://arxiv.org/html/2503.14340v2) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [SWE-Refactor: A Repository-Level Benchmark for Real-World LLM-Based Code Refactoring (Xu, Yang and Chen)](https://arxiv.org/html/2602.03712v1) — tier-2 — arxiv.org
  - accessed: 2026-12-18
- [RefactorBench: Evaluating Stateful Reasoning in Language Agents Through Code](https://arxiv.org/abs/2503.07832) — tier-2 — arXiv (cs.AI)
  - arxiv_id: 2503.07832v1
  - published: 2025-03-10
  - updated: 2025-03-10
  - accessed: 2026-12-18
- [When LLM-Generated Refactorings Ripple: An Empirical Study of Repository Adoption Readiness](https://arxiv.org/abs/2610.24790) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2610.24790v1
  - published: 2026-10-17
  - updated: 2026-10-17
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
- [RAID: Tool Support for Refactoring-Aware Code Reviews](https://arxiv.org/abs/2103.11453) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2103.11453v1
  - published: 2021-03-21
  - updated: 2021-03-21
  - accessed: 2026-12-18
- [Testora: Using Natural Language Intent to Detect Behavioral Regressions](https://arxiv.org/abs/2503.18597) — tier-2 — arxiv.org
  - published: 2025-03-24
  - accessed: 2026-12-18
- [ChangeGuard: Validating Code Changes via Pairwise Learning-Guided Execution](https://arxiv.org/abs/2410.16092) — tier-2 — arxiv.org
  - published: 2024-10-21
  - accessed: 2026-12-18
- [Foundation Models as Oracles for Refactoring Correctness Detection](https://arxiv.org/abs/2605.02096) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2605.02096v3
  - published: 2026-05-03
  - updated: 2026-08-13
  - accessed: 2026-12-18
- [Deep Learning-based Code Reviews: A Paradigm Shift or a Double-Edged Sword?](https://arxiv.org/abs/2411.11401) — tier-2 — arxiv.org
  - published: 2024-11-18
  - accessed: 2026-12-18
- [AI-generated code refactoring (CodeScene blog)](https://codescene.com/blog/ai-generated-code-refactoring) — tier-3 — codescene.com
  - accessed: 2026-12-18
- [How to use generative AI for automating code remediation at scale (Moderne blog)](https://moderne.ai/blog/generative-ai-for-automating-code-remediation-at-scale) — tier-3 — moderne.ai
  - published: 2023-07-21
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
