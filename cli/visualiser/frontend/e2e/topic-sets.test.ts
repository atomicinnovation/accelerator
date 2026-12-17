import { describe, expect, it } from "vitest";
import { RUNTIME_SET_PREFIX } from "./fixture-snapshot";
import { type TopicSetOnDisk, topicSet } from "./topic-sets";

function textOf(set: TopicSetOnDisk, path: string): string {
  const content = set.files[path];
  return typeof content === "string" ? content : "";
}

function frontmatterOf(text: string): string {
  return text.split("---")[1] ?? "";
}

describe("topicSet", () => {
  it("mints a unique runtime set id from its name", () => {
    const first = topicSet("stale").build();
    const second = topicSet("stale").build();

    expect(first.id.startsWith(`${RUNTIME_SET_PREFIX}stale-`)).toBe(true);
    expect(second.id).not.toBe(first.id);
  });

  it("writes the manifest as the set's topic-research root", () => {
    const set = topicSet("m")
      .manifest({ status: "researching", primary: "brief.md", roundCount: 2 })
      .build();

    const manifest = frontmatterOf(textOf(set, "manifest.md"));
    expect(manifest).toContain('type: "topic-research"');
    expect(manifest).toContain('kind: "manifest"');
    expect(manifest).toContain(`id: "${set.id}"`);
    expect(manifest).toContain('status: "researching"');
    expect(manifest).toContain('primary: "brief.md"');
    expect(manifest).toContain("round_count: 2");
  });

  it("lists a brief's source profiles", () => {
    const set = topicSet("b")
      .brief({ sourceProfiles: ["web", "openalex"] })
      .build();

    expect(frontmatterOf(textOf(set, "brief.md"))).toContain(
      'source_profiles: ["web", "openalex"]',
    );
  });

  it("writes an outline's rounds as checklist lines naming their profiles", () => {
    const set = topicSet("o")
      .outline([
        [{ question: "Why?", profiles: ["web", "openalex"], ticked: true }],
        [{ question: "How?" }],
      ])
      .build();

    expect(textOf(set, "outline.md")).toContain(
      "## Round 1\n- [x] Why? — profiles: web, openalex\n",
    );
    expect(textOf(set, "outline.md")).toContain("## Round 2\n- [ ] How?\n");
  });

  it("writes an outline item's profiles after the dash it names", () => {
    const set = topicSet("o")
      .outline([
        [
          { question: "Why?", profiles: ["web", "arxiv"], dash: "–" },
          { question: "How?", profiles: ["web", "arxiv"], dash: "--" },
        ],
      ])
      .build();

    expect(textOf(set, "outline.md")).toContain(
      "- [ ] Why? – profiles: web, arxiv\n- [ ] How? -- profiles: web, arxiv\n",
    );
  });

  it("numbers findings by question and names them by question and profile", () => {
    const set = topicSet("f")
      .finding({ question: "Why now?", profile: "web", round: 1 })
      .finding({ question: "Why now?", profile: "openalex", round: 1 })
      .finding({ question: "How so?", profile: "web", round: 2, depth: 3 })
      .build();

    expect(Object.keys(set.files)).toEqual([
      "findings/01-why-now-web.md",
      "findings/01-why-now-openalex.md",
      "findings/02-how-so-web.md",
    ]);
    const deep = frontmatterOf(textOf(set, "findings/02-how-so-web.md"));
    expect(deep).toContain('question: "How so?"');
    expect(deep).toContain('source_profile: "web"');
    expect(deep).toContain("round: 2");
    expect(deep).toContain("depth: 3");
    expect(
      frontmatterOf(textOf(set, "findings/01-why-now-web.md")),
    ).not.toContain("depth");
  });

  it("writes a finding's level notes beside it, by lineage", () => {
    const set = topicSet("l")
      .finding({
        question: "Why?",
        profile: "web",
        round: 1,
        levels: [
          { lineage: "1", question: "Why?", followUps: ["What next?"] },
          { lineage: "2-1", question: "What next?" },
        ],
      })
      .build();

    const note = frontmatterOf(textOf(set, "findings/01-why-web.levels/1.md"));
    expect(note).toContain('kind: "level-note"');
    expect(note).toContain("level: 1");
    expect(note).toContain('follow_ups: ["What next?"]');
    expect(
      frontmatterOf(textOf(set, "findings/01-why-web.levels/2-1.md")),
    ).toContain("level: 2");
  });

  it("writes a synthesis and a report with what they cover", () => {
    const set = topicSet("r")
      .synthesis({ roundsCovered: 1 })
      .report({
        question: "Which is cheapest?",
        coverage: "partial",
        roundsCovered: 2,
        gaps: ["No vendor prices"],
      })
      .build();

    expect(frontmatterOf(textOf(set, "synthesis.md"))).toContain(
      "rounds_covered: 1",
    );
    const report = textOf(set, "reports/which-is-cheapest.md");
    expect(frontmatterOf(report)).toContain('coverage: "partial"');
    expect(frontmatterOf(report)).toContain("rounds_covered: 2");
    expect(report).toContain("## Gaps\n\n- No vendor prices\n");
  });

  it("writes a raw file as given", () => {
    const set = topicSet("x").raw("findings/scratch.md", "# Ideas\n").build();

    expect(textOf(set, "findings/scratch.md")).toBe("# Ideas\n");
  });
});
