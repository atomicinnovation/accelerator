import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type {
  PageChecklistBlock,
  PageChecklistItem,
  PageMark,
} from "../../../api/types";
import { memberHref, renderInSet } from "../../../test/set-page";
import { ChecklistBlock } from "./ChecklistBlock";

const RESEARCHED: PageMark = {
  tone: "accent",
  pip: "filled",
  text: "web",
  detail: "researched",
  href: "findings/01-plan-web.md",
};

const OUTSTANDING: PageMark = {
  tone: "neutral",
  pip: "hollow",
  text: "openalex",
  detail: "outstanding",
  href: null,
};

function item(overrides: Partial<PageChecklistItem>): PageChecklistItem {
  return {
    checked: false,
    tag: null,
    text: [{ kind: "plain", text: "How do agents plan?" }],
    meta: [],
    chips: [],
    ...overrides,
  };
}

const BLOCK: PageChecklistBlock = {
  kind: "checklist",
  summary: [{ kind: "plain", text: "2 rounds · 2 outline items" }],
  groups: [
    {
      heading: "Round 1",
      items: [
        item({
          checked: true,
          tag: "Q1",
          meta: [[{ kind: "plain", text: "also asked in round 2" }]],
          chips: [RESEARCHED, OUTSTANDING],
        }),
      ],
    },
    {
      heading: "Round 2",
      items: [
        item({
          tag: "Q2",
          text: [{ kind: "plain", text: "What limits context?" }],
        }),
      ],
    },
  ],
};

function renderBlock(block: PageChecklistBlock = BLOCK) {
  return renderInSet(<ChecklistBlock block={block} />);
}

describe("ChecklistBlock", () => {
  it("shows the summary, each group's heading, tags and meta", async () => {
    renderBlock();

    expect(
      await screen.findByText("2 rounds · 2 outline items"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "Round 1" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "Round 2" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Q1")).toBeInTheDocument();
    expect(screen.getByText("also asked in round 2")).toBeInTheDocument();
  });

  it("names each group's region by its heading", async () => {
    renderBlock();

    const round = await screen.findByRole("region", { name: "Round 2" });

    expect(within(round).getByText("What limits context?")).toBeInTheDocument();
  });

  it("words each item as ticked or unticked", async () => {
    renderBlock();

    const round1 = await screen.findByRole("region", { name: "Round 1" });
    const round2 = screen.getByRole("region", { name: "Round 2" });

    expect(within(round1).getByText("ticked", { exact: true })).toBeVisible();
    expect(within(round2).getByText("unticked", { exact: true })).toBeVisible();
  });

  it("hides the tick box from assistive tech, drawing a check only when ticked", async () => {
    const { container } = renderBlock();
    await screen.findByText("Q1");

    const boxes = [...container.querySelectorAll("[data-tick-box]")];

    expect(boxes).toHaveLength(2);
    for (const box of boxes) expect(box).toHaveAttribute("aria-hidden", "true");
    expect(boxes[0]?.querySelector("svg")).not.toBeNull();
    expect(boxes[1]?.querySelector("svg")).toBeNull();
  });

  it("lists an item's chips under the item's text", async () => {
    renderBlock();

    const chips = await screen.findByRole("list", {
      name: "How do agents plan?",
    });

    expect(within(chips).getAllByRole("listitem")).toHaveLength(2);
    expect(within(chips).getByText("researched")).toBeInTheDocument();
    expect(within(chips).getByText("outstanding")).toBeInTheDocument();
  });

  it("draws its chips as tags, not as status pills", async () => {
    renderBlock();

    const chips = await screen.findByRole("list", {
      name: "How do agents plan?",
    });

    for (const text of ["researched", "outstanding"]) {
      expect(
        within(chips).getByText(text).closest("[data-look]"),
      ).toHaveAttribute("data-shape", "tag");
    }
  });

  it("links a chip with an href to its member", async () => {
    renderBlock();

    const chips = await screen.findByRole("list", {
      name: "How do agents plan?",
    });

    expect(within(chips).getByRole("link")).toHaveAttribute(
      "href",
      memberHref("findings/01-plan-web.md"),
    );
  });

  it("shows a group with no heading without a region heading", async () => {
    renderBlock({
      kind: "checklist",
      summary: null,
      groups: [{ heading: null, items: [item({})] }],
    });

    expect(await screen.findByText("How do agents plan?")).toBeInTheDocument();
    expect(screen.queryByRole("heading")).toBeNull();
  });
});
