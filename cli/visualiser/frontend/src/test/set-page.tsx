import { setMemberLink } from "../api/library-document-address";
import { SetMemberLinksProvider } from "../routes/library/set-page/set-member-links";
import { renderWithRouterAt } from "./router-helpers";

export const TEST_SET = { type: "notes", id: "week" } as const;

export function memberHref(path: string): string {
  return `/library/${TEST_SET.type}/${TEST_SET.id}/${path}`;
}

export function renderInSet(ui: React.ReactNode, atUrl = "/") {
  return renderWithRouterAt(
    <SetMemberLinksProvider
      linkToMember={(path) => setMemberLink(TEST_SET.type, TEST_SET.id, path)}
    >
      {ui}
    </SetMemberLinksProvider>,
    atUrl,
  );
}
