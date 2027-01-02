import {
  type InvalidateQueryFilters,
  type QueryClient,
  useQueryClient,
} from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { queryKeys, SESSION_STABLE_QUERY_ROOTS } from "./query-keys";
import {
  type ConnectionState,
  ReconnectingEventSource,
} from "./reconnecting-event-source";
import { defaultSelfCauseRegistry, type SelfCauseRegistry } from "./self-cause";
import type { SseEvent, SseTemplateChangedEvent } from "./types";

export type { ConnectionState } from "./reconnecting-event-source";

export type EventSourceFactory = (url: string) => EventSource;

/**
 * Handle returned by `useDocEvents` / `useDocEventsContext`.
 *
 * Two fan-out paths exist on this handle with **different** ordering and
 * cardinality semantics — keep both contracts in mind when adding a new
 * consumer:
 *
 * - `subscribe(listener)` — multi-consumer; listeners fire **before** the
 *   self-cause registry check, so they observe ALL incoming events
 *   including events the application's own writes produced. The
 *   ActivityFeed uses this path to surface self-caused activity.
 *
 * - `options.onEvent` (passed to `useDocEvents`) — single-consumer; fires
 *   **after** the self-cause drop, so it never sees self-caused events.
 *   `useUnseenDocTypes` is the only current consumer.
 */
export interface DocEventsHandle {
  setDragInProgress(v: boolean): void;
  /**
   * Reads the current drag-in-progress flag. Lets root-level consumers (the
   * Toaster) gate Escape handling so a drag-cancel Escape is not also consumed
   * as a toast dismissal. Synchronous read of the same ref `setDragInProgress`
   * writes — true between `onDragStart` and drop/cancel.
   */
  isDragInProgress(): boolean;
  connectionState: ConnectionState;
  justReconnected: boolean;
  /**
   * Subscribe to incoming SSE events. The listener fires for every event,
   * including self-caused ones (this is the load-bearing difference from
   * `onEvent`). The callback should be cheap and non-blocking — it runs
   * synchronously inside the EventSource onmessage handler, so a slow
   * listener delays subsequent listeners and the downstream dispatch.
   *
   * Returns an unsubscribe function. Safe to call multiple times.
   */
  subscribe(listener: (event: SseEvent) => void): () => void;
}

export interface UseDocEventsOptions {
  onEvent?: (event: SseEvent) => void;
  onReconnect?: () => void;
}

function templateKeysForEvent(
  event: SseTemplateChangedEvent,
): ReadonlyArray<readonly unknown[]> {
  return [
    queryKeys.templateDetail(event.template),
    queryKeys.templates(),
  ] as const;
}

/**
 * How long a burst of events is gathered before its invalidations run, so a
 * burst costs one refetch per query rather than one per event.
 */
export const INVALIDATION_BATCH_WINDOW_MS = 50;

const everythingButSessionStable: InvalidateQueryFilters = {
  predicate: (query) => !SESSION_STABLE_QUERY_ROOTS.has(query.queryKey[0]),
};

function invalidationsForEvent(event: SseEvent): InvalidateQueryFilters[] {
  if (event.type === "template-changed") {
    return templateKeysForEvent(event).map((queryKey) => ({ queryKey }));
  }
  if (event.type !== "doc-changed" && event.type !== "doc-invalid") return [];
  const filters: InvalidateQueryFilters[] = [
    { queryKey: queryKeys.types() },
    { queryKey: queryKeys.docs(event.docType) },
    { queryKey: queryKeys.docContent(event.path) },
    { queryKey: queryKeys.searchPrefix() },
    { queryKey: queryKeys.setPrefix(event.docType) },
    { queryKey: queryKeys.lifecycle() },
    { queryKey: queryKeys.lifecycleClusterPrefix() },
    // Prefix-invalidate the related namespace. The set of related-of
    // pages that depend on a given doc is unbounded (every doc whose
    // cluster contains it; every plan if it's a review's target;
    // transitively…), and the lists are tiny — prefix-invalidate is
    // the simplest correct behaviour. `refetchType: 'all'` revalidates
    // unmounted-but-cached queries too, so navigating to a target
    // plan after deleting one of its reviews shows fresh data on
    // mount rather than serving stale cached data until the next
    // event.
    { queryKey: queryKeys.relatedPrefix(), refetchType: "all" },
  ];
  if (event.docType === "work-items") {
    filters.push({ queryKey: queryKeys.kanban() });
    filters.push({ queryKey: queryKeys.workItemConfig() });
  }
  return filters;
}

/** The invalidations a run of events calls for, each held once. */
export class InvalidationBatch {
  private readonly filters = new Map<string, InvalidateQueryFilters>();
  private everything = false;

  add(event: SseEvent): void {
    if (event.type === "resync") {
      this.everything = true;
      return;
    }
    for (const filter of invalidationsForEvent(event)) {
      this.filters.set(JSON.stringify(filter.queryKey), filter);
    }
  }

  flush(queryClient: QueryClient): void {
    if (this.everything) {
      void queryClient.invalidateQueries(everythingButSessionStable);
    } else {
      for (const filter of this.filters.values()) {
        void queryClient.invalidateQueries(filter);
      }
    }
    this.filters.clear();
    this.everything = false;
  }
}

