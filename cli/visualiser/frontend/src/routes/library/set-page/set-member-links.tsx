import { createContext, type ReactNode, useContext } from "react";
import type { SetMemberLink } from "../../../api/library-document-address";

interface SetMemberLinks {
  linkToMember: (setRelativePath: string) => SetMemberLink;
}

const SetMemberLinksContext = createContext<SetMemberLinks | null>(null);

export function SetMemberLinksProvider({
  linkToMember,
  children,
}: SetMemberLinks & { children: ReactNode }) {
  return (
    <SetMemberLinksContext.Provider value={{ linkToMember }}>
      {children}
    </SetMemberLinksContext.Provider>
  );
}

export function useLinkToMember(): SetMemberLinks["linkToMember"] {
  const links = useContext(SetMemberLinksContext);
  if (!links) {
    throw new Error("useLinkToMember must be used inside a set page");
  }
  return links.linkToMember;
}
