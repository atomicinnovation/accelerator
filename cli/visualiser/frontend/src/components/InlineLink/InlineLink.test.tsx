import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderWithRouterAt } from "../../test/router-helpers";
import { InlineLink } from "./InlineLink";
import styles from "./InlineLink.module.css";

describe("InlineLink", () => {
  it("navigates within the app through the router for an in-app target", async () => {
    const { router } = renderWithRouterAt(
      <InlineLink href="/library/plans/first-plan">first plan</InlineLink>,
    );

    const link = await screen.findByRole("link", { name: "first plan" });
    expect(link).toHaveAttribute("href", "/library/plans/first-plan");
    expect(link).toHaveClass(styles.inlineLink);

    link.click();
    await expect
      .poll(() => router.state.location.pathname)
      .toBe("/library/plans/first-plan");
  });

  it("renders a plain anchor for a target outside the app", () => {
    render(<InlineLink href="https://example.com/paper">paper</InlineLink>);

    const link = screen.getByRole("link", { name: "paper" });
    expect(link).toHaveAttribute("href", "https://example.com/paper");
    expect(link).toHaveClass(styles.inlineLink);
  });

  it("treats a protocol-relative target as outside the app", () => {
    render(<InlineLink href="//example.com/paper">paper</InlineLink>);

    expect(screen.getByRole("link", { name: "paper" })).toHaveAttribute(
      "href",
      "//example.com/paper",
    );
  });

  it.each([
    ["a server endpoint", "/api/docs/meta/notes/a.md"],
    ["a target with a query", "/library/plans/first-plan?view=raw"],
    ["a target with a fragment", "/library/plans/first-plan#scope"],
  ])("leaves %s to the browser", (_, href) => {
    render(<InlineLink href={href}>target</InlineLink>);

    expect(screen.getByRole("link", { name: "target" })).toHaveAttribute(
      "href",
      href,
    );
  });

  it("keeps the title it is given", () => {
    render(
      <InlineLink href="https://example.com" title="Example">
        example
      </InlineLink>,
    );

    expect(screen.getByRole("link", { name: "example" })).toHaveAttribute(
      "title",
      "Example",
    );
  });
});