/**
 * Pure dispatch: given an SSE event, invalidate the appropriate query
 * caches. Exported so unit tests can exercise the invalidation logic
 * without any hook / EventSource / async machinery.
 *
 * `event.path` matches the `relPath` used by `fetchDocContent`, so
 * invalidating `docContent(event.path)` refreshes the rendered markdown
 * body when the currently-open detail view's file changes on disk.
 *
 * When `registry` is supplied, `doc-changed` events whose etag matches a
 * locally-registered mutation are silently dropped (self-cause filter).
 */
export function dispatchSseEvent(
  event: SseEvent,
  queryClient: QueryClient,
  registry?: SelfCauseRegistry,
): void {
  if (event.type === "doc-changed" && registry?.has(event.etag)) {
    return;
  }
  const batch = new InvalidationBatch();
  batch.add(event);
  batch.flush(queryClient);
}

/**
 * Build a `useDocEvents` hook bound to a specific EventSource factory and
 * self-cause registry. Production wires the real `EventSource` once (see
 * `useDocEvents` below); tests construct isolated hooks with fake factories
 * so they can capture the EventSource instance via a test-local closure.
 */
export function makeUseDocEvents(
  createSource: EventSourceFactory,
  registry: SelfCauseRegistry = defaultSelfCauseRegistry,
) {
  return function useDocEvents(options?: UseDocEventsOptions): DocEventsHandle {
    const queryClient = useQueryClient();
    const isDraggingRef = useRef(false);
    const batchRef = useRef(new InvalidationBatch());
    const flushTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
    const [connectionState, setConnectionState] =
      useState<ConnectionState>("connecting");
    const [justReconnected, setJustReconnected] = useState(false);
    // Refs ensure the long-lived onmessage / onReconnect closures always
    // read the latest consumer callbacks WITHOUT extending the useEffect
    // deps array. Consumers MAY pass freshly-allocated objects on every
    // render; the EventSource stays singleton across re-renders.
    const onEventRef = useRef(options?.onEvent);
    const onReconnectRef = useRef(options?.onReconnect);
    onEventRef.current = options?.onEvent;
    onReconnectRef.current = options?.onReconnect;

    const listenersRef = useRef(new Set<(e: SseEvent) => void>());

    const subscribe = useCallback((listener: (e: SseEvent) => void) => {
      listenersRef.current.add(listener);
      return () => {
        listenersRef.current.delete(listener);
      };
    }, []);

    const setDragInProgress = useCallback(
      (v: boolean) => {
        isDraggingRef.current = v;
        if (!v) {
          batchRef.current.flush(queryClient);
        }
      },
      [queryClient],
    );

    const isDragInProgress = useCallback(() => isDraggingRef.current, []);

    useEffect(() => {
      let reconnectedTimer: ReturnType<typeof setTimeout> | null = null;
      const reconnecting = new ReconnectingEventSource("/api/events", {
        factory: createSource,
        onStateChange: setConnectionState,
        onerror: () => {
          console.warn("useDocEvents: SSE error — reconnecting");
        },
        onReconnect: () => {
          registry.reset();
          batchRef.current.flush(queryClient);
          void queryClient.invalidateQueries(everythingButSessionStable);
          if (reconnectedTimer !== null) clearTimeout(reconnectedTimer);
          setJustReconnected(true);
          reconnectedTimer = setTimeout(() => {
            setJustReconnected(false);
            reconnectedTimer = null;
          }, 3_000);
          onReconnectRef.current?.();
        },
      });

      reconnecting.onmessage = (e: MessageEvent) => {
        try {
          const event = JSON.parse(e.data as string) as SseEvent;
          // Fan out to subscribers BEFORE the self-cause drop so they
          // observe events the dispatcher chooses to ignore. Listener
          // errors are isolated (one bad listener does not break others)
          // but escalated to console.error so they surface in production
          // diagnostics.
          for (const listener of listenersRef.current) {
            try {
              listener(event);
            } catch (listenerErr) {
              console.error(
                "[doc-events] subscriber threw — listener faulted, others continue",
                listenerErr,
              );
            }
          }
          if (event.type === "doc-changed" && registry.has(event.etag)) return;
          onEventRef.current?.(event);
          batchRef.current.add(event);
          if (!isDraggingRef.current && flushTimerRef.current === null) {
            flushTimerRef.current = setTimeout(() => {
              flushTimerRef.current = null;
              if (!isDraggingRef.current) {
                batchRef.current.flush(queryClient);
              }
            }, INVALIDATION_BATCH_WINDOW_MS);
          }
        } catch (err) {
          console.warn("useDocEvents: failed to parse SSE message", {
            data: e.data,
            err,
          });
        }
      };

      return () => {
        if (reconnectedTimer !== null) clearTimeout(reconnectedTimer);
        if (flushTimerRef.current !== null) {
          clearTimeout(flushTimerRef.current);
          flushTimerRef.current = null;
        }
        reconnecting.close();
      };
      // createSource and registry are bound once by makeUseDocEvents and never
      // change across this hook's lifetime, so they are not effect dependencies.
    }, [queryClient]);

    return {
      setDragInProgress,
      isDragInProgress,
      connectionState,
      justReconnected,
      subscribe,
    };
  };
}

/** Production hook. Wired once at module load. */
export const useDocEvents = makeUseDocEvents((url) => new EventSource(url));

const _defaultHandle: DocEventsHandle = {
  setDragInProgress: () => {},
  isDragInProgress: () => false,
  connectionState: "connecting",
  justReconnected: false,
  subscribe: () => () => {},
};

export const DocEventsContext = createContext<DocEventsHandle>(_defaultHandle);

export function useDocEventsContext(): DocEventsHandle {
  return useContext(DocEventsContext);
}
