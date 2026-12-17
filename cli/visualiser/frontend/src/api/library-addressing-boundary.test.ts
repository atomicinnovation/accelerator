import { describe, expect, it } from "vitest";
import {
  isLibraryDocumentAddressModule,
  isSetAgnosticModule,
  libraryAddressingViolations,
  SET_AGNOSTIC_MODULE_FILENAMES,
} from "./testing/library-addressing-boundary";

const productionModules = import.meta.glob(
  [
    "../**/*.{ts,tsx}",
    "!../**/*.test.{ts,tsx}",
    "!../test/**",
    "!../**/testing/**",
    "!../**/test-fixtures.ts",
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
    "/status-variant.ts",
    "/use-status-ramp.ts",
    "/cache-standing.ts",
    "/open-document.ts",
    "/use-set-page.ts",
    "/use-default-member-latch.ts",
    "/library-document-steps.ts",
    "/open-set-member.tsx",
    "/use-open-document.ts",
    "/use-member-presence.ts",
  ])("scans %s as a set-agnostic module", (filename) => {
    const scanned = scannedPaths.filter((p) => p.endsWith(filename));
    expect(scanned).toHaveLength(1);
    expect(isSetAgnosticModule(scanned[0])).toBe(true);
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
