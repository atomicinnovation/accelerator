import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { type APIRequestContext, expect } from "@playwright/test";
import { RUNTIME_SET_PREFIX, TOPIC_SETS_DIR } from "./fixture-snapshot.js";
import { FIXTURE_META_DIR } from "./global-setup.js";

export type RuntimeSetId = `${typeof RUNTIME_SET_PREFIX}${string}`;

export type FileContent = string | Uint8Array;

export interface TopicSetOnDisk {
  id: RuntimeSetId;
  files: Record<string, FileContent>;
}

export interface OutlineItem {
  question: string;
  profiles?: string[];
  ticked?: boolean;
  dash?: string;
}

export interface LevelNote {
  lineage: string;
  question: string;
  followUps?: string[];
}

export interface Finding {
  question: string;
  profile: string;
  round: number;
  depth?: number;
  levels?: LevelNote[];
  body?: string;
}

export interface Report {
  question: string;
  coverage: string;
  roundsCovered: number;
  gaps?: string[];
}

type Frontmatter = [key: string, value: string | number | string[]][];

let mintedSets = 0;

export function topicSet(name: string): TopicSetBuilder {
  mintedSets += 1;
  return new TopicSetBuilder(
    `${RUNTIME_SET_PREFIX}${name}-${process.pid}-${Date.now()}-${mintedSets}`,
  );
}

export class TopicSetBuilder {
  private readonly files: Record<string, FileContent> = {};
  private readonly questionNumbers = new Map<string, number>();

  constructor(private readonly id: RuntimeSetId) {}

  manifest({
    status,
    primary,
    roundCount = 0,
  }: {
    status: string;
    primary?: string;
    roundCount?: number;
  }): this {
    return this.raw(
      "manifest.md",
      document(
        [
          ["type", "topic-research"],
          ["kind", "manifest"],
          ["id", this.id],
          ["title", `Topic ${this.id}`],
          ["status", status],
          ["slug", this.id],
          ["round_count", roundCount],
          ...(primary === undefined
            ? []
            : ([["primary", primary]] satisfies Frontmatter)),
        ],
        "## Subject\n\nA set an end-to-end spec writes.\n",
      ),
    );
  }

  brief({ sourceProfiles }: { sourceProfiles?: string[] } = {}): this {
    return this.raw(
      "brief.md",
      document(
        [
          ["kind", "brief"],
          ["title", "Brief"],
          ...(sourceProfiles === undefined
            ? []
            : ([["source_profiles", sourceProfiles]] satisfies Frontmatter)),
        ],
        "## Subject\n\nWhat the set researches.\n",
      ),
    );
  }

  outline(rounds: OutlineItem[][]): this {
    const roundLines = rounds
      .map(
        (items, at) => `## Round ${at + 1}\n${items.map(outlineLine).join("")}`,
      )
      .join("\n");
    return this.raw(
      "outline.md",
      document(
        [
          ["kind", "outline"],
          ["title", "Outline"],
        ],
        `Research rounds for this set.\n\n${roundLines}`,
      ),
    );
  }

  finding(finding: Finding): this {
    const stem = `${pad(this.numberOf(finding.question))}-${slugOf(
      finding.question,
    )}-${finding.profile}`;
    this.raw(
      `findings/${stem}.md`,
      document(
        [
          ["kind", "finding"],
          ["title", `Finding: ${finding.question}`],
          ["question", finding.question],
          ["source_profile", finding.profile],
          ["round", finding.round],
          ...(finding.depth === undefined
            ? []
            : ([["depth", finding.depth]] satisfies Frontmatter)),
        ],
        finding.body ?? `## Question\n\n${finding.question}\n`,
      ),
    );
    for (const note of finding.levels ?? []) {
      this.levelNote(`findings/${stem}.levels`, note);
    }
    return this;
  }

  levelNote(levelsDirectory: string, note: LevelNote): this {
    return this.raw(
      `${levelsDirectory}/${note.lineage}.md`,
      document(
        [
          ["kind", "level-note"],
          ["title", note.question],
          ["question", note.question],
          ["source_profile", "web"],
          ["level", note.lineage.split("-").length],
          ["follow_ups", note.followUps ?? []],
        ],
        `## Question\n\n${note.question}\n`,
      ),
    );
  }

  synthesis({ roundsCovered }: { roundsCovered: number }): this {
    return this.raw(
      "synthesis.md",
      document(
        [
          ["kind", "synthesis"],
          ["title", "Synthesis"],
          ["rounds_covered", roundsCovered],
        ],
        "## Overview\n\nWhat the findings add up to.\n",
      ),
    );
  }

