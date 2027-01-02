import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as fetchModule from "../../../api/fetch";
import type { SetPageDocument } from "../../../api/types";
import { declareSet, serveSetViews } from "../../../test/doc-types";
import {
  documentInSet,
  NOTES_SET,
  notesRoot,
  notesSet,
  PAGED_NOTES_SET,
  pageViewHref,
  plainNotesSet,
} from "../../../test/notes-set";
import {
  bodyPathOf,
  presentedSet,
  presentedSetRoot,
  renderAppAt,
  serveBodies,
  stubAppChrome,
  TOPIC_PAGE,
  UNTRUSTED_TOPIC_PAGE,
} from "../../../test/set-page";

const SET_URL = "/library/notes/x";

function bodiesOf(setId: string, page: SetPageDocument) {
  return Object.fromEntries(
    page.members.map((member) => [
      bodyPathOf(setId, member.path),
      `---\ntitle: ${member.path}\n---\nThe body of ${member.path}.`,
    ]),
  );
}

function servePresentedSet(setId: string, page: SetPageDocument) {
  vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([
    presentedSetRoot(setId),
  ]);
  vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
    presentedSet(setId, page),
  );
  serveSetViews({ [pageViewHref(setId)]: page });
  serveBodies(bodiesOf(setId, page));
}

function setNavigation() {
  return screen.findByRole("navigation", { name: "Set navigation" });
}

function openMemberTitled(title: string) {
  return screen.findByRole("heading", { level: 1, name: title });
}

function withMember(
  page: SetPageDocument,
  path: string,
  change: Partial<SetPageDocument["members"][number]>,
): SetPageDocument {
  return {
    ...page,
    members: page.members.map((member) =>
      member.path === path ? { ...member, ...change } : member,
    ),
  };
}

beforeEach(() => {
  stubAppChrome();
  declareSet("notes", PAGED_NOTES_SET);
  servePresentedSet("x", TOPIC_PAGE);
});

describe("SetPage dispatch", () => {
  it("opens the set page on the view's default member at the set URL", async () => {
    renderAppAt(SET_URL);

    expect(await setNavigation()).toBeInTheDocument();
    expect(await openMemberTitled("synthesis.md")).toBeInTheDocument();
    expect(
      await screen.findByText("The body of synthesis.md."),
    ).toBeInTheDocument();
  });

  it("opens the member a member URL names beside the navigation", async () => {
    renderAppAt(`${SET_URL}/brief.md`);

    expect(await setNavigation()).toBeInTheDocument();
    expect(await openMemberTitled("brief.md")).toBeInTheDocument();
  });

  it("lists a set with no view plainly, with its root open", async () => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(
      plainNotesSet("x", [documentInSet("a/b/c/doc.md", { title: "Doc" })]),
    );
    serveBodies({ "meta/notes/x/index.md": "The root's body." });

    renderAppAt(SET_URL);

    const navigation = await setNavigation();
    expect(
      within(navigation)
        .getByRole("link", { name: /a\/b\/c\/doc\.md/ })
        .getAttribute("href"),
    ).toBe("/library/notes/x/a/b/c/doc.md");
    expect(
      within(navigation).getByRole("link", { name: /index\.md/ }),
    ).toHaveAttribute("aria-current", "page");
    expect(await openMemberTitled("Set x")).toBeInTheDocument();
    expect(await screen.findByText("The root's body.")).toBeInTheDocument();
  });

  it("keeps the plain document view for an entry-point type", async () => {
    declareSet("notes", NOTES_SET);
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue(notesSet("x", []));
    serveBodies({ "meta/notes/x/index.md": "The root's body." });

    renderAppAt(SET_URL);

    expect(
      await screen.findByRole("heading", { name: "Related artifacts" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("navigation", { name: "Set navigation" }),
    ).toBeNull();
  });

  it("shows the loading page while the declarations are pending", async () => {
    vi.spyOn(fetchModule, "fetchTypes").mockReturnValue(new Promise(() => {}));

    renderAppAt(SET_URL);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Loading…" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("heading", { name: "Related artifacts" }),
    ).toBeNull();
  });

  it("shows the loading page while the first set request is in flight", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockReturnValue(new Promise(() => {}));

    renderAppAt(`${SET_URL}/findings/unknown.md`);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Loading…" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("No document at this path")).toBeNull();
    expect(
      screen.queryByRole("heading", { name: "Related artifacts" }),
    ).toBeNull();
  });

  it.each([
    ["Set x", "Set x"],
    ["", "x"],
  ])("names a set with no view by its root's title %j, else its id, in its not-found state", async (title, label) => {
    vi.spyOn(fetchModule, "fetchDocs").mockResolvedValue([notesRoot("x")]);
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue({
      ...plainNotesSet("x", []),
      root: documentInSet("index.md", { title }),
    });

    renderAppAt(`${SET_URL}/nowhere.md`);

    expect(
      await screen.findByText("No document at this path"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: `‹ Back to ${label}` }),
    ).toHaveAttribute("href", SET_URL);
  });
});

