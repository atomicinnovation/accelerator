import {
  type QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import type React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type CacheStanding, isSettled, standingOf } from "./cache-standing";
import { FetchError } from "./fetch";
import { createQueryClient } from "./query-client";

const KEY = ["standing-probe"];
const ONE_WEEK = 7 * 24 * 60 * 60 * 1000;

const fetched = () => Promise.resolve("a");

function freshClient(): QueryClient {
  return createQueryClient({ retryDelay: 0 });
}

function renderStanding(
  client: QueryClient,
  queryFn: () => Promise<string>,
  enabled = true,
) {
  const seen: CacheStanding[] = [];
  const wrapper = ({ children }: { children: React.ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const hook = renderHook(
    ({ enabled }: { enabled: boolean }) => {
      const standing = standingOf(
        useQuery({ queryKey: KEY, queryFn, enabled }),
      );
      seen.push(standing);
      return standing;
    },
    { wrapper, initialProps: { enabled } },
  );
  return { ...hook, seen };
}

describe("standingOf", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("is current once a query has fetched", async () => {
    const { result } = renderStanding(freshClient(), fetched);

    expect(result.current).toBe("awaiting");
    await waitFor(() => expect(result.current).toBe("current"));
  });

  it("stays current however long ago the query fetched, until it is invalidated", async () => {
    const { result, rerender } = renderStanding(freshClient(), fetched);
    await waitFor(() => expect(result.current).toBe("current"));

    vi.setSystemTime(Date.now() + ONE_WEEK);
    rerender({ enabled: true });

    expect(result.current).toBe("current");
  });

  it("is awaiting while an invalidated query refetches, and current after", async () => {
    const client = freshClient();
    let release: (() => void) | undefined;
    let call = 0;
    const { result, seen } = renderStanding(client, () => {
      call += 1;
      if (call === 1) return Promise.resolve("a");
      return new Promise((resolve) => {
        release = () => resolve("b");
      });
    });
    await waitFor(() => expect(result.current).toBe("current"));

    void client.invalidateQueries({ queryKey: KEY });
    await waitFor(() => expect(release).toBeDefined());
    expect(result.current).toBe("awaiting");

    release?.();
    await waitFor(() => expect(result.current).toBe("current"));
    expect(seen).toContain("awaiting");
  });

  it.each([
    404, 500,
  ])("is awaiting between a first %i and its retry, and failed once the retry is spent", async (status) => {
    let calls = 0;
    let releaseRetry: (() => void) | undefined;
    const { result } = renderStanding(freshClient(), () => {
      calls += 1;
      if (calls === 1) {
        return Promise.reject(new FetchError(status, "first"));
      }
      return new Promise((_, reject) => {
        releaseRetry = () => reject(new FetchError(status, "retry"));
      });
    });

    await waitFor(() => expect(releaseRetry).toBeDefined());
    expect(result.current).toBe("awaiting");

    releaseRetry?.();
    await waitFor(() => expect(result.current).toBe("failed"));
  });

  it.each([
    404, 500,
  ])("is failed when a refetch over cached data answers %i twice", async (status) => {
    const client = freshClient();
    let calls = 0;
    const { result } = renderStanding(client, () => {
      calls += 1;
      return calls === 1
        ? Promise.resolve("a")
        : Promise.reject(new FetchError(status, "refetch"));
    });
    await waitFor(() => expect(result.current).toBe("current"));

    void client.invalidateQueries({ queryKey: KEY });

    await waitFor(() => expect(result.current).toBe("failed"));
    expect(calls).toBe(3);
  });

  it("is awaiting while a failed query refetches after it is invalidated again", async () => {
    const client = freshClient();
    let calls = 0;
    let release: (() => void) | undefined;
    const { result } = renderStanding(client, () => {
      calls += 1;
      if (calls <= 2) return Promise.reject(new FetchError(500, "fails"));
      return new Promise((resolve) => {
        release = () => resolve("a");
      });
    });
    await waitFor(() => expect(result.current).toBe("failed"));

    void client.invalidateQueries({ queryKey: KEY });
    await waitFor(() => expect(release).toBeDefined());
    expect(result.current).toBe("awaiting");

    release?.();
    await waitFor(() => expect(result.current).toBe("current"));
  });

  it("is awaiting for a disabled query with no data", () => {
    const { result } = renderStanding(freshClient(), fetched, false);

    expect(result.current).toBe("awaiting");
  });

  it("is awaiting for a disabled query whose data was invalidated", async () => {
    const client = freshClient();
    const { result, rerender } = renderStanding(client, fetched);
    await waitFor(() => expect(result.current).toBe("current"));

    rerender({ enabled: false });
    await client.invalidateQueries({ queryKey: KEY });
    rerender({ enabled: false });

    expect(result.current).toBe("awaiting");
  });
});

describe("isSettled", () => {
  it.each<[CacheStanding, boolean]>([
    ["current", true],
    ["failed", true],
    ["awaiting", false],
  ])("holds for %s: %s", (standing, settled) => {
    expect(isSettled(standing)).toBe(settled);
  });
});
