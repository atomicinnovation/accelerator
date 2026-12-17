import {
  createContext,
  type ReactNode,
  useContext,
  useLayoutEffect,
  useState,
} from "react";

export type OpenSetMember =
  | { setPage: "absent" }
  | { setPage: "mounted"; watchedMember: string | null };

type Publish = (openSetMember: OpenSetMember) => void;

const ABSENT: OpenSetMember = { setPage: "absent" };

const OpenSetMemberContext = createContext<OpenSetMember>(ABSENT);
const PublishContext = createContext<Publish | null>(null);

export function OpenSetMemberProvider({ children }: { children: ReactNode }) {
  const [openSetMember, publish] = useState<OpenSetMember>(ABSENT);
  return (
    <PublishContext.Provider value={publish}>
      <OpenSetMemberContext.Provider value={openSetMember}>
        {children}
      </OpenSetMemberContext.Provider>
    </PublishContext.Provider>
  );
}

export function useOpenSetMember(): OpenSetMember {
  return useContext(OpenSetMemberContext);
}

export function usePublishOpenSetMember(watchedMember: string | null): void {
  const publish = useContext(PublishContext);
  useLayoutEffect(() => {
    publish?.({ setPage: "mounted", watchedMember });
  }, [publish, watchedMember]);
  useLayoutEffect(() => () => publish?.(ABSENT), [publish]);
}
