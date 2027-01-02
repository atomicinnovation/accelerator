import { rmSync, writeFileSync } from "node:fs";
import { basename, join } from "node:path";
import type { APIRequestContext, Locator, Page } from "@playwright/test";
import { expect, test } from "./fixtures.js";
import { FIXTURE_META_DIR } from "./global-setup.js";
import {
  removeTopicSet,
  type TopicSetOnDisk,
  topicSet,
  writeTopicSet,
} from "./topic-sets.js";

const PLAN = "How do agents plan?";
const PLAN_SPACED = "How  do \t agents plan?";
const FRAMEWORKS = "Which frameworks document planning?";
const FRAMEWORKS_FULLWIDTH = "Which ｆrameworks document planning?";
const FRAMEWORKS_LOWER_CASE = "which frameworks document planning?";
const FRAMEWORKS_NO_MARK = "Which frameworks document planning";
const CONTEXT = "What limits context windows?";
const OFF_OUTLINE = "Is this question in the outline?";
const FOLLOW_UP_LENGTH = "How long a plan can an agent hold?";
const FOLLOW_UP_RECOVERY = "Does planning help recovery?";
const FOLLOW_UP_BREAKDOWN = "Where do plans first break down?";

const PLAN_WEB = "findings/01-how-do-agents-plan-web.md";
const PLAN_OPENALEX = "findings/01-how-do-agents-plan-openalex.md";
const PLAN_SPACED_WEB = "findings/02-how-do-agents-plan-web.md";
const FRAMEWORKS_FULLWIDTH_WEB =
  "findings/03-which-rameworks-document-planning-web.md";
const FRAMEWORKS_LOWER_CASE_WEB =
  "findings/04-which-frameworks-document-planning-web.md";
const FRAMEWORKS_NO_MARK_WEB =
  "findings/05-which-frameworks-document-planning-web.md";
const OFF_OUTLINE_WEB = "findings/06-is-this-question-in-the-outline-web.md";
const SUPERSEDED =
  "findings/07-which-frameworks-document-planning-carrier-pigeon.md";
const LEGACY = "findings/08-context-limits.md";
const LEVELS = "findings/01-how-do-agents-plan-web.levels";
const PLAN_REPORT = "reports/how-do-agents-plan.md";
const UNREAD_FIRST = "Both surveys agree on the planning loop.";
const UNREAD_SECOND = "  The blog post was retracted after review.";

const planning = topicSet("planning")
  .manifest({ status: "synthesised", primary: "synthesis.md", roundCount: 3 })
  .brief({ sourceProfiles: ["web", "openalex"] })
  .outline([
    [
      { question: PLAN, profiles: ["web", "openalex"], ticked: true },
      { question: FRAMEWORKS, ticked: true },
    ],
    [{ question: CONTEXT, profiles: ["web", "arxiv"] }],
    [{ question: PLAN, profiles: ["web"] }],
  ])
  .finding({
    question: PLAN,
    profile: "web",
    round: 1,
    depth: 3,
    levels: [
      { lineage: "2-2", question: FOLLOW_UP_RECOVERY },
      {
        lineage: "1",
        question: PLAN,
        followUps: [FOLLOW_UP_LENGTH, FOLLOW_UP_RECOVERY],
      },
      { lineage: "3-1-1", question: FOLLOW_UP_BREAKDOWN },
      {
        lineage: "2-1",
        question: FOLLOW_UP_LENGTH,
        followUps: [FOLLOW_UP_BREAKDOWN],
      },
    ],
    body:
      `## Question\n\n${PLAN}\n\n## Sources\n\n` +
      "- [Planning survey](https://blog.example/planning) — tier-2 — " +
      "blog.example\n" +
      `${UNREAD_FIRST}\n` +
      `${UNREAD_SECOND}\n` +
      "- [Retracted survey](https://b.example/) — " +
      "tier-3 (retracted; also tier-1) — b.example\n",
  })
  .finding({ question: PLAN, profile: "openalex", round: 1 })
  .finding({ question: PLAN_SPACED, profile: "web", round: 3 })
  .finding({ question: FRAMEWORKS_FULLWIDTH, profile: "web", round: 1 })
  .finding({ question: FRAMEWORKS_LOWER_CASE, profile: "web", round: 1 })
  .finding({ question: FRAMEWORKS_NO_MARK, profile: "web", round: 1 })
  .finding({ question: OFF_OUTLINE, profile: "web", round: 2 })
  .raw(
    SUPERSEDED,
    "---\nkind: finding\ntitle: Superseded finding\n" +
      `question: "${FRAMEWORKS}"\nsource_profile: carrier-pigeon\n` +
      "round: 1\nstate: superseded\n---\n\nA finding replaced by another.\n",
  )
  .raw(
    LEGACY,
    "---\nkind: finding\ntitle: Legacy finding\n" +
      `question: "${CONTEXT}"\nsource_profile: web\nround: 2\n---\n\n` +
      "A finding named before profiles were part of the name.\n",
  )
  .synthesis({ roundsCovered: 3 })
  .report({ question: PLAN, coverage: "answered", roundsCovered: 3 })
  .build();

