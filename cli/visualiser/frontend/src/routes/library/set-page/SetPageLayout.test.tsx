import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { SetPageLayout } from "./SetPageLayout";

describe("SetPageLayout", () => {
  it("lets the keyboard reach the document pane, so a body with nothing focusable can still be scrolled", () => {
    render(
      <SetPageLayout navigation={<nav />} document={<p>A long body</p>} />,
    );

    const pane = screen.getByRole("region", { name: "Document" });
    pane.focus();

    expect(pane).toHaveFocus();
    expect(pane).toHaveAttribute("tabindex", "0");
  });
});
