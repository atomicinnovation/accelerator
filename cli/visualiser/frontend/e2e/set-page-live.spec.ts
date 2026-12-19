import type { Locator, Page } from "@playwright/test";
import { expect, test } from "./fixtures.js";
import {
  deleteIndexedSetFile,
  removeTopicSet,
  TopicSetBuilder,
  type TopicSetOnDisk,
  topicSet,
  writeIndexedSetFile,
  writeTopicSet,
} from "./topic-sets.js";

const PLAN = "How do agents plan?";
const PLAN_WEB = "findings/01-how-do-agents-plan-web.md";
const PLAN_ARXIV = "findings/01-how-do-agents-plan-arxiv.md";
const PLAN_REPORT = "reports/how-do-agents-plan.md";

function researching(name: string): TopicSetBuilder {
  return topicSet(name)
    .manifest({ status: "researching", primary: "synthesis.md", roundCount: 1 })
    .brief({ sourceProfiles: ["web", "arxiv"] })
    .outline([[{ question: PLAN, profiles: ["web", "arxiv"] }]])
    .finding({ question: PLAN, profile: "web", round: 1 })
    .synthesis({ roundsCovered: 1 });
}

function builtFile(
  set: TopicSetOnDisk,
  path: string,
  add: (builder: TopicSetBuilder) => TopicSetBuilder,
): string {
  const text = add(new TopicSetBuilder(set.id)).build().files[path];
  if (typeof text !== "string") throw new Error(`no ${path} built`);
  return text;
}

function editedManifest(
  set: TopicSetOnDisk,
  edits: [from: string, to: string][],
): string {
  return edits.reduce(
    (text, [from, to]) => text.replace(from, to),
    String(set.files["manifest.md"]),
  );
}

async function withTopicSet(
  page: Page,
  set: TopicSetOnDisk,
  run: () => Promise<void>,
): Promise<void> {
  await writeTopicSet(page.request, set);
  try {
    await run();
  } finally {
    await removeTopicSet(set);
  }
}

async function openLive(page: Page, url: string): Promise<void> {
  await page.goto(url);
  await expect(
    page.getByRole("img", { name: "SSE connection: open" }),
  ).toBeVisible();
}

async function withoutNativeScrollAnchoring(page: Page): Promise<void> {
  await page.addStyleTag({
    content: "[data-document-pane] { overflow-anchor: none; }",
  });
}

function setUrl(set: TopicSetOnDisk): string {
  return `/library/topic-research/${set.id}`;
}

function memberUrl(set: TopicSetOnDisk, path: string): string {
  return `${setUrl(set)}/${path}`;
}

function projectPath(set: TopicSetOnDisk, path: string): string {
  return `meta/research/topics/${set.id}/${path}`;
}

function navigation(page: Page): Locator {
  return page.getByRole("navigation", { name: "Set navigation" });
}

function entry(page: Page, set: TopicSetOnDisk, path: string): Locator {
  return navigation(page).locator(`a[href="${memberUrl(set, path)}"]`);
}

function documentPane(page: Page): Locator {
  return page.locator("[data-document-pane]");
}

function openTitle(page: Page): Locator {
  return documentPane(page).getByRole("heading", { level: 1 });
}

function outlineItem(page: Page, question: string): Locator {
  return documentPane(page)
    .getByRole("region", { name: "Round 1" })
    .locator("li")
    .filter({ hasText: question })
    .first();
}

function pairsOf(page: Page, question: string): Locator {
  return documentPane(page)
    .getByRole("list", { name: question })
    .getByRole("listitem");
}

function pair(profile: string, state: string): RegExp {
  return new RegExp(`^${profile}\\s*${state}$`);
}

function toasts(page: Page): Locator {
  return page.getByTestId("toaster-viewport");
}

