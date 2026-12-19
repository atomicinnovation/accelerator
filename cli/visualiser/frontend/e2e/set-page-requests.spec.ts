import type {
  APIRequestContext,
  Browser,
  Locator,
  Page,
} from "@playwright/test";
import { expect, test } from "./fixtures.js";
import {
  type LevelNote,
  removeTopicSet,
  type TopicSetBuilder,
  type TopicSetOnDisk,
  topicSet,
  writeTopicSet,
} from "./topic-sets.js";

const FINDINGS = 60;
const LEVEL_NOTES_PER_FINDING = 10;
const REPORTS = 10;
const QUIET_FEED = 1_000;
const IDLE_NETWORK = 500;
const REFETCH_ALLOWANCE = 2;

const FIRST_FINDING = "findings/01-what-does-question-1-ask-web.md";
const FIRST_LEVEL_NOTE = "findings/01-what-does-question-1-ask-web.levels/1.md";

function questionOf(number: number): string {
  return `What does question ${number} ask?`;
}

function levelNotesOf(question: string): LevelNote[] {
  const followUps = Array.from(
    { length: LEVEL_NOTES_PER_FINDING - 1 },
    (_, at) => `${question} Follow-up ${at + 1}`,
  );
  return [
    { lineage: "1", question, followUps },
    ...followUps.map((followUp, at) => ({
      lineage: `2-${at + 1}`,
      question: followUp,
    })),
  ];
}

function briefed(name: string): TopicSetBuilder {
  return topicSet(name)
    .manifest({ status: "researching", primary: "brief.md", roundCount: 1 })
    .brief({ sourceProfiles: ["web"] });
}

function large(): TopicSetOnDisk {
  const builder = briefed("requests-large");
  for (let number = 1; number <= FINDINGS; number += 1) {
    const question = questionOf(number);
    builder.finding({
      question,
      profile: "web",
      round: 1,
      levels: levelNotesOf(question),
    });
  }
  for (let number = 1; number <= REPORTS; number += 1) {
    builder.report({
      question: questionOf(number),
      coverage: "full",
      roundsCovered: 1,
    });
  }
  return builder.build();
}

function minimal(): TopicSetOnDisk {
  const question = questionOf(1);
  return briefed("requests-minimal")
    .finding({
      question,
      profile: "web",
      round: 1,
      levels: [{ lineage: "1", question }],
    })
    .build();
}

function setUrl(set: TopicSetOnDisk): string {
  return `/library/topic-research/${set.id}`;
}

function navigation(page: Page): Locator {
  return page.getByRole("navigation", { name: "Set navigation" });
}

function entry(page: Page, set: TopicSetOnDisk, path: string): Locator {
  return navigation(page).locator(`a[href="${setUrl(set)}/${path}"]`);
}

function openTitle(page: Page): Locator {
  return page.locator("[data-document-pane]").getByRole("heading", {
    level: 1,
  });
}

function isServedData(url: string): boolean {
  const { pathname } = new URL(url);
  return pathname.startsWith("/api/") && pathname !== "/api/events";
}

function isLevelNoteBody(url: string): boolean {
  const pathname = decodeURIComponent(new URL(url).pathname);
  return pathname.startsWith("/api/docs/") && pathname.includes(".levels/");
}

class ServedDataRequests {
  readonly urls: string[] = [];
  private readonly inFlight = new Set<object>();
  private lastSettled = Date.now();

  constructor(page: Page) {
    page.on("request", (request) => {
      if (!isServedData(request.url())) return;
      this.urls.push(request.url());
      this.inFlight.add(request);
    });
    const settle = (request: object) => {
      if (this.inFlight.delete(request)) this.lastSettled = Date.now();
    };
    page.on("requestfinished", settle);
    page.on("requestfailed", settle);
  }

  async idle(): Promise<void> {
    await expect
      .poll(
        () =>
          this.inFlight.size === 0 &&
          Date.now() - this.lastSettled >= IDLE_NETWORK,
      )
      .toBe(true);
  }

  resourcesOf(set: TopicSetOnDisk): string[] {
    return [...this.timesRequested(set).keys()].sort();
  }

