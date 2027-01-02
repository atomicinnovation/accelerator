import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import contract from "../../../api/testing/server-contract.json";
import type { SetPageDocument } from "../../../api/types";
import { renderInSet } from "../../../test/set-page";
import { Mark } from "./Mark";
import { NavigationSection } from "./NavigationSection";
import { Notice } from "./Notice";
import { PageText } from "./PageText";

const EVERY_ELEMENT = contract.everyElement as SetPageDocument;

function PrimitivesOf({
  page,
  openPath,
}: {
  page: SetPageDocument;
  openPath: string | null;
}) {
  return (
    <>
      <header>
        {page.header.marks.map((mark, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: marks are positional
          <Mark key={index} mark={mark} />
        ))}
        <p data-testid="meta">
          <PageText text={page.header.meta} />
        </p>
      </header>
      {page.banner && <Notice notice={page.banner} />}
      <nav>
        {page.sections.map((section) => (
          <NavigationSection
            key={section.title}
            section={section}
            openPath={openPath}
          />
        ))}
      </nav>
      {page.members.map((member) => (
        <article key={member.path}>
          {member.marks.map((mark, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: marks are positional
            <Mark key={index} mark={mark} />
          ))}
          {member.body.unreadable && <Notice notice={member.body.unreadable} />}
        </article>
      ))}
    </>
  );
}

function renderPage(page: SetPageDocument, openPath: string | null) {
  return renderInSet(<PrimitivesOf page={page} openPath={openPath} />);
}

function attributesOf(container: HTMLElement, attribute: string): string[] {
  return [
    ...new Set(
      [...container.querySelectorAll(`[${attribute}]`)].map(
        (element) => element.getAttribute(attribute) ?? "",
      ),
    ),
  ].sort();
}

function deepCopy<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

describe("every element", () => {
  it("draws every mark tone and pip", async () => {
    const { container } = renderPage(EVERY_ELEMENT, null);
    await screen.findByRole("alert");

    expect(attributesOf(container, "data-look")).toEqual(
      [
        "accent",
        "amber",
        "green",
        "neutral",
        "quiet",
        "red",
        "stage",
        "strong",
      ].sort(),
    );
    expect(attributesOf(container, "data-variant")).toEqual([
      "lifecycle-stage-1",
      "lifecycle-stage-2",
      "lifecycle-stage-3",
      "lifecycle-stage-4",
      "lifecycle-stage-5",
    ]);
    expect(attributesOf(container, "data-pip")).toEqual([
      "faded",
      "filled",
      "hollow",
    ]);
  });

  it("styles every token style", async () => {
    const { container } = renderPage(EVERY_ELEMENT, null);
    await screen.findByRole("alert");

    expect(attributesOf(container, "data-style")).toEqual([
      "emphasis",
      "mono",
      "muted",
    ]);
  });

  it("announces every notice tone", async () => {
    const { container } = renderPage(EVERY_ELEMENT, null);

    expect(await screen.findByRole("alert")).toHaveTextContent("Banner");
    expect(attributesOf(container, "data-tone")).toEqual([
      "error",
      "neutral",
      "warn",
    ]);
  });

  it("renders every span kind", async () => {
    renderPage(EVERY_ELEMENT, null);

    const meta = await screen.findByTestId("meta");
    expect(within(meta).getByText("code").tagName).toBe("CODE");
    expect(
      within(meta).getByRole("link", { name: "a link" }),
    ).toBeInTheDocument();
  });

  it("reveals while-open children only while their entry is open", async () => {
    const { unmount } = renderPage(EVERY_ELEMENT, null);
    await screen.findByRole("alert");
    expect(screen.queryByText("Child")).toBeNull();
    unmount();

    renderPage(EVERY_ELEMENT, "entries/monday.md");
    expect(await screen.findByText("Child")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "follow-ups" })).toBeVisible();
  });

  it("heads every section and draws a note entry as a card", async () => {
    const { container } = renderPage(EVERY_ELEMENT, null);

    expect(
      await screen.findByRole("heading", { level: 2, name: "Groups 1" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 2, name: "Entries" }),
    ).toBeInTheDocument();
    expect(container.querySelector("[data-group]")).toHaveTextContent("Q1");
    expect(container.querySelector("[data-note-card]")).toBeInTheDocument();
  });

  describe("with values the renderer does not know", () => {
    function mutatedPage(): SetPageDocument {
      const page = deepCopy(EVERY_ELEMENT);
      page.header.marks = [
        {
          tone: "violet",
          pip: "striped",
          text: "unknown mark",
          detail: null,
          href: null,
        },
      ];
      page.header.meta = [
        "bare ",
        { kind: "shout", text: "loud" },
        { kind: "shout", text: 3 },
      ] as unknown as SetPageDocument["header"]["meta"];
      if (page.banner) page.banner.tone = "info";
      const [groups, entries] = page.sections;
      const entry = groups.groups?.[0].entries[0];
      if (entry) {
        entry.reveal = "on-hover";
        entry.tokens = [{ style: "shouting", text: "unknown style" }];
      }
      page.sections = [
        groups,
        { ...entries, groups: null, entries: null },
        {
          title: "Sectionless",
          count: null,
          note: null,
          empty: {
            title: "Holds nothing",
            body: [{ kind: "plain", text: "nothing here" }],
          },
        } as SetPageDocument["sections"][number],
      ];
      return page;
    }

    it("draws an unknown mark tone as neutral with no pip", async () => {
      renderPage(mutatedPage(), null);

      const mark = (await screen.findByText("unknown mark")).closest(
        "[data-look]",
      );
      expect(mark).toHaveAttribute("data-look", "neutral");
      expect(mark?.querySelector("[data-pip]")).toBeNull();
    });

    it("announces an unknown notice tone as a neutral status", async () => {
      renderPage(mutatedPage(), null);

      expect(await screen.findByText("Banner")).toBeInTheDocument();
      expect(screen.queryByRole("alert")).toBeNull();
      expect(screen.getByText("Banner").closest("[data-tone]")).toHaveAttribute(
        "data-tone",
        "neutral",
      );
    });

    it("styles an unknown token style as plain", async () => {
      renderPage(mutatedPage(), null);

      expect(await screen.findByText("unknown style")).toHaveAttribute(
        "data-style",
        "plain",
      );
    });

    it("always reveals children under an unknown reveal", async () => {
      renderPage(mutatedPage(), null);

      expect(await screen.findByText("Child")).toBeInTheDocument();
    });

    it("reads unknown spans by the tolerance rules", async () => {
      renderPage(mutatedPage(), null);

      expect(await screen.findByTestId("meta")).toHaveTextContent(
        /^bare loud$/,
      );
    });

    it("shows a section's empty state when it holds neither key", async () => {
      renderPage(mutatedPage(), null);

      expect(await screen.findByText("Nothing yet")).toBeInTheDocument();
      expect(screen.getByText("Holds nothing")).toBeInTheDocument();
    });
  });
});
