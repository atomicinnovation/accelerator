import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import type { PageMark, PageTieredSource } from "../../../api/types";
import { renderInSet } from "../../../test/set-page";
import { SourcesBlock } from "./SourcesBlock";
import type { KnownSourceEntry, KnownSourcesBlock } from "./tolerance";

const UNSAFE_MARKUP = "<img src=x onerror=alert(1)>";
const UNSAFE_LINK = "[x](javascript:alert(1))";

function mark(text: string, overrides: Partial<PageMark> = {}): PageMark {
  return {
    tone: "quiet",
    pip: null,
    text,
    detail: null,
    href: null,
    ...overrides,
  };
}

const TIER_1 = mark("tier-1", {
  tone: "accent",
  pip: "filled",
  detail: "authoritative primary",
});

function tiered(overrides: Partial<PageTieredSource> = {}): PageTieredSource {
  return {
    kind: "tiered",
    base: TIER_1,
    retracted: null,
    withdrawn: null,
    also: [],
    ...overrides,
  };
}

function entry(overrides: Partial<KnownSourceEntry> = {}): KnownSourceEntry {
  return {
    title: "Planning survey",
    url: "https://a.example/survey",
    tier: tiered(),
    venue: "a.example",
    metadata: [],
    ...overrides,
  };
}

function block(overrides: Partial<KnownSourcesBlock> = {}): KnownSourcesBlock {
  return {
    kind: "sources",
    heading: "Sources",
    entries: [entry()],
    emptyState: null,
    unread: null,
    linkOpensInNewTab: "opens in a new tab",
    ...overrides,
  };
}

function renderBlock(sources: KnownSourcesBlock = block()) {
  return renderInSet(<SourcesBlock block={sources} />);
}

async function renderedEntries(sources: KnownSourcesBlock) {
  renderBlock(sources);
  const region = await screen.findByRole("region", { name: "Sources" });
  return within(region).getAllByRole("listitem");
}

async function onlyEntry(only: KnownSourceEntry) {
  const [rendered] = await renderedEntries(block({ entries: [only] }));
  if (rendered === undefined) throw new Error("no entry rendered");
  return rendered;
}