describe("SetPage layout", () => {
  it("lays the set page directly in the main scroll root", async () => {
    renderAppAt(SET_URL);

    await setNavigation();
    expect(
      screen.getByRole("main").querySelector(":scope > [data-set-page]"),
    ).not.toBeNull();
  });
});

describe("SetPage navigation", () => {
  it("shows each section's title, count and entries in order", async () => {
    renderAppAt(SET_URL);

    const navigation = await setNavigation();
    const headings = within(navigation).getAllByRole("heading", { level: 2 });
    expect(headings.map((heading) => heading.textContent)).toEqual(
      TOPIC_PAGE.sections.map((section) =>
        section.count === null
          ? section.title
          : `${section.title} ${section.count}`,
      ),
    );
    expect(
      within(navigation)
        .getAllByRole("link")
        .map((link) => link.getAttribute("href"))
        .filter((href) => href?.startsWith(`${SET_URL}/`)),
    ).toEqual([
      `${SET_URL}/manifest.md`,
      `${SET_URL}/brief.md`,
      `${SET_URL}/outline.md`,
      `${SET_URL}/synthesis.md`,
      `${SET_URL}/findings/01-how-do-agents-plan-web.md`,
      `${SET_URL}/reports/how-do-agents-plan.md`,
      `${SET_URL}/findings/01-how-do-agents-plan-web.levels/1-1.md`,
      `${SET_URL}/findings/02-stray-web.md`,
    ]);
  });

  it.each([
    "findings/01-how-do-agents-plan-web.md",
    "findings/01-how-do-agents-plan-web.levels/1.md",
  ])("reveals a finding's level notes while %s is open", async (path) => {
    renderAppAt(`${SET_URL}/${path}`);

    const navigation = await setNavigation();
    expect(
      await within(navigation).findByRole("link", { name: /What is a plan\?/ }),
    ).toBeInTheDocument();
  });

  it("hides a finding's level notes while another member is open", async () => {
    renderAppAt(`${SET_URL}/brief.md`);

    const navigation = await setNavigation();
    await openMemberTitled("brief.md");
    expect(
      within(navigation).queryByRole("link", { name: /What is a plan\?/ }),
    ).toBeNull();
  });

  it("opens the manifest from its entry and from the banner's link, marked current", async () => {
    servePresentedSet("x", UNTRUSTED_TOPIC_PAGE);
    const user = userEvent.setup();
    const { router } = renderAppAt(SET_URL);
    await openMemberTitled("brief.md");

    await user.click(
      within(await setNavigation()).getByRole("link", { name: /Manifest/ }),
    );

    expect(await openMemberTitled("manifest.md")).toBeInTheDocument();
    expect(
      within(await setNavigation()).getByRole("link", { name: /Manifest/ }),
    ).toHaveAttribute("aria-current", "page");

    router.history.push(`${SET_URL}/brief.md`);
    await openMemberTitled("brief.md");
    await user.click(screen.getByRole("link", { name: "Open manifest.md" }));
    expect(await openMemberTitled("manifest.md")).toBeInTheDocument();
  });
});

