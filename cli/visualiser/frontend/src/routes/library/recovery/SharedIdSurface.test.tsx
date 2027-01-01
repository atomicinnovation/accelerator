import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { makeIndexEntry } from "../../../api/test-fixtures";
import { renderWithRouterAndQueryAt } from "../../../test/router-helpers";
import { SharedIdSurface } from "./SharedIdSurface";

const ORIGINAL = makeIndexEntry({
  type: "work-items",
  relPath: "meta/work/PP-1-login.md",
  frontmatterId: "PP-1",
  workItemId: "PP-1",
  title: "Login",
});
const COPY = makeIndexEntry({
  type: "work-items",
  relPath: "meta/work/drafts/PP-1-login.md",
  documentId: "drafts/PP-1-login",
  frontmatterId: "PP-1",
  workItemId: "PP-1",
  title: "Login",
});

function renderSurface() {
  renderWithRouterAndQueryAt(
    <SharedIdSurface
      sharedId="PP-1"
      type="work-items"
      holders={[ORIGINAL, COPY]}
    />,
  );
}

describe("SharedIdSurface", () => {
  it("says the id names no single document because documents share it", async () => {
    renderSurface();

    expect(
      await screen.findByRole("heading", { level: 1, name: "Id is shared" }),
    ).toBeInTheDocument();
    expect(screen.getByTestId("shared-id-body")).toHaveTextContent(
      "2 documents have the id PP-1, so it opens none of them. Give each its own id to open it here.",
    );
  });

  it("links each document that has the id by its own address", async () => {
    renderSurface();

    const list = await screen.findByRole("list", {
      name: "Documents with this id",
    });
    expect(
      within(list)
        .getAllByRole("link")
        .map((link) => link.getAttribute("href")),
    ).toEqual([
      "/library/work-items/PP-1-login",
      "/library/work-items/drafts%2FPP-1-login",
    ]);
  });

  it("tells documents that share a title and a work item id apart", async () => {
    renderSurface();

    expect(await screen.findByText("PP-1-login")).toBeInTheDocument();
    expect(screen.getByText("drafts/PP-1-login")).toBeInTheDocument();
  });
});
