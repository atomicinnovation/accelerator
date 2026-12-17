import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { describe, expect, it, vi } from "vitest";
import {
  declareNoSets,
  declareSets,
  TEST_RAMP,
  TOPIC_RESEARCH_SET,
  withTestRamp,
} from "../test/doc-types";
import { NOTES_SET } from "../test/notes-set";
import * as fetchModule from "./fetch";
import type { DocTypeKey } from "./types";
import { useStatusRamp } from "./use-status-ramp";

function renderStatusRamp(type: DocTypeKey) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  function Wrapper({ children }: { children: React.ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  }
  return renderHook(() => useStatusRamp(type), { wrapper: Wrapper });
}

describe("useStatusRamp", () => {
  it("is pending while the declarations load", () => {
    vi.spyOn(fetchModule, "fetchTypes").mockImplementation(
      () => new Promise(() => {}),
    );
    const { result } = renderStatusRamp("topic-research");

    expect(result.current).toEqual({ status: "pending" });
  });

  it("reads the ramp a type declares", async () => {
    declareSets({ "topic-research": withTestRamp(TOPIC_RESEARCH_SET) });
    const { result } = renderStatusRamp("topic-research");

    await waitFor(() =>
      expect(result.current).toEqual({ status: "declared", ramp: TEST_RAMP }),
    );
  });

  it("reads none for a set type that declares no ramp", async () => {
    declareSets({ notes: NOTES_SET });
    const { result } = renderStatusRamp("notes");

    await waitFor(() => expect(result.current).toEqual({ status: "none" }));
  });

  it("reads none for a type that is not a set", async () => {
    declareNoSets();
    const { result } = renderStatusRamp("plans");

    await waitFor(() => expect(result.current).toEqual({ status: "none" }));
  });

  it("reads none when the declarations cannot be read", async () => {
    vi.spyOn(fetchModule, "fetchTypes").mockRejectedValue(new Error("boom"));
    const { result } = renderStatusRamp("topic-research");

    await waitFor(() => expect(result.current).toEqual({ status: "none" }));
  });
});
