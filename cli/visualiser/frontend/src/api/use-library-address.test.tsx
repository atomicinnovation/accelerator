import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { useLibraryAddress } from "./use-library-address";

function AddressReading() {
  return <output>{JSON.stringify(useLibraryAddress() ?? null)}</output>;
}

function renderAt(url: string) {
  const root = createRootRoute({ component: () => <Outlet /> });
  const routes = ["/", "/library/$type", "/library/$type/$documentId"].map(
    (path) =>
      createRoute({
        getParentRoute: () => root,
        path,
        component: AddressReading,
      }),
  );
  const router = createRouter({
    routeTree: root.addChildren(routes),
    history: createMemoryHistory({ initialEntries: [url] }),
  });
  render(<RouterProvider router={router} />);
}

async function addressRead(): Promise<unknown> {
  return JSON.parse((await screen.findByRole("status")).textContent ?? "");
}

describe("useLibraryAddress", () => {
  it("reads the type and document id of a document URL", async () => {
    renderAt("/library/plans/2026-01-01-foo");

    expect(await addressRead()).toEqual({
      names: "listed-document",
      type: "plans",
      documentId: "2026-01-01-foo",
    });
  });

  it("reads no address off a document route", async () => {
    renderAt("/library/plans");

    expect(await addressRead()).toBeNull();
  });
});
