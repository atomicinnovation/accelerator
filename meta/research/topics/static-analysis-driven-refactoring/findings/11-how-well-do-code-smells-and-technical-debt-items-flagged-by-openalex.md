---
type: "topic-research"
id: "11-how-well-do-code-smells-and-technical-debt-items-flagged-by-openalex"
title: "How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?"
date: "2026-12-18T00:28:21+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?"
source_profile: "openalex"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T00:28:21+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?

## Question

To what extent do the code smells and technical-debt items that static-analysis
tools report match what developers themselves consider worth refactoring, and
how often are those reports false positives or otherwise not worth acting on?

## Findings

**Short answer.** Agreement is partial and depends heavily on the kind of
smell or rule. Developers fairly reliably endorse size, complexity and
duplication smells. They mostly dismiss or fail to notice smells about how
responsibility is split between classes, about encapsulation and about
inheritance. Only a small minority of SonarQube-style debt rules shows any
measurable link to faults, and where a link exists it is small. The literature
gives no single, transferable false-positive rate. Across tools and studies,
though, a large share of flagged items, often the majority, turns out to be
either wrong or not worth acting on. Tool output is best read as a candidate
list, not a refactoring backlog.

### Two different meanings of "false positive"

The literature separates two ways a flag can fail. Anyone driving refactoring
from tool output needs to keep them apart:

- **False positives.** The flagged code is not actually problematic.
- **Non-actionable true positives.** The flag is technically correct against
  the rule, but developers would not, or should not, spend effort fixing it.

Arcelli Fontana et al. (SANER 2016) note that anti-patterns and smells are
"ubiquitous in real world programs". They add that empirical studies have
found many of them "not to be as detrimental to quality as previously
conjectured". Their classification of smell false positives goes beyond
detector inaccuracy. Code can match a smell definition and still be an
intentional, justified design, for example one imposed by a framework,
generated code, or a deliberate pattern. So precision measured against the
rule definition and precision measured against developer judgement are
different numbers. Zhao's Waterloo dissertation (2016) states the same two
problems for static analysis in general: "a high false positive rate" and "a
high rate of non-actionable true positives".

### Which smells developers agree with

Several studies test the "gap between theory and practice" directly:

- **Yamashita and Moonen (WCRE 2013)** surveyed developers in many countries.
  They asked whether smells, and the tools that report them, are meaningful
  quality concepts to practitioners at all.
- **Palomba et al. (ICSM 2014)** showed developers real instances of a dozen
  smell types from open-source systems and asked whether each was a design
  problem.
- **Taibi, Janes and Lenarduzzi (Information and Software Technology 2017)**
  replicated both designs and published their raw data.
- **Ancán and Cares (CHILECON 2017)** repeated the survey with Chilean
  developers.

These studies agree on a broad pattern.

**Smells developers usually recognise.** These are smells visible directly in
the code's size and intricacy: God or Blob Class, Long Method, Complex Class,
Spaghetti Code and Duplicated Code. In Palomba et al.'s results, these
complexity and length smells were the ones most often judged real problems.
Developer experience also mattered less for them than for other smells.
Yamashita and Moonen's respondents named duplicated code and long methods
among the issues they cared about most.

**Smells developers usually dismiss or miss.** These depend on how
responsibility is split between classes: Feature Envy, Middle Man, Lazy Class,
Refused Bequest, Class Data Should Be Private and similar encapsulation or
inheritance smells. Developers often judged such instances acceptable or
intentional design. When they noticed them at all, it was mostly in systems
they knew well. Taibi et al.'s replication adds an important twist.
Developers rated many smells as harmful in the abstract, but often failed to
recognise the same smells in real code. Concern stated in a survey therefore
overstates how far developers would endorse concrete tool-flagged instances.

**Recognised smells are not always acted on as the tool expects.** Saika et
al. (SANER 2016) tracked how developers handled severe smells. Developers
"focus on only particular types of severe smells". Refactoring also often
failed to lower the tool's metric-based severity score.