const STATUSES = [
  "briefed",
  "outlined",
  "researching",
  "synthesised",
  "complete",
] as const;

const statusSets = STATUSES.map((status) => {
  const set = topicSet(status)
    .manifest({ status, primary: "brief.md", roundCount: 1 })
    .brief();
  if (status !== "briefed") set.outline([[{ question: PLAN }]]);
  if (status !== "briefed" && status !== "outlined") {
    set.finding({ question: PLAN, profile: "web", round: 1 });
  }
  if (status === "synthesised" || status === "complete") {
    set.synthesis({ roundsCovered: 1 });
  }
  return { status, set: set.build() };
});

const briefWhenPrimaryIsMissing = topicSet("primary-missing")
  .manifest({ status: "researching", primary: "synthesis.md" })
  .brief()
  .build();

const manifestWithoutBrief = topicSet("no-brief")
  .manifest({ status: "researching", primary: "brief.md" })
  .build();

const reopened = topicSet("reopened")
  .manifest({ status: "researching", primary: "synthesis.md", roundCount: 2 })
  .brief()
  .synthesis({ roundsCovered: 2 })
  .report({ question: PLAN, coverage: "answered", roundsCovered: 1 })
  .report({
    question: CONTEXT,
    coverage: "partial",
    roundsCovered: 2,
    gaps: ["No vendor publishes its context limits"],
  })
  .build();

const behindRounds = topicSet("behind")
  .manifest({ status: "synthesised", primary: "synthesis.md", roundCount: 3 })
  .synthesis({ roundsCovered: 2 })
  .build();

const upToDate = topicSet("up-to-date")
  .manifest({ status: "synthesised", primary: "synthesis.md", roundCount: 2 })
  .synthesis({ roundsCovered: 2 })
  .build();

const unclosedManifest = topicSet("unclosed")
  .raw("manifest.md", "---\nstatus: researching\n\nNo closing fence.\n")
  .brief()
  .build();

const bogusStatus = topicSet("bogus")
  .manifest({ status: "bogus", primary: "brief.md" })
  .brief()
  .build();

const bogusWithoutBrief = topicSet("bogus-no-brief")
  .manifest({ status: "bogus" })
  .finding({ question: PLAN, profile: "web", round: 1 })
  .build();

const UNPARSEABLE = "findings/broken.md";
const NOT_MEMBER_KIND = "findings/m.md";
const NO_KIND = "findings/scratch.md";
const MISPLACED = "reports/02-which-frameworks-document-planning-web.md";
const MISNAMED = "findings/cost.md";
const ORPHANED = "findings/09-gone-web.levels/1.md";

const unrecognised = topicSet("unrecognised")
  .manifest({ status: "researching", primary: "brief.md", roundCount: 1 })
  .brief()
  .outline([[{ question: FRAMEWORKS }]])
  .raw(UNPARSEABLE, "---\ntitle: [unclosed\n---\n\nBroken frontmatter.\n")
  .raw(
    NOT_MEMBER_KIND,
    "---\nkind: manifest\ntitle: A misplaced manifest\n---\n\nA copy.\n",
  )
  .raw(NO_KIND, "Planner ideas, with no frontmatter at all.\n")
  .raw(
    MISPLACED,
    "---\nkind: finding\ntitle: A finding among reports\n" +
      `question: "${FRAMEWORKS}"\nsource_profile: web\nround: 1\n---\n\n` +
      "Saved in the wrong directory.\n",
  )
  .raw(
    MISNAMED,
    "---\nkind: finding\ntitle: An unnumbered finding\n" +
      `question: "${CONTEXT}"\nsource_profile: web\nround: 1\n---\n\n` +
      "Named without its number or profile.\n",
  )
  .raw(
    ORPHANED,
    "---\nkind: level-note\ntitle: An orphaned note\n" +
      `question: "${CONTEXT}"\nsource_profile: web\nlevel: 1\n` +
      "follow_ups: []\n---\n\nLeft behind when its finding was deleted.\n",
  )
  .build();

const unreadableOutline = topicSet("unreadable-outline")
  .manifest({ status: "researching", primary: "brief.md", roundCount: 1 })
  .brief()
  .raw(
    "outline.md",
    Buffer.concat([
      Buffer.from("---\nkind: outline\ntitle: Outline\n---\n\n## Round 1\n"),
      Buffer.from([0xff, 0xfe, 0x0a]),
    ]),
  )
  .finding({ question: PLAN, profile: "web", round: 1 })
  .build();