describe("SetPage header", () => {
  it("heads the navigation with the type, the title linking to the set URL, its marks and meta", async () => {
    renderAppAt(`${SET_URL}/brief.md`);

    const navigation = await setNavigation();
    expect(within(navigation).getByTestId("eyebrow-label")).toBeInTheDocument();
    expect(
      within(navigation).getByRole("link", { name: "Rich topic" }),
    ).toHaveAttribute("href", SET_URL);
    for (const mark of TOPIC_PAGE.header.marks) {
      expect(within(navigation).getByText(mark.text)).toBeInTheDocument();
    }
    expect(
      within(navigation).getByText("2 rounds · 1 finding"),
    ).toBeInTheDocument();
  });
});

describe("SetPage not found", () => {
  it("names a member URL with no member, beside the navigation, with a way back", async () => {
    renderAppAt(`${SET_URL}/findings/nowhere.md`);

    const notFound = await screen.findByRole("status", {
      name: /No document at this path/,
    });
    expect(notFound).toHaveTextContent(
      "x has no member at findings/nowhere.md.",
    );
    expect(
      within(notFound).getByRole("link", { name: "‹ Back to Rich topic" }),
    ).toHaveAttribute("href", SET_URL);
    expect(await setNavigation()).toBeInTheDocument();
  });
});

