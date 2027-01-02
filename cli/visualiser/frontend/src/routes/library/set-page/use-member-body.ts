import { useMemo, useState } from "react";
import { type CacheStanding, isSettled } from "../../../api/cache-standing";
import type {
  PageMemberBody,
  PageMemberPresentation,
} from "../../../api/types";
import type {
  FetchedBody,
  MemberBodyReading,
} from "../../../api/use-open-document";
import type { SetPageLookup } from "../../../api/use-set-page";
import { type BodyPart, composeMemberBody, etagsAgree } from "./member-body";

export type MemberBodyPage =
  | { page: "none" }
  | {
      page: "presented";
      presentation: PageMemberPresentation | undefined;
      pageStanding: CacheStanding;
    };

export type ComposedBody =
  | { composed: "awaiting" }
  | { composed: "unreadable" }
  | { composed: "parts"; content: string; parts: BodyPart[] };

type ComposedParts = Extract<ComposedBody, { composed: "parts" }>;

interface Composition {
  body: ComposedParts;
  agrees: boolean;
}

interface HeldComposition {
  openMember: string | null;
  body: ComposedParts;
}

const PLAIN: PageMemberBody = {
  replacements: [],
  unreadable: null,
  etag: null,
};

export function memberBodyPageOf(
  lookup: SetPageLookup,
  presentation: PageMemberPresentation | undefined,
): MemberBodyPage {
  return lookup.status === "presented"
    ? { page: "presented", presentation, pageStanding: lookup.pageStanding }
    : { page: "none" };
}

export function useMemberBody(
  openMember: string | null,
  body: MemberBodyReading,
  page: MemberBodyPage,
): ComposedBody {
  const memberBody =
    page.page === "presented" ? page.presentation?.body : undefined;
  const composition = useMemo(
    () => compositionOf(body.fetched, memberBody ?? PLAIN),
    [body.fetched, memberBody],
  );
  const [held, setHeld] = useState<HeldComposition | null>(null);
  const heldForMember = held?.openMember === openMember ? held : null;
  if (composition?.agrees && heldForMember?.body !== composition.body) {
    setHeld({ openMember, body: composition.body });
  }

  if (composition === null) {
    return body.standing === "failed"
      ? { composed: "unreadable" }
      : { composed: "awaiting" };
  }
  if (composition.agrees) return composition.body;
  const stillSettling =
    !isSettled(body.standing) ||
    (page.page === "presented" && !isSettled(page.pageStanding));
  return heldForMember !== null && stillSettling
    ? heldForMember.body
    : composition.body;
}

function compositionOf(
  fetched: FetchedBody | undefined,
  memberBody: PageMemberBody,
): Composition | null {
  if (fetched === undefined) return null;
  return {
    body: {
      composed: "parts",
      content: fetched.content,
      parts: composeMemberBody(fetched, memberBody),
    },
    agrees: etagsAgree(fetched, memberBody),
  };
}
