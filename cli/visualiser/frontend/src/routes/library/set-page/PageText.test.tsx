import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { memberHref, renderInSet } from "../../../test/set-page";
import { InsideLink } from "./inside-link";
import { PageText } from "./PageText";

describe("PageText", () => {
  it("renders plain, code and link spans in order", async () => {
    const { container } = renderInSet(
      <p>
        <PageText
          text={[
            { kind: "plain", text: "see " },
            { kind: "code", text: "brief.md" },
            { kind: "plain", text: " or " },
            { kind: "link", href: "entries/monday.md", text: "Monday" },
          ]}
        />
      </p>,
    );

    const link = await screen.findByRole("link", { name: "Monday" });
    expect(container.querySelector("p")).toHaveTextContent(
      "see brief.md or Monday",
    );
    expect(screen.getByText("brief.md").tagName).toBe("CODE");
    expect(link).toHaveAttribute("href", memberHref("entries/monday.md"));
  });

  it("renders what tolerance reads from spans it does not know", async () => {
    const { container } = renderInSet(
      <p>
        <PageText text={["bare ", { kind: "shout", text: "loud" }, 7]} />
      </p>,
    );

    await screen.findByText(/bare/);
    expect(container.querySelector("p")).toHaveTextContent("bare loud");
  });
});

describe("PageText inside a link", () => {
  it("renders a link span as its text", async () => {
    renderInSet(
      <p>
        <InsideLink>
          <PageText
            text={[{ kind: "link", href: "entries/monday.md", text: "Monday" }]}
          />
        </InsideLink>
      </p>,
    );

    expect(await screen.findByText("Monday")).toBeInTheDocument();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