describe("SetPage banner", () => {
  beforeEach(() => {
    servePresentedSet("x", UNTRUSTED_TOPIC_PAGE);
  });

  it.each([
    [SET_URL, "brief.md"],
    [`${SET_URL}/findings/01-a-web.md`, "01-a-web.md"],
  ])("shows the error banner as an alert above the open member at %s", async (url, title) => {
    renderAppAt(url);

    const banner = await screen.findByRole("alert", {
      name: "Set manifest unreadable",
    });
    const heading = await openMemberTitled(title);
    expect(
      banner.compareDocumentPosition(heading) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("shows the banner alone when the view names no default member", async () => {
    servePresentedSet("x", { ...UNTRUSTED_TOPIC_PAGE, defaultMember: null });

    renderAppAt(SET_URL);

    expect(
      await screen.findByRole("alert", { name: "Set manifest unreadable" }),
    ).toBeInTheDocument();
    expect(await setNavigation()).toBeInTheDocument();
    expect(screen.queryByRole("article")).toBeNull();
  });
});

describe("SetPage member view", () => {
  it("heads the open member with its path, title, marks and notes", async () => {
    renderAppAt(`${SET_URL}/reports/how-do-agents-plan.md`);

    const article = await screen.findByRole("article");
    expect(
      within(article).getByText("x/reports/how-do-agents-plan.md"),
    ).toBeInTheDocument();
    expect(
      within(article).getByRole("heading", {
        level: 1,
        name: "how-do-agents-plan.md",
      }),
    ).toBeInTheDocument();
    const report = TOPIC_PAGE.members.find(
      (member) => member.path === "reports/how-do-agents-plan.md",
    );
    for (const mark of report?.marks ?? []) {
      expect(within(article).getByText(mark.text)).toBeInTheDocument();
    }
    expect(report?.notes).toHaveLength(1);
  });

  it("shows a member's unreadable notice in place of its body", async () => {
    servePresentedSet(
      "x",
      withMember(TOPIC_PAGE, "brief.md", {
        body: {
          replacements: [],
          etag: null,
          unreadable: {
            tone: "warn",
            title: "Unreadable member",
            body: [{ kind: "plain", text: "It could not be read." }],
            link: null,
          },
        },
      }),
    );

    renderAppAt(`${SET_URL}/brief.md`);

    expect(
      await screen.findByRole("status", { name: /Unreadable member/ }),
    ).toBeInTheDocument();
    expect(screen.queryByText("The body of brief.md.")).toBeNull();
  });

  it("shows a member the view does not present by its body, titled from the set", async () => {
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue({
      ...presentedSet("x", TOPIC_PAGE),
      members: [documentInSet("notes/extra.md", { title: "Extra notes" })],
    });
    serveBodies({ [bodyPathOf("x", "notes/extra.md")]: "Extra body." });

    renderAppAt(`${SET_URL}/notes/extra.md`);

    expect(await openMemberTitled("Extra notes")).toBeInTheDocument();
    expect(await screen.findByText("Extra body.")).toBeInTheDocument();
  });

  it("shows a malformed member's file raw, titled by its file name", async () => {
    const raw = "---\ntitle: [unclosed\nThe body.";
    vi.spyOn(fetchModule, "fetchSet").mockResolvedValue({
      ...presentedSet("x", TOPIC_PAGE),
      members: [
        documentInSet("findings/broken.md", {
          title: "",
          frontmatterState: "malformed",
        }),
      ],
    });
    serveBodies({ [bodyPathOf("x", "findings/broken.md")]: raw });

    renderAppAt(`${SET_URL}/findings/broken.md`);

    expect(await openMemberTitled("broken.md")).toBeInTheDocument();
    const pre = await waitFor(() => {
      const found = screen.getByRole("article").querySelector("pre");
      expect(found).not.toBeNull();
      return found;
    });
    expect(pre?.textContent).toBe(raw);
  });

  it("shows no aside of related artifacts, file or cluster", async () => {
    renderAppAt(`${SET_URL}/brief.md`);

    await screen.findByText("The body of brief.md.");
    for (const name of ["Related artifacts", "File", "Cluster"]) {
      expect(screen.queryByRole("heading", { name })).toBeNull();
    }
  });
});

describe("SetPage non-derivation", () => {
  it("shows the document's version of everything it derives", async () => {
    const contradicting: SetPageDocument = {
      ...TOPIC_PAGE,
      defaultMember: "outline.md",
      header: {
        ...TOPIC_PAGE.header,
        marks: [
          {
            tone: "stage-5",
            pip: null,
            text: "Served status",
            detail: null,
            href: null,
          },
        ],
      },
    };
    servePresentedSet("x", contradicting);

    renderAppAt(SET_URL);

    expect(await openMemberTitled("outline.md")).toBeInTheDocument();
    expect(
      within(await setNavigation()).getByText("Served status"),
    ).toBeInTheDocument();
  });
});

describe("SetPage outline and brief states", () => {
  it("shows a note card the document puts in a member's place", async () => {
    const [setSection, ...rest] = TOPIC_PAGE.sections;
    servePresentedSet("x", {
      ...TOPIC_PAGE,
      sections: [
        {
          ...setSection,
          entries: (setSection.entries ?? []).map((entry) =>
            entry.href === "outline.md"
              ? {
                  ...entry,
                  href: null,
                  label: [{ kind: "plain", text: "Outline" }],
                  notes: [
                    [
                      { kind: "code", text: "outline.md" },
                      { kind: "plain", text: " could not be read." },
                    ],
                  ],
                }
              : entry,
          ),
        },
        ...rest,
      ],
    });

    renderAppAt(`${SET_URL}/brief.md`);

    const navigation = await setNavigation();
    expect(navigation).toHaveTextContent("outline.md could not be read.");
    expect(
      within(navigation).queryByRole("link", { name: /^Outline/ }),
    ).toBeNull();
  });
});

describe("SetPage outline", () => {
  const OUTLINE = TOPIC_PAGE.members.find(
    (member) => member.path === "outline.md",
  );
  const OUTLINE_CONTENT = [
    "---",
    "title: Outline",
    "---",
    "Research rounds for this set.",
    "## Round 1",
    "- [x] How do agents plan? — profiles: web, openalex",
    "## Round 2",
    "- [ ] How do agents plan? — profiles: web",
    "",
    "Closing words.",
    "",
  ].join("\n");

  function serveOutline(page: SetPageDocument) {
    servePresentedSet("x", page);
    const bodies = bodiesOf("x", page);
    vi.spyOn(fetchModule, "fetchDocContent").mockImplementation((relPath) =>
      relPath === bodyPathOf("x", "outline.md")
        ? Promise.resolve({
            content: OUTLINE_CONTENT,
            etag: `"${OUTLINE?.body.etag}"`,
          })
        : Promise.resolve({ content: bodies[relPath] ?? "", etag: '"e"' }),
    );
  }

  it("shows the checklist in place of its round lines, and the rest as markdown", async () => {
    serveOutline(TOPIC_PAGE);

    renderAppAt(`${SET_URL}/outline.md`);

    const round = await screen.findByRole("region", { name: "Round 1" });
    expect(within(round).getByText("ticked", { exact: true })).toBeVisible();
    expect(screen.getByRole("region", { name: "Round 2" })).toBeInTheDocument();
    expect(
      screen.getByText("Research rounds for this set."),
    ).toBeInTheDocument();
    expect(screen.getByText("Closing words.")).toBeInTheDocument();
    expect(screen.queryByText(/profiles: web/)).toBeNull();
  });

  it("leaves the lines of a replacement whose block it does not know as markdown", async () => {
    serveOutline(
      withMember(TOPIC_PAGE, "outline.md", {
        body: {
          ...(OUTLINE?.body ?? { unreadable: null, etag: null }),
          replacements: [
            { firstLine: 5, lastLine: 8, block: { kind: "timeline" } },
          ],
        },
      }),
    );

    renderAppAt(`${SET_URL}/outline.md`);

    expect(
      await screen.findByText(/How do agents plan\? — profiles: web, openalex/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Round 1" })).toBeNull();
  });
});

describe("SetPage sources", () => {
  const FINDING_PATH = "findings/01-how-do-agents-plan-web.md";
  const FINDING = TOPIC_PAGE.members.find(
    (member) => member.path === FINDING_PATH,
  );
  const FINDING_CONTENT = [
    "---",
    "title: How do agents plan?",
    "---",
    "## Answer",
    "",
    "Agents plan in rounds.",
    "",
    "## Evidence",
    "",
    "The survey covers it.",
    "",
    "## Sources",
    "",
    "- [Planning survey](https://a.example/survey) — tier-1 — Journal of Agents",
    "  - doi: 10.1/survey",
    "- [Agent blog](https://blog.example/post) — tier-3 (retracted; also tier-2) — Example Blog",
    "- [Withdrawn preprint](http://b.example/preprint) — tier-2 (withdrawn)",
    "- [Untiered notes](https://c.example/notes) — tier-4 — c.example",
    "See also the framework docs.",
    "## Follow-ups",
    "",
    "Ask about memory next.",
    "",
  ].join("\n");

  function serveFinding(page: SetPageDocument) {
    servePresentedSet("x", page);
    const bodies = bodiesOf("x", page);
    vi.spyOn(fetchModule, "fetchDocContent").mockImplementation((relPath) =>
      relPath === bodyPathOf("x", FINDING_PATH)
        ? Promise.resolve({
            content: FINDING_CONTENT,
            etag: `"${FINDING?.body.etag}"`,
          })
        : Promise.resolve({ content: bodies[relPath] ?? "", etag: '"e"' }),
    );
  }

  it("shows a member's sources structured between the sections around them", async () => {
    serveFinding(TOPIC_PAGE);

    renderAppAt(`${SET_URL}/${FINDING_PATH}`);

    const sources = await screen.findByRole("region", { name: "Sources" });
    expect(screen.getAllByRole("heading", { name: "Sources" })).toHaveLength(1);
    expect(
      within(sources).getByRole("link", {
        name: "Planning survey opens in a new tab",
      }),
    ).toHaveAttribute("href", "https://a.example/survey");
    expect(within(sources).getByText("retracted")).toBeInTheDocument();
    expect(screen.getByText("The survey covers it.")).toBeInTheDocument();
    expect(screen.getByText("Ask about memory next.")).toBeInTheDocument();
    expect(screen.queryByText(/tier-3 \(retracted; also tier-2\)/)).toBeNull();
    expect(screen.queryByText(/— tier-1 —/)).toBeNull();
  });

  it("shows a sources block in a set of a type other than topic research", async () => {
    const sourcesOnly: SetPageDocument = withMember(TOPIC_PAGE, FINDING_PATH, {
      body: {
        ...(FINDING?.body ?? { unreadable: null, etag: null }),
        replacements: [
          {
            firstLine: 12,
            lastLine: 19,
            block: {
              kind: "sources",
              heading: "Cited works",
              entries: [],
              emptyState: "Nothing cited.",
              unread: null,
            },
          },
        ],
      },
    });
    serveFinding(sourcesOnly);

    renderAppAt(`${SET_URL}/${FINDING_PATH}`);

    const sources = await screen.findByRole("region", { name: "Cited works" });
    expect(within(sources).getByText("Nothing cited.")).toBeInTheDocument();
    expect(screen.queryByText(/Planning survey/)).toBeNull();
  });
});