**Agreement between developers is limited too.** Hozano et al. (Information
and Software Technology 2017) found that even developers with similar
backgrounds agree only to a limited degree on which code smells. Pecorelli
et al. (MSR 2020) argue that metric-based severity ranking "may not be
enough" because it ignores how developers perceive design issues, and they
propose prioritising smells by developers' own judgements. Ribeiro, Fernandes
and Figueiredo's industrial interview study (2024) continues this line for
detection tools in practice.

**Test smells follow the same pattern.** Studies of test smells report that
developers treat only some types as important and rate many detector warnings
as low severity. Examples are Schvarcbacher et al.'s Better Code Hub study and
Campos, Rocha and Machado's 2021 severity survey.

### How well technical-debt rules track real harm

SonarQube presents its rules as signals of "something wrong in the code that
will soon be reflected in a fault or will increase maintenance effort". A
series of studies by Lenarduzzi, Taibi, Lomio, Saarimäki and colleagues tested
that claim on open-source Java projects. They used the SZZ algorithm to trace
fault fixes back to the commits that introduced the faults.

- **"Are SonarQube Rules Inducing Bugs?" (SANER 2020).** Companies "were not
  confident in the usefulness of the rules proposed by SonarQube" and
  commissioned this study. It reports that only a small subset of the roughly
  two hundred rules examined showed any fault-proneness. SonarQube's own
  classification of rules (for example "bug" versus "code smell") did not
  reliably pick out which rules those were.
- **Journal of Systems and Software (2020).** This large-scale study's title
  states its result: "Some SonarQube issues have a significant but small
  effect on faults and changes". In this line of work, more rules associate
  with change-proneness than with fault-proneness. Most rules are therefore
  better read as signals of maintenance cost than as fault predictors.
- **Empirical Software Engineering (2022).** This study predicted
  fault-inducing commits across 29 Java projects. It treated SonarQube rule
  violations as one feature family alongside product and process metrics,
  not as a sufficient predictor on their own.

Taken together, the debt a tool reports is a weak proxy for debt that harms
quality:

- Triaging by built-in severity is a poor guide to fault risk.
- Rule counts or a technical-debt index should not be read as a fault-risk
  metric.
- What value the rules have lies mainly in maintainability, and in
  combination with process signals such as churn.

Exact rule lists, counts and coefficients are in the full papers, not in the
records consulted. Check them there before quoting.

### False-positive and non-actionable rates

No single false-positive rate holds across tools. Reported figures vary by:

- tool;
- rule set;
- language;
- above all, whether "false" is judged against the rule's definition or
  against developer intent.

The qualitative evidence is consistent, though: most alerts are never acted
on.

- **Actionable alert identification is a research field because of this.**
  Heckman and Williams' systematic review (Information and Software
  Technology, 2011) surveys this whole line of work. It exists because
  analysers emit large volumes of alerts of which only a minority are acted
  on.
- **Coverity in the field.** Imtiaz et al. (ISSRE 2019) studied how
  developers acted on Coverity alerts in five large open-source projects,
  Linux and Firefox among them. Only a minority of alerts were fixed. The
  ones that were fixed were often fixed with small, local changes.
- **Distrust is the barrier.** Johnson et al. (ICSE 2013) interviewed 20
  developers. All of them felt static analysis was beneficial. Yet false
  positives and the way warnings were presented were the main reasons they
  underused the tools.

### Learning from developers' triage history

**Actionable warning identification (AWI)** trains classifiers on whether
developers historically acted on warnings, and uses them to rank or prune new
ones. The early results looked very strong:

- Wang, Wang and Wang (ESEM 2018) identified a compact "golden" feature set.
- Follow-on work reported near-perfect accuracy with those features.

Kang, Aw and Lo (ICSE 2022) asked "how far are we?" and found those results
inflated. Data leakage and duplicated warnings shared between training and
test sets had pushed the scores up. Once these were corrected, performance
fell substantially. Later work explains why such filters are fragile:

- **Class imbalance:** actionable warnings are far outnumbered by unactionable
  ones (Ge et al., IEEE Transactions on Reliability 2023).
- **Within-project distribution:** how actionable warnings are spread within a
  project affects model performance (Ge et al., IEEE TDSC 2024).
- **Cold start:** cross-project AWI, for projects with little or no triage
  history, remains an open problem (Hybrid PCA-MI, 2024).