describe("SourcesBlock", () => {
  it("names its section by the served heading", async () => {
    renderBlock(block({ heading: "Cited" }));

    const region = await screen.findByRole("region", { name: "Cited" });

    expect(
      within(region).getByRole("heading", { level: 2, name: "Cited" }),
    ).toBeInTheDocument();
  });

  it("lists each entry in order, a source listed twice included", async () => {
    const entries = await renderedEntries(
      block({
        entries: [
          entry({ title: "First" }),
          entry({ title: "Second" }),
          entry({ title: "First" }),
        ],
      }),
    );

    expect(entries.map((item) => item.textContent)).toEqual([
      expect.stringMatching(/^First/),
      expect.stringMatching(/^Second/),
      expect.stringMatching(/^First/),
    ]);
  });

  describe("a source's title", () => {
    it("links to its web address in a new tab", async () => {
      const rendered = await onlyEntry(entry());

      const link = within(rendered).getByRole("link", {
        name: "Planning survey opens in a new tab",
      });

      expect(link).toHaveAttribute("href", "https://a.example/survey");
      expect(link).toHaveAttribute("target", "_blank");
      expect(link).toHaveAttribute("rel", "noopener noreferrer");
    });

    it("tells a reader in the served words that it opens a new tab", async () => {
      const [rendered] = await renderedEntries(
        block({ linkOpensInNewTab: "in another tab" }),
      );
      if (rendered === undefined) throw new Error("no entry rendered");

      const link = within(rendered).getByRole("link");

      expect(link).toHaveAccessibleName("Planning survey in another tab");
      expect(within(link).getByText("in another tab")).toHaveClass("srOnly");
    });

    it("is text without a web address", async () => {
      const rendered = await onlyEntry(entry({ url: null }));

      expect(within(rendered).getByText("Planning survey")).toBeVisible();
      expect(within(rendered).queryByRole("link")).toBeNull();
    });

    it("is text for an address that is not a web address", async () => {
      const rendered = await onlyEntry(entry({ url: "javascript:alert(1)" }));

      expect(within(rendered).getByText("Planning survey")).toBeVisible();
      expect(rendered.querySelector("a")).toBeNull();
    });

    it("links to a web address whatever the case of its scheme", async () => {
      const rendered = await onlyEntry(entry({ url: "HTTP://A.EXAMPLE" }));

      expect(within(rendered).getByRole("link")).toHaveAttribute(
        "href",
        "HTTP://A.EXAMPLE",
      );
    });
  });

  it.each([
    UNSAFE_MARKUP,
    UNSAFE_LINK,
  ])("shows %j as written wherever a source holds it", async (written) => {
    const rendered = await onlyEntry(
      entry({
        title: written,
        url: null,
        venue: written,
        metadata: [{ key: "note", value: written }],
        tier: { kind: "rejected", label: "unrecognised tier", text: written },
      }),
    );

    expect(
      within(rendered).getAllByText(written, { exact: true }),
    ).toHaveLength(4);
    expect(rendered.querySelector("img")).toBeNull();
    expect(rendered.querySelector("a")).toBeNull();
  });

  describe("a tiered source", () => {
    const RETRACTED = mark("retracted", { tone: "red" });
    const WITHDRAWN = mark("withdrawn", { tone: "red" });
    const ALSO = [mark("also tier-2"), mark("also tier-1")];

    it("shows its tier, states and also tiers as separate labels in order", async () => {
      const rendered = await onlyEntry(
        entry({
          tier: tiered({
            retracted: RETRACTED,
            withdrawn: WITHDRAWN,
            also: ALSO,
          }),
        }),
      );

      const marks = [...rendered.querySelectorAll("[data-look]")];

      expect(marks.map((drawn) => drawn.textContent)).toEqual([
        "tier-1",
        "retracted",
        "withdrawn",
        "also tier-2",
        "also tier-1",
      ]);
      for (const drawn of marks) {
        expect(drawn.textContent).not.toMatch(/[(;)]/);
      }
    });

    it("draws its marks as tags", async () => {
      const rendered = await onlyEntry(
        entry({ tier: tiered({ retracted: RETRACTED }) }),
      );

      for (const drawn of rendered.querySelectorAll("[data-look]")) {
        expect(drawn).toHaveAttribute("data-shape", "tag");
      }
    });

    it("gives its tier's meaning as a tooltip a keyboard reaches, in reading order", async () => {
      const rendered = await onlyEntry(entry({ url: null }));
      const user = userEvent.setup();

      const tier = within(rendered).getByText("tier-1").closest("[data-look]");
      await user.tab();

      expect(tier).toHaveTextContent(/^tier-1$/);
      expect(tier?.nextElementSibling).toBe(
        within(rendered).getByRole("tooltip"),
      );
      expect(document.activeElement).toHaveAccessibleDescription(
        "authoritative primary",
      );
    });

    it("shows no state the source does not carry", async () => {
      const rendered = await onlyEntry(entry());

      expect(rendered.querySelectorAll("[data-look]")).toHaveLength(1);
    });
  });

  it("shows a tier that could not be read under its label, as written", async () => {
    const rendered = await onlyEntry(
      entry({
        tier: { kind: "rejected", label: "unrecognised tier", text: "tier-4" },
      }),
    );

    const label = within(rendered).getByText("unrecognised tier");

    expect(label.parentElement).toHaveTextContent(/^unrecognised tiertier-4$/);
    expect(rendered.querySelector("[data-look]")).toBeNull();
  });

  describe("a source's venue", () => {
    it("is shown on its own", async () => {
      const rendered = await onlyEntry(entry({ venue: "Example Blog" }));

      expect(within(rendered).getByText("Example Blog")).toHaveTextContent(
        /^Example Blog$/,
      );
    });

    it("is not shown when there is none", async () => {
      const rendered = await onlyEntry(entry({ venue: null }));

      expect(rendered.textContent).toBe(
        "Planning survey opens in a new tabtier-1authoritative primary",
      );
    });
  });

  describe("a source's metadata", () => {
    it("is described key by key, in written order", async () => {
      const rendered = await onlyEntry(
        entry({
          metadata: [
            { key: "doi", value: "10.1/x" },
            { key: "accessed", value: "2026-12-01" },
          ],
        }),
      );

      const described = rendered.querySelector("dl");

      expect(
        [...(described?.querySelectorAll("dt, dd") ?? [])].map(
          (part) => part.textContent,
        ),
      ).toEqual(["doi", "10.1/x", "accessed", "2026-12-01"]);
    });

    it("is not described when there is none", async () => {
      const rendered = await onlyEntry(entry({ metadata: [] }));

      expect(rendered.querySelector("dl")).toBeNull();
    });
  });

  describe("the empty state", () => {
    it("is shown when served", async () => {
      renderBlock(block({ entries: [], emptyState: "No sources found." }));

      expect(await screen.findByText("No sources found.")).toBeVisible();
    });

    it("is not shown when not served", async () => {
      renderBlock(block({ entries: [] }));

      const region = await screen.findByRole("region", { name: "Sources" });

      expect(region.querySelector("p")).toBeNull();
    });
  });

  describe("the unread lines", () => {
    const UNREAD = {
      summary: "2 lines in this section could not be read",
      lines: ["### Notes", "  - doi: 10.1/x"],
    };

    it("are collapsed under the served summary", async () => {
      renderBlock(block({ unread: UNREAD }));

      const summary = await screen.findByText(UNREAD.summary);
      const notice = summary.closest("details");

      expect(notice).not.toHaveAttribute("open");
      expect(screen.getByText("### Notes")).not.toBeVisible();
    });

    it("show each line exactly as written once opened", async () => {
      const { container } = renderBlock(block({ unread: UNREAD }));

      await userEvent.click(await screen.findByText(UNREAD.summary));

      const lines = container.querySelector("details pre");

      expect(lines).toBeVisible();
      expect(lines?.textContent).toBe("### Notes\n  - doi: 10.1/x\n");
      expect(container.querySelector("details h3")).toBeNull();
      expect(container.querySelector("details ul")).toBeNull();
    });

    it("are not offered when none were served", async () => {
      const { container } = renderBlock(block());

      await screen.findByRole("region", { name: "Sources" });

      expect(container.querySelector("details")).toBeNull();
    });
  });

  it("orders its parts heading, entries, empty state, unread lines", async () => {
    renderBlock(
      block({
        emptyState: "No sources found.",
        unread: {
          summary: "1 line in this section could not be read",
          lines: ["x"],
        },
      }),
    );

    const region = await screen.findByRole("region", { name: "Sources" });

    expect(
      [...region.children].map((part) => part.tagName.toLowerCase()),
    ).toEqual(["h2", "ul", "p", "details"]);
  });
});
