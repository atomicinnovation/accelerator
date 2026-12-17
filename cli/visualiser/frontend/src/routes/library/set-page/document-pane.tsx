import { createContext, useContext, useLayoutEffect } from "react";

export const DocumentPaneContext = createContext<HTMLElement | null>(null);

export function useDocumentPanePlace(openMember: string | null): void {
  const pane = useContext(DocumentPaneContext);
  // biome-ignore lint/correctness/useExhaustiveDependencies: the pane returns to its top whenever another member opens
  useLayoutEffect(() => {
    if (pane) pane.scrollTop = 0;
  }, [pane, openMember]);
}
