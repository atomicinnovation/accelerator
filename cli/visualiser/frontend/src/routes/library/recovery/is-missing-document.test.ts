import { describe, expect, it } from "vitest";
import { FetchError } from "../../../api/fetch";
import { isMissingDocument } from "./is-missing-document";

describe("isMissingDocument", () => {
  it("a 404 from the server means the document is missing", () => {
    expect(
      isMissingDocument(new FetchError(404, "GET /api/docs/a.md: 404")),
    ).toBe(true);
  });

  it.each([
    new FetchError(500, "GET /api/docs/a.md: 500"),
    new Error("offline"),
    undefined,
  ])("any other failure does not mean the document is missing (%s)", (error) => {
    expect(isMissingDocument(error)).toBe(false);
  });
});
