import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import {
  type APIRequestContext,
  expect,
  type Locator,
  type Page,
  test,
} from "@playwright/test";
import { required } from "../../e2e/required-environment";
import { applyTheme, relativeTimeMask } from "../lib/helpers";

const PLANNING = "llm-agent-planning";
const DECOMPOSITION_WEB =
  "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md";
const RECOVERY_WEB =
  "findings/03-how-do-agents-recover-from-failed-steps-web.md";

interface View {
  number: string;
  name: string;
  set: string;
  member: string | null;
  masks?: (page: Page) => Locator[];
  arrange?: (page: Page) => Promise<void>;
}

const VIEWS: View[] = [
  {
    number: "1",
    name: "briefed-set",
    set: "sse-vs-websocket-transports",
    member: null,
  },
  {
    number: "2",
    name: "outlined-set",
    set: "prompt-caching-economics-outlined",
    member: "outline.md",
  },
  {
    number: "3",
    name: "researching-set-mid-round",
    set: "agentic-eval-harnesses",
    member: "outline.md",
  },
  { number: "4a", name: "synthesis-open", set: PLANNING, member: null },
  {
    number: "4b",
    name: "partial-report-open",
    set: PLANNING,
    member: "reports/which-gpus-train-agent-models-fastest.md",
  },
  {
    number: "4c",
    name: "complete-set",
    set: "llm-agent-planning-complete",
    member: null,
  },
  {
    number: "5",
    name: "reopened-set",
    set: "llm-agent-planning-reopened",
    member: null,
  },
  {
    number: "6a",
    name: "finding-with-level-notes",
    set: PLANNING,
    member: DECOMPOSITION_WEB,
    masks: (page) => [sourcesOnwards(page)],
  },
  {
    number: "7",
    name: "unrecognised-and-unmatched",
    set: "llm-agent-planning-unrecognised",
    member: "findings/notes.md",
  },
  {
    number: "8a",
    name: "document-removed",
    set: PLANNING,
    member: RECOVERY_WEB,
    arrange: deleteTheOpenFinding,
  },
  {
    number: "8b",
    name: "member-not-found",
    set: PLANNING,
    member: "findings/07-how-do-agents-share-plans-across-sessions-web.md",
  },
  {
    number: "9",
    name: "set-level-error",
    set: "llm-agent-planning-set-error",
    member: null,
  },
];

const VIEWPORT = { width: 1440, height: 900 };

function viewUrl({ set, member }: View): string {
  const setUrl = `/library/topic-research/${set}`;
  return member === null ? setUrl : `${setUrl}/${member}`;
}

function sourcesOnwards(page: Page): Locator {
  const sources = 'h2:text-is("Sources")';
  return page.getByRole("article").locator(`${sources}, ${sources} ~ *`);
}

function recoveryFindingOnDisk(): string {
  return join(required("E2E_MUTABLE_SET_DIR"), RECOVERY_WEB);
}

async function deleteTheOpenFinding(page: Page): Promise<void> {
  await expect(
    page.getByRole("heading", { level: 1, name: /recover from failed steps/ }),
  ).toBeVisible();
  rmSync(recoveryFindingOnDisk());
  await expect(
    page.getByRole("status", { name: "Document removed" }),
  ).toBeVisible();
  await expect(page.getByText("Document deleted")).toBeVisible();
}

async function lists(
  request: APIRequestContext,
  path: string,
): Promise<boolean> {
  const response = await request.get(`/api/sets/topic-research/${PLANNING}`);
  if (!response.ok()) return false;
  const set = (await response.json()) as {
    members: { setRelativePath: string }[];
  };
  return set.members.some((member) => member.setRelativePath === path);
}

for (const view of VIEWS) {
  for (const theme of ["light", "dark"] as const) {
    test(`view ${view.number} ${view.name} (${theme})`, async ({
      page,
      request,
    }) => {
      const restorable =
        view.arrange === undefined
          ? null
          : readFileSync(recoveryFindingOnDisk());
      try {
        await page.setViewportSize(VIEWPORT);
        await page.goto(viewUrl(view));
        await applyTheme(page, theme);
        await expect(page.getByText("Loading…")).toHaveCount(0);
        await view.arrange?.(page);
        await page.evaluate(() => document.fonts.ready.then(() => undefined));
        await expect(page).toHaveScreenshot(
          `${view.number}-${view.name}-${theme}.png`,
          {
            maxDiffPixelRatio: 0.05,
            animations: "disabled",
            mask: [relativeTimeMask(page), ...(view.masks?.(page) ?? [])],
          },
        );
      } finally {
        if (restorable !== null) {
          writeFileSync(recoveryFindingOnDisk(), restorable);
          await expect
            .poll(() => lists(request, RECOVERY_WEB), { timeout: 15_000 })
            .toBe(true);
        }
      }
    });
  }
}