  timesRequested(set: TopicSetOnDisk): Map<string, number> {
    const times = new Map<string, number>();
    for (const url of this.urls) {
      const { pathname, search } = new URL(url);
      const resource = decodeURIComponent(pathname + search).replaceAll(
        set.id,
        "{set}",
      );
      times.set(resource, (times.get(resource) ?? 0) + 1);
    }
    return times;
  }

  levelNoteBodies(): string[] {
    return this.urls
      .filter(isLevelNoteBody)
      .map((url) => decodeURIComponent(new URL(url).pathname));
  }
}

async function latestActivity(request: APIRequestContext): Promise<string> {
  const response = await request.get("/api/activity?limit=1");
  return JSON.stringify(await response.json());
}

async function activityFeedQuiet(request: APIRequestContext): Promise<void> {
  let seen = await latestActivity(request);
  let quietSince = Date.now();
  await expect
    .poll(
      async () => {
        const latest = await latestActivity(request);
        if (latest !== seen) {
          seen = latest;
          quietSince = Date.now();
        }
        return Date.now() - quietSince >= QUIET_FEED;
      },
      { timeout: 30_000 },
    )
    .toBe(true);
}

async function openSet(
  page: Page,
  set: TopicSetOnDisk,
): Promise<ServedDataRequests> {
  await activityFeedQuiet(page.request);
  const requests = new ServedDataRequests(page);
  await page.goto(setUrl(set));
  await expect(openTitle(page)).toHaveText("Brief");
  await requests.idle();
  return requests;
}

async function withOpenSet<T>(
  browser: Browser,
  set: TopicSetOnDisk,
  run: (requests: ServedDataRequests) => Promise<T>,
): Promise<T> {
  const page = await browser.newPage();
  try {
    return await run(await openSet(page, set));
  } finally {
    await page.close();
  }
}

function resourcesOnlyOneRequested(
  large: ServedDataRequests,
  minimal: ServedDataRequests,
): string[] {
  const ofLarge = large.resourcesOf(largeSet);
  const ofMinimal = minimal.resourcesOf(minimalSet);
  return [
    ...ofLarge.filter((resource) => !ofMinimal.includes(resource)),
    ...ofMinimal.filter((resource) => !ofLarge.includes(resource)),
  ];
}

function resourcesRequestedBeyondRefetches(
  large: ServedDataRequests,
  minimal: ServedDataRequests,
): string[] {
  const ofMinimal = minimal.timesRequested(minimalSet);
  return [...large.timesRequested(largeSet)]
    .filter(
      ([resource, times]) =>
        times > (ofMinimal.get(resource) ?? 0) + REFETCH_ALLOWANCE,
    )
    .map(([resource]) => resource);
}

const largeSet = large();
const minimalSet = minimal();

test.describe("set page requests", () => {
  test.beforeAll(async ({ playwright }) => {
    test.setTimeout(120_000);
    const request = await playwright.request.newContext({
      baseURL: process.env.BASE_URL,
    });
    try {
      await writeTopicSet(request, largeSet);
      await writeTopicSet(request, minimalSet);
    } finally {
      await request.dispose();
    }
  });

  test.afterAll(async () => {
    await removeTopicSet(largeSet);
    await removeTopicSet(minimalSet);
  });

  test("a set of hundreds of members opens with the requests of a set of two", async ({
    browser,
  }) => {
    test.setTimeout(90_000);

    await withOpenSet(browser, minimalSet, (minimal) =>
      withOpenSet(browser, largeSet, async (large) => {
        await expect
          .poll(() => resourcesOnlyOneRequested(large, minimal))
          .toEqual([]);
        await Promise.all([large.idle(), minimal.idle()]);

        expect(resourcesOnlyOneRequested(large, minimal)).toEqual([]);
        expect(resourcesRequestedBeyondRefetches(large, minimal)).toEqual([]);
        expect(large.levelNoteBodies()).toEqual([]);
      }),
    );
  });

  test("opening a level note requests that note's body alone", async ({
    page,
  }) => {
    const requests = await openSet(page, largeSet);

    await entry(page, largeSet, FIRST_FINDING).click();
    await entry(page, largeSet, FIRST_LEVEL_NOTE).click();
    await expect(openTitle(page)).toHaveText(questionOf(1));

    await expect
      .poll(() => requests.levelNoteBodies())
      .toEqual([
        `/api/docs/meta/research/topics/${largeSet.id}/${FIRST_LEVEL_NOTE}`,
      ]);
  });
});
