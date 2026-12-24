import { QueryClient, type QueryClientConfig } from "@tanstack/react-query";

type QueryOverrides = NonNullable<
  NonNullable<QueryClientConfig["defaultOptions"]>["queries"]
>;

export function createQueryClient(overrides: QueryOverrides = {}): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // SSE (useDocEvents) is the authoritative invalidator for every
        // server-backed cache — file edits trigger doc-changed events that
        // invalidate docs/docContent/lifecycle/kanban. A time-based staleness
        // threshold would only cause redundant refetches on focus / remount.
        staleTime: Infinity,
        retry: 1,
        ...overrides,
      },
    },
  });
}

export const queryClient = createQueryClient();
