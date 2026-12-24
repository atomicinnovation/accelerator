// Topic-research set fixtures.
//
// Each set is a map of set-relative path → raw file text, exactly as the
// research engine writes it under meta/research/topics/<slug>/. The set page
// parses these files itself (frontmatter, outline, sources), so a fixture
// that is broken on disk — an unclosed frontmatter block, a misplaced kind —
// is broken here in the same way.
//
//   RESEARCH_SETS[setId]            the live state each library entry opens
//   RESEARCH_SET_VARIANTS[key]      fixed states the design renderings use
//                                   ({ setId, files, unreadable? })

(function () {
  const AUTHOR = "Toby Clemson";

  // ── Writers ──────────────────────────────────────────────────────────────
  const yamlVal = (v) =>
    Array.isArray(v) ? "[" + v.map((x) => JSON.stringify(x)).join(", ") + "]"
    : typeof v === "number" ? String(v)
    : JSON.stringify(v);
  const md = (fm, body) =>
    "---\n" + Object.entries(fm).map(([k, v]) => `${k}: ${yamlVal(v)}`).join("\n") +
    "\n---\n\n" + body.replace(/^\n+/, "");
  const slugify = (q) => q.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const nn = (n) => String(n).padStart(2, "0");
  const findingPath = (n, q, profile) => `findings/${nn(n)}-${slugify(q)}-${profile}.md`;

  const manifest = (o) => md({
    type: "topic-research",
    id: o.slug,
    title: `Research Topic: ${o.name}`,
    status: o.status,
    kind: "manifest",
    slug: o.slug,
    round_count: o.rounds,
    finding_count: o.findings,
    primary: o.primary,
    date: `${o.date}T14:02:00+00:00`,
    author: AUTHOR,
    producer: "research-topic",
    last_updated: `${o.updated || o.date}T16:40:00+00:00`,
    schema_version: 1,
  }, `
## Subject

${o.subject}

## Set Contents

- Brief: \`brief.md\`
- Outline: ${o.rounds ? `\`outline.md\` (${o.rounds} round${o.rounds === 1 ? "" : "s"})` : "not yet drafted"}
- Findings: ${o.findings ? `${o.findings}, under \`findings/\`` : "none yet"}
- Synthesis: ${o.synthesis ? "`synthesis.md`" : "not yet written"}
- Reports: ${o.reports ? `${o.reports}, under \`reports/\`` : "none yet"}
`);

  const brief = (o) => md({
    kind: "brief",
    title: `Brief: ${o.name}`,
    status: "complete",
    date: `${o.date}T14:02:00+00:00`,
    author: AUTHOR,
    source_profiles: o.profiles,
  }, `
## Subject

${o.subject}

## Motivation

${o.motivation}

## Scope

${o.scope.map((s) => `- ${s}`).join("\n")}

## Questions

${o.questions.map((q, i) => `${i + 1}. ${q}`).join("\n")}

## Success Criteria

${o.success.map((s) => `- ${s}`).join("\n")}
`);

  const outline = (o) => md({
    kind: "outline",
    title: `Outline: ${o.name}`,
    status: o.status || "complete",
    date: `${o.date}T15:10:00+00:00`,
    author: AUTHOR,
  }, `
Research rounds for this set. Each line is one question with the source
profiles it should be researched through.

${o.rounds}
`);

  const finding = (o) => md({
    kind: "finding",
    title: `Finding: ${o.q}`,
    round: o.round,
    ...(o.depth != null ? { depth: o.depth } : {}),
    question: o.q,
    source_profile: o.profile,
    status: "complete",
    date: `${o.date}T10:00:00+00:00`,
  }, `
## Question

${o.q}

## Findings

${o.findings}

## Sources

${o.sources}
`);

  const levelNote = (o) => md({
    kind: "level-note",
    title: o.q,
    question: o.q,
    source_profile: o.profile,
    level: o.level,
    depth: o.depth,
    follow_ups: o.followUps,
  }, `
## Question

${o.q}

## Notes

${o.notes}

## Sources

${o.sources}
`);

  const synthesis = (o) => md({
    kind: "synthesis",
    title: `Synthesis: ${o.name}`,
    status: "complete",
    rounds_covered: o.roundsCovered,
    date: `${o.date}T11:30:00+00:00`,
    author: AUTHOR,
  }, `
## Overview

${o.overview}

## Findings

${o.findings}

## Open Threads

${o.threads}

## Sources

${o.sources}
`);

  const report = (o) => md({
    kind: "report",
    title: `Report: ${o.q}`,
    question: o.q,
    coverage: o.coverage,
    rounds_covered: o.roundsCovered,
    status: "complete",
    date: `${o.date}T09:15:00+00:00`,
    author: AUTHOR,
  }, `
## Answer

${o.answer}

## Coverage

${o.coverageText}
${o.gaps ? `\n## Gaps\n\n${o.gaps}\n` : ""}
## Sources

${o.sources}
`);

  // ── llm-agent-planning ───────────────────────────────────────────────────
  const LAP = "llm-agent-planning";
  const LAP_NAME = "LLM Agent Planning";
  const Q = {
    decompose: "How do LLM agents decompose and plan multi-step tasks?",
    frameworks: "Which agent frameworks document a planning API?",
    recover: "How do agents recover from failed steps?",
    benchmarks: "Which planner do agent benchmarks rank first?",
    context: "What limits agent context windows?",
    hardware: "Which hardware trains agent models fastest?",
  };
  const S = {
    htp: "- [Hierarchical Task Planning for Language Agents](https://doi.org/10.5555/htp.2025) — tier-1 — Journal of Agent Systems",
    decomp: "- [Decomposition patterns for agent loops](https://planning-guide.example/decomposition) — tier-2 — planning-guide.example",
    react: "- [Reasoning and Acting in Language Models](https://doi.org/10.5555/react.2023) — tier-1 — Transactions on Machine Learning",
    survey: "- [A Survey of Planning in LLM Agents](https://openalex.org/W4001) — tier-1 — ACM Computing Surveys",
    lgdocs: "- [Planning API reference](https://docs.agentgraph.example/planning) — tier-2 — docs.agentgraph.example",
    crewdocs: "- [Task delegation and plans](https://crew.example/docs/plans) — tier-2 — crew.example",
    reflex: "- [Reflexion: Agents that Learn from Failure](https://doi.org/10.5555/reflex.2023) — tier-1 — Advances in Neural Information Processing",
    repair: "- [Plan Repair in Practice](https://arxiv.org/abs/2501.01234) — tier-2 — arXiv",
    planbench: "- [PlanBench: An Extensible Benchmark for Planning](https://doi.org/10.5555/planbench.2024) — tier-1 — Benchmarks Track Proceedings",
    leaderboard: "- [Agent planning leaderboard, May 2026](https://leaderboard.example/planning) — tier-3 — leaderboard.example",
    lostmiddle: "- [Lost in the Middle: How Models Use Long Contexts](https://doi.org/10.5555/litm.2024) — tier-1 — Transactions of the ACL",
    ctxblog: "- [Why your agent forgets its plan](https://engineering.example/agent-context) — tier-3 — engineering.example",
    gpu: "- [Training throughput for agent fine-tunes](https://mlperf.example/agents-2026) — tier-2 — mlperf.example",
  };

  const lapFindings = {
    [findingPath(1, Q.decompose, "web")]: finding({
      q: Q.decompose, profile: "web", round: 1, depth: 3, date: "2026-05-06",
      findings: `Agents plan in one of two shapes. **Plan-then-execute** agents write the
whole plan up front and work through it, re-planning only on failure (tier-1).
**Interleaved** agents decide one step at a time, reasoning between tool calls
(tier-1). Practitioner guides favour a hybrid: a coarse plan of three to seven
steps, each expanded only when reached (tier-2).

Hierarchical decomposition — a goal split into sub-goals, each with its own
short plan — is the most common pattern in the sources, and the one most often
credited with longer task completion (tier-1).`,
      sources: `${S.htp}
  - doi: 10.5555/htp.2025
  - published: 2025-03-14
${S.decomp}
- [Self-Correcting Planners](https://openalex.org/W3002) — tier-3 (retracted) — Journal of Agent Systems
- [Plan Repair in Practice](https://arxiv.org/abs/2501.01234) — tier-2 (withdrawn) — arXiv
- [Agent planning, merged notes](https://agents.example/planning) — tier-3 (also tier-2, tier-1) — agents.example
- [A planner's field notes](https://notes.example/planner) — tier-2
- [Untiered survey](https://survey.example/agents) — tier-4 — survey.example
See also the framework docs.
### Notes`,
    }),
    [findingPath(1, Q.decompose, "openalex")]: finding({
      q: Q.decompose, profile: "openalex", round: 1, date: "2026-05-06",
      findings: `The academic literature splits planning into **task decomposition**,
**plan selection**, **external-planner aid**, **reflection** and **memory**
(tier-1). Decomposition and reflection account for most citations since 2024.

Interleaved reasoning-and-acting remains the baseline every later method is
compared against (tier-1).`,
      sources: `${S.survey}
  - openalex: W4001
  - cited_by: 1240
${S.react}
  - doi: 10.5555/react.2023`,
    }),
    [findingPath(2, Q.frameworks, "web")]: finding({
      q: Q.frameworks, profile: "web", round: 1, date: "2026-05-07",
      findings: `Two of the five frameworks surveyed document a first-class planning API: one
exposes a \`Planner\` node that emits a step list (tier-2), the other a
\`plan\` field on each delegated task (tier-2). The rest leave planning to the
prompt.`,
      sources: `${S.lgdocs}
${S.crewdocs}`,
    }),
    [findingPath(3, Q.recover, "web")]: finding({
      q: Q.recover, profile: "web", round: 1, date: "2026-05-07",
      findings: `Recovery is mostly **retry with a reflection**: the agent writes a short note
on why the step failed and tries again with the note in context (tier-1).
Production write-ups add a hard retry cap — usually three — before escalating
to a human (tier-3).`,
      sources: `${S.reflex}
${S.ctxblog}`,
    }),
    [findingPath(3, Q.recover, "openalex")]: finding({
      q: Q.recover, profile: "openalex", round: 1, date: "2026-05-07",
      findings: `Verbal reflection improves success on retried steps across coding and
web-navigation tasks (tier-1). Gains shrink after the second retry.`,
      sources: `${S.reflex}
  - doi: 10.5555/reflex.2023`,
    }),
    [findingPath(4, Q.benchmarks, "web")]: finding({
      q: Q.benchmarks, profile: "web", round: 2, date: "2026-05-09",
      findings: `Public leaderboards rank hierarchical planners first on long-horizon tasks
(tier-3), but they mix model and planner changes, so the ranking says little
about the planner alone.`,
      sources: `${S.leaderboard}`,
    }),
    [findingPath(4, Q.benchmarks, "openalex")]: finding({
      q: Q.benchmarks, profile: "openalex", round: 2, date: "2026-05-09",
      findings: `On the one benchmark built to isolate planning, no planner beats a
well-prompted interleaved baseline by more than a few points (tier-1).`,
      sources: `${S.planbench}`,
    }),
    [findingPath(5, Q.context, "web")]: finding({
      q: Q.context, profile: "web", round: 2, date: "2026-05-10",
      findings: `Practitioners report plans "falling out" of context on long runs: the
original plan scrolls past the point the model attends to well (tier-3).`,
      sources: `${S.ctxblog}`,
    }),
    [findingPath(5, Q.context, "openalex")]: finding({
      q: Q.context, profile: "openalex", round: 2, date: "2026-05-10",
      findings: `Models use information at the start and end of a long context better than
in the middle (tier-1), which explains why restating the plan each step helps.`,
      sources: `${S.lostmiddle}`,
    }),
    [findingPath(6, Q.hardware, "web")]: finding({
      q: Q.hardware, profile: "web", round: 3, date: "2026-05-11",
      findings: `No source compares hardware for agent-specific training. General
fine-tuning benchmarks exist but do not separate agent workloads.`,
      sources: `None found.`,
    }),
  };

  // Level notes form a tree. Lineage = level, then position under each
  // ancestor: 2-1 is the root's first follow-up, 3-1-1 the first follow-up
  // of 2-1. Ordered level first, then position.
  const LV = "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.levels/";
  const FU1 = "How long a plan does decomposition let an agent complete?";
  const FU2 = "Does decomposition help recovery from failed steps?";
  const FU3 = "Where do decomposed plans first break down?";
  const lapLevels = {
    [LV + "1.md"]: levelNote({
      q: Q.decompose, profile: "web", level: 1, depth: 3,
      followUps: [FU1, FU2],
      notes: `Two shapes recur — plan-then-execute and interleaved — with a hybrid most
common in practice.`,
      sources: `${S.htp}\n${S.decomp}`,
    }),
    [LV + "2-1.md"]: levelNote({
      q: FU1, profile: "web", level: 2, depth: 3,
      followUps: [FU3],
      notes: `Hierarchical agents complete plans of 20–40 steps where flat agents stall
near 10 (tier-1).`,
      sources: `${S.htp}`,
    }),
    [LV + "2-2.md"]: levelNote({
      q: FU2, profile: "web", level: 2, depth: 3,
      followUps: [],
      notes: `A failed sub-goal can be re-planned alone, without discarding the rest of
the plan (tier-2).`,
      sources: `${S.decomp}`,
    }),
    [LV + "3-1-1.md"]: levelNote({
      q: FU3, profile: "web", level: 3, depth: 3,
      followUps: [],
      notes: `Plans break first at hand-offs between sub-goals, where the output of one
step no longer matches what the next expects (tier-1).`,
      sources: `${S.planbench}`,
    }),
  };

  const LAP_OUTLINE_3 = `## Round 1
- [x] ${Q.decompose} — profiles: web, openalex
- [x] ${Q.frameworks} — profiles: web
- [x] ${Q.recover} — profiles: web, openalex
## Round 2
- [x] ${Q.benchmarks} — profiles: web, openalex
- [x] ${Q.context} — profiles: web, openalex
## Round 3
- [x] ${Q.hardware} — profiles: web`;

  const lapManifest = (o = {}) => manifest({
    slug: LAP, name: LAP_NAME, date: "2026-05-05", updated: "2026-05-12",
    status: "synthesised", rounds: 3, findings: 10, primary: "synthesis.md",
    synthesis: true, reports: 3,
    subject: "How LLM agents plan multi-step tasks, and what limits their plans.",
    ...o,
  });

  const lapSynthesis = (roundsCovered) => synthesis({
    name: LAP_NAME, date: "2026-05-12", roundsCovered,
    overview: `LLM agents plan by decomposing goals into short, hierarchical step lists and
re-planning when a step fails. The approach lets agents finish longer tasks,
but the gain over a well-prompted step-by-step baseline is small on
benchmarks that isolate planning, and plans degrade as they scroll out of the
model's well-attended context.`,
    findings: `- **Decomposition** — hierarchical plans of three to seven coarse steps are the common pattern; academic and practitioner sources agree.
- **Frameworks** — two of five frameworks expose a planning API; the rest leave planning to the prompt.
- **Recovery** — retry with a written reflection, capped at about three tries.
- **Benchmarks** — no planner clearly leads once model changes are held fixed.
- **Context** — restating the plan each step counters mid-context loss.`,
    threads: `- Hardware for agent-specific training: no source compares it.
- Whether recovery prompts need the original plan restated.`,
    sources: `${S.htp}
${S.survey}
${S.reflex}
${S.planbench}
${S.lostmiddle}`,
  });

  const lapReports = (rc = { plan: 3, ctx: 2, gpu: 3 }) => ({
    "reports/how-do-llm-agents-plan-multi-step-tasks.md": report({
      q: "How do LLM agents plan multi-step tasks?", coverage: "answered",
      roundsCovered: rc.plan, date: "2026-05-12",
      answer: `They decompose the goal into a short hierarchical plan, execute it step by
step, and re-plan a failed sub-goal after writing a reflection on the failure.`,
      coverageText: `Answered from findings 01–03 across both profiles.`,
      sources: `${S.htp}\n${S.reflex}`,
    }),
    "reports/what-limits-agent-context-windows.md": report({
      q: "What limits agent context windows?", coverage: "answered",
      roundsCovered: rc.ctx, date: "2026-05-10",
      answer: `Attention, more than raw length: models use the middle of a long context
poorly, so a plan written early is under-used later in a run.`,
      coverageText: `Answered from finding 05 across both profiles.`,
      sources: `${S.lostmiddle}\n${S.ctxblog}`,
    }),
    "reports/which-gpus-train-agent-models-fastest.md": report({
      q: "Which GPUs train agent models fastest?", coverage: "partial",
      roundsCovered: rc.gpu, date: "2026-05-12",
      answer: `General fine-tuning throughput benchmarks exist, but none isolates agent
workloads, so the corpus cannot rank GPUs for agent training.`,
      coverageText: `Partly answered from finding 06; the round 3 web finding found no sources.`,
      gaps: `- Specific GPUs: no source compares named GPUs.
- Agent workloads: no benchmark separates agent fine-tunes from general ones.`,
      sources: `${S.gpu}`,
    }),
  });

  const lapBase = {
    "manifest.md": lapManifest(),
    "brief.md": brief({
      name: LAP_NAME, date: "2026-05-05", profiles: ["web", "openalex"],
      subject: "How LLM agents plan multi-step tasks, and what limits their plans.",
      motivation: `Accelerator's orchestrator hands multi-step work to agents. Before we add an
explicit planning step, we need to know which planning approaches work, how
agents recover when a step fails, and where plans break down.`,
      scope: [
        "Planning and re-planning inside a single agent run.",
        "Published frameworks, benchmarks and practitioner write-ups.",
        "Out of scope: multi-agent negotiation and human-in-the-loop planning.",
      ],
      questions: [Q.decompose, Q.frameworks, Q.recover, Q.benchmarks, Q.context, Q.hardware],
      success: [
        "Each question answered from at least one tier-1 or tier-2 source, or marked as a gap.",
        "A synthesis that recommends whether to add a planning step.",
      ],
    }),
    "outline.md": outline({ name: LAP_NAME, date: "2026-05-05", rounds: LAP_OUTLINE_3 }),
    ...lapFindings,
    ...lapLevels,
    "synthesis.md": lapSynthesis(3),
    ...lapReports(),
  };

  // ── agentic-eval-harnesses (researching, mid-round) ──────────────────────
  const AEH = "agentic-eval-harnesses";
  const AEH_NAME = "Agentic Evaluation Harnesses";
  const EQ = {
    exist: "Which evaluation harnesses exist for coding agents?",
    grade: "How do harnesses grade open-ended agent output?",
    cost: "What does a harness run cost per task?",
  };
  const ES = {
    swe: "- [SWE-style task suites for coding agents](https://doi.org/10.5555/swe.2024) — tier-1 — Software Engineering Proceedings",
    harnessdocs: "- [Running an agent eval harness](https://evals.example/docs/harness) — tier-2 — evals.example",
    judge: "- [Judging open-ended output with model graders](https://doi.org/10.5555/judge.2025) — tier-1 — Journal of Evaluation Methods",
    rubric: "- [Rubric grading for agent transcripts](https://openalex.org/W5120) — tier-1 — Empirical Methods Proceedings",
    costblog: "- [What our nightly agent evals cost](https://engineering.example/eval-costs) — tier-3 — engineering.example",
  };
  const aehBase = {
    "manifest.md": manifest({
      slug: AEH, name: AEH_NAME, date: "2026-04-29", updated: "2026-05-02",
      status: "researching", rounds: 2, findings: 5, primary: "brief.md",
      subject: "Which evaluation harnesses suit coding agents, how they grade open-ended output, and what a run costs.",
    }),
    "brief.md": brief({
      name: AEH_NAME, date: "2026-04-29", profiles: ["web", "openalex"],
      subject: "Which evaluation harnesses suit coding agents, how they grade open-ended output, and what a run costs.",
      motivation: `Accelerator's review agents change between releases with no measure of
whether they got better. A harness would give us that measure.`,
      scope: [
        "Harnesses for coding and code-review agents.",
        "Grading methods for output with no single right answer.",
        "Out of scope: chat-assistant benchmarks.",
      ],
      questions: [EQ.exist, EQ.grade, EQ.cost],
      success: [
        "A shortlist of harnesses we could run locally.",
        "A per-task cost estimate for a nightly run.",
      ],
    }),
    "outline.md": outline({
      name: AEH_NAME, date: "2026-04-29", status: "researching",
      rounds: `## Round 1
- [x] ${EQ.exist} — profiles: web, openalex
- [x] ${EQ.grade} — profiles: web
## Round 2
- [ ] ${EQ.grade} — profiles: web, arxiv
- [ ] ${EQ.cost} — profiles: web, openalex, arxiv`,
    }),
    [findingPath(1, EQ.exist, "web")]: finding({
      q: EQ.exist, profile: "web", round: 1, depth: 1, date: "2026-04-30",
      findings: `Three harnesses are actively maintained for coding agents; two run tasks in
containers and report pass rates per suite (tier-2).`,
      sources: `${ES.harnessdocs}\n${ES.swe}`,
    }),
    [findingPath(1, EQ.exist, "openalex")]: finding({
      q: EQ.exist, profile: "openalex", round: 1, depth: 2, date: "2026-04-30",
      findings: `Repository-level task suites, built from real issues and their fixing
commits, are the dominant academic design (tier-1).`,
      sources: `${ES.swe}\n  - doi: 10.5555/swe.2024`,
    }),
    [findingPath(2, EQ.grade, "web")]: finding({
      q: EQ.grade, profile: "web", round: 1, depth: 1, date: "2026-05-01",
      findings: `Harness docs grade open-ended output with a model judge given a rubric, and
spot-check the judge against human grades (tier-2).`,
      sources: `${ES.harnessdocs}\n${ES.judge}`,
    }),
    [findingPath(2, EQ.grade, "openalex")]: finding({
      q: EQ.grade, profile: "openalex", round: 1, depth: 1, date: "2026-05-01",
      findings: `Rubric-guided model graders agree with human graders about as often as two
humans agree with each other (tier-1).`,
      sources: `${ES.rubric}\n${ES.judge}`,
    }),
    [findingPath(3, EQ.cost, "web")]: finding({
      q: EQ.cost, profile: "web", round: 2, depth: 3, date: "2026-05-02",
      findings: `Write-ups put a full nightly run at tens of dollars, dominated by the agent's
own model calls rather than grading (tier-3).`,
      sources: `${ES.costblog}`,
    }),
  };

  // Level-note trees for the two deeper findings (depth 2 and depth 3).
  const AEH_LV1 = findingPath(1, EQ.exist, "openalex").replace(/\.md$/, ".levels/");
  const AEH_LV3 = findingPath(3, EQ.cost, "web").replace(/\.md$/, ".levels/");
  const EF = {
    issues:  "How are repository-level tasks built from real issues?",
    leakage: "How do suites guard against training-data leakage?",
    calls:   "How many model calls does a typical coding task take?",
    grading: "What does model-graded scoring add per task?",
    retries: "How much do failed-run retries add to a nightly bill?",
    cache:   "Can grader prompts share a cached prefix across tasks?",
  };
  Object.assign(aehBase, {
    [AEH_LV1 + "1.md"]: levelNote({
      q: EQ.exist, profile: "openalex", level: 1, depth: 2,
      followUps: [EF.issues, EF.leakage],
      notes: `Repository-level suites dominate the literature; most derive tasks from
resolved issues in open-source projects.`,
      sources: ES.swe,
    }),
    [AEH_LV1 + "2-1.md"]: levelNote({
      q: EF.issues, profile: "openalex", level: 2, depth: 2,
      followUps: [],
      notes: `Each task pairs an issue with the commit that fixed it; the fix's tests
become the grader (tier-1).`,
      sources: ES.swe,
    }),
    [AEH_LV1 + "2-2.md"]: levelNote({
      q: EF.leakage, profile: "openalex", level: 2, depth: 2,
      followUps: [],
      notes: `Suites filter to issues filed after the model's training cut-off, and
refresh the task pool each release (tier-1).`,
      sources: ES.swe,
    }),
    [AEH_LV3 + "1.md"]: levelNote({
      q: EQ.cost, profile: "web", level: 1, depth: 3,
      followUps: [EF.calls, EF.grading],
      notes: `Published nightly runs cost tens of dollars, most of it the agent's own
model calls.`,
      sources: ES.costblog,
    }),
    [AEH_LV3 + "2-1.md"]: levelNote({
      q: EF.calls, profile: "web", level: 2, depth: 3,
      followUps: [EF.retries],
      notes: `Write-ups report 15–40 model calls per coding task, rising with
repository size (tier-3).`,
      sources: ES.costblog,
    }),
    [AEH_LV3 + "2-2.md"]: levelNote({
      q: EF.grading, profile: "web", level: 2, depth: 3,
      followUps: [EF.cache],
      notes: `A model grader adds one or two calls per task — a small share next to the
agent's own calls (tier-2).`,
      sources: ES.harnessdocs,
    }),
    [AEH_LV3 + "3-1-1.md"]: levelNote({
      q: EF.retries, profile: "web", level: 3, depth: 3,
      followUps: [],
      notes: `Retrying failed runs once adds roughly a fifth to the bill on suites with
a 20% failure rate (tier-3).`,
      sources: ES.costblog,
    }),
    [AEH_LV3 + "3-2-1.md"]: levelNote({
      q: EF.cache, profile: "web", level: 3, depth: 3,
      followUps: [],
      notes: `Grader prompts share a long rubric prefix, so prompt caching applies;
no source measures the saving.`,
      sources: ES.harnessdocs,
    }),
  });

  // ── prompt-caching-economics (outlined) ──────────────────────────────────
  const PCE = "prompt-caching-economics";
  const PCE_NAME = "Prompt Caching Economics";
  const PQ = [
    "How long do provider prompt caches live?",
    "How do providers bill cache writes and reads?",
    "What hit rate does agent fan-out achieve?",
    "Which prompt layouts maximise cache reuse?",
  ];
  const pceBase = {
    "manifest.md": manifest({
      slug: PCE, name: PCE_NAME, date: "2026-04-27", updated: "2026-04-28",
      status: "outlined", rounds: 1, findings: 0, primary: "brief.md",
      subject: "How prompt caching is priced across providers, and how the orchestrator should lay out prompts to benefit.",
    }),
    "brief.md": brief({
      name: PCE_NAME, date: "2026-04-27", profiles: ["web", "openalex", "arxiv"],
      subject: "How prompt caching is priced across providers, and how the orchestrator should lay out prompts to benefit.",
      motivation: `Reviewer fan-out sends near-identical prompts to many agents at once. If
caching applies, the shared prefix should cost a fraction of what it does.`,
      scope: [
        "Cache lifetimes, billing and hit rates for hosted model APIs.",
        "Out of scope: self-hosted inference caches.",
      ],
      questions: PQ,
      success: ["A recommended prompt layout and an expected saving per review."],
    }),
    "outline.md": outline({
      name: PCE_NAME, date: "2026-04-28", status: "outlined",
      rounds: `## Round 1
- [ ] ${PQ[0]} — profiles: web
- [ ] ${PQ[1]} — profiles: web, openalex
- [ ] ${PQ[2]} — profiles: openalex, arxiv
- [ ] ${PQ[3]}`,
    }),
  };

  // ── sse-vs-websocket-transports (briefed) ────────────────────────────────
  const SVW = "sse-vs-websocket-transports";
  const SVW_NAME = "SSE vs WebSocket Transports";
  const svwBase = {
    "manifest.md": manifest({
      slug: SVW, name: SVW_NAME, date: "2026-04-21",
      status: "briefed", rounds: 0, findings: 0, primary: "brief.md",
      subject: "Whether the visualiser's live-update channel should use server-sent events or WebSockets.",
    }),
    "brief.md": brief({
      name: SVW_NAME, date: "2026-04-21", profiles: ["web", "openalex"],
      subject: "Whether the visualiser's live-update channel should use server-sent events or WebSockets.",
      motivation: `The visualiser pushes file-change events to the browser. SSE is in place
today; we want to know whether reconnect behaviour, proxies or browser limits
argue for a switch before the API is frozen.`,
      scope: [
        "One-way server-to-browser updates on localhost and behind corporate proxies.",
        "Reconnect semantics, per-origin connection limits and message ordering.",
        "Out of scope: bidirectional collaboration features.",
      ],
      questions: [
        "How do SSE and WebSocket reconnects differ?",
        "Do corporate proxies buffer or drop either transport?",
        "What per-origin connection limits do browsers enforce?",
      ],
      success: ["A recommendation with the conditions under which it would change."],
    }),
  };

  // ── model-context-protocol (synthesised; live only) ──────────────────────
  const MCP = "model-context-protocol";
  const MCP_NAME = "Model Context Protocol";
  const MQ = {
    wire: "What does the MCP wire format look like?",
    transport: "Which transports does MCP support?",
    caps: "How do MCP clients and servers negotiate capabilities?",
    security: "What security model does MCP assume?",
  };
  const MS = {
    spec: "- [Model Context Protocol specification](https://spec.mcp.example/2026-03) — tier-1 — spec.mcp.example",
    guide: "- [Building your first MCP server](https://guide.mcp.example/servers) — tier-2 — guide.mcp.example",
    sec: "- [Tool-use risks in agent protocols](https://doi.org/10.5555/toolrisk.2025) — tier-1 — Security and Privacy Workshops",
  };
  const mcpBase = {
    "manifest.md": manifest({
      slug: MCP, name: MCP_NAME, date: "2026-04-30", updated: "2026-05-04",
      status: "synthesised", rounds: 2, findings: 6, primary: "synthesis.md",
      synthesis: true, reports: 1,
      subject: "The Model Context Protocol's wire format, transports and capability negotiation, to decide whether to expose Accelerator's tools over it.",
    }),
    "brief.md": brief({
      name: MCP_NAME, date: "2026-04-30", profiles: ["web", "openalex", "arxiv"],
      subject: "The Model Context Protocol's wire format, transports and capability negotiation, to decide whether to expose Accelerator's tools over it.",
      motivation: `Exposing Accelerator's tools over MCP would let any compliant client use
them. We need to know what that commits us to.`,
      scope: ["The protocol as specified, its transports and its security model."],
      questions: Object.values(MQ),
      success: ["A go / no-go on an MCP server for Accelerator."],
    }),
    "outline.md": outline({
      name: MCP_NAME, date: "2026-04-30",
      rounds: `## Round 1
- [x] ${MQ.wire} — profiles: web
- [x] ${MQ.transport} — profiles: web, arxiv
## Round 2
- [x] ${MQ.caps} — profiles: web
- [x] ${MQ.security} — profiles: web, openalex`,
    }),
    [findingPath(1, MQ.wire, "web")]: finding({ q: MQ.wire, profile: "web", round: 1, date: "2026-05-01",
      findings: "JSON-RPC 2.0 messages: requests, responses and notifications (tier-1).", sources: MS.spec }),
    [findingPath(2, MQ.transport, "web")]: finding({ q: MQ.transport, profile: "web", round: 1, date: "2026-05-01",
      findings: "Standard input/output for local servers and streamable HTTP for remote ones (tier-1).", sources: `${MS.spec}\n${MS.guide}` }),
    [findingPath(2, MQ.transport, "arxiv")]: finding({ q: MQ.transport, profile: "arxiv", round: 1, date: "2026-05-02",
      findings: "No preprint evaluates MCP transports directly.", sources: "None found." }),
    [findingPath(3, MQ.caps, "web")]: finding({ q: MQ.caps, profile: "web", round: 2, date: "2026-05-03",
      findings: "An initialize handshake exchanges capability objects before any other call (tier-1).", sources: MS.spec }),
    [findingPath(4, MQ.security, "web")]: finding({ q: MQ.security, profile: "web", round: 2, date: "2026-05-03",
      findings: "The specification leaves consent and tool trust to the host application (tier-1).", sources: MS.spec }),
    [findingPath(4, MQ.security, "openalex")]: finding({ q: MQ.security, profile: "openalex", round: 2, date: "2026-05-03",
      findings: "Tool descriptions are an injection surface when hosts show them to the model unfiltered (tier-1).", sources: MS.sec }),
    "synthesis.md": synthesis({
      name: MCP_NAME, date: "2026-05-04", roundsCovered: 2,
      overview: "MCP is a small JSON-RPC protocol with two transports. Exposing Accelerator's tools is cheap; the security burden sits with the host.",
      findings: "- Wire format and transports are stable and simple.\n- Capability negotiation is a single handshake.\n- Tool descriptions need filtering on the host side.",
      threads: "- No independent evaluation of transport performance.",
      sources: `${MS.spec}\n${MS.sec}`,
    }),
    "reports/should-accelerator-expose-an-mcp-server.md": report({
      q: "Should Accelerator expose an MCP server?", coverage: "answered", roundsCovered: 2, date: "2026-05-04",
      answer: "Yes, over standard input/output first: the protocol is small and the stdio transport needs no network exposure.",
      coverageText: "Answered from findings 01–04.",
      sources: `${MS.spec}\n${MS.guide}`,
    }),
  };

  const RESEARCH_SETS = {
    [LAP]: lapBase,
    [AEH]: aehBase,
    [PCE]: pceBase,
    [SVW]: svwBase,
    [MCP]: mcpBase,
  };

  // ── Variants for the fixed renderings ────────────────────────────────────
  const without = (files, path) => { const o = { ...files }; delete o[path]; return o; };

  const RESEARCH_SET_VARIANTS = {
    // 4c — identical to 4a apart from the status.
    "4c": { setId: LAP, files: { ...lapBase, "manifest.md": lapManifest({ status: "complete" }) } },

    // 5 — reopened: researching with the synthesis still primary, a round 4.
    "5": { setId: LAP, files: {
      ...lapBase,
      "manifest.md": lapManifest({ status: "researching", rounds: 4, updated: "2026-05-14" }),
      "outline.md": outline({
        name: LAP_NAME, date: "2026-05-05", status: "researching",
        rounds: LAP_OUTLINE_3 + `\n## Round 4\n- [ ] How do planning failures scale with plan length? — profiles: web, openalex`,
      }),
      "synthesis.md": lapSynthesis(4),
      ...lapReports({ plan: 4, ctx: 3, gpu: 4 }),
    } },

    // 7 — six unrecognised reasons and one unmatched finding.
    "7": { setId: LAP, files: {
      ...lapBase,
      "manifest.md": lapManifest({ findings: 11 }),
      "findings/07-do-agents-plan-better-with-tool-use-traces-web.md": finding({
        q: "Do agents plan better with tool-use traces?", profile: "web", round: 3, date: "2026-05-11",
        findings: `Agents shown traces of earlier tool calls produce shorter, more accurate
plans on repeated tasks (tier-2).`,
        sources: "- [Learning to plan from tool traces](https://traces.example/plan) — tier-2 — traces.example",
      }),
      "findings/notes.md": `---
title: "Scratch notes on planner benchmarks"
kind: "finding"
question: "Which planner do agent benchmarks rank first?"

PlanBench isolates planning; the leaderboards do not. Check whether the
leaderboard numbers hold the model fixed.
`,
      "findings/m.md": md({
        type: "topic-research", id: LAP, title: "Research Topic: LLM Agent Planning (copy)",
        status: "synthesised", kind: "manifest", slug: LAP,
      }, `A copy of the manifest saved into findings/ by mistake.\n`),
      "findings/scratch.md": `# Planner ideas

- Restate the plan every N steps?
- Cap re-plans at three, then escalate.
`,
      "reports/02-which-agent-frameworks-document-a-planning-api-web.md": lapFindings[findingPath(2, Q.frameworks, "web")],
      "reports/do-planners-need-tool-traces.MD": report({
        q: "Do planners need tool traces?", coverage: "partial", roundsCovered: 3, date: "2026-05-12",
        answer: "Probably: one practitioner write-up reports shorter plans from traces.",
        coverageText: "Answered from finding 07 alone.",
        sources: "- [Learning to plan from tool traces](https://traces.example/plan) — tier-2 — traces.example",
      }),
      "findings/09-how-do-agents-share-plans-across-sessions-web.levels/1.md": levelNote({
        q: "How do agents share plans across sessions?", profile: "web", level: 1, depth: 1, followUps: [],
        notes: "Left behind when its finding was deleted.",
        sources: "None found.",
      }),
    } },

    "brief-unrecognised": { setId: LAP, files: {
      ...lapBase,
      "brief.md": lapBase["brief.md"].replace('kind: "brief"', 'kind: "report"'),
    } },

    "outline-unrecognised": { setId: LAP, files: {
      ...lapBase,
      "outline.md": lapBase["outline.md"].replace('kind: "outline"\n', ""),
    } },

    "outline-unreadable": { setId: LAP, files: lapBase, unreadable: ["outline.md"] },

    // 8a — the open finding has been deleted from disk.
    "8a": { setId: LAP, files: without(lapBase, findingPath(3, Q.recover, "web")) },

    // 9 — manifest frontmatter left unclosed.
    "9": { setId: LAP, files: {
      ...lapBase,
      "manifest.md": lapBase["manifest.md"].replace(/\n---\n\n## Subject/, "\n\n## Subject"),
    } },
  };

  // ── Library index rows, kept in step with the manifests ─────────────────
  const LIB_ROWS = [
    { id: LAP, title: LAP_NAME,                       date: "2026-05-12", status: "synthesised", slug: LAP },
    { id: MCP, title: "Model Context Protocol",        date: "2026-05-04", status: "synthesised", slug: MCP },
    { id: AEH, title: "Agentic evaluation harnesses",  date: "2026-05-02", status: "researching", slug: AEH },
    { id: PCE, title: "Prompt caching economics",      date: "2026-04-28", status: "outlined",    slug: PCE },
    { id: SVW, title: "SSE vs WebSocket transports",   date: "2026-04-21", status: "briefed",     slug: SVW },
  ];
  window.LIBRARY_INDEX["topic-research"] = LIB_ROWS;
  const def = window.DOC_TYPES.find((d) => d.key === "topic-research");
  if (def) def.count = LIB_ROWS.length;

  Object.assign(window, { RESEARCH_SETS, RESEARCH_SET_VARIANTS });
})();
