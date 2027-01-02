import { describe, expect, it } from "vitest";
import { normaliseValue } from "./normalise-value";
import {
  __SETS_FOR_TEST,
  isLifecycleStage,
  statusChipVariant,
  statusToVariant,
} from "./status-variant";
import contract from "./testing/server-contract.json";

describe("statusToVariant", () => {
  describe("green (terminal success)", () => {
    it.each([
      "done",
      "complete",
      "accepted",
      "approved",
      "implemented",
      "final",
      "shipped",
      "resolved",
    ])("maps %s → green", (s) => {
      expect(statusToVariant(s)).toBe("green");
    });
  });

  describe("indigo (in-flight / active)", () => {
    it.each([
      "in-progress",
      "in_progress",
      "reviewed",
      "ready",
      "active",
      "proposed",
      "live",
      "monitoring",
    ])("maps %s → indigo", (s) => expect(statusToVariant(s)).toBe("indigo"));
  });

  describe("amber (needs attention)", () => {
    it.each([
      "approve-with-changes",
      "approve w/ changes",
      "Approve w/ changes",
      "review",
      "revised",
    ])("maps %s → amber", (s) => expect(statusToVariant(s)).toBe("amber"));
  });

  describe("red (blocked / terminal failure)", () => {
    it.each([
      "blocked",
      "rejected",
      "deprecated",
      "superseded",
      "abandoned",
    ])("maps %s → red", (s) => expect(statusToVariant(s)).toBe("red"));
  });

  describe("neutral (default)", () => {
    it.each(["draft", "todo", "absent"])("maps %s → neutral", (s) => {
      expect(statusToVariant(s)).toBe("neutral");
    });

    it("returns neutral for unknown strings", () => {
      expect(statusToVariant("whatever")).toBe("neutral");
    });

    it("returns neutral for ISO date strings (fallback used by LibraryTypeView)", () => {
      expect(statusToVariant("2026-04-05")).toBe("neutral");
    });

    it("returns neutral for undefined / null / empty / non-string", () => {
      expect(statusToVariant(undefined)).toBe("neutral");
      expect(statusToVariant(null)).toBe("neutral");
      expect(statusToVariant("")).toBe("neutral");
      expect(statusToVariant(42)).toBe("neutral");
      expect(statusToVariant(true)).toBe("neutral");
      expect(statusToVariant(["accepted"])).toBe("neutral");
      expect(statusToVariant({ status: "accepted" })).toBe("neutral");
    });
  });

  describe("case and separator insensitivity", () => {
    it('maps "Accepted" (capitalised) → green', () => {
      expect(statusToVariant("Accepted")).toBe("green");
    });
    it('maps "  In Progress  " → indigo', () => {
      expect(statusToVariant("  In Progress  ")).toBe("indigo");
    });
    it("treats hyphen, space, underscore, and slash equivalently", () => {
      expect(statusToVariant("in progress")).toBe("indigo");
      expect(statusToVariant("in_progress")).toBe("indigo");
      expect(statusToVariant("in-progress")).toBe("indigo");
      expect(statusToVariant("approve w/ changes")).toBe("amber");
    });
  });

  describe("internal invariants", () => {
    it("all Set keys are in normalised form", () => {
      expect(__SETS_FOR_TEST).toBeDefined();
      expect(__SETS_FOR_TEST.length).toBeGreaterThan(0);
      for (const s of __SETS_FOR_TEST) {
        expect(s.size).toBeGreaterThan(0);
        for (const k of s) {
          expect(normaliseValue(k)).toBe(k);
        }
      }
    });
  });
});

describe("statusChipVariant", () => {
  const declared = { status: "declared", ramp: ["a", "b", "c"] } as const;

  it("colours a status by its stage on a declared ramp", () => {
    expect(statusChipVariant(declared, "a")).toBe("lifecycle-stage-1");
    expect(statusChipVariant(declared, "b")).toBe("lifecycle-stage-2");
  });

  it("leaves a status off a declared ramp neutral", () => {
    expect(statusChipVariant(declared, "done")).toBe("neutral");
    expect(statusChipVariant(declared, undefined)).toBe("neutral");
  });

  it("leaves a stage beyond the chip's five neutral", () => {
    const long = {
      status: "declared",
      ramp: ["a", "b", "c", "d", "e", "f"],
    } as const;
    expect(statusChipVariant(long, "e")).toBe("lifecycle-stage-5");
    expect(statusChipVariant(long, "f")).toBe("neutral");
  });

  it("matches a status in any casing and separators", () => {
    const ramp = { status: "declared", ramp: ["in-review"] } as const;
    expect(statusChipVariant(ramp, "  In Review ")).toBe("lifecycle-stage-1");
  });

  it("falls back to the semantic lexicon when no ramp is declared", () => {
    expect(statusChipVariant({ status: "none" }, "done")).toBe("green");
    expect(statusChipVariant({ status: "none" }, "blocked")).toBe("red");
  });
});

describe("the lifecycle stages", () => {
  it("cover every status ramp the server declares", () => {
    const ramps = contract.types.types.flatMap((type) =>
      type.set?.statusRamp ? [type.set.statusRamp] : [],
    );

    expect(ramps).not.toEqual([]);
    for (const ramp of ramps) expect(isLifecycleStage(ramp.length)).toBe(true);
  });
});
