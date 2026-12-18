---
type: "topic-research"
id: "outline"
title: "Static-Analysis-Driven Refactoring Workflow"
date: "2026-12-18T00:08:01+00:00"
author: "Toby Clemson"
producer: "research-topic"
status: "complete"
kind: "outline"
parent: "work-item:PP-159"
tags: ["research", "topic-research", "outline"]
last_updated: "2026-12-18T00:08:01+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Static-Analysis-Driven Refactoring Workflow

## Focus Areas

One focus area per line; each becomes a finding. This is the working log —
checkboxes track which focus areas have been researched.

## Round 1

- [x] What empirical evidence shows that code smells (such as God Class, Long Method and Feature Envy) predict change-proneness, fault-proneness or maintenance effort, and which smells carry the strongest effect? — profiles: openalex, arxiv
- [x] Do complexity and size metrics (cyclomatic complexity, cognitive complexity, Halstead measures, lines of code) predict defects or maintenance effort beyond what size alone explains? — profiles: openalex, arxiv
- [x] What evidence links coupling, cohesion, code duplication and architectural smells (such as cyclic dependencies and hub-like dependencies) to maintenance cost or defects? — profiles: openalex, arxiv
- [x] How do change-history signals (churn, hotspots of churn combined with complexity, change coupling) compare with static code metrics for predicting defects and prioritising refactoring targets? — profiles: openalex, web, arxiv
- [x] How well do code smells and technical-debt items flagged by static-analysis tools agree with what developers judge worth refactoring, and what false-positive rates do the tools show? — profiles: openalex, arxiv
- [x] What workflow shapes do refactoring recommendation systems and technical-debt prioritisation approaches use, from detection through recommendation and planning to application, and how are they adopted in practice? — profiles: openalex, web, arxiv
- [x] How correct and behaviour-preserving are refactorings applied by large language models, and which safeguards (tests, refactoring engines, static verification, human review) make LLM-applied refactoring safe? — profiles: openalex, web, arxiv