  report(report: Report): this {
    const gaps =
      report.gaps === undefined
        ? ""
        : `\n## Gaps\n\n${report.gaps.map((gap) => `- ${gap}\n`).join("")}`;
    return this.raw(
      `reports/${slugOf(report.question)}.md`,
      document(
        [
          ["kind", "report"],
          ["title", `Report: ${report.question}`],
          ["question", report.question],
          ["coverage", report.coverage],
          ["rounds_covered", report.roundsCovered],
        ],
        `## Answer\n\nWhat the corpus says.\n${gaps}`,
      ),
    );
  }

  raw(path: string, text: FileContent): this {
    this.files[path] = text;
    return this;
  }

  build(): TopicSetOnDisk {
    return { id: this.id, files: { ...this.files } };
  }

  private numberOf(question: string): number {
    const known = this.questionNumbers.get(question);
    if (known !== undefined) return known;
    const next = this.questionNumbers.size + 1;
    this.questionNumbers.set(question, next);
    return next;
  }
}

export function topicSetDirectory(set: TopicSetOnDisk): string {
  return join(FIXTURE_META_DIR, TOPIC_SETS_DIR, set.id);
}

// The server learns of a file written behind its back from the OS file
// watcher, which a loaded machine can delay by several seconds.
const INDEXING = { timeout: 15_000 };

export async function writeTopicSet(
  request: APIRequestContext,
  set: TopicSetOnDisk,
): Promise<void> {
  const paths = Object.keys(set.files);
  const membersFirst = [
    ...paths.filter((path) => path !== "manifest.md"),
    ...paths.filter((path) => path === "manifest.md"),
  ];
  for (const path of membersFirst) {
    writeSetFile(set, path, set.files[path] ?? "");
  }
  await expect
    .poll(() => listedPaths(request, set), INDEXING)
    .toEqual(expect.arrayContaining(paths));
}

export function writeSetFile(
  set: TopicSetOnDisk,
  path: string,
  text: FileContent,
): void {
  const file = join(topicSetDirectory(set), path);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, text);
}

export async function writeIndexedSetFile(
  request: APIRequestContext,
  set: TopicSetOnDisk,
  path: string,
  text: FileContent,
): Promise<void> {
  const indexedBefore = await indexedEtag(request, set, path);
  writeSetFile(set, path, text);
  await expect
    .poll(() => indexedEtag(request, set, path), INDEXING)
    .not.toBe(indexedBefore);
}

export async function deleteIndexedSetFile(
  request: APIRequestContext,
  set: TopicSetOnDisk,
  path: string,
): Promise<void> {
  rmSync(join(topicSetDirectory(set), path));
  await expect
    .poll(() => listedPaths(request, set), INDEXING)
    .not.toContain(path);
}

export async function removeTopicSet(set: TopicSetOnDisk): Promise<void> {
  rmSync(topicSetDirectory(set), { recursive: true, force: true });
}

async function indexedEtag(
  request: APIRequestContext,
  set: TopicSetOnDisk,
  path: string,
): Promise<string | null> {
  if (!(await listedPaths(request, set)).includes(path)) return null;
  const response = await request.get(
    `/api/docs/meta/${TOPIC_SETS_DIR}/${set.id}/${path}`,
  );
  return response.ok() ? (response.headers().etag ?? null) : null;
}

async function listedPaths(
  request: APIRequestContext,
  set: TopicSetOnDisk,
): Promise<string[]> {
  const response = await request.get(
    `/api/sets/topic-research/${encodeURIComponent(set.id)}`,
  );
  if (!response.ok()) return [];
  const listed = (await response.json()) as {
    root: { setRelativePath: string };
    members: { setRelativePath: string }[];
  };
  return [
    listed.root.setRelativePath,
    ...listed.members.map((member) => member.setRelativePath),
  ];
}

function document(frontmatter: Frontmatter, body = ""): string {
  const lines = frontmatter.map(
    ([key, value]) => `${key}: ${yamlValue(value)}`,
  );
  return `---\n${lines.join("\n")}\n---\n\n${body}`;
}

function yamlValue(value: string | number | string[]): string {
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) return `[${value.map(quoted).join(", ")}]`;
  return quoted(value);
}

function quoted(text: string): string {
  return JSON.stringify(text);
}

function outlineLine(item: OutlineItem): string {
  const box = item.ticked ? "[x]" : "[ ]";
  const profiles =
    item.profiles === undefined
      ? ""
      : ` ${item.dash ?? "—"} profiles: ${item.profiles.join(", ")}`;
  return `- ${box} ${item.question}${profiles}\n`;
}

function slugOf(question: string): string {
  return question
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function pad(number: number): string {
  return String(number).padStart(2, "0");
}
