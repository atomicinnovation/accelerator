import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PageEntry, PageGroup, PageSection } from "../../../api/types";
import { renderInSet } from "../../../test/set-page";
import { NavigationSection } from "./NavigationSection";

const ENTRY: PageEntry = {
  href: "findings/01-web.md",
  label: [{ kind: "plain", text: "web finding" }],
  path: null,
  tag: null,
  tokens: [],
  marks: [],
  notes: [],
  details: null,
  reveal: "always",
  children: [],
};

const GROUP: PageGroup = {
  tag: "Q1",
  heading: "How do agents plan?",
  subheading: "round 1",
  empty: [{ kind: "plain", text: "No findings yet." }],
  entries: [ENTRY],
};

function section(overrides: Partial<PageSection>): PageSection {
  return {
    title: "Findings",
    count: null,
    note: null,
    empty: {
      title: "No findings",
      body: [{ kind: "plain", text: "Findings appear once researched." }],
    },
    groups: null,
    entries: null,
    ...overrides,
  };
}

function renderSection(shown: PageSection) {
  return renderInSet(<NavigationSection section={shown} openPath={null} />);
}

describe("NavigationSection", () => {
  it("heads itself with its title and a non-null count", async () => {
    renderSection(section({ count: 3, entries: [ENTRY] }));

    expect(
      await screen.findByRole("heading", { level: 2, name: "Findings 3" }),
    ).toBeInTheDocument();
  });

  it("hides a null count", async () => {
    renderSection(section({ count: null, entries: [ENTRY] }));

    expect(
      await screen.findByRole("heading", { level: 2, name: "Findings" }),
    ).toBeInTheDocument();
  });

  it("shows its note", async () => {
    renderSection(
      section({
        note: [{ kind: "plain", text: "Not matched to a question." }],
        entries: [ENTRY],
      }),
    );

    expect(
      await screen.findByText("Not matched to a question."),
    ).toBeInTheDocument();
  });

  it("lists its entries", async () => {
    renderSection(section({ entries: [ENTRY] }));

    expect(
      await screen.findByRole("link", { name: "web finding" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("No findings")).toBeNull();
  });

  it("lists its groups with their tag, heading, subheading and entries", async () => {
    renderSection(section({ groups: [GROUP] }));

    const heading = await screen.findByText("How do agents plan?");
    const group = heading.closest("[data-group]") as HTMLElement;
    expect(within(group).getByText("Q1")).toBeInTheDocument();
    expect(within(group).getByText("round 1")).toBeInTheDocument();
    expect(
      within(group).getByRole("link", { name: "web finding" }),
    ).toBeInTheDocument();
    expect(within(group).queryByText("No findings yet.")).toBeNull();
  });

  it("heads each group below its section, and names the group's list by that heading", async () => {
    renderSection(section({ groups: [GROUP] }));

    const heading = await screen.findByRole("heading", {
      level: 3,
      name: "Q1 How do agents plan?",
    });
    const list = screen.getByRole("list", { name: "Q1 How do agents plan?" });
    expect(heading.closest("[data-group]")).toContainElement(list);
  });

  it.each([
    ["neither key", {}],
    ["no groups", { groups: [] }],
    ["no entries", { entries: [] }],
  ])("shows its empty state when it holds %s", async (_, content) => {
    renderSection(section(content));

    const title = await screen.findByText("No findings");
    expect(title.closest("[data-note-card]")).toHaveTextContent(
      "No findingsFindings appear once researched.",
    );
  });

  it("shows a group's empty text when the group holds no entry", async () => {
    renderSection(section({ groups: [{ ...GROUP, entries: [] }] }));

    expect(await screen.findByText("No findings yet.")).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
