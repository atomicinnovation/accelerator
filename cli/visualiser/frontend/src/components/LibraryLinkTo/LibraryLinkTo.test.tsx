import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { LibraryLink } from "../../api/library-document-address";
import { renderWithRouterAt } from "../../test/router-helpers";
import { LibraryLinkTo } from "./LibraryLinkTo";

describe("LibraryLinkTo", () => {
  it.each<[string, LibraryLink, string]>([
    [
      "a listed document",
      {
        to: "/library/$type/$documentId",
        params: { type: "plans", documentId: "PP-1" },
      },
      "/library/plans/PP-1",
    ],
    [
      "a set member",
      {
        to: "/library/$type/$documentId/$",
        params: { type: "notes", documentId: "x", _splat: "a/b/c/doc.md" },
      },
      "/library/notes/x/a/b/c/doc.md",
    ],
  ])("renders the href of either link form (%s)", async (_, link, href) => {
    renderWithRouterAt(
      <LibraryLinkTo link={link} className="row">
        doc
      </LibraryLinkTo>,
    );

    const anchor = await screen.findByRole("link", { name: "doc" });
    expect(anchor).toHaveAttribute("href", href);
    expect(anchor).toHaveClass("row");
  });
});
