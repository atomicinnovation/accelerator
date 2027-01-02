import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PageEntry } from "../../../api/types";
import { memberHref, renderInSet } from "../../../test/set-page";
import { NavigationEntry } from "./NavigationEntry";
import { isOpenWithin } from "./navigation-entry";

function entry(overrides: Partial<PageEntry>): PageEntry {
  return {
    href: null,
    label: null,
    path: null,
    tag: null,
    tokens: [],
    marks: [],
    notes: [],
    details: null,
    reveal: "always",
    children: [],
    ...overrides,
  };
}

const levelNote = entry({
  href: "findings/01-web.levels/1.md",
  label: [{ kind: "plain", text: "What is a plan?" }],
  tag: "1",
});

const finding = entry({
  href: "findings/01-web.md",
  label: [{ kind: "plain", text: "How do agents plan?" }],
  reveal: "while-open",
  children: [levelNote],
});

function renderEntry(shown: PageEntry, openPath: string | null = null) {
  return renderInSet(
    <ul>
      <NavigationEntry entry={shown} openPath={openPath} />
    </ul>,
  );
}

describe("isOpenWithin", () => {
  it("holds for the open entry", () => {
    expect(isOpenWithin(finding, "findings/01-web.md")).toBe(true);
  });

  it("holds for an entry whose descendant is open", () => {
    expect(isOpenWithin(finding, "findings/01-web.levels/1.md")).toBe(true);
  });

  it("does not hold for another open member", () => {
    expect(isOpenWithin(finding, "brief.md")).toBe(false);
  });

  it("does not hold with nothing open", () => {
    expect(isOpenWithin(finding, null)).toBe(false);
  });
});

describe("NavigationEntry", () => {
  it("links a link entry to its member, with its label, path, tag and tokens", async () => {
    renderEntry(
      entry({
        href: "manifest.md",
        label: [{ kind: "plain", text: "Manifest" }],
        path: "manifest.md",
        tag: "Q1",
        tokens: [
          { style: "emphasis", text: "web" },
          { style: "muted", text: "depth 2" },
        ],
      }),
    );

    const link = await screen.findByRole("link");
    expect(link).toHaveAttribute("href", memberHref("manifest.md"));
    for (const text of ["Manifest", "manifest.md", "Q1", "web", "depth 2"]) {
      expect(within(link).getByText(text)).toBeInTheDocument();
    }
  });

  it("names its link by its label line and describes it by the rest", async () => {
    renderEntry(
      entry({
        href: "findings/01-web.md",
        label: [{ kind: "plain", text: "How do agents plan?" }],
        path: "findings/01-web.md",
        tag: "Q1",
        tokens: [{ style: "emphasis", text: "web" }],
        marks: [
          {
            tone: "neutral",
            pip: null,
            text: "researched",
            detail: null,
            href: null,
          },
        ],
        notes: [[{ kind: "plain", text: "A note" }]],
      }),
    );

    const link = await screen.findByRole("link", {
      name: "How do agents plan? findings/01-web.md",
    });
    expect(link).toHaveAccessibleDescription(/Q1 web.*researched.*A note/);
  });

  it("styles each token by its style, an unknown one as plain", async () => {
    renderEntry(
      entry({
        href: "a.md",
        tokens: [
          { style: "mono", text: "mono" },
          { style: "shouting", text: "shouting" },
        ],
      }),
    );

    expect(await screen.findByText("mono")).toHaveAttribute(
      "data-style",
      "mono",
    );
    expect(screen.getByText("shouting")).toHaveAttribute("data-style", "plain");
  });

  it("leads with its tag line when it has a tag, and with its label when not", async () => {
    renderInSet(
      <ul>
        <NavigationEntry
          entry={entry({
            href: "tagged.md",
            tag: "1",
            label: [{ kind: "plain", text: "tagged label" }],
            tokens: [{ style: "muted", text: "tagged token" }],
          })}
          openPath={null}
        />
        <NavigationEntry
          entry={entry({
            href: "untagged.md",
            label: [{ kind: "plain", text: "untagged label" }],
            tokens: [{ style: "muted", text: "untagged token" }],
          })}
          openPath={null}
        />
      </ul>,
    );

    const [tagged, untagged] = await screen.findAllByRole("link");
    expect(tagged).toHaveTextContent(/^1tagged tokentagged label$/);
    expect(untagged).toHaveTextContent(/^untagged labeluntagged token$/);
  });

  it("renders its marks and notes", async () => {
    renderEntry(
      entry({
        href: "reports/r.md",
        marks: [
          { tone: "amber", pip: null, text: "stale", detail: null, href: null },
        ],
        notes: [[{ kind: "plain", text: "reopened since" }]],
      }),
    );

    const link = await screen.findByRole("link");
    expect(within(link).getByText("stale")).toBeInTheDocument();
    expect(within(link).getByText("reopened since")).toBeInTheDocument();
  });

  it("marks the open entry as the current page", async () => {
    renderEntry(finding, "findings/01-web.md");

    expect(
      await screen.findByRole("link", { name: /How do agents plan/ }),
    ).toHaveAttribute("aria-current", "page");
  });

  it("does not mark an entry that is not open", async () => {
    renderEntry(finding, "brief.md");

    expect(
      await screen.findByRole("link", { name: /How do agents plan/ }),
    ).not.toHaveAttribute("aria-current");
  });

  it("hides while-open children while neither it nor a descendant is open", async () => {
    renderEntry(finding, "brief.md");

    await screen.findByRole("link", { name: /How do agents plan/ });
    expect(screen.queryByRole("link", { name: /What is a plan/ })).toBeNull();
  });

  it("shows while-open children, labelled by their parent, while it is open", async () => {
    renderEntry(finding, "findings/01-web.md");

    const children = await screen.findByRole("list", {
      name: /How do agents plan/,
    });
    expect(
      within(children).getByRole("link", { name: /What is a plan/ }),
    ).toBeInTheDocument();
  });

  it("shows while-open children while a descendant is open", async () => {
    renderEntry(finding, "findings/01-web.levels/1.md");

    expect(
      await screen.findByRole("link", { name: /What is a plan/ }),
    ).toHaveAttribute("aria-current", "page");
  });

  it.each([
    ["always", "always"],
    ["an unknown reveal", "on-hover"],
  ])("shows %s children with nothing open", async (_, reveal) => {
    renderEntry({ ...finding, reveal }, null);

    expect(
      await screen.findByRole("link", { name: /What is a plan/ }),
    ).toBeInTheDocument();
  });

  it("draws a note entry as a card, its label as a title above its notes", async () => {
    renderEntry(
      entry({
        label: [{ kind: "plain", text: "No synthesis yet" }],
        notes: [[{ kind: "plain", text: "synthesis.md is written later." }]],
      }),
    );

    const title = await screen.findByText("No synthesis yet");
    const note = screen.getByText("synthesis.md is written later.");
    expect(screen.queryByRole("link")).toBeNull();
    expect(title.closest("[data-note-card]")).toBe(
      note.closest("[data-note-card]"),
    );
    expect(
      title.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("renders details as a list headed by their heading", async () => {
    renderEntry(
      entry({
        href: "a.md",
        details: {
          heading: "follow-ups",
          items: [
            [{ kind: "plain", text: "How deep do plans go?" }],
            [{ kind: "plain", text: "Who checks them?" }],
          ],
        },
      }),
    );

    const details = await screen.findByRole("list", { name: "follow-ups" });
    expect(within(details).getAllByRole("listitem")).toHaveLength(2);
    expect(details).toHaveTextContent("How deep do plans go?");
  });
});
