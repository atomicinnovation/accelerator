import type { CacheStanding } from "./cache-standing";
import type { SetPageDocument, SetResponse } from "./types";
import type { MissingDocument } from "./use-library-document";

export type SetPageLookup =
  | { status: "resolving" }
  | { status: "unreadable"; error: unknown }
  | { status: "missing"; missing: MissingDocument }
  | {
      status: "listing";
      set: SetResponse;
      memberPath: string | null;
      setStanding: CacheStanding;
    }
  | {
      status: "presented";
      set: SetResponse;
      page: SetPageDocument;
      memberPath: string | null;
      setStanding: CacheStanding;
      pageStanding: CacheStanding;
    };
