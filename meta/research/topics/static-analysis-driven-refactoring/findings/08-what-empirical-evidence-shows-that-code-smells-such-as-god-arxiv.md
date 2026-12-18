---
type: "topic-research"
id: "08-what-empirical-evidence-shows-that-code-smells-such-as-god-arxiv"
title: "What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?"
date: "2026-12-18T01:04:10+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "finding"
round: 1
depth: 2
question: "What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?"
source_profile: "arxiv"
tags: ["research", "topic-research", "finding"]
last_updated: "2026-12-18T01:04:10+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect?

## Question

What empirical evidence shows that code smells (such as God Class, Long
Method and Feature Envy) predict change-proneness, fault-proneness or
maintenance effort, and which smells carry the strongest effect?

## Findings

### The short answer

On arXiv, the preprint record for this question is thinner than the wider
literature, because several classic studies were never deposited there. The
preprints that are available agree on three points:

- Code smells, and the static-analysis rules that encode them, are
  statistically associated with more changes and more faults.
- Measured at scale, that association is significant but small, and it holds
  for only a subset of smells or rules.
- The smell family with the most direct support is Blob-style concentration
  of responsibility, the defining trait of God Class.

No arXiv record found ranks God Class, Long Method and Feature Envy against
each other by effect size. None measures maintenance *effort*, such as
developer time, as distinct from counts of changes or faults. The best-known
studies that rank individual smells are outside this profile's reach and
cannot be cited here. These include Khomh et al.'s studies of anti-pattern
change- and fault-proneness and Palomba et al.'s large-scale study of how
widespread smells are and what impact they have.

### Evidence at scale: a significant but small effect from a subset of issues

The broadest evidence comes from one research group, Lenarduzzi, Taibi and
colleagues, and one dataset. The dataset covers 33 Java projects from the
Apache Software Foundation, analysed with SonarQube, with fault-inducing and
fault-fixing commits identified by the SZZ algorithm.

- **Lenarduzzi, Saarimäki and Taibi** (later published in the Journal of
  Systems and Software, 2020) studied 726 commits containing about 27,000
  faults and 12 million changes, in which the projects violated 173 SonarQube
  rules. They measured how widespread technical-debt items are, including
  anti-patterns and coding-style violations, and what impact those items have
  on change- and fault-proneness. They broke the impact down by item type and
  by severity. The headline result, stated in the title, is that *some*
  SonarQube issues have a statistically significant but *small* effect on
  faults and changes.
- **Lenarduzzi, Lomio, Huttunen and Taibi**, "Are SonarQube Rules Inducing
  Bugs?" (later at SANER 2020), was commissioned because local companies doubted
  the usefulness of SonarQube's rules. Its aim was to find out which rules are
  actually fault-prone, and which machine-learning models identify them best.
  It tests rule by rule SonarQube's premise that a rule flags "something wrong
  in the code that will soon be reflected in a fault or will increase
  maintenance effort".
- **Lomio, Moreschini and Lenarduzzi** (2021) extended this work to
  predicting fault-inducing commits. On the same 33 projects, they assessed how
  much each individual rule and each software metric contributes, and compared
  machine-learning with deep-learning models.

Together, these studies show that the signal sits in a subset of rules, not
in "smelliness" as a whole. Most flagged items do not measurably predict
faults or changes. The specific rules that ranked highest, their effect sizes
and the importance rankings from the machine-learning analyses are
**unsupported** by the records retrieved. The abstracts stop before those
results, and no other arXiv preprint retrieved names individual rules. This
evidence also rests on one group's analysis of a dataset drawn only from
Apache, so whether it generalises to other Java ecosystems is untested here.

### Which smell types matter

The literature treats the effect as specific to each smell type, not
uniform. Earlier work showed that smells as a group harm fault-proneness, but
left open how much each type contributes.

- **Rahman, Ahammed, Joarder and Sakib** tested whether the *frequency* of
  each individual smell type, not just its presence, relates to
  fault-proneness.
- **Abidi, Rahman, Openja and Khomh** (ACM TOSEM, 2020) asked whether design
  smells are fault-prone in multi-language systems, such as JNI-style mixes of
  Java and native code. Their design smells include both anti-patterns and
  code smells. This carries the question beyond code written in a single
  language.

The clearest type-specific support is for the Blob family, in a
domain-specific form:

