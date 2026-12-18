---
type: "topic-research"
id: "11-how-well-do-code-smells-and-technical-debt-items-flagged-by-arxiv"
title: "How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show?

## Question

How closely do the code smells and technical-debt items that static-analysis
tools (SonarQube, PMD, FindBugs and similar) flag match what developers
themselves judge worth refactoring, and how often are the tools' warnings
false positives?

## Findings

The arXiv literature on automated static analysis tools (ASATs) points one way
on both halves of the question. Tools flag much more than developers act on.
Only a subset of flagged items has a measurable link to the faults and changes
that would justify refactoring, and where there is a link it is small.
Published false-alarm rates are high, and so far nobody has shown that
learned filters reliably close the gap. Many of the retrieved records are
abstracts cut off before their results. Several of the specific numbers a
reader would want are therefore **unsupported** here, and they are marked
that way below rather than estimated.

### What developers act on versus what tools flag

The most direct proxy in this work for "worth refactoring" is whether
developers actually fix a warning. Yang, Menzies and colleagues studied a
FindBugs dataset in which only 5,675 of 31,058 warnings, about 18%, were
"actionable", meaning developers did not ignore them. On that data roughly
four in five warnings went unaddressed. Liu et al. tracked a large number of
fixed and unfixed FindBugs violations across software revisions. They found
that the violations developers fix are distributed differently from the
violations the tool detects, "in terms of occurrences, spread and
categories". Developers are therefore applying their own prioritisation,
systematically different from the tool's, and the authors propose using fix
history to rank violations. The abstract does not say which categories
developers favour. The evidence also comes from FindBugs, so it may not carry
over to SonarQube or PMD rule sets.

The retrieved records give no ranked list of SonarQube or PMD rule categories
that developers fix versus suppress. They have no data on suppression itself
(`@SuppressWarnings`, `NOSONAR`) and no PMD-specific category data. All of
that is **unsupported**. A related study by Lenarduzzi et al. asks whether
code-quality issues such as code smells, anti-patterns and coding-style
violations affect whether a pull request is accepted. Its retrieved abstract
ends before the result, so whether flagged issues influence integration
decisions is not established here.

### Whether flagged items predict faults and change effort

A group of studies by Lenarduzzi, Taibi and colleagues ran SonarQube over
Apache Java projects and used SZZ to identify fault-inducing commits. The
largest covered 33 Apache Software Foundation Java projects, with 726
commits, about 27K faults and 12M changes, in which the projects violated 173
SonarQube rules. It assessed the effect of technical-debt items on change-
and fault-proneness by item type and severity. Its headline result, stated in
its title, is that *some* SonarQube issues have a statistically significant
but small effect on faults and changes. The type and severity breakdown is
not reproduced in the material reviewed here.

An earlier study by the same group began because local companies "were not
confident in the usefulness of the rules proposed by SonarQube". It set out
to find which rules are actually fault-prone. Its retrieved abstract is
truncated before the results. Follow-up work by Lomio, Moreschini and
Lenarduzzi measured how much each SonarQube rule and software metric
contributes to predicting fault-inducing commits across 33 Java projects.
The per-rule contributions are not given in the record text.

These results fit together only by inference. Developers fix a different mix
of categories from the mix tools detect, and only some rules show a small
link to faults. Neither result shows whether the categories developers fix
are the fault-prone ones, so that correlation is **unsupported**.

### Tool severity and effort labels versus human judgement

SonarQube attaches severities, remediation-time estimates and an aggregate
Maintainability Rating to what it flags. None of the retrieved records
compares its per-issue remediation-time estimates with the effort developers
actually spend, so how far those estimates are off is **unsupported**. Borg,
Ezzouhri and Tornhill benchmarked SonarQube's Maintainability Rating,
CodeScene's Code Health, Microsoft's Maintainability Index and
machine-learning models against human assessments of maintainability. The
available excerpt reports that CodeScene matches the state-of-the-art ML
models, but it does not state how accurate SonarQube was. SmellCC is
motivated by SonarQube acting as a "passive alert system" that leaves the
refactoring burden on developers. It adds an LLM pipeline that refactors
Python smells automatically, and its abstract does not compare estimated
with actual effort.

No retrieved record makes a direct, quantified comparison between
developer-assigned and tool-assigned code-smell severities, or breaks one
down by project domain or developer experience. Such a comparison is
**unsupported**. The nearest evidence is listed below, and none of it
reaches a severity-agreement measure:

- **Test smells.** Campos, Rocha and Machado studied how severe developers
  judge test smells to be. Their results are not in the retrieved abstract.
- **Code review.** Han, Tahir, Liang, Counsell and colleagues studied the
  smells reviewers raise in modern code review in OpenStack and Qt, and what
  developers do in response. Their results are not in the retrieved
  abstracts either.