- **Small datasets and weak labels:** the motivation for AW4C (MSR 2024).
- **Redundant features:** targeted by unsupervised feature selection work
  (Expert Systems with Applications, 2023).

All of this evidence comes from offline benchmarks. None of the records
reports a deployed filter with a measured before-and-after drop in warning
volume or triage effort. History-trained filters are most credible within one
project that has plenty of labelled history. Expect performance well below the
published near-perfect figures, and evaluate on time-ordered, de-duplicated
data from your own codebase.

### Where and how warnings are shown

The strongest lever on whether developers act on warnings is where they
appear in the workflow:

- **Google.** Tricorder (Sadowski et al., ICSE 2015) posts analyser findings
  as code-review comments on changed code only. Each comment carries "Please
  fix" and "Not useful" feedback controls. Analysers that keep a high
  not-useful rate are tuned or removed. "Lessons from building static analysis
  tools at Google" (CACM 2018) generalises this. Findings shown at compile or
  review time, on code the developer is already touching, get acted on far
  more than findings in batch dashboards.
- **Facebook.** "Scaling static analyses at Facebook" (Distefano et al., CACM
  2019) reports that Infer results delivered as batch issue lists had a fix
  rate close to zero. Reporting the same kind of issue as comments on the
  developer's diff gave a fix rate of around 70%.

Neither company ran a controlled experiment. Each introduced diff-time
placement together with explanations, suggested fixes and a tight budget for
false positives, so the gain cannot be attributed to explanation alone. These
reports also concern bug and correctness analysers, not smells or debt items.
Given how often developers dismiss smell warnings, the large fix rates may not
carry over to maintainability findings. Newer design work on review-time
visualisation (Krause-Glau et al., VISSOFT 2024) presents designs, not
measured changes in how often developers act.

### Implications for static-analysis-driven refactoring

- **Weight by smell type.** Prioritise size, complexity and duplication
  smells. Treat responsibility-distribution and inheritance smells as
  candidates that need human judgement.
- **Don't treat debt as fault risk.** Do not read SonarQube severity or
  aggregate debt scores as fault risk. At best they are weak maintainability
  signals, and only a few rules carry any fault signal.
- **Suppress justified designs.** Suppress flags that match an intentional
  design (framework-imposed, generated or deliberate), so they are not counted
  as debt.
- **Present findings at review time.** Show findings during review, on changed
  code only, with a feedback loop that prunes noisy rules. Treat learned
  filters as a project-local aid that must be validated, not a solved problem.

### Limits of the evidence

- Most perception studies are small, from tens to a few hundred developers,
  and centre on object-oriented Java.
- The SonarQube fault studies come from one research group's work on
  open-source Java. They inherit SZZ's labelling noise and use rule versions
  from around 2019–2020.
- The OpenAlex records give abridged abstracts, so per-smell rankings and
  effect sizes above are the papers' headline conclusions, not figures
  recomputed from their tables.
- Rankings and rates should be treated as directional.

## Sources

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
- [Some SonarQube issues have a significant but small effect on faults and changes. A large-scale empirical study](https://doi.org/10.1016/j.jss.2020.110750) — tier-1 — Journal of Systems and Software
  - doi: 10.1016/j.jss.2020.110750
  - openalex_id: W2970665562
  - published: 2020-07-23
  - accessed: 2026-12-18
- [A machine and deep learning analysis among SonarQube rules, product, and process metrics for fault prediction](https://doi.org/10.1007/s10664-022-10164-z) — tier-1 — Empirical Software Engineering
  - doi: 10.1007/s10664-022-10164-z
  - openalex_id: W4298156561
  - published: 2022-10-01
  - accessed: 2026-12-18
- [Detecting false alarms from automatic static analysis tools: how far are we?](https://doi.org/10.1145/3510003.3510214) — tier-1 — ACM/IEEE International Conference on Software Engineering (ICSE)
  - doi: 10.1145/3510003.3510214
  - openalex_id: W4220988989
  - published: 2022-05-21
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
- [Lessons from building static analysis tools at Google](https://doi.org/10.1145/3188720) — tier-1 — Communications of the ACM
  - doi: 10.1145/3188720
  - openalex_id: W2784876765
  - published: 2018-03-26
  - accessed: 2026-12-18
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