const unrecognisedRoundDocuments = topicSet("unrecognised-outline")
  .manifest({ status: "researching", primary: "brief.md", roundCount: 1 })
  .raw("brief.md", "---\ntitle: Brief\n---\n\nNo kind.\n")
  .raw("outline.md", `---\ntitle: Outline\n---\n\n## Round 1\n- [ ] ${PLAN}\n`)
  .finding({ question: PLAN, profile: "web", round: 1 })
  .build();

const withoutRoundDocuments = topicSet("no-round-documents")
  .manifest({ status: "researching", roundCount: 1 })
  .finding({ question: PLAN, profile: "web", round: 1 })
  .build();

const LONG_FINDING = "findings/01-how-do-agents-plan-web.md";

const longMember = topicSet("long")
  .manifest({ status: "researching", primary: "brief.md", roundCount: 1 })
  .brief()
  .finding({
    question: PLAN,
    profile: "web",
    round: 1,
    body: Array.from(
      { length: 120 },
      (_, at) => `Paragraph ${at + 1} of a long finding.\n`,
    ).join("\n"),
  })
  .build();

const outlinePairs = topicSet("outline-pairs")
  .manifest({ status: "researching", primary: "brief.md", roundCount: 3 })
  .brief({ sourceProfiles: ["web", "openalex"] })
  .outline([
    [
      { question: PLAN, profiles: ["web", "openalex", "arxiv"], ticked: true },
      { question: FRAMEWORKS, ticked: true },
    ],
    [{ question: CONTEXT, profiles: ["web", "arxiv"], dash: "–" }],
    [{ question: PLAN, profiles: ["web", "arxiv"], dash: "--" }],
  ])
  .finding({ question: PLAN, profile: "web", round: 1 })
  .finding({ question: CONTEXT, profile: "arxiv", round: 2 })
  .build();

const outlineBesideBareBrief = topicSet("outline-bare-brief")
  .manifest({ status: "outlined", primary: "brief.md", roundCount: 1 })
  .brief()
  .outline([[{ question: PLAN, profiles: ["web", "openalex"] }]])
  .build();

function writtenForTheseTests(...sets: TopicSetOnDisk[]): void {
  test.beforeAll(async ({ playwright }) => {
    const request = await playwright.request.newContext({
      baseURL: process.env.BASE_URL,
    });
    try {
      for (const set of sets) await writeTopicSet(request, set);
    } finally {
      await request.dispose();
    }
  });
  test.afterAll(async () => {
    for (const set of sets) await removeTopicSet(set);
  });
}

function setUrl(set: TopicSetOnDisk): string {
  return `/library/topic-research/${set.id}`;
}

function memberUrl(set: TopicSetOnDisk, path: string): string {
  return `${setUrl(set)}/${path}`;
}

function navigation(page: Page): Locator {
  return page.getByRole("navigation", { name: "Set navigation" });
}

function entry(page: Page, set: TopicSetOnDisk, path: string): Locator {
  return navigation(page).locator(`a[href="${memberUrl(set, path)}"]`);
}

function section(page: Page, title: string): Locator {
  return navigation(page)
    .locator("section")
    .filter({
      has: page.getByRole("heading", {
        level: 2,
        name: new RegExp(`^${title}`),
      }),
    });
}

function focusArea(page: Page, question: string): Locator {
  return navigation(page)
    .locator("[data-group]")
    .filter({ has: page.getByText(question, { exact: true }) });
}

function documentPane(page: Page): Locator {
  return page.locator("[data-document-pane]");
}

function openTitle(page: Page): Locator {
  return documentPane(page).getByRole("heading", { level: 1 });
}

async function linkedPaths(
  container: Locator,
  set: TopicSetOnDisk,
): Promise<string[]> {
  const prefix = `${setUrl(set)}/`;
  const hrefs = await container
    .locator(":scope > ul > li > a")
    .evaluateAll((links) => links.map((link) => link.getAttribute("href")));
  return hrefs.map((href) => (href ?? "").slice(prefix.length));
}

