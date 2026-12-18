import { describe, expect, it } from "vitest";
import {
  isLibraryDocumentAddressModule,
  isSetAgnosticModule,
  libraryAddressingViolations,
  SET_AGNOSTIC_MODULE_FILENAMES,
} from "./testing/library-addressing-boundary";

const productionModules = import.meta.glob(
  [
    "/src/**/*.{ts,tsx}",
    "!/src/**/*.test.{ts,tsx}",
    "!/src/test/**",
    "!/src/**/testing/**",
    "!/src/**/test-fixtures.ts",
  ],
  { query: "?raw", import: "default", eager: true },
) as Record<string, string>;

const scannedPaths = Object.keys(productionModules);

describe("library addressing boundary", () => {
  it("scans the address module and the modules that link to the library", () => {
    expect(scannedPaths.some(isLibraryDocumentAddressModule)).toBe(true);
    expect(
      scannedPaths.some((p) => p.endsWith("/ActivityFeed/ActivityFeed.tsx")),
    ).toBe(true);
    expect(scannedPaths.some((p) => p.endsWith("/router.ts"))).toBe(true);
    expect(
      scannedPaths.some((p) => p.endsWith("/library/LibraryDocView.tsx")),
    ).toBe(true);
  });

  it.each(
    SET_AGNOSTIC_MODULE_FILENAMES,
  )("scans the set-agnostic module %s", (filename) => {
    expect(scannedPaths.filter((p) => p.endsWith(filename))).toHaveLength(1);
  });

  it.each([
    "/set-page/Mark.tsx",
    "/set-page/SetPage.tsx",
    "/set-page/tolerance.ts",
  ])("scans %s as a set-agnostic module", (filename) => {
    const scanned = scannedPaths.filter((p) => p.endsWith(filename));
    expect(scanned).toHaveLength(1);
    expect(isSetAgnosticModule(scanned[0])).toBe(true);
  });

  it("scans an api module under a path the directory rule can see", () => {
    expect(scannedPaths).toContain("/src/api/use-set-page.ts");
    expect(isSetAgnosticModule("/src/api/use-set-page.ts")).toBe(true);
  });

  it("does not scan the boundary rules themselves", () => {
    expect(
      scannedPaths.some((p) => p.endsWith("/library-addressing-boundary.ts")),
    ).toBe(false);
  });

  it("keeps library addressing inside the address module", () => {
    expect(libraryAddressingViolations(productionModules)).toEqual([]);
  });
});
