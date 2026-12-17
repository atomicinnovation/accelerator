import { createContext, type ReactNode, useContext } from "react";

const InsideLinkContext = createContext(false);

export function InsideLink({ children }: { children: ReactNode }) {
  return (
    <InsideLinkContext.Provider value={true}>
      {children}
    </InsideLinkContext.Provider>
  );
}

export function useIsInsideLink(): boolean {
  return useContext(InsideLinkContext);
}