test.describe("set page navigation", () => {
  writtenForTheseTests(planning);

  test("links every member of the set", async ({ page }) => {
    await page.goto(setUrl(planning));

    for (const path of [
      "manifest.md",
      "brief.md",
      "outline.md",
      "synthesis.md",
      PLAN_WEB,
      PLAN_OPENALEX,
      PLAN_REPORT,
    ]) {
      await expect(entry(page, planning, path)).toHaveCount(1);
    }
  });

  test("reveals a finding's level notes only while it or one of its notes is open", async ({
    page,
  }) => {
    const firstNote = entry(page, planning, `${LEVELS}/1.md`);

    await page.goto(setUrl(planning));
    await expect(openTitle(page)).toHaveText("Synthesis");
    await expect(firstNote).toHaveCount(0);

    await entry(page, planning, PLAN_WEB).click();
    await expect(openTitle(page)).toHaveText(`Finding: ${PLAN}`);
    await expect(firstNote).toBeVisible();

    await page.goto(memberUrl(planning, `${LEVELS}/2-2.md`));
    await expect(openTitle(page)).toHaveText(FOLLOW_UP_RECOVERY);
    await expect(firstNote).toBeVisible();
    await expect(entry(page, planning, `${LEVELS}/2-2.md`)).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  test("orders a finding's level notes by lineage, with each level and its follow-ups", async ({
    page,
  }) => {
    await page.goto(memberUrl(planning, PLAN_WEB));
    const notes = navigation(page).locator(
      `ul[aria-labelledby="${await entry(page, planning, PLAN_WEB).getAttribute("id")}"]`,
    );

    expect(
      await notes
        .locator(":scope > li > a")
        .evaluateAll((links) =>
          links.map((link) => link.getAttribute("href")?.split("/").at(-1)),
        ),
    ).toEqual(["1.md", "2-1.md", "2-2.md", "3-1-1.md"]);
    const first = entry(page, planning, `${LEVELS}/1.md`);
    await expect(first).toContainText("level 1");
    await expect(first).toContainText("follow-ups");
    await expect(first).toContainText(FOLLOW_UP_LENGTH);
    await expect(first).toContainText(FOLLOW_UP_RECOVERY);
    await expect(entry(page, planning, `${LEVELS}/2-1.md`)).toContainText(
      "level 2",
    );
    await expect(entry(page, planning, `${LEVELS}/3-1-1.md`)).toContainText(
      "level 3",
    );
    await expect(entry(page, planning, `${LEVELS}/2-2.md`)).toContainText(
      "no follow-ups",
    );
  });

  test("shows no level notes beneath an open finding that has none", async ({
    page,
  }) => {
    await page.goto(memberUrl(planning, PLAN_OPENALEX));
    await expect(openTitle(page)).toHaveText(`Finding: ${PLAN}`);

    await expect(navigation(page).locator('a[href*=".levels/"]')).toHaveCount(
      0,
    );
  });

  test("loads every kind of member directly, with the navigation beside it", async ({
    page,
  }) => {
    const titles: [string, string][] = [
      ["manifest.md", `Topic ${planning.id}`],
      ["brief.md", "Brief"],
      ["outline.md", "Outline"],
      [PLAN_WEB, `Finding: ${PLAN}`],
      [`${LEVELS}/3-1-1.md`, FOLLOW_UP_BREAKDOWN],
      ["synthesis.md", "Synthesis"],
      [PLAN_REPORT, `Report: ${PLAN}`],
    ];
    for (const [path, title] of titles) {
      await page.goto(memberUrl(planning, path));
      await expect(openTitle(page)).toHaveText(title);
      await expect(entry(page, planning, path)).toHaveAttribute(
        "aria-current",
        "page",
      );
    }
  });

  test("shows a not-found state, with the navigation, for a path naming no member", async ({
    page,
  }) => {
    await page.goto(memberUrl(planning, "findings/nope.md"));

    const notFound = documentPane(page).getByRole("status", {
      name: "No document at this path",
    });
    await expect(notFound).toContainText(
      `${planning.id} has no member at findings/nope.md.`,
    );
    await expect(notFound.getByRole("link")).toHaveText(
      `‹ Back to Topic ${planning.id}`,
    );
    await expect(entry(page, planning, "brief.md")).toBeVisible();
  });

  test("renders a member's Sources as structured entries", async ({ page }) => {
    await page.goto(memberUrl(planning, PLAN_WEB));

    const sources = documentPane(page).getByRole("region", {
      name: "Sources",
    });
    const retracted = sources
      .getByRole("listitem")
      .filter({ hasText: "Retracted survey" });
    const tierElements = [
      retracted.getByText("tier-3", { exact: true }),
      retracted.getByText("retracted", { exact: true }),
      retracted.getByText("also tier-1", { exact: true }),
    ];
    for (const element of tierElements) {
      await expect(element).toBeVisible();
      await expect(element).not.toContainText(/[(;)]/);
    }
    await expect(documentPane(page)).not.toContainText(
      "tier-3 (retracted; also tier-1)",
    );
    await expect(
      documentPane(page)
        .getByRole("listitem")
        .filter({ hasText: "Planning survey — tier-2 — blog.example" }),
    ).toHaveCount(0);
  });

  test("shows a tier's meaning on hover and on focus, until Escape", async ({
    page,
  }) => {
    await page.goto(memberUrl(planning, PLAN_WEB));
    const survey = documentPane(page)
      .getByRole("region", { name: "Sources" })
      .getByRole("listitem")
      .filter({ hasText: "Planning survey" });
    const meaning = survey.getByRole("tooltip");
    const tier = meaning.locator("..");
    const shownWidth = async () => (await meaning.boundingBox())?.width ?? 0;

    await expect(meaning).toHaveText("reputable secondary");
    expect(await shownWidth()).toBeLessThanOrEqual(1);

    await tier.hover();
    await expect.poll(shownWidth).toBeGreaterThan(1);

    await page.mouse.move(0, 0);
    await expect.poll(shownWidth).toBeLessThanOrEqual(1);

    await tier.focus();
    await expect.poll(shownWidth).toBeGreaterThan(1);

    await page.keyboard.press("Escape");
    await expect.poll(shownWidth).toBeLessThanOrEqual(1);
  });

  test("the unread lines open on request", async ({ page }) => {
    await page.goto(memberUrl(planning, PLAN_WEB));

    const sources = documentPane(page).getByRole("region", {
      name: "Sources",
    });
    const lines = sources.locator("pre");
    await expect(lines).toBeHidden();

    await sources
      .getByText("2 lines in this section could not be read")
      .click();

    await expect(lines).toBeVisible();
    expect(await lines.textContent()).toBe(
      `${UNREAD_FIRST}\n${UNREAD_SECOND}\n`,
    );
  });

  test("a non-topic document's Sources stay a markdown list", async ({
    page,
    request,
  }) => {
    const relPath = "meta/research/codebase/2026-01-03-sources-elsewhere.md";
    const file = join(
      FIXTURE_META_DIR,
      "research",
      "codebase",
      basename(relPath),
    );
    writeFileSync(
      file,
      "---\ntitle: Sources elsewhere\n---\n\n# Sources elsewhere\n\n" +
        "## Sources\n\n- [T](https://a.example/) — tier-1 — venue\n",
    );
    try {
      await expect
        .poll(() => listedResearch(request), { timeout: 15_000 })
        .toContain(relPath);

      await page.goto(`/library/codebase-research/${basename(relPath, ".md")}`);

      await expect(
        page.getByRole("listitem").filter({ hasText: "T — tier-1 — venue" }),
      ).toBeVisible();
      await expect(page.getByText("tier-1", { exact: true })).toHaveCount(0);
    } finally {
      rmSync(file, { force: true });
    }
  });
});

async function listedResearch(request: APIRequestContext): Promise<string[]> {
  const response = await request.get("/api/docs?type=codebase-research");
  if (!response.ok()) return [];
  const { docs } = (await response.json()) as { docs: { relPath: string }[] };
  return docs.map((doc) => doc.relPath);
}

test.describe("set page findings", () => {
  writtenForTheseTests(planning);

  test("places findings under the focus area whose question they ask", async ({
    page,
  }) => {
    await page.goto(setUrl(planning));

    const plan = focusArea(page, PLAN);
    await expect(plan).toContainText("Q1");
    await expect(plan).toContainText("rounds 1, 3");
    expect(await linkedPaths(plan, planning)).toEqual(
      expect.arrayContaining([PLAN_WEB, PLAN_OPENALEX, PLAN_SPACED_WEB]),
    );
    expect(await linkedPaths(focusArea(page, FRAMEWORKS), planning)).toEqual(
      expect.arrayContaining([FRAMEWORKS_FULLWIDTH_WEB, SUPERSEDED]),
    );
    expect(await linkedPaths(focusArea(page, CONTEXT), planning)).toEqual([
      LEGACY,
    ]);
  });

  test("lists a finding whose question differs by case or a trailing mark as unmatched", async ({
    page,
  }) => {
    await page.goto(setUrl(planning));

    const unmatched = section(page, "Unmatched findings");
    await expect(unmatched).toContainText("question not in the outline");
    expect(await linkedPaths(unmatched, planning)).toEqual(
      expect.arrayContaining([
        FRAMEWORKS_LOWER_CASE_WEB,
        FRAMEWORKS_NO_MARK_WEB,
        OFF_OUTLINE_WEB,
      ]),
    );
    await expect(entry(page, planning, OFF_OUTLINE_WEB)).toContainText(
      OFF_OUTLINE,
    );
  });

  test("shows each finding's profile and depth, an unstamped depth as 1", async ({
    page,
  }) => {
    await page.goto(setUrl(planning));

    await expect(entry(page, planning, PLAN_WEB)).toContainText("web");
    await expect(entry(page, planning, PLAN_WEB)).toContainText("depth 3");
    await expect(entry(page, planning, PLAN_OPENALEX)).toContainText(
      "openalex",
    );
    await expect(entry(page, planning, PLAN_OPENALEX)).toContainText("depth 1");
  });

  test("shows a finding of an unknown profile with an unknown field as readable, marked unassigned", async ({
    page,
  }) => {
    await page.goto(setUrl(planning));

    const superseded = entry(page, planning, SUPERSEDED);
    await expect(superseded).toContainText("carrier-pigeon");
    await expect(superseded).toContainText("unassigned profile");

    await superseded.click();
    await expect(openTitle(page)).toHaveText("Superseded finding");
    await expect(documentPane(page)).toContainText(
      "A finding replaced by another.",
    );
  });
});

test.describe("set page status", () => {
  writtenForTheseTests(...statusSets.map(({ set }) => set));

  for (const { status, set } of statusSets) {
    test(`shows a ${status} set's status`, async ({ page }) => {
      await page.goto(setUrl(set));

      const label = status.charAt(0).toUpperCase() + status.slice(1);
      await expect(
        navigation(page).locator("header").getByText(label, { exact: true }),
      ).toBeVisible();
    });
  }

  test("shows a briefed set's empty outline, findings, synthesis and reports", async ({
    page,
  }) => {
    await page.goto(setUrl(statusSets[0].set));

    for (const empty of [
      "No outline yet",
      "No findings yet",
      "No synthesis yet",
      "No reports yet",
    ]) {
      await expect(navigation(page)).toContainText(empty);
    }
  });

  test("shows an outlined set's outline and its empty findings", async ({
    page,
  }) => {
    const outlined = statusSets[1].set;
    await page.goto(setUrl(outlined));

    await expect(entry(page, outlined, "outline.md")).toBeVisible();
    await expect(navigation(page)).toContainText("No findings yet");
    await expect(navigation(page)).not.toContainText("No outline yet");
  });
});

test.describe("set page default member", () => {
  writtenForTheseTests(
    planning,
    statusSets[2].set,
    briefWhenPrimaryIsMissing,
    manifestWithoutBrief,
  );

  test("opens the member primary names", async ({ page }) => {
    await page.goto(setUrl(planning));
    await expect(openTitle(page)).toHaveText("Synthesis");

    await page.goto(setUrl(statusSets[2].set));
    await expect(openTitle(page)).toHaveText("Brief");
  });

  test("opens the brief when primary names a missing member", async ({
    page,
  }) => {
    await page.goto(setUrl(briefWhenPrimaryIsMissing));

    await expect(openTitle(page)).toHaveText("Brief");
  });

  test("opens the manifest when there is no brief", async ({ page }) => {
    await page.goto(setUrl(manifestWithoutBrief));

    await expect(openTitle(page)).toHaveText(
      `Topic ${manifestWithoutBrief.id}`,
    );
  });
});

test.describe("set page staleness and reports", () => {
  writtenForTheseTests(reopened, behindRounds, upToDate);

  test("marks a reopened set's synthesis stale and its header reopened", async ({
    page,
  }) => {
    await page.goto(setUrl(reopened));

    await expect(
      navigation(page).locator("header").getByText("reopened", { exact: true }),
    ).toBeVisible();
    const synthesis = entry(page, reopened, "synthesis.md");
    await expect(synthesis).toContainText("stale");
    await expect(synthesis).toContainText("written before reopening");
  });

  test("marks a synthesis covering fewer rounds than the manifest stale", async ({
    page,
  }) => {
    await page.goto(setUrl(behindRounds));

    const synthesis = entry(page, behindRounds, "synthesis.md");
    await expect(synthesis).toContainText("stale");
    await expect(synthesis).toContainText("covers 2 of 3 rounds");
  });

  test("leaves a synthesis covering every round unmarked", async ({ page }) => {
    await page.goto(setUrl(upToDate));

    await expect(entry(page, upToDate, "synthesis.md")).not.toContainText(
      "stale",
    );
  });

  test("marks a report stale and out of date beside its coverage", async ({
    page,
  }) => {
    await page.goto(setUrl(reopened));

    const behind = entry(page, reopened, "reports/how-do-agents-plan.md");
    await expect(behind).toContainText(PLAN);
    await expect(behind).toContainText("answered");
    await expect(behind).toContainText("stale");
    await expect(behind).toContainText("covers 1 of 2 rounds");
    await expect(behind).toContainText(
      "may be out of date: the set has been reopened",
    );

    const partial = entry(
      page,
      reopened,
      "reports/what-limits-context-windows.md",
    );
    await expect(partial).toContainText("partial");
    await expect(partial).not.toContainText("stale");
    await expect(partial).toContainText(
      "may be out of date: the set has been reopened",
    );
  });

  test("renders a partial report's Gaps section when it is open", async ({
    page,
  }) => {
    await page.goto(
      memberUrl(reopened, "reports/what-limits-context-windows.md"),
    );

    await expect(
      documentPane(page).getByRole("heading", { level: 2, name: "Gaps" }),
    ).toBeVisible();
    await expect(documentPane(page)).toContainText(
      "No vendor publishes its context limits",
    );
  });
});

test.describe("set page set-level error", () => {
  writtenForTheseTests(unclosedManifest, bogusStatus, bogusWithoutBrief);

  function banner(page: Page): Locator {
    return documentPane(page).getByRole("alert", {
      name: "Set manifest unreadable",
    });
  }

  test("shows the error above the brief for unclosed frontmatter", async ({
    page,
  }) => {
    await page.goto(setUrl(unclosedManifest));

    await expect(banner(page)).toContainText(
      "manifest.md has frontmatter that could not be parsed",
    );
    await expect(openTitle(page)).toHaveText("Brief");
    await expect(entry(page, unclosedManifest, "brief.md")).toBeVisible();
  });

  test("shows the error above the brief for a status outside the five", async ({
    page,
  }) => {
    await page.goto(setUrl(bogusStatus));

    await expect(banner(page)).toContainText(
      "manifest.md has status “bogus”, which is not a set status",
    );
    await expect(openTitle(page)).toHaveText("Brief");
    await expect(
      navigation(page).locator("header").getByText("set error in manifest.md"),
    ).toBeVisible();
  });

  test("shows the error alone without a brief, and beside a finding loaded directly", async ({
    page,
  }) => {
    await page.goto(setUrl(bogusWithoutBrief));
    await expect(banner(page)).toBeVisible();
    await expect(openTitle(page)).toHaveCount(0);

    await page.goto(memberUrl(bogusWithoutBrief, PLAN_WEB));
    await expect(banner(page)).toBeVisible();
    await expect(openTitle(page)).toHaveText(`Finding: ${PLAN}`);
  });
});

test.describe("set page unrecognised members", () => {
  writtenForTheseTests(unrecognised);

  const reasons: [string, string][] = [
    [UNPARSEABLE, "frontmatter could not be parsed"],
    [NOT_MEMBER_KIND, "kind “manifest” is not a member kind"],
    [NO_KIND, "no kind declared"],
    [MISPLACED, "a finding belongs in findings/"],
    [MISNAMED, "name not accepted for a finding"],
    [ORPHANED, "no recognised finding at"],
  ];

  test("lists each unrecognised member with its reason", async ({ page }) => {
    await page.goto(setUrl(unrecognised));

    const group = section(page, "Unrecognised documents");
    for (const [path, reason] of reasons) {
      const member = group.locator(
        `a[href="${memberUrl(unrecognised, path)}"]`,
      );
      await expect(member).toContainText(path);
      await expect(member).toContainText(reason);
    }
  });

  test("opens an unrecognised member's body, titled as the plain view titles it", async ({
    page,
  }) => {
    await page.goto(setUrl(unrecognised));
    await entry(page, unrecognised, MISPLACED).click();
    await expect(openTitle(page)).toHaveText("A finding among reports");
    await expect(documentPane(page)).toContainText(
      "Saved in the wrong directory.",
    );
    await expect(documentPane(page)).toContainText("unrecognised");

    await entry(page, unrecognised, UNPARSEABLE).click();
    await expect(openTitle(page)).toHaveText("broken.md");
    await expect(documentPane(page).locator("pre")).toContainText(
      "title: [unclosed",
    );

    await entry(page, unrecognised, NO_KIND).click();
    await expect(openTitle(page)).toHaveText("scratch.md");
    await expect(documentPane(page)).toContainText(
      "Planner ideas, with no frontmatter at all.",
    );
  });
});

test.describe("set page outline and brief states", () => {
  writtenForTheseTests(
    unreadableOutline,
    unrecognisedRoundDocuments,
    withoutRoundDocuments,
  );

  test("shows an unreadable outline and every finding unmatched", async ({
    page,
  }) => {
    await page.goto(setUrl(unreadableOutline));

    await expect(navigation(page)).toContainText(
      "outline.md could not be read, so no finding can be matched to a question",
    );
    expect(
      await linkedPaths(section(page, "Unmatched findings"), unreadableOutline),
    ).toEqual([PLAN_WEB]);
  });

  test("shows an unrecognised outline and brief in their places", async ({
    page,
  }) => {
    await page.goto(setUrl(unrecognisedRoundDocuments));

    const set = section(page, "Set");
    await expect(set).toContainText(
      "outline.md is not read (it names no kind; add 'kind: outline' to its " +
        "frontmatter), so no finding can be matched to a question",
    );
    await expect(set).toContainText(
      "brief.md is not read (it names no kind; add 'kind: brief' to its " +
        "frontmatter), so only web is researched",
    );
    expect(
      await linkedPaths(
        section(page, "Unmatched findings"),
        unrecognisedRoundDocuments,
      ),
    ).toEqual([PLAN_WEB]);
  });

  test("notes a missing outline beside findings and a missing brief", async ({
    page,
  }) => {
    await page.goto(setUrl(withoutRoundDocuments));

    const set = section(page, "Set");
    await expect(set).toContainText("No outline.md");
    await expect(set).toContainText("No brief.md");
  });
});

function round(page: Page, number: number): Locator {
  return documentPane(page).getByRole("region", { name: `Round ${number}` });
}

function outlineItem(round: Locator, question: string): Locator {
  return round.locator("li").filter({ hasText: question });
}

function pairsOf(round: Locator, question: string): Locator {
  return round.getByRole("list", { name: question }).getByRole("listitem");
}

function pair(profile: string, state: string): RegExp {
  return new RegExp(`^${profile}\\s*${state}$`);
}

test.describe("set page outline", () => {
  writtenForTheseTests(outlinePairs, outlineBesideBareBrief);

  test("shows each round's outline items with their own checkbox state", async ({
    page,
  }) => {
    await page.goto(memberUrl(outlinePairs, "outline.md"));

    const first = outlineItem(round(page, 1), PLAN);
    await expect(first).toContainText("ticked");
    await expect(first).not.toContainText("unticked");
    await expect(outlineItem(round(page, 1), FRAMEWORKS)).not.toContainText(
      "unticked",
    );
    await expect(outlineItem(round(page, 2), CONTEXT)).toContainText(
      "unticked",
    );
    await expect(outlineItem(round(page, 3), PLAN)).toContainText("unticked");
    await expect(documentPane(page)).not.toContainText("profiles:");
  });

  test("shows each pair researched, outstanding or skipped", async ({
    page,
  }) => {
    await page.goto(memberUrl(outlinePairs, "outline.md"));

    await expect(pairsOf(round(page, 1), PLAN)).toHaveText([
      pair("web", "researched"),
      pair("openalex", "outstanding"),
      pair("arxiv", "skipped"),
    ]);
    await expect(pairsOf(round(page, 2), CONTEXT)).toHaveText([
      pair("web", "outstanding"),
      pair("arxiv", "researched"),
    ]);
  });

  test("reads every profile-suffix dash alike, and no suffix as web", async ({
    page,
  }) => {
    await page.goto(memberUrl(outlinePairs, "outline.md"));

    await expect(pairsOf(round(page, 1), FRAMEWORKS)).toHaveText([
      pair("web", "outstanding"),
    ]);
    await expect(pairsOf(round(page, 2), CONTEXT)).toHaveText([
      pair("web", "outstanding"),
      pair("arxiv", "researched"),
    ]);
    await expect(pairsOf(round(page, 3), PLAN)).toHaveText([
      pair("web", "researched"),
      pair("arxiv", "skipped"),
    ]);
  });

  test("researches only web for a brief with no source profiles", async ({
    page,
  }) => {
    await page.goto(memberUrl(outlineBesideBareBrief, "outline.md"));

    await expect(pairsOf(round(page, 1), PLAN)).toHaveText([
      pair("web", "outstanding"),
      pair("openalex", "skipped"),
    ]);
  });

  test("links a researched pair to its finding", async ({ page }) => {
    await page.goto(memberUrl(outlinePairs, "outline.md"));

    await round(page, 1)
      .getByRole("list", { name: PLAN })
      .getByRole("link")
      .click();

    await expect(page).toHaveURL(memberUrl(outlinePairs, PLAN_WEB));
    await expect(entry(page, outlinePairs, PLAN_WEB)).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  test("draws a linked pair without an underline", async ({ page }) => {
    await page.goto(memberUrl(outlinePairs, "outline.md"));

    await expect(
      round(page, 1).getByRole("list", { name: PLAN }).getByRole("link"),
    ).toHaveCSS("text-decoration-line", "none");
  });
});

test.describe("set page scrolling", () => {
  writtenForTheseTests(longMember);

  test("scrolls only the document pane, and opens another member at its top", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 600 });
    await page.goto(memberUrl(longMember, LONG_FINDING));
    await expect(documentPane(page)).toContainText("Paragraph 120");
    const navigationPane = page.locator("[data-set-page] > :first-child");
    const navigationTop = await navigationPane.evaluate(
      (element) => element.scrollTop,
    );

    await documentPane(page).hover();
    await page.mouse.wheel(0, 1500);
    await expect
      .poll(() => documentPane(page).evaluate((element) => element.scrollTop))
      .toBeGreaterThan(0);
    expect(await page.locator("main").evaluate((main) => main.scrollTop)).toBe(
      0,
    );
    expect(await navigationPane.evaluate((element) => element.scrollTop)).toBe(
      navigationTop,
    );

    await entry(page, longMember, "brief.md").click();
    await expect(openTitle(page)).toHaveText("Brief");
    expect(
      await documentPane(page).evaluate((element) => element.scrollTop),
    ).toBe(0);
  });
});
