import { createContext, type ReactNode, useContext } from "react";
import type { ListedDocumentLink } from "../../../api/library-document-address";

export interface SetUrl {
  link: ListedDocumentLink;
  label: string;
  releaseDefault: () => void;
}

const SetUrlContext = createContext<SetUrl | null>(null);

export function SetUrlProvider({
  children,
  ...setUrl
}: SetUrl & { children: ReactNode }) {
  return (
    <SetUrlContext.Provider value={setUrl}>{children}</SetUrlContext.Provider>
  );
}

export function useSetUrl(): SetUrl {
  const setUrl = useContext(SetUrlContext);
  if (!setUrl) throw new Error("useSetUrl must be used inside a set page");
  return setUrl;
}