- **Lelli, Blouin, Baudry, Coulon and Beaudoux** (EICS 2016) studied 13 large
  open-source Java Swing systems. They examined how the number of GUI
  commands a listener produces affects the change- and fault-proneness of
  that listener's code. From this analysis they defined the *Blob listener*
  smell, a listener that handles too many commands. The threshold therefore
  came from change- and fault-proneness data rather than from a design rule of
  thumb.
- **Blouin et al.** (Information and Software Technology, 2018) extended the
  work to Swing and SWT systems and to automated detection and refactoring.

This is direct evidence that concentrated responsibility comes with higher
change- and fault-proneness, at least in UI controller code. Whether any of
these studies controls for class size is not visible in the retrieved
abstracts, which stop before the methods and results.

### Confounding by size and churn

Large classes are both more likely to be flagged and more likely to change,
so class size could explain part of the smell effect. None of the retrieved
records reports a model that enters class size (such as lines of code) or
churn as a control alongside smells. None states what share of the
association survives such an adjustment. Searches aimed at size confounding,
and at smells modelled alongside lines of code and churn in defect models,
returned no records. Any figure for how much of the association disappears
under these controls is therefore **unsupported** by these sources. The
fault-prediction study does put software metrics, which can include size
measures, beside the SonarQube rules. But its retrieved abstract does not
report a size-adjusted effect for any rule.

### Severity labels and developer judgement

SonarQube's severity labels stand in for practitioner judgement of how
harmful an issue is. The 33-project study considered severity explicitly
alongside the measured effects. Its abstract stops before saying how the
effect varied with severity, so whether higher-severity issues carried larger
effects is **unsupported** by the record itself. The finding that only some
issues matter, and only slightly, together with the practitioner doubt that
led to the SANER study, suggests that tool-assigned severity is not a
reliable proxy for impact. No retrieved preprint compares developers'
own severity ratings of production-code smells with measured effects on
faults or changes. The nearest work, Campos, Rocha and Machado's survey of
how developers perceive the severity of test smells, concerns test code. Its
abstract reports no comparison with measured fault or change effects. A
clear statement that developer severity ratings agree, or disagree, with
measured effect is **unsupported** here.

### Does removing smells reduce change- and fault-proneness?

No retrieved study measures the change- or fault-proneness of classes before
and after a smell is removed by refactoring. Any claim that the benefit is,
or is not, measurable is therefore **unsupported** by these sources. Four
lines of evidence bear on the question indirectly:

- **Refactoring can itself introduce faults.** Di Penta, Bavota and Zampetti
  replicate, with differences, a 2012 study by Bavota et al. That study mined
  refactorings and bugs from three systems and reported that some refactoring
  actions, such as Pull Up Method, tend to induce faults. The replication uses
  newer tools that detect refactorings commit by commit. Its abstract stops
  before the results, so whether it confirms the original findings is not
  established here. Any comparison of fault-proneness before and after removal
  would have to separate this risk from the effect of the smell's absence.
- **Smells persist until someone acts.** A longitudinal study of code smells
  in PHP web applications by Rio and Brito e Abreu (later in the Journal of
  Systems and Software) treats a smell as surviving until it is explicitly
  refactored or removed. It studies how long smells survive and how
  practitioners' attitudes towards removing them have changed. It reports no
  change- or fault-proneness after removal.
- **Secondary literature works at the level of quality attributes.** A
  tertiary systematic review by Lacerda et al. concludes that smells and
  refactoring are strongly related to understandability, maintainability,
  testability and complexity. It calls them "two faces of the same coin", but
  does not quantify any fall in change or fault rates.
- **Measured effects of smell removal concern runtime resources.** Studies of
  smell refactoring in Android apps and in cloud software measure energy, CPU
  and memory use. Some smell refactorings, for example of Duplicated Code and
  Type Checking, reduce energy consumption. None of these studies measures
  maintenance outcomes.

### Implications for prioritising refactoring

On the arXiv evidence, refactoring priorities should come from the specific
smells or rules shown to carry an effect, not from blanket smell counts or
tool-assigned severity. The strongest case is breaking up Blob-style
concentrations of responsibility. Expectations should stay modest, because
the measured effects are small, their independence from class size is
unestablished, and the benefit of removing smells has not been measured
directly.

## Sources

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
