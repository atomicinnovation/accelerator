import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PageMark } from "../../../api/types";
import { memberHref, renderInSet } from "../../../test/set-page";
import { InsideLink } from "./inside-link";
import { Mark } from "./Mark";

function mark(overrides: Partial<PageMark>): PageMark {
  return {
    tone: "neutral",
    pip: null,
    text: "mark",
    detail: null,
    href: null,
    ...overrides,
  };
}

async function renderedMark(overrides: Partial<PageMark>) {
  renderInSet(<Mark mark={mark(overrides)} />);
  return (await screen.findByText(overrides.text ?? "mark")).closest(
    "[data-look]",
  );
}

describe("Mark", () => {
  it.each([
    "neutral",
    "quiet",
    "strong",
    "accent",
    "green",
    "amber",
    "red",
  ])("draws the %s tone in its own look", async (tone) => {
    expect(await renderedMark({ tone })).toHaveAttribute("data-look", tone);
  });

  it("draws an unknown tone in the neutral look", async () => {
    expect(await renderedMark({ tone: "violet" })).toHaveAttribute(
      "data-look",
      "neutral",
    );
  });

  it("draws a stage tone as that stage's lifecycle chip", async () => {
    const stageMark = await renderedMark({ tone: "stage-3" });

    expect(stageMark).toHaveAttribute("data-look", "stage");
    expect(stageMark?.querySelector("[data-variant]")).toHaveAttribute(
      "data-variant",
      "lifecycle-stage-3",
    );
  });

  it.each([
    "filled",
    "hollow",
    "faded",
  ])("draws a %s pip before the text", async (pip) => {
    const pipped = await renderedMark({ pip });

    expect(pipped?.querySelector("[data-pip]")).toHaveAttribute(
      "data-pip",
      pip,
    );
  });

  it("draws no pip for an unknown one", async () => {
    const unpipped = await renderedMark({ pip: "striped" });

    expect(unpipped?.querySelector("[data-pip]")).toBeNull();
  });

  it("draws a detail split from the text", async () => {
    const split = await renderedMark({ text: "stale", detail: "1 of 2" });

    expect(split).toHaveAttribute("data-split");
    expect(split).toHaveTextContent("stale1 of 2");
    expect(screen.getByText("1 of 2")).toBeInTheDocument();
  });

  it("shows a detail asked for on hover as its title, not split", async () => {
    renderInSet(
      <Mark
        mark={mark({ text: "tier-1", detail: "authoritative primary" })}
        detailShown="hover"
      />,
    );

    const hovered = (await screen.findByText("tier-1")).closest("[data-look]");

    expect(hovered).toHaveAttribute("title", "authoritative primary");
    expect(hovered).not.toHaveAttribute("data-split");
    expect(hovered).toHaveTextContent(/^tier-1$/);
  });

  it("gives a detail asked for on hover to assistive tech, just after the mark", async () => {
    renderInSet(
      <Mark
        mark={mark({ text: "tier-1", detail: "authoritative primary" })}
        detailShown="hover"
      />,
    );

    const hovered = (await screen.findByText("tier-1")).closest("[data-look]");
    const meaning = hovered?.nextElementSibling;

    expect(meaning).toHaveTextContent(/^authoritative primary$/);
    expect(meaning).toHaveClass("srOnly");
  });

  it("gives assistive tech nothing more when a hover mark has no detail", async () => {
    renderInSet(<Mark mark={mark({ text: "tier-1" })} detailShown="hover" />);

    const hovered = (await screen.findByText("tier-1")).closest("[data-look]");

    expect(hovered?.nextElementSibling).toBeNull();
  });

  it("gives a split detail no title", async () => {
    const split = await renderedMark({ text: "stale", detail: "1 of 2" });

    expect(split).not.toHaveAttribute("title");
  });

  it("links to a member when it has an href", async () => {
    renderInSet(
      <Mark mark={mark({ text: "web", href: "findings/01-web.md" })} />,
    );

    expect(await screen.findByRole("link", { name: "web" })).toHaveAttribute(
      "href",
      memberHref("findings/01-web.md"),
    );
  });

  it("is no link without an href", async () => {
    await renderedMark({ text: "plain" });

    expect(screen.queryByRole("link")).toBeNull();
  });
});

describe("Mark inside a link", () => {
  it("draws its look but no link of its own", async () => {
    renderInSet(
      <InsideLink>
        <Mark mark={mark({ text: "web", href: "findings/01-web.md" })} />
      </InsideLink>,
    );

    expect(await screen.findByText("web")).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