- **Practitioner discussion.** Martins et al. studied practitioner
  discussions of test smells on Stack Exchange.
- **Domain differences.** A review of game development reports that code
  quality there is perceived as less structured, less maintainable and more
  bug-prone than in other domains. Studies of "project smells" (mllint) and
  logging smells in machine-learning code describe smell families specific
  to that domain. The mllint study notes that data scientists have less
  software-engineering experience.
- **Experience.** A classroom study with the Refactoria game holds that skill
  at spotting and refactoring smells comes from training and experience.

### Disagreement between tools and their false-positive rates

Lenarduzzi, Lujan, Saarimäki and Palomba compared six ASATs on the same Java
code, looking at detection overlap, inter-tool agreement and precision on
manually validated warnings. The retrieved record does not carry their
results. Claims that the six tools overlap little and have generally low
precision are therefore **unsupported** here, as are the precision figures
for individual tools. Deshapriya, Licorish and Woodford (2026) note that high
false-positive and false-negative rates are reported even for the
best-regarded tools. They add that warning datasets often fail to map PMD
and SonarQube rules onto established coding standards.

The retrieved material does not support a single cross-tool false-positive
rate. The one quantified figure is the FindBugs actionable share of about
18%. A general claim that 70% to 90% of ASAT warnings go unacted on would be
an extrapolation that no source reports, and it is **unsupported**.

### Filtering false alarms automatically

Actionable Warning Identification (AWI) tries to separate warnings worth
acting on from false alarms. A survey by Ge et al. describes machine-learning
AWI as learning patterns from historical data and reports strong performance.
Yang et al. go further and report that a range of learners find actionable
warnings easily on their data. Kang, Aw and Lo (ICSE 2022) start from the
premise that tools such as FindBugs raise many false alarms. They re-examine
the history-based "Golden Features" approach, for which recent studies had
reported "almost perfect performance", and frame those results as needing
scrutiny. Their retrieved abstract is truncated before the outcome. That
the near-perfect results were inflated by data leakage and duplicated
warnings, and how far performance falls once both are removed, is
therefore not supported by the record text available here.

Ge et al. argue that classifiers trained on labelled warnings perform poorly
when labels are scarce, and they test pre-trained code models as an
alternative. Several LLM-based systems target false-positive filtering
directly:

- **SkipAnalyzer** includes an LLM filter for the output of static bug
  detectors.
- **Chen et al.** extract precise code context for SAST warnings, arguing
  that current LLM filtering is held back by "overly broad and cluttered"
  context.
- **CodeCureAgent** uses an agentic approach to classify and repair
  static-analysis warnings.

Deshapriya et al. (November 2026) report that LLM-based false-positive
studies "have produced promising results on public datasets, but
underperformed on unseen datasets". That is the same weakness of evaluating
on data too close to the training data that called the history-based
results into question. No retrieved record compares LLMs with history-based
classifiers under a leakage-controlled split. The claim that either family
is better is **unsupported**.

### Implication for refactoring

Raw counts of smells and technical debt from static analysis are a weak
proxy for what developers judge worth refactoring. Developers act on a
minority of warnings, in a different category mix from what the tools
report. Rule-level links to faults are selective and small, and the tools'
own severity and effort labels have not been validated against developer
judgement or effort. These outputs are better used as a candidate list than
as a refactoring backlog. Filter that list by rule-level evidence of fault
or change impact, by the project's history of which warning types get
fixed, and by developer review. Learned filters can help with that triage,
but nobody has yet shown that they generalise reliably to unseen projects.

All the sources are arXiv preprints, several of them later published in
peer-reviewed venues. Many of the records were abstracts truncated before
their results, which is why several quantities above are marked unsupported.

## Sources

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
- [Some SonarQube Issues have a Significant but SmallEffect on Faults and Changes. A large-scale empirical study](https://arxiv.org/abs/1908.11590) — tier-2 — arXiv (cs.SE)
  - doi: 10.1016/j.jss.2020.110750
  - arxiv_id: 1908.11590v1
  - published: 2019-08-30
  - updated: 2019-08-30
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
- [Detecting False Alarms from Automatic Static Analysis Tools: How Far are We?](https://arxiv.org/abs/2202.05982) — tier-2 — arXiv (cs.SE)
  - doi: 10.1145/3510003.3510214
  - arxiv_id: 2202.05982v1
  - published: 2022-02-12
  - updated: 2022-02-12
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
- [Developers perception on the severity of test smells: an empirical study](https://arxiv.org/abs/2107.13902) — tier-2 — arXiv (cs.SE)
  - arxiv_id: 2107.13902v1
  - published: 2021-07-29
  - updated: 2021-07-29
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