async function expectRemoved(
  page: Page,
  set: TopicSetOnDisk,
  path: string,
  url: string,
): Promise<void> {
  const removed = page.getByRole("status", { name: "Document removed" });
  await expect(removed).toContainText(
    `${projectPath(set, path)} was deleted from disk while you were reading it.`,
  );
  await expect(page).toHaveURL(new RegExp(`${url}$`));
  await expect(entry(page, set, path)).toHaveCount(0);
  await expect(toasts(page)).toContainText("Document deleted");
  await expect(toasts(page)).toContainText(projectPath(set, path));
  await removed.getByRole("link", { name: /^‹ Back to / }).click();
  await expect(openTitle(page)).toHaveText(
    path === "synthesis.md" ? "Brief" : "Synthesis",
  );
}

test.describe("set page live change", () => {
  test("follows a new finding, a status change and a round rise without a reload", async ({
    page,
  }) => {
    const set = researching("live-derived").build();
    await withTopicSet(page, set, async () => {
      await openLive(page, setUrl(set));
      await expect(openTitle(page)).toHaveText("Synthesis");
      const header = navigation(page).locator("header");
      await expect(header).toContainText("1 finding");

      await writeIndexedSetFile(
        page.request,
        set,
        PLAN_ARXIV,
        builtFile(set, PLAN_ARXIV, (builder) =>
          builder.finding({ question: PLAN, profile: "arxiv", round: 1 }),
        ),
      );
      await expect(entry(page, set, PLAN_ARXIV)).toHaveCount(1);
      await expect(header).toContainText("2 findings");

      const synthesised: [string, string] = [
        'status: "researching"',
        'status: "synthesised"',
      ];
      await writeIndexedSetFile(
        page.request,
        set,
        "manifest.md",
        editedManifest(set, [synthesised]),
      );
      await expect(
        header.getByText("Synthesised", { exact: true }),
      ).toBeVisible();
      await expect(entry(page, set, "synthesis.md")).not.toContainText("stale");

      await writeIndexedSetFile(
        page.request,
        set,
        "manifest.md",
        editedManifest(set, [
          synthesised,
          ["round_count: 1", "round_count: 2"],
        ]),
      );
      await expect(entry(page, set, "synthesis.md")).toContainText("stale");
      await expect(openTitle(page)).toHaveText("Synthesis");
    });
  });

  test("turns a pair researched and ticks an item on the open outline without a reload", async ({
    page,
  }) => {
    const set = researching("live-outline").build();
    await withTopicSet(page, set, async () => {
      await openLive(page, memberUrl(set, "outline.md"));
      await expect(pairsOf(page, PLAN)).toHaveText([
        pair("web", "researched"),
        pair("arxiv", "outstanding"),
      ]);
      await expect(outlineItem(page, PLAN)).toContainText("unticked");

      await writeIndexedSetFile(
        page.request,
        set,
        PLAN_ARXIV,
        builtFile(set, PLAN_ARXIV, (builder) =>
          builder.finding({ question: PLAN, profile: "arxiv", round: 1 }),
        ),
      );
      await expect(pairsOf(page, PLAN)).toHaveText([
        pair("web", "researched"),
        pair("arxiv", "researched"),
      ]);

      await writeIndexedSetFile(
        page.request,
        set,
        "outline.md",
        builtFile(set, "outline.md", (builder) =>
          builder.outline([
            [{ question: PLAN, profiles: ["web", "arxiv"], ticked: true }],
          ]),
        ),
      );
      await expect(
        outlineItem(page, PLAN).locator("[data-tick-box]"),
      ).toHaveAttribute("data-checked");
      await expect(outlineItem(page, PLAN)).not.toContainText("unticked");
    });
  });

  test("follows added and removed members not being read, toasting only the member being read", async ({
    page,
  }) => {
    const set = researching("live-navigation").build();
    await withTopicSet(page, set, async () => {
      await openLive(page, memberUrl(set, "brief.md"));
      await expect(openTitle(page)).toHaveText("Brief");

      await writeIndexedSetFile(
        page.request,
        set,
        PLAN_REPORT,
        builtFile(set, PLAN_REPORT, (builder) =>
          builder.report({
            question: PLAN,
            coverage: "answered",
            roundsCovered: 1,
          }),
        ),
      );
      await expect(entry(page, set, PLAN_REPORT)).toHaveCount(1);

      await deleteIndexedSetFile(page.request, set, "outline.md");
      await expect(entry(page, set, "outline.md")).toHaveCount(0);
      await expect(openTitle(page)).toHaveText("Brief");

      await writeIndexedSetFile(
        page.request,
        set,
        "brief.md",
        `${set.files["brief.md"]}\nAn edit.\n`,
      );
      await expect(toasts(page)).toContainText(projectPath(set, "brief.md"));
      await expect(toasts(page)).not.toContainText("Document deleted");
      await expect(toasts(page)).not.toContainText(PLAN_REPORT);
    });
  });

  test("updates the open member in place, toasts its path and keeps the heading being read in view", async ({
    page,
  }) => {
    const paragraphs = (from: number, count: number) =>
      Array.from(
        { length: count },
        (_, at) => `Paragraph ${from + at} of a long finding.\n`,
      ).join("\n");
    const body = (lead: string) =>
      `${lead}## Question\n\n${PLAN}\n\n${paragraphs(1, 40)}\n## Where the reader is\n\n${paragraphs(41, 40)}`;
    const set = researching("live-edit")
      .finding({ question: PLAN, profile: "web", round: 1, body: body("") })
      .build();
    const edited = (set.files[PLAN_WEB] ?? "")
      .toString()
      .replace(
        "## Question",
        `${"An inserted paragraph that pushes the rest of the finding down. ".repeat(40)}\n\n## Question`,
      );
    await withTopicSet(page, set, async () => {
      await page.setViewportSize({ width: 1280, height: 600 });
      await openLive(page, memberUrl(set, PLAN_WEB));
      await withoutNativeScrollAnchoring(page);
      const reading = documentPane(page).getByRole("heading", {
        level: 2,
        name: "Where the reader is",
      });
      await reading.scrollIntoViewIfNeeded();
      await documentPane(page).evaluate((pane) => {
        const heading = Array.from(pane.querySelectorAll("h2")).find(
          (candidate) => candidate.textContent === "Where the reader is",
        );
        if (heading === undefined) throw new Error("no heading to read");
        pane.scrollTop +=
          heading.getBoundingClientRect().top -
          pane.getBoundingClientRect().top -
          pane.clientHeight * 0.6;
      });

      await writeIndexedSetFile(page.request, set, PLAN_WEB, edited);

      await expect(documentPane(page)).toContainText(
        "An inserted paragraph that pushes",
      );
      await expect(toasts(page)).toContainText("External edit detected");
      await expect(toasts(page)).toContainText(projectPath(set, PLAN_WEB));
      await expect(reading).toBeInViewport();
      const paneBox = await documentPane(page).boundingBox();
      const headingBox = await reading.boundingBox();
      expect(paneBox).not.toBeNull();
      expect(headingBox).not.toBeNull();
      if (paneBox && headingBox) {
        expect(headingBox.y).toBeGreaterThanOrEqual(paneBox.y);
        expect(headingBox.y + headingBox.height).toBeLessThanOrEqual(
          paneBox.y + paneBox.height,
        );
      }
    });
  });

  test("shows the removed state when the open member is deleted at its URL", async ({
    page,
  }) => {
    const set = researching("live-removed-member").build();
    await withTopicSet(page, set, async () => {
      await openLive(page, memberUrl(set, "brief.md"));
      await expect(openTitle(page)).toHaveText("Brief");

      await deleteIndexedSetFile(page.request, set, "brief.md");

      await expectRemoved(page, set, "brief.md", memberUrl(set, "brief.md"));
    });
  });

  test("shows the removed state when the default member is deleted while open on the set URL", async ({
    page,
  }) => {
    const set = researching("live-removed-default").build();
    await withTopicSet(page, set, async () => {
      await openLive(page, setUrl(set));
      await expect(openTitle(page)).toHaveText("Synthesis");

      await deleteIndexedSetFile(page.request, set, "synthesis.md");

      await expectRemoved(page, set, "synthesis.md", setUrl(set));
    });
  });
});
